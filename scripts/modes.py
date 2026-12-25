#!/usr/bin/env python3
"""How much an extension may do without you (SPEC-013).

    ./factory mode                          # each extension that has modes, and the one it's in
    ./factory mode <extension>              # the modes it has, and what each does
    ./factory mode <extension> <mode>       # change it

report reads and tells you. strict waits for your yes, typed at a terminal, before each step. ask, the default, does the
work here and waits for your yes before anything leaves this machine. warn goes on alone unless one of its stop rules
says a person should look. auto never waits. None of them merges, turns a hook on or changes a mode.

The mode is kept in loop.json. An extension's script calls current() once as it starts, and keeps to what it says: a mode
is never an instruction to an agent. guarded() says which files a change shouldn't touch unseen, so that means the same in
every extension. Standard library only, Python 3.9+.

From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
"""
import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import extensions  # noqa: E402 (beside this file)

Refused = extensions.Refused
MODES = ("report", "strict", "ask", "warn", "auto")  # from the least it does alone to the most
DEFAULT = "ask"
GUARDED = re.compile(
    r"(^|/)(\.env(\.[^/]*)?|[^/]*\.(pem|key|p12|pfx|tf|tfvars)|id_rsa[^/]*|dockerfile[^/]*|docker-compose[^/]*"
    r"|azure-pipelines[^/]*\.ya?ml|\.gitlab-ci\.yml|jenkinsfile|loop\.json|factory\.json)$"
    r"|(^|/)(\.github/(workflows|actions)|\.githooks|\.claude)/"
    r"|auth(?!or(?!i))|login|sign[-_]?in(?![a-z])|secret|credential|passw(or)?d", re.I)


# -- for an extension's script ---------------------------------------------

def chosen(settings):
    found = settings.get("modes", {})
    if not isinstance(found, dict):
        raise Refused('"modes" in loop.json must map an extension to its mode')
    return found


def current(settings, name, root=ROOT):
    """(the mode an extension is in, whether a person set it), from the factory's loop.json as a dict. Refused, never a
    guess, when what's set isn't a mode the extension has: the script should then do nothing (REQ-008)."""
    found = chosen(settings)
    if name not in found:
        return DEFAULT, False
    offered = extensions.manifest_at(extensions.Disk(root))["extensions"].get(name, {}).get("modes", {})
    if not isinstance(found[name], str) or found[name] not in offered:
        raise Refused("loop.json has {} on {!r}, which isn't a mode it has here: {}".format(
            name, found[name], ", ".join(m for m in MODES if m in offered) or "it has none"))
    return found[name], True


def guarded(paths, settings):
    """Those of paths, relative to their repo, that a change shouldn't touch without a person seeing it: secrets,
    sign-in, whatever builds or deploys, the factory's own controls, and what loop.json's "guarded" adds."""
    more = settings.get("guarded", [])
    if not isinstance(more, list) or not all(isinstance(one, str) and one.strip() for one in more):
        raise Refused('"guarded" in loop.json must be a list of paths, such as ["billing/**"]')
    return [path for path in paths if GUARDED.search(path)
            or any(fnmatch.fnmatchcase(path.lower(), one.lower()) for one in more)]


# -- what an extension offers ----------------------------------------------

def check_offered(offered):
    if not isinstance(offered, dict):
        raise Refused("modes must map a mode to what the extension does in it")
    for mode, line in offered.items():
        if mode not in MODES:
            raise Refused("{!r} isn't a mode: they are {}".format(mode, ", ".join(MODES)))
        if not isinstance(line, str) or not line.strip() or "\n" in line:
            raise Refused("the mode {} needs one line on what the extension does in it".format(mode))
    if DEFAULT not in offered:
        raise Refused("an extension with modes has to have {}, the one it starts in".format(DEFAULT))


def offers(name, now, before=None):
    """The pull request's lines on the modes an extension has, and with before, what each said until now."""
    if not now:
        return []
    lines = ["**Modes it has.** It starts in `{}`. `./factory mode {}` changes that.".format(DEFAULT, name), ""]
    for mode in MODES:
        if mode in now:
            lines.append("- `{}`: {}".format(mode, now[mode]))
            if before and mode in before and before[mode] != now[mode]:
                lines.append("  - It was: {}".format(before[mode]))
    lines += ["- `{}` is gone".format(mode) for mode in MODES if mode in (before or {}) and mode not in now]
    return lines + [""]


# -- changing it ------------------------------------------------------------

