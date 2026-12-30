#!/usr/bin/env python3
"""Turn the hooks an extension offers on and off (SPEC-012).

    ./factory hooks                            # every hook in loop.json, and those on offer that are off
    ./factory hooks on <extension> [<hook>]    # show what would run, ask, and add it to loop.json
    ./factory hooks off <extension> [<hook>]   # take it out

An extension offers a hook in its extension.json, and factory.json records it. Adding or updating an extension never
turns one on: a person does, here, after seeing it. What's written is an ordinary entry whose command starts
"{python} scripts/<the extension's script>", which is how it's known again; one a person wrote another way is theirs,
and nothing here edits it. scripts/hooks.py runs them. Standard library only, Python 3.9+.

From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import extensions  # noqa: E402 (beside this file)
import hooks  # noqa: E402
import loop  # noqa: E402 (the points a hook can go at, and whether the loop is running)

Refused = extensions.Refused
PYTHON = hooks.PYTHON
KEYS = {"at", "script", "args", "timeout", "every", "on_fail", "help", "needs"}
PASSED_ON = ("timeout", "every", "on_fail")
WORD = re.compile(r"[A-Za-z0-9._/=:-]+")  # nothing a shell on any system acts on
SCRIPT = re.compile(r"(?<![\w./\\-])(?:\.[/\\])?(scripts[/\\][\w./\\-]+\.py)(?![\w.])")
WHEN = {"loop": ("before the loop starts", "while the loop runs", "after the loop ends"),
        "discover": ("before each look for an issue", "while it looks for an issue", "after each look for an issue"),
        "issue": ("before each issue", "while an issue is worked", "after each issue ends"),
        "shape": ("before each plan", "while a plan is written", "after each plan"),
        "build": ("before each build", "while the agent builds", "after each build"),
        "validate": ("before the tests and the review", "while the tests and the review run",
                     "after the tests and the review"),
        "scale": ("before each pull request opens", "while a pull request is opened", "after each pull request opens"),
        "pr": ("", "", "after a pull request is merged or closed")}


# -- what an extension offers ----------------------------------------------

def check_offered(offered, files):
    """Refused unless each hook an extension offers is one the loop would take, runs a script the extension itself
    places, and gives it words no shell acts on (REQ-002)."""
    if not isinstance(offered, dict):
        raise Refused("hooks must map a name to when it runs, its script and its help")
    for name, what in offered.items():
        def no(why):
            raise Refused("the hook {} {}".format(name, why))
        if not extensions.NAME.match(name):
            raise Refused("the hook {!r} isn't lowercase letters, digits and dashes".format(name))
        if not isinstance(what, dict) or set(what) - KEYS:
            no("may hold only {}".format(", ".join(sorted(KEYS))))
        about, script, args = what.get("help"), what.get("script"), what.get("args", [])
        if not isinstance(about, str) or not about.strip() or "\n" in about:
            no("needs one line of help")
        if not isinstance(script, str) or not re.fullmatch(r"scripts/[\w./-]+\.py", script) or script not in files \
                or script in extensions.CORE:
            no("runs {!r}, which isn't a .py file in scripts/ that the extension places".format(script))
        if not isinstance(args, list) or not all(isinstance(arg, str) and WORD.fullmatch(arg) for arg in args):
            no("has an argument with something other than letters, digits and . _ / = : -")
        needs = what.get("needs", {})
        if not isinstance(needs, dict) or not all(re.fullmatch(r"[a-z_]+(\.[a-z_]+)*", key) and isinstance(why, str)
                                                  and why.strip() and "\n" not in why for key, why in needs.items()):
            no("must give in needs each setting loop.json has to hold, and one line on what goes there")
        why = hooks.entry_problem(entry(what), loop.HOOK_POINTS, loop.HOOKS_MAY_BLOCK, loop.HOOKS_MAY_FIX)
        if why:
            no(why)


def entry(what):
    """The loop.json entry for a hook on offer."""
    out = {"at": what.get("at"), "run": " ".join([PYTHON, what["script"]] + what.get("args", []))}
    out.update({key: what[key] for key in PASSED_ON if key in what})
    return out


def amount(seconds):
    if seconds >= 120 and seconds % 60 == 0:
        return "{:g} minutes".format(seconds / 60)
    return "{:g} seconds".format(seconds)


def when(hook):
    """When an entry runs and for how long, in words."""
    part, step = hook["at"].split(":")
    text = "{} ({})".format(WHEN[step][("pre", "during", "post").index(part)], hook["at"])
    if "every" in hook:
        return "{}, again every {}".format(text, amount(hook["every"]))
    if part == "during" and "timeout" not in hook:
        return text + ", until that ends"
    return "{}, for up to {}".format(text, amount(hook.get("timeout", hooks.TIMEOUT)))


def if_it_fails(hook):
    if hook.get("on_fail") == "fix":
        return "what it found goes back to the builder to fix. If it couldn't check at all, the issue is blocked"
    if hook.get("on_fail") != "block":
        return "the loop says so and goes on"
    return {"pre:loop": "the loop doesn't start", "pre:discover": "no issue is taken until it passes"}.get(
        hook["at"], "the issue is blocked, and a person looks")


# -- loop.json --------------------------------------------------------------

def read_settings(root):
    """loop.json as a dict, sound enough to change, or Refused."""
    path = Path(root) / "loop.json"
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as err:
        raise Refused("loop.json can't be read ({}). Fix it first".format(err))
    if not isinstance(found, dict):
        raise Refused("loop.json must hold one JSON object. Fix it first")
    why = None if "hooks" not in found and "metrics" not in found else loop.hooks_problem(dict({"hooks": []}, **found))
    if why:
        raise Refused("loop.json's hooks can't be used: {}. Fix that first".format(why))
    return found


def write_settings(root, settings):
    """settings in loop.json, or no file when there's nothing."""
    path = Path(root) / "loop.json"
    if settings:
        path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    elif path.exists():
        path.unlink()


