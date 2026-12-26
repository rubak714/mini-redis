import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from miniredis.dashboard import make_handler


@pytest.fixture
def web(server):
    http = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(server.port))
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    http.server_close()


def test_page_and_live_numbers(web, conn):
    conn("SET", "a", "1")
    conn("GET", "a")
    assert b"<title>mini-redis" in urllib.request.urlopen(web).read()
    stats = json.load(urllib.request.urlopen(web + "/stats"))
    assert stats["keyspace"]["keys"] == 1
    assert stats["stats"]["keyspace_hits"] == 1
    assert stats["commandstats"]["cmdstat_get"]["calls"] == 1


def test_says_so_when_the_server_is_gone(web, server):
    server.kill()
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(web + "/stats")
    assert error.value.code == 503
