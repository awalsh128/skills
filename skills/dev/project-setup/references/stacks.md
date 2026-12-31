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
- **detekt beside Spotless**: finds code smells. Set it up, with the steps below, only when the user asks for
  static analysis.

### detekt (opt-in)

Spotless with ktlint stays the only formatter, so leave out detekt's ktlint rule set (`detekt-formatting` in
1.x, `detekt-rules-ktlint-wrapper` in 2.x): it would run ktlint a second time.

1. **Pick the version.** 1.x has the plugin id `io.gitlab.arturbosch.detekt`; 2.x has `dev.detekt` and was
   still alpha on 2026-12-31. Take the row of detekt's
   [compatibility table](https://detekt.dev/docs/introduction/compatibility) closest to the project's Kotlin,
   Gradle and AGP versions, then the current release of that line from its
   [releases](https://github.com/detekt/detekt/releases). Tell the user when that is a pre-release. The two
   lines name some rules and options differently, so read the docs for the version you picked.
2. **Apply it** to each Kotlin module with `detekt { buildUponDefaultConfig = true }`. Put only the overrides
   in the root project's `config/detekt/detekt.yml`, which the plugin reads by default.
3. **Turn off `MaxLineLength`** (`style: MaxLineLength: active: false`). It defaults to 120 and doesn't read
   `.editorconfig`; ktlint already enforces the 110 from there.
4. **On a Compose project**, add the overrides from detekt's
   [Compose page](https://detekt.dev/docs/introduction/compose):
   - `FunctionNaming`: `ignoreAnnotated: ['Composable']`.
   - `TopLevelPropertyNaming`: `constantPattern: '[A-Z][A-Za-z0-9]*'`.
   - `LongParameterList`: `ignoreDefaultParameters: true`, and a higher `functionThreshold` (1.x) or
     `allowedFunctionParameters` (2.x).
   - `MagicNumber`: `ignorePropertyDeclaration: true`.
   - `UnusedPrivateMember` (1.x) or `UnusedPrivateFunction` (2.x): `ignoreAnnotated` with `Preview` and each
     multipreview annotation the project uses.
   - `TooManyFunctions`: `ignoreAnnotatedFunctions: ['Preview']`.
5. **Baseline existing code**, so only new findings fail. Always run `detektBaseline`, because Gradle's
   `check` runs plain `detekt` in both lines. Also run the baseline task for each CI task in step 6
   (`detektBaselineMain` for `detektMain`, `detektBaselineTest` for `detektTest`), since each task reads its
   own baseline file. Commit the `detekt-baseline*.xml` files they write in each module. A 1.x baseline
   doesn't work in 2.x: regenerate it when upgrading.
6. **Run it in CI, not in the pre-commit hook.** `awalsh128:github-cicd` owns the workflow file. Use
   `detektMain` and `detektTest` there, or `detekt<Variant>` on Android: plain `detekt` has no type resolution
   and skips every rule that needs it. Kotlin Multiplatform names these tasks differently; see
   [type resolution](https://detekt.dev/docs/gettingstarted/type-resolution).
7. **Verify** with plain `detekt` and the tasks CI runs, for example `./gradlew detekt detektMain detektTest`.
   The CI tasks need the compile classpath, so expect compilation and follow the heavy-run limits in
   `awalsh128:android-dev-slim`.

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
