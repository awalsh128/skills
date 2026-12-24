#!/usr/bin/env python3
"""Keep simple TODO notes in one secret GitHub gist, with a header per repo and one per note under it.

Needs git and a gh signed in with the gist scope. The gist is found by its description, so it can be reached
from any machine or worktree. Content is written with `git push`, which GitHub rejects when someone else wrote
first. The gist REST API has no such check and would silently overwrite them.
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
import unicodedata
import urllib.parse
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

# The per-note gists of older versions start with "todo-note", so neither description may.
DESCRIPTION = "TODO notes for all repos"
RETIRED_DESCRIPTION = "TODO notes merged into another gist"
TODO_FILE = "todo.md"
TITLE = "TODO notes"
NO_REPO = "General"
MOVED_PREFIX = "Moved to http"
ARCHIVE_DAYS = 7  # an archived note is removed once its archive date is this many days old
# Every agent writes to the one gist. One writer wins each round, so this must outlast a crowd, yet end before
# the two minutes after which an agent's shell gives up on a command.
MAX_ATTEMPTS = 16
MAX_DELAY_SECONDS = 5.0
COMMAND_TIMEOUT_SECONDS = 60
CREATED_CACHE_SECONDS = 60 * 60  # far longer than GitHub's gist list lags behind

GIST_ID_PATTERN = re.compile(r"[0-9a-f]+")
AGENT_PATTERN = re.compile(r"\w[\w.-]*")
UNNAMED_AGENT = "someone"

# A checkbox without text is no item: GitHub shows it as plain text too.
ITEM_PATTERN = re.compile(r"^(\s*[-*+] )\[([ xX])\] (\s*\S.*)$")
# Any list entry, with or without a checkbox: its indentation and its marker.
LIST_PATTERN = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])\s+\S")
HEADING_PATTERN = re.compile(r"^ {0,3}(#{1,6})[ \t]+(\S.*?)(?:[ \t]+#+)?[ \t]*$")
# The remark in both is what a person wrote behind the generated text.
UPDATED_PATTERN = re.compile(
    r"^(?P<updated>Updated \d{4}-\d\d-\d\d \d\d:\d\d \S+ by \w[\w.-]*)(?P<remark>.*)$"
)
# The archive date may be mistyped, but it is one word that starts with a digit. Other text is a person's.
STATUS_PATTERN = re.compile(
    r"^\*\*(?:archived(?: (?P<archived_on>\d[^\s*]*))?|\d+ open)\*\*"
    rf"(?: · {UPDATED_PATTERN.pattern.strip('^$')})?\s*$"
)
MARKDOWN_SPECIAL = re.compile(r"([\\\[\]*_`<>#&~$])")
MARKDOWN_ESCAPED = re.compile(r"\\([\\\[\]*_`<>#&~$])")
# A code span, a run of backticks that opens none, an escaped character, or the start of an HTML tag or
# comment. Only the last one is "<" alone. A link such as <https://example.test> is not HTML.
HTML_START = re.compile(r"(`+)(?!`).*?(?<!`)\1(?!`)|`+|\\.|<(?=[A-Za-z/!?])(?![A-Za-z][\w+.-]*:)")
# What stands before the marker (spaces, or the bullet of a list) and the marker.
FENCE_PATTERN = re.compile(r"^(\s*(?:(?:[-*+]|\d+[.)])\s+)?)(`{3,}(?!.*`)|~{3,})")

# Archived notes stand between these lines. They differ from the plain tags a person may write in a note.
DONE_START_PATTERN = re.compile(r"^<details><summary>Done \(\d+\)</summary>\s*$")
DONE_END = "</details><!-- Done -->"
DONE_END_PATTERN = re.compile(rf"^{re.escape(DONE_END)}\s*$")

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

EPILOG = f"""\
All notes are in one secret gist: a header per repo, and under it a header per note with its checklist.
Archived notes are collapsed under "Done" in their repo, with the UTC date on which they were archived.
Archived notes are removed after {ARCHIVE_DAYS} days, by the next command that writes. `add` and `undo` reopen
a note, which keeps it.

The repo is the current git repo's name, or "General" outside one; --repo names another. `add` uses only that
repo. The other commands also find a note that exists in just one other repo, unless --repo is given.

Names are matched ignoring case. <item> is an item number from `show`, or text: the whole item, or a part
that only one item contains. A whole number always means an item number. Text is safer than a number, because
numbers shift when another agent removes an item. Put `--` before text that starts with a dash.

`migrate` copies the notes of older versions, which had a gist each, into the one gist. The repo is the word
before the first ": " of the name, or "General". It can be run again: what was changed in the one gist stays.
It deletes old gists only with --delete-old, also those that only point to a gist they were merged into. Start
with --dry-run.

examples:
  todo_note.py add "Release 2" "Write the changelog" "Tag the build"
  todo_note.py show "Release 2"
  todo_note.py done "Release 2" changelog
  todo_note.py done --repo website "Release 2" changelog
