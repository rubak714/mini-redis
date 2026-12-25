# mini-redis

A small Redis-compatible server written from scratch in Python. It speaks the real Redis wire protocol, so the official `redis-cli` and client libraries connect to it unchanged. It uses only the standard library.

![A redis-cli session: strings, lists, hashes, expiry, and data that survives kill -9](docs/demo.png)

## What it does

- **55 commands** covering strings, lists, hashes, expiry and publish/subscribe.
- **Survives crashes.** With `--aof`, every change is written to a log before the client gets its reply, and replayed on restart.
- **Matches the real thing.** The tests send 50,000 random commands to this server and to the official Redis 7.0 and require the same reply every time, byte for byte (`KEYS` and `HGETALL` are compared ignoring order).

## Run it

You need Python 3.12 or newer. There is nothing to install.

```sh
git clone https://github.com/rubak714/mini-redis.git
cd mini-redis
python3 -m miniredis --aof data.aof
```

In a second terminal, with `redis-cli` installed (`sudo apt install redis-tools` or `brew install redis`):

```sh
redis-cli -p 6380 ping
```

Without `redis-cli`, `printf 'PING\r\n' | nc 127.0.0.1 6380` works too.

| Option | Default | Meaning |
| --- | --- | --- |
| `--host` | `127.0.0.1` | Address to listen on |
| `--port` | `6380` | Port to listen on |
| `--aof FILE` | off | Save changes to `FILE` and reload them on restart |
| `--fsync` | `everysec` | When to force changes to disk: `always`, `everysec` or `no` |

There is no password support, so keep it on localhost.

## Run the tests

With [uv](https://docs.astral.sh/uv/):

```sh
uv run pytest
```

Or with pip 25.1 or newer, inside a virtual environment: `pip install . --group dev && pytest`.

The comparison tests need the official `redis-server` (version 7.0, as in Ubuntu 24.04) and are skipped if it is missing. Other versions word some error messages differently.

## How it works

| File | Job |
| --- | --- |
| `protocol.py` | Turns bytes into commands and replies into bytes |
| `store.py` | The data and its expiry times |
| `commands.py` | One small function per command |
| `aof.py` | Saving, replaying and compacting the log |
| `server.py` | Connections, background work and shutdown |

Some problems that turned out to be interesting:

**One network read is not one command.** A read can end in the middle of a command or contain fifty of them. The parser keeps its place between reads and hands out a command only once all the bytes it announced have arrived. The tests feed it a stream one byte at a time.

**Expired keys nobody reads.** Checking the deadline on every read hides expired keys but never frees the unread ones. Redis samples random keys to find them. This server keeps a heap ordered by deadline, so it goes straight to the keys that are due.

**Expiry and replay can bring a key back from the dead.** Take a counter with a 1 second TTL that is incremented once and then expires. If a restart replays the log and applies the deadline right away, the first command creates a key that is already dead, and the increment then starts a new counter that never expires. So replay ignores deadlines, and every expiry is logged as an explicit `DEL`.

**A crash can cut the last write in half.** An unfinished final command was never confirmed to a client, so it is dropped on startup. Damage anywhere else stops the server and leaves the file untouched.

**The log cannot grow forever.** Once it has doubled in size (and passed 16 MB), it is replaced by the shortest log that rebuilds the current data. The swap is one atomic rename, so a crash leaves either the old file or the new one.

## Speed

Requests per second from `redis-benchmark` with 50 clients, 200,000 requests and 100,000 possible keys. Server and benchmark shared a 4-core 2.1 GHz Xeon cloud machine with Python 3.13. This is one run, so expect some variation.

| | mini-redis | mini-redis with `--aof` | Redis 7.0, no persistence |
| --- | ---: | ---: | ---: |
| `GET` | 31,600 | 29,900 | 133,700 |
| `SET` | 26,200 | 24,600 | 131,700 |
| `GET`, 16 per packet | 156,000 | 149,700 | 1,136,400 |
| `SET`, 16 per packet | 122,000 | 97,000 | 1,069,500 |

Redis, written in C, is 4 to 5 times faster on single requests and 7 to 9 times faster when requests are pipelined. Answering all the commands in a packet with one write is what gives the pipelined rows their speed.

To repeat it: `redis-benchmark -p 6380 -t set,get -n 200000 -r 100000 -c 50`, adding `-P 16` for the pipelined rows.

## Commands

- **Strings:** `GET` `SET` (with `EX` `PX` `EXAT` `PXAT` `NX` `XX` `GET` `KEEPTTL`) `SETNX` `SETEX` `GETDEL` `MGET` `MSET` `STRLEN` `APPEND` `INCR` `DECR` `INCRBY` `DECRBY`
- **Lists:** `LPUSH` `RPUSH` `LPOP` `RPOP` `LLEN` `LINDEX` `LRANGE`
- **Hashes:** `HSET` `HGET` `HMGET` `HGETALL` `HLEN` `HEXISTS` `HDEL` `HINCRBY`
- **Keys:** `DEL` `EXISTS` `TYPE` `KEYS` `DBSIZE` `FLUSHDB` `FLUSHALL` `EXPIRE` `PEXPIRE` `EXPIREAT` `PEXPIREAT` `TTL` `PTTL` `PERSIST`
- **Publish/subscribe:** `SUBSCRIBE` `UNSUBSCRIBE` `PUBLISH`
- **Server:** `PING` `ECHO` `SELECT` `HELLO` `INFO` `CONFIG GET` `COMMAND` `CLIENT SETINFO` `BGREWRITEAOF` `QUIT`

## Limits

- One database, no transactions, no sets or sorted sets, no replication, no password.
- RESP2 only. With redis-py 8, pass `protocol=2` to avoid a warning.
- Compacting the log pauses the server while it runs. Redis does it in a child process.
- With the default `--fsync everysec`, a crash of the server loses nothing it confirmed, but a power cut can lose the last second or two. `--fsync always` closes that gap and is slower.
