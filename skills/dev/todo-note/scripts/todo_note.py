#!/usr/bin/env python3
"""Keep simple TODO notes in secret GitHub gists, with one index gist that links them all.

Needs git and a gh signed in with the gist scope. A note is found by its gist description, so it can be
reached from any machine or worktree. Content is written with `git push`, which GitHub rejects when someone
else wrote first. The gist REST API has no such check and would silently overwrite them.
"""

import argparse
import functools
import getpass
import itertools
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

NOTE_PREFIX = "todo-note: "
INDEX_DESCRIPTION = "todo-note index"
RETIRED_PREFIX = "todo-note merged: "
NOTE_FILE = "todo.md"
INDEX_FILE = "todo-index.md"
ARCHIVED_LINE = "**Archived:** the whole note is done."
MOVED_PREFIX = "Moved to http"
UNREADABLE = "unreadable"
MAX_ATTEMPTS = 8
MAX_DELAY_SECONDS = 2.0
COMMAND_TIMEOUT_SECONDS = 60
CREATED_CACHE_SECONDS = 60 * 60  # far longer than GitHub's gist list lags behind

GIST_ID_PATTERN = re.compile(r"[0-9a-f]+")
AGENT_PATTERN = re.compile(r"\w[\w.-]*")
UNNAMED_AGENT = "someone"

ITEM_PATTERN = re.compile(r"^(\s*[-*+] )\[([ xX])\] (.+)$")
INDEX_ROW_PATTERN = re.compile(r"^- \[.*\]\(\S+/([0-9a-f]+)\): (archived|\d+ open)$")
MARKDOWN_SPECIAL = re.compile(r"([\\\[\]*_`<>])")

# The user's git config is for their repos. Here it could rename the remote, rewrite its URL or sign commits.
GIT_ENVIRONMENT = {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_ATTR_NOSYSTEM": "1",
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_ASKPASS": "",  # empty also turns off SSH_ASKPASS
}
GIT_SETTINGS = (
    *("-c", "credential.helper=!gh auth git-credential"),
    *("-c", "user.name=todo-note", "-c", "user.email=todo-note@localhost"),
    *("-c", f"core.attributesFile={os.devnull}"),
)

EPILOG = """\
A note name is matched ignoring case. <item> is an item number from `show`, or text: the whole item, or a part
that only one item contains. A whole number always means an item number. Text is safer than a number, because
numbers shift when another agent removes an item. Put `--` before text that starts with a dash.

examples:
  todo_note.py add "Release 2" "Write the changelog" "Tag the build"
  todo_note.py show "Release 2"
  todo_note.py done "Release 2" changelog
"""


class NoteError(Exception):
    """A problem to show the user; the message is complete."""


class UnreadableError(NoteError):
    """The gist exists, but its file is missing, so only this note is affected."""


class StaleError(Exception):
    """A clone no longer holds the newest content of its gist."""


class MovedError(Exception):
    """The gist was merged into another one, so look the note up again."""

    def __init__(self, gist: "Gist"):
        super().__init__(f"{gist.url} was merged into another gist")
        self.gist = gist


@dataclass(frozen=True)
class Gist:
    id: str
    owner: str
    description: str
    url: str
    git_url: str
    created_at: str

    @property
    def note_name(self) -> str | None:
        if not self.description.startswith(NOTE_PREFIX):
            return None
        return self.description.removeprefix(NOTE_PREFIX)


@dataclass
class Item:
    text: str
    is_done: bool = False
    bullet: str = "- "

    def __str__(self) -> str:
        return f"{self.bullet}[{'x' if self.is_done else ' '}] {self.text}"


