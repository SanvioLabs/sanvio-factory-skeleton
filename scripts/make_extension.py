#!/usr/bin/env python3
"""Start an extension of your own, and try it before anyone adds it (SPEC-009).

    ./factory new <name or folder> [--about "One line"]  # the starter files, in projects/my-extensions/<name>
    ./factory try <name or folder>                       # check it as add would, and run its tests
    ./factory try <name or folder> <command> [...]       # run one of its commands

try puts the extension into a throwaway copy of this factory and runs it there, so nothing here changes and nothing
has to be pushed. The copy has your factory's files and loop.json, and no git history, .loop/ or projects/. What it
runs is your code, running as you, in the folder you're in.

Standard library only, Python 3.9+.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import extensions  # noqa: E402 (beside this file)
from extensions import Refused  # noqa: E402

HOME = "projects/my-extensions"  # where a bare name goes: projects/ holds repos of their own, and git here ignores it
TO_WRITE = "What {} does, in one line"
# A local folder has no address or commit yet. These are written only in the throwaway copy.
LOCAL = {"repo": "https://localhost/not-pushed-yet", "ref": "", "commit": "0" * 40}

SCRIPT = '''#!/usr/bin/env python3
"""{about}.

    ./factory {name} [words]
"""
import argparse
import sys


def main(argv=None):
    parser = argparse.ArgumentParser(description="{about}")
    parser.add_argument("words", nargs="*", help="anything, until you write what this takes")
    args = parser.parse_args(argv)
    print("{name} works. You said: " + (" ".join(args.words) or "nothing"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''
TEST = '''"""The {name} extension. Runs in a factory, as add places it: ./factory try {name}."""
import contextlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import {module}  # noqa: E402


class {title}(unittest.TestCase):
    def test_it_says_what_it_was_given(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual({module}.main(["two", "words"]), 0)
        self.assertIn("two words", out.getvalue())


if __name__ == "__main__":
    unittest.main()
'''


def folder_for(typed, root):
    """The extension's folder: a bare name's is in projects/my-extensions, and a path is taken from where you are."""
    if extensions.NAME.match(typed) and not Path(typed).is_dir():
        return Path(root) / HOME / typed
    return Path(typed).resolve()


def repo_of(folder):
    """The top of the git repo folder is in, or would be in, or None."""
    here = folder
    while not here.is_dir():
        here = here.parent
    code, out = extensions.git("rev-parse", "--show-toplevel", cwd=here)
    return Path(out.strip()).resolve() if code == 0 and out.strip() else None


def shown(path, root):
    """path as a person here would type it."""
    for base in (Path.cwd(), Path(root)):
        try:
            return path.relative_to(base).as_posix()
        except ValueError:
            continue
    return str(path)


def new(typed, about=None, root=ROOT, out=print):
    root = Path(root).resolve()
    if about is not None and (not about.strip() or re.search(r'["\\|{}\r\n]', about)):
        raise Refused("--about is one plain line, without quotes, braces, | or \\")
    folder = folder_for(typed, root)
    name = folder.name
    if not extensions.NAME.match(name):
        raise Refused("{!r} isn't an extension's name: use lowercase letters, digits and dashes".format(name))
    module = name.replace("-", "_")
    script, test = "scripts/{}.py".format(module), "tests/test_{}.py".format(module)
    extensions.check_to(script), extensions.check_to(test)
    about = about.strip().rstrip(".") if about else TO_WRITE.format(name)
    commands = {name: {"script": script, "help": about}}
    extensions.check_commands(commands, {script})
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise Refused("{} is there already".format(shown(folder, root)))
    home = root / HOME
    if folder.parent == home and repo_of(home) in (None, root):
        home.mkdir(parents=True, exist_ok=True)
        code, said = extensions.git("init", "-q", cwd=home)
        if code != 0:
            raise Refused("couldn't make {} a git repo: {}".format(HOME, said.strip()[:200]))
    top = repo_of(folder)
    if top == root:
        raise Refused("an extension needs a repo of its own, not this factory's: use a name alone, for {}, or a folder "
                      "outside this repo".format(HOME))
    top = top or folder.parent
    where = folder.relative_to(top).as_posix()
    files = {script: SCRIPT.format(name=name, about=about),
             test: TEST.format(name=name, module=module, title="".join(p.capitalize() for p in name.split("-")))}
    found = {"name": name, "description": about, "commands": commands,
             "files": [{"from": "{}/{}".format(where, path), "to": path} for path in files],
             "rows": {"scripts/README.md": ["| [`{0}.py`]({0}.py) | {1}. From the `{2}` extension |".format(
                 module, about, name)]}, "setup": []}
    files["extension.json"] = json.dumps(found, indent=2) + "\n"
    for path, text in files.items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_bytes(text.encode("utf-8"))  # LF on every system
    again = name if folder.parent == home else shown(folder, root)
    out("Made {}:".format(shown(folder, root)))
    for path, what in (("extension.json", "what it brings, and where each file goes"),
                       (script, "what ./factory {} will run".format(name)), (test, "its tests")):
        out("  {}{}".format(path.ljust(len(test) + 2), what))
    out("Check it and run its tests:  ./factory try {}".format(again))
    out("Run its command:             ./factory try {} {} two words".format(again, name))
    return folder


class Folder:
    """An extension's files on this machine, read the way extensions.Source reads a pushed one: paths from the top of
    its repo, and nothing git ignores, since that would never be pushed."""

    def __init__(self, folder):
        self.top = repo_of(folder) or folder.parent
        self.where = folder.relative_to(self.top).as_posix()
        listed = working_files(self.top)
        self.entries = set(listed)

    def read(self, path):
        if path not in self.entries:
            raise Refused("{} isn't in {}, or git ignores it".format(path, self.top))
        real = self.top / path
        if any(part.is_symlink() for part in [real] + [p for p in real.parents if self.top in p.parents]):
            raise Refused("{} is a symlink, which add refuses".format(path))
        if real.stat().st_size > extensions.MAX_BYTES:
            raise Refused("{} is over 1 MB, which add refuses".format(path))
        return real.read_bytes()


def working_files(top):
    """Every file under top that git tracks or would add, as it is on disk now, or every file when it isn't a repo."""
    code, listed = extensions.git("ls-files", "-z", "--cached", "--others", "--exclude-standard", cwd=top)
    if code == 0:
        names = {name for name in listed.split("\0") if name}
    else:
        names = {path.relative_to(top).as_posix() for path in Path(top).rglob("*")
                 if not {".git", "__pycache__"} & set(path.relative_to(top).parts)}
    return sorted(name for name in names if (Path(top) / name).is_file())


