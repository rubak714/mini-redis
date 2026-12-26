"""Is one network read one command?

    python -m experiments.one_read

A naive server reads once and treats what it gets as one command. This sends 200
commands over a real connection in four ways and counts how many the naive server
and the real parser understand.
"""

import socket
import threading
import time

from experiments.chart import bars, table
from miniredis.protocol import ProtocolError, RequestParser, encode_command

COMMANDS = 200
READ_SIZE = 64 * 1024


def receive(style, commands, pause: float) -> int:
    """Send the packets, read them back with one style, count the right commands."""
    listener = socket.create_server(("127.0.0.1", 0))
    sender = socket.create_connection(listener.getsockname())
    receiver, _ = listener.accept()

    def send():
        for packet in commands:
            sender.sendall(b"".join(map(encode_command, packet)))
            time.sleep(pause)
        sender.close()

    threading.Thread(target=send).start()
    expected = [command for packet in commands for command in packet]
    found = style(receiver)
    receiver.close()
    listener.close()
    return sum(1 for command in found if command in expected)


def naive(connection) -> list:
    found = []
    while data := connection.recv(READ_SIZE):
        parser = RequestParser(allow_inline=False)  # forgets everything between two reads
        parser.feed(data)
        try:
            command = parser.next_command()
        except ProtocolError:
            continue
        if command:
            found.append(command)
    return found


def careful(connection) -> list:
    found, parser = [], RequestParser(allow_inline=False)
    while data := connection.recv(READ_SIZE):
        parser.feed(data)
        while command := parser.next_command():
            found.append(command)
    return found


def packets(per_packet: int, size: int) -> list:
    commands = [[b"SET", b"%d" % i, b"x" * size] for i in range(COMMANDS)]
    return [commands[i : i + per_packet] for i in range(0, COMMANDS, per_packet)]


def main() -> None:
    cases = {
        "small, one by one": (packets(1, 10), 0.002),
        "small, 10 per packet": (packets(10, 10), 0.002),
        "small, all at once": (packets(COMMANDS, 10), 0),
        "100 KB each, one by one": (packets(1, 100_000), 0.002),
    }
    rows, chart = [], []
    for name, (commands, pause) in cases.items():
        results = [receive(style, commands, pause) for style in (naive, careful)]
        rows.append([name, *results])
        chart.append((name, "one read = one command", results[0]))
        chart.append(("", "the parser of this project", results[1]))
    header = ["How 200 commands were sent", "Naive server understands", "This parser understands"]
    table(header, rows)
    bars(
        "one-read",
        "One network read is not one command",
        "Commands understood, out of 200",
        chart,
        lambda value: f"{value:.0f}",
    )


if __name__ == "__main__":
    main()
