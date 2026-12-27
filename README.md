# 🗝️ mini-redis

**A small, very quick notebook for programs. It says "OK" only after it has written your data down.** It is a
small version of [Redis](https://redis.io) in plain Python, made for learning.

[![Tests](https://github.com/rubak714/mini-redis/actions/workflows/test.yml/badge.svg)](https://github.com/rubak714/mini-redis/actions/workflows/test.yml)
![Python 3.12 to 3.14](docs/badges/python.svg)
![Protocol: Redis RESP2](docs/badges/protocol.svg)
![80 commands](docs/badges/commands.svg)
![Nothing to install](docs/badges/dependencies.svg)
![Tested on Linux, Windows and macOS](docs/badges/systems.svg)
[![License: MIT](docs/badges/license.svg)](LICENSE)

![Live dashboard of the server while a small demo shop is running](docs/screenshots/dashboard.png)

⏱️ **Only one minute?** Read [the real problem](#-the-real-problem-and-who-it-helps), the
[explanation for a 10-year-old](#-how-i-would-explain-it-to-a-10-year-old) and the [results](#-results).

## 🧭 The real problem, and who it helps

Many people use a website at the same moment. The website must be fast, and it must not forget or mix up
anything. That is harder than it sounds:

<table>
<tr><th width="200" align="left">The problem</th><th width="310" align="left">Who has it</th><th width="310" align="left">What this project shows</th></tr>
<tr>
<td><b>The same thing is sold twice</b></td>
<td>Ticket sites, shops, hotels and doctors with online booking</td>
<td>A careless shop sold 1,000 tickets when only 200 existed. The careful way sold <a href="docs/experiments.md#-can-two-people-buy-the-same-last-ticket">exactly 200</a>.</td>
</tr>
<tr>
<td><b>A crash deletes an order</b></td>
<td>Everybody who takes orders or payments</td>
<td>The server was killed 100 times while it was working. <a href="docs/results.md#-crash-drill">Nothing it had confirmed was lost</a>.</td>
</tr>
<tr>
<td><b>The same slow work is done again and again</b></td>
<td>Busy websites, and AI apps that pay for every answer of a model</td>
<td>It can remember an answer for a while and give it again at once. The dashboard shows how often that works.</td>
</tr>
</table>

**The value for a business:** fewer angry customers, fewer lost orders, and less waiting. Companies use the real
Redis for this, and they should. My small version is for learning: it shows how such a tool keeps its promises,
and it checks them with tests.

## 🧒 How I would explain it to a 10-year-old

Imagine a toy shop. The helper in the shop has a **notebook**.

- 📝 You say: "Write down that Ada has 5 stickers." The helper writes it down and says **"OK"**.
- ❓ Later you ask: "How many stickers does Ada have?" The helper looks and says **"5"**. That is very quick.
- ⏰ Some notes are only for today. In the evening, the helper crosses them out.
- 🧸 There is one last teddy bear, and two children want it. The helper talks to **one child at a time**. So
  only one child gets the teddy, and nobody is told something wrong.
- 💡 Suddenly the lights go out! The helper forgets everything. But the notebook is still there. The helper
  reads it again and knows everything.

My project is this helper. The children are computer programs, and the notebook is a file.

**The most important rule:** first write it down, then say "OK". Never the other way around.

## 🎯 What it does

It saves things under a name and gives them back. It also knows lists, rankings, end times and messages. The
normal Redis program `redis-cli` can talk to it:

![A session with redis-cli: a page with an end time, a ranking, a safe sale, a crash, and the data is still there](docs/screenshots/session.png)

<sub>This is the output of a real run, drawn as a picture.</sub>

It understands 80 commands. Here is what each group is good for:

<details>
<summary>📜 Show all 80 commands</summary>

<!-- commands:start -->
<table>
<tr><th width="200" align="left">Group</th><th width="310" align="left">Good for</th><th width="310" align="left">Commands</th></tr>
<tr>
<td><b>Strings</b></td>
<td>One value with a name, for example a saved page or a counter</td>
<td><code>GET</code> <code>SET</code> <code>SETNX</code> <code>SETEX</code> <code>GETDEL</code> <code>MGET</code> <code>MSET</code> <code>STRLEN</code> <code>APPEND</code> <code>INCR</code> <code>DECR</code> <code>INCRBY</code> <code>DECRBY</code></td>
</tr>
<tr>
<td><b>Lists</b></td>
<td>Things in a row, for example jobs that wait</td>
<td><code>LPUSH</code> <code>RPUSH</code> <code>LPOP</code> <code>RPOP</code> <code>LLEN</code> <code>LINDEX</code> <code>LRANGE</code> <code>LTRIM</code></td>
</tr>
<tr>
<td><b>Hashes</b></td>
<td>A small form with fields, for example a customer</td>
<td><code>HSET</code> <code>HGET</code> <code>HMGET</code> <code>HGETALL</code> <code>HLEN</code> <code>HEXISTS</code> <code>HDEL</code> <code>HINCRBY</code></td>
</tr>
<tr>
<td><b>Sets</b></td>
<td>A bag where nothing is in it twice, for example visitors of today</td>
<td><code>SADD</code> <code>SREM</code> <code>SMEMBERS</code> <code>SISMEMBER</code> <code>SCARD</code> <code>SINTER</code> <code>SUNION</code> <code>SDIFF</code> <code>SRANDMEMBER</code> <code>SPOP</code></td>
</tr>
<tr>
<td><b>Sorted sets</b></td>
<td>A ranking, for example the best players</td>
<td><code>ZADD</code> <code>ZREM</code> <code>ZSCORE</code> <code>ZCARD</code> <code>ZRANGE</code> <code>ZRANK</code> <code>ZREVRANK</code> <code>ZINCRBY</code></td>
</tr>
<tr>
<td><b>Keys</b></td>
<td>Find, rename and delete names</td>
<td><code>DEL</code> <code>EXISTS</code> <code>TYPE</code> <code>RENAME</code> <code>KEYS</code> <code>DBSIZE</code> <code>FLUSHDB</code> <code>FLUSHALL</code></td>
</tr>
<tr>
<td><b>End times</b></td>
<td>Forget something by itself after a while</td>
<td><code>EXPIRE</code> <code>PEXPIRE</code> <code>EXPIREAT</code> <code>PEXPIREAT</code> <code>TTL</code> <code>PTTL</code> <code>PERSIST</code></td>
</tr>
<tr>
<td><b>Transactions</b></td>
<td>Do several steps together, or none of them</td>
<td><code>MULTI</code> <code>EXEC</code> <code>DISCARD</code> <code>WATCH</code> <code>UNWATCH</code></td>
</tr>
<tr>
<td><b>Messages</b></td>
<td>Tell everybody who is listening</td>
<td><code>SUBSCRIBE</code> <code>UNSUBSCRIBE</code> <code>PUBLISH</code></td>
</tr>
<tr>
<td><b>Server</b></td>
<td>Say hello, ask how it is doing, tidy the file</td>
<td><code>PING</code> <code>ECHO</code> <code>SELECT</code> <code>HELLO</code> <code>INFO</code> <code>CONFIG</code> <code>COMMAND</code> <code>CLIENT</code> <code>BGREWRITEAOF</code> <code>QUIT</code></td>
</tr>
</table>
<!-- commands:end -->

`SET` understands `EX`, `PX`, `EXAT`, `PXAT`, `NX`, `XX`, `GET` and `KEEPTTL`.

</details>

## 🧩 How it works

Follow the numbers in the picture. They show the way of one `SET`, from the question to the "OK":

![Block diagram: clients, parser, commands, data, end times, log file, and the six steps of one write](docs/diagrams/how-it-works.svg)

There were several ways to build this. Every choice has a good side and a price:

<table>
<tr><th width="200" align="left">What was chosen</th><th width="310" align="left">Why</th><th width="310" align="left">The price</th></tr>
<tr>
<td><a href="docs/decisions/0001-one-thread.md">One helper for everybody</a></td>
<td>Nobody can disturb a command in the middle</td>
<td>One slow command makes everybody wait</td>
</tr>
<tr>
<td><a href="docs/decisions/0002-log-of-commands.md">Write down every change</a></td>
<td>After a crash, the file is read again and everything is back</td>
<td>The file grows and must be tidied up</td>
</tr>
<tr>
<td><a href="docs/decisions/0003-no-expiry-while-loading.md">Forget nothing while reading the file</a></td>
<td>Otherwise an old counter could come back and stay forever</td>
<td>Everything that was forgotten must be written down, too</td>
</tr>
<tr>
<td><a href="docs/decisions/0004-sorted-queue-for-deadlines.md">Sort the end times</a></td>
<td>The server only looks at notes whose time is over</td>
<td>A little more memory for each end time</td>
</tr>
<tr>
<td><a href="docs/decisions/0005-one-trip-for-all.md">One trip to the disk for all</a></td>
<td>More than five times faster with 50 clients</td>
<td>A client that is alone waits a little longer</td>
</tr>
</table>

Want to go deeper? The [architecture](docs/ARCHITECTURE.md) has more diagrams, and
[the protocol](docs/PROTOCOL.md) shows the real bytes on the wire.

## 📊 Results

Every number here comes from a test that anybody can run again:

<table>
<tr><th width="200" align="left">Question</th><th width="310" align="left">Result</th><th width="310" align="left">What it means</th></tr>
<tr>
<td><b>Does it answer like the real Redis?</b></td>
<td>Yes, for about 80,000 random commands</td>
<td>Both got the same commands, and every answer was the same</td>
</tr>
<tr>
<td><b>Does it lose confirmed data in a crash?</b></td>
<td>No, 0 lost in 100 crashes</td>
<td>673,300 counter steps, 168,030 list entries and 33,558 money transfers were checked</td>
</tr>
<tr>
<td><b>Does it sell a ticket twice?</b></td>
<td>Not when the shop uses <code>WATCH</code></td>
<td>200 tickets existed and 200 were sold. Without <code>WATCH</code> it was 1,000</td>
</tr>
<tr>
<td><b>Do the tests notice mistakes?</b></td>
<td>Yes, 8 of 8</td>
<td>Mistakes were put in on purpose. At first <a href="docs/defects/02-the-blind-test.md">one was missed</a></td>
</tr>
<tr>
<td><b>How fast can it read?</b></td>
<td>76,046 per second</td>
<td>The real Redis reached 142,857 on the same computer, so it is about twice as fast</td>
</tr>
<tr>
<td><b>How fast can it save safely?</b></td>
<td>33,870 per second</td>
<td>It was 6,296 before <a href="docs/decisions/0005-one-trip-for-all.md">one improvement</a></td>
</tr>
</table>

Claude measured this on a cloud computer with 4 cores. Other computers give other speeds. More:
[test results](docs/results.md) and [five experiments](docs/experiments.md)

**One picture shows why the careful way matters.** 50 buyers want 10 tickets at the same moment, 20 times in a row:

![Tickets sold when 200 existed: 1,000 with look then sell, 200 with WATCH](docs/diagrams/last-tickets.svg)

Not everything worked at once. These mistakes taught the most:

<table>
<tr><th width="200" align="left">What went wrong</th><th width="310" align="left">How it was found</th><th width="310" align="left">What changed</th></tr>
<tr>
<td><a href="docs/defects/01-the-key-that-died-too-early.md">A note was forgotten in the middle of a command</a></td>
<td>By asking: "What if the time is over right here?"</td>
<td>The clock stands still while a command runs</td>
</tr>
<tr>
<td><a href="docs/defects/02-the-blind-test.md">A test could never fail</a></td>
<td>By putting in mistakes on purpose</td>
<td>A new test uses the file of the real server</td>
</tr>
<tr>
<td><a href="docs/defects/03-the-overtaking-message.md">A message came before its answer</a></td>
<td>By reading the new code again</td>
<td>Messages and answers wait in the same line</td>
</tr>
</table>

**The limits:** there is no password, no limit for memory and no second copy on another computer. A real power
cut was not tested. Please don't keep important data in it. Here is the [full list](docs/LIMITATIONS.md).

## 🧰 Tools I used, and why each one

The server itself needs only Python. The other tools check it:

<table>
<tr><th width="200" align="left">Tool</th><th width="310" align="left">Its job here</th><th width="310" align="left">Why this one</th></tr>
<tr>
<td><a href="https://docs.python.org/3/library/asyncio.html">Python asyncio</a></td>
<td>Talks to many clients at the same time</td>
<td>It comes with Python, so there is nothing to install</td>
</tr>
<tr>
<td><a href="https://redis.io">redis-server</a></td>
<td>Is the teacher: its answer is the right one</td>
<td>Comparing with the original is better than believing my own idea of it</td>
</tr>
<tr>
<td><a href="https://github.com/redis/redis-py">redis-py</a></td>
<td>Plays the buyers in the ticket shop</td>
<td>Real Python programs use it, so the test is close to real life</td>
</tr>
<tr>
<td><a href="https://docs.pytest.org">pytest</a></td>
<td>Runs more than 120 tests</td>
<td>Short to write, and it shows clearly what went wrong</td>
</tr>
<tr>
<td><a href="https://docs.astral.sh/ruff/">Ruff</a></td>
<td>Finds careless mistakes and keeps the code tidy</td>
<td>One quick tool does both jobs</td>
</tr>
<tr>
<td><a href="https://github.com/rubak714/mini-redis/actions">GitHub Actions</a></td>
<td>Runs all checks after every change</td>
<td>It has Linux, Windows and macOS, and everybody can see the result</td>
</tr>
</table>

## 🚀 Try it yourself

You need Python 3.12 or newer. That is all.

```bash
git clone https://github.com/rubak714/mini-redis.git
cd mini-redis
python -m miniredis --aof data.aof        # on some systems: python3
```

Now open a second terminal and say hello. The answer is `PONG`:

```bash
python -m miniredis.wire --send PING
```

**Watch it work.** Start these two, each in its own terminal, and open <http://127.0.0.1:8080>:

```bash
python -m miniredis.dashboard      # the page with the charts
python -m scripts.demo_load        # a small online shop, so that something happens
```

**Run the tests.** [uv](https://docs.astral.sh/uv/) gets the test tools by itself:

```bash
uv run pytest
uv run python -m experiments.last_tickets
```

<details>
<summary>⚙️ Settings, more checks, and the test tools without uv</summary>

These settings go behind `python -m miniredis`:

<table>
<tr><th width="200" align="left">Setting</th><th width="310" align="left">Without it</th><th width="310" align="left">What it does</th></tr>
<tr>
<td><code>--host</code></td>
<td><code>127.0.0.1</code></td>
<td>Where to listen. This one means: only my own computer</td>
</tr>
<tr>
<td><code>--port</code></td>
<td><code>6380</code></td>
<td>The number of the door</td>
</tr>
<tr>
<td><code>--aof FILE</code></td>
<td>Nothing is saved</td>
<td>Writes every change into this file and reads it at the start</td>
</tr>
<tr>
<td><code>--fsync</code></td>
<td><code>everysec</code></td>
<td>When to push changes to the disk: <code>always</code>, <code>everysec</code> or <code>no</code></td>
</tr>
</table>

The two hard checks:

```bash
python -m scripts.crash_drill                  # kills the server again and again
uv run python -m scripts.planted_defects       # puts in mistakes on purpose
```

Without uv, in a virtual environment and with pip 25.1 or newer: `pip install -e . --group dev`

The comparison with the original needs `redis-server` 7.0. It is skipped if that is not installed.

</details>

Something does not work? Here is [help](docs/TROUBLESHOOTING.md).

## 🌱 What I learned and my proof

This part belongs to me, Rubaiya, and nobody else fills it in. My plan is to do the
[seven small adventures](docs/TRY_IT.md) on my own computer. Each one gets the date, my own picture and what
surprised me.

The way to this version, with its wrong turns, is in the [Engineering Footprints](docs/FOOTPRINTS.md).

## 🚧 What is left

- 🧪 **For me:** the seven adventures, and reading the code piece by piece until I can explain it.
- 🔐 **For the server:** a password, a limit for memory and a second copy on another computer.
- ⚡ **To test:** a real power cut.

<details>
<summary>📁 Folders in this repository</summary>

```
miniredis/      the server, the dashboard and the tool that shows the bytes
scripts/        demo shop, crash drill, planted mistakes, badges
experiments/    questions that were tested, with their charts
tests/          automatic tests
docs/           how it works, choices, mistakes, results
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

[Security](SECURITY.md) · [Changes](CHANGELOG.md) · [MIT License](LICENSE)

## 🙋 Who did what, and credit to Claude

I am Rubaiya. I live in Germany, and I am looking for a junior role in AI, machine learning or cloud. I want
to be open about who did what:

<table>
<tr><th width="200" align="left">Part</th><th width="310" align="left">Rubaiya</th><th width="310" align="left">Claude</th></tr>
<tr>
<td><b>Idea and rules</b></td>
<td>Chose the project, asked for more than the basic version, and set the rule to be honest here</td>
<td>Suggested which commands and tools to add</td>
</tr>
<tr>
<td><b>Code and tests</b></td>
<td>Not reviewed yet</td>
<td>Designed and wrote them</td>
</tr>
<tr>
<td><b>Measurements</b></td>
<td>Own runs are still open</td>
<td>Ran them and wrote down the results</td>
</tr>
<tr>
<td><b>Texts and pictures</b></td>
<td>Asked for simple words, equal tables, diagrams and proof</td>
<td>Wrote and drew them</td>
</tr>
</table>

**Thank you, Claude.** Claude is an AI assistant by Anthropic and did most of the building. The
[detailed list](docs/AI_ASSISTANCE.md) changes only when I have really read or run a part.
