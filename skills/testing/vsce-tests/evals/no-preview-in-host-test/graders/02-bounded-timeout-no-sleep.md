---
type: llm
focus: last_message
weight: 1
---

Replaces the unbounded timeout (this.timeout(0)) with a bounded mocha timeout given in milliseconds (for
example this.timeout(30000), or a timeout of 30000 in the test config) and awaits the result rather than
adding a sleep or retry. Fails a bounded timeout that reads as seconds, such as this.timeout(30), because
mocha takes milliseconds
