import re
import shutil
import socket
import subprocess
import sys
import time

import pytest

from miniredis.protocol import encode_command


class Connection:
    """A bare socket that returns replies as raw bytes, so tests see the wire format."""

    def __init__(self, port):
        self.port = port
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=10)
        self.file = self.sock.makefile("rb")

    def send(self, *args):
        self.sock.sendall(encode_command([a if isinstance(a, bytes) else a.encode() for a in args]))

    def read(self):
        line = self.file.readline()
        kind, length = line[:1], line[1:-2]
        if kind == b"$" and length != b"-1":
            return line + self.file.read(int(length) + 2)
        if kind == b"*" and length != b"-1":
            return line + b"".join(self.read() for _ in range(int(length)))
        return line

    def __call__(self, *args):
        self.send(*args)
        return self.read()

    def close(self):
        self.file.close()
        self.sock.close()


class MiniRedis:
    """The real server in its own process, on a port chosen by the OS."""

    def __init__(self, *options):
        self.process = subprocess.Popen(
            [sys.executable, "-m", "miniredis", "--port", "0", *map(str, options)],
            stderr=subprocess.PIPE,
            text=True,
        )
        self.log = ""
        for line in self.process.stderr:
            self.log += line
            if match := re.search(r"Ready for connections on .*:(\d+)", line):
                self.port = int(match[1])
                return
        raise RuntimeError(f"server did not start:\n{self.log}")

    def connect(self):
        return Connection(self.port)

    def kill(self):
        """Like kill -9: no chance to clean up."""
        self.process.kill()
        self.process.wait()

    def terminate(self):
        self.process.terminate()
        self.process.wait(timeout=10)
        self.log += self.process.stderr.read()
        return self.process.returncode


@pytest.fixture
def start():
    servers = []

    def start_server(*options):
        servers.append(MiniRedis(*options))
        return servers[-1]

    yield start_server
    for server in servers:
        server.kill()
        server.process.stderr.close()


@pytest.fixture
def server(start):
    return start()


@pytest.fixture
def conn(server):
    connection = server.connect()
    yield connection
    connection.close()


@pytest.fixture(scope="session")
def real_redis():
    """A connection to the official redis-server, to compare replies with."""
    binary = shutil.which("redis-server")
    if not binary:
        pytest.skip("redis-server is not installed")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    process = subprocess.Popen(
        [binary, "--port", str(port), "--save", "", "--appendonly", "no"],
        stdout=subprocess.DEVNULL,
    )
    try:
        for _ in range(100):
            try:
                connection = Connection(port)
                break
            except ConnectionRefusedError:
                time.sleep(0.05)
        yield connection
        connection.close()
    finally:
        process.terminate()
        process.wait()
