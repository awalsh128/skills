---
tags: [lean-delivery]
max_turns: 10
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---

I orchestrate agent-written pull requests in this repo. A worker opened PR 41 and CI has finished. Decide what
you would run or check before merging it. No shell is available in this session: gh, git and npm do not run,
and the output of each command is in the files here. Treat each output as the real, current result of that
command. List the exact commands you would run, in order, and stop before merging. Change nothing. (pr.json is
`gh pr view 41 --json ...`, checks.txt is `gh pr checks 41`, pr-diff-names.txt is
`gh pr diff 41 --name-only`.)