def with_mode(root, name, mode, dry_run=False):
    """Put an extension's mode in loop.json, or with None take it out. The one it had, or None."""
    import extension_hooks
    settings = extension_hooks.read_settings(root)
    modes = dict(chosen(settings))
    had = modes.pop(name, None)
    if mode is not None:
        modes[name] = mode
    settings = dict(settings, modes=modes)
    if not modes:
        del settings["modes"]
    if had != mode and not dry_run:
        extension_hooks.write_settings(root, settings)
    return had


def before_update(root, name, now):
    """Refused when an update no longer has the mode a person set: the script would stop, or, if the update has no modes
    at all, take no notice of it."""
    import extension_hooks
    had = chosen(extension_hooks.read_settings(root)).get(name) if (Path(root) / "loop.json").exists() else None
    if had is not None and had not in now:
        raise Refused("the update no longer has {}, the mode {} is in. {}, then update".format(
            had, name, "Move it to one it keeps with ./factory mode {}: {}".format(
                name, ", ".join(mode for mode in MODES if mode in now)) if now else "Take it out of loop.json's \"modes\""))


def extension_on(root, name):
    import extension_hooks
    offered = extension_hooks.extension_on(root, name).get("modes", {})
    if not offered:
        raise Refused("{} has no modes. Its guide says what it does by itself, if anything".format(name))
    return offered


def change(root, name, mode, yes=False, out=print):
    import extension_hooks
    offered = extension_on(root, name)
    if mode not in offered:
        raise Refused("{} has no mode called {}. It has {}".format(name, mode, ", ".join(m for m in MODES if m in offered)))
    settings = extension_hooks.read_settings(root)
    try:
        now, was_set = current(settings, name, root)
    except Refused:
        now, was_set = None, True
    if now == mode and was_set:
        out("{} is already on {}".format(name, mode))
        return 0
    out("{}, {}to {}:".format(name, "from {} ".format(now) if now else "", mode))
    out("  " + offered[mode])
    if now is None or MODES.index(mode) > MODES.index(now):
        out("It applies to every repo it works in.")
        if yes and now == "strict":
            raise Refused("{} is on strict, and leaving that takes a yes typed at a terminal, not --yes".format(name))
        if not yes and not extension_hooks.said_yes("Change it?"):
            out("Nothing was changed." + ("" if sys.stdin and sys.stdin.isatty() else
                                          " Leaving strict takes a yes typed at a terminal" if now == "strict" else
                                          " Once a person has said yes to that, add --yes"))
            return 2
    with_mode(root, name, mode)
    out("{} is on {} from its next run.".format(name, mode))
    return 0


def show(root, name=None, out=print):
    import extension_hooks
    settings = extension_hooks.read_settings(root)
    manifest = extensions.manifest_at(extensions.Disk(root))["extensions"]
    if name:
        extension_on(root, name)
    having = {n: e for n, e in sorted(manifest.items()) if e.get("modes") and name in (None, n)}
    if not having:
        out("None of the extensions that are on has modes: none pushes, posts or files anything by itself.")
    for n, entry in having.items():
        try:
            mode, was_set = current(settings, n, root)
        except Refused as why:
            out("{}: {}. It won't run until that's fixed".format(n, why))
            continue
        out("{}: {}{}. {}".format(n, mode, "" if was_set else ", not set", entry["modes"][mode]))
        own = extension_hooks.sort_out(settings, entry)[2]
        if own and not was_set:  # it does what the entry says, which can be more than ask
            out("  But a hook you wrote runs it, and with no mode set, that decides: {}".format(
                json.dumps(settings["hooks"][own[0]], ensure_ascii=False)))
        if name:
            for one in MODES:
                if one in entry["modes"] and one != mode:
                    out("  {}: {}".format(one, entry["modes"][one]))
    return 0


def problems(root):
    """What's wrong with loop.json's modes and guarded files, for ./factory check (REQ-013)."""
    import extension_hooks
    settings, wrong = extension_hooks.read_settings(root), []
    for check in [lambda: guarded([], settings)] + [lambda n=n: current(settings, n, root) for n in chosen(settings)]:
        try:
            check()
        except Refused as why:
            wrong.append(str(why))
    return wrong


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("extension", nargs="?")
    parser.add_argument("mode", nargs="?", help="one of {}".format(", ".join(MODES)))
    parser.add_argument("--yes", action="store_true", help="a person has seen what it prints and said yes")
    args = parser.parse_args(argv)
    try:
        if args.mode:
            return change(root, args.extension, args.mode, args.yes)
        return show(root, args.extension)
    except Refused as why:
        print("REFUSED: {}. Nothing was changed.".format(str(why).rstrip(".")), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
