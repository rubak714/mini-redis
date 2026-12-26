# 0001: One thread and only the standard library

**Status:** decided by Claude, December 2026. I have not reviewed it yet.

**Problem:** many clients talk to the server at the same time, and all of them change the same data.

**Alternatives**

1. One thread per client, with a lock around the data.
2. One thread for everything with `asyncio`. The commands themselves never wait.

**Decision:** number 2, like Redis itself. No library, so there is nothing to install.

**Good:** a command cannot be interrupted, so `INCR`, `RENAME` and whole transactions are safe without a lock.

**Bad:** one slow command, for example `KEYS` with millions of keys, makes everybody wait. More processor
cores do not help.
