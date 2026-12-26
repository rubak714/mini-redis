"""Persistence: an append-only file of every change, replayed on startup.

The file is a plain sequence of RESP commands, the same bytes a client would
send, so the ordinary parser and command handlers can load it.

Time needs care. Consider a counter with a TTL:

    SET hits 1 PXAT 1000      logged at time 0
    INCRBY hits 1             logged at time 500

If the server restarts at time 2000 and honours the deadline during replay, SET
creates a key that is already dead, and INCRBY then starts a new counter with
no TTL: a key that should be gone is back forever. So replay ignores deadlines,
and each expiry is itself logged as a DEL at the moment it takes effect.
"""

import asyncio
import logging
import os
from collections import deque
from collections.abc import Iterator
from contextlib import suppress
from itertools import batched
from pathlib import Path

from .protocol import CommandError, ProtocolError, RequestParser, encode_command
from .sortedset import SortedSet

logger = logging.getLogger(__name__)

CHUNK = 1024 * 1024
REWRITE_MIN_SIZE = 16 * 1024 * 1024


class AofError(Exception):
    """The log cannot be read or written safely."""


class AppendOnlyFile:
    """fsync policy: 'always' (every batch), 'everysec', or 'no' (leave it to the OS)."""

    def __init__(self, path: str | Path, fsync: str = "everysec"):
        self.path = Path(path)
        self.fsync = fsync
        self._pending: list[bytes] = []
        self._unsynced = False
        self._file = None
        self.size = self._size_after_rewrite = 0
        self.rewrites = 0

    def load(self, db, execute) -> int:
        """Replay the file into db through execute(args), then open it for appending."""
        parser = RequestParser(allow_inline=False)
        count = complete = 0  # complete: where the last whole entry ends
        db.loading = True
        try:
            for entry in self._read_entries(parser):
                for args in entry:
                    if isinstance(error := execute(args), CommandError):
                        raise AofError(f"{self.path}: cannot replay {args[0]!r}: {error}")
                count += len(entry)
                complete = parser.consumed
        except ProtocolError as error:
            raise AofError(f"{self.path}: corrupt after byte {parser.consumed}: {error}") from None
        finally:
            db.loading = False

        if unfinished := parser.consumed + parser.pending - complete:
            # The last write was cut short by a crash. It was never confirmed
            # to a client, so dropping it is safe.
            logger.warning("Dropping %d bytes of an unfinished last write", unfinished)
            os.truncate(self.path, complete)
        self._file = self.path.open("ab")
        self.size = self._size_after_rewrite = complete
        return count

    def _read_entries(self, parser: RequestParser) -> Iterator[list[list[bytes]]]:
        """Yield single commands, and transactions as one piece once their EXEC is there."""
        if not self.path.exists():
            return
        transaction = None
        with self.path.open("rb") as file:
            while chunk := file.read(CHUNK):
                parser.feed(chunk)
                while args := parser.next_command():
                    if args == [b"MULTI"]:
                        transaction = []
                    elif transaction is None:
                        yield [args]
                    elif args == [b"EXEC"]:
                        yield transaction
                        transaction = None
                    else:
                        transaction.append(args)

    def append(self, *args: bytes) -> None:
        self._pending.append(encode_command(args))

    def flush(self) -> None:
        """Hand pending changes to the OS. Runs before the replies are sent."""
        if not self._pending:
            return
        data = b"".join(self._pending)
        self._pending.clear()
        try:
            self._file.write(data)
            self._file.flush()
            if self.fsync == "always":
                os.fsync(self._file.fileno())
        except OSError as error:
            raise AofError(f"cannot write {self.path}: {error}") from error
        self.size += len(data)
        self._unsynced = self.fsync == "everysec"

    async def sync(self) -> None:
        """Force written data to disk, in a thread so that clients are not held up."""
        if not self._unsynced:
            return
        self._unsynced = False
        # A private descriptor stays valid even if rewrite() closes the file.
        fd = os.dup(self._file.fileno())
        try:
            await asyncio.to_thread(os.fsync, fd)
        except OSError as error:
            raise AofError(f"cannot sync {self.path}: {error}") from error
        finally:
            os.close(fd)

    def should_rewrite(self) -> bool:
        return self.size > max(REWRITE_MIN_SIZE, 2 * self._size_after_rewrite)

    def rewrite(self, db) -> None:
        """Replace the history with the shortest log that rebuilds the current data."""
        temp = self.path.with_name(self.path.name + ".tmp")
        try:
            with temp.open("wb") as file:
                for args in snapshot(db):
                    file.write(encode_command(args))
                file.flush()
                os.fsync(file.fileno())
            size = temp.stat().st_size
        except OSError as error:
            # The old log is untouched and still complete.
            with suppress(OSError):
                temp.unlink()
            raise CommandError(f"ERR rewrite failed: {error}") from error

        # Changes not flushed yet are already part of the snapshot.
        self._pending.clear()
        try:
            self._file.close()
            os.replace(temp, self.path)  # atomic: a crash leaves the old or the new file
            sync_directory(self.path.parent)
            self._file = self.path.open("ab")
        except OSError as error:
            raise AofError(f"cannot replace {self.path}: {error}") from error
        self.size = self._size_after_rewrite = size
        self.rewrites += 1
        self._unsynced = False

    def close(self) -> None:
        if self._file and not self._file.closed:
            self.flush()
            os.fsync(self._file.fileno())
            self._file.close()


def snapshot(db):
    """Yield the commands that recreate every live key."""
    for key, value, deadline in db.items():
        if isinstance(value, bytes):
            yield (b"SET", key, value)
        elif isinstance(value, deque):
            for items in batched(value, 512):
                yield (b"RPUSH", key, *items)
        elif isinstance(value, set):
            for members in batched(value, 512):
                yield (b"SADD", key, *members)
        elif isinstance(value, SortedSet):
            for members in batched(value.scores.items(), 512):
                yield (
                    b"ZADD",
                    key,
                    *(part for name, score in members for part in (repr(score).encode(), name)),
                )
        else:
            for pairs in batched(value.items(), 512):
                yield (b"HSET", key, *(item for pair in pairs for item in pair))
        if deadline is not None:
            yield (b"PEXPIREAT", key, b"%d" % deadline)


def sync_directory(path: Path) -> None:
    """Make a rename durable. Windows cannot open directories, so skip it there."""
    if os.name == "posix":
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
