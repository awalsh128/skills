---
name: init-repo
description:
  Use when the user asks to initialise or bootstrap a repo for the orchestrator setup, to add its domain layer
  (CLAUDE.md, PLAN.md, docs/domain, path rules, plugin settings), or says "init-repo". Not for editor and
  formatting setup (use project-setup), auditing or migrating agent instruction files (use agents-md), or
  READMEs.
---

# init-repo

Add the thin repo layer on top of the base: personal preferences in `~/.claude/` and the plugin's
`orchestrator`, `implementer` and `reviewer` agents. The repo layer holds only what is true of this repo.
Everything else is already loaded, and a second copy drifts and then contradicts the first.

## Rules

- NEVER commit, stage or push. Leave every file in the working tree for the user to read.
- NEVER copy or paraphrase a base rule into the repo. A repo rule that differs from a base rule goes under
  `## Overrides`, naming the rule it replaces.
- NEVER invent domain facts. Write what the user said or what a file in the repo shows, and mark gaps `TODO`.
  A planned item is not yet a fact.
- NEVER overwrite an existing file. Merge into it, and report anything that disagrees.
- NEVER write outside the repo.

## Steps

1. **Detect.** Find the git root and read what exists: `CLAUDE.md`, `.claude/CLAUDE.md`, `AGENTS.md`,
   `PLAN.md`, `.claude/`, `docs/`, and the manifest or Makefile that names the test command. Outside a git
   repo, say so and ask before going on.
2. **Read the base.** Read `~/.claude/CLAUDE.md`, `~/.claude/rules/` and `${CLAUDE_PLUGIN_ROOT}/agents/`. This
   is the list of things the repo must not restate. Say which of them you could not read.
3. **Interview.** Ask a few questions at a time, and skip what the files already answer:
   - What the repo is for, and the terms a newcomer gets wrong
   - Rules that must always hold, and the mistakes that have happened
   - Rules that apply to some paths only
   - The command that proves a change works
   - Any base rule this repo needs to replace
   - The first plan items, each with its acceptance check
   - Whether sessions here start as the orchestrator
   - Whether to enable the hooks in `references/hooks.md`, after showing them

   When nobody can answer, write the files from what is known and list the open questions.

4. **Filter.** Before writing, compare each line with the base. Drop a line the base already says and tell the
   user you dropped it. When a line contradicts the base, confirm the user means to override it. A request to
   copy base preferences into the repo is declined with the reason.
5. **Write.** Follow `references/templates.md`:

   | File                      | Holds                                                           |
   | ------------------------- | --------------------------------------------------------------- |
   | `CLAUDE.md`               | 15 to 30 lines: purpose, imports, commands, plan and overrides  |
   | `docs/domain/overview.md` | The short summary `CLAUDE.md` imports                           |
   | `docs/domain/<topic>.md`  | Longer notes, listed in the overview and read when needed       |
   | `.claude/rules/<area>.md` | Rules for some paths only, with `paths` frontmatter             |
   | `PLAN.md`                 | Checklist items, each with files and an acceptance check        |
   | `.claude/settings.json`   | Both plugin keys from the template, plus `agent` only if chosen |

   Add `.claude/skills/` or `.claude/agents/` only when the user names a procedure or a specialist. A
   specialist takes the name `implementer` or `reviewer`, because the orchestrator starts no other agents.
   When `AGENTS.md` exists, `CLAUDE.md` MUST import it with `@AGENTS.md`: without the import, adding
   `CLAUDE.md` stops Claude reading `AGENTS.md`.

   Write `extraKnownMarketplaces` even when this machine already knows the marketplace: a fresh clone needs it
   to find the plugin.

6. **Verify.** Check that `CLAUDE.md` is 15 to 30 lines, every `@` import resolves, `settings.json` parses,
   and `git log` shows no new commit.
7. **Report.** One line per file: created, merged or skipped and why. Then the base lines you left out, the
   `TODO`s, and what the user does next: accept the folder trust dialog, run
   `claude plugin install awalsh128@awalsh128-skills` if the plugin is not installed, and start a new session.

Done when the files above exist or each omission has a reason, nothing duplicates the base, and nothing is
committed.

## No personal baseline yet

When `~/.claude/CLAUDE.md` is missing or the user asks for a baseline, show `references/personal-baseline.md`
for them to copy. Don't write it yourself.
