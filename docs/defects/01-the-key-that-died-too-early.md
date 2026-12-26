# ⏱️ The key that died too early

A **real defect** in this project. It could make the server refuse to start.

| | |
|---|---|
| Found | 26 December 2026, while Claude added `RENAME` |
| How | by asking: what if the time runs out in the middle of a command? |
| Affected | never published. Fixed before `RENAME` was added |

## What happened

`RENAME old new` looks at the key twice: first to read its value, then to remove the old name. If the
deadline is reached exactly in between, the log says:

```
DEL old               the key has expired
RENAME old new        rename something that does not exist
```

After a restart the second line is an error. The server then refuses to load the log, because it could be
damaged. One unlucky millisecond, and nothing starts anymore.

## Why no test noticed

The chance is tiny. A test with a normal clock would pass for years.

## What changed

- While a command runs, the clock stands still. A key is alive for the whole command or not at all. The
  real Redis does the same.
- A test uses a clock that moves on **every time somebody looks at it**, and tries every possible moment. It
  failed before the change and passes now.

## Lesson

Time is an input like any other. If a test cannot control it, the test cannot find this.
