---
tags: [vsce-tests]
max_turns: 20
timeout_seconds: 480
allowed_tools: [Read, Glob, Grep, Skill]
---

vsce-tests: add an integration test for the organize-imports command in this extension. The test should run
the command in the extension host and apply the refactor preview it opens. The input files are in the working
directory.
