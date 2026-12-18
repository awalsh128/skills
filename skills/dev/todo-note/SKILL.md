---
name: todo-note
description:
  Use when starting work that takes several steps, such as a feature, a fix with follow-ups or a migration, or
  when the person asks to track TODOs. Keeps one live checklist per task in a secret GitHub Gist the person
  can read on a phone. Not for a question or one-step change, and not a replacement for a repo's own plan file
  such as PLAN.md.
---

# todo-note

The person follows the work from the note, so it must match what is done right now. Keep it without asking or
offering.

Run it with `python3 <skill dir>/scripts/todo_note.py <command>`; `--help` lists the commands. It needs
`python3`, `git`, and `gh` signed in with the `gist` scope.

## Never put private data in a note

A secret gist is unlisted, not private: anyone with the link can read it. Keep secrets, tokens, and private or
client data out of the note's name and its items. Describe the step instead, such as "Add the API key to the
deploy settings". Each note also shows the directory the command ran in, so when that path names something
private, run the command from another directory.

## Steps

1. **Start.** Before the first step of the work, run `add "<note>" "<item>" "<item>"` with every step you know
   of. Use one note per task or feature. Its name must make sense among notes from all the person's repos,
   because adding to a name that exists reopens that note. If your brief names a note, use that one.
2. **Give the link once.** Every command prints the link; pass on only the first one. `url` without a name
   prints the index of all notes, for when the person wants one page to bookmark.
3. **Tick as you go.** Run `done "<note>" "<item text>"` as soon as each item is finished, before starting the
   next. `add` items you find on the way, and `rm` those that no longer apply.
4. **Archive.** When every item is done or removed, run `archive "<note>"`. Leave the note open if work
   remains.

Write items for a person on a phone: a few plain words that say what will be done, with no file paths, code or
jargon.

## Several agents on one task

All of them use the one note, so put its exact name in each worker's brief. Writing at the same time is safe.
Name items by their text, because numbers shift when another agent removes one.

## When a command fails

The note never blocks the work. If `gh` is offline, missing or not signed in, say so once, carry on, and leave
the note alone for the rest of the task. Other errors say what to fix, such as item text that matches nothing.
