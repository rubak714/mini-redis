import time

import pytest

from miniredis.glob import compile_glob
from miniredis.store import Store


class Clock:
    now = 1000

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def store(clock):
    return Store(clock)


def test_key_is_gone_exactly_at_its_deadline(store, clock):
    store.set(b"k", b"v")
    store.expire_at(b"k", 1500)
    clock.now = 1499
    assert store.get(b"k") == b"v"
    clock.now = 1500
    assert store.get(b"k") is None
    assert len(store) == 0


def test_sweep_removes_only_expired_keys_nobody_reads(store, clock):
    for i in range(10):
        store.set(b"%d" % i, b"v")
        store.expire_at(b"%d" % i, 1100 + i)
    clock.now = 1104
    assert store.sweep(limit=2) == 2
    assert store.sweep() == 3
    assert len(store) == 5


def test_sweep_respects_a_ttl_that_was_changed(store, clock):
    store.set(b"longer", b"v")
    store.expire_at(b"longer", 1100)
    store.expire_at(b"longer", 5000)
    store.set(b"cleared", b"v")
    store.expire_at(b"cleared", 1100)
    store.set(b"cleared", b"new value, no ttl")
    clock.now = 2000
    assert store.sweep() == 0
    assert len(store) == 2


def test_refreshing_a_ttl_forever_does_not_leak_memory(store):
    store.set(b"session", b"v")
    for i in range(10_000):
        store.expire_at(b"session", 2000 + i)
    assert len(store._heap) < 100


@pytest.mark.parametrize(
    "pattern, matches, misses",
    [
        (b"*", [b"", b"any\nthing"], []),
        (b"user:?", [b"user:1"], [b"user:", b"user:12"]),
        (b"h[ae]llo", [b"hello", b"hallo"], [b"hillo"]),
        (b"h[^e]llo", [b"hallo"], [b"hello"]),
        (b"[a-c]1", [b"b1"], [b"d1"]),
        (rb"\*x", [b"*x"], [b"ax"]),
        (b"a*b*c", [b"abc", b"a-b-b-c"], [b"acb"]),
        (b"a.c", [b"a.c"], [b"abc"]),
    ],
)
def test_glob(pattern, matches, misses):
    regex = compile_glob(pattern)
    assert all(regex.fullmatch(key) for key in matches)
    assert not any(regex.fullmatch(key) for key in misses)


def test_hostile_glob_cannot_hang_the_server():
    started = time.perf_counter()
    assert not compile_glob(b"*a" * 30 + b"*b").fullmatch(b"a" * 5000)
    assert time.perf_counter() - started < 1
