import asyncio
import random
import shutil
import socket
import subprocess
import time

import pytest
import redis

from experiments.last_tickets import TICKETS, careful, sell
from miniredis.protocol import encode_command
from miniredis.server import Server


def test_expiry_over_the_network(conn):
    conn("SET", "k", "v", "PX", "80")
    assert conn("GET", "k") == b"$1\r\nv\r\n"
    time.sleep(0.1)
    assert conn("GET", "k") == b"$-1\r\n"
    assert conn("TTL", "k") == b":-2\r\n"


def test_unread_keys_are_swept_in_the_background(conn):
    conn("SET", "k", "v", "PX", "50")
    time.sleep(0.4)
    assert b"expired_keys:1\r\n" in conn("INFO")


def test_command_split_across_packets(conn):
    for byte in encode_command([b"ECHO", b"slow"]):
        conn.sock.sendall(bytes([byte]))
        time.sleep(0.001)
    assert conn.read() == b"$4\r\nslow\r\n"


def test_pipeline_replies_come_back_in_order(conn):
    count = 20_000
    conn.sock.sendall(encode_command([b"INCR", b"n"]) * count)
    assert [conn.read() for _ in range(count)] == [b":%d\r\n" % i for i in range(1, count + 1)]


def test_large_value_round_trip(conn):
    value = bytes(range(256)) * 40_000  # 10 MB
    assert conn("SET", "big", value) == b"+OK\r\n"
    assert conn("GET", "big") == b"$%d\r\n%b\r\n" % (len(value), value)


def test_many_large_replies_from_one_packet(conn):
    conn("SET", "k", b"x" * 300_000)
    conn.sock.sendall(encode_command([b"GET", b"k"]) * 50)
    assert all(len(conn.read()) == 300_000 + 11 for _ in range(50))


def test_command_error_keeps_the_connection_open(conn):
    assert conn("NOPE").startswith(b"-ERR unknown command 'NOPE'")
    assert conn("PING") == b"+PONG\r\n"


def test_protocol_error_closes_only_that_connection(server, conn):
    bad = server.connect()
    bad.sock.sendall(b"*1\r\n$abc\r\n")
    assert bad.read() == b"-ERR Protocol error: invalid bulk length\r\n"
    assert bad.read() == b""
    assert conn("PING") == b"+PONG\r\n"


def test_http_request_cannot_smuggle_commands(server, conn):
    browser = server.connect()
    browser.sock.sendall(b"POST / HTTP/1.1\r\nHost: localhost\r\n\r\nSET hacked 1\r\n")
    assert browser.read() == b""
    assert conn("EXISTS", "hacked") == b":0\r\n"


def test_concurrent_increments_are_atomic(server):
    clients = [server.connect() for _ in range(20)]
    for client in clients:
        client.sock.sendall(encode_command([b"INCR", b"n"]) * 500)
    replies = {client.read() for client in clients for _ in range(500)}
    assert len(replies) == 10_000


def test_publish_reaches_subscribers_until_they_leave(server, conn):
    listener = server.connect()
    assert listener("SUBSCRIBE", "news") == b"*3\r\n$9\r\nsubscribe\r\n$4\r\nnews\r\n:1\r\n"
    assert listener("GET", "k").startswith(b"-ERR Can't execute 'get'")
    assert conn("PUBLISH", "news", "hi") == b":1\r\n"
    assert listener.read() == b"*3\r\n$7\r\nmessage\r\n$4\r\nnews\r\n$2\r\nhi\r\n"
    assert listener("UNSUBSCRIBE") == b"*3\r\n$11\r\nunsubscribe\r\n$4\r\nnews\r\n:0\r\n"
    assert listener("PING") == b"+PONG\r\n"
    listener("SUBSCRIBE", "news")
    listener.close()
    time.sleep(0.1)
    assert conn("PUBLISH", "news", "hi") == b":0\r\n"


def test_subscriber_that_never_reads_is_disconnected(server, conn):
    listener = server.connect()
    listener("SUBSCRIBE", "firehose")
    receivers = {conn("PUBLISH", "firehose", b"x" * 4_000_000) for _ in range(20)}
    assert receivers == {b":1\r\n", b":0\r\n"}


