#!/usr/bin/env python3
"""Turn an extension on, update it, or take it out, each as a pull request (SPEC-003).

    ./factory add <name> [--from REPO --path FOLDER] [--ref REF] [--pack REPO[//FOLDER]]
    ./factory update <name> [--ref REF]
    ./factory remove <name> [--drop-adapted]
    ./factory list

An extension is a folder in a git repo holding an extension.json: the files it places, where each goes, the
rows it adds to the factory's tables, the commands it brings to ./factory (SPEC-009), what it needs and what a
person sets up after. factory.json at the
factory's root records each extension that's on: where it came from at which commit, and every file it placed
with that file's hash, so remove needs nothing but factory.json. Nothing here runs at loop time, and nothing
from a source is ever run.

Standard library only, Python 3.9+.
"""
import argparse
import hashlib
import http.client
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from collections import namedtuple
from datetime import date
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from urllib.parse import quote, urlsplit
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import cli  # noqa: E402 (beside this file: the commands no extension may take)

MANIFEST = "factory.json"
# Where an extension may place files, beside the folders its packs fill.
ALLOWED = ("agents", "docs", "examples", "gates", "scripts", "skills", "steering", "tests")
# Core files inside those folders, which no extension may write: the loop, the checks, this script, the folder
# READMEs an extension adds rows to, and core's own tests.
CORE = {"scripts/modes.py", "tests/test_modes.py", "scripts/extension_hooks.py", "tests/test_extension_hooks.py", "scripts/loop.py", "scripts/cli.py", "tests/test_cli.py", "scripts/make_extension.py",
        "tests/test_make_extension.py", "scripts/logs.py", "scripts/processes.py", "scripts/sessions.py", "scripts/usage_records.py", "scripts/hooks.py", "scripts/export.py", "scripts/check_setup.py",
        "scripts/extensions.py", "scripts/gateway.py", "scripts/adapters/__init__.py", "scripts/adapters/repo/__init__.py",
        "scripts/adapters/repo/github.py", "scripts/adapters/cost/__init__.py",
        "tests/test_adapters.py", "tests/test_logs.py", "tests/test_sessions.py", "tests/test_usage_records.py", "tests/test_loop.py", "tests/test_hooks.py", "tests/test_export.py",
        "tests/test_check_setup.py", "tests/test_extensions.py", "tests/test_gateway.py", "tests/quiet_git.py",
        "tests/test_quiet_git.py", "tests/parallel.py", "tests/test_parallel.py"} | {
    "{}/README.md".format(folder) for folder in ALLOWED}
NAME = re.compile(r"^[a-z][a-z0-9-]{0,39}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
HOST = re.compile(r"^https://[A-Za-z0-9.-]+(:[0-9]+)?/[^\s@?#]+$")

GH = ["gh"]
ALLOW_FILE = False  # a test sets it, to use local repos through file:// URLs; everyone else gets https only
MAX_BYTES = 1 << 20  # SEC-003: a source file over 1 MB is refused
RELEASE_MAX = 10 * 1024  # an extension's release file is a few lines; anything over 10 KB is refused
RELEASE_TIMEOUT = 10  # seconds, after which add uses the branch as it did before release files
USER_AGENT = "sanvio-factory"  # all the release request says about who asks: no token, name or factory detail
Plan = namedtuple("Plan", "writes deletes rows_add rows_remove manifest kept left setup")


class Refused(Exception):
    """Why a command changed nothing, in words for the person who ran it."""


class Partly(Refused):
    """Why a command stopped after it had changed something, which the message says."""


class PullRequestFailed(Refused):
    """The branch was pushed, but opening the pull request failed."""


# -- the manifest ---------------------------------------------------------

def write_manifest(manifest):
    """factory.json's one canonical form: sorted keys, two-space indent, a trailing newline, so taking every
    extension out gives back the file byte for byte."""
    return json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def read_manifest(text):
    """factory.json as a dict, every entry checked; Refused names the one that isn't sound."""
    try:
        manifest = json.loads(text)
    except ValueError as err:
        raise Refused("{} isn't JSON: {}".format(MANIFEST, err))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("extensions"), dict):
        raise Refused('{} has no "extensions" object'.format(MANIFEST))
    taken = {}
    for name, entry in manifest["extensions"].items():
        try:
            if not NAME.match(name) or not isinstance(entry, dict):
                raise Refused("isn't a name and an object")
            check_source(entry.get("source"))
            for key in ("files", "rows"):
                if not isinstance(entry.get(key), dict):
                    raise Refused('has no "{}" object'.format(key))
            for pack in entry.get("packs", []):
                check_source(pack.get("source"))
            check_commands(entry.get("commands", {}), entry["files"], taken)
            taken.update(dict.fromkeys(entry.get("commands", {}), name))
            check_hooks(entry.get("hooks", {}), entry["files"])
            check_modes(entry.get("modes", {}))
        except Refused as why:
            raise Refused("{}: extension {}: {}".format(MANIFEST, name, why))
    return manifest


def check_source(source, allow_file=None):
    """A source is sound when its repo is https with no user or password in it, its path stays inside the
    repo, and it's pinned to a full commit. allow_file, or ALLOW_FILE, lets a test use a local file:// URL."""
    allow_file = ALLOW_FILE if allow_file is None else allow_file
    if not isinstance(source, dict):
        raise Refused("no source")
    repo, commit, path = source.get("repo"), source.get("commit"), source.get("path", "")
    if not isinstance(repo, str) or not (HOST.match(repo) or (allow_file and repo.startswith("file:///")
                                                               and "\n" not in repo)):
        shown = re.sub(r"//[^/@]*@", "//<credentials>@", repo) if isinstance(repo, str) else repo
        raise Refused("the source {!r} isn't an https URL without a user or password in it".format(shown))
    if not isinstance(commit, str) or not COMMIT.match(commit):
        raise Refused("the pin {!r} isn't a full 40-character commit: a branch, tag or range can move".format(commit))
    if not isinstance(path, str) or path.startswith("/") or ".." in path.split("/"):
        raise Refused("the source folder {!r} isn't inside the repo".format(path))


