#!/usr/bin/env python3
"""Log ordinary sessions, the ones where you talk to the agent yourself, with the loop's log levels.

    ./factory sessions on      # start logging sessions in this clone
    ./factory sessions off     # stop, and take the hooks out
    ./factory sessions show    # the last sessions: how long, how many questions, what failed

It's off until you turn it on. `on` sets "log_sessions": true in loop.json, which says the factory wants it, and puts
hooks in .claude/settings.local.json, which is this clone's own and never committed. Claude Code then runs this script
at each event below, and it adds a line to .loop/sessions.log in the loop's format (scripts/logs.py), with the start
of the session's id where the loop has an issue:

    2026-12-24T10:15:02 INFO 3f9c21ab ASKED a message of 214 characters
    2026-12-24T10:15:40 WARN 3f9c21ab FAILED Bash after 1.2s

    error  the model couldn't answer          info   start, end, each message and answer, each file changed
    warn   a tool failed or was refused       debug  every other tool, with its time, and each subagent

It never logs what anyone typed or was told, a command, an error's text or what's in a file: only an event, a tool's
name, a changed file's path, a size and a time. The loop's own agents aren't logged here, since loop.log has them.
As a hook it prints nothing and always exits 0, so a fault in it can't touch the session.

Claude Code only: other tools have no hooks this can use yet. Standard library only, Python 3.9+.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import logs  # noqa: E402 (beside this file)

SETTING = "log_sessions"
RECORDER_ARGS = ["${CLAUDE_PROJECT_DIR}/scripts/sessions.py", "hook"]
EVENTS = ("SessionStart", "UserPromptSubmit", "PostToolUse", "PostToolUseFailure", "PermissionDenied", "SubagentStart",
          "SubagentStop", "PreCompact", "Stop", "StopFailure", "SessionEnd")
WAITED_FOR = ("SessionStart", "SessionEnd")  # the rest run beside the session, so no tool call waits on its log line
EDITS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
IN_LOOP = "SANVIO_LOOP"  # the loop sets it for the agents it starts


class Refused(Exception):
    """It can't be done. The message is one line."""


def read_json(path):
    """A JSON object from path, or {} when there's no file."""
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        raise Refused("{} isn't valid JSON. Fix it and run this again".format(path.name))
    if not isinstance(found, dict):
        raise Refused("{} must hold one JSON object. Fix it and run this again".format(path.name))
    return found


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# -- turning it on and off -------------------------------------------------

def settings_file(root):
    return root / ".claude" / "settings.local.json"


def is_ours(hook):
    # The interpreter can change between installations.
    return (isinstance(hook, dict) and hook.get("type") == "command"
            and hook.get("args") == RECORDER_ARGS)


def without_ours(settings):
    """settings with this script's hooks taken out, and everything else as it was."""
    hooks = settings.get("hooks", {})
    if not isinstance(hooks, dict) or not all(isinstance(groups, list) for groups in hooks.values()):
        raise Refused("settings.local.json's hooks aren't in a shape this knows, so it's left alone")
    kept = {}
    for event, groups in hooks.items():
        left = []
        for group in groups:
            inner = group.get("hooks") if isinstance(group, dict) else None
            if isinstance(inner, list) and any(is_ours(h) for h in inner):
                inner = [h for h in inner if not is_ours(h)]
                if not inner:
                    continue
                group = dict(group, hooks=inner)
            left.append(group)
        if left:
            kept[event] = left
    settings = {k: v for k, v in settings.items() if k != "hooks"}
    return dict(settings, hooks=kept) if kept else settings


def turn_on(root=ROOT):
    path, wanted = settings_file(root), read_json(root / "loop.json")
    settings = without_ours(read_json(path))
    for event in EVENTS:
        # This Python by its full path, and no shell: on Windows, python3 can be the Store's stand-in.
        hook = {"type": "command", "command": sys.executable, "args": RECORDER_ARGS, "timeout": 5}
        if event not in WAITED_FOR:
            hook["async"] = True
        settings.setdefault("hooks", {}).setdefault(event, []).append({"hooks": [hook]})
    write_json(path, settings)
    if wanted.get(SETTING) is not True:
        write_json(root / "loop.json", dict(wanted, **{SETTING: True}))


def turn_off(root=ROOT):
    path, wanted = settings_file(root), read_json(root / "loop.json")
    if path.exists():
        left = without_ours(read_json(path))
        if left:
            write_json(path, left)
        else:
            path.unlink()
    if SETTING in wanted:
        del wanted[SETTING]
        if wanted:
            write_json(root / "loop.json", wanted)
        else:
            (root / "loop.json").unlink()


def is_on(root=ROOT):
    """(whether loop.json asks for it, whether every hook is in place and its Python still exists)."""
    try:
        wanted = read_json(root / "loop.json").get(SETTING) is True
    except Refused:
        wanted = False
    try:
        hooks = read_json(settings_file(root)).get("hooks", {})
        ready = all(any(is_ours(h) and Path(h.get("command", "")).is_file() for g in hooks.get(event, [])
                        for h in g.get("hooks", [])) for event in EVENTS)
    except (Refused, AttributeError, TypeError):
        ready = False
    return wanted, ready


# -- the hook --------------------------------------------------------------

def word(value, other="unknown"):
    """A short name out of an event, such as a tool's, or other: nothing that could be somebody's text."""
    return value if isinstance(value, str) and re.match(r"^[\w.:@/-]{1,80}$", value) else other


def took(event):
    ms = event.get("duration_ms")
    return " after {:.1f}s".format(ms / 1000) if isinstance(ms, (int, float)) and not isinstance(ms, bool) else ""


