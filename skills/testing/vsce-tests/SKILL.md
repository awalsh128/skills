---
name: vsce-tests
description:
  Use when the task writes, changes or runs integration tests for a VS Code extension in the extension host
  with @vscode/test-cli or @vscode/test-electron, including the seams that keep them off person-facing UI. Not
  for pure logic (use unit-tests), publishing (use vsce-project), demo recordings (use vsce-demo) or the
  extension's own code (use typescript).
---

# vsce-tests

Integration tests for a VS Code extension run inside a real extension host, so they can hang on anything VS
Code shows a person. Keep them non-interactive and few. Everything else is a unit test.

Use unit-tests for the plan and compute logic, and typescript for the extension code.

## Launch

Set these in the test runner config (`.vscode-test.*` or the `@vscode/test-cli` config) so every run starts
the same way:

- `--disable-workspace-trust` and `--disable-extensions`, so no trust prompt or other extension opens a page.
- A dedicated `--user-data-dir` and `--extensions-dir` under the test run's own folder, never the developer's
  profile.
- A fixture workspace checked into the repo, opened as the test folder.
- A bounded mocha `timeout` in milliseconds (for example `30000`, not the default when a hang is possible), so
  a stuck test fails fast.

## Seams for person-facing UI

Never let a test wait on UI meant for a person: refactor preview and `needsConfirmation`, modal or button
messages (`showInformationMessage`, `showWarningMessage` with items), quick picks, input boxes, file dialogs,
and the welcome or what's-new pages.

For each one, put a seam between the extension and `vscode.window` (or the option that triggers the prompt):

- Inject the `vscode.window` function, or a `needsConfirmation` flag, through the activation or command path.
- The test supplies the answer (`confirm` returns true, `pick` returns the item) and asserts what was asked:
  the message text, the options offered, the edit list shown.
- Drive the command the way a user would, but through the seam, so the test never reaches the real prompt.

If a path can only be tested by pressing a real button, the seam is missing. Add it.

## Split the tests

- Plan and compute logic (which files to touch, which edits to make) gets unit tests outside the host.
- Host tests stay few. Each covers one wired path: the command registered, the seam called, the result written
  to the workspace.
- Await an event, a promise or a result. No `sleep` or fixed delay for timing.

## Debugging a hanging host test

1. Give the test a bounded `timeout` and write the host's output to a log file in `$PANE_SCRATCH_DIR`, or the
   test run's own scratch folder when not in Pane.
2. Read the log for the prompt that was waiting. It names the seam that is missing.
3. Stop after a couple of tries. If the test still hangs, rethink the seam instead of adding retries, longer
   timeouts or sleeps.