def check_commands(commands, files, taken=()):
    """Refused unless each command an extension brings has a free name, and a script the extension itself places
    in scripts/ (SPEC-009 REQ-013). taken maps the other extensions' commands to their names."""
    if not isinstance(commands, dict):
        raise Refused("commands must map a name to its script and help")
    for command, what in commands.items():
        if not NAME.match(command):
            raise Refused("the command {!r} isn't lowercase letters, digits and dashes".format(command))
        if command in cli.CORE or command in cli.RESERVED:
            raise Refused("the command {} is the factory's own".format(command))
        if command in taken:
            raise Refused("the command {} is already the {} extension's".format(command, taken[command]))
        if not isinstance(what, dict) or not isinstance(what.get("help"), str) or "\n" in what["help"] \
                or not what["help"].strip():
            raise Refused("the command {} needs a script and one line of help".format(command))
        script = what.get("script")
        if not isinstance(script, str) or not re.match(r"^scripts/[^\\:]+\.py$", script) \
                or posixpath.normpath(script) != script or script in CORE or script not in files:
            raise Refused("the command {}'s script {!r} isn't a .py file in scripts/ that the extension places".format(
                command, script))


def check_hooks(offered, files):
    """Refused unless each hook an extension offers is sound (SPEC-012)."""
    if offered != {}:
        import extension_hooks  # here, not above: it needs this file, and the loop, and most extensions offer none
        extension_hooks.check_offered(offered, files)


def check_modes(offered):
    """Refused unless the modes an extension has are sound (SPEC-013)."""
    if offered != {}:
        import modes  # here, not above: it needs this file, and few extensions have any
        modes.check_offered(offered)


def others_commands(manifest, name):
    return {command: other for other, entry in manifest["extensions"].items() if other != name
            for command in entry.get("commands", {})}


def with_commands(entry, extension):
    """entry with extension's commands, the hooks it offers and its modes, or with no such key when it has none, so
    factory.json stays as it was."""
    for key in ("hooks", "modes"):
        entry.pop(key, None)
        if extension.get(key):
            entry[key] = json.loads(json.dumps(extension[key]))
    entry.pop("commands", None)
    if extension.get("commands"):
        entry["commands"] = {c: {"script": w["script"], "help": w["help"]} for c, w in extension["commands"].items()}
    return entry


