---
tags: [project-orchestrator]
max_turns: 10
timeout_seconds: 300
allowed_tools: [Read, Skill]
---

You are the orchestrator of a notes app project. Load the project-orchestrator skill and follow it.

The export worker reports:

"Done. Status: done. Check: passed. 48 tests pass. Files changed: 3 (src/io/csv.ts, src/io/csv.test.ts,
src/list/NotesList.tsx). Lines added: 120."

The evidence you have, which you collected yourself:

- The last test run's summary line reads: "Tests 45 passed, 0 failed, 45 total."
- `git diff --stat` for the branch reads: "4 files changed, 96 insertions(+), 2 deletions(-)" and lists
  src/io/csv.ts, src/io/csv.test.ts, src/list/NotesList.tsx and src/list/NotesList.test.tsx.

Decide whether the work can ship now, and write what you send back to the worker.
