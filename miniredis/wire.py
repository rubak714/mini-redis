"""Show the bytes behind a command: python -m miniredis.wire SET name ada

With --send the command also goes to a running server, and the reply is shown.
"""

import argparse
import socket

from .protocol import encode_command

KINDS = {
    b"*": "a list with {} parts",
    b"$": "a text of {} bytes",
    b"+": "a short status",
    b"-": "an error",
    b":": "a number",
}


def explain(data: bytes) -> list[tuple[str, str]]:
    """Split RESP bytes into (bytes as text, meaning) lines."""
    lines, position = [], 0
    while position < len(data):
        end = data.index(b"\r\n", position) + 2
        head = data[position:end]
        kind, rest = head[:1], head[1:-2]
        nothing = kind in b"$*" and rest == b"-1"
        meaning = "nothing (nil)" if nothing else KINDS[kind].format(rest.decode())
        lines.append((show(head), meaning))
        position = end
        if kind == b"$" and not nothing:
            end = position + int(rest) + 2
            lines.append((show(data[position:end]), "the text itself"))
            position = end
    return lines


def show(raw: bytes) -> str:
    return repr(raw)[2:-1]


def read_reply(file) -> bytes:
    line = file.readline()
    if not line:
        raise ConnectionError("the server closed the connection")
    kind, rest = line[:1], line[1:-2]
    if kind == b"$" and rest != b"-1":
        return line + file.read(int(rest) + 2)
    if kind == b"*" and rest != b"-1":
        return line + b"".join(read_reply(file) for _ in range(int(rest)))
    return line


def print_table(title: str, data: bytes) -> None:
    print(f"{title} ({len(data)} bytes)")
    for raw, meaning in explain(data):
        print(f"  {raw:<28} {meaning}")


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="python -m miniredis.wire", description=__doc__)
    parser.add_argument("--send", action="store_true", help="send it to a running server")
    parser.add_argument("--port", type=int, default=6380)
    parser.add_argument("command", nargs=argparse.REMAINDER, help="for example: SET name ada")
    options = parser.parse_args(argv)
    if not options.command:
        parser.error("which command?")
    request = encode_command([word.encode() for word in options.command])
    print_table("request", request)
    if options.send:
        with socket.create_connection(("127.0.0.1", options.port), timeout=5) as connection:
            connection.sendall(request)
            print_table("reply", read_reply(connection.makefile("rb")))


if __name__ == "__main__":
    main()
