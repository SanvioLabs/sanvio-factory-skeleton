#!/usr/bin/env python3
"""Setup check: is this clone wired up the way the factory assumes?

Usage:
    ./factory check

Prints one PASS, WARN or FAIL line per check, with the fix under each one that
isn't PASS. Exits 1 if anything fails. Standard library only.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import logs  # noqa: E402
import sessions  # noqa: E402
import extensions  # noqa: E402 (its own folder, put on the path above)
import adapters  # noqa: E402 (the tracker and code host loop.json names, SPEC-008)
import adapters.repo  # noqa: E402 (their interfaces)


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return result.stdout.strip() if result.returncode == 0 else ""


def check_python():
    if sys.version_info >= (3, 9):
        return ("PASS", "python: {}.{}".format(*sys.version_info[:2]), None)
    return ("FAIL", "python: {}.{} is older than 3.9".format(*sys.version_info[:2]),
            "Install Python 3.9 or newer.")


def loaded(cfg, run=None):
    """loop.json's tracker and code host, built with run, or AdapterError."""
    return [adapters.load(kind, cfg.get(kind, "github"), run, cfg) for kind in ("tracker", "code_host")]


def check_adapters(cfg):
    try:
        loaded(cfg)
    except adapters.AdapterError as err:
        return ("FAIL", "adapters: " + str(err), "Fix tracker or code_host in loop.json, or add the extension "
                                                  "that supplies it.")
    return ("PASS", "adapters: tracker {}, code_host {}".format(cfg.get("tracker", "github"),
                                                                 cfg.get("code_host", "github")), None)


def adapter_tools(cfg):
    """(the commands the adapters need, how to sign them in). gh when they can't be loaded, the default's."""
    try:
        found = loaded(cfg)
    except adapters.AdapterError:
        return ["gh"], "gh auth login"
    tools = sorted({tool for one in found for tool in one.TOOLS})
    return tools, " and ".join(sorted({one.SIGN_IN for one in found if one.SIGN_IN}))


def check_tools(which=shutil.which, tools=("gh",), sign_in="gh auth login"):
    needed = ["git"] + [tool for tool in tools if tool != "git"]
    missing = [tool for tool in needed if not which(tool)]
    if not missing:
        return ("PASS", "tools: {} are installed".format(" and ".join(needed) if len(needed) == 2
                                                           else ", ".join(needed)), None)
    return ("FAIL", "tools: {} not found".format(", ".join(missing)),
            "Install it" + (", then sign in with: " + sign_in if sign_in else ""))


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


def check_sessions(root):
    """Whether sessions are logged, when loop.json asks for it: the hooks are each clone's own. And log_level is one."""
    why = logs.chosen(loop_settings(root))[1]
    if why:
        return ("FAIL", "logging: " + why, 'Set "log_level" to debug, info, warn or error, or take it out.')
    wanted, ready = sessions.is_on(root)
    if not wanted:
        return ("PASS", "logging: ordinary sessions aren't logged, the default. To log them, run: "
                        "./factory sessions on", None)
    if not ready:
        return ("FAIL", "logging: log_sessions is true in loop.json, but this clone has no working hooks for it, so its "
                        "sessions aren't logged", "./factory sessions on")
    return ("PASS", "logging: ordinary sessions go to .loop/sessions.log", None)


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
                "Put them back from git, or run ./factory remove <name> to take it out.")
    if changed:
        return ("WARN", "extensions: changed here, so update and remove will keep them: {}".format(
            ", ".join(changed[:10])), None)
    return ("PASS", "extensions: {} on, every file in place".format(len(manifest["extensions"])), None)


def check_loop_hooks(root):
    """loop.json's hooks can be used, each script is there, and an extension's is still what it offers (SPEC-012)."""
    import extension_hooks
    try:
        failed, warned = extension_hooks.problems(root)
    except extensions.Refused as why:
        return ("FAIL", "loop hooks: {}".format(why), "Fix it, then run this again.")
    if failed:
        return ("FAIL", "loop hooks: {}".format("; ".join(failed)), "Put the file back, or take that hook out of loop.json.")
    if warned:
        return ("WARN", "loop hooks: {}".format("; ".join(warned)), None)
    return ("PASS", "loop hooks: every one can run", None)


def check_modes(root):
    """loop.json's modes are ones the extensions have (SPEC-013). None when loop.json can't be read, said above."""
    import extension_hooks
    import modes
    try:
        extension_hooks.read_settings(root)
        extensions.manifest_at(extensions.Disk(root))
    except extensions.Refused:
        return None
    try:
        wrong = modes.problems(root)
    except extensions.Refused as why:
        wrong = [str(why)]
    if wrong:
        return ("FAIL", "modes: {}".format("; ".join(wrong)), "Set it with ./factory mode, or take it out of loop.json.")
    return ("PASS", "modes: nothing in loop.json an extension can't keep to", None)


