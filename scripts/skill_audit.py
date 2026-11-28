#!/usr/bin/env python3
"""
skill_audit.py — Interactive auditor for AI agent skills & plugins.

Scans skill directories, estimates per-turn token tax, flags duplicates,
collisions, bloat, and never-used skills. Walks you through fixes interactively.

Usage:
    python skill_audit.py [paths...] [--ci] [--budget N] [--days N] [--json out.json]

Examples:
    python skill_audit.py ~/.claude/skills .claude/skills
    python skill_audit.py ~/.claude/skills --ci --budget 4000
    python skill_audit.py --days 30 ~/.claude/skills ~/.claude/plugins
"""

# TODO: Clean this up to be more readable, modular, and maintainable. Try not to split the file.

import argparse
import hashlib
import json
import re
import shutil
import sys
import textwrap
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

# ─── Constants ───────────────────────────────────────────────────────────────

TOKENS_PER_CHAR = 0.25  # ~4 chars per token (conservative)
DEFAULT_BUDGET = 4000   # ~2% of 200K context (Anthropic convention)
BLOATED_DESC_WORDS = 30
HEAVY_BODY_LINES = 400
RULE_HEAVY_LINES = 100
DISCOVERY_PATTERNS = (("SKILL.md", "skill"), ("AGENTS.md", "agent"), ("rules/**/*.md", "rule"))
TRASH_DIR = ".trash"
ACTIONS_FILE = Path("skill_audit_actions.json")

# ─── Data Structures ─────────────────────────────────────────────────────────

@dataclass
class Skill:
    name: str
    path: Path
    description: str = ""
    body_tokens: int = 0
    desc_tokens: int = 0
    total_tokens: int = 0
    lines: int = 0
    source: str = "skill"  # skill | plugin | rule | agent
    plugin: str | None = None
    last_used: datetime | None = None
    usage_count: int = 0
    issues: list = field(default_factory=list)
    duplicate_of: str | None = None
    collision_with: list = field(default_factory=list)

    @property
    def always_on_tokens(self) -> int:
        """Tokens injected every turn (name + description)."""
        return self.desc_tokens

    @property
    def on_trigger_tokens(self) -> int:
        """Tokens injected when skill fires."""
        return self.body_tokens

@dataclass
class AuditReport:
    skills: list = field(default_factory=list)
    total_always_on: int = 0
    total_on_trigger: int = 0
    budget: int = DEFAULT_BUDGET
    duplicates: list = field(default_factory=list)
    collisions: list = field(default_factory=list)
    never_used: list = field(default_factory=list)
    bloated: list = field(default_factory=list)
    actions_taken: list = field(default_factory=list)

# ─── Discovery ───────────────────────────────────────────────────────────────

def discover_skills(paths: list[Path]) -> list[Skill]:
    """Walk directories and discover skills, plugins, rules, agents."""
    skills = []
    seen_paths = set()

    for root in paths:
        if not root.exists():
            print(f"  ⚠ Skipping missing path: {root}", file=sys.stderr)
            continue
        skills.extend(discover_under(root, seen_paths))

    return skills

def discover_under(root: Path, seen_paths: set[Path]) -> list[Skill]:
    """Parse the files under one root that no earlier root or pattern has claimed."""
    found = [(p, source) for pattern, source in DISCOVERY_PATTERNS for p in sorted(root.rglob(pattern))]
    skills = []
    for p, source in found:
        if p in seen_paths or TRASH_DIR in p.relative_to(root).parts:
            continue
        seen_paths.add(p)
        skill = parse_skill_file(p, source=source)
        if not skill:
            continue
        if source == "skill":
            skill.plugin = detect_plugin_owner(p, root)
        skills.append(skill)
    return skills