def has(settings, dotted):
    """Whether loop.json holds something at a dotted name, such as findings.scans."""
    for key in dotted.split("."):
        settings = settings.get(key) if isinstance(settings, dict) else None
    return bool(settings)


def scripts_in(hook):
    """The scripts/ files an entry's command names."""
    return {found.replace("\\", "/") for found in SCRIPT.findall(hook["run"])}


def ours(hook):
    """The script of an entry `on` wrote, or None for one a person did."""
    if loop.gateways(hook) or not hook["run"].startswith(PYTHON + " "):
        return None
    words = hook["run"].split()
    return words[1] if len(words) > 1 else None


def sort_out(settings, extension):
    """What loop.json has of one extension's: ({hook name: position}, on as offered now; {position: hook name or None},
    written by `on` but not as offered now; [position], a person's own that run its scripts)."""
    offered, files = extension.get("hooks", {}), extension.get("files", {})
    on_now, stale, theirs = {}, {}, []
    for position, hook in enumerate(settings.get("hooks", [])):
        if loop.gateways(hook):
            continue
        name = next((n for n, what in offered.items() if entry(what) == hook and n not in on_now), None)
        if name:
            on_now[name] = position
        elif ours(hook) in files:
            stale[position] = None
        elif scripts_in(hook) & set(files):
            theirs.append(position)
    for position in stale:  # which hook an older entry was: the one at the same point, or its script's only one
        hook = settings["hooks"][position]
        same = [n for n, what in offered.items() if what["script"] == ours(hook) and n not in on_now]
        at = [n for n in same if offered[n]["at"] == hook["at"]]
        stale[position] = at[0] if at else same[0] if len(same) == 1 else None
    return on_now, stale, theirs


def loops_running(root):
    """Whether a loop of this factory's, its own or a project's, is running here."""
    state = Path(root) / ".loop"
    for path in [state / "status.json"] + sorted((state / "projects").glob("*/status.json")):
        try:
            found = json.loads(path.read_text(encoding="utf-8"))
            if found.get("running") and type(found.get("pid")) is int and loop.pid_alive(found["pid"]):
                return True
        except (OSError, ValueError, AttributeError):
            continue
    return False


# -- the commands -----------------------------------------------------------

def extension_on(root, name):
    entry_of = extensions.manifest_at(extensions.Disk(root))["extensions"].get(name)
    if entry_of is None:
        raise Refused("the {} extension isn't on. Turn it on: ./factory add {}".format(name, name))
    return entry_of


def picked(name, extension, hook):
    offered = extension.get("hooks", {})
    if not offered:
        raise Refused("the {0} extension offers no hooks. If its guide says it does, update it: ./factory update "
                      "{0}".format(name))
    if hook and hook not in offered:
        raise Refused("the {} extension offers no hook called {}. It has {}".format(name, hook, ", ".join(sorted(offered))))
    return [hook] if hook else sorted(offered)


def described(name, what, before=None):
    """One hook on offer, as the lines a person says yes to."""
    now = entry(what)
    out = ["  {}: {}".format(name, what["help"]), "      Runs {}".format(when(now)),
           "      {}".format(now["run"].replace(PYTHON + " ", "", 1)), "      If it fails: {}".format(if_it_fails(now))]
    if before:
        out.append("      It replaces: {}".format(json.dumps(before, ensure_ascii=False)))
    return out


