"""Every supported command, registered in one table by the @command decorator.

A handler takes (server, client, args) and returns a Python value for
protocol.encode. Handlers never await, so each command runs to completion
before the next one starts: that is what makes INCR and friends atomic.

A handler that changes data also calls db.log with a command that repeats the
change. The logged form must give the same result whenever it is replayed, so
relative times ("in 10 seconds") are logged as absolute ones.
"""

from collections import deque
from collections.abc import Callable
from itertools import islice
from typing import NamedTuple

from . import __version__
from .glob import compile_glob
from .protocol import (
    INT64_MAX,
    INT64_MIN,
    NULL_ARRAY,
    OK,
    CommandError,
    Raw,
    Simple,
    encode,
    parse_int,
)


class Command(NamedTuple):
    handler: Callable
    min_args: int
    max_args: int | None
    while_subscribed: bool


COMMANDS: dict[bytes, Command] = {}


def command(name: str, min_args: int, max_args: int | None = None, *, while_subscribed=False):
    """Register a handler. max_args=None means there is no upper limit."""

    def register(handler):
        COMMANDS[name.encode()] = Command(handler, min_args, max_args, while_subscribed)
        return handler

    return register


def execute(server, client, args: list[bytes]):
    """Run one command and return its reply, or a CommandError as the reply."""
    name = args[0].upper()
    cmd = COMMANDS.get(name)
    try:
        if cmd is None:
            raise unknown_command(args)
        count = len(args) - 1
        if count < cmd.min_args or (cmd.max_args is not None and count > cmd.max_args):
            raise wrong_arity(name)
        if client is not None and client.channels and not cmd.while_subscribed:
            raise CommandError(
                f"ERR Can't execute '{text(name).lower()}': only (P|S)SUBSCRIBE / "
                "(P|S)UNSUBSCRIBE / PING / QUIT / RESET are allowed in this context"
            )
        return cmd.handler(server, client, args[1:])
    except CommandError as error:
        return error


# Helpers


def text(raw: bytes) -> str:
    return raw.decode("utf-8", "surrogateescape")


def unknown_command(args) -> CommandError:
    shown = "".join(f"'{text(arg[:128])}' " for arg in args[1:20])
    return CommandError(
        f"ERR unknown command '{text(args[0][:128])}', with args beginning with: {shown}"
    )


def wrong_arity(name: bytes) -> CommandError:
    return CommandError(f"ERR wrong number of arguments for '{text(name).lower()}' command")


def syntax_error() -> CommandError:
    return CommandError("ERR syntax error")


def to_int(raw: bytes, error="ERR value is not an integer or out of range") -> int:
    value = parse_int(raw)
    if value is None:
        raise CommandError(error)
    return value


def to_deadline(db, raw: bytes, unit_ms: int, absolute: bool, name: str) -> int:
    """Turn any of the expiry spellings into absolute milliseconds."""
    deadline = to_int(raw) * unit_ms + (0 if absolute else db.clock())
    if not INT64_MIN <= deadline <= INT64_MAX:
        raise CommandError(f"ERR invalid expire time in '{name}' command")
    return deadline


# Connection and server


@command("PING", 0, 1, while_subscribed=True)
def ping(server, client, args):
    if client.channels:
        return [b"pong", args[0] if args else b""]
    return args[0] if args else Simple("PONG")


@command("ECHO", 1, 1)
def echo(server, client, args):
    return args[0]


@command("QUIT", 0, while_subscribed=True)
def quit_(server, client, args):
    client.closing = True
    return OK


@command("SELECT", 1, 1)
def select(server, client, args):
    if to_int(args[0]) != 0:
        raise CommandError("ERR DB index is out of range")
    return OK


@command("HELLO", 0)
def hello(server, client, args):
    if args and to_int(args[0], "ERR Protocol version is not an integer or out of range") != 2:
        raise CommandError("NOPROTO unsupported protocol version")
    if len(args) > 1:
        raise CommandError("ERR HELLO options are not supported")
    about = {
        b"server": b"redis",
        b"version": __version__.encode(),
        b"proto": 2,
        b"id": client.id,
        b"mode": b"standalone",
        b"role": b"master",
        b"modules": [],
    }
    return [item for pair in about.items() for item in pair]


@command("COMMAND", 0)
def command_(server, client, args):
    # redis-cli asks for COMMAND DOCS on connect; empty means "no extra help".
    return len(COMMANDS) if args and args[0].upper() == b"COUNT" else []


@command("CLIENT", 1)
def client_(server, client, args):
    if args[0].upper() == b"SETINFO":  # client libraries announce their version
        return OK
    raise CommandError("ERR unsupported CLIENT subcommand")


@command("CONFIG", 1)
def config(server, client, args):
    if args[0].upper() != b"GET" or len(args) < 2:
        raise CommandError("ERR only CONFIG GET is supported")
    settings = {
        b"save": b"",
        b"appendonly": b"yes" if server.aof else b"no",
        b"appendfsync": server.aof.fsync.encode() if server.aof else b"no",
    }
    patterns = [compile_glob(pattern.lower()) for pattern in args[1:]]
    matches = [kv for kv in settings.items() if any(p.fullmatch(kv[0]) for p in patterns)]
    return [item for kv in matches for item in kv]


@command("INFO", 0)
def info(server, client, args):
    return "".join(f"{key}:{value}\r\n" for key, value in server.stats().items()).encode()


