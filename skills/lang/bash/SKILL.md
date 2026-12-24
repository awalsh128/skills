---
name: bash
description:
  Use when the task writes, changes or reviews a Bash script that uses or should use
  gruntwork-io/bash-commons, including how it is vendored, sourced and linted, or when it lints, fixes or
  formats any shell script with shellcheck and shfmt. Covers project layout, strict mode, and shellcheck,
  bashate and shfmt setup; style gaps fall back to the Google Shell Style Guide. Not for other work on Bash
  that uses no bash-commons or on other shells, for general code design (use code-design) or for CI workflow
  files (use github-cicd).
---

# bash

A skeleton for Bash projects that build on gruntwork-io/bash-commons, the upstream library of reusable
functions for logging, assertions, strings, arrays, files and OS checks. Use `code-design` alongside it for
readability and module layout. Bash has no namespaces, so bash-commons prefixes each function with its module
name; follow the same convention in your own code.

## Precedence

1. The repo's own documented conventions and lint config win inside that repo; mention any conflict in your
   summary.
2. The rules in this skill and the repo's 110-column EditorConfig, then `code-design`.
3. For anything they leave open, the Google Shell Style Guide, summarised in
   `references/google-shell-style.md`, which also lists where this skill differs from it. Read it before
   writing or reviewing a script.

## Verification status

Checked against the upstream README and `bootstrap.sh` on the `master` branch. Verified: the module names
(`array`, `assert`, `aws`, `aws-wrapper`, `bootstrap`, `dynamic-ubuntu-wait`, `file`, `log`, `os`, `string`)
and the `log_info`, `log_warn` and `log_error` functions. Taken from the README only, so confirm them in the
pinned tag: `assert_not_empty` and `os_is_ubuntu`. The shellcheck, shfmt and bashate flags below come from
those tools' documentation, not from this repo, so run `--help` on the installed versions before relying on
them. The lint workflow and pitfalls below were tested with shellcheck 0.11.0 and 0.12.0 and shfmt 3.15.0.

## Project layout

```
my-tool/
  scripts/      entry points you run or call (executable, shebang, thin)
  lib/          sourced modules you write, one concern per file, named for it
  vendor/bash-commons/   pinned copy of bash-commons src (or installed, see below)
  test/         Bats tests for lib/ and scripts/
  .shellcheckrc
  .editorconfig
```

Keep logic in `lib/` and let `scripts/` only parse arguments and call into it. Everything in a sourced file
lives inside functions, so `source` runs nothing.

## Getting bash-commons

Pin a release tag; do not track `master`.

- **Vendor** (recommended for a repo): copy the library's `src/` directory from the pinned tag into
  `vendor/bash-commons/` and commit it, recording the tag in the README or a `VERSION` file. This keeps CI and
  every checkout on the same code.
- **Install** (for a machine):
  `gruntwork-install --repo https://github.com/gruntwork-io/bash-commons --module-name bash-commons --tag <VERSION>`
  installs under the gruntwork-install default prefix. Scripts then source from that install location, so they
  only run where it is installed.

Do not hard-code an absolute install prefix in a repo's scripts if it is vendored; resolve paths from the
script's own location.

## Sourcing

Source `bootstrap.sh` first. It sets the strict options below for the sourcing shell, then import only the
modules you use:

```bash
#!/usr/bin/env bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly SCRIPT_DIR
readonly COMMONS_DIR="${SCRIPT_DIR}/../vendor/bash-commons"

# shellcheck source=../vendor/bash-commons/bootstrap.sh
source "${COMMONS_DIR}/bootstrap.sh"
# shellcheck source=../vendor/bash-commons/log.sh
source "${COMMONS_DIR}/log.sh"
```

Adjust the relative path to where the script sits. The `shellcheck source=` directive tells the linter where
the file is, so `shellcheck -x` can follow it.

