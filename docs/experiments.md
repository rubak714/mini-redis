# 🔬 Experiments

Five questions, each with a tempting answer and a measured one. Claude ran them on 26 and 27 December 2026 on a
cloud computer with 4 cores and Python 3.13. Other computers give other speeds.

## 📦 Is one network read one command?

**Tempting answer:** yes, it works every time I type something.

| How 200 commands were sent | Naive server understands | This parser understands |
|---|---:|---:|
| small, one by one | 200 | 200 |
| small, 10 per packet | 20 | 200 |
| small, all at once | 1 | 200 |
| 100 KB each, one by one | 0 | 200 |

Typing by hand is the first line, the only one where the simple way works. Real programs send many
commands together or large values, and then almost everything is lost.

![Commands understood out of 200](diagrams/one-read.svg)

```bash
python -m experiments.one_read
```

## ⏳ How long do expired keys stay in memory?

**Tempting answer:** they are gone when their time is over.

Nobody may see them anymore, but somebody has to find and remove them. The documentation of
[EXPIRE](https://redis.io/docs/latest/commands/expire/) describes a way with random samples. This project keeps a queue that is
sorted by deadline. After one minute:

| Of 100,000 keys, expired at once | Left: random samples | Left: sorted queue |
|---|---:|---:|
| 5,000 | 4,409 | 0 |
| 20,000 | 17,249 | 0 |
| 50,000 | 20,809 | 0 |
| 90,000 | 1,561 | 0 |

The samples stop working hard when less than a quarter of the keys is expired. That is a good deal for
Redis: it needs no memory for a queue. This is a **small model** of the documented steps, not a measurement of Redis.

![Expired keys left after one minute](diagrams/dead-keys.svg)

```bash
python -m experiments.dead_keys
```

## 💾 What does it cost to save?

**Tempting answer:** waiting for the disk makes everything terribly slow.

| Saving | SET per second | 99 of 100 replies within (ms) |
|---|---:|---:|
| not at all | 61,824 | 0.943 |
| leave it to the system (no) | 53,476 | 1.031 |
| force to disk every second | 51,813 | 1.087 |
| force to disk before replying | 33,870 | 2.207 |

It did at first: only 6,296 `SET` per second with "force to disk before replying". Every client waited for its
own trip to the disk. Now all clients that are ready share one trip. The story:
[decision 0005](decisions/0005-one-trip-for-all.md)

![SET per second for four ways to save](diagrams/saving.svg)

## 🚚 What do many commands in one packet bring?

**Tempting answer:** nothing, the work is the same.

| GET commands per packet | mini-redis, per second | Redis 7.0, per second |
|---|---:|---:|
| 1 | 76,046 | 142,857 |
| 4 | 154,440 | 591,716 |
| 16 | 214,477 | 2,431,611 |
| 64 | 242,057 | 3,652,968 |

Most of the time goes into sending and receiving, not into the commands. Redis is written in C and is
clearly faster, about twice with single commands and up to 15 times with full packets.

![GET per second for 1, 4, 16 and 64 commands per packet](diagrams/pipelining.svg)

```bash
python -m experiments.speed     # needs redis-server and redis-benchmark
```

## 🎟️ Can two people buy the same last ticket?

**Tempting answer:** no, the shop looks how many are left before it sells.

50 buyers wanted 10 tickets at the same moment, 20 times in a row. So 200 tickets existed:

| Shop | Tickets that existed | Tickets sold | Rounds of 20 gone wrong |
|---|---:|---:|---:|
| look, then sell | 200 | 1,000 | 20 |
| `WATCH`, then sell | 200 | 200 | 0 |

The careless shop sold **800 tickets that did not exist**. All buyers looked at the same time, all saw
"10 left", and all got a yes. This is a hard case on purpose: a quiet shop would make the mistake less often,
and then it is harder to find.

The careful shop says to the server: "Watch this number. If somebody changes it, stop my sale." Whoever was
too slow looks again.

![Tickets sold when 200 existed: 1,000 with look then sell, 200 with WATCH](diagrams/last-tickets.svg)

```bash
uv run python -m experiments.last_tickets
```
