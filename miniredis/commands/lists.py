"""Lists, used from both ends."""

from collections import deque
from itertools import islice

from ..protocol import (
    NULL_ARRAY,
    OK,
    CommandError,
    parse_int,
)
from .registry import command, to_int


def push_command(name: str, extend):
    @command(name, 2)
    def handler(server, client, args):
        db, key, items = server.db, args[0], args[1:]
        values = db.get_as(deque, key)
        if values is None:
            values = deque()
            db.set(key, values)
        extend(values, items)
        db.log(name.encode(), key, *items)
        return len(values)


push_command("LPUSH", deque.extendleft)
push_command("RPUSH", deque.extend)


def pop_command(name: str, pop):
    @command(name, 1, 2)
    def handler(server, client, args):
        db, key = server.db, args[0]
        count = parse_int(args[1]) if len(args) == 2 else 1
        if count is None or count < 0:
            raise CommandError("ERR value is out of range, must be positive")
        values = db.get_as(deque, key)
        if values is None:
            return NULL_ARRAY if len(args) == 2 else None
        popped = [pop(values) for _ in range(min(count, len(values)))]
        if popped:
            if not values:
                db.delete(key)
            db.log(name.encode(), key, b"%d" % len(popped))
        return popped if len(args) == 2 else popped[0]


pop_command("LPOP", deque.popleft)
pop_command("RPOP", deque.pop)


@command("LLEN", 1, 1)
def llen(server, client, args):
    return len(server.db.get_as(deque, args[0]) or ())


@command("LINDEX", 2, 2)
def lindex(server, client, args):
    values = server.db.get_as(deque, args[0])
    if values is None:
        return None
    index = to_int(args[1])
    return values[index] if -len(values) <= index < len(values) else None


def clamp(start: int, stop: int, length: int) -> tuple[int, int]:
    """Turn a range as Redis counts it (negative means from the end) into a Python slice."""
    if start < 0:
        start = max(start + length, 0)
    if stop < 0:
        stop += length
    return start, max(min(stop, length - 1) + 1, start)


@command("LRANGE", 3, 3)
def lrange(server, client, args):
    start, stop = to_int(args[1]), to_int(args[2])
    values = server.db.get_as(deque, args[0]) or ()
    return list(islice(values, *clamp(start, stop, len(values))))


@command("LTRIM", 3, 3)
def ltrim(server, client, args):
    db, key = server.db, args[0]
    start, stop = to_int(args[1]), to_int(args[2])
    values = db.get_as(deque, key)
    if values is None:
        return OK
    kept = deque(islice(values, *clamp(start, stop, len(values))))
    if kept:
        db.set(key, kept, keep_ttl=True)
    else:
        db.delete(key)
    db.log(b"LTRIM", *args)
    return OK