For what bash-commons lacks, [awalsh128/scripts-common](https://github.com/awalsh128/scripts-common) offers
Bash modules that suit any script, not only scripts/dev and scripts/ops: colour headings and step markers,
command checks, the script's folder and repo root, git branch and clean-tree checks, dry runs, prompts,
polling with a timeout, temp files removed on exit, usage from the header comment and running as root or
another user, plus Debian and Ubuntu package and service setup (checked 2026-12-23). Whether to use a helper
at all follows `code-design`'s "Reuse before writing" order. Where both libraries cover a concern, such as
logging or checking that a command is installed, use bash-commons: its log functions write every level to
stderr and keep stdout for the script's output. Use the `scripts-common` skill for how to install, source and
update its modules.

## Strict mode

`bootstrap.sh` enables `errtrace`, `functrace`, `errexit`, `nounset` and `pipefail`. Your scripts still start
with the shebang and, when not sourcing bootstrap, state the same options yourself:

```bash
set -o errexit -o nounset -o pipefail
```

Quote every expansion, use `[[ ... ]]` for tests, declare variables `local` inside functions, and use
`local -r` for values that do not change. Do not combine `local -r` with a command substitution on one line,
because the exit code is lost; declare `local` first and assign on the next line.

## Minimal example

```bash
#!/usr/bin/env bash
# Greets the user, or fails if no name is given.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly SCRIPT_DIR
readonly COMMONS_DIR="${SCRIPT_DIR}/../vendor/bash-commons"

# shellcheck source=../vendor/bash-commons/bootstrap.sh
source "${COMMONS_DIR}/bootstrap.sh"
# shellcheck source=../vendor/bash-commons/log.sh
source "${COMMONS_DIR}/log.sh"
# shellcheck source=../vendor/bash-commons/assert.sh
source "${COMMONS_DIR}/assert.sh"

function main {
  local -r name="${1:-}"

  assert_not_empty "name" "${name}" "Usage: greet.sh <name>"
  log_info "Hello, ${name}!"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
```

Keep the `BASH_SOURCE` guard as the last statement, and put every other statement in a function. Sourcing the
file runs no `main`, because `BASH_SOURCE[0]` differs from `$0` there, so tests can call its functions
directly. Running it as a script makes them equal and calls `main`.

## Linters and formatter

- **shellcheck** (required): static analysis. Run `shellcheck -x scripts/* lib/*.sh` so it follows `source`
  paths.
- **bashate** (optional): style checks for indentation and spacing, complementary to shellcheck. Run
  `bashate --max-line-length 110 scripts/* lib/*.sh`, since its default is 79; add `-i <codes>` only with a
  reason, and say which in the repo.
- **shfmt** (formatter): run `shfmt -d scripts lib` to check and `shfmt -w scripts lib` to rewrite. Its
  indentation and binary-operator placement follow the `.editorconfig` settings below. shfmt ignores
  `.editorconfig` if formatting flags such as `-i` or `-ci` are passed, so don't pass them.

Wire all three into one check (for example a `make lint` target or an npm script) that CI and developers both
run. The editor, EditorConfig and pre-commit baseline come from `project-setup`.

## Configuration

`.shellcheckrc` at the repo root:

```
external-sources=true
source-path=SCRIPTDIR
enable=require-variable-braces,require-double-brackets
```

The `enable` rules depend on the shellcheck version, so run `shellcheck --version` first:

- 0.12.0 or newer: rules can go in `.editorconfig` under `[*.sh]` instead, with no spaces after the commas
  (spaces cause SC1134):
  `shellcheck.enable = require-variable-braces,require-double-brackets,require-double-equals`
- 0.11.0: ignores that key. Use the `enable` line in `.shellcheckrc` above. `require-double-equals` is not
  available, and is silently ignored.
- Use `shellcheck --list-optional` to see which rules the installed version supports.

The `project-setup` baseline's `[*]` section in `.editorconfig` sets the charset, line endings and final
newline. The snippet below sets the 110-column `max_line_length` for shell files, which matches the one width
`project-setup` uses. Add the shell settings below that section (shfmt and editors read these;
`binary_next_line` and `switch_case_indent` match the Google guide's pipeline and `case` layout).
`switch_case_indent` and `space_redirects` are shfmt settings:

```
[*.sh]
indent_style = space
indent_size = 2
max_line_length = 110
binary_next_line = true
switch_case_indent = true
```

Keep the bash-commons code itself out of the lint scope when vendored, or exclude `vendor/` explicitly, so
failures point at your code. Compatibility note: upstream targets Bash 3 and Linux distributions. Write to the
oldest Bash your scripts must run on, and test on that version.

## Fix, format and verify

Run from the repo root. The `':!vendor/'` pathspec skips the vendored bash-commons:

1. Fix: `git ls-files -z '*.sh' ':!vendor/' | xargs -0 shellcheck -f diff | git apply`
2. Format: `git ls-files -z '*.sh' ':!vendor/' | xargs -0 shfmt -w`
3. Verify: `git ls-files -z '*.sh' ':!vendor/' | xargs -0 shellcheck`
4. Fix whatever remains by hand, then repeat step 3 until it is clean.

Pitfalls:

- `git ls-files` skips untracked files. `git add` new scripts first.
- Don't feed `find .` paths to `git apply`; the leading `./` fails with "invalid path".
- "No valid patches in input" means the diff was empty: nothing to fix, nothing auto-fixable, or config not
  being read. To tell which, pass the rules directly:
  `shellcheck -o require-variable-braces,require-double-brackets <file>`
- SC2250 (braces) and SC2292 (`[[ ]]`) auto-fix. SC2338 (`=` to `==`) must be fixed by hand.
- Only change `=` to `==` inside `[[ ]]` in Bash/Ksh scripts, never in POSIX `sh` scripts.

## Testing

Use Bats for `lib/` and `scripts/` tests, per the `unit-tests` skill. Test by sourcing the file and calling
its functions. Upstream's `assert` and `log` helpers are real code, so do not mock them out unless the test is
about the caller's behaviour.