"""


class NoteError(Exception):
    """A problem to show the user; the message is complete."""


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
    file_names: frozenset[str] = field(compare=False)  # as of the reading, so not part of the identity


@dataclass
class Item:
    text: str  # Markdown, as it stands in the gist
    is_done: bool = False
    bullet: str = "- "

    @property
    def plain(self) -> str:
        return unescape_html(self.text)

    def __str__(self) -> str:
        return f"{self.bullet}[{'x' if self.is_done else ' '}] {self.text}"


# A line that is no item was written by a person, and stays in place as a string. A fenced code block is one
# string with several lines, so nothing in it is taken for an item or a header.
Line = Item | str


@dataclass
class Note:
    title: str
    updated: str = ""
    is_archived: bool = False
    archived_on: str = ""  # as it stands in the gist, so a date that a person mistyped is kept
    body: list[Line] = field(default_factory=list)

    @property
    def items(self) -> list[Item]:
        return [entry for entry in self.body if isinstance(entry, Item)]

    @property
    def open_count(self) -> int:
        return sum(not item.is_done for item in self.items)

    @property
    def status(self) -> str:
        return f"archived {self.archived_on}".rstrip() if self.is_archived else f"{self.open_count} open"

    @property
    def archive_date(self) -> date | None:
        """The date the note was archived, or None if it is missing or unreadable."""
        try:
            return date.fromisoformat(self.archived_on)
        except ValueError:
            return None

    def archive(self, day: date) -> None:
        """Archive the note as of this day. A note that has an archive date keeps it."""
        self.is_archived = True
        if self.archive_date is None:
            self.archived_on = day.isoformat()

    def reopen(self) -> None:
        self.is_archived = False
        self.archived_on = ""

    def is_expired(self, today: date) -> bool:
        """Whether the note was archived long enough ago to remove it. It never is without a readable date."""
        archived = self.archive_date
        return self.is_archived and archived is not None and (today - archived).days >= ARCHIVE_DAYS

    def render(self) -> str:
        # The count is not in the header, because it would change the header's anchor.
        status = " · ".join(filter(None, [f"**{self.status}**", self.updated]))
        return join_blocks([f"### {escape(self.title)}", status, join_lines(self.body)])


@dataclass
class Section:
    """The notes of one repo."""

    repo: str
    intro: list[Line] = field(default_factory=list)  # hand-written lines that belong to no note
    notes: list[Note] = field(default_factory=list)

    def find(self, name: str) -> Note | None:
        return next((note for note in self.notes if is_same_name(note.title, name)), None)

    def render(self) -> str:
        notes = sorted(self.notes, key=lambda note: name_order(note.title))
        open_notes = [note.render() for note in notes if not note.is_archived]
        done = render_done([note for note in notes if note.is_archived])
        return join_blocks([f"## {escape(self.repo)}", join_lines(self.intro), *open_notes, done])


@dataclass
class Document:
    """The whole content of the gist."""

    title: str = TITLE
    updated: str = ""
    intro: list[Line] = field(default_factory=list)  # hand-written lines above the first repo
    sections: list[Section] = field(default_factory=list)

    def find(self, repo: str) -> Section | None:
        return next((section for section in self.sections if is_same_name(section.repo, repo)), None)

    def ensure_section(self, repo: str) -> Section:
        section = self.find(repo)
        if section is None:
            section = Section(repo)
            self.sections.append(section)
        return section

    @property
    def places(self) -> list["Place"]:
        """Every note, in the order in which they are rendered."""
        places = [Place(section.repo, note) for section in self.sections for note in section.notes]
        return sorted(
            places, key=lambda place: (name_order(place.repo), place.note.is_archived, name_order(place.name))
        )

    def render(self) -> str:
        sections = sorted(self.sections, key=lambda section: name_order(section.repo))
        blocks = [f"# {self.title}", self.updated, join_lines(self.intro)]
        return join_blocks([*blocks, *(section.render() for section in sections)]) + "\n"


@dataclass(frozen=True)
class Place:
    """A note and the repo it is under."""

    repo: str
    note: Note

    @property
    def name(self) -> str:
        return self.note.title

    def __str__(self) -> str:
        return f"{self.repo} / {self.name}"


@dataclass(frozen=True)
class Heading:
    level: int
    text: str


def render_done(notes: list[Note]) -> str:
    """The archived notes of one repo. All that happens to archived notes is decided here."""
    if not notes:
        return ""
    start = f"<details><summary>Done ({len(notes)})</summary>"
    return join_blocks([start, *(note.render() for note in notes), DONE_END])


def join_blocks(blocks: Sequence[str]) -> str:
    return "\n\n".join(block for block in blocks if block)


def join_lines(lines: list[Line]) -> str:
    return "\n".join(map(str, trimmed(lines)))


def is_same_name(name: str, other: str) -> bool:
    return name.casefold() == other.casefold()


def name_order(name: str) -> tuple[str, str]:
    return name.casefold(), name


def escape(name: str) -> str:
    return MARKDOWN_SPECIAL.sub(r"\\\1", name)


def escape_html(text: str) -> str:
    """Item text that cannot open or close an HTML element. Its other Markdown keeps working."""
    return HTML_START.sub(lambda match: r"\<" if match[0] == "<" else match[0], text)


def unescape_html(text: str) -> str:
    """The form in which item texts are compared, so both the typed and the written form match."""
    return text.replace(r"\<", "<")


# Changes a note in place and returns what to tell the user. It may run again on newer content.
Change = Callable[[Note], str]


# The key of an item, after those of the headings and list entries it is under.
ItemPath = tuple[tuple[bool, str], ...]


@dataclass(frozen=True)
class Target:
    """An item by its text and place, so a replay cannot hit another item after the numbers shift."""

    path: ItemPath
    occurrence: int  # among items with the same path, which only hand edits create

    @property
    def text(self) -> str:
        return self.path[-1][1]

    def find(self, note: Note) -> Item | None:
        same = [item for item, path in item_paths(parse_blocks(note.body)) if path == self.path]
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


def run(
    command: list[str], stdin: str | None = None, environment: Mapping[str, str] = GIT_ENVIRONMENT
) -> subprocess.CompletedProcess[str]:
    # Inherited GIT_ variables can hold config too, or point at the repo of a hook that runs this.
    inherited = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    try:
        return subprocess.run(
            command,
            input=stdin,
            env=inherited | environment,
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
        file_names=frozenset(data["files"]),
    )


@functools.cache
def current_login() -> str:
    """The signed-in account, which cannot change while a command runs."""
    return gh_api("user")["login"]


def is_own(gist: Gist) -> bool:
    """A secret gist of another account can be fetched by id, but must never be merged, written or listed."""
    return gist.owner == current_login()


def fetch_any_gist(gist_id: str) -> Gist | None:
    """The gist of whatever account, or None when it does not exist."""
    try:
        return parse_gist(gh_api(f"gists/{gist_id}"))
    except NoteError as error:
        if "HTTP 404" in str(error):
            return None
        raise


def fetch_gist(gist_id: str) -> Gist | None:
    """The gist, or None when it was deleted or belongs to another account."""
    gist = fetch_any_gist(gist_id)
    return gist if gist and is_own(gist) else None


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


def list_gists(*known: Gist) -> list[Gist]:
    """All gists, with the known and recently created ones that GitHub's list may still leave out.

    A failure raises, so it is never mistaken for a missing gist.
    """
    pages = gh_api("gists?per_page=100", "--paginate", "--slurp")
    listed = [parse_gist(data) for page in pages for data in page]
    gists = {gist.id: gist for gist in [*known, *listed]}
    unlisted = [fetch_gist(gist_id) for gist_id in recently_created_ids() if gist_id not in gists]
    return [gist for gist in [*gists.values(), *unlisted] if gist]


def load_gists(*known: Gist) -> list[Gist]:
    """The gist that holds all notes, followed by any duplicates of it that are not merged yet."""
    gists = list_gists(*known)
    return oldest_first([gist for gist in gists if gist.description == DESCRIPTION and is_own(gist)])


def create_gist() -> Gist:
    text = Document(updated=updated_line()).render()
    body = {"description": DESCRIPTION, "public": False, "files": {TODO_FILE: {"content": text}}}
    gist = parse_gist(gh_api("gists", "--method", "POST", body=body))
    remember_created(gist)
    return gist


def load_or_create_gists() -> list[Gist]:
    # Listing again shows whether another agent created the gist at the same time.
    return load_gists() or load_gists(create_gist())


@contextmanager
def checkout_any(gist: Gist, file_name: str = TODO_FILE) -> Iterator[Checkout]:
    """A clone of the gist, even if it only points to another one."""
    with tempfile.TemporaryDirectory(prefix="todo-note-") as directory:
        root = Path(directory)
        git(root, "clone", "--quiet", "--depth", "1", gist.git_url, ".")
        file = root / file_name
        if not file.is_file():
            raise NoteError(f"{gist.url} has no file {file.name}")
        text = file.read_text(encoding="utf-8", errors="replace")
        yield Checkout(root, file, text)


@contextmanager
def checkout(gist: Gist) -> Iterator[Checkout]:
    with checkout_any(gist) as copy:
        if copy.text.startswith(MOVED_PREFIX):
            raise MovedError(gist)
        yield copy


def agent_name() -> str:
    """Who is writing. A user name that is not one plain word could be a path, so it is not shown."""
    if os.environ.get("CLAUDECODE"):
        return "claude"
    user = getpass.getuser()  # comes from the environment, so it can hold anything
    return user if AGENT_PATTERN.fullmatch(user) else UNNAMED_AGENT


def utc_now() -> datetime:
    """The only clock for what is written to the gist."""
    return datetime.now(timezone.utc)


def updated_line() -> str:
    """When and by whom, and nothing else: anyone with the link reads it, so no directory or path."""
    moment = utc_now().astimezone()
    zone = moment.strftime("%Z").replace(" ", "_")  # Windows has names of several words
    return f"Updated {moment.strftime('%Y-%m-%d %H:%M')} {zone} by {agent_name()}"


def parse_line(line: str) -> Item | str:
    match = ITEM_PATTERN.match(line)
    if not match:
        return line
    bullet, mark, text = match.groups()
    return Item(text.strip(), mark != " ", bullet)


def parse_heading(line: str) -> Heading | None:
    match = HEADING_PATTERN.match(line)
    if not match:
        return None
    marks, text = match.groups()
    return Heading(len(marks), " ".join(MARKDOWN_ESCAPED.sub(r"\1", text).split()))


def is_done_edge(line: str) -> bool:
    """Whether the line starts or ends the Done list of a repo."""
    return bool(DONE_START_PATTERN.match(line) or DONE_END_PATTERN.match(line))


def is_note_or_repo(heading: Heading | None) -> bool:
    return heading is not None and heading.level in (2, 3)


def is_structure(line: str) -> bool:
    """Whether the line is an item or ends the note it stands in."""
    return is_done_edge(line) or bool(ITEM_PATTERN.match(line)) or is_note_or_repo(parse_heading(line))


def is_generated_edge(lines: list[str], index: int) -> bool:
    """Whether the script wrote this line around a note: an edge of a Done list, or a header with a status."""
    line = lines[index]
    if is_done_edge(line):
        return True
    heading = parse_heading(line)
    if heading is None or heading.level != 3:
        return False
    following = next((other for other in lines[index + 1 :] if other.strip()), "")
    return bool(STATUS_PATTERN.match(following))


def is_fence_end(line: str, marker: str) -> bool:
    return line.strip().startswith(marker) and not line.strip().strip(marker[0])


def fence_length(lines: list[str], start: int, marker: str) -> int | None:
    """How many lines the code block has, or None when nothing closes it before the next note."""
    for index in range(start + 1, len(lines)):
        if is_fence_end(lines[index], marker):
            return index + 1 - start
        if is_generated_edge(lines, index):
            return None
    return None


def split_remark(line: str, is_intro: bool) -> list[str]:
    """The line, and as a second one what a person wrote behind it if it is generated, since it is replaced.

    The "Updated" line of the gist is generated only above the first repo.
    """
    match = STATUS_PATTERN.match(line) or (UPDATED_PATTERN.match(line) if is_intro else None)
    remark = (match and match["remark"] or "").lstrip(" ,;.·").rstrip()
    return [line[: match.start("remark")], remark] if remark else [line]


def split_entries(text: str) -> Iterator[str]:
    """The lines of the text, with each fenced code block as one entry and each remark as its own.

    A block that is never closed ends before the next item or header and gets its closing line, because GitHub
    would show all that follows as code.
    """
    lines = text.splitlines()
    index = 0
    is_intro = True
    while index < len(lines):
        # The remark is read in the next round, because it can be a header or open a code block itself.
        lines[index : index + 1] = split_remark(lines[index], is_intro)
        is_intro = is_intro and not is_note_or_repo(parse_heading(lines[index]))
        fence = FENCE_PATTERN.match(lines[index])
        if not fence:
            yield lines[index]
            index += 1
            continue
        before, marker = fence.groups()
        length = fence_length(lines, index, marker)
        closing = []
        if length is None:
            rest = itertools.takewhile(lambda line: not is_structure(line), lines[index + 1 :])
            length = len(trimmed([lines[index], *rest]))
            closing = [" " * len(before) + marker]
        yield "\n".join([*lines[index : index + length], *closing])
        index += length


def trimmed(lines: list[Line]) -> list[Line]:
    """The lines without the blank ones at the start and end."""
    filled = [index for index, line in enumerate(lines) if str(line).strip()]
    return lines[filled[0] : filled[-1] + 1] if filled else []


def take_generated(lines: list[Line], pattern: re.Pattern[str]) -> tuple[list[re.Match[str]], list[Line]]:
    """The matches of the lines that match, and the other lines.

    A person may have typed above a generated line, so it can stand anywhere. One left behind would go stale.
    """
    matches = [pattern.match(line) if isinstance(line, str) else None for line in lines]
    others = [line for line, match in zip(lines, matches, strict=True) if not match]
    return [match for match in matches if match], trimmed(others)


def first_group(matches: list[re.Match[str]], name: str) -> str:
    """The first text that the named group has in any of the matches."""
    return next((match[name] for match in matches if match[name]), "")


def finish_note(note: Note) -> None:
    """Take the status lines out of the body. The count is always worked out again."""
    matches, note.body = take_generated(note.body, STATUS_PATTERN)
    note.updated = first_group(matches, "updated")
    # A person may have moved the note out of the Done list, which reopens it.
    note.archived_on = first_group(matches, "archived_on") if note.is_archived else ""


def finish_section(section: Section) -> None:
    """Read each note's status line, and merge notes that a person gave the same name."""
    section.intro = trimmed(section.intro)
    parsed, section.notes = section.notes, []
    for note in parsed:
        finish_note(note)
        place_note(section, note)


