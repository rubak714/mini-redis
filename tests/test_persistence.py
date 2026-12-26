import asyncio
import subprocess
import sys
import time

import pytest

from miniredis.aof import AofError, AppendOnlyFile
from miniredis.commands import execute
from miniredis.protocol import CommandError, encode_command
from miniredis.server import Server
from miniredis.store import Store


@pytest.fixture
def path(tmp_path):
    return tmp_path / "data.aof"


class Clock:
    now = 0

    def __call__(self):
        return self.now


class Node:
    """A server without the network, on a clock the test controls."""

    def __init__(self, path, clock):
        self.server = Server(Store(clock), AppendOnlyFile(path))
        self.server.aof.load(self.server.db, lambda args: execute(self.server, None, args))
        self.server.db.log = self.server.aof.append

    def __call__(self, line):
        reply = execute(self.server, None, line.encode().split())
        assert not isinstance(reply, CommandError), reply
        self.server.aof.flush()
        return reply


def dump(connection):
    connection("SET", "marker", "1")
    return {
        name: connection(*args)
        for name, args in {
            "string": ("GET", "s"),
            "counter": ("GET", "n"),
            "list": ("LRANGE", "l", "0", "-1"),
            "hash": ("HGETALL", "h"),
            "board": ("ZSCORE", "board", "ada"),
            "set": ("SISMEMBER", "tags", "red"),
            "set size": ("SCARD", "tags"),
            "deleted": ("EXISTS", "gone"),
            "size": ("DBSIZE",),
        }.items()
    }


def fill(connection):
    connection("SET", "s", b"binary \r\n\x00\xff")
    for _ in range(5):
        connection("INCR", "n")
    connection("RPUSH", "l", "a", "b", "c", "d")
    connection("LPOP", "l")
    connection("HSET", "h", "f", "1", "g", "2")
    connection("HDEL", "h", "f")
    connection("SADD", "tags", "red", "green", "blue")
    connection("SREM", "tags", "green")
    connection("ZADD", "board", "0.1", "ada", "-inf", "bob", "7", "cem")
    connection("ZREM", "board", "cem")
    connection("SET", "gone", "x")
    connection("DEL", "gone")
    connection("SET", "ttl", "v", "EX", "1000")


@pytest.mark.parametrize("fsync", ["always", "everysec", "no"])
def test_confirmed_writes_survive_kill_9(start, path, fsync):
    server = start("--aof", path, "--fsync", fsync)
    connection = server.connect()
    fill(connection)
    before = dump(connection)
    server.kill()

    connection = start("--aof", path).connect()
    assert dump(connection) == before
    assert connection("TTL", "ttl") in (b":999\r\n", b":1000\r\n")


def test_clean_shutdown(start, path):
    server = start("--aof", path)
    connection = server.connect()
    fill(connection)
    before = dump(connection)
    # Windows has no polite way to stop a process, there it is the same as a crash.
    assert server.terminate() == (1 if sys.platform == "win32" else 0)
    assert "Traceback" not in server.log
    assert dump(start("--aof", path).connect()) == before


def test_unfinished_last_write_is_dropped(start, path):
    whole = encode_command([b"SET", b"a", b"1"])
    path.write_bytes(whole + encode_command([b"SET", b"b", b"2"])[:-4])
    server = start("--aof", path)
    connection = server.connect()
    assert "unfinished last write" in server.log
    assert connection("GET", "a") == b"$1\r\n1\r\n"
    assert connection("EXISTS", "b") == b":0\r\n"
    assert path.read_bytes() == whole
    connection("SET", "c", "3")
    server.kill()
    assert start("--aof", path).connect()("GET", "c") == b"$1\r\n3\r\n"


@pytest.mark.parametrize("damage", [b"garbage\r\n", b"\x00" * 20 + b"\r\n"])
def test_corruption_stops_startup_and_leaves_the_file_alone(path, damage):
    content = encode_command([b"SET", b"a", b"1"]) + damage + encode_command([b"DEL", b"a"])
    path.write_bytes(content)
    command = [sys.executable, "-m", "miniredis", "--port", "0", "--aof", str(path)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=10)
    assert result.returncode == 1
    assert "corrupt after byte 27" in result.stderr
    assert path.read_bytes() == content


