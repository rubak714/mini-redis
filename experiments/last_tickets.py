"""Can two people buy the same last ticket?

    python -m experiments.last_tickets        (needs the test tools, see the README)

50 buyers want 10 tickets at the same moment. They use redis-py, the usual Redis
client for Python, like a real shop would. The careless shop looks and then sells.
The careful shop asks the server to stop the sale if somebody else was faster.
"""

import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import redis

from experiments.chart import bars, table

TICKETS, BUYERS, ROUNDS = 10, 50, 20
PAUSE = 0.002  # a real shop also does something between looking and selling


def careless(shop: redis.Redis) -> bool:
    left = int(shop.get("tickets"))
    if left == 0:
        return False
    time.sleep(PAUSE)
    shop.set("tickets", left - 1)
    return True


def careful(shop: redis.Redis) -> bool:
    with shop.pipeline() as sale:
        while True:
            sale.watch("tickets")
            if int(sale.get("tickets")) == 0:
                return False
            time.sleep(PAUSE)
            sale.multi()
            sale.decr("tickets")
            try:
                sale.execute()
                return True
            except redis.WatchError:
                pass  # somebody was faster, so look again


def sell(port: int, buy) -> int:
    """How many buyers were told that they have a ticket."""
    start = Barrier(BUYERS)

    def buyer(_) -> bool:
        with redis.Redis(port=port, protocol=2) as shop:
            shop.ping()
            start.wait()
            return buy(shop)

    with redis.Redis(port=port, protocol=2) as shop:
        shop.set("tickets", TICKETS)
    with ThreadPoolExecutor(BUYERS) as people:
        return sum(people.map(buyer, range(BUYERS)))


def main() -> None:
    port = 6399
    server = subprocess.Popen([sys.executable, "-m", "miniredis", "--port", str(port)])
    try:
        time.sleep(1)
        rows, chart = [], []
        for name, buy in (("look, then sell", careless), ("WATCH, then sell", careful)):
            sold = [sell(port, buy) for _ in range(ROUNDS)]
            rows.append([name, TICKETS * ROUNDS, sum(sold), sum(s > TICKETS for s in sold)])
            chart.append((name, "sold", sum(sold)))
    finally:
        server.terminate()
        server.wait()
    table(["Shop", "Tickets that existed", "Tickets sold", f"Rounds of {ROUNDS} gone wrong"], rows)
    bars(
        "last-tickets",
        f"Tickets sold, when only {TICKETS * ROUNDS} existed",
        f"{ROUNDS} rounds, each with {BUYERS} buyers for {TICKETS} tickets",
        chart,
        lambda value: f"{value:,.0f}",
    )


if __name__ == "__main__":
    main()
