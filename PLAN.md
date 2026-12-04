# Plan

- [x] Add the explicit-only `cleanup-branches` skill and its script
  - Files: `skills/github/cleanup-branches/`, `README.md`, `.github/workflows/validate.yml`
  - Check:
    `python3 -m unittest discover -s skills/github/cleanup-branches/scripts && python3 scripts/validate.py && python3 -m ruff check .`
  - Done: skill and script added, 28 tests and checks pass, review PASS after an approved third fix round.
- [x] Run the `cross-repo-drift` tests in CI
  - Files: `.github/workflows/validate.yml`
  - Check:
    `grep -qE 'run:.*skills/github/cross-repo-drift/scripts' .github/workflows/validate.yml && python3 -m unittest discover -s skills/github/cross-repo-drift/scripts`
  - Done: CI step added, check and review passed.
- [x] `cleanup-branches` must never delete `archive/*` branches (local and origin), including via `--approved`
  - Done: `archive/*` is kept, even with `--approved`, and is not a merge base; checks and review passed.
  - Files: `skills/github/cleanup-branches/`
  - Check:
    `python3 -m unittest discover -s skills/github/cleanup-branches/scripts && python3 scripts/validate.py && python3 -m ruff check .`
