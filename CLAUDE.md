# awalsh128 skills

A Claude Code plugin of personal agentic skills, with the base agents that work through a repo's plan.

@AGENTS.md

@docs/domain/overview.md

## Commands

- Use `Quick Commands` in `AGENTS.md`.

## Plan

- `PLAN.md` is the source of truth for work state. Read it at the start.
- `PLAN.md` is local and git-ignored. Do not commit it.
- The main session updates it after each step. Subagents don't edit it.
- When compacting, keep the checklist state: done, in progress and blocked items.

## Overrides

Each line here replaces the named user-level or base rule. In this repo, these win.

- Replaces "Ask the user in plain text when you need a decision." (orchestrator): in a Pane terminal, ask as
  the user-level Pane Notify rules say; outside Pane, ask in the chat.
- Replaces "Use Bash only to read git state, take the snapshot and diff below, and run an acceptance check"
  (orchestrator): it may also run `runpane notify` and `runpane report` to ask the user.
