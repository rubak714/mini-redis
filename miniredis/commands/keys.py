"""Commands that work on any key, whatever it holds."""

from collections import deque

from ..glob import compile_glob
from ..protocol import (
    OK,
    CommandError,
    Simple,
)
from ..sortedset import SortedSet
from .registry import command, syntax_error, text, to_deadline


@command("DEL", 1)
def del_(server, client, args):
    removed = [key for key in args if server.db.delete(key)]
    if removed:
        server.db.log(b"DEL", *removed)
    return len(removed)


@command("EXISTS", 1)
def exists(server, client, args):
    return sum(server.db.get(key) is not None for key in args)


TYPE_NAMES = {bytes: "string", deque: "list", dict: "hash", set: "set", SortedSet: "zset"}


@command("TYPE", 1, 1)
def type_(server, client, args):
    value = server.db.get(args[0])
    return Simple("none" if value is None else TYPE_NAMES[type(value)])


@command("RENAME", 2, 2)
def rename(server, client, args):
    db, (old, new) = server.db, args
    value = db.get(old)
    if value is None:
        raise CommandError("ERR no such key")
    if old != new:
        deadline = db.deadline(old)
        db.set(new, value)
        if deadline is not None:
            db.expire_at(new, deadline)
        db.delete(old)
        db.log(b"RENAME", old, new)
    return OK


@command("KEYS", 1, 1)
def keys(server, client, args):
    matches = compile_glob(args[0]).fullmatch
    return [key for key, _, _ in server.db.items() if matches(key)]


@command("DBSIZE", 0, 0)
def dbsize(server, client, args):
    server.db.sweep()
    return len(server.db)


@command("FLUSHALL", 0)
@command("FLUSHDB", 0)
def flushall(server, client, args):
    if len(args) > 1 or args and args[0].upper() not in (b"SYNC", b"ASYNC"):
        raise syntax_error()
    server.db.log(b"FLUSHALL")  # first, while it is still known which keys exist
    server.db.clear()
    return OK


def expire_options(args) -> set[bytes]:
    options = set()
    for option in args:
        if option.upper() not in (b"NX", b"XX", b"GT", b"LT"):
            raise CommandError(f"ERR Unsupported option {text(option)}")
        options.add(option.upper())
    if b"NX" in options and len(options) > 1:
        raise CommandError("ERR NX and XX, GT or LT options at the same time are not compatible")
    if {b"GT", b"LT"} <= options:
        raise CommandError("ERR GT and LT options at the same time are not compatible")
    return options


def expire_command(name: str, unit_ms: int, absolute: bool):
    @command(name, 2)
    def handler(server, client, args):
        db, key = server.db, args[0]
        options = expire_options(args[2:])
        deadline = to_deadline(db, args[1], unit_ms, absolute, name.lower())
        if db.get(key) is None:
            return 0
        old = db.deadline(key)  # None means the key lives forever
        if (
            (b"NX" in options and old is not None)
            or (b"XX" in options and old is None)
            or (b"GT" in options and (old is None or deadline <= old))
            or (b"LT" in options and old is not None and deadline >= old)
        ):
            return 0
        if deadline <= db.now and not db.loading:
            db.delete(key)
            db.log(b"DEL", key)
        else:
            db.expire_at(key, deadline)
            db.log(b"PEXPIREAT", key, b"%d" % deadline)
        return 1


expire_command("EXPIRE", 1000, absolute=False)
expire_command("PEXPIRE", 1, absolute=False)
expire_command("EXPIREAT", 1000, absolute=True)
expire_command("PEXPIREAT", 1, absolute=True)


@command("PTTL", 1, 1)
def pttl(server, client, args):
    if server.db.get(args[0]) is None:
        return -2
    deadline = server.db.deadline(args[0])
    return -1 if deadline is None else max(deadline - server.db.now, 0)


@command("TTL", 1, 1)
def ttl(server, client, args):
    left = pttl(server, client, args)
    return left if left < 0 else (left + 500) // 1000


@command("PERSIST", 1, 1)
def persist(server, client, args):
    if server.db.get(args[0]) is None or not server.db.persist(args[0]):
        return 0
    server.db.log(b"PERSIST", args[0])
    return 1