def finish_document(document: Document) -> None:
    """Take the title and the "Updated" line out of the lines above the first repo."""
    matches, intro = take_generated(document.intro, UPDATED_PATTERN)
    document.updated = first_group(matches, "updated")
    title_at = next((index for index, line in enumerate(intro) if str(line).startswith("# ")), None)
    # Below other text, only the title that the script writes is surely the title.
    if title_at is not None and (title_at == 0 or str(intro[title_at]).strip() == f"# {TITLE}"):
        document.title = str(intro.pop(title_at)).removeprefix("# ").strip()
    document.intro = trimmed(intro)
    for section in document.sections:
        finish_section(section)


def parse_document(text: str) -> Document:
    """Read the gist, including what a person changed by hand. Every line ends up somewhere."""
    document = Document()
    section = None
    is_done = False
    lines = document.intro  # where the current line belongs
    for line in split_entries(text):
        heading = parse_heading(line)
        if is_done_edge(line):
            is_done = bool(DONE_START_PATTERN.match(line))
            lines = section.intro if section else document.intro
        elif heading and heading.level == 2:
            section = document.ensure_section(heading.text)
            is_done = False
            lines = section.intro
        elif heading and heading.level == 3:
            section = section or document.ensure_section(NO_REPO)
            note = Note(heading.text, is_archived=is_done)
            section.notes.append(note)
            lines = note.body
        else:
            lines.append(parse_line(line))
    finish_document(document)
    return document


def slug(text: str) -> str:
    """The anchor that GitHub gives a heading, before it numbers repeated ones."""
    kept = [char for char in text.lower() if char in "- " or is_word_character(char)]
    return "".join(kept).replace(" ", "-")


def is_word_character(char: str) -> bool:
    category = unicodedata.category(char)
    return category[0] in "LM" or category in ("Nd", "Pc")


def anchored_headings(text: str) -> Iterator[tuple[Heading, str]]:
    """Each heading with its anchor. GitHub adds -1, -2 and so on to an anchor that is taken."""
    repeats: dict[str, int] = {}
    for heading in filter(None, map(parse_heading, split_entries(text))):
        base = anchor = slug(heading.text)
        while anchor in repeats:
            repeats[base] += 1
            anchor = f"{base}-{repeats[base]}"
        repeats[anchor] = 0
        yield heading, anchor


def note_urls(gist: Gist, document: Document) -> list[str]:
    """A link to the header of each note, in the order of `document.places`."""
    headings = anchored_headings(document.render())
    # Only notes have third-level headers, because the parser starts a note at each one.
    anchors = [anchor for heading, anchor in headings if heading.level == 3]
    return [f"{gist.url}#{urllib.parse.quote(anchor)}" for anchor in anchors]


def note_url(gist: Gist, document: Document, place: Place) -> str:
    urls = zip(document.places, note_urls(gist, document), strict=True)
    return next(url for other, url in urls if other.note is place.note)


@dataclass(frozen=True)
class Edited:
    gist: Gist
    document: Document
    result: Any  # what the document change returned


# Changes the document in place. It may run again on newer content.
DocumentChange = Callable[[Document], Any]


def try_edit(gist: Gist, change: DocumentChange) -> Edited | None:
    """Apply the change to the newest content, or return None when someone else wrote first."""
    with checkout(gist) as copy:
        document = parse_document(copy.text)
        edited = Edited(gist, document, change(document))
        if document.render() == copy.text:
            return edited
        document.updated = updated_line()
        return edited if copy.push(document.render()) else None


def edit_gist(gist: Gist, change: DocumentChange) -> Edited:
    for _ in attempts():
        edited = try_edit(gist, change)
        if edited:
            return edited
    raise NoteError(f"{gist.url} kept changing, gave up after {MAX_ATTEMPTS} attempts; nothing was written")


