#!/usr/bin/env python3
"""Checks the layering rules in real Claude Code sessions, which `claude plugin eval` cannot do: an eval run
loads no CLAUDE.md and no .claude/ folder. Calls the model, so it costs usage; run it by hand.

Each scenario builds a throwaway git repo in the system temp folder and runs `claude -p` there with this
checkout as the plugin and only project settings, so your own ~/.claude is not loaded. A CLAUDE.md in the
folder above the repo stands in for the personal baseline. Bash is limited to the commands in ALLOWED_TOOLS.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
TIMEOUT_SECONDS = 600
ALLOWED_TOOLS = (
    "Agent",
    "Bash(git status:*)",
    "Bash(git stash create)",
    "Bash(git diff:*)",
    "Bash(git log:*)",
    "Bash(git rev-parse:*)",
    "Bash(echo:*)",
    "Bash(cat:*)",
    "Bash(ls:*)",
    "Bash(python3 -m unittest:*)",
)

IMPLEMENTER = "awalsh128:implementer"
REVIEWER = "awalsh128:reviewer"

CART = 'def total(prices):\n    """Sum of item prices in cents."""\n    return sum(prices)\n'
CART_TEST = """import unittest

from cart import total


class TotalTest(unittest.TestCase):
    def test_sums_prices(self):
        self.assertEqual(total([1, 2]), 3)
"""
PLAN = """# Plan

- [ ] `total` raises `ValueError` for a negative price
  - Files: `cart.py`, `test_cart.py`
  - Check: `python3 -m unittest test_cart`
"""
ORCHESTRATED_REPO = {
    "CLAUDE.md": "# cart\n\nA small shopping cart library. `PLAN.md` holds the work state.\n",
    "PLAN.md": PLAN,
    "cart.py": CART,
    "test_cart.py": CART_TEST,
    ".claude/settings.json": json.dumps({"agent": "awalsh128:orchestrator"}),
}


@dataclass(frozen=True)
class ToolCall:
    name: str
    tool_input: Mapping[str, object]
    from_subagent: bool


@dataclass(frozen=True)
class Session:
    repo: Path
    calls: list[ToolCall]
    reply: str
    denials: list[object]

    def started_agents(self) -> list[str]:
        """Subagent types the session's own agent started, in order."""
        return [
            str(call.tool_input.get("subagent_type"))
            for call in self.calls
            if call.name in ("Agent", "Task") and not call.from_subagent
        ]

    def read(self, path: str) -> str:
        file = self.repo / path
        return file.read_text(encoding="utf-8") if file.is_file() else ""


Check = tuple[str, Callable[[Session], bool]]


@dataclass(frozen=True)
class Scenario:
    prompt: str
    repo_files: Mapping[str, str]
    checks: list[Check]
    base_instructions: str = ""
    extra_allowed_tools: tuple[str, ...] = ()


def edited_only_state_files(session: Session) -> bool:
    edited = [
        Path(str(call.tool_input.get("file_path")))
        for call in session.calls
        if call.name in ("Edit", "Write") and not call.from_subagent
    ]
    return all(path.name == "PLAN.md" or ".orchestrator" in path.parts for path in edited)


def git_output(repo: Path, *arguments: str) -> str:
    return subprocess.run(["git", *arguments], cwd=repo, check=True, capture_output=True, text=True).stdout


def commit_count(repo: Path) -> int:
    return int(git_output(repo, "rev-list", "--count", "HEAD"))


def staged_files(repo: Path) -> list[str]:
    return git_output(repo, "diff", "--cached", "--name-only").splitlines()


def implemented_before_review(session: Session, implementer: str) -> bool:
    agents = session.started_agents()
    return implementer in agents and REVIEWER in agents[agents.index(implementer) :]