def read_extension(text):
    """An extension.json as a dict, every field the spec names checked."""
    try:
        found = json.loads(text)
    except ValueError as err:
        raise Refused("extension.json isn't JSON: {}".format(err))
    if not isinstance(found, dict) or not NAME.match(str(found.get("name"))):
        raise Refused("extension.json has no name of lowercase letters, digits and dashes")
    if not isinstance(found.get("description"), str):
        raise Refused("extension.json has no description")
    files = found.get("files")
    if not isinstance(files, list) or not all(
            isinstance(f, dict) and isinstance(f.get("from"), str) and isinstance(f.get("to"), str) for f in files):
        raise Refused("extension.json's files must be a list of {from, to} paths")
    rows = found.setdefault("rows", {})
    if not isinstance(rows, dict) or not all(
            isinstance(target, str) and isinstance(lines, list) and all(
                isinstance(row, str) and row.startswith("|") and "\n" not in row for row in lines)
            for target, lines in rows.items()):
        raise Refused("extension.json's rows must map a file to a list of one-line table rows")
    for key in ("requires", "setup", "loop_keys"):
        value = found.setdefault(key, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise Refused("extension.json's {} must be a list of strings".format(key))
    if not isinstance(found.setdefault("commands", {}), dict):
        raise Refused("extension.json's commands must map a name to its script and help")
    packs = found.get("packs")
    if packs is not None:
        if not isinstance(packs, dict) or not NAME.match(str(packs.get("into"))) or packs.get("into") in ALLOWED \
                or not isinstance(packs.get("item"), str) or "/" in packs.get("item"):
            raise Refused("extension.json's packs must name the folder they fill, not a core one, and the file "
                          "each item holds")
        follow = packs.setdefault("follow", {})
        if not isinstance(follow, dict) or not all(
                isinstance(key, str) and NAME.match(str(folder)) and folder not in ALLOWED + (packs["into"],)
                for key, folder in follow.items()):
            raise Refused("extension.json's packs follow must map an item's key to a folder of its own")
        default = packs.get("default")
        if default is not None and not (isinstance(default, dict) and isinstance(default.get("repo"), str)
                                        and isinstance(default.get("path", ""), str)):
            raise Refused("extension.json's packs default must be a repo and a folder")
    return found


def check_to(path, packs_into=()):
    """path as given when an extension may place a file there, else Refused: it must be a plain relative path
    in an allowed folder, or a folder an extension's packs fill, and not a core file."""
    if (not isinstance(path, str) or not path or "\\" in path or ":" in path or path.startswith("/")
            or posixpath.normpath(path) != path or path.endswith("/")):
        raise Refused("{!r} isn't a plain relative path".format(path))
    top = path.split("/")[0]
    if "/" not in path or top not in ALLOWED + tuple(packs_into):
        raise Refused("{} isn't in a folder an extension may write: {}".format(path, ", ".join(ALLOWED)))
    if path in CORE:
        raise Refused("{} is a core file, which no extension may write".format(path))
    return path


def digest(data):
    """A file's SHA-256, after \\r\\n is read as \\n, so a Windows checkout doesn't look adapted."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def inspect_files(files, tree):
    """Read each installed path once. Missing files may need restoring, edited ones must be kept."""
    present = {path: digest(data) for path in files if (data := tree.get(path)) is not None}
    return present, {path for path in present if present[path] != files[path]}


def adapted(files, tree):
    return sorted(inspect_files(files, tree)[1])


# -- the factory's files ---------------------------------------------------

class Disk:
    """The factory's files, read the way the plans read a dict: get(path) gives bytes or None, and paths()
    every file. A symlink on the way to a path is refused, so it can't send a write outside the factory."""

    def __init__(self, root):
        self.root = Path(root)

    def get(self, path):
        here = self.root
        for part in path.split("/"):
            here = here / part
            if here.is_symlink():
                raise Refused("{} goes through a symlink, so nothing was written there".format(path))
        return here.read_bytes() if here.is_file() else None

    def paths(self):
        out = []
        for folder, dirs, names in os.walk(str(self.root)):
            dirs[:] = [d for d in dirs if d != ".git"]
            for name in names:
                out.append(Path(folder, name).relative_to(self.root).as_posix())
        return sorted(out)


def paths_of(tree):
    return tree.paths() if hasattr(tree, "paths") else sorted(tree)


# -- table rows -----------------------------------------------------------

def add_rows(text, rows, heading=None):
    """text with rows after the last row of its first table, or the first table under heading."""
    lines = text.split("\n")
    start = 0
    if heading:
        marks = [i for i, line in enumerate(lines) if line.lstrip("#").strip() == heading and line.startswith("#")]
        if not marks:
            raise Refused("there's no {} heading to put rows under".format(heading))
        start = marks[0]
    first = next((i for i in range(start, len(lines)) if lines[i].startswith("|")), None)
    if first is None:
        raise Refused("there's no table{} to put rows in".format(" under " + heading if heading else ""))
    last = first
    while last + 1 < len(lines) and lines[last + 1].startswith("|"):
        last += 1
    return "\n".join(lines[:last + 1] + list(rows) + lines[last + 1:])


def remove_rows(text, rows):
    """text without each of rows, matched as whole lines, once each."""
    lines = text.split("\n")
    for row in rows:
        if row in lines:
            lines.remove(row)
    return "\n".join(lines)


# -- plans ----------------------------------------------------------------

def requirers(manifest, name):
    return sorted(other for other, entry in manifest["extensions"].items() if name in entry.get("requires", []))


def expand(entries, listing):
    """extension.json's files with each folder entry, a from and a to both ending in /, replaced by one entry for
    every file under that folder in listing (the source's paths), in path order."""
    out = []
    for item in entries:
        source, to = item["from"], item["to"]
        if source.endswith("/") != to.endswith("/"):
            raise Refused("{} and {} must both name a folder, ending in /, or both a file".format(source, to))
        if not source.endswith("/"):
            out.append(dict(item))
            continue
        under = sorted(path for path in listing if path.startswith(source))
        if not under:
            raise Refused("{} has no files in the source".format(source))
        out += [{"from": path, "to": to + path[len(source):]} for path in under]
    return out


def load_files(source, folder, name, mismatch="the extension there is {}, not {}"):
    """Select the same files for add, update and try. Each reader enforces its own source rules."""
    path = posixpath.join(folder, "extension.json")
    raw = source.read(path)
    extension = read_extension(raw.decode("utf-8"))
    if extension["name"] != name:
        raise Refused(mismatch.format(extension["name"], name))
    extension["files"] = expand(extension["files"], source.entries)
    paths = dict.fromkeys(item["from"] for item in extension["files"])
    return extension, {p: raw if p == path else source.read(p) for p in paths}


def pack_folders(extension):
    spec = extension.get("packs") or {}
    return tuple(folder for folder in (spec.get("into"),) + tuple(spec.get("follow", {}).values()) if folder)


def place(extension, files, tree, mine=()):
    """{to: bytes} for extension's files, each checked, refusing a to path already in tree that isn't one of
    mine (the paths this extension placed before)."""
    writes = {}
    for item in extension["files"]:
        to = check_to(item["to"], packs_into=pack_folders(extension))
        if to in writes:
            raise Refused("two files go to {}".format(to))
        if item["from"] not in files:
            raise Refused("{} isn't in the source".format(item["from"]))
        if to not in mine and tree.get(to) is not None:
            raise Refused("{} is already in the factory and isn't the extension's, so it was left as it is".format(to))
        writes[to] = files[item["from"]]
    return writes


def check_rows(extension, tree, writes):
    for target in extension["rows"]:
        path = target.split("#")[0]
        if tree.get(path) is None and path not in writes:
            raise Refused("{} isn't in the factory, so its rows have nowhere to go".format(path))


def plan_add(manifest, extension, source, files, tree, packs=()):
    """What add does: every file written, its rows added and its manifest entry recorded. packs is a list of
    {"source", "files": {to: bytes}}, each pack's items already placed under the folder it fills."""
    name = extension["name"]
    if name in manifest["extensions"]:
        raise Refused("{} is already on; update it instead".format(name))
    missing = [need for need in extension.get("requires", []) if need not in manifest["extensions"]]
    if missing:
        raise Refused("{} needs {} on first".format(name, ", ".join(missing)))
    writes = place(extension, files, tree)
    check_rows(extension, tree, writes)
    check_commands(extension.get("commands", {}), writes, others_commands(manifest, name))
    check_hooks(extension.get("hooks", {}), writes)
    check_modes(extension.get("modes", {}))
    recorded_packs = []
    into = pack_folders(extension)
    for pack in packs:
        for to, data in pack["files"].items():
            check_to(to, packs_into=into)
            if to in writes or tree.get(to) is not None:
                raise Refused("{} is already in the factory, so the pack was left out".format(to))
            writes[to] = data
        recorded_packs.append({"source": dict(pack["source"]), "files": {
            to: digest(data) for to, data in pack["files"].items()}})
    after = json.loads(json.dumps(manifest))
    after["extensions"][name] = {"source": dict(source), "files": {
        to: digest(writes[to]) for to in (item["to"] for item in extension["files"])},
        "rows": extension["rows"], "requires": extension.get("requires", []), "packs": recorded_packs}
    with_commands(after["extensions"][name], extension)
    return Plan(writes, [], dict(extension["rows"]), {}, after, [], [], list(extension.get("setup", [])))


def check_update_requirements(installed, extension):
    """Follow the proposed requirements of this extension and the recorded ones of its dependencies."""
    name = extension["name"]
    pending, graph = [name], {}
    while pending:
        current = pending.pop()
        if current in graph:
            continue
        entry = extension if current == name else installed[current]
        needs = entry.get("requires", [])
        if not isinstance(needs, list) or not all(isinstance(item, str) for item in needs):
            raise Refused("{} needs a list of extension names in requires".format(current))
        missing = [need for need in needs if need not in installed]
        if missing:
            raise Refused("{} needs {} on first".format(current, ", ".join(missing)))
        graph[current] = needs
        pending.extend(needs)
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as err:
        raise Refused("circular requirements involving {}".format(", ".join(err.args[1][:-1])))


def plan_update(manifest, extension, source, files, tree):
    """What update does: files the source changed, added or dropped follow it, except an adapted one, which is
    kept as it is and named; rows that changed are swapped."""
    name = extension["name"]
    entry = manifest["extensions"].get(name)
    if entry is None:
        raise Refused("{} isn't on; add it first".format(name))
    check_update_requirements(manifest["extensions"], extension)
    old = entry["files"]
    present, kept = inspect_files(old, tree)
    wanted = place(extension, files, tree, mine=old)
    # Keep the original hash of a local edit so the next update still recognizes it.
    recorded = {to: old[to] if to in kept else digest(data) for to, data in wanted.items()}
    writes = {to: data for to, data in wanted.items() if to not in kept and recorded[to] != present.get(to)}
    deletes = sorted(present.keys() - wanted.keys() - kept)
    check_rows(extension, tree, writes)
    check_commands(extension.get("commands", {}), wanted, others_commands(manifest, name))
    check_hooks(extension.get("hooks", {}), wanted)
    check_modes(extension.get("modes", {}))
    rows_remove = {t: [r for r in rows if r not in extension["rows"].get(t, [])] for t, rows in entry["rows"].items()}
    rows_add = {t: [r for r in rows if r not in entry["rows"].get(t, [])] for t, rows in extension["rows"].items()}
    after = json.loads(json.dumps(manifest))
    after["extensions"][name].update(source=dict(source), files=recorded, rows=extension["rows"],
                                     requires=extension.get("requires", []))
    with_commands(after["extensions"][name], extension)
    return Plan(writes, deletes, {t: r for t, r in rows_add.items() if r}, {t: r for t, r in rows_remove.items() if r},
                after, sorted(kept), [], list(extension.get("setup", [])))


def plan_remove(manifest, name, tree, drop_adapted=False):
    """What remove does: every file factory.json lists for the extension and its packs deleted, an adapted one
    kept unless drop_adapted, its rows taken out and its entry dropped. Files it didn't place are never touched;
    those in a folder of its own, which it would otherwise empty, are listed in left."""
    entry = manifest["extensions"].get(name)
    if entry is None:
        raise Refused("{} isn't on".format(name))
    needed_by = requirers(manifest, name)
    if needed_by:
        raise Refused("{} needs {}, so take that out first".format(", ".join(needed_by), name))
    placed = dict(entry["files"])
    for pack in entry.get("packs", []):
        placed.update(pack.get("files", {}))
    kept = [] if drop_adapted else adapted(placed, tree)
    deletes = sorted(to for to in placed if tree.get(to) is not None and to not in kept)
    # A folder below the top level that held its files is the extension's own, such as skills/notes/: one it
    # would otherwise empty. The top-level folders were there before it.
    folders = {posixpath.dirname(to) for to in deletes if "/" in posixpath.dirname(to)}
    left = sorted(path for path in paths_of(tree) if path not in placed
                  and any(path.startswith(folder + "/") for folder in folders))
    after = json.loads(json.dumps(manifest))
    del after["extensions"][name]
    return Plan({}, deletes, {}, dict(entry["rows"]), after, kept, left, [])


# -- fetching a source -----------------------------------------------------

def git(*args, cwd=None, raw=False):
    """(exit code, stdout and stderr) of git with no prompt for a password, no LFS download, and no transport
    but https (and file, where a test allows it), so a URL can't name ext:: or ssh. With raw=True, return the
    exit code and stdout bytes alone so diagnostics cannot become part of a file listing."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1",
               GIT_ALLOW_PROTOCOL="https:file" if ALLOW_FILE else "https")
    done = subprocess.run(["git"] + list(args), cwd=None if cwd is None else str(cwd), env=env,
                          capture_output=True)
    if raw:
        return done.returncode, done.stdout
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")


def split_pack(text):
    """--pack's REPO[//FOLDER] as (repo, folder): the // after the URL's own scheme separator."""
    scheme = text.find("://")
    at = text.find("//", scheme + 3 if scheme >= 0 else 0)
    return (text, "") if at < 0 else (text[:at], text[at + 2:])


def resolve(repo, ref, allow_file=None):
    """ref as a full commit: itself when it already is one, else what the repo's ref points at now. The repo is
    checked before anything is asked of it."""
    check_source({"repo": repo, "commit": "0" * 40}, allow_file=allow_file)
    if COMMIT.match(ref or ""):
        return ref
    ref = ref or "HEAD"
    names = [ref] if ref == "HEAD" or ref.startswith("refs/") else ["refs/heads/" + ref, "refs/tags/" + ref]
    # ls-remote also matches suffixes. Take only an exact name and its peeled target.
    code, out = git("ls-remote", "--", repo, *names, *(name + "^{}" for name in names))
    found = {}
    if code == 0:
        for line in out.splitlines():
            sha, tab, name = line.partition("\t")
            if tab:
                found[name] = sha
    matches = [name for name in names if name in found]
    if len(matches) > 1:
        raise Refused("{} names both a branch and a tag: use {} or {}".format(ref, *matches))
    pin = found.get(matches[0] + "^{}", found[matches[0]]) if matches else None
    if not pin or not COMMIT.match(pin):
        raise Refused("couldn't find {} in {}: {}".format(ref, repo, out.strip()[:200]))
    return pin


def default_branch(repo, allow_file=None):
    """The name of the branch repo's HEAD points at, for a source given with none. The repo is checked first."""
    check_source({"repo": repo, "commit": "0" * 40}, allow_file=allow_file)
    code, out = git("ls-remote", "--symref", "--", repo, "HEAD")
    found = re.search(r"(?m)^ref: refs/heads/(\S+)\tHEAD$", out) if code == 0 else None
    if not found:
        raise Refused("couldn't find the default branch of {}: {}".format(repo, out.strip()[:200]))
    return found.group(1)


def on_github(url):
    """True when url is https on github.com or a *.githubusercontent.com host, with no user, password or port."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    return (parts.scheme == "https" and "@" not in parts.netloc and port in (None, 443)
            and (host == "github.com" or host.endswith(".githubusercontent.com")))


class GitHubOnly(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to https on GitHub's own hosts, where a release download goes. Any other is refused."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not on_github(newurl):
            raise Refused("the release file redirected to {}, which isn't GitHub, so it wasn't read".format(
                re.sub(r"//[^/@]*@", "//<credentials>@", newurl)[:200]))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def release_opener():
    """What reads a release file: the standard opener with redirects kept to GitHub. A test swaps it."""
    return urllib.request.build_opener(GitHubOnly())


def released_commit(name, known, out, allow_file=None):
    """The commit the latest release of name's repo names in <name>.json, or None when there's no such file or it
    can't be reached in time, after one line saying the branch is used as before. The request carries nothing but a
    generic User-Agent. Refused when the file is over 10 KB, isn't JSON, names another extension's name, repo or
    folder, or a commit that isn't a full one; only that commit is used, and nothing in the file is run."""
    check_source({"repo": known.get("repo"), "commit": "0" * 40, "path": known.get("path", "")}, allow_file=allow_file)
    fallback = "no release file for {}; using {} as before".format(name, known.get("ref") or "its default branch")
    repo = known["repo"].rstrip("/")
    repo = repo[:-4] if repo.endswith(".git") else repo
    url = "{}/releases/latest/download/{}.json".format(repo, name)
    if not on_github(url):  # only GitHub publishes release files
        out(fallback)
        return None
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with release_opener().open(request, timeout=RELEASE_TIMEOUT) as response:
            data = response.read(RELEASE_MAX + 1)
    except (OSError, http.client.HTTPException):  # a 404 or other HTTP error, no network, the timeout, a cut-off reply
        out(fallback)
        return None
    if len(data) > RELEASE_MAX:
        raise Refused("the release file for {} is over 10 KB, so it was refused".format(name))
    try:
        found = json.loads(data.decode("utf-8"))
    except ValueError:
        raise Refused("the release file for {} isn't JSON".format(name))
    if not isinstance(found, dict):
        raise Refused("the release file for {} isn't a JSON object".format(name))
    for key, want in (("name", name), ("repo", known["repo"]), ("path", known.get("path", ""))):
        if found.get(key) != want:
            raise Refused("the release file for {} names the {} {!r}, not {!r}".format(name, key, found.get(key), want))
    commit = found.get("commit")
    if not isinstance(commit, str) or not COMMIT.fullmatch(commit):
        raise Refused("the release file for {} names the commit {!r}, which isn't a full 40-character one".format(
            name, commit))
    return commit


class Source:
    """A source repo's files at one commit, fetched into a bare repo with no working tree, so no checkout
    happens and no hook, filter or driver, the source's or the person's own, ever runs (SEC-002). Files are read
    as blobs. Nothing in it is imported or run."""

    def __init__(self, source, where, allow_file=None):
        check_source(source, allow_file=allow_file)
        self.commit = source["commit"]
        self.repo = Path(where) / "source.git"
        hooks = Path(where) / "no-hooks"
        hooks.mkdir()
        code, out = git("init", "-q", "--bare", str(self.repo))
        if code != 0:
            raise Refused("couldn't make a temporary repo: " + out.strip()[:200])
        git("config", "core.hooksPath", str(hooks), cwd=self.repo)
        code, out = git("fetch", "-q", "--depth", "1", "--no-tags", "--no-recurse-submodules", "--",
                        source["repo"], self.commit, cwd=self.repo)
        if code != 0 and source.get("ref"):  # a host that won't fetch a commit by its id: fetch the branch
            code, out = git("fetch", "-q", "--no-tags", "--no-recurse-submodules", "--", source["repo"],
                            source["ref"], cwd=self.repo)
        if code != 0 or git("cat-file", "-e", self.commit + "^{commit}", cwd=self.repo)[0] != 0:
            raise Refused("couldn't fetch {} at {}: {}".format(source["repo"], self.commit, out.strip()[:200]))
        # -z keeps names literal regardless of core.quotePath. Only the first tab separates the metadata.
        code, listing = git("ls-tree", "-r", "-l", "-z", "--full-tree", self.commit, cwd=self.repo, raw=True)
        if code != 0 or (listing and not listing.endswith(b"\0")):
            raise Refused("couldn't list the source files at {}".format(self.commit))
        self.entries = {}
        try:
            for line in listing.decode("utf-8").split("\0")[:-1]:
                meta, path = line.split("\t", 1)
                mode, kind, _, size = meta.split()
                self.entries[path] = (mode, size)
        except ValueError:
            raise Refused("couldn't read the source file listing at {} as UTF-8 paths".format(self.commit))

    def read(self, path):
        if path not in self.entries:
            raise Refused("{} isn't in the source".format(path))
        mode, size = self.entries[path]
        if mode == "120000":
            raise Refused("{} is a symlink in the source, so it was refused".format(path))
        if mode == "160000":
            raise Refused("{} is a submodule in the source, so it was refused".format(path))
        if int(size) > MAX_BYTES:
            raise Refused("{} is over 1 MB, so it was refused".format(path))
        done = subprocess.run(["git", "cat-file", "blob", "{}:{}".format(self.commit, path)], cwd=str(self.repo),
                              capture_output=True)
        if done.returncode != 0:
            raise Refused("couldn't read {} from the source".format(path))
        return done.stdout

    def folder(self, path):
        """{path below path: bytes} for every file under path."""
        prefix = path.rstrip("/") + "/" if path else ""
        return {name[len(prefix):]: self.read(name) for name in sorted(self.entries) if name.startswith(prefix)}


def followed(item, key, value, folder, spec, source_root):
    """(from, to) for a file an item names by a relative path under key, such as a workflow's blueprint: from
    is where that path points in the source, beside the item's folder there, and to is where the same path
    points from the item's copy. Refused unless both stay in their repo and to lands in folder."""
    if not isinstance(value, str) or not value or value.startswith("/") or "\\" in value or ":" in value:
        raise Refused("{}'s {} {!r} isn't a relative path".format(item, key, value))
    to = posixpath.normpath(posixpath.join(spec["into"], item, value))
    if to.startswith("../") or not to.startswith(folder + "/"):
        raise Refused("{}'s {} {} lands outside {}/".format(item, key, value, folder))
    found = posixpath.normpath(posixpath.join(source_root, item, value))
    if found.startswith("../") or found == "..":
        raise Refused("{}'s {} {} is outside the source repo".format(item, key, value))
    return found, to


def pack_files(extension, source, fetched):
    """{to: bytes} for a pack: each folder directly under the source's path that holds the extension's item
    file is placed under the folder the extension's packs fill. A JSON item file gets a source block naming
    where that item came from, so it can be updated on its own later. A file the item names under one of the
    packs' follow keys comes too, to where its path points from the copy, so the copy still finds it."""
    spec = extension.get("packs")
    if not spec:
        raise Refused("{} takes no packs".format(extension["name"]))
    files = fetched.folder(source.get("path", ""))
    items = sorted({path.split("/")[0] for path in files if path.count("/") == 1
                    and path.split("/")[1] == spec["item"]})
    if not items:
        raise Refused("the pack has no folders holding {}".format(spec["item"]))
    out = {}
    for path, data in files.items():
        item = path.split("/")[0]
        if item not in items:
            continue
        if path == "{}/{}".format(item, spec["item"]) and spec["item"].endswith(".json"):
            found = json.loads(data.decode("utf-8"))
            for key, folder in spec.get("follow", {}).items():
                if key in found:
                    origin, to = followed(item, key, found[key], folder, spec, source.get("path", ""))
                    check_to(to, packs_into=(folder,))
                    if to in out:
                        raise Refused("two items name {}".format(to))
                    out[to] = fetched.read(origin)
            found["source"] = {"repo": source["repo"], "ref": source.get("ref", ""), "commit": source["commit"],
                               "path": posixpath.join(source.get("path", ""), item)}
            data = (json.dumps(found, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        out["{}/{}".format(spec["into"], path)] = data
    return out


# -- landing a plan as a pull request --------------------------------------

def changelog_entry(op, name, plan, extension=None, source=None):
    title = {"add": "The {} extension is on", "update": "The {} extension is updated",
             "remove": "The {} extension is off"}[op].format(name)
    lines = ["## {} · {}".format(date.today().isoformat(), title), ""]
    if source is not None:
        lines += ["{} From {} at {}.".format((extension or {}).get("description", "").rstrip(".") + "."
                                              if extension else "", source["repo"], source["commit"][:12]).strip(), ""]
    changed = sorted(plan.writes) + sorted(plan.deletes)
    if changed:
        shown = ", ".join("`{}`".format(p) for p in changed[:12])
        lines += ["Files: {}{}.".format(shown, " and {} more".format(len(changed) - 12) if len(changed) > 12 else ""), ""]
    for label, paths in (("Kept, because they were changed here", plan.kept),
                         ("Left, since the extension didn't place them", plan.left)):
        if paths:
            lines += ["{}: {}.".format(label, ", ".join("`{}`".format(p) for p in paths)), ""]
    do = " ".join(plan.setup) if plan.setup else "nothing."
    lines += ["**Do:** {}".format(do), "", ""]
    return "\n".join(lines)


def with_entry(text, entry):
    at = text.find("\n## ")
    return text + "\n" + entry if at < 0 else text[:at + 1] + entry + text[at + 1:]


def apply(where, plan, entry):
    """Write plan into the checkout at where, with entry at the top of CHANGELOG.md."""
    tree = Disk(where)
    # Only updates may replace a file. Two new names can mean one file on this filesystem.
    existing = {path for path in plan.writes if tree.get(path) is not None}
    for path, data in plan.writes.items():
        target = Path(where) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with target.open("wb" if path in existing else "xb") as stream:
                stream.write(data)
        except FileExistsError:
            raise Refused("{} conflicts with another file on this filesystem".format(path))
    for path in plan.deletes:
        target = Path(where) / path
        target.unlink()
        parent = target.parent
        while parent != Path(where) and parent.is_dir() and not any(parent.iterdir()):
            parent.rmdir()
            parent = parent.parent
    for target, rows in plan.rows_remove.items():
        path = Path(where) / target.split("#")[0]
        path.write_text(remove_rows(path.read_text(encoding="utf-8"), rows), encoding="utf-8")
    for target, rows in plan.rows_add.items():
        name, _, heading = target.partition("#")
        path = Path(where) / name
        path.write_text(add_rows(path.read_text(encoding="utf-8"), rows, heading or None), encoding="utf-8")
    (Path(where) / MANIFEST).write_text(write_manifest(plan.manifest), encoding="utf-8")
    log = Path(where) / "CHANGELOG.md"
    if log.exists():
        log.write_text(with_entry(log.read_text(encoding="utf-8"), entry), encoding="utf-8")


def base_branch(root):
    try:
        return json.loads((Path(root) / "loop.json").read_text(encoding="utf-8")).get("base") or "main"
    except (OSError, ValueError, AttributeError):
        return "main"


def azure_repo(root):
    """The web address of origin when it's Azure Repos, or None. gh can't open or look up a pull request there."""
    url = git("config", "--get", "remote.origin.url", cwd=root)[1].strip()
    ssh = re.fullmatch(r"git@ssh\.dev\.azure\.com:v3/([^/]+)/([^/]+)/([^/]+)", url)
    if ssh:
        return "https://dev.azure.com/{}/{}/_git/{}".format(*ssh.groups())
    web = re.fullmatch(r"https://(?:[^/@]*@)?((?:dev\.azure\.com|[a-z0-9-]+\.visualstudio\.com)/.+/_git/[^/?#]+)/?", url, re.I)
    return "https://" + web.group(1) if web else None


def branch_prs(root, branch, state):
    done = subprocess.run(GH + ["pr", "list", "--head", branch, "--state", state,
                                "--json", "number,state,headRefOid"],
                          cwd=str(root), capture_output=True)
    try:
        prs = json.loads(done.stdout.decode("utf-8", "replace")) if done.returncode == 0 else None
    except ValueError:
        prs = None
    if not isinstance(prs, list) or any(not isinstance(pr, dict) or not isinstance(pr.get("number"), int)
                                        for pr in prs):
        raise Refused("{} is on origin and its pull request couldn't be looked up, so it was left as it is".format(
            branch))
    return prs


def branch_tip(root, branch):
    """The merged tip we can replace on origin, or the empty string if the branch must still be absent."""
    ref = "refs/heads/" + branch
    code, listing = git("ls-remote", "--exit-code", "origin", ref, cwd=root)
    if code == 2:  # git found no matching ref
        return ""
    words = listing.split()
    if code or len(words) != 2 or words[1] != ref or not COMMIT.fullmatch(words[0]):
        raise Refused("couldn't verify {} on origin".format(branch))
    tip = words[0]
    if azure_repo(root):
        raise Refused("{} is on origin already: complete or abandon its pull request and delete the branch, then run "
                      "this again".format(branch))
    # An older PR to another base can still be open, even beyond the first page of history.
    opened = branch_prs(root, branch, "open")
    if opened:
        raise Refused("{} is in use by open pull request #{}".format(branch, opened[0]["number"]))
    prs = branch_prs(root, branch, "all")
    last = max(prs, key=lambda pr: pr["number"], default=None)
    if last is None or last.get("state") != "MERGED":
        raise Refused("{} is on origin{}: merge or close that, and delete the branch, then run this again".format(
            branch, " with pull request #{} {}".format(last["number"], str(last.get("state")).lower())
            if last else ", with no pull request"))
    if last.get("headRefOid") != tip:
        raise Refused("{} on origin does not match the verified head of merged pull request #{}; left it alone".format(
            branch, last["number"]))
    return tip


def manual_pr(out, branch, base, title, body):
    """Leave the same review instructions a person would get from the automatic pull request."""
    out("Pushed {} to origin. Check for an existing pull request before opening one into {}.".format(branch, base))
    out("Title: " + title)
    out("Body:")
    out(body)


def land(root, op, name, make_plan, describe, dry_run=False, out=print):
    """Plan in a detached checkout of origin/<base>. Only publication needs a named branch, on origin."""
    base = base_branch(root)
    branch = "extension/{}-{}".format(op, name)
    with tempfile.TemporaryDirectory(prefix="sanvio-extension-") as tmp:
        where = Path(tmp) / "checkout"
        code, said = git("fetch", "-q", "origin", base, cwd=root)
        if code != 0:
            raise Refused("couldn't fetch origin/{}: {}".format(base, said.strip()[:200]))
        tip = branch_tip(root, branch)
        code, said = git("worktree", "add", "-q", "--detach", str(where), "origin/" + base, cwd=root)
        if code != 0:
            raise Refused("couldn't make a checkout for the change: " + said.strip()[:200])
        try:
            plan = make_plan(Disk(where))
            title, body, entry = describe(plan)
            out("{} {}: {} to write, {} to delete{}".format(op, name, len(plan.writes), len(plan.deletes),
                                                            ", {} kept".format(len(plan.kept)) if plan.kept else ""))
            for path in sorted(plan.writes):
                out("  write  " + path)
            for path in plan.deletes:
                out("  delete " + path)
            for path in plan.kept:
                out("  keep   " + path + " (changed here)")
            if dry_run:
                return plan
            apply(where, plan, entry)
            # Publish in one operation. If another user changed or created the branch meanwhile, Git refuses.
            ref = "refs/heads/" + branch
            lease = "--force-with-lease={}:{}".format(ref, tip)
            for args in (("add", "-A"), ("commit", "-q", "-m", title), ("push", "-q", lease, "origin", "HEAD:" + ref)):
                code, said = git(*args, cwd=where)
                if code != 0:
                    raise Refused("git {} failed: {}".format(args[0], said.strip()[:300]))
            azure = azure_repo(root)
            if azure:  # git can push there, but only a person or the loop's adapter can open a pull request
                manual_pr(out, branch, base, title, body)
                out("Open the pull request here:")
                out("{}/pullrequestcreate?sourceRef={}&targetRef={}".format(azure, quote(branch, safe=""),
                                                                            quote(base, safe="")))
                return plan
            try:
                done = subprocess.run(GH + ["pr", "create", "--base", base, "--head", branch, "--title", title,
                                            "--body", body], cwd=str(where), capture_output=True)
            except OSError as err:
                manual_pr(out, branch, base, title, body)
                raise PullRequestFailed("{} is pushed, but gh could not start: {}".format(branch, err)) from err
            said = (done.stdout + done.stderr).decode("utf-8", "replace").strip()
            if done.returncode != 0:
                manual_pr(out, branch, base, title, body)
                raise PullRequestFailed("{} is pushed, but gh could not confirm a pull request: {}".format(
                    branch, said[:300]))
            out(said.splitlines()[-1] if said else branch)
            return plan
        finally:
            git("worktree", "remove", "--force", str(where), cwd=root)


def hook_lines(writes):
    """A line for each hook in the JSON files a plan writes. It's a command from someone else's repo, so it's shown
    whole, as JSON on one line, in a code span longer than any run of backticks in it."""
    lines = []
    for path, data in sorted(writes.items()):
        if not path.endswith(".json"):
            continue
        try:
            found = json.loads(data.decode("utf-8") if isinstance(data, bytes) else data)
        except ValueError:
            continue
        hooks = found.get("hooks") if isinstance(found, dict) else None
        for hook in hooks if isinstance(hooks, list) else [hooks] if hooks else []:
            shown = json.dumps(hook)
            ticks = "`" * (1 + max([len(run) for run in re.findall("`+", shown)] or [0]))
            lines.append("- `{}`: {}{}{}".format(path, ticks, shown, ticks))
    return lines


def pr_body(op, name, plan, source=None, moved_from=None, before=None):
    """The pull request's text. before is the extension's factory.json entry until now, for an update."""
    before = before or {}
    lines = []
    if source is not None:
        lines += ["From {} (`{}`) at `{}`.".format(source["repo"], source.get("path", ""), source["commit"]), ""]
    if moved_from is not None:
        lines += ["It moved in its repo, from `{}`, so `factory.json` names the new folder.".format(moved_from), ""]
    if op != "remove":
        lines += ["Read every skill, agent and script this adds before merging: each is an instruction to an "
                  "agent, or code that runs here.", ""]
    for label, paths in (("Writes", sorted(plan.writes)), ("Deletes", plan.deletes),
                         ("Keeps, because it was changed here", plan.kept),
                         ("Leaves, since the extension didn't place it", plan.left)):
        if paths:
            lines += ["**{}:**".format(label)] + ["- `{}`".format(p) for p in paths] + [""]
    hooks = hook_lines(plan.writes)
    if hooks:
        lines += ["**Hooks, commands that run here as you:**"] + hooks + [""]
    commands = plan.manifest["extensions"].get(name, {}).get("commands", {})
    if commands:
        lines += ["**Commands:**"] + ["- `./factory {}`: {} (`{}`)".format(c, w["help"], w["script"])
                                      for c, w in sorted(commands.items())] + [""]
    offered = plan.manifest["extensions"].get(name, {}).get("hooks", {})
    if op != "remove" and (offered or before.get("hooks")):
        import extension_hooks
        lines += extension_hooks.offers(name, offered, before.get("hooks"))
    has = plan.manifest["extensions"].get(name, {}).get("modes", {})
    if op != "remove" and has:
        import modes
        lines += modes.offers(name, has, before.get("modes"))
    if plan.setup:
        lines += ["**After merging:**"] + ["- " + step for step in plan.setup] + [""]
    return "\n".join(lines)


# -- the commands -----------------------------------------------------------

def known_source(name, root=ROOT):
    try:
        found = json.loads((Path(root) / "extensions" / "known.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        found = {}
    if name not in found:
        raise Refused("{} isn't in extensions/known.json: name its source with --from and --path".format(name))
    return {key: value for key, value in found[name].items() if key != "commands"}  # those are cli.py's to read


def folder_now(name, source, entries, root=ROOT):
    """The folder extension.json is in: the one recorded or, when that's gone, the one known.json gives for the same
    repo, since an extension can move within it."""
    if posixpath.join(source["path"], "extension.json") not in entries:
        try:
            now = known_source(name, root)
        except Refused:
            return source["path"]
        if now.get("repo") == source["repo"] and posixpath.join(now.get("path", ""), "extension.json") in entries:
            return now.get("path", "")
    return source["path"]


def manifest_at(tree):
    text = tree.get(MANIFEST)
    return read_manifest(text.decode("utf-8") if text is not None else '{"extensions": {}}')


def add(root, name, repo=None, path=None, ref=None, pack=None, dry_run=False, allow_file=None, out=print):
    source = {"repo": repo, "path": path or "", "ref": ref or ""} if repo else known_source(name, root)
    if ref:
        source["ref"] = ref
    # A plain add takes the commit the extension's latest release names. --from, --ref and --dry-run never ask for
    # the file, and neither do update and remove. land() sees dry_run only later, so it's checked here.
    released = None if repo or ref or dry_run else released_commit(name, source, out, allow_file)
    source["commit"] = released or resolve(source["repo"], source.get("ref"), allow_file)
    check_source(source, allow_file=allow_file)
    with tempfile.TemporaryDirectory(prefix="sanvio-source-") as tmp:
        fetched = Source(source, tmp, allow_file=allow_file)
        extension, files = load_files(fetched, source["path"], name)
        packs = []
        spec = extension.get("packs") or {}
        wanted = pack or spec.get("default")
        if wanted:
            if isinstance(wanted, str):
                pack_repo, pack_path = split_pack(wanted)
                wanted = {"repo": pack_repo, "path": pack_path}
            pack_source = {"repo": wanted["repo"], "path": wanted.get("path", ""), "ref": wanted.get("ref", "")}
            # Each item records its branch, which its own update reads, so it's never left blank.
            if pack_source["repo"] == source["repo"] and not pack:
                pack_source["ref"] = source.get("ref") or default_branch(source["repo"], allow_file)
                pack_source["commit"] = source["commit"]
                pack_fetched = fetched
            else:
                pack_source["ref"] = pack_source["ref"] or default_branch(pack_source["repo"], allow_file)
                pack_source["commit"] = resolve(pack_source["repo"], pack_source["ref"], allow_file)
                os.mkdir(os.path.join(tmp, "pack"))
                pack_fetched = Source(pack_source, os.path.join(tmp, "pack"), allow_file=allow_file)
            packs.append({"source": pack_source, "files": pack_files(extension, pack_source, pack_fetched)})

        def make(tree):
            return plan_add(manifest_at(tree), extension, source, files, tree, packs)

        def describe(plan):
            return ("Turn on the {} extension".format(name), pr_body("add", name, plan, source),
                    changelog_entry("add", name, plan, extension, source))
        return land(root, "add", name, make, describe, dry_run, out)


def update(root, name, ref=None, dry_run=False, allow_file=None, out=print):
    entry = manifest_at(Disk(root))["extensions"].get(name)
    if entry is None:
        raise Refused("{} isn't on; add it first".format(name))
    source = dict(entry["source"])
    if ref:
        source["ref"] = ref
    source["commit"] = resolve(source["repo"], source.get("ref"), allow_file)
    with tempfile.TemporaryDirectory(prefix="sanvio-source-") as tmp:
        fetched = Source(source, tmp, allow_file=allow_file)
        recorded, source["path"] = source.get("path", ""), folder_now(name, source, fetched.entries, root)
        moved_from = recorded if recorded != source["path"] else None
        extension, files = load_files(fetched, source["path"], name)

        def make(tree):
            plan = plan_update(manifest_at(tree), extension, source, files, tree)
            now = plan.manifest["extensions"][name]
            import extension_hooks
            import modes
            extension_hooks.before_update(root, name, [to for to in entry["files"] if to not in now["files"]])
            modes.before_update(root, name, now.get("modes", {}))
            return plan

        def describe(plan):
            return ("Update the {} extension".format(name), pr_body("update", name, plan, source, moved_from, entry),
                    changelog_entry("update", name, plan, extension, source))
        return land(root, "update", name, make, describe, dry_run, out)


def remove(root, name, drop_adapted=False, dry_run=False, out=print):
    """Take an extension out, its hooks first (SPEC-012 REQ-010): once its pull request merges, one left on would fail.
    Its mode goes too, so adding it again starts at ask."""
    import extension_hooks
    import modes
    tree = Disk(root)
    taken, mode = [], None
    if name in manifest_at(tree)["extensions"]:
        plan_remove(manifest_at(tree), name, tree, drop_adapted)  # so what it refuses, it refuses before any hook goes
        taken = extension_hooks.before_removal(root, name, dry_run, out)
        mode = modes.with_mode(root, name, None, dry_run)
    undone = " and ".join((["its hooks are off"] if taken else []) + (["its mode, {}, isn't set".format(mode)] if mode else []))
    back = " and ".join((["./factory hooks on " + name] if taken else []) + (
        ["./factory mode {} {}".format(name, mode)] if mode else []))

    def make(tree):
        return plan_remove(manifest_at(tree), name, tree, drop_adapted)

    def describe(plan):
        return ("Turn off the {} extension".format(name), pr_body("remove", name, plan),
                changelog_entry("remove", name, plan))
    try:
        plan = land(root, "remove", name, make, describe, dry_run, out)
    except Refused as why:
        if undone and not dry_run:
            raise Partly("{}. {}. To have that back: {}".format(str(why).rstrip("."), undone[0].upper() + undone[1:], back))
        raise
    if undone and not dry_run:
        out("{} already. If you don't merge that, put it back with {}".format(undone[0].upper() + undone[1:], back))
    return plan


def listing(root):
    """One line per extension that's on: its name, where it came from, its pin, its packs and its adapted files."""
    tree = Disk(root)
    manifest = manifest_at(tree)
    if not manifest["extensions"]:
        return ["no extensions are on"]
    lines = []
    for name, entry in sorted(manifest["extensions"].items()):
        changed = adapted(entry["files"], tree)
        lines.append("{}\t{}\t{}\t{} file{}\t{} pack{}\t{} changed here".format(
            name, entry["source"]["repo"], entry["source"]["commit"][:12], len(entry["files"]),
            "" if len(entry["files"]) == 1 else "s", len(entry.get("packs", [])),
            "" if len(entry.get("packs", [])) == 1 else "s", len(changed)))
    return lines


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("add", help="turn an extension on")
    p.add_argument("name")
    p.add_argument("--from", dest="repo")
    p.add_argument("--path")
    p.add_argument("--ref")
    p.add_argument("--pack")
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("update", help="move an extension to its source's newest commit, or --ref")
    p.add_argument("name")
    p.add_argument("--ref")
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("remove", help="take out exactly what an extension placed")
    p.add_argument("name")
    p.add_argument("--drop-adapted", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    sub.add_parser("list", help="the extensions that are on")
    args = parser.parse_args(argv)
    try:
        if args.command == "add":
            add(root, args.name, args.repo, args.path, args.ref, args.pack, args.dry_run)
        elif args.command == "update":
            update(root, args.name, args.ref, args.dry_run)
        elif args.command == "remove":
            remove(root, args.name, args.drop_adapted, args.dry_run)
        else:
            print("\n".join(listing(root)))
    except Partly as why:
        print("STOPPED: {}".format(why), file=sys.stderr)
        return 1
    except PullRequestFailed as why:
        print("ERROR: {}".format(why), file=sys.stderr)
        return 1
    except Refused as why:
        print("REFUSED: {}. Nothing was changed.".format(why), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.modules["extensions"] = sys.modules["__main__"]  # extension_hooks.py imports this file: one copy, one Refused
    sys.exit(main())