@dataclass
class Note:
    title: str
    updated: str = ""
    is_archived: bool = False
    # Lines a person wrote by hand stay in place as strings.
    body: list[Item | str] = field(default_factory=list)

    @property
    def items(self) -> list[Item]:
        return [entry for entry in self.body if isinstance(entry, Item)]

    @property
    def open_count(self) -> int:
        return sum(not item.is_done for item in self.items)

    @property
    def status(self) -> str:
        return "archived" if self.is_archived else f"{self.open_count} open"

    def render(self) -> str:
        archived = [ARCHIVED_LINE, ""] if self.is_archived else []
        lines = [f"# {self.title}", "", self.updated, "", *archived, *map(str, self.body)]
        return "\n".join(lines).rstrip() + "\n"


# Changes a note in place and returns what to tell the user. It may run again on newer content.
Change = Callable[[Note], str]


@dataclass(frozen=True)
class Target:
    """An item by its text, so a replay cannot hit another item after the numbers shift."""

    text: str
    occurrence: int  # among items with the same text, which only hand edits create

    def find(self, note: Note) -> Item | None:
        same = [item for item in note.items if item.text == self.text]
        return same[self.occurrence] if self.occurrence < len(same) else None


@dataclass
class Checkout:
    """A throwaway clone of a gist."""

    root: Path
    file: Path
    text: str

    def push(self, text: str) -> bool:
        """Write the new text, or return False when someone else wrote since the clone."""
        self.file.write_bytes(text.encode())
        git(self.root, "commit", "--quiet", "--all", "--message", "todo-note")
        result = run_git(self.root, "push", "--porcelain", "origin", "HEAD")
        if result.returncode == 0:
            return True
        # Porcelain output marks a ref the server refused with "!". Anything else is a real failure.
        if any(line.startswith("!") for line in result.stdout.splitlines()):
            return False
        raise NoteError(f"git push failed: {result.stderr.strip()}")

    def is_current(self) -> bool:
        """Whether nobody wrote since the clone."""
        local = git(self.root, "rev-parse", "HEAD")
        remote = git(self.root, "ls-remote", "origin", "HEAD")
        return remote.split()[:1] == [local.strip()]


