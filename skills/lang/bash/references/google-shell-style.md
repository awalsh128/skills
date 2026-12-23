# Google Shell Style Guide

A summary of https://google.github.io/styleguide/shellguide.html, read on 2026-12-22. It fills the gaps in
`SKILL.md`; where the two differ, `SKILL.md` and the 110-column EditorConfig win, and the differences are
listed first. Each heading links to the guide's section for the full rule and its examples.

## Where this skill differs

Follow the left side; the guide's rule is on the right.

- **Line length:** 110 columns from the repo's EditorConfig (`max_line_length`), and
  `bashate --max-line-length 110`. The guide says 80.
- **Shebang:** `#!/usr/bin/env bash`. The guide says `#!/bin/bash`.
- **Function declaration:** `function name {`, as bash-commons writes it. This is a convention the skill sets;
  shfmt keeps whichever form it is given, so it does not enforce it. The guide wants `name() {`, with the
  `function` keyword optional.
- **Namespaces:** prefix with the module name and an underscore (`log_info`), as bash-commons does. The guide
  uses `package::name`.
- **Entry point:** end with the `BASH_SOURCE` guard that calls `main`, so tests can source the file. The guide
  ends with a bare `main "$@"`.
- **Strict mode:** always on, through `bootstrap.sh` or `set -o errexit -o nounset -o pipefail`. The guide
  does not require it.
- **Errors to stderr:** use bash-commons `log_error` (and `log_warn`) rather than a hand-written `err`
  function.
- **Script length:** a project built on bash-commons with `lib/` modules is Bash by choice. The guide says to
  rewrite a script of more than about 100 lines, or with complex control flow, in another language. Do not
  rewrite unasked; when a script outgrows Bash (data structures, heavy text processing, performance), say so
  in your summary.
- **Bash version:** write to the oldest Bash the scripts must run on (upstream targets Bash 3). The guide
  assumes Bash 4 and suggests `readarray`; use it only when that minimum allows.
- **File extension:** every script ends in `.sh`, including a command installed on the user's `PATH`. The
  skill's layout, its examples and the `[*.sh]` EditorConfig section that sets shfmt's options all rely on it.
  The guide allows no extension for an executable and prefers none for a command on `PATH`.
- **Comments:** `code-design` decides which functions and files get a comment. When one does, use the guide's
  format below.

## Files

[Shell files](https://google.github.io/styleguide/shellguide.html#shell-files-and-interpreter-invocation),
[source filenames](https://google.github.io/styleguide/shellguide.html#source-filenames)

- Executables and libraries both end in `.sh` (see above). Libraries are not executable.
- File names are lowercase, with underscores rather than hyphens.
- Never set SUID or SGID on a script; use `sudo` when elevated access is needed.

## Comments

[Comments](https://google.github.io/styleguide/shellguide.html#comments)

- Each file starts, after the shebang, with a comment that says what it holds.
- A function header comment starts with a description, then the sections that apply: `Globals` (read or
  changed), `Arguments`, `Outputs` (to stdout or stderr) and `Returns` (other than the last command's status).
  The guide frames it with lines of `#`.
- A `TODO` is upper case and names who has the context: `TODO(name): what is left`.

## Formatting

[Formatting](https://google.github.io/styleguide/shellguide.html#formatting)

shfmt applies most of this from the `.editorconfig` in `SKILL.md`: two-space indent, pipes and `&&` or `||` at
the start of a continued line, and `case` alternatives indented.

- Indent two spaces, never tabs, except the body of a `<<-` here-document.
- Write a string longer than the line limit as a here-document or with embedded newlines. A long path or URL
  that cannot be split goes on its own line or into a variable.
- A pipeline that fits goes on one line. One that does not puts each segment on its own line, the `|` leading
  and indented two spaces, with `\` before each break. The same holds for `&&` and `||` chains.
- `; then` and `; do` stay on the `if`, `for` or `while` line; `else`, `fi` and `done` get their own lines.
  Write `in "$@"` in a `for` over the arguments rather than leaving it implied.
- In a `case`, a short alternative goes on one line as `pattern) command ;;`. A longer one puts the pattern,
  the commands and `;;` on separate lines. Do not open a pattern with `(`, and avoid `;&` and `;;&`.
- Prefer `"${var}"` over `"$var"`, but leave positional parameters and single-character specials unbraced
  (`"$1"`, `$?`) unless a brace is needed, as in `"${10}"`. Braces are not quoting; quote as well.
- Quote every string that holds an expansion, a space or a metacharacter. Single quotes mean no expansion. Use
  `"$@"` to pass arguments on, and `$*` only to join them into one message.

## Features

[Features and bugs](https://google.github.io/styleguide/shellguide.html#features-and-bugs)

- Command substitution is `$(...)`, never backticks.
- Use `[[ ... ]]`, with `==` for string equality and `-z` or `-n` for empty and non-empty. Leave the right
  side of `=~` unquoted, and do not use `<` or `>` in `[[ ... ]]` to compare numbers.
- Expand file globs with an explicit path (`./*`), so a file named like a flag is not read as one.
- Avoid `eval`.
- Hold a list, above all a list of command arguments, in an array and expand it as `"${array[@]}"`. Do not
  build arguments in one string. Needing more than a list is a sign to leave Bash.
- Read command output with `while read -r ... done < <(command)`, not `command | while`, whose loop runs in a
  subshell and loses its variables. Do not loop over `$(...)`, which splits on whitespace.
- Do arithmetic with `(( ... ))` and `$(( ... ))`, never `let`, `$[ ... ]` or `expr`. Under `errexit`, a
  standalone `(( ... ))` that evaluates to zero exits the script, so use it in a test or an assignment.
- Use functions, not aliases.

## Naming and layout

[Naming conventions](https://google.github.io/styleguide/shellguide.html#naming-conventions)

- Functions and variables are lowercase with underscores. A loop variable is named for the item it holds.
- Constants and exported variables are upper case, declared at the top of the file with `readonly` or
  `export`. A constant set at runtime is made `readonly` right after it is set.
- Declare function variables `local`, and keep a command substitution off the `local` line (`SKILL.md` says
  the same).
- After the sources, `set` lines and constants, put every function together; no code runs between them. `main`
  is the last function.

## Calling commands

[Calling commands](https://google.github.io/styleguide/shellguide.html#calling-commands)

- Check return values with `if ! command; then` or `$?`, and fail with a message that says what failed.
- To act on one stage of a pipeline, copy `PIPESTATUS` into an array on the next line, before any other
  command overwrites it.
- Prefer builtins and parameter expansion (`${var/#from/to}`, `[[ =~ ]]` with `BASH_REMATCH`) over `sed`,
  `expr` and other external commands.
- When a choice is not covered here or in `SKILL.md`, follow the style already in the file.
