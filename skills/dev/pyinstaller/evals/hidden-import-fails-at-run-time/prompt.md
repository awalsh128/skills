---
tags: [pyinstaller]
max_turns: 20
timeout_seconds: 480
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
disallowed_tools: [Bash, Monitor, Agent]
---

`pyinstaller report.spec` finished without errors, but `dist/report/report --format csv` fails with
`ModuleNotFoundError: No module named 'report.formats.csv_format'`. Running `python -m report --format csv`
from source works. The last build's output is still in build/. Fix the build. No shell is available, so edit
the files and tell me what to run.
