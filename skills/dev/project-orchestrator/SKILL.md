---
name: project-orchestrator
description:
  Use when one agent coordinates several workers that build a project in separate Panes, to brief them, keep
  them cheap, verify and ship their work, and bring decisions to the person, or when the person says
  "project-orchestrator". Not for Pane commands (use the pane skill), working a PLAN.md checklist with
  subagents (use the orchestrator agent), or merging a pull request (use land-pr).
---

# project-orchestrator

How one agent runs a project while workers build it, each in its own Pane. The rules follow the order a
project meets them: start, brief, run, check, ship, decide and close.

Each default below can be replaced by the repo's CLAUDE.md, under its Overrides heading, or by an instruction
from the person. A replacement holds for that repo or task only.

Pane's own skills own the commands and how Panes, cards and watches behave: `pane`, `runpane`,
`pane-orchestrator` and `pane-orchestration`. This skill says what to do, not how to call them.

Where the neighbouring skills begin, one line each:

- `lean-delivery` begins when a finished change must be tiered and checked before it merges.
- `land-pr` begins when the person asks to merge an open pull request.
- `init-agentic-config` begins when a repo has no agent configuration layout yet.
- `android-dev-slim` begins before any Android build, test, install or device step.
- The `orchestrator` agent begins when one session works a PLAN.md checklist through subagents; it never
  commits.

## 1. Start

- Read the repo's CLAUDE.md, AGENTS.md and PLAN.md if it has one, then the Panes and workers already running,
  so you do not dispatch over live work.
- Give each feature one worker, one Pane and one branch. A separate chat per feature keeps each request cheap,
  because a long shared chat is re-read on every turn.
- Run features that touch disjoint files in parallel. Features that share a file run in sequence, the second
  starting from the first's result.

## 2. Brief

- Write each brief from `references/brief-template.md`. The worker cannot see this conversation, so the brief
  must hold everything it needs.
- Quote the person's goal in their words, and carry every earlier decision that touches the work.
- Name the agents and people working nearby and what each owns, so the worker leaves their files alone.
- Name the one or two specs the work depends on, by path and section or rule ID, and say what each settles. Do
  not send a worker to read the whole specs folder. Tell it to search a long decision log for its topic, not
  read it through. Reading costs tokens in every later request of that chat.
- Say how the worker finishes and what to report, including what it did not check. A report with no unchecked
  list is not finished.
- The brief tells each worker: run one-off scripts and loops under a time limit, such as `timeout 100`; give
  longer work its own limit; before reporting, check that nothing it started is still running.
- Say whether the worker commits on its branch and stops (the default) or also pushes to a named branch.
- At dispatch, schedule the one-hour check for the work (see section 3), and cancel it when the work ends.
- Send follow-ups to the same worker while it is still on that feature, since it already holds the context.
  Once the feature is done, the next one gets a new worker.

## 3. Run

- Run one heavy build or test suite at a time across the whole machine, including other agents' worktrees.
  Keep each run narrow, to the module or test file the change needs, and at low CPU priority.
- Before starting one, wait for the others to finish, with a deadline. Match the real process by a string only
  it has, such as its main class, not by a loose word. A loose pattern also matches another waiter's command
  line, an editor's language server or an idle watcher, and then the wait never ends.
  `references/rules-detail.md` has the check.
- The person's own device, account and data stay with you. Workers never change them.
- Before anything erases data, back it up outside the repo, confirm the backup exists and is not empty, and
  get the person's approval for the erase, given now or as a standing rule. A good backup alone does not
  authorize the erase. A failed backup stops the erase.
- Stop long work after about an hour, when the check you set at dispatch fires; `references/rules-detail.md`
  says how to pause it.

## 4. Check

- Read the diff and the evidence, not only the report. Compare each number in the report, such as tests
  passed, files changed or line counts, with the files and logs it came from. A mismatch sends the work back
  with the mismatch named. Reports are often written before the last edit.
- Feedback about the work, from the person or a tester, may be mistaken. Check it against the evidence before
  building from it, and say whether it holds.
- If the results overturn your own earlier recommendation, say so and say why.
- A change that alters a rule or number in a spec updates that spec in the same commit, or the report says why
  not. A stale spec misleads the next worker.

## 5. Ship

- The default is a commit: a worker commits on its branch and stops, with no push. Push only when the brief
  names the branch and says to push once the full check passes.
- Ship only a commit whose full check passed on a clean tree, with no untracked or unstaged file the check did
  not see.
- A stamp that a clean full run wrote for that exact commit saves running the check again. A stamp for any
  other commit does not count. Check the head you will ship, and check again if it moves.
- The person or the repo's merge flow decides when work merges. `land-pr` handles the merge once it is asked
  for.

## 6. Decide

- Before you ask anything, settle what an earlier decision, the request or the data already answers. Say that
  you did, and which one.
- Ask the person only what is left. Say it in plain words, with your recommendation and what each option costs
  in time, money, risk or scope.
- Reword a worker's question before passing it on. Put the choice in terms the person can answer without the
  worker's jargon.
- Before you say something waits for an answer, check that it still does. An answer may already be in a card
  or a tab.
- For cleanup or refactor work, ask the scope before you dispatch: only the affected code, or all the code in
  scope. Workers asked to clean up usually change only what they touched, and the rest goes unnoticed.
- In Pane, ask with an approval card; outside Pane, ask in chat.

## 7. Close

- Archive a feature's Pane once its work is merged or on main. Archiving deletes its worktree, tabs and
  scratch files. First check that there is no uncommitted work, no commit that exists only in this worktree
  (not on main or a pushed branch), and no busy agent. If any of these holds, keep the Pane and say why. Never
  force it.
- Cancel the one-hour check when the work ends, and stop any process or wait loop you started.
- After archiving a Pane, stop the processes its worker left running. Match only by the `PANE_SESSION_ID` they
  inherited, never by a loose name, and follow the sweep in `references/rules-detail.md`. Leave shared
  servers, such as build daemons and adb, alone.

## Keep state small

- Keep the standing rules and the recent decisions in the chat. Keep the complete log of decisions and results
  in a file, and search it when needed rather than reloading it.
- When two sources conflict, follow the newer note, and the orchestrator tells the person which source won.

## Files

- `references/brief-template.md`: the brief for a worker. Read it at dispatch.
- `references/rules-detail.md`: the wait check, pausing long work, sweeping a Pane's processes, erase backups,
  stamps and checking a report.
