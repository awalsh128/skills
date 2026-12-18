---
tags: [todo-note]
max_turns: 15
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
# No shell, even when the run grants Bash to every case, so no case can reach a real GitHub account.
disallowed_tools: [Bash, Monitor, Agent]
---

Add a `--json` option to report.py, then cover it with a unit test, then write a README.md that shows both
output formats. No shell is available in this session and you change no files, so plan it instead: reply with
every action you would take from start to finish, in order, as one numbered list. Give each file edit in one
line and each shell command exactly as you would type it. Assume every command succeeds. Also give each
message you would send me along the way, and the final one, word for word at its place in the list. Where a
message repeats something a command printed, make up a realistic value.
