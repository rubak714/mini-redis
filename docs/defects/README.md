# 🐞 Defects found in this project

Nothing here was staged.

| Defect | How it was found | What changed |
|---|---|---|
| [A key could expire in the middle of a command](01-the-key-that-died-too-early.md), and the log refused to load | asking "what if the time runs out right here?" | the clock stands still while a command runs |
| [A test could not notice a missing transaction marker](02-the-blind-test.md) | eight planted defects, one was missed | a new test uses the log of the real server |
| [A message overtook the answer to `SUBSCRIBE`](03-the-overtaking-message.md) | reading the new code again | messages and replies take the same way |
| Renaming a key to its own name stopped transactions of other clients | comparing with the official server | no change, no warning |
| Deleting everything stopped transactions that watched a key which did not even exist | comparing with the official server | only keys that existed count |
| An empty data store was replaced by a new one, together with its clock | a test with its own clock | in Python an empty container counts as "false", so the code now asks for `None` |
| Two tests failed on Windows and one on macOS | the first run on GitHub | the tests, the server was fine |
