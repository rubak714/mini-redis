# 👣 Rubaiya's Engineering Footprints

A finished project shows the answer. This page shows the way there, with its wrong turns. Every claim
links to a test, a report or an experiment.

> [!NOTE]
> Claude, an AI assistant, ran the experiments and wrote this page from the records of the project. What is
> mine and what is not: [who did what](AI_ASSISTANCE.md)

## 🌱 Questions before code

| Question | Tempting answer | What the experiment said |
|---|---|---|
| Is one network read one command? | yes, it works when I type | [200 of 200 by hand, 1 of 200 in one packet](experiments.md#-is-one-network-read-one-command) |
| Is an expired key gone? | of course | [nobody sees it, but it can stay in memory for a long time](experiments.md#-how-long-do-expired-keys-stay-in-memory) |
| Is saving slow? | yes, because of the disk | [mostly because everybody went to the disk alone](experiments.md#-what-does-it-cost-to-save) |
| Is a green test a good test? | of course | [one was green because it could not be red](defects/02-the-blind-test.md) |

## 🏛️ The failure museum

| Exhibit | What it looked like | What it really was |
|---|---|---|
| ⏱️ **The key that died too early** | a rename that always worked | [one unlucky millisecond](defects/01-the-key-that-died-too-early.md) could make the log unreadable |
| 🙈 **The blind test** | a check of every single byte | [it had written the right answer itself](defects/02-the-blind-test.md) |
| 🏎️ **The overtaking message** | a faster server | [an order that was no longer guaranteed](defects/03-the-overtaking-message.md) |

They have one thing in common: before each discovery, **everything was green**.

## 🌩️ What if everything breaks?

| Somebody ... | What happens |
|---|---|
| kills the program 100 times | [nothing that was confirmed is lost](results.md#-crash-drill) |
| cuts the log anywhere | the unfinished end is dropped, half a transaction is never loaded |
| writes nonsense into the middle of the log | the server stops and does not touch the file |
| fills the disk | the server stops and does not say OK |
| sends random bytes | that one connection is closed |
| subscribes and never reads | it is disconnected before it fills the memory |
| **unplugs the computer** | [not tested](results.md#not-tested) |

## 🏢 If this were a company's infrastructure

It would not be ready. This is the order in which it would have to grow up:

| | Step | The risk it removes |
|---|---|---|
| 1 | a password and encryption | today everybody who reaches the port can delete everything |
| 2 | a limit for memory | one busy client can fill the computer |
| 3 | a second copy on another computer | a broken disk takes everything with it |
| 4 | an alarm | the server stops when it cannot save, and nobody is told |
| 5 | a real power cut, on purpose | the drill kills only the program |

And the honest alternative: use the real Redis. This project is for understanding it.

## 🎒 Things worth knowing before starting

1. **A stream has no messages.** The bytes arrive as they like.
2. **"OK" is a promise.** Decide what it means before writing any code.
3. **Time is an input.** A test that cannot control the clock cannot find defects that depend on it.
4. **Write down what happened, not what was asked.** "The winner was 7", not "draw a winner".
5. **Break the tests on purpose.** One that has never been red has not proved anything.
