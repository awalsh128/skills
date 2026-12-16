# Personal baseline template

For `~/.claude/CLAUDE.md`. Keep only preferences that hold in every repo, and keep it short: it loads in every
session and every subagent. Fill it in from the user's answers and the preferences found in existing files,
and show the result before writing. Add these sections to an existing file rather than replacing it, and skip
any it already covers.

```markdown
## Working preferences

- <how you want replies and summaries>
- <when to ask before acting, such as before pushing or deleting>
- <tools or conventions you use everywhere>

## Machine load

- <optional, when agents share this machine: one heavy build or test suite at a time, and a wait for another
  is bounded (`timeout`) with a pattern that cannot match its own command line, such as `[v]itest`>
- <optional: one-off scripts and loops run under a time limit (`timeout 100`), and a worker checks before it
  reports that nothing it started still runs>

## Layers

- A repo's `CLAUDE.md` may replace a rule here under its `## Overrides` heading. There, the repo wins.
- Domain facts belong in the repo, not in this file.
```

Claude Code concatenates user and project instructions and does not rank them, so the first bullet under
`## Layers` is what makes a repo override win.