def copy_factory(root, to):
    names = [n for n in working_files(root) if not n.startswith(("projects/", ".loop/", ".sanvio/")) or n == "projects/README.md"]
    if (root / "loop.json").is_file():
        names.append("loop.json")
    for name in set(names):
        if (root / name).is_symlink():
            continue
        (to / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(str(root / name), str(to / name))


def placed(folder, root, to):
    """The extension in folder, put into the copy of the factory at to as add would, or as update would when it's
    already on. Refused says what add would."""
    source = Folder(folder)
    extension = extensions.read_extension(source.read(source.where + "/extension.json" if source.where != "."
                                                      else "extension.json").decode("utf-8"))
    if extension["name"] != folder.name:
        raise Refused("extension.json calls it {}, and its folder is {}: make them the same".format(
            extension["name"], folder.name))
    extension["files"] = extensions.expand(extension["files"], sorted(source.entries))
    files = {item["from"]: source.read(item["from"]) for item in extension["files"]}
    tree = extensions.Disk(root)
    manifest = extensions.manifest_at(tree)
    plan = extensions.plan_update if extension["name"] in manifest["extensions"] else extensions.plan_add
    extensions.apply(to, plan(manifest, extension, dict(LOCAL, path=source.where), files, tree), "")
    return extension


def address(top):
    """The https address of the repo at top, from its origin, or None."""
    url = extensions.git("config", "--get", "remote.origin.url", cwd=top)[1].strip()
    ssh = re.fullmatch(r"(?:ssh://)?git@([A-Za-z0-9.-]+)[:/](.+)", url)
    url = "https://{}/{}".format(*ssh.groups()) if ssh else url
    return url if extensions.HOST.match(url) else None


def wait_for(command, cwd=None):
    """Run command and return its exit code. Ctrl-C reaches it too, so it ends first and the copy is cleared after."""
    running = subprocess.Popen(command, cwd=cwd)
    while True:
        try:
            return running.wait()
        except KeyboardInterrupt:
            continue


def attempt(typed, rest, root=ROOT, out=print):
    """What try does. Returns the exit code: the command's own when one is named."""
    root = Path(root).resolve()
    folder = folder_for(typed, root)
    if not (folder / "extension.json").is_file():
        raise Refused("there's no extension.json in {}".format(shown(folder, root)))
    with tempfile.TemporaryDirectory(prefix="sanvio-try-") as tmp:
        copy = Path(tmp).resolve() / root.name
        copy.mkdir()
        copy_factory(root, copy)
        extension = placed(folder, root, copy)
        commands = extension["commands"]
        if rest:
            if rest[0] not in commands:
                raise Refused("{} has no command called {}. It has: {}".format(
                    extension["name"], rest[0], ", ".join(sorted(commands)) or "none"))
            return wait_for([sys.executable, str(copy / "scripts" / "cli.py")] + rest)
        tests = [item["to"][:-3].replace("/", ".") for item in extension["files"]
                 if re.match(r"tests/test_[^/]+\.py$", item["to"])]
        out("{} can be added: {} file{}.".format(extension["name"], len(extension["files"]),
                                                  "" if len(extension["files"]) == 1 else "s"))
        if extension.get("packs"):
            out("Its pack wasn't tried: only add fetches one.")
        sys.stdout.flush()
        if tests and wait_for([sys.executable, "-m", "unittest"] + tests, cwd=str(copy)) != 0:
            out("Its tests failed.")
            return 1
    out("Its tests pass." if tests else "It has no tests: put one in tests/, and list it in extension.json.")
    if extension["description"] == TO_WRITE.format(extension["name"]):
        out("Still to write: what it does, in extension.json.")
    for command in sorted(commands):
        out("Run its command:  ./factory try {} {}".format(typed, command))
    source = Folder(folder)
    path = "" if source.where == "." else " --path " + source.where
    where = address(source.top)
    out("Once it's pushed: ./factory add {} --from {}{}".format(extension["name"], where or "https://<its repo>", path))
    return 0


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("new", help="make the starter files for an extension of your own")
    p.add_argument("extension", help="its name, for a folder in {}, or a folder to make".format(HOME))
    p.add_argument("--about", metavar="TEXT", help="what it does, in one line, for the lists that show it")
    p = sub.add_parser("try", help="run an extension from a folder here, in a throwaway copy of this factory")
    p.add_argument("extension", help="its name in {}, or its folder".format(HOME))
    p.add_argument("rest", nargs=argparse.REMAINDER, metavar="command ...",
                   help="one of its commands, and what to give it. With none, check it and run its tests")
    args = parser.parse_args(argv)
    try:
        if args.command == "new":
            new(args.extension, args.about, root)
            return 0
        return attempt(args.extension, args.rest, root)
    except Refused as why:
        print("REFUSED: {}. Nothing was changed.".format(why), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
