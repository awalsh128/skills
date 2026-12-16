# Worker brief template

Copy this into the worker's first message and fill every section. Delete a section only when it truly does not
apply, and say so in the brief. The worker starts with nothing else, so names, paths and commands go in full.
Replace the bracketed text. The example is for an invented notes app.

```markdown
## Goal

[The goal in the person's words, quoted. Then one sentence on why it matters now.]

## What is true today

- Repo and branch: [path and branch name]. Work only in this worktree.
- Relevant code: [paths, with one line each on what they do]
- Known problems that touch this work: [list, or "none known"]
- Decisions in force: [each earlier decision that applies, with its date and who made it]
- Checked by the orchestrator: [each fact it verified, with the evidence: the command run or the file read]
- Believed, not checked: [each fact it has not verified, or "none"]

## What to build

[The change, as a list of concrete behaviours. Say what "done" looks like from the outside.]

## What to leave alone

- Files and folders owned by other workers or agents: [paths, and who owns them]
- Do not change: [settings, generated files, the plan file, dependencies unless named here]
- You may decide alone: [the choices the worker may make without asking, or "none"]
- Anything else the work seems to need: stop and report it. Do not decide it yourself.
- Blocked: report to the orchestrator and stop, with [the report command or channel]. Do not ask the person
  yourself.

## Specs and tests

- Specs the change must match: one or two, each as [path, section or rule ID, and what it settles]
- Search, don't read whole: [decision log path], for [topic]
- Tests to write or update: [paths]. Run only these while you work.
- Acceptance check, which must pass before you report: [exact command]

## Limits

- Heavy runs: one build or test suite at a time, narrow, at low CPU priority. Wait for others to finish first
  (see the wait check in the orchestrator's rules).
- Skills: load [skill names] before you start. Tell any subagent you start to load the same.
- Scripts and loops: run one-off ones under a time limit, such as `timeout 100`. Give longer work its own
  limit. Before you report, check that nothing you started is still running.
- Do not touch the device, account or data named here. Do not erase anything.
- Time budget: [for example, about one hour; say when to stop and report]
- Commit: [choose one: (a) commit on this branch and stop, no push; or (b) commit and push to [branch] once
  the full check passes]. Default is (a). Never merge.

## How to finish

1. Make the change in small steps, running the narrow check after each.
2. Commit on the branch.
3. Fetch and rebase onto [main branch], since another agent may have moved it.
4. Run the acceptance check on the clean tree, and note the commit it covers.
5. Push only if the Limits section says so.
6. Stop any process you started.

## What to report (under [N] words)

- Status: done, or blocked with the reason and the question for the person
- Files changed or created, each with its full path
- Check: the exact command, and whether it passed
- Numbers: every count you state (tests, files, lines) with where it came from
- Not checked: anything you did not verify, including device, accessibility or performance
- Without diffs or logs, unless asked
```

## Worked example

```markdown
## Goal

"Let me export the notes list to a CSV file so I can open it in a spreadsheet." (the person, 2026-03-02)

## What is true today

- Repo and branch: `notes-app`, branch `feat-csv-export`. Work only in this worktree.
- Relevant code: `src/list/NotesList.tsx` renders the list; `src/io/` holds file helpers.
- Decisions in force: the export runs on the device only, with no network call (decided 2026-02-20 by the
  person).
- Checked by the orchestrator: the list screen's tests pass on `main` (`npx vitest run src/list`).
- Believed, not checked: the file helpers already handle UTF-8 (read in `src/io/` but not run).

## What to build

- A "Export CSV" action on the list screen that writes title, created date and tags, one row per note.
- Quote fields that contain commas or quotes.

## What to leave alone

- `src/sync/` belongs to another worker on the sync feature. Do not edit it.
- Do not change `package.json` dependencies.
- You may decide alone: the internal names of the CSV helper functions.
- Anything else the work seems to need: stop and report it.
- Blocked: report with `runpane report --state blocked --question "<question>"`. Do not ask the person
  yourself.

## Specs and tests

- Spec: `docs/specs/export.md`, section 3.2, which settles the column order and the quoting rules.
- Search, don't read whole: `docs/decisions.md`, for export.
- Tests: `src/io/csv.test.ts`. Run only this file while you work.
- Acceptance check: `npx vitest run src/io/csv.test.ts`

## Limits

- Heavy runs: none expected. Time budget about one hour.
- Skills: load the `unit-tests` skill before you write tests. Tell any subagent you start to load it too.
- Commit: (a). Commit on `feat-csv-export` and stop. Do not push. Never merge.

## How to finish

1. Make the change in small steps, running the narrow check after each.
2. Commit on the branch.
3. Fetch and rebase onto `main`, since another agent may have moved it.
4. Run the acceptance check on the clean tree, and note the commit it covers.
5. Push only if the Limits section says so.
6. Stop any process you started.

## What to report (under 200 words)

- Status, files changed, check result, numbers with their source, and what you did not check (for example,
  opening the CSV in a spreadsheet).
```
