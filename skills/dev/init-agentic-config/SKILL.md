---
name: init-agentic-config
description:
  Use when the user asks to set up or initialise the agentic configuration baseline (personal CLAUDE.md, a
  repo's CLAUDE.md, PLAN.md, docs/domain, path rules, plugin settings) for the orchestrator setup, to bring a
  repo's existing agent configuration into that layout, or says "init-agentic-config". Not for editor and
  formatting setup (use project-setup), auditing instruction files or migrating them to AGENTS.md (use
  agents-md), or READMEs.
---

# init-agentic-config

Set up layered agent configuration, or fold an existing one into it:

- **Base:** the user's cross-repo preferences in `~/.claude/`, and the plugin's `orchestrator`, `implementer`
  and `reviewer` agents.
- **Repo layer:** only what is true of this repo. A second copy of a base rule drifts and then contradicts the
  first.

## Rules

- NEVER commit, stage or push. Leave every change in the working tree for the user to read.
- NEVER change, move or delete an existing file until the user has approved that change in this session. New
  files need no approval.
- NEVER lose an instruction. Every line taken out of a file lands in a named file or is listed as dropped,
  with the reason.
- NEVER copy or paraphrase a base rule into the repo. A repo rule that differs from a base rule goes under
  `## Overrides`, naming the rule it replaces.
- NEVER invent domain facts. Write what the user said or what a file shows, and mark gaps `TODO`. A planned
  item is not yet a fact.
- Outside the repo, write only `~/.claude/CLAUDE.md`, only after the user approves the exact text. NEVER edit
  inside a block a tool marks as managed.

## Steps

1. **Inventory.** Find the git root, then read every source listed in `references/existing-config.md`, in the
   repo and in `~/.claude/`, plus `${CLAUDE_PLUGIN_ROOT}/agents/` and the manifest or Makefile that names the
   test command. Say which you could not read. Outside a git repo, say so and ask before going on.
2. **Interview.** Ask a few questions at a time, and skip what the files already answer:
   - Preferences that hold in every repo, when the baseline is missing or thin
   - What the repo is for, and the terms a newcomer gets wrong
   - Rules that must always hold, and the mistakes that have happened
   - Rules that apply to some paths only
   - The command that proves a change works, and where the full suite runs (CI on each pull request, or only
     locally)
   - Any base rule this repo needs to replace
   - The first plan items, each with its acceptance check
   - Whether sessions here start as the orchestrator
   - Whether to enable the hooks in `references/hooks.md`, after showing them
3. **Propose.** Show one table with a row for each existing instruction or file: where it is, where it goes
   and why, following `references/existing-config.md`. Add the baseline text to write, based on
   `references/personal-baseline.md`. Ask for approval, and let the user approve rows separately. When nothing
   exists yet and the baseline is complete, there is nothing to propose.
4. **Filter.** Compare each line to be written with the base. Drop a line the base already says and tell the
   user. When a line contradicts the base, confirm the user means to override it. A request to copy base
   preferences into the repo is declined with the reason.
5. **Write.** Apply the approved rows and create the missing files, following `references/templates.md`.
   Before changing a file that git does not track, or that has uncommitted changes, copy it to
   `.orchestrator/backup/` (write `*` to `.orchestrator/.gitignore` first). Copy `~/.claude/CLAUDE.md` beside
   itself with a `.bak-<date>` suffix.

   | File                      | Holds                                                           |
   | ------------------------- | --------------------------------------------------------------- |
   | `~/.claude/CLAUDE.md`     | Preferences that hold in every repo                             |
   | `CLAUDE.md`               | 15 to 30 lines: purpose, imports, commands, plan and overrides  |
   | `docs/domain/overview.md` | The short summary `CLAUDE.md` imports                           |
   | `docs/domain/<topic>.md`  | Longer notes, listed in the overview and read when needed       |
   | `.claude/rules/<area>.md` | Rules for some paths only, with `paths` frontmatter             |
   | `PLAN.md`                 | Checklist items, each with files and an acceptance check        |
   | `.claude/settings.json`   | Both plugin keys from the template, plus `agent` only if chosen |

   Add `.claude/skills/` or `.claude/agents/` only for a procedure or specialist the user names or already
   has. A specialist the orchestrator should use takes the name `implementer` or `reviewer`, because it starts
   no other agents. When `AGENTS.md` exists, `CLAUDE.md` MUST import it with `@AGENTS.md`: without the import,
   adding `CLAUDE.md` stops Claude reading `AGENTS.md`.

   Write `extraKnownMarketplaces` even when this machine already knows the marketplace: a fresh clone needs it
   to find the plugin.

6. **Verify.** Check that `CLAUDE.md` is 15 to 30 lines, every `@` import resolves, `settings.json` parses,
   and `git log` shows no new commit. For each changed file, compare the old lines (`git diff` or the backup)
   with the approved table and account for every removed one.
7. **Report.** One line per file: created, changed, proposed or skipped, and why. Then the lines dropped, the
   backups, the `TODO`s, and what the user does next: accept the folder trust dialog, run
   `claude plugin install awalsh128@awalsh128-skills` if the plugin is not installed, and start a new session.

Done when every existing instruction is accounted for, nothing duplicates the base, approved changes are
applied, and nothing is committed.

## When nobody can approve

Create only the missing repo files, from what is known. Leave existing files and `~/.claude/` untouched, and
put the proposed table and the open questions in the report.
