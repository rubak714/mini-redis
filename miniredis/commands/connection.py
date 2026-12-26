"""Talking to the server itself: greetings, settings and statistics."""

from .. import __version__
from ..glob import compile_glob
from ..protocol import (
    OK,
    CommandError,
    Simple,
)
from .registry import COMMANDS, command, to_int, wrong_arity


@command("PING", 0, while_subscribed=True)
def ping(server, client, args):
    if len(args) > 1:
        raise wrong_arity(b"PING")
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
    sections = server.stats()
    if args and args[0].lower() != b"all":
        wanted = {arg.decode("utf-8", "replace").lower() for arg in args}
        sections = {name: values for name, values in sections.items() if name in wanted}
    return "\r\n".join(
        f"# {name.capitalize()}\r\n"
        + "".join(f"{key}:{value}\r\n" for key, value in values.items())
        for name, values in sections.items()
    ).encode()


@command("BGREWRITEAOF", 0, 0, in_transaction=False)
def bgrewriteaof(server, client, args):
    if server.aof is None:
        raise CommandError("ERR persistence is disabled")
    server.aof.rewrite(server.db)
    return Simple("Append only file rewritten")
