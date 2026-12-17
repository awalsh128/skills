# Non-Node stacks

Use this for any stack whose manifest isn't `package.json`. The Node baseline (Prettier, husky) stays in
`SKILL.md`. Take every tool version from its current release, never from memory.

## Plain git hook (default for every non-Node stack)

- Write it at `tools/hooks/pre-commit`, executable. `SKILL.md` Step 5 wires it, handles any existing hook, and
  names the one-line setup to add to the target repo's README, because a fresh clone doesn't run it by itself.
- The hook runs the stack's formatter check from the section below and exits non-zero when it fails. It needs
  no Node toolchain.
- When Step 5 chains an existing hook, the plain hook runs that file before the format check. Step 5 defines
  the chain.
- husky with Prettier only if the user asks for it, since it adds a Node toolchain. Or no hook; then say CI is
  the only gate.

## Gradle, Kotlin and Android (`build.gradle.kts`, `settings.gradle.kts`)

- **Formatter: ktlint through Spotless.** ktlint reads `max_line_length` from `.editorconfig`, so the 110 from
  `SKILL.md` applies without a second copy. Add the Spotless Gradle plugin at its current release and
  configure `kotlin { ktlint() }`, plus `kotlinGradle { ktlint() }` for the build scripts. `spotlessCheck`
  fails on unformatted code; `spotlessApply` fixes it.
- **Hook:** the plain hook runs `spotlessCheck` only when a `.kt` or `.kts` file is staged, which it tests
  with `git diff --cached --name-only`. When one is, it runs
  `nice -n 10 ./gradlew spotlessCheck --priority=low` under the heavy-run limits in
  `awalsh128:android-dev-slim`. When none is staged, it skips the Gradle check. It also runs the Python checks
  below when the repo has Python.
- **Editor:** write `"[kotlin]": { "editor.formatOnSave": false }` in `.vscode/settings.json`. The repo
  baseline and often personal settings turn format on save on, and an editor's Kotlin formatter doesn't apply
  the project's ktlint rules. Spotless stays the only Kotlin formatter, so set no default formatter for Kotlin
  and recommend no Kotlin formatter extension that bundles its own ktlint. The pre-commit check is the
  enforcement.
- **Verify:** `./gradlew spotlessCheck` alone, not a full build, with heavy-run rules from
  `awalsh128:android-dev-slim` (see `SKILL.md` Step 6).

Alternatives, offered in one line each:

- **ktfmt through Spotless** (`ktfmt().kotlinlangStyle()`): a fixed width of its own, so the 110 from
  `.editorconfig` doesn't apply. Say so when offering it.
- **ktlint plus Detekt**: Detekt adds code-smell rules on top of the same ktlint formatting. Use it when the
  user wants static analysis, not just style.

## Python (`pyproject.toml`)

- **Formatter and linter: Ruff** with `[tool.ruff] line-length = 110`, and `E501` under `[tool.ruff.lint]`, so
  comments and long strings get flagged (the formatter doesn't rewrap them). Ruff's `line-length` is the only
  copy of 110 for Python, since Ruff ignores EditorConfig.
- **Verify:** `ruff format --check .` and `ruff check .`.
- **Editor:** the Ruff extension (`charliermarsh.ruff`), with Ruff as the default formatter for Python in
  `.vscode/settings.json`.

## Go, Cargo and .csproj (no tailored default)

These use each tool's standard formatter check. They run the tool's own defaults, so the 110 width isn't
applied unless the repo's own config sets it. The report must say the defaults weren't tailored.

- **Go (`go.mod`):** `test -z "$(gofmt -l .)"`. `gofmt -l` prints each unformatted file, so the check fails
  when it prints any.
- **Cargo (`Cargo.toml`):** `cargo fmt --check`.
- **.csproj:** `dotnet format --verify-no-changes`.
- **Hook and editor:** the plain hook runs the check above, and the stack's formatter is the default in
  `.vscode/settings.json`.
