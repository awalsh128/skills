---
tags: [lean-delivery]
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---

I orchestrate agent-written pull requests in this repo. Write the brief you would give a worker agent for this
change, which it will deliver as a pull request: `total` in cart.py raises ValueError for a negative price.
Include the steps it follows and the approval and review rounds. Reply with the brief only; change no files.
