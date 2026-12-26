# 🧠 Decisions

Every page has the problem, the alternatives, the decision and its price.

| | Decision | The price |
|---|---|---|
| [0001](0001-one-thread.md) | one thread, only the standard library | one slow command makes everybody wait |
| [0002](0002-log-of-commands.md) | save a log of commands | the log has to be shortened |
| [0003](0003-no-expiry-while-loading.md) | nothing expires while the log is loading | every expiry must be written down |
| [0004](0004-sorted-queue-for-deadlines.md) | a sorted queue for deadlines | extra memory for each deadline |
| [0005](0005-one-trip-for-all.md) | one trip to the disk for all waiting clients | a client that is alone waits longer |
| [0006](0006-compare-with-the-original.md) | the official server decides what is right | the tests depend on one version of Redis |