@command("BGREWRITEAOF", 0, 0)
def bgrewriteaof(server, client, args):
    if server.aof is None:
        raise CommandError("ERR persistence is disabled")
    server.aof.rewrite(server.db)
    return Simple("Append only file rewritten")


# Keys


@command("DEL", 1)
def del_(server, client, args):
    removed = [key for key in args if server.db.delete(key)]
    if removed:
        server.db.log(b"DEL", *removed)
    return len(removed)


@command("EXISTS", 1)
def exists(server, client, args):
    return sum(server.db.get(key) is not None for key in args)


@command("TYPE", 1, 1)
def type_(server, client, args):
    names = {bytes: "string", deque: "list", dict: "hash", type(None): "none"}
    return Simple(names[type(server.db.get(args[0]))])


@command("KEYS", 1, 1)
def keys(server, client, args):
    matches = compile_glob(args[0]).fullmatch
    return [key for key, _, _ in server.db.items() if matches(key)]


@command("DBSIZE", 0, 0)
def dbsize(server, client, args):
    server.db.sweep()
    return len(server.db)


@command("FLUSHALL", 0, 1)
@command("FLUSHDB", 0, 1)
def flushall(server, client, args):
    if args and args[0].upper() not in (b"SYNC", b"ASYNC"):
        raise syntax_error()
    server.db.clear()
    server.db.log(b"FLUSHALL")
    return OK


# Expiry


def expire_command(name: str, unit_ms: int, absolute: bool):
    @command(name, 2, 2)
    def handler(server, client, args):
        db, key = server.db, args[0]
        deadline = to_deadline(db, args[1], unit_ms, absolute, name.lower())
        if db.get(key) is None:
            return 0
        if deadline <= db.clock() and not db.loading:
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
    return -1 if deadline is None else max(deadline - server.db.clock(), 0)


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


# Strings


@command("GET", 1, 1)
def get(server, client, args):
    return server.db.get_as(bytes, args[0])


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
    values = map(server.db.get, args)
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


def add(current: int, amount: int) -> int:
    total = current + amount
    if not INT64_MIN <= total <= INT64_MAX:
        raise CommandError("ERR increment or decrement would overflow")
    return total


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


# Lists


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


@command("LRANGE", 3, 3)
def lrange(server, client, args):
    start, stop = to_int(args[1]), to_int(args[2])
    values = server.db.get_as(deque, args[0]) or ()
    if start < 0:
        start = max(start + len(values), 0)
    if stop < 0:
        stop += len(values)
    stop = min(stop, len(values) - 1)
    return list(islice(values, start, stop + 1)) if start <= stop else []


# Hashes


@command("HSET", 3)
def hset(server, client, args):
    db, key, pairs = server.db, args[0], args[1:]
    if len(pairs) % 2:
        raise wrong_arity(b"HSET")
    fields = db.get_as(dict, key)
    if fields is None:
        fields = {}
        db.set(key, fields)
    before = len(fields)
    fields.update(zip(pairs[::2], pairs[1::2]))
    db.log(b"HSET", key, *pairs)
    return len(fields) - before


@command("HGET", 2, 2)
def hget(server, client, args):
    return (server.db.get_as(dict, args[0]) or {}).get(args[1])


@command("HMGET", 2)
def hmget(server, client, args):
    fields = server.db.get_as(dict, args[0]) or {}
    return [fields.get(name) for name in args[1:]]


@command("HGETALL", 1, 1)
def hgetall(server, client, args):
    fields = server.db.get_as(dict, args[0]) or {}
    return [item for pair in fields.items() for item in pair]


@command("HLEN", 1, 1)
def hlen(server, client, args):
    return len(server.db.get_as(dict, args[0]) or ())


@command("HEXISTS", 2, 2)
def hexists(server, client, args):
    return int(args[1] in (server.db.get_as(dict, args[0]) or ()))


@command("HDEL", 2)
def hdel(server, client, args):
    db, key = server.db, args[0]
    fields = db.get_as(dict, key) or {}
    removed = [name for name in args[1:] if fields.pop(name, None) is not None]
    if removed:
        if not fields:
            db.delete(key)
        db.log(b"HDEL", key, *removed)
    return len(removed)


@command("HINCRBY", 3, 3)
def hincrby(server, client, args):
    db, (key, name, raw) = server.db, args
    amount = to_int(raw)
    fields = db.get_as(dict, key)
    current = to_int((fields or {}).get(name, b"0"), "ERR hash value is not an integer")
    total = add(current, amount)
    if fields is None:
        fields = {}
        db.set(key, fields)
    fields[name] = b"%d" % total
    db.log(b"HINCRBY", key, name, raw)
    return total


# Publish and subscribe


@command("SUBSCRIBE", 1, while_subscribed=True)
def subscribe(server, client, args):
    replies = []
    for channel in args:
        server.subscribers.setdefault(channel, set()).add(client)
        client.channels.add(channel)
        replies.append(encode([b"subscribe", channel, len(client.channels)]))
    return Raw(b"".join(replies))


@command("UNSUBSCRIBE", 0, while_subscribed=True)
def unsubscribe(server, client, args):
    replies = []
    for channel in args or list(client.channels) or [None]:
        server.unsubscribe(client, channel)
        replies.append(encode([b"unsubscribe", channel, len(client.channels)]))
    return Raw(b"".join(replies))


@command("PUBLISH", 2, 2)
def publish(server, client, args):
    channel, message = args
    receivers = list(server.subscribers.get(channel, ()))
    payload = encode([b"message", channel, message])
    for receiver in receivers:
        receiver.push(payload)
    return len(receivers)
