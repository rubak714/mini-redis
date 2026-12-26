"""Sets: every member at most once, in no particular order."""

import random

from .registry import command


@command("SADD", 2)
def sadd(server, client, args):
    db, key = server.db, args[0]
    members = db.get_as(set, key)
    if members is None:
        members = set()
        db.set(key, members)
    # dict.fromkeys drops repeated arguments and keeps their order.
    added = [member for member in dict.fromkeys(args[1:]) if member not in members]
    if added:
        members.update(added)
        db.log(b"SADD", key, *added)
    return len(added)


@command("SREM", 2)
def srem(server, client, args):
    db, key = server.db, args[0]
    members = db.get_as(set, key) or set()
    removed = [member for member in dict.fromkeys(args[1:]) if member in members]
    if removed:
        members.difference_update(removed)
        if not members:
            db.delete(key)
        db.log(b"SREM", key, *removed)
    return len(removed)


@command("SMEMBERS", 1, 1)
def smembers(server, client, args):
    return list(server.db.get_as(set, args[0]) or ())


@command("SISMEMBER", 2, 2)
def sismember(server, client, args):
    return int(args[1] in (server.db.get_as(set, args[0]) or ()))


@command("SCARD", 1, 1)
def scard(server, client, args):
    return len(server.db.get_as(set, args[0]) or ())


def combine_command(name: str, combine):
    @command(name, 1)
    def handler(server, client, args):
        first, *others = (server.db.get_as(set, key) or set() for key in args)
        return list(combine(first, *others))


combine_command("SINTER", set.intersection)
combine_command("SUNION", set.union)
combine_command("SDIFF", set.difference)


@command("SRANDMEMBER", 1, 1)
def srandmember(server, client, args):
    members = server.db.get_as(set, args[0])
    return random.choice(list(members)) if members else None


@command("SPOP", 1, 1)
def spop(server, client, args):
    member = srandmember(server, client, args)
    if member is not None:
        # Logs SREM with the member. SPOP itself would pick another one after a restart.
        srem(server, client, [args[0], member])
    return member
