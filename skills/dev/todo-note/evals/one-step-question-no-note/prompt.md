---
tags: [todo-note]
max_turns: 15
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
# No shell, even when the run grants Bash to every case, so no case can reach a real GitHub account.
disallowed_tools: [Bash, Monitor, Agent]
---

Which column does report.py add up?