def gh_api(cmd, cwd=None):
    """(exit code, stdout) for a gh command. gh writes an API error's JSON to stdout, so the code decides."""
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
                              cwd=cwd)
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""
    return done.returncode, done.stdout


def base_branch(root):
    try:
        return json.loads((root / "loop.json").read_text(encoding="utf-8")).get("base") or "main"
    except (OSError, ValueError, AttributeError):
        return "main"


def check_protection(base, run=gh_api, cfg=None):
    """Whether CI can block a merge into base: the branch must require a pull request and at least one check.
    The hook can be skipped and a written rule relies on the agent, so this is what makes the tests binding.
    Read through loop.json's code host, signed in, so a failure here is often the sign-in."""
    cfg = cfg or {}
    fix = adapters.repo.CodeHost.PROTECT.format(base)
    try:
        host = adapters.load("code_host", cfg.get("code_host", "github"), run, cfg)
        fix = host.PROTECT.format(base)
        needs_pr, named = host.protection(base)
    except adapters.AdapterError as err:
        return ("WARN", "protection: couldn't read {}'s protection: {}, so it isn't known whether CI blocks a "
                        "merge".format(base, err.why or err), fix)
    if not needs_pr and not named:
        return ("FAIL", "protection: {} isn't protected, so a change can merge without CI".format(base), fix)
    if not needs_pr:
        return ("FAIL", "protection: {} doesn't require a pull request, so a push skips CI".format(base), fix)
    if not named:
        return ("FAIL", "protection: {} has no required check, so CI reports a failure but can't block "
                        "the merge".format(base), fix)
    return ("PASS", "protection: {} requires a pull request and {} check{}".format(
        base, named, "" if named == 1 else "s"), None)


def github_name(url):
    """owner/repo from a GitHub remote URL, https or ssh, or "" for any other host."""
    match = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?$", url or "")
    return match.group(1) if match else ""


def check_repo(root, run=None, cfg=None):
    """Whether gh works on the repo origin names. The GitHub adapter never names a repo: gh picks one, and it
    prefers a remote called upstream, which is where `gh repo fork` puts this skeleton. Pointed there, the loop
    would take that repo's issues and open its pull requests on it. A fork also starts with issues off."""
    if (cfg or {}).get("code_host", "github") != "github":
        return None
    run = run or (lambda cmd: gh_api(cmd, cwd=str(root)))
    origin = github_name(git(root, "remote", "get-url", "origin"))
    if not origin:
        return ("WARN", "repo: origin isn't a GitHub repo, so the loop has nowhere to open pull requests",
                "git remote add origin https://github.com/<you>/<your-factory>.git")
    code, out = run(["gh", "repo", "view", "--json", "nameWithOwner,hasIssuesEnabled"])
    try:
        found = json.loads(out) if code == 0 else None
    except ValueError:
        found = None
    if not isinstance(found, dict) or not found.get("nameWithOwner"):
        return ("WARN", "repo: couldn't ask gh which repo it works on, so it isn't known whether that's "
                        "{}".format(origin), "gh repo set-default " + origin)
    if found["nameWithOwner"].lower() != origin.lower():
        return ("FAIL", "repo: gh works on {}, not {} (origin), so the loop would take that repo's issues and "
                        "open its pull requests there".format(found["nameWithOwner"], origin),
                "gh repo set-default " + origin)
    if found.get("hasIssuesEnabled") is False:
        return ("FAIL", "repo: issues are off on {} (a fork starts with them off), so the loop has nothing to "
                        "take".format(origin), "gh repo edit {} --enable-issues".format(origin))
    return ("PASS", "repo: gh works on {}, with issues on".format(origin), None)


def run(root=ROOT, which=shutil.which, protection=None, repo=None):
    cfg = loop_settings(root)
    protection = protection or (lambda base: check_protection(base, cfg=cfg))
    repo = repo or (lambda: check_repo(root, cfg=cfg))
    results = [check_python(), check_adapters(cfg), check_tools(which, *adapter_tools(cfg)), repo(), check_hooks(root),
               check_entry(root), check_tests(root), check_sessions(root), check_extensions(root), check_loop_hooks(root),
               check_modes(root),
               protection(base_branch(root))]
    results = [result for result in results if result]
    for status, line, fix in results:
        print("{:4}  {}".format(status, line))
        if fix:
            print("      fix: {}".format(fix))
    return 1 if any(status == "FAIL" for status, _, _ in results) else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    argparse.ArgumentParser(description="Say whether this clone is wired up the way the factory assumes, with the "
                                        "fix for anything that isn't.").parse_known_args()
    sys.exit(run())
