"""Tests for cleanup_branches.py against throwaway repos and a fake gh.

Run: python3 -m unittest discover -s skills/github/cleanup-branches/scripts
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "cleanup_branches.py"
ME = "me@example.test"
OTHER = "other@example.test"
SLUG = "me/demo"
URL = f"git@github.com:{SLUG}.git"

SECRET = "ghp_SECRET"
SECRET_URLS = {
    "password": f"https://x-access-token:{SECRET}@mirror.example.test/me/demo",
    "token as user": f"https://{SECRET}@mirror.example.test/me/demo",
    "at sign in password": f"https://me:p@{SECRET}@mirror.example.test/me/demo",
    "scp-like": f"{SECRET}@mirror.example.test:me/demo",
    "query": f"https://mirror.example.test/me/demo?{SECRET}",
    "scp-like query": f"mirror.example.test:me/demo?token={SECRET}",
}

FAKE_GH = """#!{python}
import json, os, sys
data = json.load(open(os.environ["FAKE_GH_DATA"]))
endpoint = sys.argv[-1]
if endpoint not in data:
    sys.exit("fake gh: no answer for " + endpoint)
print(json.dumps(data[endpoint]))
"""

# Stands in for ssh: whatever the host, the remote command runs against the local bare repo.
FAKE_SSH = """#!/bin/sh
for last; do :; done
exec ${{last%% *}} '{origin}'
"""


def pull(number, ref, sha, state="closed", merged=True, repo=SLUG, base="main", author="me"):
    return {
        "number": number,
        "state": state,
        "merged_at": "2026-01-01T00:00:00Z" if merged else None,
        "user": {"login": author},
        "head": {"ref": ref, "sha": sha, "repo": {"full_name": repo}},
        "base": {"ref": base},
    }


class World:
    """A clone of github.com/me/demo, with a fake ssh serving a local bare repo as origin."""

    def __init__(self, root: Path):
        self.root = root
        self.repos = root / "repos"
        self.clone = self.repos / "demo"
        self.origin = root / "origin.git"
        self.log = root / "deletions.log"
        self.pulls = []
        self.owner = "me"
        self.slug = SLUG  # the repository gh knows about
        self.failing_endpoint = None
        gh = root / "bin/gh"
        gh.parent.mkdir()
        gh.write_text(FAKE_GH.format(python=sys.executable))
        gh.chmod(0o755)
        ssh = root / "bin/fake-ssh"
        ssh.write_text(FAKE_SSH.format(origin=self.origin))
        ssh.chmod(0o755)
        self.env = {
            "PATH": f"{gh.parent}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(root),
            "GIT_CONFIG_NOSYSTEM": "1",
            "FAKE_GH_DATA": str(root / "gh.json"),
            "GIT_SSH": str(ssh),
            "GIT_SSH_VARIANT": "ssh",
            "GIT_ALLOW_PROTOCOL": "ssh",  # nothing can reach the network
        }
        self.git("init", "--bare", "-b", "main", str(self.origin), cwd=root)
        self.git("init", "-b", "main", str(self.clone), cwd=root)
        self.git("config", "user.email", ME)
        self.git("config", "user.name", "Me")
        self.git("remote", "add", "origin", URL)
        self.commit("base")
        self.git("push", "origin", "main")

    def git(self, *args, cwd=None):
        result = subprocess.run(
            ["git", *args], cwd=cwd or self.clone, env=self.env, check=True, capture_output=True, text=True
        )
        return result.stdout.strip()

    def commit(self, name, author=ME):
        (self.clone / name).write_text(f"{name}\n")
        self.git("add", name)
        self.git("commit", "-m", name, f"--author=A <{author}>")
        return self.git("rev-parse", "HEAD")

    def branch(self, name, author=ME, push=True):
        """A branch from main with one commit, optionally pushed."""
        self.git("switch", "-c", name, "main")
        sha = self.commit(name.replace("/", "_"), author)
        if push:
            self.git("push", "origin", name)
        self.git("switch", "main")
        return sha

    def local_branches(self):
        return set(self.git("for-each-ref", "--format=%(refname:short)", "refs/heads").split())

    def origin_branches(self):
        listing = self.git("for-each-ref", "--format=%(refname:short)", "refs/heads", cwd=self.origin)
        return set(listing.split())

    def run(self, *args, path=None):
        answers = {
            "user": {"login": "me", "id": 1, "email": None},
            f"repos/{self.slug}": {
                "full_name": self.slug,
                "default_branch": "main",
                "owner": {"login": self.owner},
            },
            f"repos/{self.slug}/pulls?state=all&per_page=100": [[item] for item in self.pulls],
        }
        answers.pop(self.failing_endpoint, None)
        Path(self.env["FAKE_GH_DATA"]).write_text(json.dumps(answers))
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(path or self.clone), "--log", str(self.log), *args],
            env=self.env,
            capture_output=True,
            text=True,
        )


class CleanupTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.world = World(Path(directory.name).resolve())

    def squash_merged(self, name, **pull_fields):
        sha = self.world.branch(name)
        self.world.pulls.append(pull(len(self.world.pulls) + 1, name, sha, **pull_fields))
        return sha

    def assert_both_kept(self, name):
        self.assertIn(name, self.world.local_branches())
        self.assertIn(name, self.world.origin_branches())

    def assert_both_deleted(self, name):
        self.assertNotIn(name, self.world.local_branches())
        self.assertNotIn(name, self.world.origin_branches())

    def test_run_without_apply_deletes_nothing(self):
        self.squash_merged("feat")

        result = self.world.run()

        self.assertIn("would delete: local feat", result.stdout)
        self.assert_both_kept("feat")
        self.assertFalse(self.world.log.exists())

    def test_apply_merged_pr_deletes_both_and_logs_restorable_sha(self):
        sha = self.squash_merged("feat")

        result = self.world.run("--apply")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assert_both_deleted("feat")
        entries = [json.loads(line) for line in self.world.log.read_text().splitlines()]
        self.assertEqual({(e["scope"], e["sha"]) for e in entries}, {("local", sha), ("origin", sha)})
        self.assertEqual(self.world.git("rev-parse", f"refs/cleanup-branches/{sha}"), sha)

    def test_apply_tip_in_default_branch_deletes(self):
        self.world.git("branch", "old", "main")
        self.world.git("push", "origin", "old")

        self.world.run("--apply")

        self.assert_both_deleted("old")

    def test_apply_empty_local_branch_at_someone_elses_commit_deletes(self):
        # Regression: an empty local branch whose tip someone else authored was kept, 2026-12-19.
        self.world.commit("theirs", OTHER)
        self.world.git("push", "origin", "main")
        self.world.git("branch", "old", "main")

        result = self.world.run("--apply")

        self.assertNotIn("old", self.world.local_branches())
        self.assertIn("deleted: local old", result.stdout)

    def test_apply_empty_origin_branch_at_someone_elses_commit_keeps(self):
        self.world.commit("theirs", OTHER)
        self.world.git("push", "origin", "main", "main:old")

        result = self.world.run("--apply")

        self.assertIn("old", self.world.origin_branches())
        self.assertIn("kept: origin old", result.stdout)

    def test_apply_empty_local_branch_in_worktree_keeps(self):
        self.world.commit("theirs", OTHER)
        self.world.git("push", "origin", "main")
        self.world.git("worktree", "add", "-b", "old", str(self.world.root / "tree"), "main")

        self.world.run("--apply")

        self.assertIn("old", self.world.local_branches())

    def test_apply_cherry_picked_patch_deletes(self):
        sha = self.world.branch("feat")
        self.world.commit("unrelated")
        self.world.git("cherry-pick", sha)
        self.world.git("push", "origin", "main")

        self.world.run("--apply")

        self.assert_both_deleted("feat")

    def test_apply_merge_commit_beside_picked_patches_keeps(self):
        sha = self.world.branch("feat", push=False)
        self.world.branch("side", push=False)
        self.world.git("switch", "feat")
        self.world.git("merge", "--no-ff", "side", "-m", "merge side")
        self.world.git("push", "origin", "feat")
        self.world.git("switch", "main")
        self.world.commit("unrelated")
        self.world.git("cherry-pick", sha, "side")
        self.world.git("push", "origin", "main")

        self.world.run("--apply")

        self.assert_both_kept("feat")

    def test_apply_unproven_merge_keeps(self):
        cases = {
            "no PR": None,
            "closed PR": {"merged": False},
            "fork's same-named head": {"repo": "someone/demo"},
            "merged into a feature branch": {"base": "other-feature"},
            "merged into an archive branch": {"base": "archive/old"},
        }
        shas = {case: self.world.branch(f"feat{number}") for number, case in enumerate(cases)}
        self.world.pulls = [
            pull(number + 1, f"feat{number}", shas[case], **fields)
            for number, (case, fields) in enumerate(cases.items())
            if fields is not None
        ]

        result = self.world.run("--apply")

        for number, case in enumerate(cases):
            with self.subTest(case):
                self.assert_both_kept(f"feat{number}")
                self.assertIn(f"leftover: local feat{number}", result.stdout)

    def test_apply_branch_moved_past_merged_head_keeps(self):
        self.squash_merged("feat")
        self.world.git("switch", "feat")
        self.world.commit("later")
        self.world.git("push", "origin", "feat")
        self.world.git("switch", "main")

        self.world.run("--apply")

        self.assert_both_kept("feat")

    def test_apply_protected_names_keeps(self):
        names = ["develop", "main-2", "staging-2", "release/1", "v2", "1.x", "dependabot/a", "_reserve/a"]
        for name in names:
            self.squash_merged(name)

        self.world.run("--apply")

        for name in names:
            with self.subTest(name):
                self.assert_both_kept(name)

    def test_apply_archive_branch_with_tip_in_default_branch_keeps(self):
        self.world.git("branch", "archive/v1", "main")
        self.world.git("push", "origin", "archive/v1")

        self.world.run("--apply")

        self.assert_both_kept("archive/v1")

    def test_apply_approved_archive_branch_keeps(self):
        sha = self.world.branch("archive/v1")
        approvals = ["--approved", f"local:archive/v1@{sha}", "--approved", f"origin:archive/v1@{sha}"]

        self.world.run("--apply", *approvals)

        self.assert_both_kept("archive/v1")

    def test_apply_open_pr_head_or_base_keeps(self):
        for role in ("head", "base"):
            with self.subTest(role):
                name = f"open-{role}"
                sha = self.squash_merged(name)
                head = name if role == "head" else "child"
                base = name if role == "base" else "main"
                self.world.pulls.append(pull(99, head, sha, state="open", merged=False, base=base))

                self.world.run("--apply")

                self.assert_both_kept(name)

    def test_apply_other_authors_commit_anywhere_on_branch_keeps(self):
        self.world.git("switch", "-c", "shared", "main")
        self.world.commit("theirs", OTHER)
        sha = self.world.commit("mine")
        self.world.git("push", "origin", "shared")
        self.world.git("switch", "main")
        self.world.pulls.append(pull(1, "shared", sha))

        self.world.run("--apply")

        self.assert_both_kept("shared")

    def test_apply_pr_opened_by_someone_else_keeps(self):
        self.squash_merged("feat", author="other")

        self.world.run("--apply")

        self.assert_both_kept("feat")

    def test_apply_repo_owned_by_someone_else_deletes_only_local(self):
        self.squash_merged("feat")
        self.world.owner = "org"

        self.world.run("--apply")

        self.assertNotIn("feat", self.world.local_branches())
        self.assertIn("feat", self.world.origin_branches())

    def test_apply_branch_in_clean_worktree_keeps_and_reports_it(self):
        self.squash_merged("feat")
        tree = self.world.root / "tree"
        self.world.git("worktree", "add", str(tree), "feat")

        result = self.world.run("--apply")

        self.assertIn("feat", self.world.local_branches())
        self.assertIn(f"clean worktree with a merged branch: {tree}", result.stdout)

    def test_apply_branch_being_rebased_keeps(self):
        self.squash_merged("feat")
        self.world.git("switch", "feat")
        env = {**self.world.env, "GIT_SEQUENCE_EDITOR": "sed -i 1ibreak"}
        subprocess.run(
            ["git", "rebase", "-i", "main"], cwd=self.world.clone, env=env, check=True, capture_output=True
        )

        self.world.run("--apply")

        self.assertIn("feat", self.world.local_branches())

    def test_run_deleted_worktree_directory_reports_stale_entry(self):
        tree = self.world.root / "gone"
        self.world.git("worktree", "add", "-b", "feat", str(tree))
        (tree / ".git").unlink()

        result = self.world.run()

        self.assertIn(f"stale worktree entry: {tree}", result.stdout)

    def test_apply_origin_moved_after_fetch_keeps_remote_branch(self):
        self.squash_merged("feat")
        # A pre-push hook stands in for someone else pushing between observation and deletion.
        hook = self.world.clone / ".git/hooks/pre-push"
        hook.write_text(f"#!/bin/sh\ngit -C '{self.world.origin}' update-ref refs/heads/feat main\n")
        hook.chmod(0o755)

        result = self.world.run("--apply")

        self.assertEqual(result.returncode, 1)
        self.assertIn("feat", self.world.origin_branches())
        self.assertIn("delete-failed", self.world.log.read_text())

    def test_apply_fetch_failure_skips_repo(self):
        self.squash_merged("feat")
        self.world.origin.rename(self.world.root / "moved.git")

        result = self.world.run("--apply")

        self.assertRegex(result.stdout, "SKIPPED: `git fetch .*failed")
        self.assertIn("feat", self.world.local_branches())

    def test_apply_gh_failure_after_fetch_skips_repo(self):
        self.squash_merged("feat")
        for endpoint in (f"repos/{SLUG}", f"repos/{SLUG}/pulls?state=all&per_page=100"):
            with self.subTest(endpoint):
                self.world.failing_endpoint = endpoint

                result = self.world.run("--apply")

                self.assertRegex(result.stdout, "SKIPPED: `gh api .*failed")
                self.assert_both_kept("feat")

    def test_apply_origin_rewritten_to_another_owner_keeps_remote_branch(self):
        self.squash_merged("feat", repo="org/demo")
        self.world.git("config", "url.git@github.com:org/demo.git.insteadOf", URL)
        self.world.slug = "org/demo"
        self.world.owner = "org"

        result = self.world.run("--apply")

        self.assertIn("org/demo (default main)", result.stdout)
        self.assertNotIn("feat", self.world.local_branches())
        self.assertIn("feat", self.world.origin_branches())

    def test_apply_origin_rewritten_to_non_github_url_skips_repo(self):
        self.squash_merged("feat")
        rewrites = {
            "ssh host alias": "git@gh-work:org/demo.git",
            "ssh mirror": "ssh://git@mirror.example.test/me/demo.git",
            "local path": str(self.world.origin),
        }
        # Lets the local path be fetched, so only the script's own check can stop it.
        self.world.env["GIT_ALLOW_PROTOCOL"] = "ssh:file"
        for case, rewritten in rewrites.items():
            with self.subTest(case):
                self.world.git("config", f"url.{rewritten}.insteadOf", URL)

                result = self.world.run("--apply")

                self.assertIn("SKIPPED: git reaches origin at a URL that is not", result.stdout)
                self.assert_both_kept("feat")
                self.world.git("config", "--remove-section", f"url.{rewritten}")

    def test_run_non_github_url_with_credentials_omits_secret(self):
        rewrites = {
            "userinfo": f"https://x-access-token:{SECRET}@mirror.example.test/",
            "query": f"https://mirror.example.test/?token={SECRET}&path=",
            "unparsable host": f"https://x:{SECRET}@mirror\u2100.example.test/",
        }
        self.world.git("config", "remote.origin.url", "https://github.com/me/demo")
        for case, rewritten in rewrites.items():
            with self.subTest(case):
                self.world.git("config", f"url.{rewritten}.insteadOf", "https://github.com/")

                result = self.world.run("--apply")

                self.assertIn("SKIPPED: git reaches origin at a URL that is not", result.stdout)
                self.assertNotIn(SECRET, result.stdout + result.stderr)
                self.world.git("config", "--remove-section", f"url.{rewritten}")

    def test_apply_fetch_error_with_url_credentials_redacts_them(self):
        ssh = Path(self.world.env["GIT_SSH"])
        for case, url in SECRET_URLS.items():
            with self.subTest(case):
                ssh.write_text(f'#!/bin/sh\necho "fatal: {url!s} refused" >&2\nexit 1\n')

                result = self.world.run("--apply")

                self.assertRegex(result.stdout, "SKIPPED: `git fetch .*failed")
                self.assertIn("mirror.example.test", result.stdout)
                self.assertNotIn(SECRET, result.stdout + result.stderr)

    def test_apply_push_error_with_url_credentials_redacts_output_and_log(self):
        self.squash_merged("feat")
        hook = self.world.clone / ".git/hooks/pre-push"
        urls = " ".join(SECRET_URLS.values())
        hook.write_text(f'#!/bin/sh\necho "{urls}" >&2\nexit 1\n')
        hook.chmod(0o755)

        result = self.world.run("--apply")

        self.assertIn("FAILED: origin feat", result.stdout)
        self.assertNotIn(SECRET, result.stdout + result.stderr + self.world.log.read_text())

    def test_run_github_ssh_url_forms_are_recognised(self):
        urls = [
            "git@github.com:me/demo.git",
            "ssh://git@github.com/me/demo",
            "ssh://git@ssh.github.com:443/me/demo.git",
        ]
        for url in urls:
            with self.subTest(url):
                self.world.git("config", "remote.origin.url", url)

                result = self.world.run()

                self.assertIn(f"{SLUG} (default main)", result.stdout)

    def test_run_github_https_url_is_recognised(self):
        self.world.git("config", "remote.origin.url", "https://github.com/Me/Demo/")

        result = self.world.run()

        # Reaching the fetch shows the URL passed; the fixture blocks https, so it goes no further.
        self.assertIn("SKIPPED: `git fetch ", result.stdout)

    def test_run_directory_with_worktree_beside_repo_processes_once(self):
        self.world.git("worktree", "add", "-b", "feat", str(self.world.repos / "demo-tree"))

        result = self.world.run(path=self.world.repos)

        self.assertEqual(result.stdout.count(f"{SLUG} (default main)"), 1)

    def test_apply_approved_leftover_deletes_only_that_ref(self):
        sha = self.world.branch("feat")

        self.world.run("--apply", "--approved", f"local:feat@{sha}")

        self.assertNotIn("feat", self.world.local_branches())
        self.assertIn("feat", self.world.origin_branches())

    def test_apply_approval_for_another_sha_keeps(self):
        self.world.branch("feat")
        stale = self.world.git("rev-parse", "main")

        self.world.run("--apply", "--approved", f"local:feat@{stale}")

        self.assertIn("feat", self.world.local_branches())


if __name__ == "__main__":
    unittest.main()
