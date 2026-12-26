"""Plant one defect at a time in a copy of the code, and see whether a check notices.

    python -m scripts.planted_defects

A check that is always green proves nothing. Every defect here is a mistake that
is easy to make, so the tests or the crash drill have to turn red.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"]
DRILL = [sys.executable, "-m", "scripts.crash_drill", "--rounds", "8"]

# what goes wrong, file, right code, wrong code, the check that has to notice
DEFECTS = [
    (
        "The reply is sent before the change is written",
        "server.py",
        "                self.aof.flush()\n            except",
        "                pass\n            except",
        DRILL,
    ),
    (
        "A transaction is written without its MULTI and EXEC",
        "server.py",
        '[(b"MULTI",), *changes, (b"EXEC",)]',
        "changes",
        [*TESTS, "tests/test_persistence.py"],
    ),
    (
        "Deadlines already count while the log is replayed",
        "aof.py",
        "db.loading = True",
        "db.loading = False",
        [*TESTS, "tests/test_persistence.py"],
    ),
    (
        "An expired key is not written to the log",
        "store.py",
        '        self.log(b"DEL", key)',
        "        pass",
        [*TESTS, "tests/test_persistence.py"],
    ),
    (
        "A new deadline does not replace the old one in the queue",
        "store.py",
        "if self._deadlines.get(key) == deadline:",
        "if key in self._deadlines:",
        [*TESTS, "tests/test_store.py"],
    ),
    (
        "One network read is treated as one whole command",
        "protocol.py",
        "        if self._pos:\n            del self._buf[: self._pos]",
        "        if self._buf:\n            self._pos = len(self._buf)\n"
        "            del self._buf[:]",
        [*TESTS, "tests/test_protocol.py"],
    ),
    (
        "WATCH does not see changes of other clients",
        "server.py",
        "client.watch_broken = True",
        "pass",
        [*TESTS, "tests/test_conformance.py", "-k", "two_clients"],
    ),
    (
        "Numbers may grow beyond 64 bits",
        "commands/registry.py",
        "if not INT64_MIN <= total <= INT64_MAX:",
        "if False:",
        [*TESTS, "tests/test_conformance.py"],
    ),
]


def noticed(defect) -> bool:
    """True if the check turns red with the defect. It must be green without it."""
    name, file, right, wrong, check = defect
    healthy = run(check, name, file, right, right)
    if healthy != 0:
        raise SystemExit(f"the check for {name!r} fails even without the defect")
    return run(check, name, file, right, wrong) != 0


def run(check, name, file, right, wrong) -> int:
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "copy"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".*", "docs", "__pycache__"))
        path = copy / "miniredis" / file
        source = path.read_text(encoding="utf-8")
        if right not in source:
            raise SystemExit(f"cannot plant {name!r}: the code has changed")
        path.write_text(source.replace(right, wrong), encoding="utf-8")
        environment = {**os.environ, "PYTHONPATH": str(copy)}
        return subprocess.run(
            check, cwd=copy, env=environment, capture_output=True, timeout=120
        ).returncode


def main() -> int:
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(noticed, DEFECTS))
    print("| Planted defect | Noticed by | |\n|---|---|---|")
    for (name, _, _, _, check), found in zip(DEFECTS, results):
        who = "crash drill" if check is DRILL else next(p for p in check if p.startswith("tests/"))
        print(f"| {name} | {who} | {'✅ noticed' if found else '❌ missed'} |")
    print(f"\n{sum(results)} of {len(results)} noticed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