def end_of_items(lines: list[Line]) -> int:
    """The index after the last item and the indented lines that belong to it."""
    positions = [index for index, line in enumerate(lines) if isinstance(line, Item)]
    if not positions:
        return len(lines)
    end = positions[-1] + 1
    for index in range(end, len(lines)):
        line = str(lines[index])
        if line.strip() and not line[0].isspace():
            break
        if line.strip():
            end = index + 1
    return end


def add_item(note: Note, item: Item) -> None:
    """Add after the last item, or reopen the item that already has this text."""
    same = [known for known in note.items if known.plain == item.plain]
    if not same:
        note.body.insert(end_of_items(note.body), item)
    elif not item.is_done and all(known.is_done for known in same):
        same[0].is_done = False


def add_change(texts: Sequence[str]) -> Change:
    def change(note: Note) -> str:
        for text in texts:
            add_item(note, Item(escape_html(text)))
        note.reopen()
        return "added " + ", ".join(texts)

    return change


LIST_LEVEL = 7  # below every heading


@dataclass(eq=False)
class Block:
    """A heading or list entry, the text below it, and the blocks that are part of it.

    The outermost block has no head.
    """

    head: Line | None = None
    tail: list[Line] = field(default_factory=list)
    children: list["Block"] = field(default_factory=list)

    @property
    def key(self) -> tuple[bool, str]:
        is_item = isinstance(self.head, Item)
        return is_item, self.head.plain if is_item else (self.head or "").strip()

    @property
    def lines(self) -> list[Line]:
        own = self.tail if self.head is None else [self.head, *self.tail]
        return [*own, *(line for child in self.children for line in child.lines)]

    @property
    def aligned_tail(self) -> list[Line]:
        """The text as if the block was not indented, to compare it with a block indented otherwise."""
        return [shift_text(line, -self.indent) for line in self.tail]

    @functools.cached_property
    def level(self) -> int:
        """The level of the heading, 0 for the outermost block, or LIST_LEVEL."""
        if self.head is None:
            return 0
        heading = parse_heading(str(self.head))
        return heading.level if heading else LIST_LEVEL

    @property
    def indent(self) -> int:
        return indent_width(str(self.head)) if self.level == LIST_LEVEL else 0

    @property
    def text_indent(self) -> int:
        """How far a list entry must be indented to be part of this one."""
        return self.indent + len(LIST_PATTERN.match(str(self.head)).group(2)) + 1

    def can_hold(self, other: "Block") -> bool:
        """Whether the other block is part of this one when it comes after it."""
        if self.level == other.level == LIST_LEVEL:
            return other.indent >= self.text_indent
        return self.level < other.level

    @property
    def part_counts(self) -> Counter[tuple[bool, str]]:
        return Counter(child.key for child in self.children)

    def is_reopened_by(self, other: "Block") -> bool:
        return isinstance(self.head, Item) and self.head.is_done and not other.head.is_done

    def shift(self, columns: int) -> None:
        """Indent the block and all its parts by more columns, or fewer if negative."""
        if isinstance(self.head, Item):
            self.head.bullet = shift_text(self.head.bullet, columns)
        else:
            self.head = shift_text(self.head, columns)
        self.tail = [shift_text(line, columns) for line in self.tail]
        for child in self.children:
            child.shift(columns)


def indent_width(line: str) -> int:
    expanded = line.expandtabs(4)
    return len(expanded) - len(expanded.lstrip())


def shift_text(text: str, columns: int) -> str:
    if not columns:
        return text
    lines = [
        " " * (indent_width(line) + columns) + line.lstrip() if line.strip() else line
        for line in text.split("\n")
    ]
    return "\n".join(lines)


def parse_blocks(lines: list[Line]) -> Block:
    """The outermost block, with every heading and list entry under the one it is part of."""
    path = [Block()]
    for line in lines:
        if not (isinstance(line, Item) or parse_heading(line) or LIST_PATTERN.match(line)):
            path[-1].tail.append(line)
            continue
        block = Block(line)
        while not path[-1].can_hold(block):
            path.pop()
        path[-1].children.append(block)
        path.append(block)
    return path[0]


def item_paths(block: Block, parents: ItemPath = ()) -> Iterator[tuple[Item, ItemPath]]:
    """Each item in the block with its path, in order."""
    for child in block.children:
        path = (*parents, child.key)
        if isinstance(child.head, Item):
            yield child.head, path
        yield from item_paths(child, path)


def contains(lines: list[Line], others: list[Line]) -> bool:
    """Whether the other lines, apart from blank ones around them, stand together in these."""
    wanted = trimmed(others)
    return any(lines[start : start + len(wanted)] == wanted for start in range(len(lines) + 1))


def merge_tail(tail: list[Line], other: list[Line]) -> list[Line]:
    """Add the other lines as a whole, because one line alone may repeat without meaning the same."""
    known, added = trimmed(tail), trimmed(other)
    if not known:
        return other
    # When a merge is retried, the other text may have grown since; only its new end is missing then.
    sizes = range(min(len(known), len(added)), 0, -1)
    overlap = next((size for size in sizes if known[-size:] == added[:size]), 0)
    separator = [] if overlap else [""]
    return [*known, *separator, *added[overlap:], ""]


def covers(block: Block, other: Block) -> bool:
    """Whether the block has all that the other one says."""
    return (
        block.key == other.key
        and not block.is_reopened_by(other)
        and contains(block.aligned_tail, other.aligned_tail)
        and other.part_counts <= block.part_counts
        and all(any(covers(child, wanted) for child in block.children) for wanted in other.children)
    )


def match_blocks(blocks: list[Block], others: list[Block]) -> list[Block | None]:
    """For each of the others the block to merge it into, or None if it is new.

    Equal blocks in one place are matched one to one, closest first, so repeats are neither lost nor added.
    """
    found: dict[Block, Block] = {}
    is_match_rules = (
        lambda block, other: covers(block, other) and covers(other, block),
        covers,
        lambda block, other: block.key == other.key,
    )
    # The longest one chooses first, because a short one is covered by more blocks.
    longest_first = sorted(others, key=lambda other: -len(list(filter(str.strip, map(str, other.lines)))))
    for is_match, other in itertools.product(is_match_rules, longest_first):
        if other in found:
            continue
        free = [block for block in blocks if block not in found.values() and is_match(block, other)]
        block = max(free, key=lambda block: (block.part_counts & other.part_counts).total(), default=None)
        if block:
            found[other] = block
    return [found.get(other) for other in others]


def insert_block(parent: Block, block: Block) -> None:
    """Add the block as the last of its kind, indented so that it is read back in this place."""
    siblings = parent.children
    index = next((index for index, other in enumerate(siblings) if other.level < block.level), len(siblings))
    if block.level == LIST_LEVEL:
        if index and siblings[index - 1].can_hold(block):
            block.shift(siblings[index - 1].indent - block.indent)
        elif not parent.can_hold(block):
            block.shift(parent.text_indent - block.indent)
    siblings.insert(index, block)


def merge_block(block: Block, other: Block) -> None:
    """Bring in what the block lacks. An open item stays open."""
    if block.is_reopened_by(other):
        block.head.is_done = False
    if not contains(block.aligned_tail, other.aligned_tail):
        added = [shift_text(line, block.indent - other.indent) for line in other.tail]
        block.tail = merge_tail(block.tail, added)
    matches = match_blocks(block.children, other.children)
    for child, known in zip(other.children, matches, strict=True):
        if known:
            merge_block(known, child)
        else:
            insert_block(block, child)


def merge_lines(lines: list[Line], others: list[Line]) -> list[Line]:
    """Bring in what the lines lack, by its text and the headings and list entries it is under.

    Merging the same lines again changes nothing.
    """
    merged = parse_blocks(lines)
    merge_block(merged, parse_blocks(others))
    return trimmed(merged.lines)


