#!/usr/bin/env python3
"""Delete merged git branches, locally and on origin. A dry run unless --apply is given.

Needs git and an authenticated gh. Every deletion is logged with its SHA, and the commit is kept under
refs/cleanup-branches/ in the local repo, before the branch goes.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

GITHUB_HOSTS = {"github.com", "ssh.github.com", "www.github.com"}
PROTECTED_NAMES = {
    *("main", "master", "staging", "develop", "development", "dev", "trunk", "gh-pages"),
    *("production", "prod", "stable", "release", "next"),
}
PROTECTED_PREFIXES = (
    *("dependabot/", "_reserve/", "release/", "release-", "releases/", "stable/", "support/"),
    *("maint/", "maintenance/"),
)
# Never deleted, but unlike a long-lived branch, a merge into one does not prove the work landed.
ARCHIVE_PREFIX = "archive/"
# main-2, staging-2, and version lines such as v2, 1.x or v1.4.
PROTECTED_PATTERN = re.compile(r"(main|master|staging)-\d+|v\d+(\.(\d+|x))*|\d+(\.(\d+|x))+")
GIT_ENV_TO_DROP = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_NAMESPACE")
TIMEOUT_SECONDS = 300
# Free text from git, ssh or a hook, so there is no URL to parse. Each pattern errs towards hiding more.
URL_USERINFO = re.compile(r"(?<=://)\S*@|[^\s'\"/=*]+@")  # in a URL, then scp-like user@host
URL_QUERY = re.compile(r"(://[^\s?#]*)[?#][^\s'\"]*")
QUERY_PARAMETER = re.compile(r"[?&#][\w.-]+=[^\s'\"]*")
LOCAL = "local"
ORIGIN = "origin"


class SkipRepo(Exception):
    """The repo cannot be judged from fresh and complete data, so nothing in it is touched."""


@dataclass(frozen=True)
class Viewer:
    login: str
    emails: frozenset[str]


@dataclass(frozen=True)
class PullRequest:
    number: int
    is_open: bool
    is_merged: bool
    author: str
    head_ref: str
    head_sha: str
    head_repo: str  # lower case, empty when the head repository is gone
    base_ref: str
    base_default: str


@dataclass(frozen=True)
class Worktree:
    path: Path
    branches: frozenset[str]  # checked out, or being rebased or bisected
    is_prunable: bool


@dataclass(frozen=True)
class Repo:
    path: Path
    slug: str  # lower case owner/name
    is_owned: bool
    default_branch: str
    pulls: list[PullRequest]
    worktrees: list[Worktree]


@dataclass(frozen=True)
class Branch:
    scope: str  # LOCAL or ORIGIN
    name: str
    sha: str

    @property
    def token(self) -> str:
        return f"{self.scope}:{self.name}@{self.sha}"


@dataclass(frozen=True)
class Verdict:
    branch: Branch
    kind: str  # "safe", "unmerged" or "kept"
    reason: str


def redact(text: str) -> str:
    """The text without anything that could be a credential in a URL."""
    text = URL_USERINFO.sub("***@", text)
    text = URL_QUERY.sub(r"\1", text)
    return QUERY_PARAMETER.sub("", text)


def run(command: Sequence[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    env = {key: value for key, value in os.environ.items() if key not in GIT_ENV_TO_DROP}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1", GH_PROMPT_DISABLED="1")
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            capture_output=True,
            encoding="utf-8",
            errors="surrogateescape",
            timeout=TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise SkipRepo(f"{command[0]} did not run: {error}") from error
    # Redacted here, so no caller can relay a credential.
    result.stderr = redact(result.stderr)
    return result


def output(command: Sequence[str], cwd: Path | None = None) -> str:
    result = run(command, cwd)
    if result.returncode != 0:
        raise SkipRepo(f"`{' '.join(command)}` failed: {result.stderr.strip()}")
    return result.stdout


def git(repo: Path, *args: str) -> str:
    return output(["git", *args], repo)


def gh_api(endpoint: str, *flags: str):
    text = output(["gh", "api", "--hostname", "github.com", *flags, endpoint])
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise SkipRepo(f"gh api {endpoint} returned invalid JSON") from error


def load_viewer() -> Viewer:
    user = gh_api("user")
    login = user["login"]
    emails = {f"{login}@users.noreply.github.com", f"{user['id']}+{login}@users.noreply.github.com"}
    if user.get("email"):
        emails.add(user["email"])
    return Viewer(login.lower(), frozenset(email.lower() for email in emails))


def configured_emails(repo: Path) -> set[str]:
    emails = set()
    for scope in ((), ("--global",)):
        found = run(["git", "config", *scope, "--get", "user.email"], repo).stdout.strip()
        if found:
            emails.add(found.lower())
    return emails


def parse_github_slug(url: str) -> str | None:
    """owner/name from an https, ssh or scp-like GitHub URL, else None."""
    if "://" not in url:
        host_part, colon, path = url.partition(":")
        if not colon or "/" in host_part:
            return None
        url = f"ssh://{host_part}/{path}"
    try:
        parts = urlsplit(url)
    except ValueError:  # its message can quote the credentials
        return None
    if parts.hostname not in GITHUB_HOSTS:
        return None
    segments = parts.path.strip("/").removesuffix(".git").split("/")
    return "/".join(segments).lower() if len(segments) == 2 else None


def origin_slug(repo: Path) -> str:
    configured = run(["git", "config", "--get-all", "remote.origin.url"], repo).stdout.split()
    if len(configured) != 1:
        raise SkipRepo("needs exactly one origin URL")
    fetch_url = git(repo, "remote", "get-url", "--all", "origin").split()
    if git(repo, "remote", "get-url", "--push", "--all", "origin").split() != fetch_url:
        raise SkipRepo("origin pushes somewhere other than where it fetches from")
    # Git fetches and pushes with the rewritten URL, so only that one says which repository is touched.
    slug = parse_github_slug(fetch_url[0])
    if slug is None:
        # The URL is left out because it may hold credentials.
        hint = "see `git remote get-url origin`"
        raise SkipRepo(f"git reaches origin at a URL that is not a GitHub URL; {hint}")
    return slug


def parse_pull(data: dict, base_default: str) -> PullRequest:
    head_repo = data["head"].get("repo") or {}
    return PullRequest(
        number=data["number"],
        is_open=data["state"] == "open",
        is_merged=bool(data.get("merged_at")),
        author=((data.get("user") or {}).get("login") or "").lower(),
        head_ref=data["head"]["ref"],
        head_sha=data["head"]["sha"],
        head_repo=(head_repo.get("full_name") or "").lower(),
        base_ref=data["base"]["ref"],
        base_default=base_default,
    )


def load_pulls(slug: str, default_branch: str) -> list[PullRequest]:
    pages = gh_api(f"repos/{slug}/pulls?state=all&per_page=100", "--paginate", "--slurp")
    return [parse_pull(data, default_branch) for page in pages for data in page]


def operation_branches(worktree: Path) -> set[str]:
    """Branches a rebase or bisect in this worktree will return to; HEAD is detached meanwhile."""
    git_dir = Path(git(worktree, "rev-parse", "--absolute-git-dir").strip())
    names = set()
    for state_file in ("rebase-merge/head-name", "rebase-apply/head-name", "BISECT_START"):
        path = git_dir / state_file
        if path.is_file():
            names.add(path.read_text(encoding="utf-8").strip().removeprefix("refs/heads/"))
    update_refs = git_dir / "rebase-merge/update-refs"
    if update_refs.is_file():
        lines = update_refs.read_text(encoding="utf-8").splitlines()
        names.update(line.removeprefix("refs/heads/") for line in lines if line.startswith("refs/heads/"))
    return names


def parse_worktree(record: str) -> Worktree:
    fields = dict(line.partition(" ")[::2] for line in record.split("\0") if line)
    path = Path(fields["worktree"])
    branches = set()
    if "branch" in fields:
        branches.add(fields["branch"].removeprefix("refs/heads/"))
    is_prunable = "prunable" in fields
    if not is_prunable and "bare" not in fields and path.is_dir():
        branches |= operation_branches(path)
    return Worktree(path, frozenset(branches), is_prunable)


def load_worktrees(repo: Path) -> list[Worktree]:
    records = git(repo, "worktree", "list", "--porcelain", "-z").split("\0\0")
    return [parse_worktree(record) for record in records if record]


def load_repo(path: Path, viewer: Viewer) -> Repo:
    if git(path, "rev-parse", "--is-shallow-repository").strip() != "false":
        raise SkipRepo("shallow clone, so history is incomplete")
    slug = origin_slug(path)
    # An explicit refspec also covers clones that normally fetch only one branch.
    git(path, "fetch", "--prune", "--no-tags", "origin", "+refs/heads/*:refs/remotes/origin/*")
    info = gh_api(f"repos/{slug}")
    slug = info["full_name"].lower()
    default_branch = info["default_branch"]
    pulls = load_pulls(slug, default_branch)
    parent = info.get("parent")
    if parent:
        pulls += load_pulls(parent["full_name"], parent["default_branch"])
    return Repo(
        path=path,
        slug=slug,
        is_owned=info["owner"]["login"].lower() == viewer.login,
        default_branch=default_branch,
        pulls=pulls,
        worktrees=load_worktrees(path),
    )


def list_scope(repo: Repo, scope: str, prefix: str) -> list[Branch]:
    listing = git(repo.path, "for-each-ref", "--format=%(objectname)%00%(refname)%00%(symref)", prefix)
    rows = [line.split("\0") for line in listing.splitlines()]
    return [Branch(scope, ref.removeprefix(prefix), sha) for sha, ref, symref in rows if not symref]


def list_branches(repo: Repo) -> list[Branch]:
    local = list_scope(repo, LOCAL, "refs/heads/")
    return local + list_scope(repo, ORIGIN, "refs/remotes/origin/")


def is_long_lived(name: str, default_branch: str) -> bool:
    lowered = name.lower()
    return (
        name == default_branch
        or lowered in PROTECTED_NAMES
        or lowered.startswith(PROTECTED_PREFIXES)
        or PROTECTED_PATTERN.fullmatch(lowered) is not None
    )


def protection(repo: Repo, branch: Branch) -> str | None:
    """Why this branch is never deleted, even with approval."""
    is_archive = branch.name.lower().startswith(ARCHIVE_PREFIX)
    if is_archive or is_long_lived(branch.name, repo.default_branch):
        return "long-lived or reserved name"
    for pull in repo.pulls:
        if pull.is_open and branch.name in (pull.head_ref, pull.base_ref):
            return f"head or base of open PR #{pull.number}"
    if branch.scope == LOCAL and any(branch.name in tree.branches for tree in repo.worktrees):
        return "checked out in a worktree"
    if branch.scope == ORIGIN and not repo.is_owned:
        return "origin is not owned by you"
    return None


def own_pulls(repo: Repo, branch: Branch) -> list[PullRequest]:
    """PRs whose head is this branch in this repository, not a same-named branch in a fork."""
    return [pull for pull in repo.pulls if pull.head_ref == branch.name and pull.head_repo == repo.slug]


def is_ancestor(repo: Repo, sha: str, base: str) -> bool:
    result = run(["git", "merge-base", "--is-ancestor", sha, base], repo.path)
    if result.returncode not in (0, 1):
        raise SkipRepo(f"cannot compare {sha} with {base}: {result.stderr.strip()}")
    return result.returncode == 0


def is_mine(repo: Repo, branch: Branch, viewer: Viewer) -> bool:
    if any(pull.author != viewer.login for pull in own_pulls(repo, branch)):
        return False
    base = f"refs/remotes/origin/{repo.default_branch}"
    authors = git(repo.path, "log", "--format=%ae", f"{base}..{branch.sha}").split()
    if not authors and branch.scope == LOCAL:
        # Nothing unique to a local branch: it holds nobody's work, so deleting it loses nothing.
        return True
    # Nothing unique to an origin branch: someone may have cut it to use, so judge by its tip.
    if not authors:
        authors = git(repo.path, "log", "-1", "--format=%ae", branch.sha).split()
    return bool(authors) and all(author.lower() in viewer.emails for author in authors)


def merged_evidence(repo: Repo, branch: Branch) -> str | None:
    for pull in own_pulls(repo, branch):
        lands_for_good = is_long_lived(pull.base_ref, pull.base_default)
        if pull.is_merged and pull.head_sha == branch.sha and lands_for_good:
            return f"merged PR #{pull.number}"
    base = f"refs/remotes/origin/{repo.default_branch}"
    if is_ancestor(repo, branch.sha, base):
        return f"tip is in {repo.default_branch}"
    # git cherry leaves merge commits out, and a merge can carry changes of its own.
    if git(repo.path, "rev-list", "--merges", f"{base}..{branch.sha}").strip():
        return None
    marks = [line[0] for line in git(repo.path, "cherry", base, branch.sha).splitlines()]
    if marks and set(marks) == {"-"}:
        return f"every patch is in {repo.default_branch}"
    return None


def describe_unmerged(repo: Repo, branch: Branch) -> str:
    pulls = own_pulls(repo, branch)
    if not pulls:
        return "no PR"
    latest = max(pulls, key=lambda pull: pull.number)
    state = "merged, but the branch differs or the base is not long-lived" if latest.is_merged else "closed"
    return f"PR #{latest.number} {state}"


def judge(repo: Repo, branch: Branch, viewer: Viewer) -> Verdict:
    reason = protection(repo, branch)
    if reason:
        return Verdict(branch, "kept", reason)
    if not is_mine(repo, branch, viewer):
        return Verdict(branch, "kept", "has someone else's work")
    evidence = merged_evidence(repo, branch)
    if evidence:
        return Verdict(branch, "safe", evidence)
    return Verdict(branch, "unmerged", describe_unmerged(repo, branch))


def worktree_notes(repo: Repo, viewer: Viewer) -> list[str]:
    """Stale entries, and clean linked worktrees whose branch is merged. Neither is removed here."""
    notes = []
    tips = {branch.name: branch for branch in list_branches(repo) if branch.scope == LOCAL}
    # The first entry is the main worktree.
    for position, tree in enumerate(repo.worktrees):
        if tree.is_prunable:
            notes.append(f"stale worktree entry: {tree.path}")
            continue
        if position == 0 or not tree.path.is_dir():
            continue
        merged = [
            name
            for name in sorted(tree.branches)
            if name in tips
            and not is_long_lived(name, repo.default_branch)
            and is_mine(repo, tips[name], viewer)
            and merged_evidence(repo, tips[name])
        ]
        if merged and not git(tree.path, "status", "--porcelain", "--untracked-files=all").strip():
            notes.append(f"clean worktree with a merged branch: {tree.path} ({', '.join(merged)})")
    return notes


def record(log: Path, entry: dict) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    stamped = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **entry}
    with log.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(stamped) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def delete(repo: Repo, verdict: Verdict, log: Path) -> str | None:
    """Delete one branch, only if it is still at the observed SHA. Returns the failure, if any."""
    branch = verdict.branch
    ref = f"refs/heads/{branch.name}"
    # A worktree may have taken the branch since it was judged.
    if branch.scope == LOCAL and any(branch.name in tree.branches for tree in load_worktrees(repo.path)):
        return "now checked out in a worktree"
    entry = {"repo": str(repo.path), "slug": repo.slug, "scope": branch.scope, "branch": branch.name}
    entry["sha"] = branch.sha
    git(repo.path, "update-ref", f"refs/cleanup-branches/{branch.sha}", branch.sha)
    record(log, {**entry, "event": "delete", "reason": verdict.reason})
    if branch.scope == LOCAL:
        command = ["git", "update-ref", "-d", ref, branch.sha]
    else:
        command = ["git", "push", f"--force-with-lease={ref}:{branch.sha}", "origin", f":{ref}"]
    result = run(command, repo.path)
    if result.returncode != 0:
        record(log, {**entry, "event": "delete-failed"})
        return result.stderr.strip()
    if branch.scope == LOCAL:
        # Fails harmlessly when the branch had no upstream or other settings.
        run(["git", "config", "--remove-section", f"branch.{branch.name}"], repo.path)
    return None


def clean_repo(path: Path, viewer: Viewer, options: argparse.Namespace) -> bool:
    """Report on one repo, deleting when asked to. Returns False if a deletion failed."""
    viewer = Viewer(viewer.login, viewer.emails | configured_emails(path))
    repo = load_repo(path, viewer)
    print(f"  {repo.slug} (default {repo.default_branch})")
    verdicts = [judge(repo, branch, viewer) for branch in list_branches(repo)]
    notes = worktree_notes(repo, viewer)
    succeeded = True
    for verdict in verdicts:
        branch = verdict.branch
        label = f"{branch.scope} {branch.name} {branch.sha}"
        is_approved = verdict.kind == "unmerged" and branch.token in options.approved
        if verdict.kind == "kept":
            print(f"  kept: {label}: {verdict.reason}")
        elif verdict.kind == "unmerged" and not is_approved:
            print(f"  leftover: {label}: {verdict.reason}; approve with --approved '{branch.token}'")
        elif not options.apply:
            print(f"  would delete: {label}: {verdict.reason}")
        else:
            failure = delete(repo, verdict, options.log)
            succeeded = succeeded and failure is None
            print(f"  FAILED: {label}: {failure}" if failure else f"  deleted: {label}: {verdict.reason}")
    for note in notes:
        print(f"  leftover: {note}")
    return succeeded


def find_repos(root: Path) -> list[Path]:
    """The repo at root, or every repo directly under it, once each however many worktrees it has."""
    children = [child for child in sorted(root.iterdir()) if (child / ".git").exists()]
    candidates = children if children and not (root / ".git").exists() else [root]
    repos = {}
    for candidate in candidates:
        result = run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], candidate)
        if result.returncode == 0:
            repos.setdefault(Path(result.stdout.strip()).resolve(), candidate)
    return list(repos.values())


def default_log() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state"
    return Path(state) / "cleanup-branches/deletions.log"


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("path", type=Path, help="a repo, or a directory of repos")
    parser.add_argument("--apply", action="store_true", help="delete; without it nothing is deleted")
    parser.add_argument(
        "--approved",
        action="append",
        default=[],
        metavar="SCOPE:BRANCH@SHA",
        help="also delete this unmerged leftover; takes one repo",
    )
    parser.add_argument("--log", type=Path, default=default_log(), help="deletion log (default: %(default)s)")
    options = parser.parse_args(argv)
    options.path = options.path.expanduser().resolve()
    options.log = options.log.expanduser().resolve()
    if not options.path.is_dir():
        parser.error(f"{options.path} is not a directory")
    options.repos = find_repos(options.path)
    if not options.repos:
        parser.error(f"no git repo at or directly under {options.path}")
    if options.approved and len(options.repos) != 1:
        parser.error("--approved takes a single repo")
    return options


def main(argv: Sequence[str] | None = None) -> int:
    options = parse_arguments(argv)
    try:
        viewer = load_viewer()
    except SkipRepo as error:
        print(f"cannot identify you through gh: {error}")
        return 1
    print("APPLY" if options.apply else "DRY RUN: nothing is deleted")
    succeeded = True
    for path in options.repos:
        print(f"\n{path}")
        try:
            succeeded = clean_repo(path, viewer, options) and succeeded
        except (SkipRepo, OSError, KeyError) as error:
            print(f"  SKIPPED: {error}")
    if options.apply:
        print(f"\ndeletion log: {options.log}")
    return 0 if succeeded else 1


if __name__ == "__main__":
    sys.exit(main())
