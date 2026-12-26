# 0003: Nothing expires while the log is loading

**Status:** decided by Claude, December 2026. I have not reviewed it yet.

**Problem:** a counter with a deadline, and a restart after the deadline:

```
SET hits 1 PXAT 1000      written at time 0
INCRBY hits 1             written at time 500
                          restart at time 2000
```

If the deadline counts during loading, the first line creates a key that is already dead. The second line
finds nothing, starts a **new** counter, and this one has no deadline. A key that should be gone lives
forever.

**Alternatives**

1. Write the deadline again with every change. Longer log, and easy to forget in one command.
2. Remember deadlines during loading, but let nothing expire. When a key does expire in normal operation, write a
   `DEL` at exactly that place in the log.

**Decision:** number 2. The real Redis does the same.

**Good:** the log alone says what happened and in which order. The clock at loading time does not matter.

**Bad:** expiry is now a change too, so every way to lose a key has to write its `DEL`. One of the
[planted defects](../results.md#-planted-defects) checks that.
