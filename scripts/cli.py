#!/usr/bin/env python3
"""One command for the factory: what ./factory and factory.cmd run (SPEC-009).

    ./factory                      # what you can run here, extensions included
    ./factory <command> [...]      # run it; ./factory <command> --help says more

A thin launcher. It finds the command's script and runs it in this process, with the same arguments, folder, input,
output and exit code as running the script by its path. An extension brings commands of its own: its extension.json
names them, and factory.json records them once it's on.

Standard library only, Python 3.9+.
"""
import difflib
import importlib.machinery
import importlib.util
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# command: (its script, whether the script takes the command's name as its first argument, what it does)
CORE = {
    "run": ("loop.py", True, "Take ready issues to pull requests: --once for one, --issue N for that one"),
    "stop": ("loop.py", True, "Ask a running loop to stop after its current step"),
    "check": ("check_setup.py", False, "Say whether this clone is set up, with the fix for anything that isn't"),
    "add": ("extensions.py", True, "Turn an extension on, as a pull request"),
    "update": ("extensions.py", True, "Update an extension, as a pull request"),
    "remove": ("extensions.py", True, "Take an extension out, as a pull request"),
    "list": ("extensions.py", True, "The extensions that are on"),
    "hooks": ("extension_hooks.py", False, "The hooks your extensions offer: show, on or off"),
    "mode": ("modes.py", False, "How much an extension may do without you: show or change it"),
    "new": ("make_extension.py", True, "Start an extension of your own: its starter files"),
    "try": ("make_extension.py", True, "Run your extension from a folder here, before you push it"),
    "sessions": ("sessions.py", False, "Log the sessions you hold with the agent yourself: on, off or show"),
}
# No extension may take these: help is the list, and the others are kept for later.
RESERVED = ("help", "skill", "status", "version")


def run_script(path, argv):
    """Run the script at path in this process, as python3 <path> would, with sys.argv set to argv. argv[0] is the
    command as typed, so its usage line shows that."""
    loader = importlib.machinery.SourceFileLoader("__main__", str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("__main__", loader))
    module.__spec__ = None  # as it is for a script; argparse reads it from Python 3.14 on
    sys.modules["__main__"] = module
    sys.argv = argv
    loader.exec_module(module)


def on(root):
    """(factory.json's extensions, checked, and None), or ({}, why it can't be read)."""
    import extensions  # here, not above: a core command doesn't need it
    path = Path(root) / extensions.MANIFEST
    try:
        return extensions.read_manifest(path.read_text(encoding="utf-8"))["extensions"], None
    except FileNotFoundError:
        return {}, None
    except (OSError, ValueError, extensions.Refused) as why:
        return {}, str(why)


def known(root):
    try:
        found = json.loads((Path(root) / "extensions" / "known.json").read_text(encoding="utf-8"))
        return {name: list(source.get("commands", [])) for name, source in found.items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def overview(root):
    """What can be run here, as text."""
    extensions, why = on(root)
    theirs = {command: what["help"] for entry in extensions.values() for command, what in entry.get("commands", {}).items()}
    wide = max(len(name) for name in list(CORE) + list(theirs)) + 2
    out = ["usage: ./factory <command> [arguments]", ""]
    out += ["  {}{}".format(name.ljust(wide), about) for name, (_, _, about) in CORE.items()]
    if theirs:
        out += ["", "From your extensions:"] + ["  {}{}".format(name.ljust(wide), theirs[name]) for name in sorted(theirs)]
    if why:
        out += ["", "Your extensions' commands aren't shown: {}".format(why)]
    off = sorted(set(known(root)) - set(extensions))
    if off and not why:
        out += ["", "Extensions you can add: {}".format(", ".join(off)), "  ./factory add <name>"]
    return "\n".join(out + ["", "./factory <command> --help says more."])


def find(root, command):
    """(an extension command's script, None), or (None, why there isn't one and what to do)."""
    extensions, why = on(root)
    if why:
        return None, "{}. ./factory check says more".format(why)
    for entry in extensions.values():
        if command in entry.get("commands", {}):
            return Path(root) / entry["commands"][command]["script"], None
    names = set(CORE) | {"help"} | {c for entry in extensions.values() for c in entry.get("commands", {})}
    for extension, commands in sorted(known(root).items()):
        if command in commands or command == extension:
            if extension not in extensions:
                return None, "{} comes with the {} extension, which isn't on. Turn it on: ./factory add {}".format(
                    command, extension, extension)
            if command in commands:
                return None, "the {} extension is on, but was added before it had a command. Update it: ./factory update " \
                             "{}".format(extension, extension)
            if commands:
                return None, "the {} extension's command is ./factory {}".format(extension, commands[0])
            return None, "the {} extension is on, and has no command to run".format(extension)
        names.update(commands)
    close = difflib.get_close_matches(command, sorted(names), 1)
    return None, "there's no command called {}.{} ./factory lists them all".format(
        command, " Did you mean {}?".format(close[0]) if close else "")


def main(argv=None, root=ROOT):
    args = list(sys.argv[1:] if argv is None else argv)
    if os.name == "nt":  # start programs from PATH, never from the current folder: scripts/hooks.py has the rest
        os.environ.setdefault("NoDefaultCurrentDirectoryInExePath", "sanvio-factory")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    if not args or args[0] in ("help", "--help", "-h"):
        print(overview(root))
        return 0
    command, rest = args[0], args[1:]
    if command in CORE:
        name, takes_it, _ = CORE[command]
        path, typed = Path(root) / "scripts" / name, ["factory", command] if takes_it else ["factory " + command]
    else:
        path, why = find(root, command)
        if why:
            print("factory: " + why, file=sys.stderr)
            return 2
        typed = ["factory " + command]
    if not path.is_file():
        print("factory: {} is missing. ./factory check says more".format(path.relative_to(root).as_posix()), file=sys.stderr)
        return 2
    try:
        run_script(path, typed + rest)
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
