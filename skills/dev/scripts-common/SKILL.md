---
name: scripts-common
description: >-
  Use when a repo adds, changes or reviews a script under scripts/dev or scripts/ops, when code anywhere in a
  repo could reuse one of the Bash, TypeScript or Python helpers from awalsh128/scripts-common, or the user
  asks to set up a new or existing repo with its shared scripts and helpers. Reuses those scripts and helpers
  instead of writing them again. Not for changing scripts-common itself, for Bash style and linting (use bash)
  or for CI workflow files (use github-cicd).
---

# scripts-common

`awalsh128/scripts-common` is the single source for scripts that handle concerns common to many repos, and for
the helpers those scripts are built on. A repo's own scripts should only hold what is specific to it. This
skill holds no copy of the repo's contents, so read the live repo every time: what it offers grows.

## Steps

To reuse a helper in code outside scripts/dev and scripts/ops, do steps 1, 2, 4 (the helper and repeated-code
parts), 5 and 6, and skip step 3; place the code where the repo's own layout puts it.

1. **Read scripts-common.** Use `~/repos/scripts-common` if it exists
   (`git -C ~/repos/scripts-common pull --ff-only` first when it is clean), otherwise read it read-only with
   `gh api repos/awalsh128/scripts-common/contents/<path>`. Never clone it into the current repo. Read its
   `README.md` and list every top-level folder, so you know each shared script and each helper module. Done
   when you can name what it offers for the concern at hand, or that it offers nothing.
2. **Read this repo's scripts.** List `scripts/`, any `lib/` or vendored folder, the language and build tool,
   and how CI calls the scripts. Existing names, paths and entry points win over this skill unless the user
   says otherwise.
3. **Place each script.**
   - **scripts/dev/:** run by hand by a developer, such as setup, regenerating fixtures or a hotfix flow.
   - **scripts/ops/:** run by CI or the release, such as repo checks, build, deploy and release support.

   In an existing repo with another layout, propose the move in the report instead of moving files unasked.

4. **Reuse before writing**, for each concern:
   - A shared script covers it: use that script as scripts-common's README says, and keep only a thin wrapper
     in scripts/dev or scripts/ops when the repo needs its own arguments.
   - A helper covers part of it: write the script locally on top of the helper.
   - Nothing covers it, and the concern is one other repos have too: write it locally and list it in the
     report as a candidate to move into scripts-common.

   In an existing repo, also find local code that repeats a helper (colour output, command checks, a clean git
   tree check, running a child process, logging) and replace it, keeping its behaviour.

5. **Wire it in** with the install and update steps in scripts-common's README for each language used. Keep
   these rules the README implies:
   - The Bash copy is replaced whole on each update, so keep the repo's own files out of its folder, and
     commit the folder with its `VERSION` file.
   - Source the Bash modules with a path relative to the script's own file, matching where the script sits
     under scripts/dev or scripts/ops.
   - Pin a release for TypeScript and Python, never `main`.

   Use `bash` alongside for the shell scripts and `code-design` for the code itself.

6. **Run what you wrote.** Run each new or changed script once, with its dry-run or help mode when it changes
   state, and run the repo's lint for it. Done when every script ran and the lint passes.
7. **Report.** One line per script: reused as is, wrapped, written on a helper, or written locally. Then the
   candidates for scripts-common and any layout moves you propose.
