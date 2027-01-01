---
tags: [android-project, trigger]
max_turns: 12
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
disallowed_tools: [Bash, Monitor, Agent, WebFetch, WebSearch]
---

The score screen of my Compose app stutters on my phone while the ring spins, and Layout Inspector shows the
whole screen recomposing on every frame. The code is in app/src/main/java/com/example/app/ScoreScreen.kt. Why
does it happen, and how should I fix it? Change no files; just tell me.
