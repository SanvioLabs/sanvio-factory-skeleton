#!/usr/bin/env python3
"""Setup check: is this clone wired up the way the factory assumes?

Usage:
    python3 scripts/check_setup.py

Prints one PASS, WARN or FAIL line per check, with the fix under each one that
isn't PASS. Exits 1 if anything fails. Standard library only.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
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


def check_hooks(root):
    path = git(root, "config", "core.hooksPath")
    if path == ".githooks":
        return ("PASS", "hooks: core.hooksPath is .githooks", None)
    fix = "git config core.hooksPath .githooks"
    if not path:
        return ("FAIL", "hooks: core.hooksPath is not set, so the pre-commit hook never runs", fix)
    return ("FAIL", "hooks: core.hooksPath is {}, not .githooks".format(path), fix)


def check_entry(root):
    claude = root / "CLAUDE.md"
    if (root / "AGENTS.md").is_file() and claude.is_file() and "@AGENTS.md" in claude.read_text():
        return ("PASS", "entry: CLAUDE.md imports AGENTS.md", None)
    return ("FAIL", "entry: CLAUDE.md doesn't import AGENTS.md, so Claude Code won't load the rules",
            "Put @AGENTS.md on the first line of CLAUDE.md.")


def run(root=ROOT, which=shutil.which):
    results = [check_python(), check_tools(which), check_hooks(root), check_entry(root)]
    for status, line, fix in results:
        print("{:4}  {}".format(status, line))
        if fix:
            print("      fix: {}".format(fix))
    return 1 if any(status == "FAIL" for status, _, _ in results) else 0


if __name__ == "__main__":
    sys.exit(run())
