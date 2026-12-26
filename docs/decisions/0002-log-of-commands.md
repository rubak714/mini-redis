# 0002: Save a log of commands, not a picture of the data

**Status:** decided by Claude, December 2026. I have not reviewed it yet.

**Problem:** the data is in memory and must survive a crash.

**Alternatives**

1. Write all data to a file every few minutes. Simple and fast to load, but the last minutes are lost.
2. Write every change to the end of a file, before the client gets its reply.
3. Use a database such as SQLite. Reliable, but then the interesting part is done by somebody else.

**Decision:** number 2. The file contains ordinary Redis commands, so the parser and the commands that already exist can load
it.

**Good:** a confirmed change is never lost when the program crashes.

**Bad:** the file grows with every change and has to be shortened from time to time. The server pauses
while it does that. Redis uses a second process for it.