def run(command: list[str], stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    # Inherited GIT_ variables can hold config too, or point at the repo of a hook that runs this.
    inherited = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    try:
        return subprocess.run(
            command,
            input=stdin,
            env=inherited | GIT_ENVIRONMENT,
            capture_output=True,
            encoding="utf-8",
            timeout=COMMAND_TIMEOUT_SECONDS,
        )
    except FileNotFoundError as error:
        raise NoteError(f"{command[0]} is not installed") from error
    except subprocess.TimeoutExpired as error:
        raise NoteError(f"{command[0]} gave no answer in {COMMAND_TIMEOUT_SECONDS} seconds") from error


def run_git(directory: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return run(["git", "-C", str(directory), *GIT_SETTINGS, *args])


def git(directory: Path, *args: str) -> str:
    result = run_git(directory, *args)
    if result.returncode != 0:
        raise NoteError(f"git failed: {result.stderr.strip()}")
    return result.stdout


def gh_api(endpoint: str, *options: str, body: dict | None = None):
    command = ["gh", "api", *options, endpoint]
    if body is not None:
        command += ["--input", "-"]
    result = run(command, None if body is None else json.dumps(body))
    if result.returncode != 0:
        raise NoteError(f"gh api {endpoint} failed: {result.stderr.strip()}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise NoteError(f"gh api {endpoint} returned invalid JSON") from error


def attempts() -> Iterator[int]:
    """Attempt numbers, with a growing random pause before each retry."""
    for attempt in range(MAX_ATTEMPTS):
        if attempt:
            time.sleep(random.uniform(0.5, 1) * min(MAX_DELAY_SECONDS, 0.2 * 2**attempt))
        yield attempt


def one_line(text: str) -> str:
    collapsed = " ".join(text.split())
    if not collapsed:
        raise NoteError("a note name or item cannot be empty")
    return collapsed


def parse_gist(data: dict) -> Gist:
    return Gist(
        id=data["id"],
        owner=(data.get("owner") or {}).get("login", ""),
        description=data.get("description") or "",
        url=data["html_url"],
        git_url=data["git_pull_url"],
        created_at=data["created_at"],
    )


@functools.cache
def current_login() -> str:
    """The signed-in account, which cannot change while a command runs."""
    return gh_api("user")["login"]


def is_own(gist: Gist) -> bool:
    """A secret gist of another account can be fetched by id, but must never be merged, written or listed."""
    return gist.owner == current_login()


def fetch_gist(gist_id: str) -> Gist | None:
    """The gist, or None when it was deleted or belongs to another account."""
    try:
        gist = parse_gist(gh_api(f"gists/{gist_id}"))
    except NoteError as error:
        if "HTTP 404" in str(error):
            return None
        raise
    return gist if is_own(gist) else None


def created_cache() -> Path:
    """A directory with one empty file per gist created here, so parallel agents never write the same file."""
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "todo-note"


def remember_created(gist: Gist) -> None:
    """Best effort: without the cache, a command may only miss a gist that GitHub does not list yet."""
    with suppress(OSError):
        created_cache().mkdir(parents=True, exist_ok=True)
        (created_cache() / gist.id).touch()


def recently_created_ids() -> list[str]:
    oldest = time.time() - CREATED_CACHE_SECONDS
    try:
        entries = [entry for entry in created_cache().iterdir() if GIST_ID_PATTERN.fullmatch(entry.name)]
        return [entry.name for entry in entries if entry.stat().st_mtime > oldest]
    except OSError:
        return []


def load_gists(*known: Gist) -> list[Gist]:
    """All the user's gists, with the known and recently created ones that GitHub's list may still leave out.

    A failure raises, so it is never mistaken for a missing note.
    """
    pages = gh_api("gists?per_page=100", "--paginate", "--slurp")
    listed = [parse_gist(data) for page in pages for data in page]
    gists = {gist.id: gist for gist in [*known, *listed]}
    unlisted = [fetch_gist(gist_id) for gist_id in recently_created_ids() if gist_id not in gists]
    return [gist for gist in [*gists.values(), *unlisted] if gist and is_own(gist)]


def create_gist(description: str, file_name: str, text: str) -> Gist:
    body = {"description": description, "public": False, "files": {file_name: {"content": text}}}
    gist = parse_gist(gh_api("gists", "--method", "POST", body=body))
    remember_created(gist)
    return gist


@contextmanager
def checkout(gist: Gist) -> Iterator[Checkout]:
    with tempfile.TemporaryDirectory(prefix="todo-note-") as directory:
        root = Path(directory)
        git(root, "clone", "--quiet", "--depth", "1", gist.git_url, ".")
        file = root / (INDEX_FILE if gist.description == INDEX_DESCRIPTION else NOTE_FILE)
        if not file.is_file():
            raise UnreadableError(f"{gist.url} has no file {file.name}")
        text = file.read_text(encoding="utf-8", errors="replace")
        if text.startswith(MOVED_PREFIX):
            raise MovedError(gist)
        yield Checkout(root, file, text)


def agent_name() -> str:
    """Who is writing. A user name that is not one plain word could be a path, so it is not shown."""
    if os.environ.get("CLAUDECODE"):
        return "claude"
    user = getpass.getuser()  # comes from the environment, so it can hold anything
    return user if AGENT_PATTERN.fullmatch(user) else UNNAMED_AGENT


def updated_line() -> str:
    """When and by whom, and nothing else: anyone with the link reads it, so no directory or path."""
    moment = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    return f"Updated {moment} by {agent_name()}"


def parse_line(line: str) -> Item | str:
    match = ITEM_PATTERN.match(line)
    if not match:
        return line
    bullet, mark, text = match.groups()
    return Item(text.strip(), mark != " ", bullet)


def parse_note(text: str, name: str) -> Note:
    note = Note(title=name)
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        note.title = lines.pop(0).removeprefix("# ").strip()
    while lines:
        line = lines[0].strip()
        if line.startswith("Updated ") and not note.updated:
            note.updated = line
        elif line == ARCHIVED_LINE:
            note.is_archived = True
        elif line:
            break
        lines.pop(0)
    note.body = [parse_line(line) for line in lines]
    return note


def read_note(gist: Gist) -> Note:
    with checkout(gist) as copy:
        return parse_note(copy.text, gist.note_name or "")


def try_edit(gist: Gist, change: Change) -> tuple[Note, str] | None:
    """Apply the change to the newest content, or return None when someone else wrote first."""
    with checkout(gist) as copy:
        note = parse_note(copy.text, gist.note_name or "")
        before = note.render()
        message = change(note)
        if note.render() == before:
            return note, message
        note.updated = updated_line()
        return (note, message) if copy.push(note.render()) else None


def edit_note(gist: Gist, change: Change) -> tuple[Note, str]:
    for _ in attempts():
        edited = try_edit(gist, change)
        if edited:
            return edited
    raise NoteError(f"{gist.url} kept changing, gave up after {MAX_ATTEMPTS} attempts; nothing was written")


def add_item(note: Note, item: Item) -> None:
    """Add after the last item, or reopen the item that already has this text."""
    same = [known for known in note.items if known.text == item.text]
    if not same:
        positions = [index for index, entry in enumerate(note.body) if isinstance(entry, Item)]
        note.body.insert(positions[-1] + 1 if positions else len(note.body), item)
    elif not item.is_done and all(known.is_done for known in same):
        same[0].is_done = False


def add_change(texts: Sequence[str]) -> Change:
    def change(note: Note) -> str:
        for text in texts:
            add_item(note, Item(text))
        note.is_archived = False
        return "added " + ", ".join(texts)

    return change


def merge_change(other: Note) -> Change:
    """Bring in each line the note lacks, in order. An item that is open in either note stays open."""

    def change(note: Note) -> str:
        known_items = {item.text for item in note.items}
        missing = []
        for entry in other.body:
            if isinstance(entry, Item) and entry.text in known_items:
                add_item(note, entry)
            elif isinstance(entry, Item) or not entry.strip() or entry not in note.body:
                missing.append(entry)
        # Blank lines alone are not worth a write, and would pile up when the merge is retried.
        if any(str(entry).strip() for entry in missing):
            note.body += missing
        note.is_archived = note.is_archived and other.is_archived
        return "merged"

    return change


def numbered_body(note: Note) -> str:
    """The note as text, with each item's number. Lines a person wrote by hand have none."""
    numbers = itertools.count(1)
    lines = [
        f"{next(numbers)}. {str(entry).strip()}" if isinstance(entry, Item) else entry for entry in note.body
    ]
    return "\n".join(lines) or "(no items)"


def resolve_target(note: Note, query: str) -> Target:
    items = note.items
    if query.isdecimal():
        if not 1 <= int(query) <= len(items):
            raise NoteError(f"there is no item {query}; the items are:\n{numbered_body(note)}")
        item = items[int(query) - 1]
    else:
        wanted = query.casefold()
        matches = [item for item in items if item.text.casefold() == wanted]
        matches = matches or [item for item in items if wanted in item.text.casefold()]
        if len(matches) != 1:
            problem = "several items match" if matches else "no item matches"
            raise NoteError(f"{problem} {query!r}; the items are:\n{numbered_body(note)}")
        item = matches[0]
    same = [other for other in items if other.text == item.text]
    return Target(item.text, next(index for index, other in enumerate(same) if other is item))


def item_change(query: str, apply: Callable[[Note, Item], str]) -> Change:
    """A change to one item, which is resolved on the first run only."""
    target = None

    def change(note: Note) -> str:
        nonlocal target
        target = target or resolve_target(note, query)
        item = target.find(note)
        if item is None:
            raise NoteError(f"someone else just removed {target.text!r}; nothing was changed")
        return apply(note, item)

    return change


def mark_done(_note: Note, item: Item) -> str:
    item.is_done = True
    return f"done {item.text}"


def mark_open(note: Note, item: Item) -> str:
    item.is_done = False
    note.is_archived = False
    return f"reopened {item.text}"


def remove_item(note: Note, item: Item) -> str:
    note.body = [entry for entry in note.body if entry is not item]
    return f"removed {item.text}"


def archive(note: Note) -> str:
    note.is_archived = True
    return "archived"


def oldest_first(gists: list[Gist]) -> list[Gist]:
    """Every agent must settle on the same gist, so the id breaks a tie."""
    return sorted(gists, key=lambda gist: (gist.created_at, gist.id))


def current_merge(copy: Checkout, name: str) -> Change:
    """Merge the duplicate that was cloned, unless someone wrote to it since.

    The check runs after the winner was cloned. If another agent merged the duplicate and then changed the
    winner, this copy is old and would reopen or re-add what that change finished.
    """
    merge = merge_change(parse_note(copy.text, name))

    def change(note: Note) -> str:
        if not copy.is_current():
            raise StaleError
        return merge(note)

    return change


def merge_and_point(loser: Gist, winner: Gist) -> bool:
    """Merge a duplicate into the winner and leave a pointer in it, or return False if it changed meanwhile.

    One clone spans the merge and the pointer, so the pointer is refused when an item arrives in between. A
    writer that comes later is refused in turn, finds the pointer and looks the note up again.
    """
    with checkout(loser) as copy:
        if loser.note_name is not None:  # the index holds nothing that the notes do not
            edit_note(winner, current_merge(copy, loser.note_name))
        return copy.push(f"{MOVED_PREFIX}{winner.url.removeprefix('http')}\n")


def try_retire(loser: Gist, winner: Gist) -> bool:
    try:
        return merge_and_point(loser, winner)
    except StaleError:
        return False
    except MovedError as error:
        if error.gist == winner:
            raise
        return True  # another agent retired it first


def retire(loser: Gist, winner: Gist) -> None:
    if not any(try_retire(loser, winner) for _ in attempts()):
        raise NoteError(f"{loser.url} kept changing, so it could not be merged into {winner.url}")
    body = {"description": f"{RETIRED_PREFIX}{loser.note_name or 'index'}"}
    try:
        gh_api(f"gists/{loser.id}", "--method", "PATCH", body=body)
    except NoteError as error:
        # Another agent is renaming it too, or deleted it. The next lookup tries again if needed.
        if "HTTP 409" not in str(error) and "HTTP 404" not in str(error):
            raise


def settle(matches: list[Gist]) -> Gist:
    """The one gist to use, after merging any duplicates that were created at the same time."""
    winner, *losers = oldest_first(matches)
    for loser in losers:
        retire(loser, winner)
    return winner


def same_name(gists: list[Gist], name: str) -> list[Gist]:
    return [gist for gist in gists if (gist.note_name or "").casefold() == name.casefold()]


def find_copies(gists: list[Gist], name: str) -> list[Gist]:
    """The note's gist, followed by any duplicates that are not merged yet."""
    matches = same_name(gists, name)
    if matches:
        return oldest_first(matches)
    names = sorted(gist.note_name for gist in gists if gist.note_name)
    raise NoteError(f"there is no note {name!r}; the notes are: {', '.join(names) or '(none)'}")


def read_merged(matches: list[Gist]) -> Note:
    """The note as it will be once its duplicates are merged; writes nothing."""
    winner, *losers = matches
    copies = []
    # Duplicates merge into older ones, so reading the oldest last misses nothing that is merged meanwhile.
    for loser in reversed(losers):
        with suppress(MovedError):
            copies.append(read_note(loser))
    note = read_note(winner)
    for copy in reversed(copies):
        merge_change(copy)(note)
    return note


def create_note(name: str, change: Change) -> Gist:
    note = Note(title=name, updated=updated_line())
    change(note)
    return create_gist(NOTE_PREFIX + name, NOTE_FILE, note.render())


@dataclass(frozen=True)
class Edited:
    gist: Gist
    note: Note
    message: str


def try_change_note(name: str, change: Change, creates: bool) -> Edited:
    gists = load_gists()
    if creates and not same_name(gists, name):
        # Listing again shows whether another agent created the note at the same time.
        gists = load_gists(create_note(name, change))
    gist = settle(find_copies(gists, name))
    note, message = edit_note(gist, change)
    duplicates = same_name(gists, name)
    try:
        update_index([other for other in gists if other == gist or other not in duplicates], gist)
    except NoteError as error:
        raise NoteError(f"{name!r} is saved, but the index is not; `list` repairs it: {error}") from error
    return Edited(gist, note, message)


def change_note(name: str, change: Change, creates: bool = False) -> Edited:
    """Change a note, then bring the index up to date."""
    for _ in attempts():
        try:
            return try_change_note(name, change, creates)
        except MovedError:
            continue
    raise NoteError(f"{name!r} kept moving between gists, gave up after {MAX_ATTEMPTS} attempts")


def note_status(gist: Gist) -> str | None:
    """The note's status, or None when it is gone. One note that cannot be read must not stop the others."""
    try:
        return read_note(gist).status
    except MovedError:
        return None
    except UnreadableError as error:
        print(f"warning: {error}", file=sys.stderr)
        return UNREADABLE
    except NoteError:
        if fetch_gist(gist.id) is None:
            return None
        raise


@dataclass(frozen=True)
class IndexRow:
    name: str
    url: str
    status: str

    def __str__(self) -> str:
        label = MARKDOWN_SPECIAL.sub(r"\\\1", self.name)
        return f"- [{label}]({self.url}): {self.status}"


def index_rows(gists: list[Gist], old_text: str, changed: Gist | None) -> list[IndexRow]:
    """One row per note that exists. Only new notes and the changed one are read, or all of them for None."""
    matches = [INDEX_ROW_PATTERN.match(line) for line in old_text.splitlines()]
    old_statuses = {match.group(1): match.group(2) for match in matches if match}
    listed_ids = {gist.id for gist in gists}
    # GitHub's list may lag, so a note it leaves out loses its row only once its gist is gone.
    unlisted = [fetch_gist(gist_id) for gist_id in old_statuses if gist_id not in listed_ids]
    notes = [gist for gist in [*gists, *unlisted] if gist and gist.note_name]

    def row(gist: Gist) -> IndexRow | None:
        is_known = changed is not None and gist.id != changed.id
        status = (is_known and old_statuses.get(gist.id)) or note_status(gist)
        return IndexRow(gist.note_name, gist.url, status) if status else None

    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = [found for found in pool.map(row, notes) if found]
    return sorted(rows, key=lambda row: (row.status == "archived", row.name.casefold(), row.url))


def render_index(rows: list[IndexRow]) -> str:
    open_rows = [str(row) for row in rows if row.status != "archived"]
    archived_rows = [str(row) for row in rows if row.status == "archived"]
    lines = ["# TODO notes", "", updated_line(), "", *(open_rows or ["No open notes."])]
    if archived_rows:
        lines += ["", "## Archived", "", *archived_rows]
    return "\n".join(lines) + "\n"


def index_matches(gists: list[Gist]) -> list[Gist]:
    return [gist for gist in gists if gist.description == INDEX_DESCRIPTION]


def try_update_index(gists: list[Gist], changed: Gist | None) -> tuple[Gist, list[IndexRow]] | None:
    index = settle(index_matches(gists))
    with checkout(index) as copy:
        # Notes are read after the index was cloned, so an index that is accepted never holds an older count
        # than the one it replaces.
        rows = index_rows(gists, copy.text, changed)
        old_lines = [line for line in copy.text.splitlines() if not line.startswith("Updated ")]
        text = render_index(rows)
        new_lines = [line for line in text.splitlines() if not line.startswith("Updated ")]
        is_current = old_lines == new_lines or copy.push(text)
    return (index, rows) if is_current else None


def update_index(gists: list[Gist], changed: Gist | None) -> tuple[Gist, list[IndexRow]]:
    """Bring the index up to date, creating it when needed. None for changed re-reads every note."""
    known = [changed] if changed else []  # must survive listing again
    for _ in attempts():
        if not index_matches(gists):
            known.append(create_gist(INDEX_DESCRIPTION, INDEX_FILE, render_index([])))
            gists = load_gists(*known)
        if len(index_matches(gists)) > 1:
            changed = None  # a duplicate may hold newer counts, and a retry no longer sees it
        try:
            updated = try_update_index(gists, changed)
        except MovedError:
            updated = None
        if updated:
            return updated
        gists = load_gists(*known)
    raise NoteError(f"the index kept changing, gave up after {MAX_ATTEMPTS} attempts")


def run_change(args: argparse.Namespace) -> None:
    name = one_line(args.note)
    if args.command == "add":
        edited = change_note(name, add_change([one_line(item) for item in args.items]), creates=True)
    elif args.command == "archive":
        edited = change_note(name, archive)
    else:
        apply = {"done": mark_done, "undo": mark_open, "rm": remove_item}[args.command]
        edited = change_note(name, item_change(one_line(args.item), apply))
    print(f"{edited.gist.note_name}: {edited.message} ({edited.note.status})")
    print(edited.gist.url)


def run_show(args: argparse.Namespace) -> None:
    for _ in attempts():
        try:
            matches = find_copies(load_gists(), one_line(args.note))
            note = read_merged(matches)
        except MovedError:
            continue
        gist = matches[0]
        print(f"{gist.note_name} ({note.status})\n{gist.url}\n{note.updated}\n{numbered_body(note)}")
        return
    raise NoteError(f"{args.note!r} kept moving between gists")


def run_url(args: argparse.Namespace) -> None:
    gists = load_gists()
    if args.note is not None:
        gist = find_copies(gists, one_line(args.note))[0]
    elif matches := index_matches(gists):
        gist = oldest_first(matches)[0]
    else:
        gist, _ = update_index(gists, None)
    print(gist.url)


def run_list(_args: argparse.Namespace) -> None:
    index, rows = update_index(load_gists(), None)
    for row in rows:
        print(f"{row.name} ({row.status}) {row.url}")
    print(f"index: {index.url}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Keep simple TODO notes in secret GitHub gists, with one index gist that links them all.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    def add_command(name: str, summary: str, handler: Callable[[argparse.Namespace], None]):
        command = commands.add_parser(name, help=summary, description=summary)
        command.set_defaults(handler=handler)
        return command

    add = add_command(
        "add", "add items; creates the note, or reopens an archived one or a done item", run_change
    )
    add.add_argument("note")
    add.add_argument("items", nargs="+", metavar="item")

    summaries = {"done": "tick an item", "undo": "untick an item", "rm": "remove an item"}
    for name, summary in summaries.items():
        command = add_command(name, summary, run_change)
        command.add_argument("note")
        command.add_argument("item", help="an item number from `show`, or text that only one item contains")

    show = add_command("show", "print a note with its item numbers", run_show)
    show.add_argument("note")

    url = add_command("url", "print a note's URL, or the index URL without a name", run_url)
    url.add_argument("note", nargs="?")

    add_command("list", "print every note, and bring the index up to date", run_list)

    archive_command = add_command("archive", "mark the whole note done; its gist is kept", run_change)
    archive_command.add_argument("note")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.handler(args)
    except NoteError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
