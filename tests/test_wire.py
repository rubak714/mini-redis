from miniredis import wire


def test_explains_every_byte_of_a_request(capsys):
    wire.main(["SET", "name", "ada"])
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "request (32 bytes)"
    assert lines[1].split(maxsplit=1) == [r"*3\r\n", "a list with 3 parts"]
    assert lines[2].split(maxsplit=1) == [r"$3\r\n", "a text of 3 bytes"]
    assert lines[3].split(maxsplit=1) == [r"SET\r\n", "the text itself"]


def test_text_may_look_like_protocol():
    assert wire.explain(b"$4\r\n\r\n+1\r\n") == [
        (r"$4\r\n", "a text of 4 bytes"),
        (r"\r\n+1\r\n", "the text itself"),
    ]


def test_shows_the_reply_of_a_real_server(server, capsys):
    port = ["--send", "--port", str(server.port)]
    wire.main([*port, "GET", "missing"])
    assert "nothing (nil)" in capsys.readouterr().out
    wire.main([*port, "NOPE"])
    assert "an error" in capsys.readouterr().out
    wire.main([*port, "MGET", "a", "b"])
    assert capsys.readouterr().out.count("nothing (nil)") == 2
