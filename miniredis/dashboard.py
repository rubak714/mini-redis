"""A live dashboard in the browser: python -m miniredis.dashboard

It is an ordinary client: it asks the server for INFO and passes the answer on
to the page. If the dashboard crashes, the server does not notice.
"""

import argparse
import json
import socket
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .protocol import encode_command
from .wire import read_reply

PAGE = Path(__file__).with_name("dashboard.html")


def read_stats(port: int) -> dict:
    """INFO as {section: {name: value}}, with numbers as numbers."""
    with socket.create_connection(("127.0.0.1", port), timeout=2) as connection:
        connection.sendall(encode_command([b"INFO", b"all"]))
        reply = read_reply(connection.makefile("rb"))
    sections = {}
    for line in reply.decode().split("\r\n")[1:]:
        if line.startswith("# "):
            section = sections.setdefault(line[2:].lower(), {})
        elif ":" in line:
            name, value = line.split(":", 1)
            section[name] = parse_value(value)
    return sections


def parse_value(value: str):
    if "=" in value:  # calls=3,usec=12,usec_per_call=4.00
        return {name: float(number) for name, number in (p.split("=") for p in value.split(","))}
    return int(value) if value.isdigit() else value


def make_handler(redis_port: int):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                self.answer(200, "text/html; charset=utf-8", PAGE.read_bytes())
            elif self.path == "/stats":
                try:
                    body, status = read_stats(redis_port), 200
                except OSError as error:
                    body, status = {"error": str(error)}, 503
                self.answer(status, "application/json", json.dumps(body).encode())
            else:
                self.answer(404, "text/plain", b"not found")

        def answer(self, status, content_type, body):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # one line per second would only be noise
            pass

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m miniredis.dashboard", description=__doc__)
    parser.add_argument("--port", type=int, default=6380, help="port of the server (%(default)s)")
    parser.add_argument("--web-port", type=int, default=8080, help="port of the page (%(default)s)")
    options = parser.parse_args()
    web = ThreadingHTTPServer(("127.0.0.1", options.web_port), make_handler(options.port))
    print(f"Dashboard: http://127.0.0.1:{web.server_port}", flush=True)
    with suppress(KeyboardInterrupt):
        web.serve_forever()


if __name__ == "__main__":
    main()
