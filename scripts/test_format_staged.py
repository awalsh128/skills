"""Tests for format-staged.sh with fake ruff, prettier and node.

Run: python3 -m unittest discover -s scripts
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "format-staged.sh"
BASH = shutil.which("bash")
# Only these system tools go on PATH, so a ruff installed on the machine never leaks into a test. dirname,
# readlink and date are for the vendored scripts-common modules the hook sources.
SYSTEM_TOOLS = ["git", "sed", "awk", "mktemp", "cmp", "nice", "cat", "grep", "rm", "tr"]
SYSTEM_TOOLS += ["dirname", "readlink", "date"]
RUFF_PIN = "0.8.4"
REJECT_DASH_ARGS = 'for arg in "$@"; do case "$arg" in %s) ;; -*) exit 2 ;; esac; done\n'
LINT_FINDING = "F401 `os` imported but unused"
# A fake ruff check body: like ruff, it prints findings to stdout and exits 1.
LINT_IMPORT_OS = f"if grep -q 'import os'; then echo '{LINT_FINDING}'; exit 1; fi"


class FormatStagedTest(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.tmp = Path(temp_dir.name)
        self.repo = self.tmp / "repo"
        self.bin = self.tmp / "bin"
        self.system = self.tmp / "system"
        self.calls = self.tmp / "calls"
        self.version_calls = self.tmp / "version-calls"
        for directory in (self.repo, self.bin, self.system):
            directory.mkdir()
        for name in SYSTEM_TOOLS:
            os.symlink(shutil.which(name), self.system / name)
        self.fake("node", "")
        self.git("init", "-q")
        self.write("requirements.txt", f"ruff=={RUFF_PIN}\n")

    def git(self, *args):
        identity = ["-c", "user.name=test", "-c", "user.email=test@example.com"]
        subprocess.run(["git", *identity, *args], cwd=self.repo, check=True, capture_output=True)

    def write(self, path, content):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def stage(self, path, content, force=False):
        self.write(path, content)
        self.git("add", *(["-f"] if force else []), "--", path)

    def fake(self, name, body, directory=None):
        directory = directory or self.bin
        directory.mkdir(parents=True, exist_ok=True)
        script = directory / name
        script.write_text(f'#!/bin/sh\necho {name} >> "$CALLS"\n{body}\n')
        script.chmod(0o755)

    def fake_ruff(self, format_body="cat", check_body="exit 0", version=RUFF_PIN):
        version_body = f'echo version >> "{self.version_calls}"; echo "ruff {version}"; exit 0'
        accepted = REJECT_DASH_ARGS % "--quiet | --force-exclude | --stdin-filename=* | -"
        subcommands = f'case "$1" in\ncheck) {check_body} ;;\nformat) {format_body} ;;\n*) exit 2 ;;\nesac'
        self.fake("ruff", f'if [ "$1" = --version ]; then {version_body}; fi\n{accepted}{subcommands}')

    def fake_prettier(self, format_body="echo reformatted"):
        accepted = REJECT_DASH_ARGS % "--file-info=* | --stdin-filepath=*"
        info = 'case "$1" in --file-info=*) echo \'{"inferredParser": "json"}\'; exit 0 ;; esac'
        self.fake("prettier", f"{accepted}{info}\n{format_body}", self.repo / "node_modules" / ".bin")

    def run_hook(self):
        env = {
            "PATH": f"{self.bin}{os.pathsep}{self.system}",
            "CALLS": str(self.calls),
            "HOME": str(self.tmp),
        }
        return subprocess.run([BASH, str(SCRIPT)], cwd=self.repo, env=env, capture_output=True, text=True)

    def called(self):
        return self.calls.read_text().split() if self.calls.exists() else []

    def staged(self, path):
        result = subprocess.run(
            ["git", "show", f":{path}"], cwd=self.repo, check=True, capture_output=True, text=True
        )
        return result.stdout

    def test_unformatted_python_file_exits_1_and_names_it(self):
        self.fake_ruff(format_body="echo 'x = 1'")
        self.stage("bad.py", "x=1\n")

        result = self.run_hook()

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("pre-commit: these staged files are not formatted:", result.stderr)
        self.assertIn("  bad.py", result.stderr)

    def test_python_file_without_ruff_on_path_exits_1_with_ruff_missing(self):
        self.stage("app.py", "x = 1\n")

        result = self.run_hook()

        self.assertEqual(result.returncode, 1)
        self.assertIn("pre-commit: ruff is not on PATH; install it", result.stderr)
        self.assertIn("pip install -r requirements.txt in a venv on PATH", result.stderr)
        self.assertNotIn("apt", result.stderr)

    def test_typescript_file_without_prettier_exits_1_with_prettier_missing(self):
        self.stage("app.ts", "const x = 1;\n")

        result = self.run_hook()

        self.assertEqual(result.returncode, 1)
        self.assertIn("pre-commit: Prettier is missing; run npm install", result.stderr)

    def test_json_file_flagged_by_prettier_exits_1_and_names_it(self):
        self.fake_prettier(format_body="echo formatted-differently")
        self.stage("evals/evals.json", '{"a":1}\n')

        result = self.run_hook()

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("  evals/evals.json", result.stderr)

    def test_eval_input_files_exit_0_without_calling_ruff(self):
        self.fake_ruff()
        self.stage("evals/files/a.py", "x=1\n")
        self.stage("skills/x/y/evals/files/b.py", "x=1\n")

        result = self.run_hook()

        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(self.called(), [])

    def test_gitignored_tracked_file_exits_0_without_calling_formatter(self):
        self.fake_ruff()
        self.fake_prettier()
        self.stage(".gitignore", "ignored.ts\n")
        self.stage("ignored.ts", "const x=1\n", force=True)
        self.git("commit", "-qm", "track ignored file")
        self.stage("ignored.ts", "const   y=2\n", force=True)

        result = self.run_hook()

        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(self.called(), [])

    def test_ruff_version_differing_from_pin_exits_1_with_pin_message(self):
        self.fake_ruff(version="0.9.0")
        self.stage("app.py", "x = 1\n")

        result = self.run_hook()

        self.assertEqual(result.returncode, 1)
        self.assertIn(f"requirements.txt pins ruff {RUFF_PIN}", result.stderr)

    def test_clean_python_file_with_matching_ruff_exits_0(self):
        self.fake_ruff()
        self.stage("app.py", "x = 1\n")

        result = self.run_hook()

        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(self.called(), ["ruff", "ruff", "ruff"])

    def test_clean_python_file_with_newline_in_name_exits_0(self):
        self.fake_ruff()
        self.stage("foo\nbar.py", "x = 1\n")

        result = self.run_hook()

        self.assertEqual((result.returncode, result.stderr), (0, ""))

    def test_unformatted_non_ascii_python_file_exits_1_and_names_it(self):
        self.fake_ruff(format_body="echo 'x = 1'")
        self.stage("café.py", "x=1\n")

        result = self.run_hook()

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("  café.py", result.stderr)

    def test_python_file_with_lint_finding_exits_1_with_ruff_output_on_stderr(self):
        self.fake_ruff(check_body=LINT_IMPORT_OS)
        self.stage("app.py", "import os\n")

        result = self.run_hook()

        self.assertEqual((result.returncode, result.stdout), (1, ""), result.stderr)
        self.assertIn(LINT_FINDING, result.stderr)
        self.assertNotIn("not formatted", result.stderr)

    def test_lint_finding_and_unformatted_file_are_both_reported(self):
        self.fake_ruff(check_body=LINT_IMPORT_OS, format_body="sed 's/x=1/x = 1/'")
        self.stage("a_lint.py", "import os\n")
        self.stage("b_format.py", "x=1\n")

        result = self.run_hook()

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(LINT_FINDING, result.stderr)
        self.assertIn("  b_format.py\n", result.stderr)
        self.assertNotIn("  a_lint.py\n", result.stderr)

    def test_lint_finding_that_breaks_the_formatter_does_not_hide_later_files(self):
        self.fake_ruff(check_body=LINT_IMPORT_OS, format_body="grep -q import && exit 2; echo 'x = 1'")
        self.stage("a_syntax.py", "import os (\n")
        self.stage("b_format.py", "x=1\n")

        result = self.run_hook()

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(LINT_FINDING, result.stderr)
        self.assertIn("  b_format.py\n", result.stderr)

    def test_ruff_check_error_exits_1_and_names_the_file(self):
        self.fake_ruff(check_body="exit 2")
        self.stage("app.py", "x = 1\n")

        result = self.run_hook()

        self.assertEqual(result.returncode, 1)
        self.assertIn("pre-commit: ruff check failed on app.py", result.stderr)

    def test_lint_reads_staged_content_not_working_copy(self):
        self.fake_ruff(check_body=LINT_IMPORT_OS)
        self.stage("app.py", "x = 1\n")
        self.write("app.py", "import os\n")

        result = self.run_hook()

        self.assertEqual((result.returncode, result.stderr), (0, ""))

    def test_two_python_files_check_ruff_version_once(self):
        self.fake_ruff()
        self.stage("a.py", "x = 1\n")
        self.stage("b.py", "y = 2\n")

        result = self.run_hook()

        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(self.version_calls.read_text().split(), ["version"])

    def test_partly_staged_python_file_keeps_index_and_working_copy(self):
        self.fake_ruff()
        self.stage("app.py", "x = 1\n")
        self.write("app.py", "x = 1\ny = 2\n")

        result = self.run_hook()

        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(self.staged("app.py"), "x = 1\n")
        self.assertEqual((self.repo / "app.py").read_text(), "x = 1\ny = 2\n")

    def test_nested_eval_input_is_skipped_but_other_eval_json_is_formatted(self):
        self.fake_ruff()
        self.fake_prettier()
        self.stage("skills/x/evals/a/files/b.py", "x=1\n")
        self.stage("skills/x/y/evals/evals.json", '{"a":1}\n')

        result = self.run_hook()

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("  skills/x/y/evals/evals.json", result.stderr)
        self.assertNotIn("b.py", result.stderr)
        self.assertEqual(self.called(), ["prettier", "prettier"])

    def test_unformatted_staged_file_named_dash_n_exits_1_and_names_it(self):
        self.fake_prettier()
        self.stage("-n", "x=1\n")

        result = self.run_hook()

        self.assertEqual((result.returncode, "  -n\n" in result.stderr), (1, True), result.stderr)

    def test_clean_staged_file_named_dash_n_exits_0(self):
        self.fake_prettier(format_body="cat")
        self.stage("-n", "x = 1\n")

        result = self.run_hook()

        self.assertEqual((result.returncode, result.stderr), (0, ""))

    def test_unformatted_file_with_newline_in_name_exits_1_and_lists_whole_name(self):
        self.fake_ruff(format_body="echo 'x = 1'")
        self.stage("foo\nbar.py", "x=1\n")

        result = self.run_hook()

        self.assertEqual((result.returncode, "  foo\nbar.py\n" in result.stderr), (1, True), result.stderr)


if __name__ == "__main__":
    unittest.main()
