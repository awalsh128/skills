---
name: cleanup-branches
description:
  Use only when the user says "cleanup-branches" or explicitly invokes it, to delete merged git branches,
  locally and on origin, in one repo or every repo under a directory. Not for merging a pull request and
  tidying its branch (use land-pr), rewriting commit history, or deleting tags or releases.
disable-model-invocation: true
---

# cleanup-branches

`<skill dir>/scripts/cleanup_branches.py` decides what is safe to delete. Don't delete branches by hand or
second-guess a branch it keeps.

## Steps

1. **Dry run.** `python3 <skill dir>/scripts/cleanup_branches.py <repo or directory>`. Use the path the user
   gave, else the current repo.
2. **Summarize** per repo: what would be deleted and why, the leftovers, and every repo marked `SKIPPED` with
   its reason.
3. **Apply the safe set.** The same command with `--apply`. Report any `FAILED` line and the deletion log
   path.
4. **Ask about leftovers** before touching any: unmerged branches (closed PR or no PR), clean worktrees with a
   merged branch, and stale worktree entries. In Pane, ask through Approvals as the Pane rules say.
5. **Act on approved items only.**
   - Branch: run with that one repo, `--apply` and one `--approved '<token>'` per branch, copying the token
     the script printed, so the deletion is logged and a branch that has since moved is kept.
   - Worktree: `git worktree remove <path>`, never with `--force`. It also removes ignored files, so say so
     when asking, and leave Pane's worktrees to be archived in Pane.
   - Stale entries: `git worktree prune`.

## Restore

Each line of the deletion log has the repo, scope, branch and SHA, and the commit stays under
`refs/cleanup-branches/<sha>` in that repo. Restore a local branch with `git branch <branch> <sha>`, a remote
one with `git push origin <sha>:refs/heads/<branch>`.

## After

If merged head branches had piled up on origin, suggest GitHub's "Automatically delete head branches" setting
(repo Settings, General, Pull Requests). Never change it unasked.
