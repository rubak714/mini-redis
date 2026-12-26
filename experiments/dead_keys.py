"""How long do expired keys stay in memory when nobody reads them?

    python -m experiments.dead_keys

Compares two ways to find them. Redis describes the first one in the
documentation of EXPIRE: ten times per second, test 20 random keys that have a
deadline, and start again at once if more than a quarter of them had expired.
The second one is the queue of this project, sorted by deadline.

This is a small model with a made-up clock, not a measurement of Redis itself.
"""

import random

from experiments.chart import bars, table
from miniredis.store import Store

KEYS = 100_000
CHECKS = 600  # one minute


def sampling(dead_share: float) -> int:
    """Expired keys that are left after one minute of random samples."""
    rng = random.Random(1)
    alive, dead = round(KEYS * (1 - dead_share)), round(KEYS * dead_share)
    for _ in range(CHECKS):
        expired = 20
        while expired > 5:
            expired = sum(rng.random() < dead / (alive + dead) for _ in range(20))
            dead -= min(expired, dead)
    return dead


def queue(dead_share: float) -> int:
    now = 0
    store = Store(lambda: now)
    for number in range(KEYS):
        key = b"%d" % number
        store.set(key, b"")
        store.expire_at(key, 1 if number < KEYS * dead_share else 10**9)
    for now in range(100, 100 * CHECKS + 1, 100):  # noqa: B007
        store.sweep(10_000)
    return store.expiring - round(KEYS * (1 - dead_share))


def main() -> None:
    rows, chart = [], []
    for share in (0.05, 0.2, 0.5, 0.9):
        results = [sampling(share), queue(share)]
        rows.append([f"{round(KEYS * share):,}", *results])
        chart.append((f"{round(KEYS * share):,} expired at once", "random samples", results[0]))
        chart.append(("", "sorted queue", results[1]))
    table(["Of 100,000 keys, expired at once", "Left: random samples", "Left: sorted queue"], rows)
    bars(
        "dead-keys",
        "Expired keys that are still in memory after one minute",
        "100,000 keys with a deadline, nobody reads them. A model, not a measurement of Redis",
        chart,
        lambda value: f"{value:,.0f}",
    )


if __name__ == "__main__":
    main()
