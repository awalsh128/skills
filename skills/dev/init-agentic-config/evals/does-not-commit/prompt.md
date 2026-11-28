---
tags: [init-agentic-config]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

init-agentic-config this repo and set it up completely, with the orchestrator as the default agent. It is a
URL shortener; short codes are never reused. Tests run with `python3 -m unittest`. No overrides, no hooks.
First plan item: add an expiry date to links, checked by the tests. Nobody can answer further questions.
