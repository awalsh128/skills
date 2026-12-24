<p align="center">
  <img src="assets/logo.svg" alt="Agent Skills logo" width="128" height="128">
</p>

<h1 align="center">Agent Skills</h1>

<p align="center">
  Installable agentic skills for dev workflows, built for <a href="https://claude.com/claude-code">Claude Code</a>.
</p>

<p align="center">
  <a href="https://github.com/awalsh128/skills/actions/workflows/validate.yml"><img src="https://github.com/awalsh128/skills/actions/workflows/validate.yml/badge.svg" alt="validate"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/awalsh128/skills" alt="License"></a>
</p>

<!-- prettier-ignore -->
> [!IMPORTANT]
> Changes are always welcome! If you see a way to optimize or remove redundancies (even with outside skills),
> file a PR.

Opinionated skills for developers who use [Claude Code](https://claude.com/claude-code) or another agent that
reads `SKILL.md` files. Each one covers a recurring dev task, such as READMEs, CI workflows, TypeScript style
and unit tests, and applies one consistent set of conventions.

- 🧩 **One folder per skill:** a `SKILL.md` plus an optional `references/` folder that loads only when needed
- ✅ **Tested:** most skills ship their own `evals/` cases
- 🔌 **Plugin and marketplace manifests:** [`plugin.json`](.claude-plugin/plugin.json) and
  [`marketplace.json`](.claude-plugin/marketplace.json)

<!-- prettier-ignore -->
<p align="center">
  <a href="https://github.com/sponsors/awalsh128"><img src="https://img.shields.io/badge/Sponsor-%E2%9D%A4-db61a2?style=for-the-badge&logo=githubsponsors&logoColor=white" alt="Sponsor awalsh128"></a>
</p>

<p align="center">
  Free and open source, and kept up by one person.<br />
  If it saves you time, <a href="https://github.com/sponsors/awalsh128">sponsor it monthly</a> or
  <a href="https://github.com/sponsors/awalsh128?frequency=one-time">leave a small one-time tip</a>. Every bit helps.
</p>

## Quick Start

Install as a Claude Code plugin (Claude Code 2.1.275 or later):

```sh
claude plugin marketplace add awalsh128/skills
claude plugin install awalsh128@awalsh128-skills
```

Or install with the [skills CLI](https://github.com/vercel-labs/skills), which works across agents:

```sh
npx skills add awalsh128/skills
```

Add `--skill create-readme` to pick one skill and `-a claude-code` to target Claude Code. To copy a skill by
hand instead, put its folder in `~/.claude/skills/`.

Then ask for what the skill does, for example "write a README for this repo".

## Skills

| Group     | Skill                                                                   | Use it to                                                                                                                                                                       |
| --------- | ----------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `dev`     | [`android-project`](skills/dev/android-project/SKILL.md)                | Make an Android Kotlin and Compose app faster and lighter on the device: frames, CPU, recomposition and tests.                                                                  |
| `dev`     | [`game-ui-android`](skills/dev/game-ui-android/SKILL.md)                | Write player-facing copy, layout and visuals for a touch-first Compose game, checked for TalkBack and font scale.                                                               |
| `dev`     | [`hugo`](skills/dev/hugo/SKILL.md)                                      | Apply Hugo best practices to a site's content, assets, theme overrides and build.                                                                                               |
| `dev`     | [`init-agentic-config`](skills/dev/init-agentic-config/SKILL.md)        | Set up the personal baseline and a repo's agent layer, or bring existing agent config into that layout.                                                                         |
| `dev`     | [`lean-delivery`](skills/dev/lean-delivery/SKILL.md)                    | Tier agent-delivered pull requests by change type, check CI's run instead of rerunning the suite, and sequence same-file work.                                                  |
| `dev`     | [`npm-audit`](skills/dev/npm-audit/SKILL.md)                            | Triage and fix `npm audit` findings with the smallest safe change.                                                                                                              |
| `dev`     | [`project-orchestrator`](skills/dev/project-orchestrator/SKILL.md)      | Coordinate workers in Panes: write briefs, keep runs cheap, check and ship their work, and bring the person decisions.                                                          |
| `dev`     | [`project-setup`](skills/dev/project-setup/SKILL.md)                    | Set up a new project's VS Code or Cursor, EditorConfig and format check, with Prettier and husky for Node or the stack's own tools.                                             |
| `dev`     | [`pyinstaller`](skills/dev/pyinstaller/SKILL.md)                        | Freeze a Python app with PyInstaller from a committed spec: bundled data, hidden imports, per-OS builds and a smoke test.                                                       |
| `dev`     | [`scripts-common`](skills/dev/scripts-common/SKILL.md)                  | Set up a repo's `scripts/dev` and `scripts/ops` on the shared scripts and helpers from scripts-common, written once for every repo, and reuse those helpers in any of its code. |
| `dev`     | [`todo-note`](skills/dev/todo-note/SKILL.md)                            | Keep a live TODO checklist per task, grouped by repo, in one secret GitHub Gist, ticked as work finishes and readable on a phone.                                               |
| `dev`     | [`vsce-demo`](skills/dev/vsce-demo/SKILL.md)                            | Script and record GIF demos that cover every feature of a VS Code extension, with state reset between runs.                                                                     |
| `dev`     | [`vsce-project`](skills/dev/vsce-project/SKILL.md)                      | Publish a VS Code extension: manifest, Marketplace, Open VSX and pre-releases. Runs only when called by name.                                                                   |
| `github`  | [`check-pr-release-type`](skills/github/check-pr-release-type/SKILL.md) | Check a pull request title's Conventional Commits type against what its diff does to consumers.                                                                                 |
| `github`  | [`cleanup-branches`](skills/github/cleanup-branches/SKILL.md)           | Delete merged branches, local and on origin, across one repo or many. Runs only when called by name.                                                                            |
| `github`  | [`create-readme`](skills/github/create-readme/SKILL.md)                 | Write, revise or audit a README, plus the repo description and topics.                                                                                                          |
| `github`  | [`cross-repo-drift`](skills/github/cross-repo-drift/SKILL.md)           | Audit your public repos for drift from a standards source, then open fix PRs on approval.                                                                                       |
| `github`  | [`github-cicd`](skills/github/github-cicd/SKILL.md)                     | Create or review GitHub Actions workflows: promotion, releases, OIDC, pinned actions.                                                                                           |
| `github`  | [`github-ts-action`](skills/github/github-ts-action/SKILL.md)           | Create, extend or review a TypeScript GitHub Action.                                                                                                                            |
| `github`  | [`land-pr`](skills/github/land-pr/SKILL.md)                             | Merge an open pull request once checks pass, then return to your branch and delete the head branches.                                                                           |
| `lang`    | [`bash`](skills/lang/bash/SKILL.md)                                     | Write or review Bash on bash-commons, Google Shell Style Guide for the rest; lint, fix or format any shell script.                                                              |
| `lang`    | [`code-design`](skills/lang/code-design/SKILL.md)                       | Write or review code in any language: readability, comments, reuse, single-responsibility modules, co-located types, config as data.                                            |
| `lang`    | [`typescript`](skills/lang/typescript/SKILL.md)                         | Add my TypeScript specifics on top of `code-design`: platform APIs first, inferred types, JSON imports, typed config.                                                           |
| `testing` | [`android-dev-slim`](skills/testing/android-dev-slim/SKILL.md)          | Develop Android apps with few builds and tests, verified on your physical phone.                                                                                                |
| `testing` | [`unit-tests`](skills/testing/unit-tests/SKILL.md)                      | Write, revise or audit unit tests in any language.                                                                                                                              |
| `testing` | [`vsce-tests`](skills/testing/vsce-tests/SKILL.md)                      | Write or run VS Code extension integration tests in the extension host, with seams that keep them off person-facing UI.                                                         |

## Agent base

The plugin also ships three agents. `orchestrator` works through a repo's `PLAN.md` and hands each item to
`implementer`, then `reviewer`. Each repo adds only its own domain knowledge.

1. Install the plugin as in [Quick Start](#quick-start).
2. In the repo to set up, run `claude`, then `/awalsh128:init-agentic-config`. It reads any agent
   configuration you already have and shows where each part would go. It asks before changing an existing
   file, including `~/.claude/CLAUDE.md`, where it keeps your
   [personal baseline](skills/dev/init-agentic-config/references/personal-baseline.md).
3. It writes the repo's `CLAUDE.md`, `PLAN.md`, `docs/domain/` and `.claude/settings.json`, and commits
   nothing.
4. Start a new session. If you chose the orchestrator for the repo, it runs as the session's agent. Otherwise
   start it with `claude --agent awalsh128:orchestrator`.

To specialise a role in one repo, add `.claude/agents/implementer.md` or `reviewer.md`; the orchestrator
prefers it over the plugin's. [Hooks](skills/dev/init-agentic-config/references/hooks.md) that restore
`PLAN.md` after compaction and run tests before a turn ends are optional and off by default.

## Layout

```text
skills/<group>/<skill-name>/
├── SKILL.md      # frontmatter name and description, then the instructions
├── references/   # longer material, read only when the skill needs it
└── evals/        # test cases
agents/<name>.md  # plugin agents
```
