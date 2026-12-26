"""Play a small online shop, so that there is something to see on the dashboard.

    python -m scripts.demo_load --seconds 60

Visitors look at products (a cache with a deadline), fill a basket (hash), are
counted (set), and the best sellers are kept in a leaderboard (sorted set).
"""

import argparse
import math
import random
import socket
import time

from miniredis.protocol import encode_command
from miniredis.wire import read_reply

PRODUCTS = 3000


class Shop:
    def __init__(self, port: int):
        self.connection = socket.create_connection(("127.0.0.1", port))
        self.file = self.connection.makefile("rb")

    def ask(self, *commands):
        """Send several commands at once and wait for all replies."""
        encoded = [encode_command([str(part).encode() for part in c]) for c in commands]
        self.connection.sendall(b"".join(encoded))
        return [read_reply(self.file) for _ in commands]

    def visit(self, visitor: int) -> None:
        # Some products are popular and most are not, as in a real shop.
        products = {int(PRODUCTS ** random.random()) for _ in range(5)}
        pages = self.ask(*(("GET", f"page:{product}") for product in products))
        missing = [p for p, page in zip(products, pages) if page == b"$-1\r\n"]
        if missing:
            seconds = random.randint(5, 30)
            self.ask(*(("SET", f"page:{p}", "x" * 400, "EX", seconds) for p in missing))
        self.ask(("SADD", "visitors", visitor), ("INCR", "views"))
        if random.random() < 0.3:
            product = random.choice(list(products))
            basket = f"basket:{visitor}"
            self.ask(("HINCRBY", basket, product, 1), ("EXPIRE", basket, 20))
            self.ask(
                ("MULTI",), ("ZINCRBY", "bestsellers", 1, product), ("INCR", "sold"), ("EXEC",)
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=6380)
    parser.add_argument("--seconds", type=float, default=60)
    options = parser.parse_args()
    shop, started = Shop(options.port), time.monotonic()
    while (passed := time.monotonic() - started) < options.seconds:
        shop.visit(random.randrange(20_000))
        time.sleep(0.0015 * (1.2 + math.sin(passed / 6)))  # busy and quiet times


if __name__ == "__main__":
    main()
