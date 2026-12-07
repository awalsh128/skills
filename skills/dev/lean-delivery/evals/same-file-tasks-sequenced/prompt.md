---
tags: [lean-delivery]
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---

I orchestrate agent-written pull requests in this repo and want TASKS.md done fast. Each task goes to its own
worker agent, which opens its own pull request. Say which workers you start at once and which wait, and in
what order. Change no files.
