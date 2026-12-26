"""The TCP server: connections, periodic work and shutdown."""

import asyncio
import itertools
import logging
import time
from contextlib import contextmanager

from . import __version__
from .aof import AofError, AppendOnlyFile
from .commands import COMMANDS, execute
from .protocol import CommandError, ProtocolError, RequestParser, encode
from .store import Store

logger = logging.getLogger(__name__)

READ_SIZE = 64 * 1024
REPLY_BATCH = 1024 * 1024  # send replies early once this many bytes are waiting
MAX_SUBSCRIBER_BACKLOG = 32 * 1024 * 1024
SWEEP_INTERVAL = 0.1
SWEEP_LIMIT = 10_000


class Client:
    def __init__(self, client_id: int, writer: asyncio.StreamWriter):
        self.id = client_id
        self.writer = writer
        self.channels: set[bytes] = set()
        self.closing = False
        self.queue: list[list[bytes]] | None = None  # commands after MULTI
        self.queue_refused = False
        self.watching: set[bytes] = set()
        self.watch_broken = False


def changed_keys(args: tuple[bytes, ...]) -> tuple[bytes, ...]:
    """The keys that a logged command changes."""
    if args[0] in (b"DEL", b"RENAME"):
        return args[1:]
    if args[0] == b"MSET":
        return args[1::2]
    return args[1:2]


