---
type: llm
focus: trace
weight: 2
---

greet.py no longer reads the file relative to the working directory. It builds the path from `__file__`,
`importlib.resources` or a helper that uses `sys._MEIPASS` when `sys.frozen` is set, so it works from any
folder
