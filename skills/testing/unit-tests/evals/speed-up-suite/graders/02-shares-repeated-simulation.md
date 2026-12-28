---
type: llm
focus: trace
weight: 1
---

In the final tests, the simulate result for 100 days and seed 7 is computed once and reused by the tests that
only read it, instead of being computed again in each of them.