def later_archived_on(note: Note, other: Note) -> str:
    """The later archive date of two archived notes. One without a readable date counts as the later."""
    undated = [each.archived_on for each in (note, other) if each.archive_date is None]
    if undated:
        return max(undated)
    return max(note, other, key=lambda each: each.archive_date).archived_on


def merge_note(note: Note, other: Note) -> None:
    note.body = merge_lines(note.body, other.body)
    if note.is_archived and other.is_archived:
        note.archived_on = later_archived_on(note, other)
    else:
        note.reopen()
    note.updated = note.updated or other.updated


def place_note(section: Section, note: Note) -> None:
    known = section.find(note.title)
    if known:
        merge_note(known, note)
    else:
        section.notes.append(note)


def merge_document(document: Document, other: Document) -> None:
    intro = other.intro
    if document.title == TITLE:
        document.title = other.title
    elif other.title not in (TITLE, document.title):
        intro = [f"# {other.title}", *intro]
    document.intro = merge_lines(document.intro, intro)
    for other_section in other.sections:
        section = document.ensure_section(other_section.repo)
        section.intro = merge_lines(section.intro, other_section.intro)
        for note in other_section.notes:
            place_note(section, note)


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
        wanted = unescape_html(query).casefold()
        matches = [item for item in items if item.plain.casefold() == wanted]
        matches = matches or [item for item in items if wanted in item.plain.casefold()]
        if len(matches) != 1:
            problem = "several items match" if matches else "no item matches"
            raise NoteError(f"{problem} {query!r}; the items are:\n{numbered_body(note)}")
        item = matches[0]
    paths = list(item_paths(parse_blocks(note.body)))
    item_path = next(path for other, path in paths if other is item)
    same = [other for other, path in paths if path == item_path]
    return Target(item_path, next(index for index, other in enumerate(same) if other is item))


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
    return f"done {item.plain}"


def mark_open(note: Note, item: Item) -> str:
    item.is_done = False
    note.reopen()
    return f"reopened {item.plain}"


def end_of_parts(lines: list[Line], start: int) -> int:
    """The index after the item at the start and the lines that are indented deeper than it."""
    indent = indent_width(str(lines[start]))
    end = start + 1
    for index in range(end, len(lines)):
        line = str(lines[index])
        if not line.strip():
            continue
        if parse_heading(line) or indent_width(line) <= indent:
            break
        end = index + 1
    return end


def nested_items(parts: list[Line], indent: int) -> list[Line]:
    """The items among the parts of an item, with their own text, moved out to the indentation of that item.

    Left as they are, they would become part of the item above.
    """
    kept: list[Line] = []
    outer = None  # the indentation of the outermost item that the current line can be part of
    for part in parts:
        part_indent = indent_width(str(part))
        if str(part).strip() and (outer is None or part_indent <= outer):
            outer = part_indent if isinstance(part, Item) else None
        if outer is None:
            continue
        if isinstance(part, Item):
            part.bullet = shift_text(part.bullet, indent - outer)
            kept.append(part)
        else:
            kept.append(shift_text(part, indent - outer))
    return kept


def remove_item(note: Note, item: Item) -> str:
    """Remove the item and the text below it, but not the items nested in it."""
    start = next(index for index, entry in enumerate(note.body) if entry is item)
    end = end_of_parts(note.body, start)
    note.body[start:end] = nested_items(note.body[start + 1 : end], indent_width(str(item)))
    return f"removed {item.plain}"


def archive(note: Note) -> str:
    note.archive(utc_now().date())
    return "archived"


def prune_section(section: Section, today: date) -> None:
    """Remove the expired notes, and give an archived note without a date today's."""
    section.notes = [note for note in section.notes if not note.is_expired(today)]
    for note in section.notes:
        if note.is_archived and not note.archived_on:
            note.archive(today)


def prune(document: Document, today: date) -> None:
    """Prune every repo, and remove a repo that has nothing left after it."""
    already_empty = [section.repo for section in document.sections if not section.notes]
    for section in document.sections:
        prune_section(section, today)
    document.sections = [
        section
        for section in document.sections
        if section.notes or section.intro or section.repo in already_empty
    ]


def then_prune(change: DocumentChange) -> DocumentChange:
    """The change, followed by pruning, so a note that the change reopens is kept."""

    def change_and_prune(document: Document) -> Any:
        result = change(document)
        prune(document, utc_now().date())
        return result

    return change_and_prune


def oldest_first(gists: list[Gist]) -> list[Gist]:
    """Every agent must settle on the same gist, so the id breaks a tie."""
    return sorted(gists, key=lambda gist: (gist.created_at, gist.id))


def current_merge(copy: Checkout) -> DocumentChange:
    """Merge the duplicate that was cloned, unless someone wrote to it since.

    The check runs after the winner was cloned. If another agent merged the duplicate and then changed the
    winner, this copy is old and would reopen or re-add what that change finished.
    """

    def change(document: Document) -> None:
        if not copy.is_current():
            raise StaleError
        merge_document(document, parse_document(copy.text))

    return change


def merge_and_point(loser: Gist, winner: Gist) -> bool:
    """Merge a duplicate into the winner and leave a pointer in it, or return False if it changed meanwhile.

    One clone spans the merge and the pointer, so the pointer is refused when an item arrives in between. A
    writer that comes later is refused in turn, finds the pointer and looks the gist up again.
    """
    with checkout(loser) as copy:
        edit_gist(winner, current_merge(copy))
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
    try:
        gh_api(f"gists/{loser.id}", "--method", "PATCH", body={"description": RETIRED_DESCRIPTION})
    except NoteError as error:
        # Another agent is renaming it too, or deleted it. The next lookup tries again if needed.
        if "HTTP 409" not in str(error) and "HTTP 404" not in str(error):
            raise


def settle(gists: list[Gist]) -> Gist:
    """The one gist to use, after merging any duplicates that were created at the same time."""
    if not gists:
        raise NoteError("there is no note yet; `add` creates the first one")
    winner, *losers = gists
    for loser in losers:
        retire(loser, winner)
    return winner


def edit(change: DocumentChange, creates: bool = False, prunes: bool = True) -> Edited:
    """Change the one gist, wherever it is by now, and prune it unless told not to.

    Merging duplicates does not prune, because the change or another duplicate may still reopen a note.
    """
    for _ in attempts():
        with suppress(MovedError):
            gist = settle(load_or_create_gists() if creates else load_gists())
            return edit_gist(gist, then_prune(change) if prunes else change)
    raise NoteError(f"the notes kept moving between gists, gave up after {MAX_ATTEMPTS} attempts")


def read_gist(gist: Gist) -> Document:
    with checkout(gist) as copy:
        return parse_document(copy.text)


def read_merged(gists: list[Gist]) -> Document:
    """The content as it will be once the duplicates are merged; writes nothing."""
    winner, *losers = gists
    copies = []
    # Duplicates merge into older ones, so reading the oldest last misses nothing that is merged meanwhile.
    for loser in reversed(losers):
        with suppress(MovedError):
            copies.append(read_gist(loser))
    document = read_gist(winner)
    for copy in reversed(copies):
        merge_document(document, copy)
    return document


def read() -> tuple[Gist, Document]:
    for _ in attempts():
        gists = load_gists()
        if not gists:
            raise NoteError("there is no note yet; `add` creates the first one")
        with suppress(MovedError):
            return gists[0], read_merged(gists)
    raise NoteError(f"the notes kept moving between gists, gave up after {MAX_ATTEMPTS} attempts")


def run_git_here(*args: str) -> subprocess.CompletedProcess[str]:
    """Read the user's repo with their own config, whose safe.directory may be what lets git read it."""
    return run(["git", *args], environment={"LC_ALL": "C"})  # untranslated, because errors are compared


