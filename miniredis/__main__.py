"""A small Redis-compatible server."""

import argparse
import asyncio
import logging
import signal
import sys
from contextlib import suppress

from . import __version__
from .aof import AofError, AppendOnlyFile
from .server import Server


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="mini-redis", description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="address to listen on (%(default)s)")
    parser.add_argument("--port", type=int, default=6380, help="port to listen on (%(default)s)")
    parser.add_argument("--aof", metavar="FILE", help="save changes to FILE and reload on restart")
    parser.add_argument(
        "--fsync",
        choices=("always", "everysec", "no"),
        default="everysec",
        help="how often to force saved changes to disk (%(default)s)",
    )
    parser.add_argument("--version", action="version", version=__version__)
    return parser.parse_args(argv)


async def serve(options: argparse.Namespace) -> None:
    server = Server(aof=AppendOnlyFile(options.aof, options.fsync) if options.aof else None)
    with suppress(NotImplementedError):  # Windows has no signal handlers in asyncio
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, server.stop)

    def ready():
        logging.info("Ready for connections on %s:%d", *server.address)

    await server.run(options.host, options.port, ready)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        asyncio.run(serve(parse_args()))
    except KeyboardInterrupt:
        pass
    except (AofError, OSError) as error:
        sys.exit(f"mini-redis: {error}")


if __name__ == "__main__":
    main()
