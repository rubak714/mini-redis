# 0005: One trip to the disk for all waiting clients

**Status:** decided by Claude, December 2026. I have not reviewed it yet.

**Problem:** with `--fsync always`, every reply waits until the change is really on the disk. With 50
clients the server made one trip to the disk for each of them, and reached only 6,296 changes per second.

**Alternatives**

1. Reply first and save a little later. Fast, but then "OK" is a lie.
2. Let the clients that are ready at the same moment go first, then save all their changes with one trip,
   and only then answer all of them.

**Decision:** number 2.

| 50 clients | Before | After |
|---|---:|---:|
| `SET`, on the disk before the reply | 6,296 per second | 36,799 per second |
| `GET`, nothing to save | 30,864 per second | 75,949 per second |
| One single client, `GET` | 18,484 per second | 16,064 per second |

The second line was a surprise. Sending the answers together also saves work on both sides of the connection.

**Bad:** a client that is alone waits a little longer, as the last line shows. And the order became more
delicate, which led to a [real defect](../defects/03-the-overtaking-message.md) on the same day.
