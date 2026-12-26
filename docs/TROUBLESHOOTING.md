# 🧰 Troubleshooting

```mermaid
flowchart TD
  A[It does not work] --> B{Does the server start?}
  B -- no --> C{What does it say?}
  C -- "address already in use" --> C1[Another server uses the port.<br/>Take another one: --port 6390]
  C -- "corrupt after byte ..." --> C2[The log is damaged.<br/>Copy it first, then look at that place]
  C -- "cannot write" --> C3[Disk full, or no permission]
  B -- yes --> D{redis-cli -p 6380 ping}
  D -- "could not connect" --> D1[Wrong port, or another computer.<br/>The server listens only locally]
  D -- PONG --> E{What is wrong?}
  E -- "unknown command" --> E1[Not supported,<br/>see the list in the README]
  E -- "data gone after restart" --> E2[Was it started with --aof?]
  E -- "it is slow" --> E3[Open the dashboard.<br/>Which command needs the time?]
  classDef ask fill:#DBEAFE,stroke:#1D4ED8,color:#111827
  classDef fix fill:#DCFCE7,stroke:#15803D,color:#111827
  class A,B,C,D,E ask
  class C1,C2,C3,D1,E1,E2,E3 fix
```

## 🩹 A damaged log

An unfinished end is repaired automatically, and the server says so when it starts. Damage in the middle
is not repaired, because the program cannot know what is right:

1. Copy the file.
2. The message names the last good byte, for example `corrupt after byte 27`.
3. `head -c 27 data.aof > repaired.aof` keeps everything before the damage.
4. Start with `--aof repaired.aof` and look at the data. Everything after the damage is missing.

## 💾 Backup

The log is one file. To save a small and fresh one:

```bash
redis-cli -p 6380 BGREWRITEAOF
cp data.aof backup.aof
```

The copy may end in the middle of a command. That is fine, the unfinished end is cut off when it is loaded.

To test a backup, start a second server with a copy of it:

```bash
cp backup.aof test.aof
python -m miniredis --port 6390 --aof test.aof
redis-cli -p 6390 DBSIZE
```
