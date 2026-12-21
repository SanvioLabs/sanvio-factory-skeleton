#!/usr/bin/env python3
"""Setup check: is this clone wired up the way the factory assumes?

Usage:
    python3 scripts/check_setup.py

Prints one PASS, WARN or FAIL line per check, with the fix under each one that
isn't PASS. Exits 1 if anything fails. Standard library only.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import extensions  # noqa: E402 (its own folder, put on the path above)


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return result.stdout.strip() if result.returncode == 0 else ""


def check_python():
    if sys.version_info >= (3, 9):
        return ("PASS", "python: {}.{}".format(*sys.version_info[:2]), None)
    return ("FAIL", "python: {}.{} is older than 3.9".format(*sys.version_info[:2]),
            "Install Python 3.9 or newer.")


def check_tools(which=shutil.which):
    missing = [tool for tool in ("git", "gh") if not which(tool)]
    if not missing:
        return ("PASS", "tools: git and gh are installed", None)
    return ("FAIL", "tools: {} not found".format(", ".join(missing)),
            "Install it, then sign gh in with: gh auth login")


def loop_settings(root):
    """loop.json as a dict, or {} when it's missing or isn't a JSON object."""
    try:
        found = json.loads((root / "loop.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def check_hooks(root):
    """The pre-commit hook is off by default. "pre_commit": true in loop.json, and only true, requires it."""
    path = git(root, "config", "core.hooksPath")
    if path == ".githooks":
        return ("PASS", "hooks: the pre-commit hook is on (core.hooksPath is .githooks)", None)
    fix = "git config core.hooksPath .githooks"
    if loop_settings(root).get("pre_commit") is not True:
        return ("PASS", "hooks: the pre-commit hook is off, the default; CI still runs it on every pull request. "
                        'To check commits here too, set "pre_commit": true in loop.json and run: ' + fix, None)
    if not path:
        return ("FAIL", "hooks: pre_commit is true in loop.json, but core.hooksPath is not set, so the hook "
                        "never runs", fix)
    return ("FAIL", "hooks: pre_commit is true in loop.json, but core.hooksPath is {}, not .githooks".format(path), fix)


def check_entry(root):
    claude = root / "CLAUDE.md"
    if (root / "AGENTS.md").is_file() and claude.is_file() and "@AGENTS.md" in claude.read_text(encoding="utf-8"):
        return ("PASS", "entry: CLAUDE.md imports AGENTS.md", None)
    return ("FAIL", "entry: CLAUDE.md doesn't import AGENTS.md, so Claude Code won't load the rules",
            "Put @AGENTS.md on the first line of CLAUDE.md.")


def check_tests(root):
    """Whether the loop runs tests. Empty test_command is allowed, and it means the reviewer is the only check."""
    command = loop_settings(root).get("test_command", "default")
    if isinstance(command, str) and not command.strip():
        return ("WARN", "tests: test_command is empty, so the loop runs no tests and a round passes on the "
                        "review alone", "Set test_command in loop.json once your project has tests.")
    return ("PASS", "tests: the loop runs test_command each round", None)


def check_extensions(root):
    """Every file factory.json lists for an extension that's on is there (SPEC-003 REQ-016). One changed here
    is a note, since update and remove keep it; one missing is a FAIL, since the extension is half there."""
    path = root / extensions.MANIFEST
    if not path.is_file():
        return ("PASS", "extensions: none are on", None)
    try:
        manifest = extensions.read_manifest(path.read_text(encoding="utf-8"))
    except (OSError, extensions.Refused) as why:
        return ("FAIL", "extensions: {}".format(why), "Fix factory.json, or put back the version from git.")
    tree = extensions.Disk(root)
    missing, changed = [], []
    for name, entry in manifest["extensions"].items():
        placed = dict(entry["files"])
        for pack in entry.get("packs", []):
            placed.update(pack.get("files", {}))
        missing += sorted(p for p in placed if tree.get(p) is None)
        changed += extensions.adapted(placed, tree)
    if missing:
        return ("FAIL", "extensions: files factory.json lists are missing: {}".format(", ".join(missing[:10])),
                "Put them back from git, or run python3 scripts/extensions.py remove <name> to take it out.")
    if changed:
        return ("WARN", "extensions: changed here, so update and remove will keep them: {}".format(
            ", ".join(changed[:10])), None)
    return ("PASS", "extensions: {} on, every file in place".format(len(manifest["extensions"])), None)


def gh_api(cmd):
    """(exit code, stdout) for a gh command. gh writes an API error's JSON to stdout, so the code decides."""
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""
    return done.returncode, done.stdout


def base_branch(root):
    try:
        return json.loads((root / "loop.json").read_text(encoding="utf-8")).get("base") or "main"
    except (OSError, ValueError, AttributeError):
        return "main"


def check_protection(base, run=gh_api):
    """Whether CI can block a merge into base: the branch must require a pull request and at least one check.
    The hook can be skipped and a written rule relies on the agent, so this is what makes the tests binding."""
    code, out = run(["gh", "api", "repos/{owner}/{repo}/branches/" + base + "/protection"])
    try:
        found = json.loads(out)
    except ValueError:
        found = None
    fix = ("In the repo's Settings > Branches, protect {} with \"Require a pull request before merging\" and "
           "\"Require status checks to pass\", naming the CI job.").format(base)
    if code != 0:
        if isinstance(found, dict) and found.get("message") == "Branch not protected":
            return ("FAIL", "protection: {} isn't protected, so a change can merge without CI".format(base), fix)
        return ("WARN", "protection: couldn't read {}'s protection (no access, no GitHub remote, or the plan "
                        "doesn't offer it), so it isn't known whether CI blocks a merge".format(base), fix)
    if not isinstance(found, dict):
        return ("WARN", "protection: couldn't read {}'s protection from gh's answer".format(base), fix)
    checks = found.get("required_status_checks") or {}
    # GitHub lists each required check twice, in contexts and again in checks, so count names once.
    named = len(set(checks.get("contexts") or []) |
                {one.get("context") for one in checks.get("checks") or [] if isinstance(one, dict)})
    if "required_pull_request_reviews" not in found:
        return ("FAIL", "protection: {} doesn't require a pull request, so a push skips CI".format(base), fix)
    if not named:
        return ("FAIL", "protection: {} has no required check, so CI reports a failure but can't block "
                        "the merge".format(base), fix)
    return ("PASS", "protection: {} requires a pull request and {} check{}".format(
        base, named, "" if named == 1 else "s"), None)


def run(root=ROOT, which=shutil.which, protection=check_protection):
    results = [check_python(), check_tools(which), check_hooks(root), check_entry(root), check_tests(root),
               check_extensions(root), protection(base_branch(root))]
    for status, line, fix in results:
        print("{:4}  {}".format(status, line))
        if fix:
            print("      fix: {}".format(fix))
    return 1 if any(status == "FAIL" for status, _, _ in results) else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    sys.exit(run())