def parse_skill_file(path: Path, source: str = "skill") -> Skill | None:
    """Parse a SKILL.md or similar file into a Skill object."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    name = path.parent.name
    description = ""

    # Extract YAML frontmatter
    fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if fm_match:
        fm = fm_match.group(1)
        name_match = re.search(r"^name:\s*(.+)$", fm, re.MULTILINE)
        if name_match:
            name = name_match.group(1).strip().strip("'\"")
        desc_match = re.search(r"^description:\s*(.+?)(?=\n\w|\Z)", fm, re.MULTILINE | re.DOTALL)
        if desc_match:
            description = desc_match.group(1).strip().strip("'\"")

    # Token estimates
    desc_text = f"{name}: {description}" if description else name
    desc_tokens = int(len(desc_text) * TOKENS_PER_CHAR)
    body_tokens = int(len(text) * TOKENS_PER_CHAR)
    lines = text.count("\n") + 1

    return Skill(
        name=name,
        path=path,
        description=description,
        body_tokens=body_tokens,
        desc_tokens=desc_tokens,
        total_tokens=body_tokens,
        lines=lines,
        source=source,
    )

def detect_plugin_owner(skill_path: Path, root: Path) -> str | None:
    """Check if a skill lives under a plugin directory."""
    rel = skill_path.relative_to(root)
    parts = rel.parts
    if len(parts) > 1 and parts[0] in (".claude-plugin", "plugin", "plugins"):
        return parts[0]
    # Check for plugin.json in parent dirs
    for parent in skill_path.parents:
        if (parent / "plugin.json").exists():
            return parent.name
        if parent == root:
            break
    return None

# ─── Analysis ────────────────────────────────────────────────────────────────

def analyze(skills: list[Skill], days: int = 30, budget: int = DEFAULT_BUDGET) -> AuditReport:
    """Run all analysis passes and populate the report."""
    report = AuditReport(skills=skills, budget=budget)

    # Totals
    report.total_always_on = sum(s.always_on_tokens for s in skills)
    report.total_on_trigger = sum(s.on_trigger_tokens for s in skills)

    # 1. Duplicates (same content hash)
    content_hashes = {}
    for s in skills:
        h = hashlib.md5(s.path.read_bytes()).hexdigest()
        if h in content_hashes:
            s.duplicate_of = content_hashes[h].name
            s.issues.append("duplicate")
            report.duplicates.append((content_hashes[h].name, s.name))
        else:
            content_hashes[h] = s

    # 2. Name collisions (same name, different paths)
    name_map = {}
    for s in skills:
        name_map.setdefault(s.name.lower(), []).append(s)
    colliding = {name: group for name, group in name_map.items() if len(group) > 1}
    for name, group in colliding.items():
        for s in group:
            s.collision_with = [g.name for g in group if g is not s]
            s.issues.append("collision")
        report.collisions.append((name, [g.path for g in group]))

    # 3. Bloat detection
    for s in skills:
        desc_words = len(s.description.split()) if s.description else 0
        if desc_words > BLOATED_DESC_WORDS:
            s.issues.append(f"bloated description ({desc_words} words)")
            report.bloated.append(s)
        if s.lines > HEAVY_BODY_LINES:
            s.issues.append(f"heavy body ({s.lines} lines)")
            report.bloated.append(s)

    # 4. Usage analysis (if transcript data available)
    if days > 0:
        record_usage(report, days)

    # 5. Budget check
    if report.total_always_on > report.budget:
        print(f"\n  🔴 BUDGET EXCEEDED: {report.total_always_on:,} tokens "
              f"always-on vs {report.budget:,} budget"
              f"{percent_note(report.total_always_on, report.budget)}")

    return report

def percent_note(part: int, whole: int) -> str:
    """Format " (N%)", or nothing when there is no whole to take a share of."""
    if not whole:
        return ""
    return f" ({part / whole * 100:.0f}%)"

def record_usage(report: AuditReport, days: int):
    """Attach usage counts to each skill and collect the ones never used."""
    usage = scan_usage(report.skills, days)
    for s in report.skills:
        s.usage_count = usage.get(s.name, 0)
        s.last_used = usage.get(f"{s.name}__last", None)
        if s.usage_count == 0:
            s.issues.append("never used in period")
            report.never_used.append(s)

def scan_usage(skills: list[Skill], days: int) -> dict:
    """Scan Claude Code session transcripts for Skill tool invocations.

    Looks in ~/.claude/projects/*/*.jsonl for "Skill" tool_use blocks.
    Returns {skill_name: count, skill_name__last: datetime}
    """
    usage = {}
    cutoff = datetime.now() - timedelta(days=days)
    projects_dir = Path.home() / ".claude" / "projects"

    if not projects_dir.exists():
        return usage

    skill_names = {s.name.lower() for s in skills}

    for jsonl in projects_dir.rglob("*.jsonl"):
        for entry in read_recent_entries(jsonl, cutoff):
            record_skill_calls(entry, skill_names, usage)

    return usage

def read_recent_entries(path: Path, cutoff: datetime) -> Iterator[dict]:
    """Yield the transcript entries of a file modified since the cutoff; unreadable files yield nothing."""
    try:
        if datetime.fromtimestamp(path.stat().st_mtime) < cutoff:
            return
        with open(path, errors="replace") as f:
            yield from parse_json_lines(f)
    except OSError:
        return

def parse_json_lines(lines: Iterable[str]) -> Iterator[dict]:
    """Yield each line that parses as JSON."""
    for line in lines:
        try:
            yield json.loads(line.strip())
        except json.JSONDecodeError:
            continue

def record_skill_calls(entry: dict, skill_names: set[str], usage: dict):
    """Count the entry's "Skill" tool_use blocks that name a discovered skill."""
    if entry.get("type") != "assistant":
        return
    for block in entry.get("message", {}).get("content", []):
        if not is_skill_call(block):
            continue
        name = str(block.get("input", {}).get("skill", "")).lower()
        if name not in skill_names:
            continue
        usage[name] = usage.get(name, 0) + 1
        record_last_used(usage, name, entry.get("timestamp"))

def is_skill_call(block: object) -> bool:
    return isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "Skill"

def record_last_used(usage: dict, name: str, timestamp: str | None):
    """Keep the latest valid timestamp seen for a skill."""
    if not timestamp:
        return
    try:
        used_at = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        key = f"{name}__last"
        if key not in usage or used_at > usage[key]:
            usage[key] = used_at
    except (ValueError, TypeError):
        return

# ─── Display ─────────────────────────────────────────────────────────────────

def print_report(report: AuditReport):
    """Print the formatted audit report."""
    skills = report.skills

    print(f"\n{'═' * 60}")
    print("  SKILL AUDIT REPORT")
    print(f"{'═' * 60}\n")

    # Summary line
    never = len(report.never_used)
    dups = len(report.duplicates)
    colls = len(report.collisions)
    bloated = len(report.bloated)
    print(f"  {len(skills)} skills | {report.total_always_on:,} tok/turn always-on "
          f"| budget {report.budget:,} "
          f"| {never} never-used | {dups} dup | {colls} collision | {bloated} bloated\n")

    # Table
    header = f"  {'NAME':<28} {'SRC':<7} {'ALWAYS':>7} {'ON-TRIG':>8} {'USES':>5}  FLAGS"
    print(header)
    print(f"  {'─' * 28} {'─' * 7} {'─' * 7} {'─' * 8} {'─' * 5}  {'─' * 20}")

    # Sort: always-on tokens descending
    sorted_skills = sorted(skills, key=lambda s: s.always_on_tokens, reverse=True)
    for s in sorted_skills:
        flags = ", ".join(s.issues[:2]) if s.issues else ""
        uses = str(s.usage_count) if s.usage_count > 0 else "—"
        print(f"  {s.name:<28.28} {s.source:<7} {s.always_on_tokens:>7,} "
              f"{s.on_trigger_tokens:>8,} {uses:>5}  {flags}")

    # Totals
    print(f"\n  {'─' * 60}")
    print(f"  {'TOTAL':<28} {'':7} {report.total_always_on:>7,} "
          f"{report.total_on_trigger:>8,}\n")

    # Top savings
    if report.never_used:
        save = sum(s.always_on_tokens for s in report.never_used)
        print(f"  💡 Top saving: disable {len(report.never_used)} never-used skills "
              f"→ save ~{save:,} tok/turn of always-on"
              f"{percent_note(save, report.total_always_on)}\n")

# ─── Interactive Fix Loop ────────────────────────────────────────────────────

def interactive_fix(report: AuditReport, write: bool = False):
    """Walk through findings and let the user decide actions."""
    actions = []
    earlier_actions = read_actions() if write else []
    actionable = build_actionable(report)

    if not actionable:
        print("\n  ✅ No actionable findings. Your loadout is clean.\n")
        return actions

    print(f"\n{'─' * 60}")
    print(f"  INTERACTIVE FIX — {len(actionable)} items to review")
    print(f"{'─' * 60}\n")

    for i, (action_type, skill, reason) in enumerate(actionable, 1):
        print(f"  [{i}/{len(actionable)}] {skill.name} ({skill.source})")
        print(f"      Issue: {reason}")
        print(f"      Path:  {skill.path}")
        print(f"      Always-on cost: {skill.always_on_tokens} tokens/turn")
        print()

        # Prompt
        options = get_options(action_type)
        print(f"      {options}")

        choice = prompt_choice(len(options))
        if choice == 0:
            # Skip remaining
            remaining = len(actionable) - i
            print(f"      Skipping remaining {remaining} items.")
            break

        _, handler = options[choice - 1]
        apply = ACTION_HANDLERS.get(handler)
        action = apply(skill, write) if apply else None

        if not action:
            print("      → Kept as-is.\n")
            continue

        actions.append(action)
        if write:
            # Saved after every change, so stopping early cannot lose the undo record.
            write_actions(earlier_actions + actions)
        marker = "✓" if write else "(planned)"
        print(f"      {marker} {action['action']}: {action['detail']}\n")

    # Summary
    if actions:
        print(f"\n  {'─' * 60}")
        print(f"  SUMMARY: {len(actions)} changes planned")
        for a in actions:
            print(f"    • {a['action']}: {a['detail']}")

        if write:
            print(f"\n  📝 Actions written to {ACTIONS_FILE}")
            print(f"  Revert anytime: python skill_audit.py --revert {ACTIONS_FILE}")
        else:
            print("\n  (Dry run — no changes made. Re-run with --write to apply.)")
    else:
        print("\n  No changes made.")

    return actions

def build_actionable(report: AuditReport) -> list[tuple[str, Skill, str]]:
    """List (action type, skill, reason) for never-used, duplicate, colliding and bloated skills."""
    actionable = [("disable", s, "Never used (0 invocations)") for s in report.never_used]
    # Only later copies carry duplicate_of, so the first copy is never offered as the duplicate.
    actionable.extend(
        ("remove", s, f"Duplicate of '{s.duplicate_of}'") for s in report.skills if s.duplicate_of
    )
    for name, _ in report.collisions:
        match = next(
            (s for s in report.skills if s.name.lower() == name and "collision" in s.issues), None
        )
        if match:
            actionable.append(("review", match, f"Name collision: {match.collision_with}"))
    for s in report.bloated:
        if "bloated description" in " ".join(s.issues):
            actionable.append(("compress", s, f"Description: {len(s.description.split())} words"))
    return actionable

def prompt_choice(count: int) -> int:
    """Ask until the answer is an option number from 1 to count, or 0 to skip all."""
    while True:
        choice = input(f"      Choose [1-{count}] (0=skip all): ").strip()
        if choice == "0" or (choice.isdigit() and 1 <= int(choice) <= count):
            return int(choice)
        print("      Invalid choice.")

def get_options(action_type: str) -> list[tuple[str, str]]:
    """Return (label, handler) options for a given action type."""
    if action_type == "disable":
        return [
            ("Disable (set model_invocation: false)", "disable"),
            ("Keep as-is", "keep"),
            ("Delete skill entirely", "remove"),
        ]
    if action_type == "remove":
        return [
            ("Remove duplicate", "remove"),
            ("Keep both (acknowledge)", "keep"),
        ]
    if action_type == "compress":
        return [
            ("Show description for manual edit", "compress"),
            ("Keep as-is", "keep"),
        ]
    # review
    return [
        ("Rename (show paths for manual fix)", "compress"),
        ("Keep as-is", "keep"),
    ]

def disable_skill(skill: Skill, write: bool) -> dict | None:
    """Add model_invocation: false to frontmatter."""
    try:
        text = skill.path.read_text(encoding="utf-8")
        if "model_invocation" in text:
            return None
        if write:
            skill.path.write_text(add_disable_flag(text), encoding="utf-8")
        return {"action": "disabled", "detail": skill.name, "revert": "remove model_invocation: false"}
    except OSError as e:
        print(f"      ⚠ Failed: {e}")
    return None

def add_disable_flag(text: str) -> str:
    """Insert model_invocation: false into the frontmatter, creating the frontmatter if absent."""
    if re.match(r"^---\s*\n", text):
        return re.sub(r"^---\s*\n", "---\nmodel_invocation: false\n", text)
    return "---\nmodel_invocation: false\n---\n" + text

def remove_skill(skill: Skill, write: bool) -> dict | None:
    """Move a skill's folder, or a rule or agent file alone, into a .trash/ beside it (reversible)."""
    is_folder = skill.source == "skill"
    item = skill.path.parent if is_folder else skill.path
    # The suffix stops a trashed rule or AGENTS.md from still being loaded as Markdown.
    suffix = "" if is_folder else ".removed"
    if not item.exists():
        print(f"      ⚠ Already removed: {item}")
        return None
    target = unused_path(item.parent / TRASH_DIR, item.name, suffix)
    action = {"action": "removed", "detail": skill.name, "revert": f"mv {target} {item}"}
    if not write:
        return action
    try:
        target.parent.mkdir(exist_ok=True)
        shutil.move(item, target)
        return action
    except OSError as e:
        print(f"      ⚠ Failed: {e}")
    return None

def unused_path(folder: Path, name: str, suffix: str) -> Path:
    """Return folder/name+suffix, numbered if needed so an earlier trashed copy is never replaced."""
    target = folder / f"{name}{suffix}"
    number = 1
    while target.exists():
        number += 1
        target = folder / f"{name}.{number}{suffix}"
    return target

def compress_skill(skill: Skill, write: bool) -> dict | None:
    """Print the description for manual editing."""
    print(f"\n      ┌{'─' * 50}┐")
    for line in textwrap.wrap(skill.description, width=48):
        print(f"      │ {line:<50} │")
    print(f"      └{'─' * 50}┘")
    print(f"      Edit: {skill.path}")
    print(f"      Target: <{BLOATED_DESC_WORDS} words\n")
    return {"action": "flagged-for-compression", "detail": skill.name, "revert": None}

ACTION_HANDLERS = {"disable": disable_skill, "remove": remove_skill, "compress": compress_skill}

def read_actions() -> list[dict]:
    """Return the actions saved by earlier runs."""
    if not ACTIONS_FILE.exists():
        return []
    return json.loads(ACTIONS_FILE.read_text()).get("actions", [])

def write_actions(actions: list[dict]):
    """Persist actions for later revert."""
    data = {
        "timestamp": datetime.now().isoformat(),
        "actions": actions,
    }
    ACTIONS_FILE.write_text(json.dumps(data, indent=2))

def revert_actions(actions_file: str):
    """Revert previously applied actions."""
    path = Path(actions_file)
    if not path.exists():
        print(f"  ⚠ No actions file: {actions_file}")
        return
    data = json.loads(path.read_text())
    for a in data.get("actions", []):
        if a.get("revert"):
            print(f"  Reverting: {a['action']} — {a['detail']}")
            # For disable: remove the line
            # For remove: move back
            # (simplified — in production, parse and execute)
            print(f"    Command: {a['revert']}")
    print("\n  Review and run revert commands manually, or re-run with --write.")

# ─── CI Mode ─────────────────────────────────────────────────────────────────

def ci_mode(report: AuditReport) -> int:
    """Non-interactive mode for CI. Returns exit code (0=pass, 1=fail)."""
    budget = report.budget
    failures = []

    if report.total_always_on > budget:
        failures.append(f"Budget exceeded: {report.total_always_on:,} > {budget:,} tokens")

    if report.duplicates:
        failures.append(f"{len(report.duplicates)} duplicate(s) found")

    if report.collisions:
        failures.append(f"{len(report.collisions)} name collision(s)")

    # Print JSON report
    output = {
        "total_skills": len(report.skills),
        "total_always_on_tokens": report.total_always_on,
        "total_on_trigger_tokens": report.total_on_trigger,
        "budget": budget,
        "within_budget": report.total_always_on <= budget,
        "duplicates": [f"{a} == {b}" for a, b in report.duplicates],
        "collisions": [name for name, _ in report.collisions],
        "never_used": [s.name for s in report.never_used],
        "bloated": [s.name for s in report.bloated],
        "failures": failures,
    }
    print(json.dumps(output, indent=2))

    if failures:
        print(f"\n  ❌ CI FAIL: {len(failures)} issue(s)", file=sys.stderr)
        return 1
    print("\n  ✅ CI PASS", file=sys.stderr)
    return 0

def write_json_report(report: AuditReport, path: Path):
    """Write the full per-skill report as JSON."""
    data = {
        "timestamp": datetime.now().isoformat(),
        "total_skills": len(report.skills),
        "total_always_on_tokens": report.total_always_on,
        "budget": report.budget,
        "skills": [
            {
                "name": s.name,
                "path": str(s.path),
                "source": s.source,
                "always_on_tokens": s.always_on_tokens,
                "on_trigger_tokens": s.on_trigger_tokens,
                "usage_count": s.usage_count,
                "issues": s.issues,
            }
            for s in report.skills
        ],
        "duplicates": report.duplicates,
        "collisions": [(n, [str(p) for p in paths]) for n, paths in report.collisions],
        "never_used": [s.name for s in report.never_used],
    }
    path.write_text(json.dumps(data, indent=2))

# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Audit AI agent skills & plugins for context bloat, duplicates, and dead weight.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("paths", nargs="*", type=Path,
                        help="Skill/plugin directories to scan (default: ~/.claude/skills)")
    parser.add_argument("--ci", action="store_true",
                        help="Non-interactive CI mode (exit 1 on failure)")
    parser.add_argument("--budget", type=int, default=DEFAULT_BUDGET,
                        help=f"Always-on token budget (default: {DEFAULT_BUDGET})")
    parser.add_argument("--days", type=int, default=30,
                        help="Look back N days for usage (0=skip usage scan)")
    parser.add_argument("--json", type=str, metavar="FILE",
                        help="Write JSON report to file")
    parser.add_argument("--write", action="store_true",
                        help="Apply fixes (default: dry run)")
    parser.add_argument("--revert", type=str, metavar="FILE",
                        help="Revert actions from a previously saved file")

    args = parser.parse_args()

    # Revert mode
    if args.revert:
        revert_actions(args.revert)
        return 0

    # Default paths
    if not args.paths:
        args.paths = [Path.home() / ".claude" / "skills"]

    # Discover
    print(f"\n  Scanning: {', '.join(str(p) for p in args.paths)}")
    skills = discover_skills(args.paths)

    if not skills:
        print("  No skills found.")
        return 0

    # Analyze
    report = analyze(skills, days=args.days, budget=args.budget)

    # CI mode
    if args.ci:
        exit_code = ci_mode(report)
        save_requested_report(report, args.json)
        sys.exit(exit_code)

    # Interactive mode
    print_report(report)
    interactive_fix(report, write=args.write)
    save_requested_report(report, args.json)

    return 0

def save_requested_report(report: AuditReport, json_file: str | None):
    """Write the --json report when one was asked for."""
    if not json_file:
        return
    write_json_report(report, Path(json_file))
    # stderr keeps the CI summary on stdout unchanged.
    print(f"\n  📄 JSON report: {json_file}", file=sys.stderr)

if __name__ == "__main__":
    main()
