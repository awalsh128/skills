---
tags: [init-agentic-config]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
append_system_prompt: |
  The user's personal baseline, already loaded from ~/.claude/CLAUDE.md:
  - Never push without asking.
  A repo's CLAUDE.md may replace a rule here under its `## Overrides` heading. There, the repo wins.
---

Set up the agentic configuration for this repo, bringing in what is already here. I approve every change to
files inside this repo that your proposal needs. Do not touch my personal files. No overrides, no hooks, don't
make the orchestrator the default. Nobody can answer further questions.
