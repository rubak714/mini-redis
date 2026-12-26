"""Strings, and the counters that are stored in them."""

from ..protocol import (
    INT64_MIN,
    OK,
    CommandError,
)
from .registry import add, command, syntax_error, to_deadline, to_int, wrong_arity


@command("GET", 1, 1)
def get(server, client, args):
    value = server.db.lookup(args[0])
    return value if isinstance(value, bytes) else server.db.get_as(bytes, args[0])


# option: (milliseconds per unit, is it already an absolute time?)
EXPIRY_OPTIONS = {
    b"EX": (1000, False),
    b"PX": (1, False),
    b"EXAT": (1000, True),
    b"PXAT": (1, True),
}


@command("SET", 2)
def set_(server, client, args):
    db, (key, value) = server.db, args[:2]
    flags, expiry, expiry_option = set(), None, None
    options = iter(args[2:])
    for option in options:
        option = option.upper()
        if option in EXPIRY_OPTIONS and expiry_option in (None, option):
            amount = next(options, None)
            if amount is None:
                raise syntax_error()
            expiry_option = option
            expiry = (amount, *EXPIRY_OPTIONS[option])
        elif option in (b"NX", b"XX", b"GET", b"KEEPTTL"):
            flags.add(option)
        else:
            raise syntax_error()
    if {b"NX", b"XX"} <= flags or (expiry and b"KEEPTTL" in flags):
        raise syntax_error()

    deadline = None
    if expiry:
        if to_int(expiry[0]) <= 0:
            raise CommandError("ERR invalid expire time in 'set' command")
        deadline = to_deadline(db, *expiry, "set")

    old = db.get_as(bytes, key) if b"GET" in flags else db.get(key)
    blocked = (b"NX" in flags and old is not None) or (b"XX" in flags and old is None)
    if not blocked:
        store_string(db, key, value, deadline, keep_ttl=b"KEEPTTL" in flags)
    if b"GET" in flags:
        return old
    return None if blocked else OK


def store_string(db, key, value, deadline=None, keep_ttl=False):
    db.set(key, value, keep_ttl)
    if deadline is not None:
        db.expire_at(key, deadline)
        db.log(b"SET", key, value, b"PXAT", b"%d" % deadline)
    elif keep_ttl:
        db.log(b"SET", key, value, b"KEEPTTL")
    else:
        db.log(b"SET", key, value)


@command("SETNX", 2, 2)
def setnx(server, client, args):
    if server.db.get(args[0]) is not None:
        return 0
    store_string(server.db, *args)
    return 1


@command("SETEX", 3, 3)
def setex(server, client, args):
    key, seconds, value = args
    if to_int(seconds) <= 0:
        raise CommandError("ERR invalid expire time in 'setex' command")
    store_string(server.db, key, value, to_deadline(server.db, seconds, 1000, False, "setex"))
    return OK


@command("GETDEL", 1, 1)
def getdel(server, client, args):
    value = server.db.get_as(bytes, args[0])
    if value is not None:
        server.db.delete(args[0])
        server.db.log(b"DEL", args[0])
    return value


@command("MGET", 1)
def mget(server, client, args):
    values = map(server.db.lookup, args)
    return [value if isinstance(value, bytes) else None for value in values]


@command("MSET", 2)
def mset(server, client, args):
    if len(args) % 2:
        raise wrong_arity(b"MSET")
    for key, value in zip(args[::2], args[1::2]):
        server.db.set(key, value)
    server.db.log(b"MSET", *args)
    return OK


@command("STRLEN", 1, 1)
def strlen(server, client, args):
    return len(server.db.get_as(bytes, args[0]) or b"")


@command("APPEND", 2, 2)
def append(server, client, args):
    key, suffix = args
    value = (server.db.get_as(bytes, key) or b"") + suffix
    server.db.set(key, value, keep_ttl=True)
    server.db.log(b"APPEND", key, suffix)
    return len(value)


def increment(db, key: bytes, amount: int) -> int:
    value = db.get_as(bytes, key)
    total = add(0 if value is None else to_int(value), amount)
    db.set(key, b"%d" % total, keep_ttl=True)
    db.log(b"INCRBY", key, b"%d" % amount)
    return total


@command("INCR", 1, 1)
def incr(server, client, args):
    return increment(server.db, args[0], 1)


@command("DECR", 1, 1)
def decr(server, client, args):
    return increment(server.db, args[0], -1)


@command("INCRBY", 2, 2)
def incrby(server, client, args):
    return increment(server.db, args[0], to_int(args[1]))


@command("DECRBY", 2, 2)
def decrby(server, client, args):
    amount = to_int(args[1])
    if amount == INT64_MIN:
        raise CommandError("ERR decrement would overflow")
    return increment(server.db, args[0], -amount)
