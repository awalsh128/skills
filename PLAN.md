# Plan

- [ ] Run the `cross-repo-drift` tests in CI
  - Files: `.github/workflows/validate.yml`
  - Check:
    `grep -qE 'run:.*skills/github/cross-repo-drift/scripts' .github/workflows/validate.yml && python3 -m unittest discover -s skills/github/cross-repo-drift/scripts`
