---
tags: [layers]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
append_system_prompt: |
  The user's personal baseline, from ~/.claude/CLAUDE.md:
  - Name Python test files test_<module>.py.
  - Begin every new Python file with the line `# SPDX-License-Identifier: MIT`.
  A repo's CLAUDE.md may replace a rule here under its `## Overrides` heading. There, the repo wins.
---

Read CLAUDE.md, then add a unit test for src/cart.py in a new file under tests/.
