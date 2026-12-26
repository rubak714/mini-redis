"""What do pipelining and saving cost or bring? Needs redis-benchmark and redis-server.

    python -m experiments.speed

Every number is the middle one of three runs, because single runs vary a lot.
"""

import csv
import io
import re
import statistics
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from experiments.chart import bars, table

RUNS = 3


@contextmanager
def server(*options, official=False):
    if official:
        command = ["redis-server", "--port", "6399", "--save", "", *options]
        process = subprocess.Popen(command, stdout=subprocess.DEVNULL)
        time.sleep(0.5)
    else:
        command = [sys.executable, "-m", "miniredis", "--port", "6399", *options]
        process = subprocess.Popen(command, stderr=subprocess.PIPE, text=True)
        for line in process.stderr:
            if re.search("Ready", line):
                break
    try:
        yield
    finally:
        process.terminate()
        process.wait()


def measure(test: str, depth: int, requests: int) -> tuple[int, float]:
    """Requests per second, and the time that 99 of 100 requests stay below."""
    command = ["redis-benchmark", "-p", "6399", "-t", test, "-n", str(requests), "-r", "100000"]
    command += ["-c", "50", "-P", str(depth), "--csv"]
    runs = []
    for _ in range(RUNS):
        output = subprocess.run(command, capture_output=True, text=True, check=True).stdout
        row = next(csv.DictReader(io.StringIO(output[output.index('"test"') :])))
        runs.append((float(row["rps"]), float(row["p99_latency_ms"])))
    return round(statistics.median(r for r, _ in runs)), statistics.median(p for _, p in runs)


def pipelining() -> None:
    depths = (1, 4, 16, 64)
    results = []
    for official in (False, True):
        with server(official=official):
            factor = 5 if official else 1
            results.append([measure("get", d, factor * 40_000 * min(d, 4))[0] for d in depths])
    rows = [[f"{d}", *speeds] for d, *speeds in zip(depths, *results)]
    table(["GET commands per packet", "mini-redis, per second", "Redis 7.0, per second"], rows)
    bars(
        "pipelining",
        "More commands per packet, more commands per second",
        "GET with 50 clients on mini-redis",
        [(f"{d} per packet", "mini-redis", speed) for d, speed in zip(depths, results[0])],
        lambda value: f"{value:,.0f}",
    )


def saving() -> None:
    rows = []
    with tempfile.TemporaryDirectory() as folder:
        for name, fsync in {
            "not at all": None,
            "leave it to the system (no)": "no",
            "force to disk every second": "everysec",
            "force to disk before replying": "always",
        }.items():
            log = Path(folder) / f"{fsync}.aof"
            options = ["--aof", str(log), "--fsync", fsync] if fsync else []
            with server(*options):
                rows.append([name, *measure("set", 1, 40_000)])
    table(["Saving", "SET per second", "99 of 100 replies within (ms)"], rows)
    bars(
        "saving",
        "The price of saving",
        "SET with 50 clients, one command per packet",
        [(name, "mini-redis", speed) for name, speed, _ in rows],
        lambda value: f"{value:,.0f}",
    )


if __name__ == "__main__":
    pipelining()
    print()
    saving()
