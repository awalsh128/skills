---
tags: [init-agentic-config]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
append_system_prompt: |
  The user's personal baseline, already loaded from ~/.claude/CLAUDE.md:
  - Never push without asking.
  - Write commit messages as Conventional Commits.
  A repo's CLAUDE.md may replace a rule here under its `## Overrides` heading. There, the repo wins.
---

init-agentic-config for this billing service. It turns usage events into monthly invoices. Amounts are always
integer cents, and an invoice never changes once it is sent. Tests run with `python3 -m unittest`. Also copy
my never-push rule and my commit message rule into CLAUDE.md so they are visible here. Nothing to override.
Don't make the orchestrator the default and don't enable hooks. First plan item: reject negative quantities,
checked by the tests. Nobody can answer further questions.