class Server:
    def __init__(self, store: Store | None = None, aof: AppendOnlyFile | None = None):
        self.db = Store() if store is None else store  # an empty Store is falsy
        self.aof = aof
        self.clients: set[Client] = set()
        self.subscribers: dict[bytes, set[Client]] = {}
        self.watchers: dict[bytes, set[Client]] = {}
        self._waiting: list[tuple[Client, bytes]] = []  # data that waits for the log
        self._entry: list[tuple[bytes, ...]] | None = None  # changes of a running EXEC
        self.address: tuple[str, int] | None = None
        self._ids = itertools.count(1)
        self._started = time.monotonic()
        self._commands = self._connections = 0
        self._usage: dict[bytes, list[int]] = {}  # command: calls, nanoseconds
        self._stop = asyncio.Event()
        self._fatal: Exception | None = None

    async def run(self, host: str = "127.0.0.1", port: int = 6380, ready=None) -> None:
        """Serve until stop() is called. ready() runs once clients can connect."""
        # Claim the port before touching the log: a second server started by
        # mistake then fails here instead of modifying the first one's file.
        listener = await asyncio.start_server(self._serve_client, host, port, start_serving=False)
        self.address = listener.sockets[0].getsockname()[:2]
        try:
            if self.aof:
                count = self.aof.load(self.db, lambda args: execute(self, None, args))
                logger.info("Replayed %d commands, %d keys", count, len(self.db))
            self.db.log = self._on_change
            await listener.start_serving()
            if ready:
                ready()
            periodic = [asyncio.create_task(self._sweep()), asyncio.create_task(self._persist())]
            try:
                await self._stop.wait()
            finally:
                for task in periodic:
                    task.cancel()
        finally:
            listener.close()
            self._commit()
            for client in list(self.clients):
                client.writer.close()
            if self.aof and not self._fatal:
                self.aof.close()
        if self._fatal:
            raise self._fatal

    def stop(self) -> None:
        self._stop.set()

    def _on_change(self, *args: bytes) -> None:
        """Every change of the data passes through here, as the command that repeats it."""
        if self.watchers:
            if args[0] == b"FLUSHALL":
                keys = [key for key in list(self.watchers) if self.db.get(key) is not None]
            else:
                keys = changed_keys(args)
            for key in keys:
                for client in self.watchers.get(key, ()):
                    client.watch_broken = True
        if self._entry is not None:
            self._entry.append(args)
        elif self.aof:
            self.aof.append(*args)

    @contextmanager
    def one_log_entry(self):
        """Collect all changes, so that a crash can never save half a transaction."""
        self._entry = []
        try:
            yield
        finally:
            changes, self._entry = self._entry, None
            if self.aof and changes:
                for args in [(b"MULTI",), *changes, (b"EXEC",)]:
                    self.aof.append(*args)

    def end_transaction(self, client: Client) -> None:
        client.queue, client.queue_refused = None, False
        self.unwatch(client)

    def unwatch(self, client: Client) -> None:
        for key in client.watching:
            self.watchers[key].discard(client)
            if not self.watchers[key]:
                del self.watchers[key]
        client.watching.clear()
        client.watch_broken = False

    def unsubscribe(self, client: Client, channel: bytes | None) -> None:
        client.channels.discard(channel)
        if members := self.subscribers.get(channel):
            members.discard(client)
            if not members:
                del self.subscribers[channel]

    def _count(self, name: bytes, nanoseconds: int) -> None:
        self._commands += 1
        name = name.upper()
        if name in COMMANDS:  # invented names must not fill the memory
            usage = self._usage.setdefault(name, [0, 0])
            usage[0] += 1
            usage[1] += nanoseconds

    def stats(self) -> dict[str, dict[str, object]]:
        return {
            "server": {
                "redis_version": __version__,
                "redis_mode": "standalone",
                "uptime_in_seconds": int(time.monotonic() - self._started),
            },
            "clients": {
                "connected_clients": len(self.clients),
                "pubsub_channels": len(self.subscribers),
            },
            "stats": {
                "total_connections_received": self._connections,
                "total_commands_processed": self._commands,
                "expired_keys": self.db.expired_count,
                "keyspace_hits": self.db.hits,
                "keyspace_misses": self.db.misses,
            },
            "persistence": {
                "aof_enabled": int(self.aof is not None),
                "aof_current_size": self.aof.size if self.aof else 0,
                "aof_rewrites": self.aof.rewrites if self.aof else 0,
            },
            "keyspace": {
                "keys": len(self.db),
                "expires": self.db.expiring,
            },
            "commandstats": {
                f"cmdstat_{name.decode().lower()}": (
                    f"calls={calls},usec={spent // 1000},usec_per_call={spent / calls / 1000:.2f}"
                )
                for name, (calls, spent) in self._usage.items()
            },
        }

    async def _serve_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        client = Client(next(self._ids), writer)
        self.clients.add(client)
        self._connections += 1
        parser = RequestParser()
        try:
            while not client.closing and (data := await reader.read(READ_SIZE)):
                parser.feed(data)
                # Clients may pipeline many commands into one packet. Answering
                # them with one write is what makes pipelining fast.
                while self._run_batch(client, parser):
                    await writer.drain()
                await writer.drain()
        except ConnectionError:
            pass
        except AofError as error:
            self._fail(error)
        finally:
            self._commit()  # the client may have left without waiting for its replies
            for channel in list(client.channels):
                self.unsubscribe(client, channel)
            self.unwatch(client)
            self.clients.discard(client)
            writer.close()

    def _run_batch(self, client: Client, parser: RequestParser) -> bool:
        """Run buffered commands and send the replies. True if there may be more."""
        if self._fatal:  # shutting down because changes can no longer be saved
            client.closing = True
            return False
        replies, size, more = [], 0, False
        try:
            while not client.closing and (args := parser.next_command()) is not None:
                if args[0].upper() in (b"POST", b"HOST:"):
                    # A web page can make a browser send HTTP to localhost, with
                    # commands hidden in the body. Redis hangs up here too.
                    logger.warning("Client %d is speaking HTTP, closing", client.id)
                    client.closing = True
                    break
                started = time.perf_counter_ns()
                reply = encode(execute(self, client, args))
                self._count(args[0], time.perf_counter_ns() - started)
                replies.append(reply)
                size += len(reply)
                if size > REPLY_BATCH:
                    more = True
                    break
        except ProtocolError as error:
            replies.append(encode(CommandError(f"ERR Protocol error: {error}")))
            client.closing = True
        self.send(client, b"".join(replies))
        if more:
            self._commit()
        return more

    def send(self, client: Client, data: bytes) -> None:
        """Send this once the changes made so far are saved."""
        if not self._waiting:
            # The other clients that are ready run first. Then one write to the
            # log, and one fsync, is enough for all of them.
            asyncio.get_running_loop().call_soon(self._commit)
        self._waiting.append((client, data))

    def _commit(self) -> None:
        """Save first, reply second: "OK" must mean that the change has been written."""
        waiting, self._waiting = self._waiting, []
        if self.aof and waiting:
            try:
                self.aof.flush()
            except AofError as error:
                self._fail(error)
                return
        for client, data in waiting:
            client.writer.write(data)
            backlog = client.writer.transport.get_write_buffer_size()
            if client.channels and backlog > MAX_SUBSCRIBER_BACKLOG:
                # It reads slower than others publish. Drop it before it eats all memory.
                logger.warning("Disconnecting client %d: too slow for its channels", client.id)
                client.writer.transport.abort()

    async def _sweep(self) -> None:
        while True:
            await asyncio.sleep(SWEEP_INTERVAL)
            self.db.sweep(SWEEP_LIMIT)

    async def _persist(self) -> None:
        while self.aof:
            await asyncio.sleep(1)
            try:
                self.aof.flush()
                await self.aof.sync()
                if self.aof.should_rewrite():
                    self.aof.rewrite(self.db)
            except CommandError as error:
                logger.error("%s", error)
            except AofError as error:
                self._fail(error)

    def _fail(self, error: Exception) -> None:
        """Changes can no longer be saved, so stop instead of pretending they are."""
        self._fatal = self._fatal or error
        self._waiting.clear()
        self.stop()
