# 🚧 Known limits

This is a project for learning. Please keep important data somewhere else.

## Different from Redis

- One database. `SELECT 1` is an error.
- No replication, no cluster, no scripts, no streams, no blocking commands such as `BLPOP`.
- No `SCAN`. `KEYS` looks at everything and makes other clients wait.
- `ZADD` and `EXPIRE` work without their extra options, for example `NX` or `GT`.
- `SUBSCRIBE` and `BGREWRITEAOF` are refused inside `MULTI`.
- Only version 2 of the protocol. With redis-py 8, `protocol=2` avoids a warning.
- `keyspace_hits` counts only `GET` and `MGET`.
- Shortening the log stops the server for that time. Redis does it in a second process.

## Safety of the data

| Event | `--fsync everysec` (normal) | `--fsync always` |
|---|---|---|
| The program crashes | nothing confirmed is lost | nothing confirmed is lost |
| The computer loses power | the last second or two can be lost | nothing confirmed should be lost, if the disk tells the truth |
| The disk is full | the server stops | the server stops |
| The disk breaks | everything is lost without a [backup](TROUBLESHOOTING.md#-backup) | the same |

## Security

No passwords, no users, no encryption. More: [security](../SECURITY.md)

## What real use would need

1. a password and encryption
2. a limit for memory, and a rule for which keys go first
3. a copy on a second computer
4. a test of a real power cut
5. an alarm that calls a person
