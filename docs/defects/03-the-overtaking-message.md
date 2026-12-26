# 🏎️ The message that overtook its own subscription

A **real defect**, created by an improvement on the same day.

| | |
|---|---|
| Found | 26 December 2026, by reading the new code again |
| Affected | a few commits on this day, never a released version |

## What happened

To make the server faster, [all waiting clients are answered together](../decisions/0005-one-trip-for-all.md).
Replies now wait for a short moment. Published messages did not: they still went out at once.

```mermaid
sequenceDiagram
  participant L as Listener
  participant S as mini-redis
  participant P as Publisher
  L->>S: SUBSCRIBE news
  Note over S: the answer waits
  P->>S: PUBLISH news hi
  S-->>L: message: hi
  Note over L: a message? I am not subscribed yet!
  S-->>L: you are subscribed
```

This only happens when both commands arrive at the same moment. All existing tests were green.

## What changed

Messages now take the same way as replies, so nothing can overtake. A test sends both commands at the same
moment. Before the change it never finished, because the order was wrong.

## Lesson

When one thing starts to wait, look at everything that used to travel next to it.
