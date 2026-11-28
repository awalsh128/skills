"""Tests for skill_audit.py. Run: python3 -m unittest discover -s scripts"""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_audit  # noqa: E402

SKILL_TEXT = "---\nname: demo\ndescription: Use when testing.\n---\nBody.\n"
DISABLE = "1"
REMOVE_DUPLICATE = "1"
KEEP = "2"
DELETE = "3"


class MainTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.skills = self.root / "skills"

    def add_skill(self, folder, text=SKILL_TEXT):
        path = self.skills / folder / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(text)
        return path

    def run_main(self, *args, answers=()):
        """Run the command line against the temporary skills folder, with an empty home folder."""
        argv = ["skill_audit.py", str(self.skills), *args]
        output = io.StringIO()
        with (
            contextlib.chdir(self.root),
            mock.patch.object(sys, "argv", argv),
            mock.patch.dict(os.environ, {"HOME": str(self.root / "home")}),
            mock.patch("builtins.input", side_effect=list(answers)),
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            try:
                code = skill_audit.main()
            except SystemExit as exit_request:
                code = exit_request.code
        return code, output.getvalue()

    def files(self):
        return {p.relative_to(self.root): p.read_text() for p in self.root.rglob("*") if p.is_file()}

    def recorded_actions(self):
        return json.loads((self.root / "skill_audit_actions.json").read_text())["actions"]

    def add_distinct_skills(self, *names):
        for name in names:
            self.add_skill(name, SKILL_TEXT.replace("demo", name))

    def assert_delete_moves_only_the_file(self, relative):
        entry = self.skills / relative
        neighbour = entry.with_name("neighbour.txt")
        entry.parent.mkdir(parents=True)
        entry.write_text("entry")
        neighbour.write_text("stays")

        self.run_main("--write", answers=[DELETE])

        self.assertFalse(entry.exists())
        self.assertTrue(neighbour.exists())
        self.assertEqual((entry.parent / ".trash" / f"{entry.name}.removed").read_text(), "entry")

    def test_main_without_write_disabling_skill_changes_no_files(self):
        self.add_skill("demo")
        before = self.files()

        self.run_main(answers=[DISABLE])

        self.assertEqual(self.files(), before)

    def test_main_without_write_deleting_skill_changes_no_files(self):
        self.add_skill("demo")
        before = self.files()

        self.run_main(answers=[DELETE])

        self.assertEqual(self.files(), before)

    def test_main_without_write_removing_duplicate_changes_no_files(self):
        self.add_skill("first")
        self.add_skill("second")
        before = self.files()

        self.run_main("--days", "0", answers=[REMOVE_DUPLICATE, KEEP])

        self.assertEqual(self.files(), before)

    def test_main_with_write_deleting_skill_moves_it_to_trash_and_records_undo(self):
        skill = self.add_skill("demo")

        self.run_main("--write", answers=[DELETE])

        self.assertFalse(skill.exists())
        self.assertTrue((self.skills / ".trash" / "demo" / "SKILL.md").exists())
        self.assertTrue((self.root / "skill_audit_actions.json").exists())

    def test_main_with_write_removing_duplicate_keeps_first_copy(self):
        first = self.add_skill("first")
        second = self.add_skill("second")

        self.run_main("--days", "0", "--write", answers=[REMOVE_DUPLICATE, KEEP])

        self.assertTrue(first.exists())
        self.assertFalse(second.exists())

    def test_main_budget_warns_only_when_always_on_tokens_exceed_it(self):
        # "a: " plus 37 characters is 40 characters, estimated at 10 tokens.
        self.add_skill("a", f"---\nname: a\ndescription: {'x' * 37}\n---\n")
        for case, budget, warns in (("below", 9, True), ("at", 10, False), ("above", 11, False)):
            with self.subTest(case):
                _, output = self.run_main("--ci", "--days", "0", "--budget", str(budget))

                self.assertEqual("BUDGET EXCEEDED" in output, warns)

    def test_main_ci_with_json_writes_report_and_keeps_exit_code(self):
        self.add_skill("first")
        self.add_skill("second")

        code, _ = self.run_main("--ci", "--days", "0", "--json", "report.json")

        report = json.loads((self.root / "report.json").read_text())
        self.assertEqual(report["total_skills"], 2)
        self.assertEqual(code, 1)

    def test_main_with_write_skipping_the_rest_records_changes_already_made(self):
        self.add_distinct_skills("first", "second")

        self.run_main("--write", answers=[DELETE, "0"])

        self.assertEqual(len(self.recorded_actions()), 1)

    def test_main_with_write_interrupted_records_changes_already_made(self):
        self.add_distinct_skills("first", "second")

        with self.assertRaises(KeyboardInterrupt):
            self.run_main("--write", answers=[DELETE, KeyboardInterrupt])

        self.assertEqual(len(self.recorded_actions()), 1)

    def test_main_with_write_second_run_keeps_earlier_undo_record(self):
        self.add_skill("first", SKILL_TEXT.replace("demo", "first"))
        self.run_main("--write", answers=[DELETE])
        self.add_skill("second", SKILL_TEXT.replace("demo", "second"))

        self.run_main("--write", answers=[DELETE])

        self.assertEqual([a["detail"] for a in self.recorded_actions()], ["first", "second"])

    def test_main_with_write_deleting_agent_file_moves_only_that_file(self):
        self.assert_delete_moves_only_the_file("project/AGENTS.md")

    def test_main_with_write_deleting_rule_moves_only_that_file(self):
        self.assert_delete_moves_only_the_file("rules/style/naming.md")

    def test_main_with_write_removing_deleted_skill_again_keeps_trashed_copy(self):
        self.add_skill("first")
        self.add_skill("second")

        # Keep "first", delete "second" as never used, then also remove it as the duplicate.
        self.run_main("--write", answers=[KEEP, DELETE, REMOVE_DUPLICATE, KEEP])

        self.assertTrue((self.skills / ".trash" / "second" / "SKILL.md").exists())
        self.assertEqual(len(self.recorded_actions()), 1)

    def test_main_with_write_deleting_same_folder_name_keeps_both_copies(self):
        self.add_skill("demo", SKILL_TEXT)
        self.run_main("--write", answers=[DELETE])
        self.add_skill("demo", SKILL_TEXT + "Newer.\n")

        self.run_main("--write", answers=[DELETE])

        trash = self.skills / ".trash"
        self.assertEqual((trash / "demo" / "SKILL.md").read_text(), SKILL_TEXT)
        self.assertEqual((trash / "demo.2" / "SKILL.md").read_text(), SKILL_TEXT + "Newer.\n")

    def test_main_scan_ignores_trashed_skills(self):
        self.add_skill(".trash/demo")
        self.add_skill("demo")

        code, _ = self.run_main("--ci", "--days", "0", "--json", "report.json")

        report = json.loads((self.root / "report.json").read_text())
        self.assertEqual(report["total_skills"], 1)
        self.assertEqual(code, 0)

    def test_main_never_used_skills_with_no_always_on_tokens_reports_them(self):
        # A one-letter name with no description is estimated at 0 tokens.
        self.add_skill("a", "Body.\n")

        code, output = self.run_main(answers=[KEEP])

        self.assertEqual(code, 0)
        self.assertIn("disable 1 never-used skills", output)

    def test_main_zero_budget_warns_without_crashing(self):
        self.add_skill("demo")

        code, output = self.run_main("--ci", "--days", "0", "--budget", "0")

        self.assertEqual(code, 1)
        self.assertIn("BUDGET EXCEEDED", output)


if __name__ == "__main__":
    unittest.main()
