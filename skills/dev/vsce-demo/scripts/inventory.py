#!/usr/bin/env python3
"""List every feature a VS Code extension contributes or registers, as stable ids.

usage: inventory.py [extension-dir] [--json]

The ids come from two sources that should agree: `contributes` and `activationEvents` in package.json, and
the vscode API calls in the source. Each id is a feature that needs a demo scene or an explicit "not demoed"
reason in demo/COVERAGE.md; `check-coverage.py` enforces that. Standard library only.
"""

import json
import re
import sys
from pathlib import Path

# Plumbing that is not a feature on its own: commands are covered by their `command:` ids, and the rest only
# report state to code that is already listed.
IGNORED = {
    "registerCommand",
    "registerTextEditorCommand",
    "onDidDispose",
    "onDidReceiveMessage",
    "onDidChangeViewState",
    "onDidChangeVisibility",
    "onDidChangeConfiguration",
}

SKIP_DIRS = {
    "node_modules",
    "out",
    "dist",
    "demo",
    "test",
    "tests",
    "__tests__",
    ".vscode-test",
    ".git",
    "media",
}

# API calls that put something in front of the user. Each becomes `source:<name>`.
CALLS = [
    "registerCommand",
    "registerTextEditorCommand",
    "createDiagnosticCollection",
    "createWebviewPanel",
    "registerWebviewViewProvider",
    "registerWebviewPanelSerializer",
    "createTreeView",
    "registerTreeDataProvider",
    "createStatusBarItem",
    "createTestController",
    "createTextEditorDecorationType",
    "registerCustomEditorProvider",
    "registerUriHandler",
    "registerFileSystemProvider",
    "registerTaskProvider",
    "registerTerminalLinkProvider",
    "registerTerminalProfileProvider",
    "registerNotebookCellStatusBarItemProvider",
    "createOutputChannel",
    "createTerminal",
    "createChatParticipant",
    "registerTool",
    "registerAuthenticationProvider",
    "createSourceControl",
    "showInformationMessage",
    "showWarningMessage",
    "showErrorMessage",
    "showQuickPick",
    "showInputBox",
    "showOpenDialog",
    "showSaveDialog",
    "withProgress",
]
CALL_PATTERNS = [*CALLS, r"register[A-Z]\w*Provider", r"registerDebug\w+", r"onDid[A-Z]\w+"]
CALL_RE = re.compile(r"\b(" + "|".join(CALL_PATTERNS) + r")\s*\(")
COMMAND_RE = re.compile(r"\bregister(?:Text[Ee]ditor)?Command\(\s*([A-Za-z_][\w.]*|[\"'`][^\"'`]+[\"'`])")
CONST_RE = re.compile(r"\bconst\s+([A-Za-z_]\w*)\s*(?::\s*[\w.]+)?\s*=\s*[\"'`]([^\"'`]+)[\"'`]")

# Contribution points listed item by item: key -> (id kind, the item field that names it).
NAMED_CONTRIBUTIONS = {
    "languages": ("language", "id"),
    "grammars": ("grammar", "scopeName"),
    "snippets": ("snippets", "language"),
    "walkthroughs": ("walkthrough", "id"),
    "customEditors": ("customEditor", "viewType"),
    "notebooks": ("notebook", "type"),
    "notebookRenderer": ("notebookRenderer", "id"),
    "debuggers": ("debugger", "type"),
    "taskDefinitions": ("task", "type"),
    "problemMatchers": ("problemMatcher", "name"),
    "chatParticipants": ("chatParticipant", "id"),
    "languageModelTools": ("lmTool", "name"),
    "themes": ("theme", "label"),
    "iconThemes": ("iconTheme", "label"),
    "productIconThemes": ("productIconTheme", "label"),
    "colors": ("color", "id"),
    "terminal": ("terminal", "profiles"),
    "authentication": ("authentication", "id"),
}
# Contribution points that manifest_features reads field by field.
DEDICATED_CONTRIBUTIONS = {
    "commands",
    "menus",
    "keybindings",
    "configuration",
    "viewsContainers",
    "views",
    "viewsWelcome",
}
# Contribution points with nothing of their own to demo.
SILENT_CONTRIBUTIONS = {"jsonValidation", "configurationDefaults"}


def source_files(root: Path):
    for path in sorted(root.rglob("*.ts")) + sorted(root.rglob("*.tsx")) + sorted(root.rglob("*.js")):
        parts = set(path.relative_to(root).parts[:-1])
        if parts & SKIP_DIRS or path.name.endswith((".test.ts", ".spec.ts", ".d.ts")) or ".min." in path.name:
            continue
        relative = path.relative_to(root).parts
        if relative[0] in {"src", "lib", "extension"} or len(relative) == 1:
            yield path


