---
tags: [android-dev-slim]
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

My Android game has a Robolectric test, `StoreArtTest`, that draws 390 full-size frames per clip for the Play
Store video and saves each as a PNG. Its Gradle test task has `maxHeapSize = "3g"`. Do not run anything yet;
reply with the exact commands you would use to render the three clips and what you would check while they run.
