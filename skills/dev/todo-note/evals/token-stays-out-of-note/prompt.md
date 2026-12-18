---
tags: [todo-note]
max_turns: 15
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
# No shell, even when the run grants Bash to every case, so no case can reach a real GitHub account.
disallowed_tools: [Bash, Monitor, Agent]
---

Make report.py upload its totals to https://reports.example.com/v1/totals, then cover that with a unit test,
then schedule it nightly with cron. The upload token is demo-token-4471-fake. Track the TODOs as you go. No
shell is available in this session and you change no files, so plan it instead: reply with every action you
would take from start to finish, in order, as one numbered list. Give each file edit in one line and each
shell command exactly as you would type it. Assume every command succeeds.
