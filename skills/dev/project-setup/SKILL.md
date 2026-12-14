---
name: project-setup
description:
  Use when the user asks to set up, scaffold or bootstrap a new or untooled project's editor and formatting
  baseline for VS Code or Cursor (extensions, .vscode settings, EditorConfig at 110 columns as the one width
  source), or says "project-setup". Covers Node (Prettier and husky) and non-Node stacks (their standard
  formatter and a plain git hook). Not for CI workflows (use github-cicd), release flow, READMEs, adding one
  tool to a configured repo (use dev-powerpack-exemplars), or language code style.
---

# project-setup

Give a new project the same editor and formatting baseline the user uses everywhere, so a fresh clone formats
the same way in VS Code, Cursor and the pre-commit hook. The baseline is opinionated: follow it even where
common advice differs, but let a repo's existing config win over it.

## Baseline

Common to every stack:

- **One line width, 110, from one place.** EditorConfig `max_line_length` is the source. Tools that ignore
  EditorConfig (Ruff's `line-length`) get their own 110; that is the only copy to keep in sync.
- **EditorConfig** for the rest: UTF-8, LF, spaces, final newline, trimmed whitespace.
- **Format on save** with the stack's formatter as the default.
- **Two always-on extensions** in `.vscode/extensions.json`.
- **A pre-commit format check**, so unformatted code can't land. The hook is stack-specific (see below).
- **Bulk reformat in its own commit**, separate from the setup commit.

Node projects add (see Step 5):

- **Prettier owns formatting**, with `trailingComma: es5`, `proseWrap: always` and
  `prettier-plugin-padding-lines`.
- **husky pre-commit** runs the format check.
- **The lock file stays in sync.** The same hook checks that the lock file matches `package.json`, so a
  dependency edited in by hand can't be committed without its lock entry and then fail `npm ci` in CI.

Non-Node stacks get their formatter and a plain git hook from `references/stacks.md`.

## Steps

1. **Detect.** Read what exists before writing: `.vscode/`, `.cursor/`, `.editorconfig`, `.prettierrc*`,
   `.husky/`, ESLint config, and the manifest that names the stack (`package.json`, `pyproject.toml`,
   `go.mod`, `Cargo.toml`, `*.csproj`, `build.gradle.kts`). Cursor and VS Code share `.vscode/`; `.cursor/`
   only tells you which one the user runs. If the stack isn't evident (empty repo), ask what it will be
   instead of guessing.
2. **Find the defaults.** If the `dev-powerpack-exemplars` skill is available, use it for the common and
   language templates of this stack; they are the defaults, and they change, so don't work from memory.
   Otherwise use `references/editor-files.md`.
3. **Write or merge.** Read `references/lessons.md` first: it lists mistakes to check for when merging, and
   the Cursor differences. Never overwrite. Merge `recommendations` and settings keys into existing files, and
   report any key where the repo disagrees (for example a `printWidth` of 80) rather than changing it. Add
   `max_line_length = 110` to `.editorconfig` and `[110]` to `editor.rulers` if the template lacks them.
4. **Recommend extensions.** Build `.vscode/extensions.json` from `references/extensions.md`: the two
   always-on entries, then only the ones the detected stack and configs justify. Keep it to about 3-6 entries,
   since a long list is noise the user dismisses.
5. **Hooks.** On a Node project, add `prettier`, `prettier-plugin-padding-lines` and `husky` as dev
   dependencies, the `format` and `format:check` scripts, `"prepare": "husky"`, and a `.husky/pre-commit` that
   runs `npm run format:check` and `npm ci --dry-run --ignore-scripts`. Add dependencies with `npm install`,
   never by editing `package.json`, and commit the lock file with it. Take every version from
   `npm view <package> version`, never from memory: a remembered `^1.0.0` of a plugin that only has `0.1.0`
   breaks `npm install`. On any other stack, don't add a Node toolchain. Always write the plain git hook from
   `references/stacks.md` to `tools/hooks/pre-commit`, then wire it:
   - Resolve the existing hook with `git rev-parse --git-path hooks/pre-commit`, not a literal
     `.git/hooks/pre-commit`, since linked worktrees have `.git` as a file.
   - Chain rule, stated once: chain only if that file exists, is executable (`-x`) and starts with a shebang.
     Chaining means `tools/hooks/pre-commit` runs that file first and stops if it exits non-zero. An existing
     hook is never replaced. Git never runs a non-executable file, so one that isn't executable must not start
     running: leave it alone and report it in Step 7.
   - Check `git config --get core.hooksPath`:
     - Unset: if there is no resolved hook, or it qualifies to chain, run
       `git config core.hooksPath tools/hooks` (each fresh clone needs it again) and add that same command to
       the README if it lacks one. Otherwise set nothing.
     - Set to `tools/hooks`: already wired.
     - Set to any other path: change nothing; the hook in `tools/hooks` isn't wired.

   Never overwrite silently. Merge the README command into the file, never rewrite it, and name the path in
   use. Set the stack's formatter as the default in `.vscode/settings.json` where `references/stacks.md` names
   one. If you can't run the `git config` command, list it as a manual step in Step 7. Offer husky with
   Prettier only if the user asks for it, and offer no hook as the alternative; without a hook, CI is the only
   gate.

6. **Verify.** Run the stack's formatter check: `npm run format:check` after `npm install` on Node, and the
   check listed for the stack in `references/stacks.md` otherwise. Don't run npm on a non-Node stack. On
   Gradle, heavy runs follow `awalsh128:android-dev-slim`: wait for any other heavy run and use its limits.
   Run `./gradlew spotlessCheck`, not a full build. A first run on an existing repo reports many files: say
   so, offer a `.prettierignore` for generated output (Node), and keep the bulk reformat in its own commit,
   separate from the setup commit.
7. **Report.** One line per file: created, merged (and what changed) or skipped (and why). List repo
   disagreements you left alone, and anything unverified. For Go, Cargo and .csproj, which have no tailored
   default, always say the defaults weren't tailored to the repo. On a non-Node stack, report the Step 5
   wiring outcome (set, an existing hook chained with its path, an existing hook left alone with its path,
   already set, or not wired), and whether the README got the `core.hooksPath` command or still needs it. A
   command still needed is a manual step the user runs once per clone. Leave committing and pushing to the
   user's ask.

Done when every common baseline item is present or reported as a disagreement, and the stack's formatter check
has run (or the report says why not).
