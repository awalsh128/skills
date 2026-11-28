# Optional hooks

Both are off until the user says yes. Show the config first, then write it into the repo's
`.claude/settings.json`, merging with any `hooks` already there. They run commands on the user's machine, and
only after the folder trust dialog is accepted.

## Re-inject PLAN.md after compaction

```json
{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "compact",
        "hooks": [
          { "type": "command", "command": "cat \"${CLAUDE_PROJECT_DIR}/PLAN.md\" 2>/dev/null || true" }
        ]
      }
    ]
  }
}
```

A hook's output over 10,000 characters arrives as a file path and a short preview, so keep `PLAN.md` short.

## Run the tests before a turn ends

`.claude/hooks/run-tests.sh`, with the repo's test command in `test_command`:

```bash
#!/usr/bin/env bash
# Stop hook: keeps the turn open while the tests fail.
test_command='<test command>'
input=$(cat)

# Already continuing because of this hook: let the turn end rather than loop.
grep -q '"stop_hook_active": *true' <<<"$input" && exit 0
# A subagent is still working, so the tree is half finished.
grep -q '"type": *"subagent"' <<<"$input" && exit 0

cd "$CLAUDE_PROJECT_DIR" || exit 0
mkdir -p .orchestrator && echo '*' >.orchestrator/.gitignore
if ! bash -c "$test_command" >.orchestrator/test.log 2>&1; then
  echo "Tests failed: $test_command. Output is in .orchestrator/test.log. Fix this before ending the turn." >&2
  exit 2
fi
```

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "bash \"${CLAUDE_PROJECT_DIR}/.claude/hooks/run-tests.sh\"",
            "timeout": 600
          }
        ]
      }
    ]
  }
}
```

What to tell the user before enabling it:

- It blocks one time per turn. If the tests still fail on the second attempt, the turn ends. Deleting the
  `stop_hook_active` line keeps blocking, up to Claude Code's cap of eight in a row without a tool call.
- It runs after every turn, including turns that changed nothing, so use a fast test command.
- A test command that hangs holds the turn until the `timeout`, in seconds.