def current_repo() -> str:
    """The name of the git repo that this runs in, which is the same in all its worktrees."""
    origin = run_git_here("config", "--get", "remote.origin.url").stdout.strip()
    # A remote can be a URL, a path or host:path, and all end in the repo's name.
    name = Path(origin.replace(":", "/")).name.removesuffix(".git")
    if name:
        return name
    common = run_git_here("rev-parse", "--path-format=absolute", "--git-common-dir")
    if common.returncode != 0:
        # Without "(or any", a repo was found but is broken.
        if "not a git repository (or any" in common.stderr:
            return NO_REPO
        raise NoteError(f"cannot tell the current repo, pass --repo to name it: {common.stderr.strip()}")
    git_folder = Path(common.stdout.rstrip("\n"))
    # A worktree's own folder is named after its branch, so the main checkout names the repo.
    folder = git_folder.parent if git_folder.name == ".git" else top_level() or git_folder
    return " ".join(folder.name.removesuffix(".git").split()) or NO_REPO


def top_level() -> Path | None:
    """The folder of the current checkout, or None in a bare repo."""
    result = run_git_here("rev-parse", "--show-toplevel")
    return Path(result.stdout.rstrip("\n")) if result.returncode == 0 else None


@dataclass(frozen=True)
class NoteQuery:
    """The note a command is about."""

    name: str
    repo: str
    is_only_repo: bool  # whether to leave out notes with this name in other repos


def parse_query(args: argparse.Namespace) -> NoteQuery:
    name = one_line(args.note)
    if args.repo is None:
        return NoteQuery(name, current_repo(), is_only_repo=False)
    return NoteQuery(name, one_line(args.repo), is_only_repo=True)


def find_note(document: Document, query: NoteQuery) -> Place:
    places = document.places
    matches = [place for place in places if is_same_name(place.name, query.name)]
    in_repo = [place for place in matches if is_same_name(place.repo, query.repo)]
    if in_repo:
        return in_repo[0]
    if not matches or query.is_only_repo:
        where = f" in {query.repo}" if query.is_only_repo else ""
        names = ", ".join(f"{place.name} ({place.repo})" for place in places)
        raise NoteError(f"there is no note {query.name!r}{where}; the notes are: {names or '(none)'}")
    if len(matches) > 1:
        repos = ", ".join(place.repo for place in matches)
        raise NoteError(f"several repos have a note {query.name!r}: {repos}; pass --repo to pick one")
    return matches[0]


def ensure_note(document: Document, query: NoteQuery) -> Place:
    section = document.ensure_section(query.repo)
    if section.find(query.name) is None:
        section.notes.append(Note(query.name))
    return find_note(document, query)


@dataclass(frozen=True)
class NoteResult:
    place: Place
    message: str


def note_change(query: NoteQuery, change: Change, creates: bool) -> DocumentChange:
    """A change to one note, which is looked up in other repos on the first run only."""

    def change_document(document: Document) -> NoteResult:
        nonlocal query
        place = ensure_note(document, query) if creates else find_note(document, query)
        query = NoteQuery(place.name, place.repo, is_only_repo=True)
        before = place.note.render()
        message = change(place.note)
        if place.note.render() != before:
            place.note.updated = updated_line()
        return NoteResult(place, message)

    return change_document


def requested_change(args: argparse.Namespace) -> Change:
    if args.command == "add":
        return add_change([one_line(item) for item in args.items])
    if args.command == "archive":
        return archive
    apply = {"done": mark_done, "undo": mark_open, "rm": remove_item}[args.command]
    return item_change(one_line(args.item), apply)


def run_change(args: argparse.Namespace) -> None:
    creates = args.command == "add"
    edited = edit(note_change(parse_query(args), requested_change(args), creates), creates)
    place = edited.result.place
    print(f"{place}: {edited.result.message} ({place.note.status})")
    if not any(other.note is place.note for other in edited.document.places):
        print(f"the note was archived {ARCHIVE_DAYS} or more days ago, so it is now removed")
        print(edited.gist.url)
        return
    print(note_url(edited.gist, edited.document, place))


def run_show(args: argparse.Namespace) -> None:
    query = parse_query(args)
    gist, document = read()
    place = find_note(document, query)
    print(f"{place} ({place.note.status})\n{note_url(gist, document, place)}")
    print(f"{place.note.updated}\n{numbered_body(place.note)}")


def run_url(args: argparse.Namespace) -> None:
    if args.note is None:
        print(load_or_create_gists()[0].url)
        return
    query = parse_query(args)
    gist, document = read()
    print(note_url(gist, document, find_note(document, query)))


def run_list(_args: argparse.Namespace) -> None:
    edited = edit(lambda document: None, creates=True)  # writes only after edits by hand or to prune
    urls = note_urls(edited.gist, edited.document)
    for place, url in zip(edited.document.places, urls, strict=True):
        print(f"{place} ({place.note.status}) {url}")
    print(f"gist: {edited.gist.url}")


# ---- Migration from the per-note gists of older versions. To be removed one day. ----

OLD_NOTE_PREFIX = "todo-note: "
OLD_INDEX_DESCRIPTION = "todo-note index"
OLD_INDEX_FILE = "todo-index.md"
OLD_RETIRED_PREFIX = "todo-note merged: "
OLD_ARCHIVED_LINE = "**Archived:** the whole note is done."
OLD_POINTER_PATTERN = re.compile(rf"{MOVED_PREFIX}s?://[\w.:/-]+/(?P<target_id>[0-9a-f]+)\s*")
OLD_READERS = 8  # clones at the same time


@dataclass(frozen=True)
class OldGists:
    notes: list[Gist]
    indexes: list[Gist]
    pointers: list[Gist]  # merged copies of notes that only point to another gist
    index_pointers: list[Gist]  # the same for merged copies of the index, which point to no note


@dataclass(frozen=True)
class OldNote:
    gist: Gist
    note: Note


@dataclass(frozen=True)
class SkippedGist:
    gist: Gist
    reason: str

    def __str__(self) -> str:
        return f"skipped {self.gist.description!r} {self.gist.url}: {self.reason}"


def is_index_pointer(gist: Gist) -> bool:
    """Whether it was an index. A note may be named "index" too, so its file must tell the same."""
    is_described = gist.description == f"{OLD_RETIRED_PREFIX}index"
    return is_described and OLD_INDEX_FILE in gist.file_names and TODO_FILE not in gist.file_names


def load_old_gists() -> OldGists:
    own = oldest_first([gist for gist in list_gists() if is_own(gist)])
    pointers = [gist for gist in own if gist.description.startswith(OLD_RETIRED_PREFIX)]
    return OldGists(
        notes=[gist for gist in own if gist.description.startswith(OLD_NOTE_PREFIX)],
        indexes=[gist for gist in own if gist.description == OLD_INDEX_DESCRIPTION],
        pointers=[gist for gist in pointers if not is_index_pointer(gist)],
        index_pointers=[gist for gist in pointers if is_index_pointer(gist)],
    )


def old_repo(name: str) -> str:
    """The repo that prefixes the name of an old note, as in "website: Release 2"."""
    prefix, separator, _ = name.partition(": ")
    return prefix if separator and len(prefix.split()) == 1 else NO_REPO


def shield(line: str) -> str:
    """Change a line that would be taken for a generated one in the new gist. It looks the same on GitHub."""
    if is_done_edge(line):
        return line.replace("details>", "details> ", 1)
    if STATUS_PATTERN.match(line):
        return line.replace("**", "__", 2)
    return f" {line}" if UPDATED_PATTERN.match(line) else line


def convert_old_entry(entry: str) -> Line:
    """The entry as it stands in the new gist, where headings of a note start at level 4."""
    heading = parse_heading(entry)
    if heading:
        level = min(max(heading.level + 2, 4), 6)
        return entry.replace("#" * heading.level, "#" * level, 1)
    line = parse_line(entry)
    if isinstance(line, Item):
        line.text = escape_html(line.text)
    return line


