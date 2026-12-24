"""Tests for todo_note.py against a fake gh whose gists are real local git repos.

Run: python3 -m unittest discover -s skills/dev/todo-note/scripts
"""

import contextlib
import io
import itertools
import json
import os
import re
import subprocess
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import todo_note

REAL_RUN = subprocess.run
REAL_UTC_NOW = todo_note.utc_now
DESCRIPTION = "TODO notes for all repos"
RETIRED = "TODO notes merged into another gist"
REPO = "app"  # the repo that the commands run in
PAGE_SIZE = 2
LOGIN = "me"
OTHER_LOGIN = "someone-else"
PRIVATE_DIRECTORY = "client-secret"
UPDATED_LINE = r"Updated \d{4}-\d\d-\d\d \d\d:\d\d [\w+-]+ by \w[\w.-]*"
# One fixed moment for every stamp, so a minute that passes during a command cannot add an "Updated" line.
NOW = datetime(2026, 3, 4, 5, 6, tzinfo=timezone.utc)


def note_text(*lines, name="Work"):
    open_count = sum("[ ]" in line for line in lines)
    status = f"**{open_count} open** · Updated 2025-01-02 03:04 UTC by someone"
    return "\n".join([f"### {name}", "", status, "", *lines]) + "\n"


def day(days_ago):
    return (NOW - timedelta(days=days_ago)).date().isoformat()


def archived_text(*lines, name="Work", on=""):
    """A Done list with one note. `on` is the archive date as it stands in the gist."""
    status = f"**archived {on}**" if on else "**archived**"
    note = re.sub(r"\*\*\d+ open\*\*", status, note_text(*lines, name=name))
    return f"<details><summary>Done (1)</summary>\n\n{note}\n</details><!-- Done -->\n"


def gist_text(*notes, repo=REPO):
    return "\n".join(
        ["# TODO notes", "", "Updated 2025-01-02 03:04 UTC by someone", "", f"## {repo}", "", *notes]
    )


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
        self.delete_error = None
        self.deleted = []  # ids, in order
        self.before_push = []  # each runs once, before one push of the script
        self.before_clone = []  # each runs once, before one clone of the script
        self.before_every_push = None
        self.after_list = []  # each runs once, after one listing was answered
        self.is_checkout_foreign = False  # whether another user owns the repo that the commands run in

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
            "files": {},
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
        self.gists[gist_id]["files"][file] = {"filename": file}

    def append(self, gist_id, line):
        self.write(gist_id, self.text(gist_id) + line + "\n")

    def text(self, gist_id):
        repo = self.root / f"{gist_id}.git"
        return self.git("show", "main:todo.md", cwd=repo)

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
        if self.is_checkout_foreign and "-C" not in command:
            # A system safe.directory is shut out here, because the script drops inherited GIT_ variables.
            foreign = {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "1", "GIT_CONFIG_NOSYSTEM": "1"}
            options["env"] = options["env"] | foreign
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
        elif method == "DELETE":
            return self.delete(command, path.removeprefix("gists/"))
        else:
            data = self.gists[path.removeprefix("gists/")]
            data.update(body or {})
            error = self.gist_error if method == "GET" else None
        if error:
            return subprocess.CompletedProcess(command, 1, "", error)
        return subprocess.CompletedProcess(command, 0, json.dumps(data), "")

    def delete(self, command, gist_id):
        if self.delete_error:
            return subprocess.CompletedProcess(command, 1, "", self.delete_error)
        del self.gists[gist_id]
        self.deleted.append(gist_id)
        return subprocess.CompletedProcess(command, 0, "", "")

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
        self.now = NOW
        for patch in (
            mock.patch.object(todo_note, "utc_now", lambda: self.now),
            mock.patch.object(todo_note.subprocess, "run", self.github.run),
            mock.patch.object(todo_note.time, "sleep"),
            mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.root / "cache")}),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(todo_note.current_login.cache_clear)
        self.enterContext(
            contextlib.chdir(self.repo("checkout", f"https://github.example.test/me/{REPO}.git"))
        )

    def repo(self, folder, origin=None):
        """A git repo to run commands in."""
        path = self.root / folder
        self.github.git("init", "--quiet", str(path))
        if origin:
            self.github.git("remote", "add", "origin", origin, cwd=path)
        return path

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

    def note(self, *lines, name="Work", **fields):
        """A gist with one note in the current repo."""
        return self.gist(note_text(*lines, name=name), **fields)

    def gist(self, *notes, repo=REPO, **fields):
        return self.github.create(DESCRIPTION, gist_text(*notes, repo=repo), **fields)

    def only_gist(self):
        (gist,) = self.github.described(DESCRIPTION)
        return gist

    def on_another_machine(self):
        """A context in which the script does not know the gists that were created so far."""
        return mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.root / "other-cache")})

    def text(self):
        return self.github.text(self.only_gist())

    def body(self, gist_id):
        """What stands below the status line of the gist's last note."""
        return re.split(r"(?m)^\*\*\d+ open\*\* .*\n\n", self.github.text(gist_id))[-1]

    def remember(self, gist_id):
        """Put the gist in the cache of gists that were created here."""
        cache = self.root / "cache" / "todo-note"
        cache.mkdir(parents=True, exist_ok=True)
        (cache / gist_id).touch()

    def url(self, gist_id):
        return self.github.gists[gist_id]["html_url"]


class CommandTest(TodoNoteTest):
    def test_add_first_use_creates_secret_gist(self):
        out = self.succeed("add", "Work", "first", "second")

        gist = self.only_gist()
        self.assertFalse(self.github.gists[gist]["public"])
        self.assertRegex(
            self.github.text(gist),
            r"\A# TODO notes\n\nUpdated .+ by .+\n\n## app\n\n### Work\n\n"
            r"\*\*2 open\*\* · Updated .+ by .+\n\n- \[ \] first\n- \[ \] second\n\Z",
        )
        self.assertIn(f"{self.url(gist)}#work\n", out)

    def test_add_existing_note_ignoring_case_appends(self):
        note = self.note("- [x] old")

        self.succeed("add", "wORK", "new")

        self.assertEqual(self.github.items(note), ["- [x] old", "- [ ] new"])

    def test_add_existing_item_keeps_one_open_copy(self):
        cases = {"open": "- [ ] same", "done": "- [x] same"}
        for state, line in cases.items():
            with self.subTest(state):
                self.github.gists.clear()
                note = self.note(line, name=state)

                self.succeed("add", state, "same")

                self.assertEqual(self.github.items(note), ["- [ ] same"])

    def test_add_newlines_collapses_to_one_line(self):
        self.succeed("add", "Two\nlines", "a\n- [x]  b")

        self.assertIn("\n### Two lines\n", self.text())
        self.assertEqual(self.github.items(self.only_gist()), ["- [ ] a - [x] b"])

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
                self.github.gists.clear()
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
        note = self.note("#### Today", "", "* [ ] one", "some text")

        self.succeed("done", "Work", "one")

        self.assertTrue(self.github.text(note).endswith("\n\n#### Today\n\n* [x] one\nsome text\n"))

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

    def test_url_prints_the_gist_with_an_anchor_for_a_note(self):
        gist = self.note()

        note_out = self.succeed("url", "Work")
        gist_out = self.succeed("url")

        self.assertEqual(note_out.strip(), f"{self.url(gist)}#work")
        self.assertEqual(gist_out.strip(), self.url(gist))

    def test_url_first_use_creates_the_gist(self):
        out = self.succeed("url")

        self.assertEqual(out.strip(), self.url(self.only_gist()))

    def test_archive_collapses_the_note_and_add_reopens_it(self):
        self.gist(note_text("- [ ] left", name="A"), note_text("- [ ] b", name="B"))

        self.succeed("archive", "A")
        archived = self.text()
        self.succeed("add", "A", "more")

        self.assertRegex(
            archived,
            r"### B\n\n\*\*1 open\*\* · .+\n\n- \[ \] b\n\n<details><summary>Done \(1\)</summary>\n\n"
            r"### A\n\n\*\*archived 2026-03-04\*\* · Updated .+\n\n- \[ \] left\n\n"
            r"</details><!-- Done -->\n\Z",
        )
        self.assertNotIn("<details>", self.text())
        self.assertRegex(self.text(), r"### A\n\n\*\*2 open\*\* · .+\n\n- \[ \] left\n- \[ \] more\n\n### B")

    def test_change_elsewhere_keeps_an_archived_note(self):
        self.gist(note_text("- [x] a", name="A"), note_text("- [ ] b", name="B"))
        self.succeed("archive", "A")

        self.succeed("done", "B", "b")
        out = self.succeed("show", "A")

        self.assertIn("app / A (archived 2026-03-04)", out)
        self.assertIn("1. - [x] a", out)

    def test_undo_in_archived_note_reopens_it(self):
        self.note("- [x] a")
        self.succeed("archive", "Work")

        out = self.succeed("undo", "Work", "a")

        self.assertIn("(1 open)", out)
        self.assertNotIn("<details>", self.text())

    def test_rm_removes_the_text_of_the_item_with_it(self):
        cases = {
            "text": (("- [ ] a", "  see PR 5", "- [ ] b"), ("- [ ] b",)),
            "after a blank line": (("- [ ] a", "", "  see PR 5", "", "closing"), ("closing",)),
            "code block": (("- [ ] a", "  ```", "  make", "  ```", "- [ ] b"), ("- [ ] b",)),
            "plain list": (("- [ ] a", "  - detail", "    more", "- [ ] b"), ("- [ ] b",)),
            "not indented": (("- [ ] a", "closing"), ("closing",)),
            "heading": (("- [ ] a", "  text", "#### Later", "- [ ] b"), ("#### Later", "- [ ] b")),
            "text of the parent": (
                ("- [ ] p", "  - [ ] a", "    see PR 5", "  of the parent"),
                ("- [ ] p", "  of the parent"),
            ),
        }
        for name, (lines, expected) in cases.items():
            with self.subTest(name):
                self.github.gists.clear()
                gist = self.note(*lines)

                self.succeed("rm", "Work", "a")

                self.assertEqual(self.body(gist), "\n".join(expected) + "\n")

    def test_rm_keeps_nested_items_with_their_text_one_level_up(self):
        gist = self.note(
            *("- [ ] first", "- [ ] a", "  about a", "  - [ ] one", "    about one", "    - [x] deep"),
            *("  about a too", "  - [ ] two", "- [ ] last"),
        )

        self.succeed("rm", "Work", "a")

        self.assertEqual(
            self.body(gist),
            "- [ ] first\n- [ ] one\n  about one\n  - [x] deep\n- [ ] two\n- [ ] last\n",
        )


