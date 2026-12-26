# 🧩 Architecture

Contents: [files](#files) · [one command](#the-way-of-one-command) · [saving](#saving-and-loading) ·
[expiry](#two-ways-to-lose-a-key) · [transactions](#transactions) · [checks on GitHub](#checks-on-every-push)

![Block diagram of the server](diagrams/how-it-works.svg)

## Files

```mermaid
flowchart LR
  S["server.py<br/>connections, timing"] --> P["protocol.py<br/>bytes and commands"]
  S --> C["commands/<br/>one file per type"]
  C --> D["store.py<br/>data and deadlines"]
  D --> Z["sortedset.py"]
  S --> A["aof.py<br/>the log file"]
  C -- "every change" --> S
  W["wire.py, dashboard.py<br/>tools, ordinary clients"] -. TCP .-> S
  classDef core fill:#EDE9FE,stroke:#6D28D9,color:#111827
  classDef data fill:#FCE7F3,stroke:#BE185D,color:#111827
  classDef disk fill:#DBEAFE,stroke:#1D4ED8,color:#111827
  classDef tool fill:#CCFBF1,stroke:#0F766E,color:#111827
  class S,P,C core
  class D,Z data
  class A disk
  class W tool
```

| File | Job |
|---|---|
| [`protocol.py`](../miniredis/protocol.py) | turns bytes into commands and replies into bytes |
| [`commands/`](../miniredis/commands/registry.py) | one small function per command, all listed in one table |
| [`store.py`](../miniredis/store.py) | the data, the deadlines, and the sorted queue of deadlines |
| [`sortedset.py`](../miniredis/sortedset.py) | members in order of their score |
| [`aof.py`](../miniredis/aof.py) | writes, loads and shortens the log |
| [`server.py`](../miniredis/server.py) | connections, transactions, background work, shutdown |
| [`wire.py`](../miniredis/wire.py) | explains the bytes of one command |
| [`dashboard.py`](../miniredis/dashboard.py) | the page with the live charts |

## The way of one command

```mermaid
sequenceDiagram
  participant A as Client A
  participant B as Client B
  participant S as mini-redis
  participant L as Log file
  A->>S: SET a 1
  B->>S: INCR b
  Note over S: runs both, one after the other
  S->>L: both changes in one write
  L-->>S: safe (one fsync for both)
  S-->>A: OK
  S-->>B: 1
```

Everything runs in one thread. While a command runs, no other command can run, so `INCR` needs no lock.
The price: one slow command makes everybody wait.

## Saving and loading

The log is a list of ordinary commands, exactly as a client would send them. Loading means: run them
again.

```mermaid
flowchart TD
  A[Start] --> B{Is there a log?}
  B -- no --> G[Ready, empty]
  B -- yes --> C[Run the commands again<br/>deadlines are remembered, but nothing expires]
  C --> D{How does the file end?}
  D -- after a whole command --> F[Ready, with all data]
  D -- in the middle of a command<br/>or of a transaction --> E[Cut off the unfinished part.<br/>Nobody was told it was saved]
  E --> F
  C -- nonsense in the file --> X[Stop, and leave the file alone.<br/>A person has to look at it]
  classDef ok fill:#DCFCE7,stroke:#15803D,color:#111827
  classDef bad fill:#FEE2E2,stroke:#B91C1C,color:#111827
  classDef step fill:#DBEAFE,stroke:#1D4ED8,color:#111827
  class F,G ok
  class X bad
  class A,B,C,D,E step
```

When the log is twice as long as after the last cleaning, and at least 16 MB, it is replaced by the shortest log that
gives the same data. The new file is written next to the old one and then renamed. A crash leaves the old
file or the new one, never a mixture.

## Two ways to lose a key

```mermaid
stateDiagram-v2
  [*] --> Alive: SET with EX
  Alive --> Alive: new deadline, or PERSIST
  Alive --> Overdue: the time is over
  Overdue --> Gone: somebody reads it
  Overdue --> Gone: the queue reaches it, at most 0.1 s later
  Gone --> [*]: DEL is written to the log
```

A key that is overdue is never shown to a client. Why the log needs the `DEL`:
[decision 0003](decisions/0003-no-expiry-while-loading.md)

## Transactions

| Step | What happens |
|---|---|
| `WATCH stock` | the server remembers who is watching this key |
| `MULTI` | from now on, commands are only collected |
| `EXEC`, nobody touched `stock` | all commands run, and the log gets them as one piece |
| `EXEC`, somebody changed `stock` | nothing runs, the client gets "nothing" and can try again |

## Checks on every push

GitHub runs the tests on Linux with Python 3.12, 3.13 and 3.14, on Windows and on macOS. A second job
crashes the server 50 times and plants eight defects: [workflow](../.github/workflows/test.yml)
