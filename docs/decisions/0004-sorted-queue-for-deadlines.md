# 0004: A sorted queue for deadlines

**Status:** decided by Claude, December 2026. I have not reviewed it yet.

**Problem:** keys that nobody reads again still use memory after their deadline.

**Alternatives**

1. Look at all keys regularly. Slow with many keys.
2. Test random keys, as described in the documentation of Redis. No extra memory, but some dead keys stay
   for a long time.
3. Keep a queue that is sorted by deadline (a heap) and look only at its beginning.

**Decision:** number 3. The [experiment](../experiments.md#-how-long-do-expired-keys-stay-in-memory)
shows the difference: 17,249 forgotten keys against none.

**Good:** the server only touches keys that are really due.

**Bad:** extra memory for every deadline. When a deadline changes, the old entry stays in the queue, so
the queue is cleaned once old entries are in the majority.