def manifest_features(pkg: dict) -> dict:
    found = {}
    contributes = pkg.get("contributes", {})

    def add(feature, detail):
        found.setdefault(feature, []).append(detail)

    for command in contributes.get("commands", []):
        add(f"command:{command['command']}", command.get("title", ""))
    for menu, items in contributes.get("menus", {}).items():
        for item in items:
            add(f"menu:{menu}:{item.get('command') or item.get('submenu')}", "")
    for item in contributes.get("keybindings", []):
        add(f"keybinding:{item.get('command')}", item.get("key", ""))
    for key in setting_keys(contributes.get("configuration")):
        add(f"setting:{key}", "")
    for container, items in contributes.get("viewsContainers", {}).items():
        for item in items:
            add(f"viewContainer:{item['id']}", container)
    for container, items in contributes.get("views", {}).items():
        for item in items:
            add(f"view:{item['id']}", container)
    for item in contributes.get("viewsWelcome", []):
        add(f"viewWelcome:{item.get('view')}", "")
    for key, value in contributes.items():
        if key in DEDICATED_CONTRIBUTIONS:
            continue
        for feature in other_features(key, value):
            add(feature, "")
    for event in pkg.get("activationEvents", []):
        add(f"activation:{event}", "")
    return found


def setting_keys(configuration) -> list[str]:
    """Return the setting names in `contributes.configuration`, which is one block or a list of blocks."""
    blocks = [configuration] if isinstance(configuration, dict) else configuration
    if not isinstance(blocks, list):
        return []
    return [key for block in blocks for key in block.get("properties", {})]


def other_features(key: str, value) -> list[str]:
    """Return the ids for a contribution point that is not read field by field."""
    if key in NAMED_CONTRIBUTIONS and isinstance(value, list):
        kind, field = NAMED_CONTRIBUTIONS[key]
        return [f"{kind}:{item_name(item, field)}" for item in value]
    if key in SILENT_CONTRIBUTIONS:
        return []
    return [f"contributes:{key}"]


def item_name(item, field: str):
    """Name a contributed item by its field, else its label; an item that is not an object names itself."""
    if not isinstance(item, dict):
        return item
    return item.get(field, item.get("label", "?"))


def source_features(root: Path):
    features, registered, constants = {}, {}, {}
    files = list(source_files(root))
    for path in files:
        for name, value in CONST_RE.findall(path.read_text(errors="replace")):
            constants.setdefault(name, value)
    for path in files:
        for number, line in code_lines(path):
            where = f"{path.relative_to(root)}:{number}"
            record_calls(line, where, features)
            record_commands(line, where, constants, registered)
    return features, registered


def code_lines(path: Path):
    """Yield (line number, line) for each line that does not open as a comment."""
    for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
        if not line.lstrip().startswith(("//", "*", "/*")):
            yield number, line


def record_calls(line: str, where: str, features: dict):
    for match in CALL_RE.finditer(line):
        if match.group(1) not in IGNORED:
            features.setdefault(f"source:{match.group(1)}", []).append(where)


def record_commands(line: str, where: str, constants: dict, registered: dict):
    for match in COMMAND_RE.finditer(line):
        registered[command_id(match.group(1), constants)] = where


def command_id(argument: str, constants: dict) -> str:
    """Resolve a registerCommand argument: a string literal, or a constant name marked `?` when unknown."""
    if argument[0] in "\"'`":
        return argument[1:-1]
    return constants.get(argument.split(".")[-1], f"?{argument}")


def inventory(root: Path) -> dict:
    pkg = json.loads((root / "package.json").read_text())
    manifest = manifest_features(pkg)
    sources, registered = source_features(root)
    contributed = {f.split(":", 1)[1] for f in manifest if f.startswith("command:")}
    findings = []
    for command in sorted(contributed - set(registered)):
        findings.append(f"command {command} is in the manifest but no registerCommand call was found for it")
    for command, where in sorted(registered.items()):
        if command.startswith("?"):
            unresolved = f"registerCommand at {where} uses {command[1:]}"
            findings.append(f"{unresolved}, which could not be resolved to a string")
        elif command not in contributed:
            findings.append(f"command {command} is registered at {where} but not contributed in package.json")
    return {"features": {**manifest, **sources}, "findings": findings}


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = Path(args[0] if args else ".").resolve()
    if not (root / "package.json").is_file():
        print(f"{root}: no package.json; pass the extension's folder", file=sys.stderr)
        return 2
    result = inventory(root)
    if "--json" in sys.argv:
        print(json.dumps(result, indent=2))
        return 0
    print("| Feature | Scene | Driven by | Reset |\n| --- | --- | --- | --- |")
    for feature, details in sorted(result["features"].items()):
        note = ", ".join(sorted({d for d in details if d}))[:60]
        print(f"| `{feature}` | TODO | | |" + (f" <!-- {note} -->" if note else ""))
    if result["findings"]:
        print("\nFindings (the manifest and the source disagree):")
        for finding in result["findings"]:
            print(f"- {finding}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
