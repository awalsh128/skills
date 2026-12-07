# Repo layer templates

Replace every `<...>`. Delete a section that has nothing to say rather than filling it.

## CLAUDE.md

Keep it between 15 and 30 lines. Imports load in every session, so import only the overview (and `AGENTS.md`
when the repo has one). List other notes as plain paths.

```markdown
# <repo name>

<One sentence on what this repo is.>

@docs/domain/overview.md

## Commands

- Test: `<command>`
- Full suite: `<runs in CI on each pull request | runs only locally>`

## Plan

- `PLAN.md` is the source of truth for work state. Read it at the start.
- The main session updates it after each step. Subagents don't edit it.
- When compacting, keep the checklist state: done, in progress and blocked items.

## Overrides

Each line here replaces the named user-level or base rule. In this repo, these win.

- none
```

Write an override as `- Replaces "<the base rule>": <the rule here>`.

## docs/domain/overview.md

```markdown
# Domain overview

<What the system does and for whom, in two or three sentences.>

## Terms

- **<term>:** <meaning here>

## Always true

- <invariant>

## More

- `docs/domain/<topic>.md`: read it when <situation>
```

## .claude/rules/<area>.md

`paths` is the only frontmatter field a rule reads. A rule without it loads in every session.

```markdown
---
paths:
  - "<glob, such as src/billing/**>"
---

# <Area>

- <rule that applies to these files only>
```

## PLAN.md

```markdown
# Plan

- [ ] <one outcome>
  - Files: `<path>`
  - Check: `<command that fails until the item is done>`
```

## .claude/settings.json

Merge these keys into an existing file. Include `agent` only when the user chose the orchestrator for this
repo.

```json
{
  "extraKnownMarketplaces": {
    "awalsh128-skills": {
      "source": { "source": "github", "repo": "awalsh128/skills" }
    }
  },
  "enabledPlugins": {
    "awalsh128@awalsh128-skills": true
  },
  "agent": "awalsh128:orchestrator"
}
```

## Domain specialist (optional)

`.claude/agents/implementer.md` or `reviewer.md`. The orchestrator prefers it over the base agent and passes
the working terms in its prompt, so the file holds domain knowledge only. A reviewer keeps read-only tools.

```markdown
---
name: <implementer or reviewer>
description: <what this repo's version knows>
tools: <Read, Edit, Write, Bash, Grep, Glob, Skill for an implementer; Read, Grep, Glob for a reviewer>
---

Read `docs/domain/<topic>.md` first.

- <domain rule>
```

To stop the base agent being used anywhere in this repo, also add to `.claude/settings.json`:

```json
{
  "permissions": {
    "deny": ["Agent(awalsh128:<implementer or reviewer>)"]
  }
}
```
