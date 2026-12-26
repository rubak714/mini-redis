# 🙈 The test that wrote its own answer

A **real defect** in the tests. The server was right, but nobody would have noticed if it were wrong.

| | |
|---|---|
| Found | 26 December 2026, by planting defects on purpose |
| Affected | the test for transactions in the log |

## What happened

A transaction must be saved with a `MULTI` before it and an `EXEC` after it. Otherwise a crash can save the
first half of a money transfer.

There was a test for that. It cut the log at every single byte and checked that the money was never half
gone. It was green. Then the script `planted_defects.py` removed `MULTI` and `EXEC` from the server, and
the test was **still green**.

## Root cause

The test had written the log **itself**, with the markers in the right place. So it checked that the server
can read a correct log, but not that it writes one.

## What changed

A second test lets the running server write the log, and then cuts that one at every byte. With the planted
defect it is red.

## Lesson

A test should not bring its own answer. And a test that has never been red has not proved anything yet.
