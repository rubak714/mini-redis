"""Send the same random commands to this server and to the official one.

Replies must match byte for byte, including error messages. Keys come from a
tiny set, so commands constantly hit missing keys and keys of the wrong type.
"""

import random

import pytest
from conftest import Connection

KEYS = ["a", "b", "c", "d", "e"]
FIELDS = ["f", "g", "h"]
VALUES = ["", "0", "7", "-3", "9223372036854775807", "-9223372036854775808", "3.5", "text", "\r\n"]
NUMBERS = ["0", "1", "-1", "2", "-2", "5", "100", "9223372036854775807", "-9223372036854775808"]
NUMBERS += ["9223372036854775808", "x", "", "+1", " 1", "01", "-0"]
SCORES = ["0", "1", "-1", "2.5", "0.1", "1e20", "-1e-7", "inf", "-INF", "3", "1e3", ".5", "5."]
SCORES += ["nan", "x", "", " 1", "1_0", "+7", "0x", "1e999", "-1e999", "1e-999", "0e5"]
SECONDS = ["1000", "5000", "0", "-1", "x", "9223372036854775807"]
ODD_COMMANDS = [
    ["PING"], ["PING", "hi"], ["PING", "a", "b"], ["LPOP", "a", "1", "2"], ["FLUSHDB", "SYNC", "x"],
    ["ECHO", "x"], ["ECHO"], ["SELECT", "0"],
    ["SELECT", "x"], ["NOPE"], ["NOPE", "a", "b\r\nc"], ["GET"], ["get", "a"], ["DBSIZE"],
    ["FLUSHALL"], ["FLUSHDB", "ASYNC"], ["FLUSHALL", "x"], ["UNSUBSCRIBE"], ["UNSUBSCRIBE", "z"],
    ["PUBLISH", "c", "m"], ["MSET", "a", "1", "b"], ["HSET", "a", "f"],
    ["HSET", "a", "f", "1", "g"],
]  # fmt: skip
UNORDERED = {"KEYS", "HGETALL", "SMEMBERS", "SINTER", "SUNION", "SDIFF"}