def changed(event, root):
    """The path of the file a tool changed, from the factory's root, or that it's outside."""
    given = event.get("tool_input")
    path = (given.get("file_path") or given.get("notebook_path")) if isinstance(given, dict) else None
    if not isinstance(path, str):
        return "a file"
    try:
        return (Path(event.get("cwd") or root) / path).resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, OSError):
        return "a file outside the factory"


def describe(event, root=ROOT):
    """(level, step, detail) for one event, or None for one that isn't logged."""
    name, tool = event.get("hook_event_name"), word(event.get("tool_name"), "a tool")
    if name == "SessionStart":
        return "info", "START", "{}, {}".format(word(event.get("source")), word(event.get("model"), "model not given"))
    if name == "SessionEnd":
        return "info", "END", word(event.get("reason"))
    if name == "UserPromptSubmit":
        return "info", "ASKED", "a message of {} characters".format(len(str(event.get("prompt") or "")))
    if name == "Stop":
        return "info", "ANSWERED", "a reply of {} characters".format(len(str(event.get("last_assistant_message") or "")))
    if name == "StopFailure":
        return "error", "NO ANSWER", word(event.get("error"))
    if name == "PostToolUse":
        if tool in EDITS:
            return "info", "CHANGED", changed(event, root)
        return "debug", "RAN", tool + took(event)
    if name == "PostToolUseFailure":
        if event.get("is_interrupt") is True:
            return "info", "INTERRUPTED", tool + took(event)
        return "warn", "FAILED", tool + took(event)
    if name == "PermissionDenied":
        return "warn", "REFUSED", tool
    if name == "PreCompact":
        return "info", "COMPACTED", word(event.get("trigger"))
    if name in ("SubagentStart", "SubagentStop"):
        return "debug", "SUBAGENT", "{} {}".format(word(event.get("agent_type"), "agent"),
                                                   "started" if name == "SubagentStart" else "ended")
    return None


def record(text, root=ROOT):
    """Add one event's line to .loop/sessions.log, when sessions are logged and the level asks for it."""
    if os.environ.get(IN_LOOP):
        return
    cfg = read_json(root / "loop.json")
    if cfg.get(SETTING) is not True:
        return
    event = json.loads(text)
    found = describe(event, root)
    if found is None or not logs.written(found[0], logs.chosen(cfg)[0]):
        return
    (root / ".loop").mkdir(exist_ok=True)
    with open(root / ".loop" / "sessions.log", "a", encoding="utf-8") as out:
        out.write(logs.line(*found, who=word(event.get("session_id"), "-")[:8]) + "\n")


# -- reading it back -------------------------------------------------------

def end_interval(one, end):
    """Count only time observed since a START, never a gap between runs of the same id."""
    start = one.pop("start")
    try:
        seconds = (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()
    except TypeError:  # mixed clock formats
        seconds = -1
    if seconds < 0:
        one["incomplete"] = True
    else:
        one["seconds"] = one.get("seconds", 0) + seconds


def summary(text, most=10):
    """The last sessions in a log, newest first, one line each."""
    found = {}
    for line in text.splitlines():
        parts = line.split(" ", 4)
        if len(parts) < 4:
            continue
        time, level, who, step = parts[:4]
        try:
            datetime.fromisoformat(time)
        except ValueError:
            continue
        one = found.setdefault(who, {"first": time, "asked": 0, "changed": set(), "warn": 0, "error": 0})
        if step == "START":
            if "start" in one:
                end_interval(one, one["last"])
                one["incomplete"] = True
            one["start"] = time
        elif "start" not in one:
            one["incomplete"] = True
        elif step == "END":
            end_interval(one, time)
        one["last"] = time
        one["asked"] += step == "ASKED"
        if step == "CHANGED" and len(parts) == 5:
            one["changed"].add(parts[4])
        if level in ("WARN", "ERROR"):
            one[level.lower()] += 1
    out = []
    for who, one in sorted(found.items(), key=lambda s: s[1]["last"], reverse=True)[:most]:
        if "start" in one:
            end_interval(one, one["last"])
            one["incomplete"] = True
        duration = "{:.0f} min".format(one["seconds"] / 60) if "seconds" in one else "duration unknown"
        if one.get("incomplete"):
            duration += " (incomplete)"
        out.append("{} {}  {}, messages {}, files changed {}, warnings {}, errors {}".format(
            one["first"].replace("T", " ")[:16], who, duration, one["asked"], len(one["changed"]), one["warn"], one["error"]))
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("on", help="log this clone's sessions")
    sub.add_parser("off", help="stop, and take the hooks out")
    sub.add_parser("show", help="the last ten sessions")
    sub.add_parser("hook", help="what Claude Code runs: one event on stdin")
    args = parser.parse_args(argv)
    if args.command == "hook":
        try:
            record(sys.stdin.buffer.read().decode("utf-8", "replace"))
        except Exception:  # a log line is never worth a session
            pass
        return 0
    try:
        if args.command == "on":
            turn_on()
            print("Sessions in this clone are logged to .loop/sessions.log, from the next one you start. \"log_level\" in "
                  "loop.json sets how much.")
        elif args.command == "off":
            turn_off()
            print("Sessions aren't logged any more. .loop/sessions.log is still there; delete it if you like.")
        else:
            path = ROOT / ".loop" / "sessions.log"
            print((summary(path.read_text(encoding="utf-8")) if path.exists() else "") or
                  "No sessions logged yet. Turn it on: ./factory sessions on")
    except Refused as err:
        print("ERROR {}".format(err), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
