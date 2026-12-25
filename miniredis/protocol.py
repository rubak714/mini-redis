"""RESP2, the wire format Redis clients speak.

TCP delivers a stream of bytes, not messages: one read may hold half a command
or fifty of them. RequestParser therefore keeps whatever has arrived so far and
only hands out a command once every byte its length prefixes promise is there.
"""

import re

MAX_LINE = 64 * 1024
MAX_ARGS = 1024 * 1024
MAX_BULK = 512 * 1024 * 1024

INT64_MIN, INT64_MAX = -(2**63), 2**63 - 1
_INTEGER = re.compile(rb"0|-?[1-9][0-9]{0,18}")


class ProtocolError(Exception):
    """The peer broke the framing, so the rest of the stream is unreadable."""


class CommandError(Exception):
    """A well-formed command that cannot be carried out."""


class Simple(str):
    """A status reply such as +OK, as opposed to a bulk string."""


class Raw(bytes):
    """A reply that is already encoded."""


OK = Simple("OK")
NULL_ARRAY = Raw(b"*-1\r\n")


def parse_int(raw: bytes) -> int | None:
    """Parse a signed 64-bit integer as strictly as Redis: no '+', spaces or '_'."""
    if not _INTEGER.fullmatch(raw):
        return None
    value = int(raw)
    return value if INT64_MIN <= value <= INT64_MAX else None


def encode(reply) -> bytes:
    if isinstance(reply, Raw):
        return reply
    if isinstance(reply, bytes):
        return b"$%d\r\n%b\r\n" % (len(reply), reply)
    if reply is None:
        return b"$-1\r\n"
    if isinstance(reply, Simple):
        return b"+%b\r\n" % reply.encode()
    if isinstance(reply, int):
        return b":%d\r\n" % reply
    if isinstance(reply, CommandError):
        # Error text can echo client input, which must not smuggle in a new line.
        text = str(reply).replace("\r", " ").replace("\n", " ")
        return b"-%b\r\n" % text.encode("utf-8", "surrogateescape")
    if isinstance(reply, (list, tuple)):
        return b"*%d\r\n%b" % (len(reply), b"".join(map(encode, reply)))
    raise TypeError(f"cannot encode {type(reply).__name__}")


def encode_command(args) -> bytes:
    """Encode a command the way clients send it: an array of bulk strings."""
    parts = [b"*%d\r\n" % len(args)]
    parts += [b"$%d\r\n%b\r\n" % (len(arg), arg) for arg in args]
    return b"".join(parts)


class RequestParser:
    def __init__(self, allow_inline: bool = True):
        self.consumed = 0  # stream offset just past the last complete command
        self._allow_inline = allow_inline
        self._buf = bytearray()
        self._pos = 0
        self._dropped = 0
        # Progress through a partly received command, so that a large one is
        # never re-parsed from the start when more bytes arrive.
        self._args: list[bytes] = []
        self._args_left = 0
        self._bulk_len: int | None = None

    def feed(self, data: bytes) -> None:
        if self._pos:
            del self._buf[: self._pos]
            self._dropped += self._pos
            self._pos = 0
        self._buf += data

    @property
    def pending(self) -> int:
        """Bytes received that do not yet form a complete command."""
        return self._dropped + len(self._buf) - self.consumed

    def next_command(self) -> list[bytes] | None:
        """Return the next complete command, or None if more bytes are needed."""
        while not self._args_left:
            line = self._read_line()
            if line is None:
                return None
            if line.startswith(b"*"):
                count = self._read_length(line, MAX_ARGS, "invalid multibulk length")
                self._args_left = max(count, 0)
            elif self._allow_inline:
                # Plain text typed into telnet or nc, e.g. "PING\r\n".
                if words := line.split():
                    self.consumed = self._dropped + self._pos
                    return words
            else:
                raise ProtocolError("expected '*'")

        while self._args_left:
            if self._bulk_len is None:
                line = self._read_line()
                if line is None:
                    return None
                if not line.startswith(b"$"):
                    raise ProtocolError(f"expected '$', got '{chr(line[0]) if line else ' '}'")
                self._bulk_len = self._read_length(line, MAX_BULK, "invalid bulk length")
                if self._bulk_len < 0:
                    raise ProtocolError("invalid bulk length")
            end = self._pos + self._bulk_len
            if len(self._buf) < end + 2:
                return None
            if self._buf[end : end + 2] != b"\r\n":
                raise ProtocolError("bulk string is not terminated by CRLF")
            self._args.append(bytes(self._buf[self._pos : end]))
            self._pos = end + 2
            self._bulk_len = None
            self._args_left -= 1

        args, self._args = self._args, []
        self.consumed = self._dropped + self._pos
        return args

    def _read_line(self) -> bytes | None:
        end = self._buf.find(b"\n", self._pos)
        if (end if end >= 0 else len(self._buf)) - self._pos > MAX_LINE:
            raise ProtocolError("too big inline request")
        if end < 0:
            return None
        line = bytes(self._buf[self._pos : end])
        self._pos = end + 1
        return line.removesuffix(b"\r")

    @staticmethod
    def _read_length(line: bytes, limit: int, error: str) -> int:
        value = parse_int(line[1:])
        if value is None or value > limit:
            raise ProtocolError(error)
        return value
