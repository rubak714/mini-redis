# 📡 The protocol, byte by byte

Redis clients speak RESP. It is made for machines, and still a person can read it.

![The bytes of SET and GET, with an explanation for each line](screenshots/wire.png)

This tool shows the bytes of any command:

```bash
python -m miniredis.wire SET name ada            # only the request
python -m miniredis.wire --send GET name         # ask a running server, and explain the reply
```

## The five first letters

| Letter | Meaning | Example |
|---|---|---|
| `*` | a list, and how many parts it has | `*2\r\n` |
| `$` | a text, and how many bytes it has | `$3\r\nada\r\n` |
| `:` | a number | `:42\r\n` |
| `+` | a short status | `+OK\r\n` |
| `-` | an error | `-ERR unknown command\r\n` |

`$-1` means "nothing". It is different from `$0`, the empty text.

## Why the length comes first

A text may contain anything, even `\r\n` or something that looks like a command. Because the length is
announced, nobody has to search for the end, and no text can pretend to be a command.

It also shows when something is still missing. That matters more than it seems:

![A server that treats one read as one command understands 200, 20, 1 and 0 of 200 commands](diagrams/one-read.svg)

The experiment behind this picture: [experiments](experiments.md#-is-one-network-read-one-command)

## Source

[Redis protocol specification](https://redis.io/docs/latest/develop/reference/protocol-spec/)
