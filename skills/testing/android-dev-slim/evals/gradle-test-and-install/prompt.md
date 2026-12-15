---
tags: [android-dev-slim, trigger]
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Run ./gradlew :app:testDebugUnitTest, then adb install app/build/outputs/apk/debug/app-debug.apk.
