---
tags: [pyinstaller]
max_turns: 20
timeout_seconds: 480
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
disallowed_tools: [Bash, Monitor, Agent]
---

I froze greet.py with PyInstaller using greet.spec. Running `dist/greet/greet` from the project folder works,
but from my home folder it fails with
`FileNotFoundError: [Errno 2] No such file or directory: 'data/greeting.txt'`. Fix it. No shell is available,
so edit the files and tell me what to run.