class PruneTest(TodoNoteTest):
    def test_list_removes_archived_notes_from_seven_days_on(self):
        for days_ago, is_kept in {6: True, 7: False, 8: False, -1: True}.items():
            with self.subTest(days_ago=days_ago):
                self.github.gists.clear()
                self.gist(note_text("- [ ] b", name="B"), archived_text("- [x] a", on=day(days_ago)))

                out = self.succeed("list")

                self.assertEqual("### Work\n" in self.text(), is_kept)
                self.assertEqual("app / Work" in out, is_kept)
                self.assertIn("- [ ] b", self.text())

    def test_change_to_another_note_removes_expired_notes_in_every_repo(self):
        self.gist(note_text("- [ ] b", name="B"), "## web", "", archived_text("- [x] a", on=day(7)))

        self.succeed("done", "B", "b")

        self.assertNotIn("<details>", self.text())
        self.assertNotIn("## web", self.text())
        self.assertIn("- [x] b", self.text())

    def test_list_removes_only_the_expired_note_from_the_done_list(self):
        done = archived_text("- [x] a", name="Old", on=day(7)).replace("### Old", "by hand\n\n### Old")
        self.gist(done, archived_text("- [x] c", name="New", on=day(1)), "at the bottom")

        self.succeed("list")

        self.assertNotIn("### Old", self.text())
        for line in ("by hand", "at the bottom", "<details><summary>Done (1)</summary>", "### New"):
            self.assertIn(line, self.text().splitlines())

    def test_list_without_a_date_stamps_today_and_removes_seven_days_later(self):
        self.gist(archived_text("- [x] a"), note_text(name="B"))

        self.succeed("list")
        stamped = self.text()
        self.now = NOW + timedelta(days=7)
        self.succeed("list")

        self.assertIn(f"**archived {day(0)}** · Updated 2025", stamped)
        self.assertNotIn("### Work", self.text())

    def test_list_unreadable_date_is_kept_and_never_expires(self):
        for date in ("2026-13-45", "4.3.2020", "2020-01-xx"):
            with self.subTest(date):
                self.github.gists.clear()
                self.now = NOW
                self.gist(archived_text("- [x] a", on=date))

                self.succeed("list")
                self.now = NOW + timedelta(days=365)
                self.succeed("list")

                self.assertIn(f"**archived {date}** ·", self.text())

    def test_list_words_in_place_of_a_date_are_kept_as_text(self):
        self.gist(archived_text("- [x] a", on="after the demo"))

        self.succeed("list")

        self.assertIn(f"**archived {day(0)}**", self.text())
        self.assertIn("**archived after the demo**", self.text())

    def test_archive_uses_the_utc_date(self):
        self.note("- [x] a")
        late_evening = datetime(2026, 3, 4, 23, 30, tzinfo=timezone(timedelta(hours=-5)))

        class FixedDatetime(datetime):
            @classmethod
            def now(cls, tz=None):
                return late_evening.astimezone(tz) if tz else late_evening.replace(tzinfo=None)

        self.addCleanup(time.tzset)  # runs after the patch below has put TZ back
        self.enterContext(mock.patch.dict(os.environ, {"TZ": "LOCAL5"}))  # five hours behind UTC
        time.tzset()

        with (
            mock.patch.object(todo_note, "utc_now", REAL_UTC_NOW),
            mock.patch.object(todo_note, "datetime", FixedDatetime),
        ):
            self.succeed("archive", "Work")

        self.assertIn("**archived 2026-03-05**", self.text())

    def test_archive_again_keeps_the_first_date(self):
        self.gist(archived_text("- [x] a", on=day(3)))

        self.succeed("archive", "Work")

        self.assertIn(f"**archived {day(3)}**", self.text())

    def test_reopen_expired_note_keeps_it_and_clears_the_date(self):
        for command in (("add", "Work", "new"), ("undo", "Work", "a")):
            with self.subTest(command[0]):
                self.github.gists.clear()
                self.gist(archived_text("- [x] a", "  see PR 5", on=day(30)))

                self.succeed(*command)
                reopened = self.text()
                self.succeed("archive", "Work")

                self.assertIn("a\n  see PR 5\n", reopened)
                self.assertNotIn("archived", reopened)
                self.assertIn(f"**archived {day(0)}**", self.text())

    def test_add_expired_note_with_a_duplicate_gist_keeps_its_items(self):
        # Merging the duplicate writes first, and must not remove what `add` is about to reopen.
        self.gist(archived_text("- [x] a", on=day(30)), created_at="2026-01-01T00:00:00Z")
        self.note("- [ ] b", name="B", created_at="2026-01-02T00:00:00Z")

        self.succeed("add", "Work", "new")

        self.assertIn("- [x] a\n- [ ] new\n", self.text())

    def test_note_moved_out_of_the_done_list_by_hand_is_open(self):
        moved = note_text("- [ ] a").replace("**1 open**", f"**archived {day(30)}**")
        self.gist(moved)

        self.succeed("list")

        self.assertIn("### Work\n\n**1 open** ·", self.text())

    def test_done_in_an_expired_note_reports_that_it_is_removed(self):
        gist = self.gist(archived_text("- [ ] a", on=day(7)))

        out = self.succeed("done", "Work", "a")

        self.assertIn("so it is now removed", out)
        self.assertTrue(out.endswith(f"{self.url(gist)}\n"))
        self.assertNotIn("### Work", self.text())

    def test_change_rival_reopens_an_expired_note_meanwhile_keeps_it(self):
        gist = self.gist(note_text("- [ ] b", name="B"), archived_text("- [x] a", on=day(7)))
        reopened = gist_text(note_text("- [ ] b", name="B"), note_text("- [ ] a"))
        self.github.before_push.append(lambda: self.github.write(gist, reopened))

        self.succeed("done", "B", "b")

        self.assertIn("### Work\n\n**1 open**", self.text())
        self.assertEqual(self.github.items(gist), ["- [x] b", "- [ ] a"])

    def test_show_and_url_of_an_expired_note_write_nothing(self):
        self.gist(archived_text("- [x] a", on=day(30)))
        self.github.before_every_push = lambda: self.fail("a read wrote")

        out = self.succeed("show", "Work")
        self.succeed("url", "Work")
        self.succeed("url")

        self.assertIn(f"(archived {day(30)})", out)

    def test_list_merged_copies_of_an_archived_note(self):
        cases = {
            "later date first": (day(2), day(9), day(2)),
            "later date last": (day(9), day(2), day(2)),
            "one missing": (day(9), "", day(0)),
            "one unreadable": ("2026-13-45", day(9), "2026-13-45"),
        }
        for name, (first, second, expected) in cases.items():
            with self.subTest(name):
                self.github.gists.clear()
                self.gist(archived_text("- [x] a", on=first), created_at="2026-01-01T00:00:00Z")
                self.gist(archived_text("- [x] b", on=second), created_at="2026-01-02T00:00:00Z")

                self.succeed("list")

                self.assertIn(f"**archived {expected}**", self.text())
                self.assertIn("- [x] a\n- [x] b\n", self.text())

    def test_list_open_copy_beats_an_expired_one(self):
        for name, is_open_first in {"open first": True, "open last": False}.items():
            with self.subTest(name):
                self.github.gists.clear()
                dates = ("2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z")
                open_date, archived_date = dates if is_open_first else reversed(dates)
                self.note("- [ ] b", created_at=open_date)
                self.gist(archived_text("- [x] a", on=day(30)), created_at=archived_date)

                self.succeed("list")

                self.assertIn("**1 open**", self.text())
                self.assertCountEqual(self.github.items(self.only_gist()), ["- [x] a", "- [ ] b"])

    def test_help_says_when_archived_notes_are_removed(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            todo_note.main(["--help"])

        self.assertIn("Archived notes are removed after 7 days", " ".join(out.getvalue().split()))


class RepoTest(TodoNoteTest):
    def test_add_puts_the_note_under_the_repo_it_runs_in(self):
        (self.root / "plain folder").mkdir()
        cases = {
            "https": (self.repo("one", "https://github.com/me/web.site.git"), "web.site"),
            "ssh": (self.repo("two", "git@github.com:me/tools"), "tools"),
            "path": (self.repo("three", "/srv/git/lib.git/"), "lib"),
            "no origin": (self.repo("local"), "local"),
            "no repo": (self.root / "plain folder", "General"),
        }
        for name, (directory, repo) in cases.items():
            with self.subTest(name), contextlib.chdir(directory):
                self.github.gists.clear()

                self.succeed("add", "Work", "x")

                self.assertIn(f"\n## {repo}\n\n### Work\n", self.text())

    def test_add_in_worktree_without_origin_uses_the_main_checkouts_name(self):
        main = self.repo("local")
        self.github.git("commit", "--quiet", "--allow-empty", "-m", "first", cwd=main)
        self.github.git("worktree", "add", "--quiet", str(self.root / "some-branch"), cwd=main)

        with contextlib.chdir(self.root / "some-branch"):
            self.succeed("add", "Work", "x")

        self.assertIn("\n## local\n", self.text())

    def test_add_in_bare_repo_without_origin_uses_its_name(self):
        self.github.git("init", "--quiet", "--bare", str(self.root / "store.git"))

        with contextlib.chdir(self.root / "store.git"):
            self.succeed("add", "Work", "x")

        self.assertIn("\n## store\n", self.text())

    def test_add_in_repo_of_another_user_follows_the_users_safe_directory(self):
        # Regression: any git failure filed the note under "General".
        home = self.root / "home"
        home.mkdir()
        self.github.is_checkout_foreign = True
        with mock.patch.dict(os.environ, {"HOME": str(home), "XDG_CONFIG_HOME": str(home)}):
            err = self.fail_with("add", "Work", "x")
            gists_after_failure = dict(self.github.gists)
            (home / ".gitconfig").write_text("[safe]\n\tdirectory = *\n")
            self.succeed("add", "Work", "x")

        self.assertIn("dubious ownership", err)
        self.assertIn("pass --repo", err)
        self.assertEqual(gists_after_failure, {})
        self.assertIn("\n## app\n", self.text())

    def test_add_never_uses_another_repos_note(self):
        self.gist(note_text("- [ ] theirs"), repo="web")

        self.succeed("add", "Work", "mine")
        self.succeed("add", "--repo", "WEB", "Work", "also theirs")

        self.assertEqual(
            self.github.items(self.only_gist()), ["- [ ] mine", "- [ ] theirs", "- [ ] also theirs"]
        )

    def test_done_prefers_the_current_repo_and_repo_option_overrides(self):
        cases = {
            "current": ((), ["- [x] x", "- [ ] x"]),
            "option": (("--repo", "web"), ["- [ ] x", "- [x] x"]),
        }
        for name, (options, expected) in cases.items():
            with self.subTest(name):
                self.github.gists.clear()
                gist = self.gist(note_text("- [ ] x"), "## web", "", note_text("- [ ] x"))

                self.succeed("done", *options, "Work", "x")

                self.assertEqual(self.github.items(gist), expected)

    def test_done_note_in_one_other_repo_finds_it(self):
        gist = self.gist(note_text("- [ ] x"), repo="web")

        out = self.succeed("done", "Work", "x")

        self.assertIn("web / Work: done x", out)
        self.assertEqual(self.github.items(gist), ["- [x] x"])

    def test_commands_note_in_several_other_repos_fail_and_name_them(self):
        gist = self.gist(note_text("- [ ] x"), "## api", "", note_text("- [ ] x"), repo="web")
        before = self.github.text(gist)
        for command in (("done", "Work", "x"), ("show", "Work"), ("url", "Work"), ("archive", "Work")):
            with self.subTest(command[0]):
                err = self.fail_with(*command)

                self.assertIn("api, web; pass --repo", err)
        self.assertEqual(self.github.text(gist), before)

    def test_show_repo_option_does_not_fall_back_to_another_repo(self):
        self.gist(note_text("- [ ] x"), repo="web")

        err = self.fail_with("show", "--repo", "api", "Work")

        self.assertIn("there is no note 'Work' in api; the notes are: Work (web)", err)


class DocumentTest(TodoNoteTest):
    def headings(self):
        return [line for line in self.text().splitlines() if line.startswith("#")]

    def test_list_orders_repos_and_notes_with_archived_last(self):
        for repo, note in (("web", "b"), ("Api", "z"), ("web", "C"), ("web", "a")):
            self.succeed("add", "--repo", repo, note, "x")
        self.succeed("archive", "--repo", "web", "a")

        out = self.succeed("list")

        self.assertEqual(
            self.headings(), ["# TODO notes", "## Api", "### z", "## web", "### b", "### C", "### a"]
        )
        url = self.url(self.only_gist())
        self.assertEqual(
            out,
            f"Api / z (1 open) {url}#z\nweb / b (1 open) {url}#b\nweb / C (1 open) {url}#c\n"
            f"web / a (archived 2026-03-04) {url}#a\ngist: {url}\n",
        )

    def test_change_stamps_only_the_changed_note(self):
        self.gist(note_text("- [ ] a", name="A"), note_text("- [ ] b", name="B"))

        self.succeed("done", "A", "a")

        self.assertIn("### A\n\n**0 open** · Updated 2026", self.text())
        self.assertIn("### B\n\n**1 open** · Updated 2025-01-02 03:04 UTC by someone", self.text())

    def test_list_counts_hand_edits_and_then_writes_no_more(self):
        self.succeed("add", "A", "x")
        gist = self.only_gist()
        self.github.write(gist, self.text().replace("- [ ] x", "- [x] x"))

        out = self.succeed("list")
        self.github.before_every_push = lambda: self.fail("the second list wrote")
        self.succeed("list")

        self.assertIn("app / A (0 open)", out)
        self.assertIn("**0 open**", self.text())

    def test_change_keeps_every_hand_written_line(self):
        lines = (
            "# My list",
            "at the top",
            "### No repo",
            "- [ ] loose",
            "## web",
            "- [ ] under the repo",
            "### Note",
            "* [ ] in the note",
            "<details>",
            "own details",
            "</details>",
            "<details><summary>Done (9)</summary>",
            "in the done list",
            "### Old",
            "- [x] finished",
            "</details><!-- Done -->",
            "at the bottom",
        )
        self.github.create(DESCRIPTION, "\n".join(lines))

        self.succeed("add", "Work", "x")
        first = self.text()
        self.succeed("done", "Work", "x")

        for line in lines:
            self.assertIn(line.replace("(9)", "(1)"), first.splitlines())
        self.assertEqual(
            self.text(),
            first.replace("- [ ] x", "- [x] x").replace("### Work\n\n**1 open", "### Work\n\n**0 open"),
        )

    def test_change_sections_and_notes_repeated_by_hand_are_merged(self):
        gist = self.gist(note_text("- [ ] a"), "## APP", "", note_text("- [x] a", "- [ ] b", name="work"))

        self.succeed("add", "Work", "c")

        self.assertEqual(self.github.items(gist), ["- [ ] a", "- [ ] b", "- [ ] c"])
        self.assertEqual(self.headings(), ["# TODO notes", "## app", "### Work"])

    def assert_list_writes(self, body):
        """After `list` the gist holds this under its first repo, and a second `list` writes nothing."""
        self.succeed("list")
        self.assertEqual(self.text().partition(f"## {REPO}\n\n")[2], body)
        self.github.before_every_push = lambda: self.fail("the second list wrote")
        self.succeed("list")

    def test_list_repeated_notes_keep_equal_lines_under_different_items(self):
        # Regression: lines that the first note had anywhere were dropped from the second.
        fences = ("```\nmake\n```", "```\nmake\nmake install\n```")
        self.gist(
            note_text("- [ ] a", "  see PR 5", "", fences[0]),
            note_text("- [ ] b", "  see PR 5", "", fences[1]),
        )

        self.assert_list_writes(
            note_text("- [ ] a", "  see PR 5", "", fences[0], "- [ ] b", "  see PR 5", "", fences[1])
        )

    def test_list_repeated_notes_with_the_same_item_keep_both_texts_under_it(self):
        self.gist(
            note_text("intro", "", "- [ ] a", "```", "one", "```", "- [ ] z"),
            note_text("other intro", "", "- [ ] a", "```", "two", "```"),
        )

        self.assert_list_writes(
            note_text(
                *("intro", "", "other intro", "", "- [ ] a"),
                *("```", "one", "```", "", "```", "two", "```", "", "- [ ] z"),
            )
        )

    def test_list_repeated_notes_keep_items_under_their_heading(self):
        self.gist(
            note_text("#### One", "- [ ] a", "#### Two", "- [ ] b"),
            note_text("#### One", "- [ ] c", "#### Three", "- [ ] d"),
        )

        self.assert_list_writes(
            note_text("#### One", "- [ ] a", "- [ ] c", "#### Two", "- [ ] b", "#### Three", "- [ ] d")
        )

    def test_list_repeated_notes_keep_equal_items_in_different_places(self):
        # Regression: an item was dropped, or reopened, when the first note had its text anywhere.
        cases = {
            "parent items": (
                ("- [ ] a", "  - [x] tests"),
                ("- [ ] b", "  - [ ] tests"),
                ("- [ ] a", "  - [x] tests", "- [ ] b", "  - [ ] tests"),
            ),
            "plain parents": (
                ("- a", "  - [ ] tests"),
                ("- b", "  - [ ] tests"),
                ("- a", "  - [ ] tests", "- b", "  - [ ] tests"),
            ),
            "headings": (
                ("#### One", "- [x] tests"),
                ("#### Two", "- [ ] tests"),
                ("#### One", "- [x] tests", "#### Two", "- [ ] tests"),
            ),
            "nested headings": (
                ("#### One", "##### Later", "- [ ] tests"),
                ("#### Two", "##### Later", "- [ ] tests"),
                ("#### One", "##### Later", "- [ ] tests", "#### Two", "##### Later", "- [ ] tests"),
            ),
            "repeats in one place": (
                ("- [ ] a", "- [ ] a"),
                ("- [ ] a", "- [ ] a", "- [ ] a"),
                ("- [ ] a", "- [ ] a", "- [ ] a"),
            ),
        }
        for name, (first, second, merged) in cases.items():
            with self.subTest(name):
                self.github.gists.clear()
                self.github.before_every_push = None
                self.gist(note_text(*first), note_text(*second))

                self.assert_list_writes(note_text(*merged))

    def test_list_repeated_note_merges_nested_items_into_their_parent(self):
        self.gist(
            note_text("- [ ] a", "  - [ ] one", "- [ ] b"),
            note_text("* [ ] a", "    * [ ] one", "    * [ ] two", "      see PR 5"),
        )

        self.assert_list_writes(note_text("- [ ] a", "  - [ ] one", "  * [ ] two", "    see PR 5", "- [ ] b"))

    def test_change_with_text_above_the_status_line_keeps_one_status(self):
        # Regression: the old line stayed below the new one, with a count that never changed again.
        gist = self.note("- [ ] a")
        text = self.text().replace("Updated 2025", "at the top\nUpdated 2025", 1)
        self.github.write(gist, text.replace("### Work\n\n", "### Work\nremember X\n"))

        self.succeed("done", "Work", "a")

        stamp = r"Updated 2026-.+ by .+"
        self.assertRegex(
            self.text(),
            rf"\A# TODO notes\n\n{stamp}\n\nat the top\n\n## app\n\n"
            rf"### Work\n\n\*\*0 open\*\* · {stamp}\n\nremember X\n\n- \[x\] a\n\Z",
        )

    def test_list_status_line_in_a_code_block_stays(self):
        fence = ("```", "**7 open** · Updated 2025-01-02 03:04 UTC by someone, as code", "```")
        self.gist(note_text("- [ ] a", *fence))

        self.assert_list_writes(note_text("- [ ] a", *fence))

    def test_list_header_behind_a_status_line_starts_a_note(self):
        self.gist(note_text("- [ ] a").replace("by someone", "by someone ### Other"))

        self.assert_list_writes(
            note_text("- [ ] a", name="Other").replace(" · Updated 2025-01-02 03:04 UTC by someone", "")
            + "\n"
            + note_text().rstrip("\n")
            + "\n"
        )

    def test_list_blank_items_are_kept_as_text(self):
        # Regression: a blank item was counted once, and was plain text for the next command.
        for blank in ("- [ ]", "- [ ] ", "- [ ]  ", "  - [x]   "):
            with self.subTest(blank):
                self.github.gists.clear()
                self.github.before_every_push = None
                self.gist("".join([note_text("- [ ] a"), blank, "\n- [ ] b\n"]))

                self.assert_list_writes(note_text("- [ ] a", "MARK", "- [ ] b").replace("MARK", blank))

    def test_list_done_list_with_trailing_spaces_is_not_repeated(self):
        done = f"<details><summary>Done (1)</summary>\n\n{note_text('- [x] a')}\n</details><!-- Done -->\n"
        done = done.replace("**0 open**", "**archived 2026-03-04**")
        self.gist(done.replace("</summary>", "</summary> ").replace("Done -->", "Done -->  "))

        self.assert_list_writes(done)

    def test_add_keeps_the_text_of_the_last_item_with_it(self):
        gist = self.note("- [ ] a", "", "  see PR 5", "", "closing words")

        self.succeed("add", "Work", "b")

        self.assertTrue(self.github.text(gist).endswith("- [ ] a\n\n  see PR 5\n- [ ] b\n\nclosing words\n"))

    def test_list_headers_and_items_in_a_code_block_stay_code(self):
        # Regression: "## setup" in a code block became a repo and took the rest of the note.
        blocks = {
            "backticks": ("```sh", "## setup", "### x", "- [ ] no item", "```"),
            "tildes": ("~~~", "## setup", "```", "~~~"),
            "longer marker": ("````", "```", "## setup", "```", "````"),
            "in a list": ("- ```", "  ## setup", "  ```"),
        }
        for name, block in blocks.items():
            with self.subTest(name):
                self.github.gists.clear()
                self.github.before_every_push = None
                body = note_text("- [ ] a", *block, "- [ ] b", name="A") + "\n" + note_text(name="B")
                body = body.replace("**3 open**", "**2 open**")
                self.gist(body)

                self.assert_list_writes(body.rstrip("\n") + "\n")

    def test_list_unclosed_code_block_is_closed_before_the_next_item_or_note(self):
        cases = {"next note": (), "next item": ("- [ ] a",)}
        after = note_text("```", "code", "```", "- [ ] b", name="B").rstrip("\n") + "\n"
        for name, rest in cases.items():
            with self.subTest(name):
                self.github.gists.clear()
                self.github.before_every_push = None
                self.gist(note_text("```sh", "# comment", *rest, name="A"), after)

                self.assert_list_writes(
                    note_text("```sh", "# comment", "```", *rest, name="A") + "\n" + after
                )

    def test_url_anchor_ignores_headers_in_code_blocks(self):
        gist = self.gist(note_text("```", "### Work", "```", name="A"), note_text())

        out = self.succeed("url", "Work")

        self.assertEqual(out.strip(), f"{self.url(gist)}#work")

    def test_change_keeps_text_behind_a_generated_line(self):
        # Regression: text that a person added to the status line was overwritten.
        gist = self.note("- [ ] a")
        self.github.write(gist, self.text().replace("by someone", "by someone, waiting on Bob"))

        self.succeed("done", "Work", "a")
        self.succeed("undo", "Work", "a")

        remarks = [line for line in self.text().splitlines() if "Bob" in line]
        self.assertEqual(remarks, ["waiting on Bob"] * 2)  # of the gist's line and the note's
        self.assertRegex(self.text(), r"### Work\n\n\*\*1 open\*\* · .+\n\nwaiting on Bob\n\n- \[ \] a\n\Z")

    def test_change_keeps_a_hand_written_line_that_starts_like_a_generated_one(self):
        self.github.create(DESCRIPTION, "# TODO notes\n\nUpdated by hand on Monday\n")

        self.succeed("add", "Work", "x")

        self.assertIn("\nUpdated by hand on Monday\n", self.text())

    def test_add_html_in_item_is_escaped_outside_code(self):
        # Regression: "</details>" in an item closed the Done list early.
        cases = {
            "fix </details> tag": r"fix \</details> tag",
            "open <!-- comment": r"open \<!-- comment",
            r"typed \<b>": r"typed \<b>",
            r"typed \\<b>": r"typed \\\<b>",
            "code `</details>` and <b>": r"code `</details>` and \<b>",
            "stray ` and <b>": r"stray ` and \<b>",
            "a < 3, <https://example.test>": "a < 3, <https://example.test>",
        }
        for text, written in cases.items():
            with self.subTest(text):
                self.github.gists.clear()

                self.succeed("add", "Work", text)
                self.succeed("add", "Work", text)

                self.assertEqual(self.github.items(self.only_gist()), [f"- [ ] {written}"])

    def test_item_commands_find_html_by_the_typed_text(self):
        typed = "fix </details> tag"
        cases = {"done": "- [x]", "undo": "- [ ]", "rm": None}
        self.succeed("add", "Work", typed, "other")
        for command, mark in cases.items():
            with self.subTest(command):
                out = self.succeed(command, "Work", typed)

                self.assertIn(typed, out)
                expected = [rf"{mark} fix \</details> tag"] if mark else []
                self.assertEqual(self.github.items(self.only_gist()), [*expected, "- [ ] other"])

    def test_html_in_repo_and_note_names_is_escaped(self):
        name = "</details>"
        self.succeed("add", "--repo", name, name, "x")

        self.succeed("archive", "--repo", name, name)

        self.assertIn("\n## \\</details\\>\n", self.text())
        self.assertIn("\n### \\</details\\>\n", self.text())
        self.assertEqual(self.text().count("\n</details>"), 1)

    def test_url_anchor_follows_githubs_slugs(self):
        cases = {
            "Release 2.0: ship it!": "release-20-ship-it",
            "a]b_c": "ab_c",
            "feat/x - y": "featx---y",
            "C #": "c-",
            "Café": "caf%C3%A9",
            "app": "app-1",  # the header of the repo has the first
            "TODO notes": "todo-notes-1",
            r"back\slash <b> &amp;": "backslash-b-amp",
        }
        for name, anchor in cases.items():
            with self.subTest(name):
                self.github.gists.clear()
                self.succeed("add", name, "x")

                out = self.succeed("url", name)

                self.assertEqual(out.strip(), f"{self.url(self.only_gist())}#{anchor}")

    def test_url_anchor_counts_repeated_headings(self):
        self.gist(
            note_text("#### Work", "- [ ] a", name="A"),
            note_text("- [ ] x"),
            note_text("- [ ] x", name="Work 1"),
            "## web",
            "",
            note_text("- [ ] x"),
        )
        # GitHub skips a number that another heading's own text has taken.
        cases = {("app", "Work"): "work-1", ("app", "Work 1"): "work-1-1", ("web", "Work"): "work-2"}
        for (repo, name), anchor in cases.items():
            with self.subTest(repo=repo, name=name):
                out = self.succeed("url", "--repo", repo, name)

                self.assertTrue(out.endswith(f"#{anchor}\n"), out)

    def test_markdown_in_name_is_escaped(self):
        self.succeed("add", "a]b_c", "x")

        self.succeed("add", "a]b_c", "y")

        self.assertIn("### a\\]b\\_c\n\n**2 open**", self.text())


class ConcurrencyTest(TodoNoteTest):
    def test_add_rival_write_is_kept(self):
        note = self.note("- [ ] old")
        self.github.before_push.append(lambda: self.github.append(note, "- [ ] rival"))

        self.succeed("add", "Work", "mine")

        self.assertEqual(self.github.items(note), ["- [ ] old", "- [ ] rival", "- [ ] mine"])

    def test_item_number_rival_shifts_numbers_hits_the_same_item(self):
        cases = {
            "done": ["- [ ] new first", "- [ ] one", "- [x] two"],
            "rm": ["- [ ] new first", "- [ ] one"],
        }
        for command, expected in cases.items():
            with self.subTest(command):
                self.github.gists.clear()
                note = self.note("- [ ] one", "- [ ] two")
                shifted = gist_text(note_text("- [ ] new first", "- [ ] one", "- [ ] two"))
                self.github.before_push.append(
                    lambda note=note, shifted=shifted: self.github.write(note, shifted)
                )

                self.succeed(command, "Work", "2")

                self.assertEqual(self.github.items(note), expected)

    def test_item_number_rival_adds_equal_item_elsewhere_hits_the_same_item(self):
        note = self.note("- [ ] a", "- [ ] b", "  - [ ] tests")
        rival = gist_text(note_text("- [ ] a", "  - [ ] tests", "- [ ] b", "  - [ ] tests"))
        self.github.before_push.append(lambda: self.github.write(note, rival))

        self.succeed("done", "Work", "3")

        self.assertTrue(self.github.text(note).endswith("- [ ] a\n  - [ ] tests\n- [ ] b\n  - [x] tests\n"))

    def test_done_rival_removes_item_fails(self):
        note = self.note("- [ ] one", "- [ ] two")
        self.github.before_push.append(lambda: self.github.write(note, gist_text(note_text("- [ ] two"))))

        err = self.fail_with("done", "Work", "1")

        self.assertIn("someone else just removed 'one'", err)
        self.assertEqual(self.github.items(note), ["- [ ] two"])

    def test_add_rivals_never_stop_fails_without_writing(self):
        note = self.note()
        self.github.before_every_push = lambda: self.github.append(note, "- [ ] rival")

        err = self.fail_with("add", "Work", "mine")

        self.assertIn("gave up", err)
        self.assertEqual(self.github.items(note), ["- [ ] rival"] * todo_note.MAX_ATTEMPTS)

    def test_add_rival_changes_other_notes_keeps_them_and_their_counts(self):
        gist = self.note("- [ ] a")
        rival = gist_text(note_text("- [x] a"), note_text("- [ ] b", "- [ ] c", name="Other"))
        self.github.before_push.append(lambda: self.github.write(gist, rival))

        self.succeed("add", "Work", "mine")

        self.assertIn("### Other\n\n**2 open** ·", self.text())
        self.assertEqual(self.github.items(gist), ["- [ ] b", "- [ ] c", "- [x] a", "- [ ] mine"])

    def test_add_survives_as_many_rival_writes_as_there_are_retries(self):
        gist = self.note()
        rivals = todo_note.MAX_ATTEMPTS - 1
        self.github.before_push += [lambda: self.github.append(gist, "- [ ] rival")] * rivals

        self.succeed("add", "Work", "mine")

        self.assertEqual(self.github.items(gist), ["- [ ] rival"] * rivals + ["- [ ] mine"])

    def test_done_in_another_repo_rival_adds_same_name_elsewhere_changes_the_first(self):
        gist = self.gist(note_text("- [ ] x"), repo="web")
        rival = gist_text(note_text("- [ ] x"), "## api", "", note_text("- [ ] x"), repo="web")
        self.github.before_push.append(lambda: self.github.write(gist, rival))

        out = self.succeed("done", "Work", "x")

        self.assertIn("web / Work: done x (0 open)", out)
        self.assertEqual(self.github.items(gist), ["- [ ] x", "- [x] x"])

    def test_add_rival_creates_the_gist_too_merges_into_the_oldest(self):
        self.github.after_list.append(lambda: self.note("- [ ] rival", "- [x] finished"))

        out = self.succeed("add", "Work", "mine")

        gist = self.only_gist()
        (loser,) = self.github.described(RETIRED)
        self.assertEqual(self.github.gists[gist]["created_at"], "2026-01-01T00:00:00Z")
        self.assertEqual(self.github.items(gist), ["- [ ] rival", "- [x] finished", "- [ ] mine"])
        self.assertEqual(self.github.text(loser), f"Moved to {self.url(gist)}\n")
        self.assertIn(self.url(gist), out)

    def test_duplicate_gist_with_other_notes_merges_every_repo_and_note(self):
        winner = self.gist(note_text("- [ ] a"), created_at="2026-01-01T00:00:00Z")
        done = "<details><summary>Done (1)</summary>\n\n### Old\n\n- [x] o\n\n</details><!-- Done -->\n"
        self.gist("by hand\n", note_text("- [ ] b", name="Other"), done, created_at="2026-01-02T00:00:00Z")
        self.gist(note_text("- [ ] c"), repo="web", created_at="2026-01-03T00:00:00Z")

        out = self.succeed("list")

        self.assertEqual(self.only_gist(), winner)
        self.assertIn("## app\n\nby hand\n\n### Other", self.text())
        for note in (
            "app / Work (1 open)",
            "app / Other (1 open)",
            "app / Old (archived 2026-03-04)",
            "web / Work (1 open)",
        ):
            self.assertIn(note, out)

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

        winner = self.only_gist()
        self.assertNotEqual(winner, loser)
        self.assertEqual(self.github.items(winner), ["- [ ] a", "- [ ] mine"])

    def test_duplicate_merged_by_rival_meanwhile_does_not_undo_the_rivals_change(self):
        cases = {"done": ["- [x] x"], "rm": []}
        for command, changed in cases.items():
            with self.subTest(command):
                self.github.gists.clear()
                winner = self.note("- [ ] x", created_at="2026-01-01T00:00:00Z")
                loser = self.note("- [ ] x", created_at="2026-01-02T00:00:00Z")

                def rival(winner=winner, loser=loser, changed=changed):
                    self.github.write(loser, f"Moved to {self.url(winner)}\n")
                    self.github.write(winner, gist_text(note_text(*changed)))

                # The script clones the duplicate first, then the winner to merge into.
                self.github.before_clone += [None, rival]

                self.succeed("add", "Work", "mine")

                self.assertEqual(self.github.items(winner), [*changed, "- [ ] mine"])

    def test_duplicate_hand_written_lines_are_merged_once(self):
        winner = self.note("#### Today", "- [x] a", created_at="2026-01-01T00:00:00Z")
        loser_lines = ("#### Today", "- [ ] a", "plain text", "", "#### Later", "  * [x] b")
        loser = self.note(*loser_lines, created_at="2026-01-02T00:00:00Z")
        # The first push writes the winner. The second is the pointer, which is refused, so the merge reruns.
        self.github.before_push += [None, lambda: self.github.append(loser, "late text")]

        self.succeed("add", "Work", "a")

        merged = "\n\n#### Today\n- [ ] a\nplain text\n\n#### Later\n  * [x] b\nlate text\n"
        self.assertTrue(self.github.text(winner).endswith(merged), self.github.text(winner))

    def test_duplicate_equal_nested_items_are_merged_once(self):
        winner = self.note("- [ ] a", "  - [x] tests", created_at="2026-01-01T00:00:00Z")
        loser = self.note(
            "- [ ] a", "  - [x] tests", "- [ ] b", "  - [ ] tests", created_at="2026-01-02T00:00:00Z"
        )
        # The refused pointer makes the merge run again.
        self.github.before_push += [None, lambda: self.github.append(loser, "- [ ] late")]

        self.succeed("list")

        merged = "\n\n- [ ] a\n  - [x] tests\n- [ ] b\n  - [ ] tests\n- [ ] late\n"
        self.assertTrue(self.github.text(winner).endswith(merged), self.github.text(winner))

    def test_duplicate_with_a_hand_written_title_keeps_it(self):
        text = gist_text(note_text("- [ ] a"))
        cases = {"TODO notes": "# Mine\n\nUpdated", "Ours": "# Ours\n\nUpdated"}
        for title, start in cases.items():
            with self.subTest(title):
                self.github.gists.clear()
                winner, loser = (text.replace("TODO notes", name) for name in (title, "Mine"))
                self.github.create(DESCRIPTION, winner, created_at="2026-01-01T00:00:00Z")
                self.github.create(DESCRIPTION, loser, created_at="2026-01-02T00:00:00Z")

                self.succeed("list")

                self.assertTrue(self.text().startswith(start), self.text())
                self.assertEqual(self.text().count("# Mine\n"), 1)

    def test_duplicate_equal_lines_under_different_items_are_kept_once_each(self):
        winner = self.note("- [ ] a", "  see PR 5", created_at="2026-01-01T00:00:00Z")
        loser = self.note("- [ ] b", "  see PR 5", created_at="2026-01-02T00:00:00Z")
        # The refused pointer makes the merge run again.
        self.github.before_push += [None, lambda: self.github.append(loser, "  late")]

        self.succeed("list")

        merged = "\n\n- [ ] a\n  see PR 5\n- [ ] b\n  see PR 5\n  late\n"
        self.assertTrue(self.github.text(winner).endswith(merged), self.github.text(winner))


class LookupTest(TodoNoteTest):
    def test_add_note_on_a_later_page_is_found(self):
        for number in range(PAGE_SIZE * 2):
            self.github.create(f"unrelated {number}", "x\n")
        note = self.note("- [ ] old")

        self.succeed("add", "Work", "new")

        self.assertEqual(self.github.items(note), ["- [ ] old", "- [ ] new"])
        self.assertEqual(self.only_gist(), note)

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

        note = self.only_gist()
        self.assertCountEqual(self.github.items(note), ["- [ ] one", "- [ ] two", "- [ ] three"])
        self.assertIn("**3 open**", self.text())

    def test_show_and_url_with_duplicates_show_every_item_and_write_nothing(self):
        winner = self.note("- [ ] a", created_at="2026-01-01T00:00:00Z")
        self.note("- [x] a", "- [ ] b", created_at="2026-01-02T00:00:00Z")
        self.note("- [ ] c", created_at="2026-01-03T00:00:00Z")
        before = {gist_id: self.github.text(gist_id) for gist_id in self.github.gists}

        show_out = self.succeed("show", "Work")
        url_out = self.succeed("url", "Work")

        self.assertIn(f"Work (3 open)\n{self.url(winner)}#work\n", show_out)
        self.assertIn("1. - [ ] a\n2. - [ ] b\n3. - [ ] c\n", show_out)
        self.assertEqual(url_out.strip(), f"{self.url(winner)}#work")
        self.assertEqual({gist_id: self.github.text(gist_id) for gist_id in self.github.gists}, before)

    def test_show_duplicate_already_merged_is_skipped(self):
        winner = self.note("- [ ] a", created_at="2026-01-01T00:00:00Z")
        loser = self.note("- [ ] a", created_at="2026-01-02T00:00:00Z")
        self.github.write(loser, f"Moved to {self.url(winner)}\n")

        out = self.succeed("show", "Work")

        self.assertIn("Work (1 open)", out)

    def test_first_add_while_the_list_lags_writes_to_the_gist_it_created(self):
        unusable = self.root / "file"
        unusable.write_text("not a directory")
        # Without a usable cache, the command must still know what it created itself.
        for name, cache in {"cache": self.root / "cache", "no cache": unusable}.items():
            with self.subTest(name), mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(cache)}):
                self.github.gists.clear()
                self.github.list_lags = True

                self.succeed("add", "Work", "one")

                self.assertEqual(self.github.items(self.only_gist()), ["- [ ] one"])

    def test_commands_right_after_create_find_the_note_while_the_list_lags(self):
        self.github.list_lags = True
        self.succeed("add", "Work", "one")
        note = self.only_gist()
        cases = {
            ("show", "Work"): "1. - [ ] one",
            ("url", "Work"): self.url(note),
            ("list",): "Work (1 open)",
            ("done", "Work", "1"): "Work: done one (0 open)",
            ("add", "Work", "two"): "Work: added two (1 open)",
            ("archive", "Work"): "Work: archived (archived 2026-03-04)",
        }
        for command, expected in cases.items():
            with self.subTest(command[0]):
                out = self.succeed(*command)

                self.assertIn(expected, out)
        self.assertEqual(len(self.github.gists), 1)

    def test_failed_lookup_of_created_note_is_not_reported_as_missing(self):
        self.github.list_lags = True
        self.succeed("add", "Work", "one")
        self.github.gist_error = "gh: Server Error (HTTP 500)"

        err = self.fail_with("done", "Work", "1")

        self.assertIn("HTTP 500", err)
        self.assertNotIn("there is no note", err)

    def test_cached_gist_of_another_account_is_never_read_written_or_listed(self):
        foreign = self.note("- [ ] theirs", name="Theirs", owner=OTHER_LOGIN)
        self.github.unlisted.add(foreign)
        self.remember(foreign)
        before = self.github.text(foreign)

        show_err = self.fail_with("show", "Theirs")
        self.succeed("add", "Work", "mine")
        list_out = self.succeed("list")

        (own,) = set(self.github.described(DESCRIPTION)) - {foreign}
        self.assertIn("there is no note", show_err)
        self.assertEqual(self.github.items(own), ["- [ ] mine"])
        self.assertNotIn("Theirs", list_out)
        self.assertEqual(self.github.text(foreign), before)

    def test_add_gists_of_older_versions_are_left_alone(self):
        old = {
            self.github.create(description, "- [ ] old\n")
            for description in ("todo-note: Work", "todo-note index", "todo-note merged: Work")
        }
        before = {gist_id: self.github.text(gist_id) for gist_id in old}

        self.succeed("add", "Work", "new")

        self.assertEqual(self.github.items(self.only_gist()), ["- [ ] new"])
        self.assertEqual({gist_id: self.github.text(gist_id) for gist_id in old}, before)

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

    def test_add_gist_deleted_by_hand_creates_a_new_one(self):
        self.succeed("add", "Work", "one")
        old = self.only_gist()
        del self.github.gists[old]

        self.succeed("add", "Work", "two")

        note = self.only_gist()
        self.assertEqual(self.github.items(note), ["- [ ] two"])

    def test_add_other_markdown_file_is_left_alone(self):
        note = self.note("- [ ] old")
        self.github.write(note, "- [ ] not ours\n", "NOTES.md")

        self.succeed("add", "Work", "new")

        self.assertEqual(self.github.items(note), ["- [ ] old", "- [ ] new"])
        notes = self.github.git("show", "main:NOTES.md", cwd=self.root / f"{note}.git")
        self.assertEqual(notes, "- [ ] not ours\n")

    def test_add_gist_without_its_file_fails(self):
        note = self.github.create(DESCRIPTION, "- [ ] x\n", file="NOTES.md")

        err = self.fail_with("add", "Work", "new")

        self.assertIn(f"{self.url(note)} has no file todo.md", err)


