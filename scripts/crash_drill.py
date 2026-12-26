"""Kill the server again and again while clients are writing, and look for lost data.

    python -m scripts.crash_drill --rounds 100

Every round starts the server on the same log, checks the data of the last round,
lets four kinds of traffic run, and then kills the process without a warning.
Half of the rounds also leave an unfinished command at the end of the log, as a
crash of the whole computer could.

A reply is a promise. So a write with a reply must be there after the restart. A
write without a reply may be there or not, but never in part.
"""

import argparse
import random
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from miniredis.protocol import encode_command
from miniredis.wire import read_reply

ROOT = Path(__file__).resolve().parent.parent
MONEY = 1000


class Client:
    def __init__(self, port):
        self.socket = socket.create_connection(("127.0.0.1", port), timeout=10)
        self.file = self.socket.makefile("rb")

    def ask(self, *commands):
        encoded = [encode_command([str(part).encode() for part in c]) for c in commands]
        self.socket.sendall(b"".join(encoded))
        return [read_reply(self.file) for _ in commands]

    def number(self, *command) -> int:
        reply = self.ask(command)[0]
        found = re.search(rb"(-?\d+)\r\n$", reply)
        return int(found[1]) if found and reply != b"$-1\r\n" else 0


class Drill:
    def __init__(self, folder: Path, seed: int):
        self.log = folder / "drill.aof"
        self.random = random.Random(seed)
        self.confirmed = {"counter": 0, "journal": 0, "transfers": 0}
        self.sent = dict(self.confirmed)
        self.ghosts = self.rewrites = self.torn = self.load_ms = 0
        self.problems: list[str] = []

    def start(self):
        started = time.perf_counter()
        self.server = subprocess.Popen(
            [sys.executable, "-m", "miniredis", "--port", "0", "--aof", str(self.log)],
            stderr=subprocess.PIPE,
            text=True,
            cwd=ROOT,
        )
        for line in self.server.stderr:
            if match := re.search(r"Ready .*:(\d+)", line):
                self.load_ms = max(self.load_ms, 1000 * (time.perf_counter() - started))
                return int(match[1])
        raise SystemExit("the server did not start again: " + line)

    def check(self, port):
        client = Client(port)
        for name, command in {
            "counter": ("GET", "counter"),
            "journal": ("LLEN", "journal"),
            "transfers": ("GET", "transfers"),
        }.items():
            found = client.number(*command)
            if not self.confirmed[name] <= found <= self.sent[name]:
                self.problems.append(
                    f"{name}: {found} found, but {self.confirmed[name]} were confirmed "
                    f"and {self.sent[name]} were sent"
                )
            self.confirmed[name] = self.sent[name] = found
        entries = re.findall(
            rb"\r\n(\d+)(?=\r\n(?:\$|$))", client.ask(("LRANGE", "journal", 0, -1))[0]
        )
        if [int(entry) for entry in entries] != list(range(1, self.confirmed["journal"] + 1)):
            self.problems.append("journal: an entry is missing, doubled or in the wrong place")
        money = client.number("GET", "account:a") + client.number("GET", "account:b")
        if money != MONEY:
            self.problems.append(f"accounts: {money} instead of {MONEY}")
        time.sleep(0.15)  # longer than any deadline of the ghosts
        if client.ask(("KEYS", "ghost:*"))[0] != b"*0\r\n":
            self.problems.append("ghosts: an expired key came back")

    def count(self, client):
        self.sent["counter"] += 20
        client.ask(*[("INCR", "counter")] * 20)
        self.confirmed["counter"] += 20

    def write_journal(self, client):
        first = self.sent["journal"] + 1
        self.sent["journal"] += 5
        client.ask(*(("RPUSH", "journal", number) for number in range(first, first + 5)))
        self.confirmed["journal"] += 5

    def move_money(self, client):
        amount = self.random.randint(-50, 50)
        self.sent["transfers"] += 1
        client.ask(
            ("MULTI",),
            ("DECRBY", "account:a", amount),
            ("INCRBY", "account:b", amount),
            ("INCR", "transfers"),
            ("EXEC",),
        )
        self.confirmed["transfers"] += 1

    def leave_ghosts(self, client):
        self.ghosts += 1
        key = f"ghost:{self.ghosts}"
        client.ask(("SET", key, 1, "PX", self.random.randint(5, 100)), ("INCR", key))

    def traffic(self, port, action):
        client = Client(port)
        try:
            while True:
                action(client)
        except (OSError, ValueError):
            pass  # the server has been killed

    def round(self):
        port = self.start()
        if self.log.stat().st_size == 0:
            Client(port).ask(("MSET", "account:a", MONEY, "account:b", 0))
        self.check(port)
        actions = [self.count, self.write_journal, self.move_money, self.leave_ghosts]
        threads = [threading.Thread(target=self.traffic, args=(port, a)) for a in actions]
        for thread in threads:
            thread.start()
        time.sleep(self.random.uniform(0.02, 0.2))
        if self.random.random() < 0.3:
            self.rewrites += 1
            Client(port).ask(("BGREWRITEAOF",))
            time.sleep(self.random.uniform(0, 0.03))
        self.server.kill()
        self.server.wait()
        self.server.stderr.close()
        for thread in threads:
            thread.join()
        if self.random.random() < 0.5:
            self.torn += 1
            whole = b"".join(map(encode_command, [[b"MULTI"], [b"INCRBY", b"account:a", b"7"]]))
            with self.log.open("ab") as file:
                file.write(whole[: self.random.randint(1, len(whole))])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=100)
    parser.add_argument("--seed", type=int, default=1)
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        drill = Drill(Path(folder), options.seed)
        for _ in range(options.rounds):
            drill.round()
        drill.check(drill.start())
        drill.server.kill()
        drill.server.wait()
    rows = {
        "Crashes": options.rounds,
        "Crashes that also left an unfinished command in the log": drill.torn,
        "Crashes shortly after the log was rewritten": drill.rewrites,
        "Counter steps checked": drill.confirmed["counter"],
        "Journal entries checked, in order": drill.confirmed["journal"],
        "Money transfers checked": drill.confirmed["transfers"],
        "Keys with a deadline that had to stay away": drill.ghosts,
        "Slowest start, with the log replayed": f"{drill.load_ms:.0f} ms",
        "Confirmed writes lost, or anything else wrong": len(drill.problems),
    }
    print("| Question | Result |\n|---|---:|")
    for name, value in rows.items():
        print(f"| {name} | {value:,} |" if isinstance(value, int) else f"| {name} | {value} |")
    for problem in drill.problems:
        print("PROBLEM", problem, file=sys.stderr)
    return 1 if drill.problems else 0


if __name__ == "__main__":
    sys.exit(main())
