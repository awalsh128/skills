---
name: todo-note
description:
  Use when starting work that takes several steps, such as a feature, a fix with follow-ups or a migration, or
  when the person asks to track TODOs. Keeps a live checklist per task, grouped by repo, in one secret GitHub
  Gist the person can read on a phone. Not for a question or one-step change, and not a replacement for a
  repo's own plan file such as PLAN.md.
---

# todo-note

The person follows the work from the note, so it must match what is done right now. Keep it without asking or
offering. All notes are in one secret gist: a header per repo, and under it a note per task.

Run it with `python3 <skill dir>/scripts/todo_note.py <command>`; `--help` lists the commands. It needs
`python3`, `git`, and `gh` signed in with the `gist` scope. Run `migrate`, for old per-note gists, only if the
person asks (see `--help`).

## Never put private data in a note

A secret gist is unlisted, not private: anyone with the link can read it, and one link shows the notes of
every repo. Keep secrets, tokens, and private or client data out of repo headers, note names and items.
Describe the step instead, such as "Add the API key to the deploy settings".

## Steps

1. **Start.** Before the first step of the work, run `add "<note>" "<item>" "<item>"` with every step you know
   of. Use one note per task or feature, or the note and repo your brief names. `add` files it under the
   current git repo ("General" outside one), so pass `--repo <name>` from any other folder. Other commands
   also find a note in another repo if no other note has that name.
2. **Give the link once.** Every command prints the link; pass on only the first one.
3. **Tick as you go.** Run `done "<note>" "<item text>"` as soon as each item is finished, before starting the
   next. `add` items you find on the way, and `rm` those that no longer apply.
4. **Archive.** When every item is done or removed, run `archive "<note>"`. It moves to its repo's collapsed
   Done list and is removed 7 days later; adding to it before then reopens it. Leave the note open if work
   remains.

Write items for a person on a phone: a few plain words that say what will be done, with no file paths, code or
jargon.

## Several agents on one task

All of them use the one note, so put its exact name and its repo in each worker's brief. Writing at the same
time is safe. Name items by their text, because numbers shift when another agent removes one.

## When a command fails

The note never blocks the work. If `gh` is offline, missing or not signed in, say so once, carry on, and leave
the note alone for the rest of the task. Other errors say what to fix, such as item text that matches nothing.
