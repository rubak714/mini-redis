"""Redis glob patterns (*, ?, [a-z], [^x], backslash escapes) as compiled regexes."""

import re


def compile_glob(pattern: bytes) -> re.Pattern[bytes]:
    # Split into the pieces between stars.
    pieces, piece, i = [], b"", 0
    while i < len(pattern):
        char = pattern[i : i + 1]
        i += 1
        if char == b"*":
            pieces.append(piece)
            piece = b""
        elif char == b"?":
            piece += b"."
        elif char == b"\\" and i < len(pattern):
            piece += re.escape(pattern[i : i + 1])
            i += 1
        elif char == b"[" and (end := pattern.find(b"]", i + 1)) >= 0:
            piece += _char_class(pattern[i:end])
            i = end + 1
        else:
            piece += re.escape(char)
    pieces.append(piece)

    if len(pieces) == 1:
        regex = piece
    else:
        # Taking the first place each middle piece fits is always enough, so
        # atomic groups (?>...) can forbid backtracking. Without them a pattern
        # like *a*a*a*a*b could hang the whole single-threaded server.
        middle = b"".join(b"(?>.*?" + p + b")" for p in pieces[1:-1] if p)
        regex = pieces[0] + middle + b".*" + pieces[-1]
    return re.compile(regex, re.DOTALL)


def _char_class(body: bytes) -> bytes:
    negate = body.startswith(b"^")
    allowed, i = set(), int(negate)
    while i < len(body):
        if body[i : i + 1] == b"\\" and i + 1 < len(body):
            i += 1
        elif body[i + 1 : i + 2] == b"-" and i + 2 < len(body):
            low, high = sorted((body[i], body[i + 2]))
            allowed.update(range(low, high + 1))
            i += 3
            continue
        allowed.add(body[i])
        i += 1
    escaped = b"".join(b"\\x%02x" % c for c in sorted(allowed))
    return b"[" + (b"^" if negate else b"") + escaped + b"]"