def test_redis_py_client(server):
    client = redis.Redis(port=server.port, protocol=2, decode_responses=True)
    assert client.ping()
    client.hset("user", mapping={"name": "ada", "visits": 1})
    assert client.hincrby("user", "visits", 2) == 3
    assert client.hgetall("user") == {"name": "ada", "visits": "3"}
    client.rpush("queue", "a", "b", "c")
    assert client.lpop("queue") == "a"
    assert client.lrange("queue", 0, -1) == ["b", "c"]
    client.set("k", "v", ex=100)
    assert 99 <= client.ttl("k") <= 100
    with pytest.raises(redis.ResponseError, match="WRONGTYPE"):
        client.get("user")
    client.close()


@pytest.mark.skipif(not shutil.which("redis-cli"), reason="redis-cli is not installed")
def test_official_redis_cli(server):
    def cli(*args):
        command = ["redis-cli", "-p", str(server.port), *args]
        return subprocess.run(command, capture_output=True, text=True, timeout=10).stdout

    assert cli("ping") == "PONG\n"
    assert cli("set", "greeting", "hello world") == "OK\n"
    assert cli("get", "greeting") == "hello world\n"


def info(connection, *section):
    lines = connection("INFO", *section).decode().split("\r\n")
    return dict(line.split(":", 1) for line in lines if ":" in line)


def test_info_counts_hits_and_misses(conn):
    conn("SET", "a", "1", "EX", "100")
    conn("GET", "a")
    conn("MGET", "a", "missing", "missing too")
    stats = info(conn, "stats", "keyspace")
    assert (stats["keyspace_hits"], stats["keyspace_misses"]) == ("2", "2")
    assert (stats["keys"], stats["expires"]) == ("1", "1")
    assert "redis_version" not in stats
    assert "redis_version" in info(conn)


def test_info_counts_calls_per_command(conn):
    for name in ("set", "SET", "Set"):
        conn(name, "a", "1")
    conn("INVENTED")
    stats = info(conn, "commandstats")
    assert stats["cmdstat_set"].startswith("calls=3,usec=")
    assert "cmdstat_invented" not in stats


@pytest.mark.parametrize("last", [b"QUIT", None])
def test_last_replies_arrive_although_the_client_is_leaving(server, last):
    client = server.connect()
    client.sock.sendall(encode_command([b"INCR", b"n"]) * 3)
    if last:
        client.sock.sendall(encode_command([last]))
    else:
        client.sock.shutdown(socket.SHUT_WR)
    assert client.file.read() == b":1\r\n:2\r\n:3\r\n" + (b"+OK\r\n" if last else b"")


def test_message_never_overtakes_the_answer_to_subscribe():
    """Both commands arrive together: first "you are subscribed", then the message."""

    async def scenario():
        server = Server()
        ready = asyncio.Event()
        running = asyncio.create_task(server.run(port=0, ready=ready.set))
        await ready.wait()
        listener, listening = await asyncio.open_connection(*server.address)
        _, speaking = await asyncio.open_connection(*server.address)
        await asyncio.sleep(0.05)
        listening.write(encode_command([b"SUBSCRIBE", b"news"]))
        speaking.write(encode_command([b"PUBLISH", b"news", b"hi"]))
        async with asyncio.timeout(5):
            first = await listener.readuntil(b":1\r\n")
            second = await listener.readuntil(b"hi\r\n")
        server.stop()
        await running
        return first, second

    first, second = asyncio.run(scenario())
    assert b"subscribe" in first and b"message" not in first
    assert b"message" in second


def test_random_bytes_never_stop_the_server(server, conn):
    rng = random.Random(7)
    pieces = [b"*", b"$", b"\r\n", b"-1", b"3", b"SET", b"MULTI", b"99999999999", b"\x00", b"\n"]
    for _ in range(300):
        noise = b"".join(rng.choices(pieces, k=30)) + rng.randbytes(20)
        client = server.connect()
        client.sock.sendall(noise)
        client.close()
    assert conn("PING") == b"+PONG\r\n"
    assert server.terminate() is not None
    assert "Traceback" not in server.log


def test_client_that_disappears_inside_a_transaction(server, conn):
    lost = server.connect()
    lost("WATCH", "a")
    lost("MULTI")
    lost("SET", "a", "1")
    lost.close()
    time.sleep(0.1)
    assert conn("SET", "b", "2") == b"+OK\r\n"
    assert conn("EXISTS", "a") == b":0\r\n"


def test_the_last_tickets_are_sold_only_once(server):
    assert sell(server.port, careful) == TICKETS