def random_command(rng):
    key, value = rng.choice(KEYS), rng.choice(VALUES)
    field, number = rng.choice(FIELDS), rng.choice(NUMBERS)
    some = lambda options: rng.choices(options, k=rng.randint(1, 3))  # noqa: E731
    set_options = [[], ["NX"], ["XX"], ["GET"], ["KEEPTTL"], ["EX", rng.choice(SECONDS)]]
    set_options += [["px", rng.choice(SECONDS)], ["EX"], ["EXAT", "99999999999"], ["bogus"]]
    return rng.choice(
        [
            ["SET", key, value, *rng.choice(set_options), *rng.choice(set_options)],
            ["SET", key, value],
            ["GET", key],
            ["SETNX", key, value],
            ["SETEX", key, rng.choice(SECONDS), value],
            ["GETDEL", key],
            ["MGET", *some(KEYS)],
            ["MSET", key, value, rng.choice(KEYS), rng.choice(VALUES)],
            ["STRLEN", key],
            ["APPEND", key, value],
            [rng.choice(["INCR", "DECR"]), key],
            [rng.choice(["INCRBY", "DECRBY"]), key, number],
            ["DEL", *some(KEYS)],
            ["EXISTS", *some(KEYS)],
            ["TYPE", key],
            ["KEYS", rng.choice(["*", "?", "[a-c]", "[^a]", "a*", "\\a", "", "["])],
            [rng.choice(["EXPIRE", "PEXPIRE", "EXPIREAT", "PEXPIREAT"]), key, rng.choice(SECONDS)],
            [
                rng.choice(["EXPIRE", "PEXPIREAT"]),
                key,
                rng.choice(["2000", "9000", "99999999999999"]),
                *some(["NX", "xx", "GT", "LT", "zz"]),
            ],
            ["TTL", key],
            ["PERSIST", key],
            [rng.choice(["LPUSH", "RPUSH"]), key, *some(VALUES)],
            [rng.choice(["LPUSH", "RPUSH"]), key, *some(VALUES)],
            [rng.choice(["LPOP", "RPOP"]), key],
            [rng.choice(["LPOP", "RPOP"]), key, number],
            ["LLEN", key],
            ["LINDEX", key, number],
            ["LRANGE", key, number, rng.choice(NUMBERS)],
            ["HSET", key, field, value],
            ["HSET", key, field, value, rng.choice(FIELDS), rng.choice(VALUES)],
            ["HGET", key, field],
            ["HMGET", key, *some(FIELDS)],
            ["HGETALL", key],
            ["HLEN", key],
            ["HEXISTS", key, field],
            ["HDEL", key, *some(FIELDS)],
            ["HINCRBY", key, field, number],
            ["LTRIM", key, number, rng.choice(NUMBERS)],
            ["RENAME", key, rng.choice(KEYS)],
            ["SADD", key, *some(VALUES)],
            ["SADD", key, *some(VALUES)],
            ["SREM", key, *some(VALUES)],
            ["SMEMBERS", key],
            ["SISMEMBER", key, value],
            ["SCARD", key],
            [rng.choice(["SINTER", "SUNION", "SDIFF"]), *some(KEYS)],
            ["ZADD", key, rng.choice(SCORES), rng.choice(FIELDS)],
            ["ZADD", key, rng.choice(SCORES), rng.choice(FIELDS), rng.choice(SCORES), field],
            ["ZREM", key, *some(FIELDS)],
            ["ZSCORE", key, field],
            ["ZCARD", key],
            [
                "ZRANGE",
                key,
                number,
                rng.choice(NUMBERS),
                *rng.choice([[], ["REV"], ["WITHSCORES"], ["x"]]),
            ],
            ["ZRANGE", key, "0", "-1", "rev", "withscores"],
            [rng.choice(["ZRANK", "ZREVRANK"]), key, field],
            ["ZINCRBY", key, rng.choice(SCORES), field],
            rng.choice(ODD_COMMANDS),
        ]
    )


@pytest.mark.parametrize("seed", range(5))
def test_replies_match_the_official_server(conn, real_redis, seed):
    rng = random.Random(seed)
    real_redis("FLUSHALL")
    for step in range(10_000):
        args = random_command(rng)
        ours, theirs = conn(*args), real_redis(*args)
        if args[0] in UNORDERED:
            ours, theirs = sorted(ours), sorted(theirs)
        assert ours == theirs, f"seed {seed}, step {step}: {args}"


TRANSACTION_COMMANDS = [["MULTI"], ["MULTI"], ["EXEC"], ["EXEC"], ["DISCARD"], ["UNWATCH"]]


@pytest.mark.parametrize("seed", range(3))
def test_transactions_of_two_clients_match_the_official_server(server, real_redis, seed):
    """Two clients take turns on both servers, so they disturb each other's WATCH."""
    rng = random.Random(seed)
    real_redis("FLUSHALL")
    pairs = [(server.connect(), Connection(real_redis.port)) for _ in range(2)]
    for step in range(10_000):
        who = rng.randrange(2)
        if rng.random() < 0.3:
            args = rng.choice([*TRANSACTION_COMMANDS, ["WATCH", *rng.choices(KEYS, k=2)]])
        else:
            args = random_command(rng)
            if args[0] == "UNSUBSCRIBE":  # refused inside MULTI, see docs/LIMITATIONS.md
                continue
        ours, theirs = (connection(*args) for connection in pairs[who])
        if args[0] in UNORDERED | {"EXEC"}:
            ours, theirs = sorted(ours), sorted(theirs)
        assert ours == theirs, f"seed {seed}, step {step}, client {who}: {args}"
    for pair in pairs:
        for connection in pair:
            connection.close()
