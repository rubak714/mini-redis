"""Sorted sets: every member has a score, and the order is always up to date."""

import re
from math import isinf, isnan

from ..protocol import CommandError
from ..sortedset import SortedSet
from .registry import clamp, command, syntax_error, to_int

_FLOAT = re.compile(rb"[+-]?(([0-9]+\.?[0-9]*|\.[0-9]+)(e[+-]?[0-9]+)?|inf(inity)?)", re.IGNORECASE)


def to_score(raw: bytes) -> float:
    # float() alone would also accept "nan", " 1" and "1_000".
    # A number too large for a float would silently become infinite, and one too small zero.
    valid = _FLOAT.fullmatch(raw)
    if valid:
        score = float(raw)
        too_large = isinf(score) and b"inf" not in raw.lower()
        too_small = score == 0 and re.search(rb"[1-9]", raw.lower().split(b"e")[0])
        valid = not too_large and not too_small
    if not valid:
        raise CommandError("ERR value is not a valid float")
    return score


def score_text(score: float) -> bytes:
    return b"%.17g" % score


@command("ZADD", 3)
def zadd(server, client, args):
    db, key, pairs = server.db, args[0], args[1:]
    if len(pairs) % 2:
        raise syntax_error()
    scores = [to_score(raw) for raw in pairs[::2]]
    members = db.get_as(SortedSet, key)
    if members is None:
        members = SortedSet()
        db.set(key, members)
    added = sum(members.add(member, score) for score, member in zip(scores, pairs[1::2]))
    db.log(b"ZADD", *args)
    return added


@command("ZREM", 2)
def zrem(server, client, args):
    db, key = server.db, args[0]
    members = db.get_as(SortedSet, key)
    if members is None:
        return 0
    removed = [member for member in args[1:] if members.remove(member)]
    if removed:
        if not members:
            db.delete(key)
        db.log(b"ZREM", key, *removed)
    return len(removed)


@command("ZSCORE", 2, 2)
def zscore(server, client, args):
    members = server.db.get_as(SortedSet, args[0])
    score = members.scores.get(args[1]) if members else None
    return None if score is None else score_text(score)


@command("ZCARD", 1, 1)
def zcard(server, client, args):
    return len(server.db.get_as(SortedSet, args[0]) or ())


@command("ZRANGE", 3)
def zrange(server, client, args):
    options = {option.upper() for option in args[3:]}
    if not options <= {b"REV", b"WITHSCORES"}:
        raise syntax_error()
    start, stop = to_int(args[1]), to_int(args[2])
    members = server.db.get_as(SortedSet, args[0])
    if members is None:
        return []
    found = members.range(*clamp(start, stop, len(members)), reverse=b"REV" in options)
    if b"WITHSCORES" in options:
        return [part for score, member in found for part in (member, score_text(score))]
    return [member for _, member in found]


@command("ZRANK", 2, 2)
def zrank(server, client, args):
    members = server.db.get_as(SortedSet, args[0])
    return members.rank(args[1]) if members else None


@command("ZREVRANK", 2, 2)
def zrevrank(server, client, args):
    rank = zrank(server, client, args)
    return None if rank is None else zcard(server, client, args[:1]) - 1 - rank


@command("ZINCRBY", 3, 3)
def zincrby(server, client, args):
    db, (key, raw, member) = server.db, args
    amount = to_score(raw)
    members = db.get_as(SortedSet, key)
    score = (members.scores.get(member, 0.0) if members else 0.0) + amount
    if isnan(score):  # infinity minus infinity
        raise CommandError("ERR resulting score is not a number (NaN)")
    if members is None:
        members = SortedSet()
        db.set(key, members)
    members.add(member, score)
    db.log(b"ZINCRBY", *args)
    return score_text(score)
