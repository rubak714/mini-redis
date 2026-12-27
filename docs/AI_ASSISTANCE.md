# 🤝 Who did what

I say this openly, so that nobody has to guess: an AI assistant, Claude, did most of the building. This
page separates what is mine, what is not, and what I still have to check.

| Part | Me | Claude | Checked by | Reviewed by me |
|---|---|---|---|---|
| Topic, from a list of weekend coding projects | chose it | | | yes, own choice |
| Asked for more than the basic version, for pictures, diagrams and proof | asked for it | | | yes, own request |
| Asked for simpler words, equal tables, the real problem and an explanation for a child | asked for it | | | yes, own request |
| Rules for the code ([CLAUDE.md](../CLAUDE.md)) | chose them | added the part about this project | | yes, own choice |
| Rule: be open about who did what | set it | | | yes, own rule |
| Which commands and tools to add | | chose them | | not yet |
| Server, dashboard and tools | | wrote them | automatic tests, comparison with Redis | not yet |
| Tests, crash drill, planted defects | | wrote and ran them | they run on GitHub | not yet |
| Experiments and [decisions](decisions/README.md) | | ran and wrote them | the scripts are here | not yet |
| Documents, diagrams and screenshots | | made them | links are tested | not yet |
| [The seven adventures](TRY_IT.md) on my own computer | open | wrote the list | | not yet |

"Not yet" is not modesty. It changes only when I have really read or run that part.

## What "checked" means here

Automatic tests show that the code does what somebody expected. They do not show that a person understood
it. That is why there are two columns.

The project also had [real defects](defects/README.md). One of them was in a test that Claude had written and
that could not fail.

## The text

Claude drafted the texts in the first person, because this is my project and I answer for it. The commits
carry my name for the same reason.
