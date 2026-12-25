"""The TCP server: connections, periodic work and shutdown."""

import asyncio
import itertools
import logging
import time

from . import __version__
from .aof import AofError, AppendOnlyFile
from .commands import execute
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

    def push(self, payload: bytes) -> None:
        """Send a published message without waiting for the subscriber."""
        self.writer.write(payload)
        if self.writer.transport.get_write_buffer_size() > MAX_SUBSCRIBER_BACKLOG:
            # It reads slower than others publish. Drop it before it eats all memory.
            logger.warning("Disconnecting client %d: too slow for its channels", self.id)
            self.writer.transport.abort()


class Server:
    def __init__(self, store: Store | None = None, aof: AppendOnlyFile | None = None):
        self.db = Store() if store is None else store  # an empty Store is falsy
        self.aof = aof
        self.clients: set[Client] = set()
        self.subscribers: dict[bytes, set[Client]] = {}
        self.address: tuple[str, int] | None = None
        self._ids = itertools.count(1)
        self._started = time.monotonic()
        self._commands = 0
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
                self.db.log = self.aof.append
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
            for client in list(self.clients):
                client.writer.close()
            if self.aof and not self._fatal:
                self.aof.close()
        if self._fatal:
            raise self._fatal

    def stop(self) -> None:
        self._stop.set()

    def unsubscribe(self, client: Client, channel: bytes | None) -> None:
        client.channels.discard(channel)
        if members := self.subscribers.get(channel):
            members.discard(client)
            if not members:
                del self.subscribers[channel]

    def stats(self) -> dict[str, object]:
        return {
            "redis_version": __version__,
            "redis_mode": "standalone",
            "uptime_in_seconds": int(time.monotonic() - self._started),
            "connected_clients": len(self.clients),
            "total_commands_processed": self._commands,
            "expired_keys": self.db.expired_count,
            "keys": len(self.db),
            "pubsub_channels": len(self.subscribers),
            "aof_enabled": int(self.aof is not None),
            "aof_current_size": self.aof.size if self.aof else 0,
        }

    async def _serve_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        client = Client(next(self._ids), writer)
        self.clients.add(client)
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
            for channel in list(client.channels):
                self.unsubscribe(client, channel)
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
                reply = encode(execute(self, client, args))
                self._commands += 1
                replies.append(reply)
                size += len(reply)
                if size > REPLY_BATCH:
                    more = True
                    break
        except ProtocolError as error:
            replies.append(encode(CommandError(f"ERR Protocol error: {error}")))
            client.closing = True
        # Save first, reply second: "OK" must mean the change has been written.
        if self.aof:
            self.aof.flush()
        client.writer.write(b"".join(replies))
        return more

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
        self.stop()