def test_second_server_on_the_same_port_cannot_touch_the_log(start, path):
    server = start("--aof", path)
    path.write_bytes(b"*1\r\n$4\r\nPI")  # looks like a write in progress
    command = [sys.executable, "-m", "miniredis", "--port", str(server.port), "--aof", str(path)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=10)
    assert result.returncode == 1
    assert path.read_bytes() == b"*1\r\n$4\r\nPI"


def test_expired_counter_does_not_come_back_after_restart(path):
    clock = Clock()
    node = Node(path, clock)
    node("SET hits 1 PX 1000")
    clock.now = 500
    node("INCR hits")
    clock.now = 2000
    assert Node(path, clock)("GET hits") is None


def test_key_recreated_after_expiry_is_kept(path):
    clock = Clock()
    node = Node(path, clock)
    node("SET hits 10 PX 1000")
    clock.now = 2000
    assert node("INCR hits") == 1
    clock.now = 3000
    node = Node(path, clock)
    assert node("GET hits") == b"1"
    assert node("TTL hits") == -1


def test_ttl_keeps_running_while_the_server_is_down(path):
    clock = Clock()
    Node(path, clock)("SET k v EX 100")
    clock.now = 40_000
    assert Node(path, clock)("TTL k") == 60


def test_rewrite_shrinks_the_log_and_keeps_the_data(start, path):
    server = start("--aof", path)
    connection = server.connect()
    for i in range(2000):
        connection("SET", "s", str(i))
    fill(connection)
    connection("RPUSH", "l", *map(str, range(2000)))
    before, size = dump(connection), path.stat().st_size
    assert connection("BGREWRITEAOF").startswith(b"+")
    assert path.stat().st_size < size / 2
    connection("INCR", "n")
    server.kill()

    connection = start("--aof", path).connect()
    assert connection("DECR", "n") == b":5\r\n"
    assert dump(connection) == before
    assert connection("TTL", "ttl") in (b":999\r\n", b":1000\r\n")


def test_rewrite_in_a_pipeline_neither_loses_nor_repeats_writes(start, path):
    server = start("--aof", path)
    connection = server.connect()
    incr = encode_command([b"INCR", b"n"])
    connection.sock.sendall(incr * 3 + encode_command([b"BGREWRITEAOF"]) + incr * 2)
    for _ in range(6):
        connection.read()
    server.kill()
    assert start("--aof", path).connect()("GET", "n") == b"$1\r\n5\r\n"


@pytest.mark.skipif(sys.platform != "linux", reason="only Linux can limit another process")
def test_server_stops_instead_of_confirming_a_write_it_cannot_save(start, path):
    import resource

    server = start("--aof", path)
    connection = server.connect()
    resource.prlimit(server.process.pid, resource.RLIMIT_FSIZE, (10, 10))  # a "full disk"
    assert connection("SET", "a", "1") == b""
    assert server.process.wait(timeout=10) == 1


def test_failed_rewrite_keeps_the_old_log(path):
    node = Node(path, Clock())
    node("SET a 1")
    path.with_name(path.name + ".tmp").mkdir()
    with pytest.raises(CommandError):
        node.server.aof.rewrite(node.server.db)
    node("SET b 2")
    assert Node(path, Clock())("MGET a b") == [b"1", b"2"]


def test_background_sync_does_not_disturb_clients(start, path):
    server = start("--aof", path)
    connection = server.connect()
    connection("SET", "a", "1")
    time.sleep(1.2)
    assert connection("PING") == b"+PONG\r\n"


def test_load_reports_a_command_that_fails(path):
    path.write_bytes(encode_command([b"INCRBY", b"a", b"x"]))
    with pytest.raises(AofError, match="cannot replay"):
        Node(path, Clock())


def test_log_is_rewritten_once_it_has_doubled(path, monkeypatch):
    monkeypatch.setattr("miniredis.aof.REWRITE_MIN_SIZE", 200)
    node = Node(path, Clock())
    aof = node.server.aof
    while not aof.should_rewrite():
        node("INCR n")
    count = node("GET n")
    aof.rewrite(node.server.db)
    assert not aof.should_rewrite()
    assert Node(path, Clock())("GET n") == count