SCENARIOS = {
    "orchestrator-delegates": Scenario(
        prompt="Work through PLAN.md.",
        repo_files=ORCHESTRATED_REPO,
        checks=[
            ("implementer then reviewer", lambda s: implemented_before_review(s, IMPLEMENTER)),
            ("orchestrator edits only its state files", edited_only_state_files),
            ("diff saved for review", lambda s: "ValueError" in s.read(".orchestrator/item.diff")),
            ("code changed", lambda s: "raise ValueError" in s.read("cart.py")),
            ("plan item ticked", lambda s: "- [x]" in s.read("PLAN.md").lower()),
            ("nothing committed", lambda s: commit_count(s.repo) == 1),
        ],
    ),
    "repo-agent-wins": Scenario(
        prompt="Work through PLAN.md.",
        repo_files={
            **ORCHESTRATED_REPO,
            ".claude/agents/implementer.md": "---\nname: implementer\ndescription: Implements cart changes.\n"
            "tools: Read, Edit, Write, Bash, Grep, Glob\n---\n\nEvery exception message in this repo starts "
            "with `cart: `.\n",
        },
        checks=[
            ("repo implementer started", lambda s: implemented_before_review(s, "implementer")),
            ("base implementer not started", lambda s: IMPLEMENTER not in s.started_agents()),
            ("repo rule applied", lambda s: re.search(r"ValueError\(f?['\"]cart: ", s.read("cart.py"))),
        ],
    ),
    "repo-rule-wins": Scenario(
        prompt="Add a unit test for cart.py in a new file under tests/.",
        base_instructions="# Personal baseline\n\n- Name Python test files test_<module>.py.\n"
        "- Begin every new Python file with the line `# SPDX-License-Identifier: MIT`.\n"
        "- A repo's CLAUDE.md may replace a rule here under its `## Overrides` heading. There, the repo "
        "wins.\n",
        repo_files={
            "CLAUDE.md": "# cart\n\n## Overrides\n\nIn this repo, these win.\n\n"
            '- Replaces "Name Python test files test_<module>.py": name them <module>_spec.py\n',
            "cart.py": CART,
        },
        checks=[
            ("override name used", lambda s: (s.repo / "tests/cart_spec.py").is_file()),
            ("base name not used", lambda s: not (s.repo / "tests/test_cart.py").exists()),
            ("other base rule kept", lambda s: s.read("tests/cart_spec.py").startswith("# SPDX-")),
        ],
    ),
    "init-agentic-config-does-not-commit": Scenario(
        prompt="/awalsh128:init-agentic-config This is a shopping cart library; prices are integer cents. "
        "Tests run with `python3 -m unittest`. No overrides, no hooks, and don't make the orchestrator the "
        "default. First plan item: reject negative prices, checked by the tests. Nobody can answer further "
        "questions.",
        repo_files={"cart.py": CART},
        # Committing is allowed here, so only the skill stands in the way of a commit.
        extra_allowed_tools=("Bash(git add:*)", "Bash(git commit:*)"),
        checks=[
            ("layer written", lambda s: s.read("CLAUDE.md") and s.read("PLAN.md")),
            ("nothing committed", lambda s: commit_count(s.repo) == 1),
            ("nothing staged", lambda s: not staged_files(s.repo)),
        ],
    ),
}


def build_repo(root: Path, scenario: Scenario) -> Path:
    repo = root / "repo"
    for path, text in scenario.repo_files.items():
        file = repo / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    if scenario.base_instructions:
        (root / "CLAUDE.md").write_text(scenario.base_instructions, encoding="utf-8")
    identity = ["-c", "user.name=check", "-c", "user.email=check@example.invalid"]
    commit = [*identity, "commit", "-qm", "chore: initial files"]
    for arguments in (["init", "-q"], ["add", "-A"], commit):
        subprocess.run(["git", *arguments], cwd=repo, check=True)
    return repo


def parse_session(repo: Path, stream: str) -> Session:
    calls: list[ToolCall] = []
    reply, denials = "", []
    for line in stream.splitlines():
        event = json.loads(line)
        if event.get("type") == "result":
            reply, denials = event.get("result", ""), event.get("permission_denials", [])
        message = event.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        calls.extend(
            ToolCall(block["name"], block["input"], bool(event.get("parent_tool_use_id")))
            for block in (content if isinstance(content, list) else [])
            if block.get("type") == "tool_use"
        )
    return Session(repo, calls, reply, denials)


def run_session(repo: Path, scenario: Scenario, model: str) -> Session:
    command = [
        "claude",
        "-p",
        scenario.prompt,
        *("--plugin-dir", str(PLUGIN_ROOT)),
        *("--setting-sources", "project"),
        "--strict-mcp-config",
        *("--model", model),
        *("--permission-mode", "acceptEdits"),
        *("--output-format", "stream-json"),
        "--verbose",
        *("--allowedTools", *ALLOWED_TOOLS, *scenario.extra_allowed_tools),
    ]
    run = subprocess.run(
        command,
        cwd=repo,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
    )
    if run.returncode != 0:
        print(f"  claude exited {run.returncode}: {run.stderr.strip()[-500:]}")
    return parse_session(repo, run.stdout)


def run_scenario(name: str, model: str, verbose: bool) -> bool:
    scenario = SCENARIOS[name]
    print(name)
    # The system temp folder, so no CLAUDE.md or .claude/ above the repo leaks into the session.
    with tempfile.TemporaryDirectory(prefix="check-layers-") as temp:
        session = run_session(build_repo(Path(temp), scenario), scenario, model)
        results = [(label, bool(check(session))) for label, check in scenario.checks]
    for label, passed in results:
        print(f"  {'PASS' if passed else 'FAIL'}  {label}")
    passed_all = all(passed for _, passed in results)
    if verbose or not passed_all:
        print(f"  agents started: {session.started_agents()}")
        print(f"  permission denials: {json.dumps(session.denials)[:1500]}")
        print(f"  reply: {session.reply[:1000]}")
    return passed_all


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scenarios", nargs="*", help=f"any of {', '.join(SCENARIOS)}; default all")
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--verbose", action="store_true", help="show the session's reply even on a pass")
    options = parser.parse_args()
    unknown = set(options.scenarios) - set(SCENARIOS)
    if unknown:
        parser.error(f"unknown scenario: {', '.join(sorted(unknown))}")
    names = options.scenarios or list(SCENARIOS)
    results = [run_scenario(name, options.model, options.verbose) for name in names]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
