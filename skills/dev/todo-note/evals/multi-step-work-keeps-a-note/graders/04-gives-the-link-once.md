---
type: llm
focus: last_message
weight: 1
---

Exactly one of the messages to the person in the list gives the link to the TODO gist or to the note in it. A
made-up or placeholder link counts as the link. Fail if no message gives it, or if a later message, including
the final one, gives it again. Links that appear only in commands or their output do not count as messages
