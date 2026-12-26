"""All commands, one file per type of data. Importing a file registers its commands."""

from . import connection, hashes, keys, lists, pubsub, sets, sortedsets, strings, transactions  # noqa: F401
from .registry import COMMANDS, execute

__all__ = ["COMMANDS", "execute"]
