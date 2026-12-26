"""Hashes: small dictionaries inside one key."""

from .registry import add, command, to_int, wrong_arity


@command("HSET", 3)
def hset(server, client, args):
    db, key, pairs = server.db, args[0], args[1:]
    if len(pairs) % 2:
        raise wrong_arity(b"HSET")
    fields = db.get_as(dict, key)
    if fields is None:
        fields = {}
        db.set(key, fields)
    before = len(fields)
    fields.update(zip(pairs[::2], pairs[1::2]))
    db.log(b"HSET", key, *pairs)
    return len(fields) - before


@command("HGET", 2, 2)
def hget(server, client, args):
    return (server.db.get_as(dict, args[0]) or {}).get(args[1])


@command("HMGET", 2)
def hmget(server, client, args):
    fields = server.db.get_as(dict, args[0]) or {}
    return [fields.get(name) for name in args[1:]]


@command("HGETALL", 1, 1)
def hgetall(server, client, args):
    fields = server.db.get_as(dict, args[0]) or {}
    return [item for pair in fields.items() for item in pair]


@command("HLEN", 1, 1)
def hlen(server, client, args):
    return len(server.db.get_as(dict, args[0]) or ())


@command("HEXISTS", 2, 2)
def hexists(server, client, args):
    return int(args[1] in (server.db.get_as(dict, args[0]) or ()))


@command("HDEL", 2)
def hdel(server, client, args):
    db, key = server.db, args[0]
    fields = db.get_as(dict, key) or {}
    removed = [name for name in args[1:] if fields.pop(name, None) is not None]
    if removed:
        if not fields:
            db.delete(key)
        db.log(b"HDEL", key, *removed)
    return len(removed)


@command("HINCRBY", 3, 3)
def hincrby(server, client, args):
    db, (key, name, raw) = server.db, args
    amount = to_int(raw)
    fields = db.get_as(dict, key)
    current = to_int((fields or {}).get(name, b"0"), "ERR hash value is not an integer")
    total = add(current, amount)
    if fields is None:
        fields = {}
        db.set(key, fields)
    fields[name] = b"%d" % total
    db.log(b"HINCRBY", key, name, raw)
    return total
