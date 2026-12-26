# 📊 Test results

Run by Claude on 26 December 2026, version 1.1.0, on Linux with Python 3.13. GitHub repeats the tests and
both drills on every push.

## Automatic tests

`pytest`: 123 passed, 0 failed.

| Question | How it is tested |
|---|---|
| Does it answer like Redis? | about 80,000 random commands go to this server and to the official Redis 7.0. Every reply must be the same, also every error. Lists without a fixed order are compared without order |
| Do transactions disturb each other correctly? | two clients take turns on both servers, 3 × 10,000 commands |
| Can a command arrive in pieces? | the same stream is cut into pieces of 1, 2, 3, 7 and 1,000 bytes |
| Is half a transaction ever loaded? | the log is cut at every single byte |
| Is confirmed data safe? | `kill -9`, then a restart, for every way to save |
| Can nonsense stop the server? | 300 clients send random bytes and disappear |
| Do real clients work? | the official `redis-cli` and the Python library `redis-py` |
| What happens on a full disk? | the server stops and does not say OK |

On Windows and macOS the comparison with the official server is skipped, because it is not installed there.

## 💥 Crash drill

`python -m scripts.crash_drill --rounds 100` kills the server again and again while four clients write.
A write that got a reply must be there afterwards.

<!-- drill:start -->
| Question | Result |
|---|---:|
| Crashes | 100 |
| Crashes that also left an unfinished command in the log | 52 |
| Crashes shortly after the log was rewritten | 34 |
| Counter steps checked | 673,300 |
| Journal entries checked, in order | 168,030 |
| Money transfers checked | 33,558 |
| Keys with a deadline that had to stay away | 33,634 |
| Slowest start, with the log replayed | 533 ms |
| Confirmed writes lost, or anything else wrong | 0 |
<!-- drill:end -->

A money transfer changes two accounts and a counter. In all rounds, no money appeared or disappeared.

## 🐛 Planted defects

A test that is always green proves nothing. `python -m scripts.planted_defects` puts one mistake at a time into a copy of the code:

| Planted defect | Noticed by | |
|---|---|---|
| The reply is sent before the change is written | crash drill | ✅ noticed |
| A transaction is written without its MULTI and EXEC | tests/test_persistence.py | ✅ noticed |
| Deadlines already count while the log is replayed | tests/test_persistence.py | ✅ noticed |
| An expired key is not written to the log | tests/test_persistence.py | ✅ noticed |
| A new deadline does not replace the old one in the queue | tests/test_store.py | ✅ noticed |
| One network read is treated as one whole command | tests/test_protocol.py | ✅ noticed |
| WATCH does not see changes of other clients | tests/test_conformance.py | ✅ noticed |
| Numbers may grow beyond 64 bits | tests/test_conformance.py | ✅ noticed |

The second one was **missed** in the first run. What was wrong with the test:
[the test that wrote its own answer](defects/02-the-blind-test.md)

## Not tested

- a real power cut. The drill kills the program, not the computer
- more than 50 clients at the same time
- data larger than the memory
- days without a restart
