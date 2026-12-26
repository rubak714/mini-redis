# 🗝️ mini-redis

**What really happens between typing `SET` and seeing `OK`?** A small Redis-compatible server in plain
Python. The official `redis-cli` connects to it, it survives `kill -9`, and there is nothing to install.

[![Tests](https://github.com/rubak714/mini-redis/actions/workflows/test.yml/badge.svg)](https://github.com/rubak714/mini-redis/actions/workflows/test.yml)
![Python 3.12 to 3.14](https://img.shields.io/badge/python-3.12%20to%203.14-3776AB?logo=python&logoColor=white)
![Redis protocol RESP2](https://img.shields.io/badge/protocol-RESP2-DC382D?logo=redis&logoColor=white)
![80 commands](https://img.shields.io/badge/commands-80-6D28D9)
![No dependencies](https://img.shields.io/badge/dependencies-0-0F766E)
![Linux, Windows, macOS](https://img.shields.io/badge/tested%20on-Linux%20%7C%20Windows%20%7C%20macOS-D97706)
![More than 120 tests](https://img.shields.io/badge/tests-120%2B%20passing-0aac23)
[![License: MIT](https://img.shields.io/badge/license-MIT-BE185D)](LICENSE)

![Live dashboard of the server while a small demo shop is running](docs/screenshots/dashboard.png)

> [!IMPORTANT]
> **This is a project for learning, not a database for production.** An AI assistant wrote most of it, and
> I say [exactly which parts](docs/AI_ASSISTANCE.md).

⏱️ **In a hurry?** Look at the [results](#-results), one [real defect](docs/defects/01-the-key-that-died-too-early.md)
and the [experiments](docs/experiments.md).

| 🔎 Understand | 🛠️ Use | ✅ Check |
|---|---|---|
| [The problem](#-the-problem) | [Start it](#-start-it) | [Results](#-results) |
| [How it works](#-how-it-works) | [Commands](#-commands) | [Tests](#-tests) |
| [The protocol](docs/PROTOCOL.md) | [Dashboard](#-dashboard) | [What went wrong](#-what-went-wrong-on-the-way) |
| [Decisions](#-decisions-and-their-price) | [Seven adventures](docs/TRY_IT.md) | [Limits](#-limits-and-next-steps) |
| [Engineering Footprints](#-rubaiyas-engineering-footprints) | [Troubleshooting](docs/TROUBLESHOOTING.md) | [Security](SECURITY.md) |

## 🧭 The problem

A key-value store sounds like a dictionary with a network cable. Four things make it interesting:

- The network delivers **bytes, not commands**. One read can hold half a command or fifty of them.
- **"OK" is a promise.** Whoever got it can expect the data to be there after a crash.
- **Time** changes data, although nobody sent a command.
- **Many clients** change the same data at the same moment.

**Goals:** speak the real protocol, never lose a confirmed change when the program crashes, answer exactly
like the official server, and measure instead of guessing.

**Not a goal:** replacing Redis.

## 🧩 How it works

![Block diagram: clients, parser, commands, data, deadlines, log file, and the six steps of one write](docs/diagrams/how-it-works.svg)

More diagrams, for loading, expiry and transactions: [architecture](docs/ARCHITECTURE.md)

## 🚀 Start it

It needs Python 3.12 or newer, and nothing else.

```bash
git clone https://github.com/rubak714/mini-redis.git
cd mini-redis
python -m miniredis --aof data.aof        # on some systems: python3
```

In a second terminal, with `redis-cli` (`sudo apt install redis-tools` or `brew install redis`):

```bash
redis-cli -p 6380 ping
```

Without `redis-cli`: `python -m miniredis.wire --send PING`

![A session with redis-cli: a page with a deadline, a leaderboard, a transaction, a crash, and the data is still there](docs/screenshots/session.png)

<sub>The output of a real session, drawn as a picture.</sub>

| Option | Normal value | Meaning |
|---|---|---|
| `--host` | `127.0.0.1` | where to listen |
| `--port` | `6380` | the port |
| `--aof FILE` | off | save every change to this file and load it at the start |
| `--fsync` | `everysec` | when to force changes to the disk: `always`, `everysec` or `no` |

## 📈 Dashboard

```bash
python -m miniredis.dashboard      # then open http://127.0.0.1:8080
python -m scripts.demo_load        # a small online shop, so that something happens
```

The page is an ordinary client that asks for `INFO` once per second. It also has a
[dark version](docs/screenshots/dashboard-dark.png).

## 📡 Look at the bytes

![The bytes of SET and GET, explained line by line](docs/screenshots/wire.png)

`python -m miniredis.wire --send SET name ada` shows what is really sent: [the protocol](docs/PROTOCOL.md)

## 📊 Results

| Question | Result |
|---|---|
| Random commands with the same reply as the official Redis 7.0 | about 80,000, all of them |
| Crashes with `kill -9` while clients were writing | 100 |
| Confirmed changes that were lost | 0 of 673,300 counter steps, 168,030 list entries and 33,558 money transfers |
| Planted defects that a check noticed | 8 of 8, [after one was missed](docs/defects/02-the-blind-test.md) |
| `GET` per second with 50 clients | 76,046, the official Redis 142,857 |
| `SET` per second, on the disk before the reply | 33,870, before an [improvement](docs/decisions/0005-one-trip-for-all.md) 6,296 |

Claude measured this on a cloud computer with 4 cores, and other computers will give other speeds. Everything can be
repeated: [test results](docs/results.md) and [experiments](docs/experiments.md)

The picture that explains why the parser exists. A simple server treats every read as one command, and that
works, but only while somebody types slowly:

![Commands understood out of 200: 200, 20, 1 and 0 with the simple way, always 200 with this parser](docs/diagrams/one-read.svg)

## 🧪 Tests

| Level | What it checks | Command |
|---|---|---|
| Automatic | parser, data, log, network, `redis-cli`, `redis-py`, links in the documents | `uv run pytest` |
| Comparison | the same random commands for this server and the official one | part of `pytest`, needs `redis-server` 7.0 |
| Crash drill | nothing confirmed is lost | `python -m scripts.crash_drill` |
| Planted defects | do the tests notice mistakes? | `uv run python -m scripts.planted_defects` |

[uv](https://docs.astral.sh/uv/) installs the test tools by itself. With pip 25.1 or newer, in a virtual environment:
`pip install -e . --group dev`. GitHub runs all of it on every push.

## 📜 Commands

<!-- commands:start -->
| Type | Commands |
|---|---|
| Strings | `GET` `SET` `SETNX` `SETEX` `GETDEL` `MGET` `MSET` `STRLEN` `APPEND` `INCR` `DECR` `INCRBY` `DECRBY` |
| Lists | `LPUSH` `RPUSH` `LPOP` `RPOP` `LLEN` `LINDEX` `LRANGE` `LTRIM` |
| Hashes | `HSET` `HGET` `HMGET` `HGETALL` `HLEN` `HEXISTS` `HDEL` `HINCRBY` |
| Sets | `SADD` `SREM` `SMEMBERS` `SISMEMBER` `SCARD` `SINTER` `SUNION` `SDIFF` `SRANDMEMBER` `SPOP` |
| Sorted sets | `ZADD` `ZREM` `ZSCORE` `ZCARD` `ZRANGE` `ZRANK` `ZREVRANK` `ZINCRBY` |
| Keys | `DEL` `EXISTS` `TYPE` `RENAME` `KEYS` `DBSIZE` `FLUSHDB` `FLUSHALL` |
| Deadlines | `EXPIRE` `PEXPIRE` `EXPIREAT` `PEXPIREAT` `TTL` `PTTL` `PERSIST` |
| Transactions | `MULTI` `EXEC` `DISCARD` `WATCH` `UNWATCH` |
| Messages | `SUBSCRIBE` `UNSUBSCRIBE` `PUBLISH` |
| Server | `PING` `ECHO` `SELECT` `HELLO` `INFO` `CONFIG` `COMMAND` `CLIENT` `BGREWRITEAOF` `QUIT` |
<!-- commands:end -->

`SET` understands `EX`, `PX`, `EXAT`, `PXAT`, `NX`, `XX`, `GET` and `KEEPTTL`.

## 👣 Rubaiya's Engineering Footprints

The way here, with its wrong turns. The [whole page](docs/FOOTPRINTS.md) takes five minutes.

| | |
|---|---|
| 🌱 **Questions before code** | Is one network read one command? [200 of 200 by hand, 1 of 200 in one packet](docs/experiments.md#-is-one-network-read-one-command) |
| 🏛️ **The failure museum** | three defects, and before each discovery everything was green |
| 🌩️ **What if everything breaks?** | crash, cut, nonsense, full disk, and one case that is not tested |
| 🏢 **If this were a company's infrastructure** | five steps before anybody could trust it, in order |

## 🧠 Decisions and their price

| Decision | Why | The price |
|---|---|---|
| [One thread](docs/decisions/0001-one-thread.md) | no command can be interrupted, so nothing needs a lock | a slow command makes everybody wait |
| [Save a log of commands](docs/decisions/0002-log-of-commands.md) | nothing confirmed is lost in a crash | the log has to be shortened |
| [Nothing expires while loading](docs/decisions/0003-no-expiry-while-loading.md) | otherwise a dead counter comes back and stays forever | every expiry must be written down |
| [A sorted queue for deadlines](docs/decisions/0004-sorted-queue-for-deadlines.md) | the server only touches keys that are due | extra memory for each deadline |
| [One trip to the disk for all](docs/decisions/0005-one-trip-for-all.md) | more than five times faster with 50 clients | a client that is alone waits longer |

## 🐞 What went wrong on the way

| Defect | How it was found | What changed |
|---|---|---|
| A key could [expire in the middle of a command](docs/defects/01-the-key-that-died-too-early.md), and the log refused to load | asking "what if the time runs out right here?" | the clock stands still while a command runs |
| A test [could not notice](docs/defects/02-the-blind-test.md) a missing transaction marker | planting defects on purpose | a new test uses the log of the real server |
| A message [overtook](docs/defects/03-the-overtaking-message.md) the answer to `SUBSCRIBE` | reading the new code again | messages and replies take the same way |

The other ones: [all defects](docs/defects/README.md)

## 🏭 What it has to do with real work

| In this project | In a company |
|---|---|
| "OK" only after saving | any system that takes orders or payments |
| Log, loading, unfinished end | how databases recover after a crash |
| Cache with a deadline and hit rate | making a slow website fast |
| Crash drill and planted defects | checking a safety net before somebody falls |
| Dashboard and troubleshooting tree | daily work in operations |

## 🚧 Limits and next steps

The most important limits: no password, no limit for memory, and no second copy on another computer. The
[full list](docs/LIMITATIONS.md) also says what real use would need.

My next steps are the [seven adventures](docs/TRY_IT.md) on my own computer. A picture of my own run gets
its place there when I have done it.

<details>
<summary>📁 Folders in this repository</summary>

```
miniredis/      the server, the dashboard and the tool for the bytes
scripts/        demo shop, crash drill, planted defects
experiments/    questions that were tested, with their charts
tests/          automatic tests
docs/           architecture, protocol, decisions, defects, results
```

</details>

<details>
<summary>📖 Sources</summary>

- [Redis protocol specification](https://redis.io/docs/latest/develop/reference/protocol-spec/)
- [Redis documentation of EXPIRE](https://redis.io/docs/latest/commands/expire/)
- [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [asyncio streams](https://docs.python.org/3/library/asyncio-stream.html)
- [Coding guidelines in CLAUDE.md](https://github.com/multica-ai/andrej-karpathy-skills)

</details>

[MIT License](LICENSE)

## 🙋 Who made this

I am Rubaiya. I have a Master's degree in the IT domain, I am based in Germany, and I am interested in
machine learning and IT infrastructure. I chose this project, asked for more than the basic version, and
set the rule to be open about who did what.

**Claude**, an AI assistant by Anthropic, designed and wrote the code, the tests and the first version of
the documents, and ran the measurements. What I have personally run and reviewed is recorded in
[who did what](docs/AI_ASSISTANCE.md).
