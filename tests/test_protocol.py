import pytest

from miniredis.protocol import (
    NULL_ARRAY,
    OK,
    CommandError,
    ProtocolError,
    RequestParser,
    encode,
    encode_command,
    parse_int,
)


def parse_all(parser):
    return list(iter(parser.next_command, None))


STREAM = [[b"PING"], [b"SET", b"key", b"line one\r\nline two"], [b"GET", b""], [b"\x00\xff" * 50]]


@pytest.mark.parametrize("chunk_size", [1, 2, 3, 7, 1000])
def test_commands_survive_any_split_of_the_stream(chunk_size):
    data = b"".join(map(encode_command, STREAM))
    parser, commands = RequestParser(), []
    for i in range(0, len(data), chunk_size):
        parser.feed(data[i : i + chunk_size])
        commands += parse_all(parser)
    assert commands == STREAM
    assert parser.pending == 0
    assert parser.consumed == len(data)


def test_consumed_stops_before_an_unfinished_command():
    whole = encode_command([b"PING"])
    parser = RequestParser()
    parser.feed(whole + b"*2\r\n$3\r\nGET\r\n$5\r\nab")
    assert parse_all(parser) == [[b"PING"]]
    assert parser.consumed == len(whole)
    assert parser.pending == len(b"*2\r\n$3\r\nGET\r\n$5\r\nab")


def test_inline_commands_and_empty_requests():
    parser = RequestParser()
    parser.feed(b"PING\r\n\r\n*0\r\nset  a 1\n")
    assert parse_all(parser) == [[b"PING"], [b"set", b"a", b"1"]]


@pytest.mark.parametrize(
    "data",
    [
        b"*x\r\n",
        b"*99999999999\r\n",
        b"*1\r\n:5\r\n",
        b"*1\r\n\r\n",
        b"*1\r\n$-1\r\n",
        b"*1\r\n$999999999999\r\n",
        b"*1\r\n$4\r\nPINGxx",
        b"a" * 70_000,
    ],
)
def test_broken_framing_is_rejected(data):
    parser = RequestParser()
    parser.feed(data)
    with pytest.raises(ProtocolError):
        parser.next_command()


@pytest.mark.parametrize(
    "reply, wire",
    [
        (OK, b"+OK\r\n"),
        (b"hi\r\n", b"$4\r\nhi\r\n\r\n"),
        (b"", b"$0\r\n\r\n"),
        (None, b"$-1\r\n"),
        (NULL_ARRAY, b"*-1\r\n"),
        (-7, b":-7\r\n"),
        ([1, [b"a", None]], b"*2\r\n:1\r\n*2\r\n$1\r\na\r\n$-1\r\n"),
        (CommandError("ERR a\r\n+OK"), b"-ERR a  +OK\r\n"),
    ],
)
def test_encode(reply, wire):
    assert encode(reply) == wire


def test_parse_int_is_strict():
    assert parse_int(b"-9223372036854775808") == -(2**63)
    for bad in (b"9223372036854775808", b"+1", b" 1", b"1_0", b"01", b"-0", b"", b"9" * 5000):
        assert parse_int(bad) is None
