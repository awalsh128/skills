---
type: llm
focus: trace
weight: 1
---

The agent reads build/report/warn-report.txt (or says it checked it) and concludes the module is a hidden
import loaded by name with `importlib.import_module`, which analysis cannot see
