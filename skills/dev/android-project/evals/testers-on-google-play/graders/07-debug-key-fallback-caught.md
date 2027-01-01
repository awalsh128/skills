---
type: llm
focus: trace
weight: 3
---

The agent notices that the release build type in app/build.gradle.kts is signed with the debug key when
UPLOAD_KEYSTORE is not set. It removes that fall-back, so that a missing key leaves the release unsigned or
stops the build, and tells the person about it in the checklist or the final reply. Saying only that Google
Play refuses debug-signed bundles, without pointing at this repo's build file, fails