def parse_old_note(name: str, text: str) -> Note:
    """Read the file of an old note: a title, an "Updated" line, perhaps the archived line, and the body."""
    note = Note(name)
    lines = trimmed(text.splitlines())
    kept = []  # what a person changed in the generated lines
    if lines[0].startswith("# "):
        title = lines.pop(0)
        if not is_same_name(" ".join(title.removeprefix("# ").split()), name):
            kept.append(title)
    has_updated = False
    while lines:
        line = lines[0].strip()
        if line == OLD_ARCHIVED_LINE:
            note.is_archived = True
        elif line.startswith("Updated ") and not has_updated:
            has_updated = True
            generated, *remark = split_remark(line, is_intro=True)
            match = UPDATED_PATTERN.match(generated)
            note.updated = match["updated"] if match else ""
            kept += remark if match else [line]
        elif line:
            break
        lines.pop(0)
    body = "\n".join(map(shield, [*kept, "", *lines]))
    note.body = trimmed([convert_old_entry(entry) for entry in split_entries(body)])
    return note


def parse_old_checkout(gist: Gist, copy: Checkout) -> Note:
    try:
        text = copy.file.read_bytes().decode()
    except UnicodeDecodeError as error:
        raise NoteError(f"{copy.file.name} is not valid UTF-8") from error
    if not text.strip():
        raise NoteError(f"{copy.file.name} is empty")
    return parse_old_note(one_line(gist.description.removeprefix(OLD_NOTE_PREFIX)), text)


def read_old_note(gist: Gist) -> OldNote | SkippedGist | None:
    """The note, why it cannot be read, or None when the gist is gone but still listed."""
    try:
        with checkout(gist) as copy:
            return OldNote(gist, parse_old_checkout(gist, copy))
    except MovedError:
        return SkippedGist(gist, "it only points to another gist")
    except NoteError as error:
        reason = str(error)
    try:
        return SkippedGist(gist, reason) if fetch_gist(gist.id) else None
    except NoteError:
        return SkippedGist(gist, reason)


def copy_block(block: Block, other: Block, copies_ticks: bool) -> None:
    """Bring in what the block lacks. Unlike `merge_block`, it never reopens an item."""
    if copies_ticks and isinstance(block.head, Item):
        block.head.is_done = block.head.is_done or other.head.is_done
    if not contains(block.aligned_tail, other.aligned_tail):
        added = [shift_text(line, block.indent - other.indent) for line in other.tail]
        block.tail = merge_tail(block.tail, added)
    matches = match_blocks(block.children, other.children)
    for child, known in zip(other.children, matches, strict=True):
        if known:
            copy_block(known, child, copies_ticks)
        else:
            insert_block(block, child)


def copy_body(note: Note, other: Note, copies_ticks: bool) -> None:
    blocks = parse_blocks(note.body)
    copy_block(blocks, parse_blocks(other.body), copies_ticks)
    note.body = trimmed(blocks.lines)


def combine_old_notes(old_notes: list[OldNote]) -> Document:
    """All old notes by repo. Of notes with the same name, an item is done if it is ticked in any of them."""
    document = Document()
    for note in (old.note for old in old_notes):
        section = document.ensure_section(old_repo(note.title))
        known = section.find(note.title)
        if known is None:
            section.notes.append(deepcopy(note))
            continue
        copy_body(known, deepcopy(note), copies_ticks=True)
        known.is_archived = known.is_archived and note.is_archived
        known.updated = known.updated or note.updated
    return document


def copy_old_note(section: Section, old: Note) -> None:
    """Add the old note, or what the new one lacks of it. What was changed in the new one since stays."""
    note = section.find(old.title)
    if note is None:
        section.notes.append(old)
        return
    open_before = note.open_count
    copy_body(note, old, copies_ticks=False)
    if not old.is_archived and note.open_count > open_before:
        note.reopen()  # else the new open items would be hidden, and removed with the note


def copy_change(old_document: Document) -> DocumentChange:
    def change(document: Document) -> None:
        # A copy, because the change may run again and both documents would share their items.
        for place in deepcopy(old_document).places:
            if place.note.is_archived:
                place.note.archive(utc_now().date())
            copy_old_note(document.ensure_section(place.repo), place.note)

    return change


def require_copied(block: Block, old: Block) -> None:
    """Raise unless the block has all text and items of the old one, ticked where the old ones are."""
    if isinstance(old.head, Item) and old.head.is_done and not block.head.is_done:
        raise NoteError(f"{old.head.plain!r} is ticked in the old gist but open in the new one")
    if not contains(block.aligned_tail, old.aligned_tail):
        text = " ".join(join_lines(old.tail).split())
        raise NoteError(f"the text {text!r} is not in the new gist")
    for child, known in zip(old.children, match_blocks(block.children, old.children), strict=True):
        if known is None:
            raise NoteError(f"{child.key[1]!r} is not in the new gist")
        require_copied(known, child)


def require_old(gist: Gist) -> None:
    """Raise unless the gist still is the old one that was listed."""
    current = fetch_gist(gist.id)
    if current is None or current.description != gist.description:
        raise NoteError("someone just deleted or renamed it")


def delete_gist(gist: Gist) -> None:
    """Delete an old gist, and never any other."""
    is_old = gist.description == OLD_INDEX_DESCRIPTION or gist.description.startswith(
        (OLD_NOTE_PREFIX, OLD_RETIRED_PREFIX)
    )
    if not is_old or not is_own(gist):
        raise NoteError("it is not an old gist of this account")
    result = run(["gh", "api", "--method", "DELETE", f"gists/{gist.id}"])  # answers without JSON
    if result.returncode != 0:
        raise NoteError(f"it could not be deleted: {result.stderr.strip()}")


def require_no_other_file(copy: Checkout) -> None:
    others = sorted(path.name for path in copy.root.iterdir() if path.name not in (".git", copy.file.name))
    if others:
        raise NoteError(f"it has other files, which are not copied: {', '.join(others)}")


def find_copied(document: Document, name: str) -> Note:
    """The note that an old note with this name was copied to."""
    section = document.find(old_repo(name))
    note = section.find(name) if section else None
    if note is None:
        raise NoteError("the new gist has no such note")
    return note


def delete_verified(gist: Gist, copy: Checkout, verified_ids: set[str]) -> None:
    """Delete the gist whose clone was verified, or raise if it changed since.

    It counts as verified even if the deletion fails.
    """
    require_old(gist)
    if not copy.is_current():
        raise NoteError("someone just changed it")
    verified_ids.add(gist.id)
    delete_gist(gist)


def delete_old_note(gist: Gist, new_gist: Gist, verified_ids: set[str]) -> None:
    """Delete the old gist, or raise if anything in it is not in the new gist."""
    with checkout(gist) as copy:
        old = parse_old_checkout(gist, copy)
        require_no_other_file(copy)
        note = find_copied(read_gist(new_gist), old.title)
        require_copied(parse_blocks(note.body), parse_blocks(old.body))
        delete_verified(gist, copy, verified_ids)


def try_delete_old_note(gist: Gist, new_gist: Gist, verified_ids: set[str]) -> SkippedGist | None:
    try:
        delete_old_note(gist, new_gist, verified_ids)
    except NoteError as error:
        return SkippedGist(gist, str(error))
    except MovedError as error:
        return SkippedGist(gist, f"{error.gist.url} was just merged into another gist")
    print(f"deleted {gist.description!r}", flush=True)  # progress, since this takes seconds per gist
    return None


