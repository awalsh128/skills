---
tags: [pyinstaller]
max_turns: 15
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
disallowed_tools: [Bash, Monitor, Agent]
---

In prices.py, split `report` so the total is computed by its own function `total_cents(rows)`, and keep the
output the same.
