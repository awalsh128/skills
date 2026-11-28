# Domain overview

The repo publishes one Claude Code plugin, `awalsh128`, for developers who use Claude Code or another agent
that reads `SKILL.md` files. Each skill covers a recurring dev task and applies one set of conventions.

## Terms

- **Skill:** a folder under `skills/<group>/` with a `SKILL.md` and, optionally, `references/`, `scripts/` and
  `evals/`.
- **Group:** a folder of skills that `plugin.json` lists under `skills`.
- **Base agents:** `orchestrator`, `implementer` and `reviewer` in `agents/`, which ship with the plugin.
- **Eval case:** a model-run test of a skill under its `evals/`, or of the layering rules under the root
  `evals/`. It is separate from the Python unit tests.

## Always true

- CI calls no model, so it runs no eval cases.
