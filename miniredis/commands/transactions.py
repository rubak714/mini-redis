"""Transactions: queue some commands, then run them all without anybody in between.

WATCH makes them safe to build on a value that was read before: if somebody
changes a watched key in the meantime, EXEC does nothing and says so.
"""

from ..protocol import NULL_ARRAY, OK, CommandError
from .registry import command, find


@command("MULTI", 0, 0)
def multi(server, client, args):
    if client.queue is not None:
        raise CommandError("ERR MULTI calls can not be nested")
    client.queue = []
    return OK


@command("EXEC", 0, 0)
def exec_(server, client, args):
    if client.queue is None:
        raise CommandError("ERR EXEC without MULTI")
    for key in client.watching:
        server.db.get(key)  # a watched key that has expired in the meantime counts as changed
    queue, refused, conflict = client.queue, client.queue_refused, client.watch_broken
    server.end_transaction(client)
    if refused:
        raise CommandError("EXECABORT Transaction discarded because of previous errors.")
    if conflict:
        return NULL_ARRAY
    replies = []
    with server.one_log_entry():
        for queued in queue:
            try:
                replies.append(find(client, queued).handler(server, client, queued[1:]))
            except CommandError as error:
                replies.append(error)  # as in Redis, the other commands still run
    return replies


@command("DISCARD", 0, 0)
def discard(server, client, args):
    if client.queue is None:
        raise CommandError("ERR DISCARD without MULTI")
    server.end_transaction(client)
    return OK


@command("WATCH", 1)
def watch(server, client, args):
    if client.queue is not None:
        raise CommandError("ERR WATCH inside MULTI is not allowed")
    for key in args:
        server.db.get(key)
        server.watchers.setdefault(key, set()).add(client)
        client.watching.add(key)
    return OK


@command("UNWATCH", 0, 0)
def unwatch(server, client, args):
    server.unwatch(client)
    return OK