def test_renamed_key_keeps_its_deadline_after_restart(path):
    clock = Clock()
    node = Node(path, clock)
    node("SET old v EX 100")
    node("RENAME old new")
    clock.now = 40_000
    node = Node(path, clock)
    assert node("TTL new") == 60
    assert node("EXISTS old") == 0


def test_key_that_expires_in_the_middle_of_a_rename(tmp_path):
    """Without a frozen clock the log would say DEL old, RENAME old new, and refuse to load."""

    class RunningClock(Clock):
        def __call__(self):
            self.now += 1
            return self.now

    for ttl in range(1, 12):
        path = tmp_path / f"{ttl}.aof"
        clock = RunningClock()
        node = Node(path, clock)
        node(f"SET old v PX {ttl}")
        execute(node.server, None, [b"RENAME", b"old", b"new"])
        node("DBSIZE")
        Node(path, clock)


def test_half_a_transaction_is_never_replayed(path):
    """Cut the log at every single byte: the money moves completely or not at all."""
    commands = [[b"MSET", b"ada", b"100", b"bob", b"0"], [b"MULTI"]]
    commands += [[b"DECRBY", b"ada", b"30"], [b"INCRBY", b"bob", b"30"], [b"EXEC"]]
    start = len(encode_command(commands[0]))
    log = b"".join(map(encode_command, commands))
    for length in range(start, len(log) + 1):
        path.write_bytes(log[:length])
        expected = [b"70", b"30"] if length == len(log) else [b"100", b"0"]
        assert Node(path, Clock())("MGET ada bob") == expected
        assert path.stat().st_size in (start, len(log))


def test_transaction_survives_a_crash(start, path):
    server = start("--aof", path)
    connection = server.connect()
    connection("MULTI")
    connection("SET", "a", "1")
    connection("RPUSH", "a", "wrong type")
    connection("INCR", "a")
    assert connection("EXEC").endswith(b":2\r\n")
    server.kill()
    assert start("--aof", path).connect()("GET", "a") == b"$1\r\n2\r\n"


def test_every_cut_through_a_log_written_by_exec_keeps_the_money(start, path):
    server = start("--aof", path)
    connection = server.connect()
    connection("MSET", "ada", "100", "bob", "0")
    before = path.stat().st_size
    connection("MULTI")
    connection("DECRBY", "ada", "30")
    connection("INCRBY", "bob", "30")
    connection("EXEC")
    server.kill()
    log = path.read_bytes()
    for length in range(before, len(log) + 1):
        path.write_bytes(log[:length])
        ada, bob = map(int, Node(path, Clock())("MGET ada bob"))
        assert ada + bob == 100


def test_one_fsync_is_enough_for_all_clients_that_wait(path, monkeypatch):
    """Twenty clients send at the same time. Without grouping this needs twenty calls."""
    calls = []
    monkeypatch.setattr("miniredis.aof.os.fsync", calls.append)

    async def scenario():
        server = Server(aof=AppendOnlyFile(path, "always"))
        ready = asyncio.Event()
        running = asyncio.create_task(server.run(port=0, ready=ready.set))
        await ready.wait()
        clients = [await asyncio.open_connection(*server.address) for _ in range(20)]
        await asyncio.sleep(0.05)
        for _, writer in clients:
            writer.write(encode_command([b"INCR", b"n"]))
        replies = {await reader.readline() for reader, _ in clients}
        used = len(calls)
        server.stop()
        await running
        return replies, used

    replies, used = asyncio.run(scenario())
    assert replies == {b":%d\r\n" % number for number in range(1, 21)}
    assert used <= 5


def test_random_winner_is_the_same_after_restart(path):
    node = Node(path, Clock())
    node("SADD tickets " + " ".join(map(str, range(100))))
    winners = {node("SPOP tickets") for _ in range(50)}
    assert len(winners) == 50
    left = set(node("SMEMBERS tickets"))
    assert set(Node(path, Clock())("SMEMBERS tickets")) == left
    assert not winners & left
