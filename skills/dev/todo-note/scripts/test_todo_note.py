"""Tests for todo_note.py against a fake gh whose gists are real local git repos.

Run: python3 -m unittest discover -s skills/dev/todo-note/scripts
"""

import contextlib
import io
import itertools
import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import todo_note

REAL_RUN = subprocess.run
INDEX = "todo-note index"
INDEX_FILE = "todo-index.md"
PAGE_SIZE = 2
LOGIN = "me"
OTHER_LOGIN = "someone-else"
PRIVATE_DIRECTORY = "client-secret"
UPDATED_LINE = r"Updated \d{4}-\d\d-\d\d \d\d:\d\d [\w+-]+ by \w[\w.-]*"
# One fixed moment for every stamp, so a minute that passes during a command cannot add an "Updated" line.
NOW = datetime(2026, 3, 4, 5, 6, tzinfo=timezone.utc)


def note_text(*items, title="Work"):
    return "\n".join([f"# {title}", "", "Updated earlier by someone", "", *items]) + "\n"


class FakeGitHub:
    """Answers `gh api` from memory and lets git work on local bare repos, one per gist."""

    def __init__(self, root: Path):
        self.root = root
        self.gists = {}
        self.ids = itertools.count(1)
        self.unlisted = set()  # ids that the list does not show yet
        self.list_lags = False  # whether a gist the script creates starts out unlisted
        self.list_error = None
        self.gist_error = None
        self.before_push = []  # each runs once, before one push of the script
        self.before_clone = []  # each runs once, before one clone of the script
        self.before_every_push = None
        self.after_list = []  # each runs once, after one listing was answered

    def git(self, *args, cwd=None):
        command = ["git", "-c", "user.name=rival", "-c", "user.email=rival@example.test", *args]
        env = os.environ | {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_COUNT": "0",
        }
        result = REAL_RUN(command, cwd=cwd or self.root, env=env, check=True, capture_output=True, text=True)
        return result.stdout

    def create(
        self, description, text, created_at="2026-01-01T00:00:00Z", file="todo.md", public=False, owner=LOGIN
    ):
        gist_id = f"{next(self.ids):08x}"
        repo = self.root / f"{gist_id}.git"
        self.git("init", "--quiet", "--bare", "-b", "main", str(repo))
        self.gists[gist_id] = {
            "id": gist_id,
            "owner": {"login": owner},
            "description": description,
            "html_url": f"https://gist.example.test/me/{gist_id}",
            "git_pull_url": repo.as_uri(),
            "created_at": created_at,
            "public": public,
        }
        self.write(gist_id, text, file)
        return gist_id

    def write(self, gist_id, text, file="todo.md"):
        with tempfile.TemporaryDirectory() as directory:
            self.git("clone", "--quiet", str(self.root / f"{gist_id}.git"), directory)
            (Path(directory) / file).write_text(text, encoding="utf-8")
            self.git("add", "--all", cwd=directory)
            self.git("commit", "--quiet", "-m", "rival", cwd=directory)
            self.git("push", "--quiet", "origin", "HEAD:main", cwd=directory)

    def append(self, gist_id, line):
        self.write(gist_id, self.text(gist_id) + line + "\n")

    def text(self, gist_id):
        repo = self.root / f"{gist_id}.git"
        file = INDEX_FILE if self.gists[gist_id]["description"] == INDEX else "todo.md"
        return self.git("show", f"main:{file}", cwd=repo)

    def published(self):
        """All that GitHub holds: each description, and every commit with its author, message and content."""
        log = ("log", "--all", "--patch", "--format=%an <%ae>%n%cn <%ce>%n%B")
        histories = [self.git(*log, cwd=self.root / f"{gist_id}.git") for gist_id in self.gists]
        return "\n".join([*(gist["description"] for gist in self.gists.values()), *histories])

    def items(self, gist_id):
        return [line for line in self.text(gist_id).splitlines() if line.startswith("- [")]

    def described(self, description):
        return [gist_id for gist_id, gist in self.gists.items() if gist["description"] == description]

    def run(self, command, **options):
        if command[0] == "gh":
            return self.answer(command, options.get("input"))
        if "push" in command:
            rivals = [self.before_push.pop(0)] if self.before_push else []
            for rival in filter(None, [*rivals, self.before_every_push]):
                rival()
        if "clone" in command and self.before_clone:
            rival = self.before_clone.pop(0)
            if rival:
                rival()
        return REAL_RUN(command, **options)

    def answer(self, command, stdin):
        if command[-1] == "user":
            return subprocess.CompletedProcess(command, 0, json.dumps({"login": LOGIN}), "")
        endpoint = next(part for part in command if part.startswith("gists"))
        method = command[command.index("--method") + 1] if "--method" in command else "GET"
        body = json.loads(stdin) if stdin else None
        path = endpoint.partition("?")[0]
        error, data = None, None
        if method == "GET" and path == "gists":
            error, data = self.list_error, self.listing(command)
        elif method == "POST":
            ((file, content),) = body["files"].items()
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            data = self.gists[self.create(body["description"], content["content"], now, file, body["public"])]
            if self.list_lags:
                self.unlisted.add(data["id"])
        elif path.removeprefix("gists/") not in self.gists:
            error = "gh: Not Found (HTTP 404)"
        else:
            data = self.gists[path.removeprefix("gists/")]
            data.update(body or {})
            error = self.gist_error if method == "GET" else None
        if error:
            return subprocess.CompletedProcess(command, 1, "", error)
        return subprocess.CompletedProcess(command, 0, json.dumps(data), "")

    def listing(self, command):
        listed = [dict(gist) for gist_id, gist in self.gists.items() if gist_id not in self.unlisted]
        pages = [listed[start : start + PAGE_SIZE] for start in range(0, len(listed), PAGE_SIZE)] or [[]]
        if self.after_list:
            self.after_list.pop(0)()
        return pages if "--paginate" in command and "--slurp" in command else pages[0]


class TodoNoteTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.github = FakeGitHub(self.root)
        clock = mock.patch.object(todo_note, "datetime")
        clock.start().now.return_value = NOW
        self.addCleanup(clock.stop)
        for patch in (
            mock.patch.object(todo_note.subprocess, "run", self.github.run),
            mock.patch.object(todo_note.time, "sleep"),
            mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.root / "cache")}),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(todo_note.current_login.cache_clear)

    def run_cli(self, *args):
        """Exit code, stdout and stderr."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = todo_note.main(args)
        return code, out.getvalue(), err.getvalue()

    def succeed(self, *args):
        code, out, err = self.run_cli(*args)
        self.assertEqual(code, 0, err)
        return out

    def fail_with(self, *args):
        code, _, err = self.run_cli(*args)
        self.assertEqual(code, 1)
        return err

    def note(self, *items, name="Work", **fields):
        return self.github.create(f"todo-note: {name}", note_text(*items, title=name), **fields)

    def on_another_machine(self):
        """A context in which the script does not know the gists that were created so far."""
        return mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.root / "other-cache")})

    def index_text(self):
        (index,) = self.github.described(INDEX)
        return self.github.text(index)

    def remember(self, gist_id):
        """Put the gist in the cache of gists that were created here."""
        cache = self.root / "cache" / "todo-note"
        cache.mkdir(parents=True, exist_ok=True)
        (cache / gist_id).touch()

    def url(self, gist_id):
        return self.github.gists[gist_id]["html_url"]


class CommandTest(TodoNoteTest):
    def test_add_first_use_creates_secret_note(self):
        out = self.succeed("add", "Work", "first", "second")

        (note,) = self.github.described("todo-note: Work")
        self.assertFalse(self.github.gists[note]["public"])
        self.assertRegex(
            self.github.text(note), r"\A# Work\n\nUpdated .+ by .+\n\n- \[ \] first\n- \[ \] second\n\Z"
        )
        self.assertIn(self.url(note), out)

    def test_add_existing_note_ignoring_case_appends(self):
        note = self.note("- [x] old")

        self.succeed("add", "wORK", "new")

        self.assertEqual(self.github.items(note), ["- [x] old", "- [ ] new"])

    def test_add_existing_item_keeps_one_open_copy(self):
        cases = {"open": "- [ ] same", "done": "- [x] same"}
        for state, line in cases.items():
            with self.subTest(state):
                note = self.note(line, name=state)

                self.succeed("add", state, "same")

                self.assertEqual(self.github.items(note), ["- [ ] same"])

    def test_add_newlines_collapses_to_one_line(self):
        self.succeed("add", "Two\nlines", "a\n- [x]  b")

        (note,) = self.github.described("todo-note: Two lines")
        self.assertEqual(self.github.items(note), ["- [ ] a - [x] b"])

    def test_add_blank_item_fails_without_creating(self):
        err = self.fail_with("add", "Work", " \n ")

        self.assertIn("cannot be empty", err)
        self.assertEqual(self.github.gists, {})

    def test_item_commands_by_number_and_text_change_that_item(self):
        cases = {
            "done by number": (("done", "2"), ["- [ ] buy milk", "- [x] call Ann", "- [x] 7"]),
            "done by part": (("done", "ANN"), ["- [ ] buy milk", "- [x] call Ann", "- [x] 7"]),
            "undo": (("undo", "3"), ["- [ ] buy milk", "- [ ] call Ann", "- [ ] 7"]),
            "rm": (("rm", "1"), ["- [ ] call Ann", "- [x] 7"]),
        }
        for name, ((command, item), expected) in cases.items():
            with self.subTest(name):
                note = self.note("- [ ] buy milk", "- [ ] call Ann", "- [x] 7", name=name)

                self.succeed(command, name, item)

                self.assertEqual(self.github.items(note), expected)

    def test_done_exact_text_beats_partial_match(self):
        note = self.note("- [ ] buy milk", "- [ ] milk")

        self.succeed("done", "Work", "milk")

        self.assertEqual(self.github.items(note), ["- [ ] buy milk", "- [x] milk"])

    def test_done_unresolved_item_fails_and_lists_items(self):
        note = self.note("- [ ] buy milk", "- [ ] spill milk")
        before = self.github.text(note)
        cases = {"several items match": "milk", "no item matches": "tea", "no item 0": "0", "no item 3": "3"}
        for problem, item in cases.items():
            with self.subTest(problem):
                err = self.fail_with("done", "Work", item)

                self.assertIn(problem, err)
                self.assertIn("1. - [ ] buy milk\n2. - [ ] spill milk", err)
        self.assertEqual(self.github.text(note), before)

    def test_rm_hand_written_duplicate_removes_the_numbered_one(self):
        note = self.note("- [ ] same", "- [x] same")

        self.succeed("rm", "Work", "2")

        self.assertEqual(self.github.items(note), ["- [ ] same"])

    def test_done_hand_written_lines_are_kept(self):
        note = self.note("## Today", "", "* [ ] one", "some text")

        self.succeed("done", "Work", "one")

        self.assertTrue(self.github.text(note).endswith("\n\n## Today\n\n* [x] one\nsome text\n"))

    def test_show_prints_numbers_and_url(self):
        note = self.note("- [ ] one", "- [x] two")

        out = self.succeed("show", "Work")

        self.assertIn("1. - [ ] one\n2. - [x] two", out)
        self.assertIn(self.url(note), out)

    def test_unknown_note_fails_and_lists_notes(self):
        self.note(name="Known")
        for command in (("show", "X"), ("url", "X"), ("archive", "X"), ("done", "X", "1")):
            with self.subTest(command[0]):
                err = self.fail_with(*command)

                self.assertIn("the notes are: Known", err)

    def test_url_prints_note_or_index(self):
        note = self.note()

        note_out = self.succeed("url", "Work")
        index_out = self.succeed("url")

        (index,) = self.github.described(INDEX)
        self.assertEqual(note_out.strip(), self.url(note))
        self.assertEqual(index_out.strip(), self.url(index))

    def test_archive_then_add_reopens(self):
        note = self.note("- [ ] left")

        self.succeed("archive", "Work")
        archived_text, archived_index = self.github.text(note), self.index_text()
        self.succeed("add", "Work", "more")

        self.assertIn(todo_note.ARCHIVED_LINE, archived_text)
        self.assertIn(f"## Archived\n\n- [Work]({self.url(note)}): archived", archived_index)
        self.assertNotIn(todo_note.ARCHIVED_LINE, self.github.text(note))
        self.assertIn(f"- [Work]({self.url(note)}): 2 open", self.index_text())
        self.assertNotIn("## Archived", self.index_text())


class IndexTest(TodoNoteTest):
    def test_change_updates_open_count_and_keeps_one_index(self):
        self.succeed("add", "A", "one", "two")
        self.succeed("add", "B", "one")

        self.succeed("done", "A", "1")

        (a,), (b,) = self.github.described("todo-note: A"), self.github.described("todo-note: B")
        self.assertIn(f"- [A]({self.url(a)}): 1 open\n- [B]({self.url(b)}): 1 open\n", self.index_text())

    def test_change_after_note_deleted_by_hand_drops_its_row(self):
        self.succeed("add", "Gone", "x")
        self.succeed("add", "Kept", "x")
        del self.github.gists[self.github.described("todo-note: Gone")[0]]

        self.succeed("add", "Kept", "y")

        self.assertNotIn("Gone", self.index_text())
        self.assertIn("[Kept]", self.index_text())

    def test_change_keeps_row_of_note_the_list_lags_behind_on(self):
        self.succeed("add", "New", "x")
        self.github.unlisted.update(self.github.described("todo-note: New"))

        self.succeed("add", "Other", "y")

        self.assertIn("[New]", self.index_text())

    def test_change_after_index_deleted_by_hand_rebuilds_it(self):
        self.succeed("add", "A", "x")
        del self.github.gists[self.github.described(INDEX)[0]]

        self.succeed("add", "B", "y")

        self.assertIn("[A]", self.index_text())
        self.assertIn("[B]", self.index_text())

    def test_list_counts_hand_edits(self):
        self.succeed("add", "A", "x")
        (note,) = self.github.described("todo-note: A")
        self.github.write(note, note_text("- [x] x"))

        out = self.succeed("list")

        self.assertIn(f"A (0 open) {self.url(note)}", out)
        self.assertIn(f"({self.url(note)}): 0 open", self.index_text())

    def test_note_without_its_file_is_listed_as_unreadable_and_stops_nothing(self):
        broken = self.github.create("todo-note: Broken", "- [ ] x\n", file="NOTES.md")
        row = f"- [Broken]({self.url(broken)}): unreadable"
        warning = f"warning: {self.url(broken)} has no file todo.md"

        add_code, _, add_err = self.run_cli("add", "Work", "one")
        index_after_add = self.index_text()
        list_code, list_out, list_err = self.run_cli("list")

        (note,) = self.github.described("todo-note: Work")
        self.assertEqual((add_code, list_code), (0, 0))
        self.assertIn(row, index_after_add)
        self.assertIn(f"- [Work]({self.url(note)}): 1 open", index_after_add)
        self.assertIn(row, self.index_text())
        self.assertIn(f"Broken (unreadable) {self.url(broken)}", list_out)
        self.assertIn(warning, add_err)
        self.assertIn(warning, list_err)

    def test_markdown_in_name_is_escaped(self):
        self.succeed("add", "a]b_c", "x")

        self.succeed("add", "a]b_c", "y")

        self.assertIn(r"- [a\]b\_c](", self.index_text())
        self.assertIn("2 open", self.index_text())


class ConcurrencyTest(TodoNoteTest):
    def test_add_rival_write_is_kept(self):
        note = self.note("- [ ] old")
        self.github.before_push.append(lambda: self.github.append(note, "- [ ] rival"))

        self.succeed("add", "Work", "mine")

        self.assertEqual(self.github.items(note), ["- [ ] old", "- [ ] rival", "- [ ] mine"])

    def test_item_number_rival_shifts_numbers_hits_the_same_item(self):
        shifted = note_text("- [ ] new first", "- [ ] one", "- [ ] two")
        cases = {
            "done": ["- [ ] new first", "- [ ] one", "- [x] two"],
            "rm": ["- [ ] new first", "- [ ] one"],
        }
        for command, expected in cases.items():
            with self.subTest(command):
                note = self.note("- [ ] one", "- [ ] two", name=command)
                self.github.before_push.append(lambda note=note: self.github.write(note, shifted))

                self.succeed(command, command, "2")

                self.assertEqual(self.github.items(note), expected)

    def test_done_rival_removes_item_fails(self):
        note = self.note("- [ ] one", "- [ ] two")
        self.github.before_push.append(lambda: self.github.write(note, note_text("- [ ] two")))

        err = self.fail_with("done", "Work", "1")

        self.assertIn("someone else just removed 'one'", err)
        self.assertEqual(self.github.items(note), ["- [ ] two"])

    def test_add_rivals_never_stop_fails_without_writing(self):
        note = self.note()
        self.github.before_every_push = lambda: self.github.append(note, "- [ ] rival")

        err = self.fail_with("add", "Work", "mine")

        self.assertIn("gave up", err)
        self.assertEqual(self.github.items(note), ["- [ ] rival"] * todo_note.MAX_ATTEMPTS)

    def test_index_rival_write_is_kept_current(self):
        self.succeed("add", "A", "x")
        (note,) = self.github.described("todo-note: A")
        (index,) = self.github.described(INDEX)

        def rival():
            self.github.append(note, "- [ ] rival")
            self.github.write(index, self.index_text().replace("1 open", "3 open"), INDEX_FILE)

        self.github.before_push += [None, rival]

        self.succeed("add", "A", "mine")

        self.assertIn("3 open", self.index_text())
        self.assertEqual(len(self.github.items(note)), 3)

    def test_add_rival_creates_the_note_too_merges_into_the_oldest(self):
        self.github.after_list.append(lambda: self.note("- [ ] rival", "- [x] finished"))

        out = self.succeed("add", "Work", "mine")

        (note,) = self.github.described("todo-note: Work")
        (loser,) = self.github.described("todo-note merged: Work")
        self.assertEqual(self.github.gists[note]["created_at"], "2026-01-01T00:00:00Z")
        self.assertEqual(self.github.items(note), ["- [ ] rival", "- [x] finished", "- [ ] mine"])
        self.assertEqual(self.github.text(loser), f"Moved to {self.url(note)}\n")
        self.assertIn(self.url(note), out)
        self.assertEqual(self.index_text().count("[Work]"), 1)

    def test_duplicate_written_during_merge_loses_nothing(self):
        winner = self.note("- [ ] a", created_at="2026-01-01T00:00:00Z")
        loser = self.note("- [ ] b", created_at="2026-01-02T00:00:00Z")
        # The first push writes the winner, the second the pointer in the loser.
        self.github.before_push += [None, lambda: self.github.append(loser, "- [ ] late")]

        self.succeed("add", "Work", "a")

        self.assertEqual(self.github.items(winner), ["- [ ] a", "- [ ] b", "- [ ] late"])

    def test_add_note_merged_away_meanwhile_follows_it(self):
        loser = self.note("- [ ] a", created_at="2026-01-02T00:00:00Z")

        def rival_merges():
            winner = self.note("- [ ] a", created_at="2026-01-01T00:00:00Z")
            self.github.write(loser, f"Moved to {self.url(winner)}\n")

        self.github.before_push.append(rival_merges)

        self.succeed("add", "Work", "mine")

        (winner,) = self.github.described("todo-note: Work")
        self.assertNotEqual(winner, loser)
        self.assertEqual(self.github.items(winner), ["- [ ] a", "- [ ] mine"])

    def test_duplicate_merged_by_rival_meanwhile_does_not_undo_the_rivals_change(self):
        cases = {"done": ["- [x] x"], "rm": []}
        for command, changed in cases.items():
            with self.subTest(command):
                winner = self.note("- [ ] x", name=command, created_at="2026-01-01T00:00:00Z")
                loser = self.note("- [ ] x", name=command, created_at="2026-01-02T00:00:00Z")

                def rival(winner=winner, loser=loser, changed=changed, name=command):
                    self.github.write(loser, f"Moved to {self.url(winner)}\n")
                    self.github.write(winner, note_text(*changed, title=name))

                # The script clones the duplicate first, then the winner to merge into.
                self.github.before_clone += [None, rival]

                self.succeed("add", command, "mine")

                self.assertEqual(self.github.items(winner), [*changed, "- [ ] mine"])

    def test_duplicate_index_settles_on_the_oldest(self):
        self.note("- [ ] a")
        oldest = self.github.create(INDEX, "# TODO notes\n", "2026-01-01T00:00:00Z", INDEX_FILE)
        self.github.create(INDEX, "# TODO notes\n", "2026-01-02T00:00:00Z", INDEX_FILE)

        self.succeed("add", "Work", "b")

        self.assertEqual(self.github.described(INDEX), [oldest])
        self.assertIn("2 open", self.index_text())

    def test_duplicate_index_with_newer_count_survives_a_refused_push(self):
        self.note("- [ ] a")
        other = self.note("- [ ] b", "- [ ] c", name="Other")
        stale_row = f"- [Other]({self.url(other)}): 1 open\n"
        oldest = self.github.create(INDEX, stale_row, "2026-01-01T00:00:00Z", INDEX_FILE)
        newer_row = stale_row.replace("1 open", "2 open")
        self.github.create(INDEX, newer_row, "2026-01-02T00:00:00Z", INDEX_FILE)
        # The pushes write the note, the pointer in the duplicate index, then the oldest index.
        self.github.before_push += [
            None,
            None,
            lambda: self.github.write(oldest, stale_row + "\n", INDEX_FILE),
        ]

        self.succeed("add", "Work", "mine")

        self.assertIn(f"- [Other]({self.url(other)}): 2 open", self.index_text())

    def test_duplicate_hand_written_lines_are_merged_once(self):
        winner = self.note("## Today", "- [x] a", created_at="2026-01-01T00:00:00Z")
        loser_lines = ("## Today", "- [ ] a", "plain text", "", "## Later", "  * [x] b")
        loser = self.note(*loser_lines, created_at="2026-01-02T00:00:00Z")
        # The first push writes the winner. The second is the pointer, which is refused, so the merge reruns.
        self.github.before_push += [None, lambda: self.github.append(loser, "late text")]

        self.succeed("add", "Work", "a")

        merged = "\n\n## Today\n- [ ] a\nplain text\n\n## Later\n  * [x] b\n\nlate text\n"
        self.assertTrue(self.github.text(winner).endswith(merged), self.github.text(winner))


class LookupTest(TodoNoteTest):
    def test_add_note_on_a_later_page_is_found(self):
        for number in range(PAGE_SIZE * 2):
            self.github.create(f"unrelated {number}", "x\n")
        note = self.note("- [ ] old")

        self.succeed("add", "Work", "new")

        self.assertEqual(self.github.items(note), ["- [ ] old", "- [ ] new"])
        self.assertEqual(self.github.described("todo-note: Work"), [note])

    def test_failed_listing_fails_without_creating(self):
        self.github.list_error = "gh: Bad credentials (HTTP 401)"
        for command in (("add", "Work", "x"), ("url",), ("list",)):
            with self.subTest(command[0]):
                err = self.fail_with(*command)

                self.assertIn("HTTP 401", err)
                self.assertEqual(self.github.gists, {})

    def test_add_duplicate_from_another_machine_merges_once_the_list_caught_up(self):
        self.github.list_lags = True
        self.succeed("add", "Work", "one")
        with self.on_another_machine():
            self.succeed("add", "Work", "two")
        self.github.unlisted.clear()

        self.succeed("add", "Work", "three")

        (note,) = self.github.described("todo-note: Work")
        self.assertCountEqual(self.github.items(note), ["- [ ] one", "- [ ] two", "- [ ] three"])
        self.assertIn(f"- [Work]({self.url(note)}): 3 open", self.index_text())

    def test_show_and_url_with_duplicates_show_every_item_and_write_nothing(self):
        winner = self.note("- [ ] a", created_at="2026-01-01T00:00:00Z")
        self.note("- [x] a", "- [ ] b", created_at="2026-01-02T00:00:00Z")
        self.note("- [ ] c", created_at="2026-01-03T00:00:00Z")
        before = {gist_id: self.github.text(gist_id) for gist_id in self.github.gists}

        show_out = self.succeed("show", "Work")
        url_out = self.succeed("url", "Work")

        self.assertIn(f"Work (3 open)\n{self.url(winner)}\n", show_out)
        self.assertIn("1. - [ ] a\n2. - [ ] b\n3. - [ ] c\n", show_out)
        self.assertEqual(url_out.strip(), self.url(winner))
        self.assertEqual({gist_id: self.github.text(gist_id) for gist_id in self.github.gists}, before)

    def test_show_duplicate_already_merged_is_skipped(self):
        winner = self.note("- [ ] a", created_at="2026-01-01T00:00:00Z")
        loser = self.note("- [ ] a", created_at="2026-01-02T00:00:00Z")
        self.github.write(loser, f"Moved to {self.url(winner)}\n")

        out = self.succeed("show", "Work")

        self.assertIn("Work (1 open)", out)

    def test_first_add_while_the_list_lags_is_in_the_index(self):
        unusable = self.root / "file"
        unusable.write_text("not a directory")
        # Without a usable cache, the command must still know what it created itself.
        for name, cache in {"cache": self.root / "cache", "no cache": unusable}.items():
            with self.subTest(name), mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(cache)}):
                self.github.gists.clear()
                self.github.list_lags = True

                self.succeed("add", "Work", "one")

                (note,) = self.github.described("todo-note: Work")
                self.assertIn(f"- [Work]({self.url(note)}): 1 open", self.index_text())

    def test_first_add_while_the_list_lags_survives_a_refused_index_push(self):
        self.github.list_lags = True

        def rival():
            (index,) = self.github.described(INDEX)
            self.github.write(index, "# TODO notes\n\nrival\n", INDEX_FILE)

        self.github.before_push.append(rival)

        with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": os.devnull}):
            self.succeed("add", "Work", "one")

        self.assertIn("[Work]", self.index_text())
        self.assertNotIn("rival", self.index_text())

    def test_commands_right_after_create_find_the_note_while_the_list_lags(self):
        self.github.list_lags = True
        self.succeed("add", "Work", "one")
        (note,) = self.github.described("todo-note: Work")
        cases = {
            ("show", "Work"): "1. - [ ] one",
            ("url", "Work"): self.url(note),
            ("list",): "Work (1 open)",
            ("done", "Work", "1"): "Work: done one (0 open)",
            ("add", "Work", "two"): "Work: added two (1 open)",
            ("archive", "Work"): "Work: archived (archived)",
        }
        for command, expected in cases.items():
            with self.subTest(command[0]):
                out = self.succeed(*command)

                self.assertIn(expected, out)
        self.assertEqual(len(self.github.gists), 2)

    def test_failed_lookup_of_created_note_is_not_reported_as_missing(self):
        self.github.list_lags = True
        self.succeed("add", "Work", "one")
        self.github.gist_error = "gh: Server Error (HTTP 500)"

        err = self.fail_with("done", "Work", "1")

        self.assertIn("HTTP 500", err)
        self.assertNotIn("there is no note", err)

    def test_cached_gist_of_another_account_is_never_read_written_or_listed(self):
        foreign = self.note("- [ ] theirs", owner=OTHER_LOGIN)
        foreign_index = self.github.create(INDEX, "# theirs\n", file=INDEX_FILE, owner=OTHER_LOGIN)
        self.github.unlisted.update([foreign, foreign_index])
        self.remember(foreign)
        self.remember(foreign_index)
        before = self.github.text(foreign), self.github.text(foreign_index)

        show_err = self.fail_with("show", "Work")
        self.succeed("add", "Work", "mine")
        list_out = self.succeed("list")

        (own,) = set(self.github.described("todo-note: Work")) - {foreign}
        (own_index,) = set(self.github.described(INDEX)) - {foreign_index}
        self.assertIn("there is no note", show_err)
        self.assertEqual(self.github.items(own), ["- [ ] mine"])
        self.assertEqual(self.github.text(own_index).count("]("), 1)
        self.assertIn(self.url(own), self.github.text(own_index))
        self.assertNotIn(self.url(foreign), list_out)
        self.assertEqual((self.github.text(foreign), self.github.text(foreign_index)), before)

    def test_index_row_of_another_accounts_gist_is_dropped(self):
        foreign = self.note("- [ ] theirs", name="Theirs", owner=OTHER_LOGIN)
        self.github.unlisted.add(foreign)
        self.github.create(INDEX, f"- [Theirs]({self.url(foreign)}): 1 open\n", file=INDEX_FILE)

        self.succeed("add", "Work", "mine")

        self.assertNotIn("Theirs", self.index_text())

    def test_stray_and_expired_cache_files_are_ignored(self):
        note = self.note("- [ ] one")
        self.github.unlisted.add(note)
        cache = self.root / "cache" / "todo-note"
        cache.mkdir(parents=True)
        (cache / "public").write_text("junk")
        (cache / note).touch()
        os.utime(cache / note, (0, 0))

        err = self.fail_with("show", "Work")

        self.assertIn("there is no note", err)

    def test_add_note_deleted_by_hand_creates_a_new_one(self):
        self.succeed("add", "Work", "one")
        (old,) = self.github.described("todo-note: Work")
        del self.github.gists[old]

        self.succeed("add", "Work", "two")

        (note,) = self.github.described("todo-note: Work")
        self.assertEqual(self.github.items(note), ["- [ ] two"])

    def test_add_other_markdown_file_is_left_alone(self):
        note = self.note("- [ ] old")
        self.github.write(note, "- [ ] not ours\n", "NOTES.md")

        self.succeed("add", "Work", "new")

        self.assertEqual(self.github.items(note), ["- [ ] old", "- [ ] new"])
        notes = self.github.git("show", "main:NOTES.md", cwd=self.root / f"{note}.git")
        self.assertEqual(notes, "- [ ] not ours\n")

    def test_add_note_without_its_file_fails(self):
        note = self.github.create("todo-note: Work", "- [ ] x\n", file="NOTES.md")

        err = self.fail_with("add", "Work", "new")

        self.assertIn(f"{self.url(note)} has no file todo.md", err)


class PrivacyTest(TodoNoteTest):
    def setUp(self):
        super().setUp()
        home = self.root / "home"
        directory = home / PRIVATE_DIRECTORY
        directory.mkdir(parents=True)
        self.enterContext(mock.patch.dict(os.environ, {"HOME": str(home)}))
        self.enterContext(contextlib.chdir(directory))

    def updated_lines(self):
        lines = self.github.published().splitlines()
        return [line[1:] for line in lines if line.startswith("+Updated ")]

    def agents(self):
        return [line.rpartition(" by ")[2] for line in self.updated_lines()]

    def test_writes_from_a_private_directory_publish_no_path(self):
        cases = {"new note": ("add", "New", "one"), "tick": ("done", "Work", "a"), "list": ("list",)}
        for name, command in cases.items():
            with self.subTest(name):
                self.github.gists.clear()
                # Duplicates make one command merge, leave a pointer and rename a gist too.
                self.note("- [ ] a", created_at="2026-01-01T00:00:00Z")
                self.note("- [ ] b", created_at="2026-01-02T00:00:00Z")

                self.succeed(*command)

                published = self.github.published()
                self.assertNotIn(PRIVATE_DIRECTORY, published)
                self.assertNotIn(self.root.name, published)
                self.assertNotIn("~", published)

    def test_updated_line_holds_only_the_time_and_the_agent(self):
        self.succeed("add", "Work", "one")

        note_line, index_line = self.updated_lines()
        self.assertRegex(note_line, rf"\A{UPDATED_LINE}\Z")
        self.assertRegex(index_line, rf"\A{UPDATED_LINE}\Z")

    def test_updated_line_user_name_that_is_a_path_is_not_published(self):
        names = {
            "path": f"/home/{PRIVATE_DIRECTORY}",
            "windows path": f"C:\\Users\\{PRIVATE_DIRECTORY}",
            "home": f"~{PRIVATE_DIRECTORY}",
            "parent": "..",
            "markdown": f"[x](file:{PRIVATE_DIRECTORY})",
            "two words": f"me in {PRIVATE_DIRECTORY}",
        }
        for case, user in names.items():
            with self.subTest(case), mock.patch.dict(os.environ, {"LOGNAME": user}):
                os.environ.pop("CLAUDECODE", None)
                self.github.gists.clear()

                self.succeed("add", "Work", "one")

                self.assertEqual(self.agents(), [todo_note.UNNAMED_AGENT] * 2)  # the note and the index

    def test_updated_line_plain_user_name_is_shown(self):
        with mock.patch.dict(os.environ, {"LOGNAME": "ann.lee-2"}):
            os.environ.pop("CLAUDECODE", None)

            self.succeed("add", "Work", "one")

        self.assertEqual(self.agents(), ["ann.lee-2"] * 2)


class GitConfigTest(TodoNoteTest):
    def test_add_ignores_the_users_git_config(self):
        hostile = self.root / "gitconfig"
        hostile.write_text(
            "[clone]\n\tdefaultRemoteName = upstream\n"
            f'[url "ssh://nowhere.invalid/"]\n\tinsteadOf = {self.root.as_uri()}/\n'
            "[commit]\n\tgpgSign = true\n[gpg]\n\tprogram = false\n"
        )
        home = self.root / "home"
        home.mkdir()
        (home / ".gitconfig").write_text(hostile.read_text())
        cases = {
            "home": {"HOME": str(home)},
            "global": {"GIT_CONFIG_GLOBAL": str(hostile)},
            "system": {"GIT_CONFIG_SYSTEM": str(hostile)},
            "environment": {
                "GIT_CONFIG_COUNT": "1",
                "GIT_CONFIG_KEY_0": "clone.defaultRemoteName",
                "GIT_CONFIG_VALUE_0": "upstream",
            },
        }
        for name, environment in cases.items():
            with self.subTest(name), mock.patch.dict(os.environ, environment):
                note = self.note("- [ ] old", name=name)

                self.succeed("add", name, "new")

                self.assertEqual(self.github.items(note), ["- [ ] old", "- [ ] new"])


if __name__ == "__main__":
    unittest.main()