class MigrateTest(TodoNoteTest):
    def old(self, name, *lines, is_archived=False, title=None, **fields):
        """A gist as older versions wrote it."""
        archived = ["**Archived:** the whole note is done.", ""] if is_archived else []
        header = [f"# {title or name}", "", "Updated 2025-01-02 03:04 UTC by someone", "", *archived]
        return self.github.create(f"todo-note: {name}", "\n".join([*header, *lines]) + "\n", **fields)

    def old_index(self):
        return self.github.create("todo-note index", "# TODO notes\n\nNo open notes.\n", file="todo-index.md")

    def note_body(self, name):
        """What stands below the status line of the note."""
        return re.search(
            rf"(?ms)^### {re.escape(name)}\n\n\*\*.*?\n\n(.*?)\n*(?=^##+ |^</details>|\Z)", self.text()
        )[1]

    def pointer(self, name, target, extra="", **fields):
        """A gist that older versions merged into the target."""
        return self.github.create(
            f"todo-note merged: {name}", f"Moved to {self.url(target)}\n{extra}", **fields
        )

    def index_pointer(self, target):
        """A duplicate index that older versions merged into the target."""
        return self.pointer("index", target, file="todo-index.md")

    def forbid_writes(self):
        self.github.before_every_push = lambda: self.fail("it pushed")

    def test_dry_run_lists_notes_per_repo_and_writes_nothing(self):
        self.old("Dewglass: Fix", "- [ ] a")
        self.old("dewglass: Art", "- [x] b", is_archived=True)
        self.old("scripts-common: Lint", "- [ ] c")
        self.old("Fix the bug: retry", "- [ ] d")
        self.old("Plain", "- [ ] e")
        self.old_index()
        self.github.create("todo-note merged: Plain", "Moved to https://example.test\n")
        before = self.github.published()
        self.forbid_writes()

        out = self.succeed("migrate", "--dry-run")

        self.assertEqual(
            out,
            "Dewglass (2)\n  Dewglass: Fix (1 open)\n  dewglass: Art (archived)\n"
            "General (2)\n  Fix the bug: retry (1 open)\n  Plain (1 open)\n"
            "scripts-common (1)\n  scripts-common: Lint (1 open)\n"
            "5 notes in 3 repos from 5 old gists: 4 open, 1 archived\n"
            "1 gists that were merged into another one before are left alone\n"
            "dry run: nothing was written\n",
        )
        self.assertEqual(self.github.published(), before)

    def test_migrate_copies_every_note_in_one_write_and_keeps_the_old_gists(self):
        self.old("web: One", "- [ ] a", "- [x] b")
        self.old("web: Two", "- [x] c", is_archived=True)
        self.old("Three", "- [ ] d")
        self.old_index()
        before = self.github.published()
        old_ids = set(self.github.gists)
        pushes = []
        self.github.before_every_push = lambda: pushes.append(1)

        self.succeed("migrate")

        self.assertEqual(len(pushes), 1)
        self.assertRegex(
            self.text(),
            r"## General\n\n### Three\n\n\*\*1 open\*\* · Updated 2025.+\n\n- \[ \] d\n\n"
            r"## web\n\n### web: One\n\n\*\*1 open\*\* · .+\n\n- \[ \] a\n- \[x\] b\n\n"
            r"<details><summary>Done \(1\)</summary>\n\n### web: Two\n\n\*\*archived 2026-03-04\*\* · .+\n\n"
            r"- \[x\] c\n",
        )
        new = self.only_gist()
        self.assertEqual(set(self.github.gists) - {new}, old_ids)
        self.assertIn(before[before.index("rival") :].strip(), self.github.published())

    def test_migrate_carries_over_everything_in_a_note(self):
        cases = {
            "nested": (("- [ ] a", "  about a", "  - [x] b", "", "plain"),) * 2,
            "headings": (
                ("# One", "## Two", "- [ ] a", "### Three", "###### Six"),
                ("#### One", "#### Two", "- [ ] a", "##### Three", "###### Six"),
            ),
            "code": (("```", "## no heading", "- [ ] no item", "```", "- [ ] a"),) * 2,
            "generated lines": (
                ("**3 open**", "</details><!-- Done -->", "- [ ] a"),
                ("__3 open__", "</details> <!-- Done -->", "- [ ] a"),
            ),
            "generated lines in code": (
                ("```", "### x", "**3 open**", "```", "- [ ] a"),
                ("```", "### x", "__3 open__", "```", "- [ ] a"),
            ),
            "html in an item": (("- [ ] close </details>",), (r"- [ ] close \</details>",)),
        }
        for name, (lines, expected) in cases.items():
            with self.subTest(name):
                self.github.gists.clear()
                self.github.before_every_push = None
                self.old("Work", *lines)

                self.succeed("migrate")

                self.assertTrue(
                    self.text().endswith("by someone\n\n" + "\n".join(expected) + "\n"), self.text()
                )
                self.forbid_writes()
                self.succeed("migrate")
                self.github.before_every_push = None
                self.succeed("migrate", "--delete-old")
                self.assertEqual(list(self.github.gists), [self.only_gist()])

    def test_migrate_keeps_what_a_person_changed_in_the_generated_lines(self):
        self.github.create(
            "todo-note: Work", "# My title\n\nUpdated 2025-01-02 03:04 UTC by me, ask Bob\n\n- [ ] a\n"
        )

        self.succeed("migrate")

        self.assertTrue(self.text().endswith("#### My title\nask Bob\n\n- [ ] a\n"), self.text())

    def test_migrate_again_keeps_what_was_changed_since(self):
        self.old("A", "- [ ] tick", "- [x] untick", "  text")
        self.old("B", "- [x] b", is_archived=True)
        self.old("C", "- [ ] c", is_archived=True)
        self.old("D", "- [ ] d")
        self.succeed("migrate")
        for command in (
            ("done", "A", "1"),
            ("undo", "A", "untick"),
            ("add", "A", "new"),
            ("undo", "B", "b"),
            ("archive", "D"),
        ):
            self.succeed(*command)
        before = self.text()
        self.now = NOW + timedelta(days=30)
        self.forbid_writes()

        self.succeed("migrate")

        self.assertEqual(self.text(), before)
        self.assertIn(f"### C\n\n**archived {day(0)}**", before)

    def test_migrate_open_item_added_to_the_old_note_reopens_the_archived_one(self):
        old = self.old("Work", "- [ ] a")
        self.succeed("migrate")
        self.succeed("archive", "Work")
        self.github.append(old, "- [ ] late")

        self.succeed("migrate")

        self.assertIn("**2 open**", self.text())

    def test_migrate_same_name_twice_merges_into_one_note(self):
        self.old("Web: Work", "- [ ] a", "- [x] b", "one", is_archived=True)
        self.old("web: work", "- [x] a", "- [ ] b", "two", "- [ ] c", created_at="2026-01-02T00:00:00Z")

        self.succeed("migrate", "--delete-old")

        self.assertEqual(self.github.items(self.only_gist()), ["- [x] a", "- [x] b", "- [ ] c"])
        self.assertEqual(self.text().count("### "), 1)
        self.assertIn("## Web\n\n### Web: Work\n\n**1 open**", self.text())
        self.assertIn("one\n\ntwo", self.text())
        self.assertEqual(len(self.github.gists), 1)

    def test_migrate_rival_write_is_kept_and_nothing_is_added_twice(self):
        gist = self.note("- [ ] mine", name="Other")
        self.old("Work", "- [ ] a")
        self.github.before_push.append(
            lambda: self.github.write(gist, gist_text(note_text("- [ ] rival", name="Other")))
        )

        self.succeed("migrate")

        self.assertCountEqual(self.github.items(gist), ["- [ ] rival", "- [ ] a"])

    def test_migrate_unreadable_gists_are_reported_and_do_not_stop_the_others(self):
        no_file = self.old("No file", "- [ ] x", file="NOTES.md")
        blank = self.github.create("todo-note: Blank", "\n")
        binary = self.old("Binary", "- [ ] x")
        broken = self.old("Broken", "- [ ] x")
        good = self.old("Good", "- [ ] a")
        index = self.old_index()
        with mock.patch.object(Path, "write_text", lambda path, text, **_: path.write_bytes(b"- [ ] \xff\n")):
            self.github.write(binary, "")
        (self.root / f"{broken}.git" / "HEAD").unlink()

        code, out, err = self.run_cli("migrate", "--delete-old")

        self.assertEqual(code, 1)
        self.assertIn("4 old gists were skipped", err)
        for gist, reason in {
            no_file: "has no file todo.md",
            blank: "is empty",
            binary: "is not valid UTF-8",
            broken: "git failed",
        }.items():
            line = next(line for line in out.splitlines() if self.url(gist) + ":" in line)
            self.assertIn(reason, line)
        self.assertIn("deleted 1 old notes, skipped 4 old gists", out)
        self.assertNotIn(good, self.github.gists)
        self.assertIn(index, self.github.gists)
        self.assertEqual(self.github.items(self.only_gist()), ["- [ ] a"])

    def test_migrate_without_old_notes_creates_nothing(self):
        self.succeed("migrate")

        self.assertEqual(self.github.gists, {})

    def test_delete_old_deletes_the_notes_and_then_the_index_only(self):
        first = self.old("web: One", "- [ ] a", "- [x] b")
        second = self.old("Two", "- [x] c", is_archived=True)
        index = self.old_index()
        kept = [
            self.github.create("todo-note", "x\n"),
            self.github.create("todo-note index of mine", "x\n"),
            self.github.create("my todo-note: One", "x\n"),
            self.old("Theirs", "- [ ] x", owner=OTHER_LOGIN),
        ]
        self.succeed("migrate")
        self.succeed("done", "web: One", "a")

        out = self.succeed("migrate", "--delete-old")

        self.assertEqual(self.github.deleted, [first, second, index])
        self.assertEqual(set(self.github.gists), {*kept, self.only_gist()})
        self.assertIn("deleted 2 old notes, skipped 0 old gists", out)
        self.assertNotIn("Theirs", self.text())

    def test_delete_old_skips_a_note_that_is_not_all_in_the_new_gist(self):
        def rewrite(before, after):
            return lambda: self.github.write(self.only_gist(), self.text().replace(before, after))

        cases = {
            "item removed": (rewrite("- [ ] a\n", ""), "'a' is not in the new gist"),
            "tick undone": (rewrite("- [x] b", "- [ ] b"), "'b' is ticked in the old gist but open"),
            "text removed": (rewrite("see PR 5", ""), "the text 'see PR 5' is not in the new gist"),
            "note removed": (rewrite("### Work", "### Else"), "the new gist has no such note"),
            "old one changed": (
                lambda: self.github.append(self.github.described("todo-note: Work")[0], "- [ ] late"),
                "'late' is not in the new gist",
            ),
        }
        for name, (rival, reason) in cases.items():
            with self.subTest(name):
                self.github.gists.clear()
                self.github.deleted.clear()
                work = self.old("Work", "- [ ] a", "- [x] b", "  see PR 5")
                other = self.old("Other", "- [ ] z", created_at="2026-01-02T00:00:00Z")
                index = self.old_index()
                # Clones: both old notes, the new gist to copy into, then the old note to check.
                self.github.before_clone[:] = [None, None, None, rival]

                code, out, _ = self.run_cli("migrate", "--delete-old")

                self.assertEqual(code, 1)
                self.assertRegex(out, rf"skipped 'todo-note: Work' \S+: .*{re.escape(reason)}")
                self.assertEqual(self.github.deleted, [other])
                self.assertLessEqual({work, index}, set(self.github.gists))

    def test_delete_old_note_written_during_the_check_is_skipped(self):
        work = self.old("Work", "- [ ] a")
        # The last clone is of the new gist, after the old one was read.
        self.github.before_clone += [None, None, None, lambda: self.github.append(work, "- [ ] late")]

        code, out, _ = self.run_cli("migrate", "--delete-old")

        self.assertEqual(code, 1)
        self.assertIn("someone just changed it", out)
        self.assertEqual(self.github.deleted, [])

    def test_delete_old_tick_undone_in_the_new_gist_is_skipped(self):
        self.old("Work", "- [x] a")
        self.succeed("migrate")
        self.succeed("undo", "Work", "a")

        self.fail_with("migrate", "--delete-old")

        self.assertEqual(self.github.deleted, [])
        self.assertEqual(self.github.items(self.only_gist()), ["- [ ] a"])

    def test_delete_old_gist_with_another_file_is_skipped(self):
        old = self.old("Work", "- [ ] a")
        self.github.write(old, "mine\n", "NOTES.md")

        code, out, _ = self.run_cli("migrate", "--delete-old")

        self.assertEqual(code, 1)
        self.assertIn("other files, which are not copied: NOTES.md", out)
        self.assertEqual(self.github.deleted, [])

    def test_delete_old_note_that_appears_meanwhile_keeps_the_index(self):
        self.old("Work", "- [ ] a")
        index = self.old_index()
        self.github.after_list.append(lambda: self.old("New", "- [ ] n"))

        code, out, _ = self.run_cli("migrate", "--delete-old")

        self.assertEqual(code, 1)
        self.assertIn("skipped 'todo-note: New'", out)
        self.assertIn(index, self.github.gists)

    def test_delete_old_failed_deletion_is_skipped(self):
        self.old("Work", "- [ ] a")
        index = self.old_index()
        self.github.delete_error = "gh: Server Error (HTTP 500)"

        code, out, _ = self.run_cli("migrate", "--delete-old")

        self.assertEqual(code, 1)
        self.assertIn("HTTP 500", out)
        self.assertIn(index, self.github.gists)

    def test_migrate_without_delete_old_only_counts_pointers(self):
        pointer = self.pointer("Work", self.old("Work", "- [ ] a"))

        for options in (["--dry-run"], []):
            with self.subTest(options):
                out = self.succeed("migrate", *options)

                self.assertIn("1 gists that were merged into another one before are left alone", out)
                self.assertEqual(self.github.deleted, [])
                self.assertIn(pointer, self.github.gists)

    def test_delete_old_pointer_to_a_verified_note_goes_before_the_index(self):
        work = self.old("Work", "- [ ] a")
        index = self.old_index()
        pointer = self.pointer("Work", work)

        out = self.succeed("migrate", "--delete-old")

        self.assertEqual(self.github.deleted, [work, pointer, index])
        self.assertIn("deleted 1 old notes, skipped 0 old gists", out)
        self.assertIn("deleted 1 pointers, skipped 0 pointers", out)

    def test_delete_old_pointer_to_a_skipped_note_is_skipped(self):
        work = self.old("Work", "- [ ] a")
        self.github.write(work, "mine\n", "NOTES.md")
        self.pointer("Work", work)
        self.old_index()

        code, out, err = self.run_cli("migrate", "--delete-old")

        self.assertEqual(code, 1)
        self.assertRegex(out, r"skipped 'todo-note merged: Work' \S+: the gist it points to was skipped")
        self.assertIn("deleted 0 old notes, skipped 1 old gists", out)
        self.assertIn("deleted 0 pointers, skipped 1 pointers", out)
        self.assertIn("2 old gists were skipped", err)
        self.assertEqual(self.github.deleted, [])

    def test_delete_old_pointer_to_a_verified_note_that_could_not_be_deleted_is_deleted(self):
        work = self.old("Work", "- [ ] a")
        pointer = self.pointer("Work", work)
        delete = self.github.delete

        def fail_for_the_note(command, gist_id):
            if gist_id == work:
                return subprocess.CompletedProcess(command, 1, "", "gh: Server Error (HTTP 500)")
            return delete(command, gist_id)

        with mock.patch.object(self.github, "delete", fail_for_the_note):
            self.fail_with("migrate", "--delete-old")

        self.assertEqual(self.github.deleted, [pointer])

    def test_delete_old_pointer_to_a_note_deleted_before_needs_the_note_in_the_new_gist(self):
        cases = {
            "in the new gist": ("web: work", True),
            "not in the new gist": ("web: Other", False),
            "in another repo only": ("Work", False),
        }
        for case, (name, is_deleted) in cases.items():
            with self.subTest(case):
                self.github.gists.clear()
                self.github.deleted.clear()
                self.gist(note_text("- [ ] a", name="web: Work"), repo="web")
                target = self.old(name, "- [ ] a")
                pointer = self.pointer(name, target)
                index = self.old_index()
                del self.github.gists[target]

                code, out, _ = self.run_cli("migrate", "--delete-old")

                self.assertEqual(code, 0 if is_deleted else 1)
                self.assertEqual(self.github.deleted, [pointer, index] if is_deleted else [])
                self.assertEqual("the new gist has no such note" in out, not is_deleted)

    def test_delete_old_pointer_without_a_new_gist_is_skipped_and_creates_none(self):
        target = self.old("Work", "- [ ] a")
        pointer = self.pointer("Work", target)
        del self.github.gists[target]

        self.fail_with("migrate", "--delete-old")

        self.assertEqual(list(self.github.gists), [pointer])

    def test_delete_old_pointer_to_a_gist_that_is_no_old_note_is_skipped(self):
        new = self.note("- [ ] a", name="Work")
        theirs = self.old("Work", "- [ ] a", owner=OTHER_LOGIN)
        for case, target in {"the new gist": new, "of another account": theirs}.items():
            with self.subTest(case):
                pointer = self.pointer("Work", target)

                code, out, _ = self.run_cli("migrate", "--delete-old")

                self.assertEqual(code, 1)
                self.assertIn("is not an old note that was checked", out)
                self.assertEqual(self.github.deleted, [])
                del self.github.gists[pointer]

    def test_delete_old_pointer_with_other_content_is_skipped_and_not_copied(self):
        work = self.old("Work", "- [ ] a")
        with_item = self.pointer("Work", work, "- [ ] leftover\n")
        with_file = self.pointer("Work", work)
        self.github.write(with_file, "mine\n", "NOTES.md")
        index = self.old_index()

        code, out, _ = self.run_cli("migrate", "--delete-old")

        self.assertEqual(code, 1)
        self.assertIn(f"{self.url(with_item)}: it holds more than a pointer", out)
        self.assertIn(f"{self.url(with_file)}: it has other files", out)
        self.assertEqual(self.github.deleted, [work])
        self.assertIn(index, self.github.gists)
        self.assertNotIn("leftover", self.text())

    def test_delete_old_pointer_changed_or_renamed_during_the_check_is_skipped(self):
        def rename(pointer):
            self.github.gists[pointer]["description"] = "mine"

        cases = {
            "changed": (lambda pointer: self.github.append(pointer, "- [ ] late"), "someone just changed it"),
            "renamed": (rename, "someone just deleted or renamed it"),
        }
        for case, (rival, reason) in cases.items():
            with self.subTest(case):
                self.github.gists.clear()
                self.note("- [ ] a", name="Work")
                self.github.write(self.only_gist(), gist_text(note_text("- [ ] a"), repo="General"))
                target = self.old("Work", "- [ ] a")
                pointer = self.pointer("Work", target)
                del self.github.gists[target]
                # Clones: the pointer, then the new gist to look for the note.
                self.github.before_clone[:] = [None, lambda rival=rival, pointer=pointer: rival(pointer)]

                code, out, _ = self.run_cli("migrate", "--delete-old")

                self.assertEqual(code, 1)
                self.assertIn(reason, out)
                self.assertEqual(self.github.deleted, [])

    def test_delete_old_chain_of_pointers_is_deleted_from_its_end(self):
        work = self.old("Work", "- [ ] a")
        last = self.pointer("Work", work, created_at="2026-01-03T00:00:00Z")
        middle = self.pointer("Work", last, created_at="2026-01-02T00:00:00Z")
        first = self.pointer("Work", middle, created_at="2026-01-01T00:00:00Z")

        out = self.succeed("migrate", "--delete-old")

        self.assertEqual(self.github.deleted, [work, last, middle, first])
        self.assertIn("deleted 3 pointers, skipped 0 pointers", out)

    def test_delete_old_chain_through_a_skipped_pointer_is_skipped(self):
        work = self.old("Work", "- [ ] a")
        last = self.pointer("Work", work, "- [ ] leftover\n")
        first = self.pointer("Work", last)

        self.fail_with("migrate", "--delete-old")

        self.assertEqual(self.github.deleted, [work])
        self.assertLessEqual({last, first}, set(self.github.gists))

    def test_delete_old_cycle_of_pointers_is_skipped(self):
        self.note("- [ ] a", name="Work")
        first = self.old("Work")
        second = self.pointer("Work", first)
        self.github.gists[first]["description"] = "todo-note merged: Work"
        self.github.write(first, f"Moved to {self.url(second)}\n")

        code, out, _ = self.run_cli("migrate", "--delete-old")

        self.assertEqual(code, 1)
        self.assertIn("it is in a loop of pointers", out)
        self.assertIn("deleted 0 pointers, skipped 2 pointers", out)
        self.assertEqual(self.github.deleted, [])

    def test_delete_old_index_pointer_is_deleted_just_before_the_index(self):
        index = self.old_index()
        index_pointer = self.index_pointer(index)
        work = self.old("Work", "- [ ] a")
        pointer = self.pointer("Work", work)

        out = self.succeed("migrate", "--delete-old")

        self.assertEqual(self.github.deleted, [work, pointer, index_pointer, index])
        self.assertIn("2 gists that were merged into another one before", out)
        self.assertIn("deleted 2 pointers, skipped 0 pointers", out)

    def test_delete_old_index_pointer_whose_index_is_gone_is_deleted(self):
        index = self.old_index()
        index_pointer = self.index_pointer(index)
        del self.github.gists[index]

        self.succeed("migrate", "--delete-old")

        self.assertEqual(self.github.deleted, [index_pointer])

    def test_delete_old_index_pointer_stays_with_the_index_when_a_note_is_skipped(self):
        work = self.old("Work", "- [ ] a")
        self.github.write(work, "mine\n", "NOTES.md")
        index = self.old_index()
        index_pointer = self.index_pointer(index)

        self.fail_with("migrate", "--delete-old")

        self.assertEqual(self.github.deleted, [])
        self.assertLessEqual({index, index_pointer}, set(self.github.gists))

    def test_delete_old_index_pointer_with_other_content_is_skipped_and_keeps_the_index(self):
        cases = {
            "other text": ("todo-index.md", "it holds more than a pointer"),
            "other file": ("NOTES.md", "it has other files"),
        }
        for case, (file, reason) in cases.items():
            with self.subTest(case):
                self.github.gists.clear()
                index = self.old_index()
                index_pointer = self.index_pointer(index)
                self.github.write(index_pointer, f"Moved to {self.url(index)}\nmine\n", file)

                code, out, _ = self.run_cli("migrate", "--delete-old")

                self.assertEqual(code, 1)
                self.assertIn(f"{self.url(index_pointer)}: {reason}", out)
                self.assertIn("deleted 0 pointers, skipped 1 pointers", out)
                self.assertEqual(self.github.deleted, [])

    def test_delete_old_index_pointer_changed_during_the_check_is_skipped(self):
        index = self.old_index()
        index_pointer = self.index_pointer(index)
        require_old = todo_note.require_old

        def change_first(gist):
            self.github.write(index_pointer, "mine\n", "todo-index.md")
            require_old(gist)

        with mock.patch.object(todo_note, "require_old", change_first):
            code, out, _ = self.run_cli("migrate", "--delete-old")

        self.assertEqual(code, 1)
        self.assertIn("someone just changed it", out)
        self.assertEqual(self.github.deleted, [])

    def test_delete_old_index_pointer_of_another_account_is_left_alone(self):
        theirs = self.pointer("index", self.old_index(), file="todo-index.md", owner=OTHER_LOGIN)

        self.succeed("migrate", "--delete-old")

        self.assertEqual(list(self.github.gists), [theirs])

    def test_delete_old_pointer_to_a_note_named_index_needs_the_note_in_the_new_gist(self):
        target = self.old("index", "- [ ] a")
        pointer = self.pointer("index", target)
        index = self.old_index()
        del self.github.gists[target]
        self.note("- [ ] b", name="Work")

        code, out, _ = self.run_cli("migrate", "--delete-old")

        self.assertEqual(code, 1)
        self.assertIn(f"{self.url(pointer)}: the new gist has no such note", out)
        self.assertEqual(self.github.deleted, [])
        self.assertIn(index, self.github.gists)

    def test_dry_run_and_delete_old_exclude_each_other(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            todo_note.main(["migrate", "--dry-run", "--delete-old"])


class PrivacyTest(TodoNoteTest):
    def setUp(self):
        super().setUp()
        home = self.root / "home"
        directory = home / PRIVATE_DIRECTORY
        directory.mkdir(parents=True)
        self.enterContext(mock.patch.dict(os.environ, {"HOME": str(home)}))
        self.enterContext(contextlib.chdir(directory))

    def updated_lines(self):
        """The one of the gist, which it is created with, and the one of the note."""
        lines = self.github.published().splitlines()
        return [line[line.index("Updated ") :] for line in lines if re.match(r"\+(\*\*.+ · )?Updated ", line)]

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

        gist_line, note_line = self.updated_lines()
        self.assertRegex(gist_line, rf"\A{UPDATED_LINE}\Z")
        self.assertRegex(note_line, rf"\A{UPDATED_LINE}\Z")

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

                self.assertEqual(self.agents(), [todo_note.UNNAMED_AGENT] * 2)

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
                self.github.gists.clear()
                note = self.note("- [ ] old", name=name)

                self.succeed("add", name, "new")

                self.assertEqual(self.github.items(note), ["- [ ] old", "- [ ] new"])


if __name__ == "__main__":
    unittest.main()
