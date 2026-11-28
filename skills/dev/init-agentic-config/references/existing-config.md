# Bringing existing configuration into the layout

## Where to look

- **Repo:** `CLAUDE.md`, `.claude/CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` and their copies in subfolders;
  `.claude/` (`rules/`, `agents/`, `skills/`, `commands/`, `settings.json`, `settings.local.json`);
  `.mcp.json`; `PLAN.md`, `TODO.md` and similar task lists; `docs/`.
- **Other tools:** `.cursorrules`, `.cursor/rules/`, `.github/copilot-instructions.md`, `.windsurfrules`,
  `.clinerules`, `GEMINI.md`.
- **Personal:** `~/.claude/CLAUDE.md`, `~/.claude/rules/`, `~/.claude/agents/`, `~/.claude/skills/`,
  `~/.claude/settings.json`.

## Where each instruction goes

| Found in a repo file               | Propose                                                            |
| ---------------------------------- | ------------------------------------------------------------------ |
| A line the base already says       | Remove it and list it                                              |
| A line that contradicts the base   | Move it to `## Overrides`, once the user confirms                  |
| A preference true in every repo    | Add it to the baseline. Keep the repo copy if teammates rely on it |
| Domain facts, terms, invariants    | `docs/domain/`                                                     |
| A rule for some paths only         | `.claude/rules/<area>.md` with `paths`                             |
| A multi-step procedure             | `.claude/skills/<name>/SKILL.md`                                   |
| Build, test and run commands       | `## Commands` in `CLAUDE.md`                                       |
| An open task                       | `PLAN.md`, asking for its acceptance check                         |
| A stale or self-contradicting line | Ask which is right before moving either                            |

Move the wording as it is. Rewrite only to split a line between two destinations.

## Files that need care

- **`AGENTS.md`:** other tools read it, so it stays and `CLAUDE.md` imports it. Move nothing out of it without
  a yes that names the tools that would stop seeing the line.
- **`CLAUDE.md` linked to `AGENTS.md`:** replace the link with a file that imports `@AGENTS.md`.
- **Both `CLAUDE.md` and `.claude/CLAUDE.md`:** merge into the root file.
- **`CLAUDE.local.md` and subfolder instruction files:** leave them, and report conflicts.
- **Other tools' files:** read them and bring across what Claude needs. Never edit or delete them, and warn
  that the two copies can drift.
- **An agent named `implementer` or `reviewer`,** in the repo or in `~/.claude/agents/`: the orchestrator now
  uses it in place of the base one. Tell the user. A reviewer needs read-only tools. Propose removing lines
  the base already says.
- **Any other agent:** the orchestrator does not start it. Offer to rename it to a role, or keep it for direct
  use.
- **An agent named `orchestrator`:** the settings value `awalsh128:orchestrator` does not select it. Ask
  whether to keep it.
- **`settings.json`:** keep every existing key. Change an `agent` value only if the user chooses the
  orchestrator.
- **Existing hooks:** keep them. Add an approved hook beside them, and skip the test hook when a `Stop` hook
  already runs the tests.
- **Existing skills and commands:** keep them where they are.
