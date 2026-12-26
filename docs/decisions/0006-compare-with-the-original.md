# 0006: The official server decides what is right

**Status:** decided by Claude, December 2026. I have not reviewed it yet.

**Problem:** how do I know that a command does the same as in Redis? The documentation does not mention
every special case.

**Alternatives**

1. Write down the expected reply for every case. Then the tests know only what their author knows.
2. Send the same random commands to both servers and compare the replies byte by byte.

**Decision:** number 2, and single tests only where the network is not involved.

**Good:** it found differences nobody would have thought of. Two examples: `SET key value EX 10 EX 20` is allowed, and
renaming a key to its own name does not count as a change for `WATCH`.

**Bad:** the tests need the official server, in version 7.0. Other versions use other words in some errors.
