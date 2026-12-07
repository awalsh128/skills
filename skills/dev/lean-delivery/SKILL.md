---
name: lean-delivery
description:
  Use when agents deliver pull requests that CI gates and you decide how much process a change gets, or the
  user says "lean-delivery". Covers tiering a change by type, the cheap checks that replace a local rerun of
  the suite before merging, and when tasks run in sequence instead of in parallel. Not for the merge and
  branch cleanup (use land-pr), writing tests (use unit-tests) or CI workflow files (use github-cicd).
---

# lean-delivery

CI runs the full suite at the head you merge; that run is the gate. Spend local time only on what CI cannot
show: a fast signal while working, and proof that the head you merge is the head CI judged.

## 1. Tier the change

Classify each change by its diff, not its title. When unsure, it is a behaviour change.

- **Docs, style, whitespace:** no behaviour can change. Skip the plan round, critic or review passes, and the
  code and test convention skills. Make the change, prove the claim cheaply, and let CI run. Proofs:
  whitespace-only means `git diff -w --ignore-blank-lines <base>` is empty; docs-only means every path in
  `git diff --name-only <base>` is documentation.
- **Behaviour change:** tests first, then code. The plan is approved in the same round as the tests, not in a
  round of its own. Locally the worker runs the targeted tests, as `unit-tests` says, and leaves the full
  suite to CI. One review pass on the diff.

Where the repo approves tests before code, an agent never edits an approved test; a change that needs one goes
back to the person who approved it.

## 2. Before merging: check, don't rerun

When CI ran the full suite at the head you are about to merge, do not run the suite again locally. The repo's
`CLAUDE.md` may say where its full suite runs; when it runs only locally, run it once here instead. Check
these instead, and stop on any that fails:

1. **CI at the exact head.** `gh pr view <n> --json headRefOid,statusCheckRollup`: every required check
   passed, and the runs are for `headRefOid`, not an earlier commit.
2. **Approved tests unchanged.** Every protected or approved test file is byte-identical to the approved
   version: `git diff --quiet <approved-sha> <head> -- <files>`, or a matching hash from the repo's manifest.
3. **Scope.** `gh pr diff <n> --name-only` lists only paths the pull request claims to change. An unclaimed
   path is a finding, not noise.
4. **Pinned merge.** The merge names the head you checked (`gh pr merge <n> --match-head-commit <sha>`), so a
   push after the checks makes it fail. Use `land-pr` for the merge itself.

If the head moves, start the list again. Rerun locally only to chase a failure CI cannot show (hardware, a
local service CI lacks), and say why.

## 3. Schedule by files

Before starting tasks in parallel, compare the files each one will touch. Tasks that share a file run in
sequence, the second starting from the first's merged result; only disjoint tasks run in parallel. Two pull
requests on one file cost a rebase cycle and a second CI run.

## Report

Per change: its tier and the proof, the targeted tests run, and before a merge the four checks with the head
SHA they cover.
