"""Every supported command, registered in one table by the @command decorator.

A handler takes (server, client, args) and returns a Python value for
protocol.encode. Handlers never await, so each command runs to completion
before the next one starts: that is what makes INCR and friends atomic.

A handler that changes data also calls db.log with a command that repeats the
change. The logged form must give the same result whenever it is replayed, so
relative times ("in 10 seconds") are logged as absolute ones.
"""

from collections.abc import Callable
from typing import NamedTuple

from ..protocol import INT64_MAX, INT64_MIN, CommandError, Simple, parse_int


class Command(NamedTuple):
    handler: Callable
    min_args: int
    max_args: int | None
    while_subscribed: bool
    in_transaction: bool


COMMANDS: dict[bytes, Command] = {}


def command(
    name: str,
    min_args: int,
    max_args: int | None = None,
    *,
    while_subscribed=False,
    in_transaction=True,
):
    """Register a handler. max_args=None means there is no upper limit."""

    def register(handler):
        COMMANDS[name.encode()] = Command(
            handler, min_args, max_args, while_subscribed, in_transaction
        )
        return handler

    return register


def execute(server, client, args: list[bytes]):
    """Run one command and return its reply, or a CommandError as the reply."""
    server.db.freeze()
    try:
        cmd = find(client, args)
        if client is not None and client.queue is not None and args[0].upper() not in NEVER_QUEUED:
            client.queue.append(args)
            return Simple("QUEUED")
        return cmd.handler(server, client, args[1:])
    except CommandError as error:
        return error
    finally:
        server.db.thaw()


NEVER_QUEUED = {b"MULTI", b"EXEC", b"DISCARD", b"WATCH", b"QUIT"}


def find(client, args: list[bytes]) -> Command:
    """Look a command up and check everything that can be checked without running it."""
    name = args[0].upper()
    cmd = COMMANDS.get(name)
    queueing = client is not None and client.queue is not None
    try:
        if cmd is None:
            raise unknown_command(args)
        count = len(args) - 1
        if count < cmd.min_args or (cmd.max_args is not None and count > cmd.max_args):
            raise wrong_arity(name)
        if queueing and not cmd.in_transaction:
            raise CommandError(f"ERR {text(name)} is not supported inside MULTI")
    except CommandError:
        # A command that could not even be queued makes the whole transaction invalid.
        if queueing:
            client.queue_refused = True
        raise
    if client is not None and client.channels and not cmd.while_subscribed:
        raise CommandError(
            f"ERR Can't execute '{text(name).lower()}': only (P|S)SUBSCRIBE / "
            "(P|S)UNSUBSCRIBE / PING / QUIT / RESET are allowed in this context"
        )
    return cmd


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
    deadline = to_int(raw) * unit_ms + (0 if absolute else db.now)
    if not INT64_MIN <= deadline <= INT64_MAX:
        raise CommandError(f"ERR invalid expire time in '{name}' command")
    return deadline


def add(current: int, amount: int) -> int:
    total = current + amount
    if not INT64_MIN <= total <= INT64_MAX:
        raise CommandError("ERR increment or decrement would overflow")
    return total


def clamp(start: int, stop: int, length: int) -> tuple[int, int]:
    """Turn a range as Redis counts it (negative means from the end) into a Python slice."""
    if start < 0:
        start = max(start + length, 0)
    if stop < 0:
        stop += length
    return start, max(min(stop, length - 1) + 1, start)