def said_yes(question):
    if not sys.stdin or not sys.stdin.isatty():
        return False
    try:
        return input(question + " [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


def restart(root, out):
    if loops_running(root):
        out("The loop is running with the hooks it started with. Stop it and start it again: ./factory stop")


def apart(settings):
    """The projects with "hooks" of their own in loop.json. Those replace the factory's, so its hooks never run there."""
    projects = settings.get("projects")
    return [name for name, own in sorted(projects.items()) if isinstance(own, dict) and "hooks" in own] \
        if isinstance(projects, dict) else []


def turn_on(root, name, hook=None, yes=False, out=print):
    extension, settings = extension_on(root, name), read_settings(root)
    offered = extension.get("hooks", {})
    wanted = picked(name, extension, hook)
    on_now, stale, theirs = sort_out(settings, extension)
    replaces = {n: position for position, n in stale.items() if n in wanted}
    todo = [n for n in wanted if n not in on_now]
    if not todo:
        out("Already on: {}".format(", ".join(wanted)))
        return 0
    missing = {key: why for n in todo for key, why in offered[n].get("needs", {}).items() if not has(settings, key)}
    if missing:
        raise Refused("loop.json has to hold {} first. {}".format(
            " and ".join(sorted(missing)), " ".join(missing[key] for key in sorted(missing))))
    out("{} offers {}:".format(name, "this hook" if len(todo) == 1 else "these hooks"))
    for n in todo:
        out("\n".join(described(n, offered[n], settings["hooks"][replaces[n]] if n in replaces else None)))
    for position in theirs:
        out("  You already have one of your own that runs its script, and both would run: {}".format(
            json.dumps(settings["hooks"][position], ensure_ascii=False)))
    if extension.get("modes"):
        import modes
        mode = modes.current(settings, name, root)[0]
        out("It runs in the mode {} is in, {}: {}".format(name, mode, extension["modes"][mode]))
    out("It applies to every repo this factory's loop works, those in projects/ included.")
    if apart(settings):
        out('Not {}: the "hooks" of its own under "projects" in loop.json replace these. To have them there too, copy '
            "what this adds into that list.".format(", ".join(apart(settings))))
    if not yes and not said_yes("Turn {} on?".format("it" if len(todo) == 1 else "them")):
        out("Nothing was changed." + ("" if sys.stdin and sys.stdin.isatty() else
                                      " Once a person has said yes to that, add --yes"))
        return 2
    entries = list(settings.get("hooks", []))
    for n in todo:
        if n in replaces:
            entries[replaces[n]] = entry(offered[n])
        else:
            entries.append(entry(offered[n]))
    write_settings(root, dict(settings, hooks=entries))
    out("On, in loop.json: {}".format(", ".join(todo)))
    restart(root, out)
    return 0


def turn_off(root, name, hook=None, dry_run=False, out=print):
    """Take out what `on` wrote for an extension, or for one of its hooks. The entries taken out."""
    extension, settings = extension_on(root, name), read_settings(root)
    if hook:
        picked(name, extension, hook)
    on_now, stale, theirs = sort_out(settings, extension)
    gone = sorted([p for n, p in on_now.items() if hook in (None, n)] + [p for p, n in stale.items() if hook in (None, n)])
    entries = settings.get("hooks", [])
    for position in theirs:
        out("Left as it is, because you wrote it: {}".format(json.dumps(entries[position], ensure_ascii=False)))
    if not gone:
        return []
    taken = [entries[position] for position in gone]
    for one in taken:
        out("{}: {}".format("Would turn off" if dry_run else "Off", json.dumps(one, ensure_ascii=False)))
    if not dry_run:
        left = dict(settings, hooks=[one for p, one in enumerate(entries) if p not in gone])
        if not left["hooks"]:
            del left["hooks"]
        write_settings(root, left)
        restart(root, out)
    return taken


def before_removal(root, name, dry_run=False, out=print):
    """What removing an extension does to its hooks first: turn off those `on` wrote (REQ-010), or Refused, with nothing
    changed, when a person's own entry runs its script and would break (REQ-013). The entries taken out."""
    extension, settings = extension_on(root, name), read_settings(root)
    theirs = sort_out(settings, extension)[2]
    if theirs:
        raise Refused("a hook you wrote in loop.json runs its script, and would fail without it: {}. Take that out "
                      "first".format(json.dumps(settings["hooks"][theirs[0]], ensure_ascii=False)))
    return turn_off(root, name, dry_run=dry_run, out=out)


def before_update(root, name, dropped):
    """Refused when an update drops a script a hook in loop.json runs: once merged, that hook would fail, and nothing
    would tie it to the extension any more (REQ-015)."""
    if not dropped:
        return
    for hook in read_settings(root).get("hooks", []):
        gone = set() if loop.gateways(hook) else scripts_in(hook) & set(dropped)
        if gone:
            raise Refused("the update drops {}, which a hook in loop.json runs: {}. {}, then update".format(
                sorted(gone)[0], json.dumps(hook, ensure_ascii=False),
                "Turn it off with ./factory hooks off " + name if ours(hook) else "You wrote that one, so take it out"))


def show(root, out=print):
    settings = read_settings(root)
    manifest = extensions.manifest_at(extensions.Disk(root))["extensions"]
    whose, off, entries = {}, [], settings.get("hooks", [])
    for name, extension in sorted(manifest.items()):
        on_now, stale, theirs = sort_out(settings, extension)
        whose.update({p: "{}, from {}".format(n, name) for n, p in on_now.items()})
        whose.update({p: "from {}, but not as it's offered now: ./factory hooks on {}".format(name, name) for p in stale})
        whose.update({p: "yours, running {}'s script".format(name) for p in theirs})
        waiting = set(on_now) | {n for n in stale.values() if n}
        off += [(name, n, what) for n, what in sorted(extension.get("hooks", {}).items()) if n not in waiting]
    out("On, in loop.json:" if entries else "No hooks are on.")
    for position, hook in enumerate(entries):
        out("  {:<16} {}  ({})".format(
            hook.get("at", ""), hook.get("run", ""),
            whose.get(position, "the gateway's, for {}".format(hook.get("for")) if loop.gateways(hook) else "yours")))
    if entries and apart(settings):
        out('Not for {}: the "hooks" of its own under "projects" in loop.json replace these.'.format(", ".join(apart(settings))))
    if off:
        out("On offer, and off:")
        for name, n, what in off:
            out("  {}: {}\n      {}\n      ./factory hooks on {} {}".format(n, what["help"], when(entry(what)), name, n))
    return 0


def problems(root):
    """(failures, warnings) about loop.json's hooks, for ./factory check (REQ-012)."""
    settings = read_settings(root)
    failed = ["{} runs {}, which isn't there".format(hook["at"], script) for hook in settings.get("hooks", [])
              if not loop.gateways(hook) for script in sorted(scripts_in(hook)) if not (Path(root) / script).is_file()]
    warned = []
    for name, extension in sorted(extensions.manifest_at(extensions.Disk(root))["extensions"].items()):
        if sort_out(settings, extension)[1]:
            warned.append("a hook of {0}'s isn't as it's offered now, so what you approved still runs. See the change: "
                          "./factory hooks on {0}".format(name))
    return failed, warned


def offers(name, now, before=None):
    """The pull request's lines on the hooks an extension offers; with before, what it offered until now, also what
    changed (REQ-001, REQ-011)."""
    lines = []
    for n, what in sorted(now.items()):
        lines.append("- `{}`: {}. Runs {}: `{}`. If it fails, {}".format(
            n, what["help"], when(entry(what)), entry(what)["run"].replace(PYTHON + " ", "", 1), if_it_fails(entry(what))))
        old = (before or {}).get(n)
        if old and entry(old) != entry(what):
            lines.append("  - It was: `{}`".format(json.dumps(entry(old), ensure_ascii=False)))
    lines += ["- `{}` is no longer offered".format(n) for n in sorted(set(before or {}) - set(now))]
    if not lines:
        return []
    note = ("One that's on keeps running as you approved it, until you say yes to the change."
            if before else "Each is off until you turn it on.")
    return ["**Hooks it offers.** {} `./factory hooks on {}` shows what would run and asks.".format(note, name),
            ""] + lines + [""]


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("show", help="every hook in loop.json, and those on offer that are off (the default)")
    p = sub.add_parser("on", help="show what an extension's hooks would run, ask, and turn them on")
    p.add_argument("extension")
    p.add_argument("hook", nargs="?", help="this one only")
    p.add_argument("--yes", action="store_true", help="a person has seen what it prints and said yes")
    p = sub.add_parser("off", help="turn an extension's hooks off")
    p.add_argument("extension")
    p.add_argument("hook", nargs="?", help="this one only")
    args = parser.parse_args(argv)
    try:
        if args.command == "on":
            return turn_on(root, args.extension, args.hook, args.yes)
        if args.command == "off":
            if not turn_off(root, args.extension, args.hook):
                print("Nothing to turn off")
            return 0
        return show(root)
    except Refused as why:
        print("REFUSED: {}. Nothing was changed.".format(str(why).rstrip(".")), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
