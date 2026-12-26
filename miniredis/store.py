"""The keyspace: a dictionary of values plus a dictionary of deadlines."""

import heapq
import time
from collections import deque
from collections.abc import Callable, Iterator

from .protocol import CommandError
from .sortedset import SortedSet

Value = bytes | deque | dict | set | SortedSet


def wall_clock_ms() -> int:
    # Deadlines are saved to disk, so they need the wall clock: a monotonic
    # clock would mean nothing after a restart.
    return time.time_ns() // 1_000_000


class Store:
    """Maps keys to bytes (string), deque (list), dict (hash), set or SortedSet.

    Expired keys disappear in two ways. Every read checks the deadline first,
    so a client can never see a dead key. A periodic sweep removes keys nobody
    reads again, using a heap ordered by deadline so that it never scans keys
    that are still alive.
    """

    def __init__(self, clock: Callable[[], int] = wall_clock_ms):
        self._clock = clock
        self._frozen_at: int | None = None
        # Called with every change. The persistence layer hooks in here.
        self.log: Callable[..., None] = lambda *args: None
        # While the log is replayed, time must not remove keys. See aof.py.
        self.loading = False
        self.expired_count = 0
        self.hits = self.misses = 0  # how often GET and MGET found something
        self._data: dict[bytes, Value] = {}
        self._deadlines: dict[bytes, int] = {}
        self._heap: list[tuple[int, bytes]] = []

    @property
    def now(self) -> int:
        return self._clock() if self._frozen_at is None else self._frozen_at

    def freeze(self) -> None:
        """Let no time pass until thaw().

        Otherwise a key could be alive when a command looks at it and dead when
        the same command changes it a moment later.
        """
        self._frozen_at = self._clock()

    def thaw(self) -> None:
        self._frozen_at = None

    def __len__(self) -> int:
        return len(self._data)

    def get(self, key: bytes) -> Value | None:
        deadline = self._deadlines.get(key)
        if deadline is not None and not self.loading and deadline <= self.now:
            self._expire(key)
            return None
        return self._data.get(key)

    def lookup(self, key: bytes) -> Value | None:
        """Like get, and count whether there was an answer."""
        value = self.get(key)
        if value is None:
            self.misses += 1
        else:
            self.hits += 1
        return value

    def get_as(self, kind: type, key: bytes):
        """Like get, but refuse a key that holds a different type."""
        value = self.get(key)
        if value is not None and not isinstance(value, kind):
            raise CommandError("WRONGTYPE Operation against a key holding the wrong kind of value")
        return value

    def set(self, key: bytes, value: Value, keep_ttl: bool = False) -> None:
        self._data[key] = value
        if not keep_ttl:
            self._deadlines.pop(key, None)

    def delete(self, key: bytes) -> bool:
        if self.get(key) is None:
            return False
        self._remove(key)
        return True

    def clear(self) -> None:
        self._data.clear()
        self._deadlines.clear()
        self._heap.clear()

    @property
    def expiring(self) -> int:
        """How many keys have a deadline."""
        return len(self._deadlines)

    def deadline(self, key: bytes) -> int | None:
        return self._deadlines.get(key)

    def expire_at(self, key: bytes, deadline: int) -> None:
        self._deadlines[key] = deadline
        heapq.heappush(self._heap, (deadline, key))
        # Changing a TTL leaves the old heap entry behind. Rebuild once stale
        # entries outnumber live ones, which keeps the cost amortised O(1).
        if len(self._heap) > 2 * len(self._deadlines) + 64:
            self._heap = [(when, k) for k, when in self._deadlines.items()]
            heapq.heapify(self._heap)

    def persist(self, key: bytes) -> bool:
        return self._deadlines.pop(key, None) is not None

    def sweep(self, limit: int | None = None) -> int:
        """Remove expired keys, soonest deadline first. Return how many."""
        now, removed = self.now, 0
        while self._heap and self._heap[0][0] <= now and removed != limit:
            deadline, key = heapq.heappop(self._heap)
            if self._deadlines.get(key) == deadline:
                self._expire(key)
                removed += 1
        return removed

    def items(self) -> Iterator[tuple[bytes, Value, int | None]]:
        """Every live key with its value and deadline."""
        self.sweep()
        for key, value in self._data.items():
            yield key, value, self._deadlines.get(key)

    def _remove(self, key: bytes) -> None:
        del self._data[key]
        self._deadlines.pop(key, None)

    def _expire(self, key: bytes) -> None:
        self._remove(key)
        self.expired_count += 1
        self.log(b"DEL", key)