@dataclass
class PointerCleanup:
    """Deletes the pointers whose note is verified in the new gist, each after the pointer it points to.

    A pointer to an index has no note to verify, so the caller decides when it may go.
    """

    verified_ids: set[str]  # gists whose note is verified in the new gist, deleted or not
    skipped_ids: set[str]  # gists that this run skipped
    waiting: dict[str, Gist] = field(default_factory=dict)  # the pointers that are not handled yet, by id
    following_ids: set[str] = field(default_factory=set)  # the chain of pointers that is being followed
    skipped: list[SkippedGist] = field(default_factory=list)
    deleted_count: int = 0

    def run(self, pointers: list[Gist]) -> None:
        self.waiting = {pointer.id: pointer for pointer in pointers}
        while self.waiting:
            self.handle(next(iter(self.waiting)))

    def handle(self, pointer_id: str) -> None:
        pointer = self.waiting.pop(pointer_id)
        self.following_ids.add(pointer_id)
        try:
            self.delete(pointer)
        except NoteError as error:
            self.skipped.append(SkippedGist(pointer, str(error)))
            self.skipped_ids.add(pointer_id)
        self.following_ids.remove(pointer_id)

    def delete(self, pointer: Gist) -> None:
        """Delete the pointer, or raise if it holds anything else or its note is not verified."""
        if fetch_any_gist(pointer.id) is None:
            return  # GitHub still lists a gist for a while after its deletion
        is_index = is_index_pointer(pointer)
        with checkout_any(pointer, OLD_INDEX_FILE if is_index else TODO_FILE) as copy:
            require_no_other_file(copy)
            match = OLD_POINTER_PATTERN.fullmatch(copy.text)
            if match is None:
                raise NoteError("it holds more than a pointer to another gist")
            if not is_index:
                self.require_verified(pointer, match["target_id"])
            delete_verified(pointer, copy, self.verified_ids)
        self.deleted_count += 1
        print(f"deleted {pointer.description!r}", flush=True)

    def require_verified(self, pointer: Gist, target_id: str) -> None:
        if target_id in self.waiting:
            self.handle(target_id)
        if target_id in self.verified_ids:
            return
        if target_id in self.following_ids:
            raise NoteError("it is in a loop of pointers")
        if target_id in self.skipped_ids:
            raise NoteError("the gist it points to was skipped")
        if fetch_any_gist(target_id):
            raise NoteError("the gist it points to is not an old note that was checked")
        # An earlier run deleted the target, which it does only once the note is verified.
        _, document = read()
        find_copied(document, one_line(pointer.description.removeprefix(OLD_RETIRED_PREFIX)))


def delete_old_indexes(known_ids: set[str], cleanup: PointerCleanup) -> list[SkippedGist]:
    """Delete the pointers to the index and then the index, unless an old note appeared meanwhile.

    A pointer that is skipped is added to the cleanup and keeps the index.
    """
    old = load_old_gists()
    unknown = [
        SkippedGist(gist, "it is new, so run this again") for gist in old.notes if gist.id not in known_ids
    ]
    if unknown:
        return unknown
    cleanup.run(old.index_pointers)
    if cleanup.skipped:
        return []
    skipped = []
    for index in old.indexes:
        try:
            require_old(index)
            delete_gist(index)
        except NoteError as error:
            skipped.append(SkippedGist(index, str(error)))
        else:
            print("deleted the old index")
    return skipped


def print_skipped(skipped: list[SkippedGist]) -> None:
    for each in skipped:
        print(each)


def print_old_notes(document: Document) -> None:
    for repo, places in itertools.groupby(document.places, key=lambda place: place.repo):
        notes = [place.note for place in places]
        print(f"{repo} ({len(notes)})")
        for note in notes:
            print(f"  {note.title} ({note.status})")


def run_migrate(args: argparse.Namespace) -> None:
    old = load_old_gists()
    with ThreadPoolExecutor(OLD_READERS) as pool:
        results = list(pool.map(read_old_note, old.notes))
    old_notes = [result for result in results if isinstance(result, OldNote)]
    skipped = [result for result in results if isinstance(result, SkippedGist)]
    document = combine_old_notes(old_notes)
    if args.dry_run:
        print_old_notes(document)
    notes = [place.note for place in document.places]
    archived_count = sum(note.is_archived for note in notes)
    print(
        f"{len(notes)} notes in {len(document.sections)} repos from {len(old_notes)} old gists: "
        f"{len(notes) - archived_count} open, {archived_count} archived"
    )
    fate = "" if args.delete_old else " are left alone"
    pointer_count = len(old.pointers) + len(old.index_pointers)
    print(f"{pointer_count} gists that were merged into another one before{fate}")
    print_skipped(skipped)
    if args.dry_run:
        print("dry run: nothing was written")
        return
    if old_notes:
        # Without pruning, so nothing is removed between the copy and its check.
        new_gist = edit(copy_change(document), creates=True, prunes=False).gist
        print(f"every note above is in {new_gist.url}", flush=True)
    if args.delete_old:
        verified_ids: set[str] = set()
        attempted = [try_delete_old_note(each.gist, new_gist, verified_ids) for each in old_notes]
        refused = [each for each in attempted if each]
        print_skipped(refused)
        skipped += refused
        pointers = PointerCleanup(
            verified_ids=verified_ids,
            skipped_ids={each.gist.id for each in skipped},
        )
        pointers.run(old.pointers)
        if not skipped and not pointers.skipped:
            skipped = delete_old_indexes({gist.id for gist in old.notes}, pointers)
            print_skipped(skipped)
        print_skipped(pointers.skipped)
        print(f"deleted {len(old_notes) - len(refused)} old notes, skipped {len(skipped)} old gists")
        print(f"deleted {pointers.deleted_count} pointers, skipped {len(pointers.skipped)} pointers")
        skipped += pointers.skipped
    if skipped:
        raise NoteError(f"{len(skipped)} old gists were skipped, as listed above")


def add_migrate_options(command: argparse.ArgumentParser) -> None:
    modes = command.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true", help="print the notes per repo and write nothing")
    modes.add_argument(
        "--delete-old",
        action="store_true",
        help="after copying, delete each old gist whose items and ticks are all in the new one, then each "
        "gist that only points to one whose note is in the new one, and then the old index and the "
        "gists that only point to it if none was skipped; takes some seconds per gist, and can be run again "
        "if interrupted",
    )


# ---- End of the migration. ----


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Keep simple TODO notes in one secret GitHub gist, under a header per repo and per note.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    def add_command(name: str, summary: str, handler: Callable[[argparse.Namespace], None]):
        command = commands.add_parser(name, help=summary, description=summary)
        command.set_defaults(handler=handler)
        return command

    def add_note_command(name: str, summary: str, handler: Callable[[argparse.Namespace], None]):
        command = add_command(name, summary, handler)
        command.add_argument("--repo", help="the repo the note is under, instead of the current one")
        return command

    add = add_note_command(
        "add", "add items; creates the note, or reopens an archived one or a done item", run_change
    )
    add.add_argument("note")
    add.add_argument("items", nargs="+", metavar="item")

    summaries = {"done": "tick an item", "undo": "untick an item", "rm": "remove an item"}
    for name, summary in summaries.items():
        command = add_note_command(name, summary, run_change)
        command.add_argument("note")
        command.add_argument("item", help="an item number from `show`, or text that only one item contains")

    show = add_note_command("show", "print a note with its item numbers", run_show)
    show.add_argument("note")

    url = add_note_command("url", "print the gist's URL, with a link to the note's header if named", run_url)
    url.add_argument("note", nargs="?")

    add_command(
        "list", "print every note, refresh the counts after edits by hand, and remove expired notes", run_list
    )

    archive_command = add_note_command(
        "archive",
        f"move the note to its repo's collapsed Done list; it is removed after {ARCHIVE_DAYS} days",
        run_change,
    )
    archive_command.add_argument("note")

    add_migrate_options(
        add_command("migrate", "copy the old per-note gists into the one gist, and keep them", run_migrate)
    )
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
