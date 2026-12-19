#!/usr/bin/env bash
# Pre-commit formatting and lint check, run from the repo root by .husky/pre-commit. Each staged file is
# formatted in memory and compared with its staged content, and staged Python is also linted with ruff check.
# Nothing is written or re-staged, so a partly staged file keeps its unstaged hunks. A file that would change or
# has lint findings blocks the commit; every such file is reported in one run.
# Exit 1 blocks the commit; messages go to stderr.

# shellcheck source=lib/scripts-common/all.sh
source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/lib/scripts-common/all.sh"

# Blocks the commit with an error that names the hook.
fail() {
  console_die "pre-commit: $*"
}

# Eval inputs (evals/**/files/, including nested AGENTS.md) are test data, and some break formatting rules on
# purpose. Other eval files, such as evals.json, are formatted.
is_eval_input() {
  case "$1" in
    */evals/files/* | evals/files/* | */evals/*/files/* | evals/*/files/*) return 0 ;;
  esac
  return 1
}

ruff_checked=
# Checked once, just before the first Python file goes to ruff. Linting and formatting use the ruff version
# pinned in requirements.txt, so a different ruff on PATH fails here.
ensure_ruff() {
  [ -n "$ruff_checked" ] && return 0
  cmd_exists ruff ||
    fail "ruff is not on PATH; install it with python3 -m pip install -r requirements.txt in a venv on PATH"
  pin=$(sed -n 's/^ruff==\([0-9][0-9.]*\)[[:space:]]*$/\1/p' requirements.txt)
  [ -n "$pin" ] || fail "requirements.txt has no ruff==X.Y.Z pin"
  have=$(ruff --version | awk '{print $2}')
  [ "$have" = "$pin" ] ||
    fail "ruff $have is on PATH but requirements.txt pins ruff $pin; install the pinned version with pip install -r requirements.txt in a venv on PATH"
  ruff_checked=1
}

prettier_checked=
# Checked once, just before the first non-Python file goes to Prettier; a commit without such files never needs it.
ensure_prettier() {
  [ -n "$prettier_checked" ] && return 0
  [ -x node_modules/.bin/prettier ] || fail "Prettier is missing; run npm install"
  prettier_checked=1
}

# Returns 0 when Prettier leaves the file alone: no inferred parser, or ignored by .prettierignore. Prettier
# decides which files it formats, so no extension list is kept here.
prettier_skips() {
  # Each name goes in as --opt=value, so a name such as -n is never read as an option.
  info=$(node_modules/.bin/prettier --file-info="$1") || fail "Prettier failed on $1"
  case "$info" in
    *'"ignored": true'* | *'"inferredParser": null'*) return 0 ;;
  esac
  return 1
}

tempdir_make tmp
[ -n "$tmp" ] || fail "could not create a temp folder"
staged="$tmp/staged"
blob="$tmp/blob"
out="$tmp/out"
failed="$tmp/failed"
# -z keeps names raw (no C-style quoting of non-ASCII names) and NUL-terminates each one, so a name containing a
# newline is read whole.
git diff --cached -z --name-only --diff-filter=ACMR > "$staged" || fail "could not list the staged files"

# An empty blob would pass the formatter, so a failed read blocks the commit instead.
stage_blob() {
  git show ":$1" > "$blob" || fail "could not read the staged content of $1"
}

# Lints the staged content in $blob as file $1. Returns 1 on findings, which ruff prints; any other ruff error
# blocks the commit at once. --force-exclude applies ruff.toml's excludes to stdin input, as CI's ruff check does.
lint_blob() {
  nice -n 10 ruff check --quiet --force-exclude --stdin-filename="$1" - < "$blob" >&2
  case $? in
    0) return 0 ;;
    1) return 1 ;;
  esac
  fail "ruff check failed on $1"
}

lint_failed=
while IFS= read -r -d '' file; do
  is_eval_input "$file" && continue
  # Files git ignores are never formatted.
  # --no-index: a tracked file that matches .gitignore (force-added) is skipped too.
  git check-ignore -q --no-index -- "$file" && continue
  case "$file" in
    *.py)
      ensure_ruff
      stage_blob "$file"
      lint_ok=1
      if ! lint_blob "$file"; then
        lint_ok=
        lint_failed=1
      fi
      if ! nice -n 10 ruff format --force-exclude --stdin-filename="$file" - < "$blob" > "$out"; then
        # A syntax error, already reported as a lint finding, also fails the formatter; go on to the next file.
        [ -z "$lint_ok" ] && continue
        fail "ruff format failed on $file"
      fi
      ;;
    *)
      ensure_prettier
      prettier_skips "$file" && continue
      stage_blob "$file"
      node_modules/.bin/prettier --stdin-filepath="$file" < "$blob" > "$out" || fail "Prettier failed on $file"
      ;;
  esac
  # printf, not echo: echo reads a name such as -n as an option. NUL-terminated, so a newline in a name survives.
  cmp -s "$blob" "$out" || printf '%s\0' "$file" >> "$failed"
done < "$staged"

if [ -s "$failed" ]; then
  echo "pre-commit: these staged files are not formatted:" >&2
  while IFS= read -r -d '' name; do
    printf '  %s\n' "$name" >&2
  done < "$failed"
  echo "Format them (npx prettier --write <file>, ruff format <file>), git add them, then commit again." >&2
fi
if [ -n "$lint_failed" ]; then
  echo "pre-commit: ruff check found the problems above in staged Python files." >&2
  echo "Fix them (ruff check <file> shows them again), git add the files, then commit again." >&2
fi
[ ! -s "$failed" ] && [ -z "$lint_failed" ]
