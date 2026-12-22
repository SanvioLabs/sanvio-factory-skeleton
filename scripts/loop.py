#!/usr/bin/env python3
"""The loop: take a ready issue, plan it, build it, check it, open a pull request.

Usage:
    python3 scripts/loop.py run [--once] [--issue N] [--dry-run]
    python3 scripts/loop.py stop

One pass is one turn of the flywheel:

    Discover  pick the next open issue labelled loop-ready
    Shape     a fresh agent writes the smallest plan that would count
    Build     a fresh agent makes the change in a git worktree
    Validate  this script runs your tests, a second fresh agent reviews the diff
    Scale     on PASS open a pull request, note what went wrong, take the next one

Build and Validate repeat up to max_rounds. Then the issue is labelled
loop:blocked and the loop moves on without it.

Watch it with:  tail -f .loop/loop.log
The same state, for a tool to read, is in .loop/status.json: what's waiting, what each
issue is on, and how its last round went.
Your own commands can run before, beside and after the loop and each step: "hooks" in loop.json.
Everything a round produced is in .loop/issue-N/. Checkouts live outside the clone, in
~/.sanvio-loop/. It never merges.
Standard library only; needs git and the gh CLI, signed in.
"""
import argparse
import json
import math
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The GitHub CLI, as the loop starts it. A list, so a test can run a stand-in through Python on any platform.
GH = ["gh"]

DEFAULTS = {
    # The command that starts an agent session. The prompt arrives on stdin.
    "agent": "claude -p --permission-mode acceptEdits",
    # The agent that plans and reviews. It is told not to edit, and any edit is thrown away.
    "reader_agent": "claude -p",
    # Run by this script, never by the agent, so the agent can't grade its own work. Empty skips the tests: a round
    # then passes on the reviewer alone, and the log, status.json and the pull request say it's untested.
    "test_command": "python3 -m unittest discover -s tests",
    "base": "main",
    "ready_label": "loop-ready",
    "blocked_label": "loop:blocked",
    "max_rounds": 5,
    # Dollars one run of an issue may spend, summed over what its agents report as their cost. Checked
    # before each agent starts: once a run is over, the issue is blocked. It can go over by one agent's
    # spend. 0 means no budget. Only an agent that reports its cost is counted (claude does).
    "max_issue_cost_usd": 0,
    "agent_timeout": 1800,
    "test_timeout": 1800,
    "poll_seconds": 60,
    # true: while any open issue carries blocked_label, take no other, so dependent work waits for a person.
    "stop_on_block": False,
    # Your own commands before (pre), beside (during) and after (post) the loop and each of its steps, such as
    # {"at": "post:issue", "run": "python3 scripts/export.py --file metrics.jsonl"}. README.md, *Hooks*, has how.
    "hooks": [],
    # Where the build checkouts go. Empty means ~/.sanvio-loop/<this folder's name>. Keep it outside the
    # clone: an agent started in a nested folder loads this repo's CLAUDE.md too, which tells it to stop.
    "worktree_dir": "",
}

VERDICT = re.compile(r"^\s*VERDICT:\s*(PASS|FIX)\s*$", re.I | re.M)
OUTPUT_CAP = 100_000
# Where a hook can go: pre, during or post, then one of these, and post:pr, once a pull request is merged or closed.
HOOK_POINTS = ("loop", "discover", "issue", "shape", "build", "validate", "scale")
HOOK_TIMEOUT = 60  # seconds one hook may take, unless its entry says; a during hook without every has no limit
ENDED = ("pr", "blocked", "skipped")  # the states an issue ends in; a stopped or interrupted one is taken again
STATUS_KEEP = 20  # issues kept in status.json, newest first
# How many ready issues one look at GitHub may return. Only labelled issues are asked for, so this is a ceiling
# on the queue, not on the repo: gh's default of 30, or the 50 this once asked for, let an old ready issue in a
# busy repo go unseen.
ISSUE_LIMIT = 1000


def on_windows():
    """Whether this is Windows. Every Windows choice below asks this, so a test can answer it."""
    return os.name == "nt"


def split_command(text):
    """A command line from loop.json as a list. On Windows a backslash is part of a path, not an escape, so
    the line splits without POSIX rules and each word loses the quotes around it."""
    if not on_windows():
        return shlex.split(text)
    words = shlex.split(text, posix=False)
    return [w[1:-1] if len(w) > 1 and w[0] == w[-1] and w[0] in "\"'" else w for w in words]


def kernel32():
    """Windows' kernel32, typed for pid_alive. Its own function, so a test can stand one in."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    k32.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(ctypes.c_ulonglong),) * 4
    return k32


def pid_alive(pid):
    """Whether a process with this pid is running. One we may not look at, another user's, counts as running.

    On Windows it asks kernel32 and never calls os.kill, which there ends the process whatever the signal."""
    if not on_windows():
        try:
            os.kill(pid, 0)
        except PermissionError:
            return True  # it exists and belongs to someone else
        except OSError:  # ProcessLookupError among them
            return False
        return True
    import ctypes
    from ctypes import wintypes
    k32 = kernel32()
    handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return k32.GetLastError() == 5  # ERROR_ACCESS_DENIED: it exists and isn't ours
    try:
        code = wintypes.DWORD()
        k32.GetExitCodeProcess(handle, ctypes.byref(code))
        return code.value == 259  # STILL_ACTIVE
    finally:
        k32.CloseHandle(handle)



def own_group():
    """Popen's arguments that start a command in a process group of its own, so the loop can end it and
    everything it started together. A Ctrl-C at the terminal then reaches only the loop, which ends the group."""
    if on_windows():
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def end_group(pid):
    """End the process group a command started with own_group() leads: politely, then for good after three
    seconds. On Windows, taskkill ends the process and every process under it."""
    if on_windows():
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
        return
    try:
        os.killpg(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        return
    for _ in range(30):
        time.sleep(0.1)
        try:
            os.killpg(pid, 0)
        except (ProcessLookupError, PermissionError):
            return
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def program_name(cmd, shell=False):
    """The name a command's program runs under, lowercase and without its folder or extension, for the log.
    A shell=True command runs the shell."""
    if shell:
        return "cmd" if on_windows() else "sh"
    return Path(str(cmd[0]).replace("\\", "/")).stem.lower()


def started_at(pid):
    """When process pid started, in seconds since the epoch, or None when that can't be read. POSIX reads it
    from ps, to the second; Windows from kernel32's GetProcessTimes."""
    if on_windows():
        import ctypes
        k32 = kernel32()
        handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return None
        try:
            times = [ctypes.c_ulonglong() for _ in range(4)]
            if not k32.GetProcessTimes(handle, *[ctypes.byref(x) for x in times]):
                return None
            return (times[0].value - 116444736000000000) / 1e7  # FILETIME counts 100ns from 1601
        finally:
            k32.CloseHandle(handle)
    try:
        out = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=10,
                             env=dict(os.environ, LC_ALL="C")).stdout.strip()
        return time.mktime(time.strptime(out, "%a %b %d %H:%M:%S %Y"))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


@contextmanager
def stop_on_signals():
    """While the loop runs, SIGTERM and SIGHUP (a closed terminal) end it the way Ctrl-C does, so the command
    it's waiting on is ended first. A SIGKILL can't be caught: recover() ends what it left on the next run."""
    names = [n for n in ("SIGTERM", "SIGHUP") if hasattr(signal, n)]

    def stop(signum, frame):
        raise SystemExit(128 + signum)

    before = {}
    for name in names:
        try:
            before[name] = signal.signal(getattr(signal, name), stop)
        except ValueError:  # not the main thread: leave signals as they are
            pass
    try:
        yield
    finally:
        for name, handler in before.items():
            signal.signal(getattr(signal, name), handler)

def load_config(root):
    """The defaults, overlaid with loop.json at the repo root if there is one."""
    cfg = dict(DEFAULTS)
    path = Path(root) / "loop.json"
    if path.exists():
        cfg.update(json.loads(path.read_text(encoding="utf-8")))
    return cfg


def cost_budget(cfg):
    """(limit, None) from max_issue_cost_usd: None for no budget (absent, 0 or 0.0), else dollars above 0.

    (None, why) for anything else, text, a bool, NaN and infinity included, so a typo never turns it off unseen.
    """
    value = cfg.get("max_issue_cost_usd")
    number = isinstance(value, (int, float)) and not isinstance(value, bool)
    if value is None or (number and value == 0):
        return None, None
    if number and math.isfinite(value) and value > 0:
        return value, None
    return None, "isn't a number of dollars above 0 ({!r})".format(value)


def hook_problem(hook):
    """Why one entry of loop.json's hooks can't be used, or None."""
    if not isinstance(hook, dict):
        return "isn't an object"
    extra = sorted(set(hook) - {"at", "run", "timeout", "every", "on_fail"})
    if extra:
        return "has a key the loop doesn't know: {}".format(", ".join(map(str, extra)))
    if not isinstance(hook.get("run"), str) or not hook["run"].strip():
        return "needs run, the command, as text"
    when, _, point = str(hook.get("at")).partition(":")
    if not (when in ("pre", "during", "post") and point in HOOK_POINTS) and (when, point) != ("post", "pr"):
        return "at is {!r}, not pre, during or post, a colon, and one of {} (or post:pr)".format(
            hook.get("at"), ", ".join(HOOK_POINTS))
    for key in ("timeout", "every"):
        value = hook.get(key)
        if key in hook and (isinstance(value, bool) or not isinstance(value, (int, float))
                            or not math.isfinite(value) or value <= 0):
            return "{} isn't a number of seconds above 0".format(key)
    if "every" in hook and when != "during":
        return "every is for a during hook only"
    if hook.get("on_fail", "warn") not in ("warn", "block"):
        return "on_fail is neither warn nor block"
    if hook.get("on_fail") == "block" and when != "pre" and hook["at"] != "post:validate":
        return "on_fail block is for a pre hook or post:validate only"
    return None


def hooks_problem(cfg):
    """Why loop.json's hooks can't be used, naming the entry, or None. metrics, which hooks replaced, is refused
    with the entries that do the same."""
    old = cfg.get("metrics")
    if old:
        command = "python3 scripts/export.py"
        for key in ("file", "url", "token_env"):
            if isinstance(old, dict) and old.get(key):
                command += " --{} {}".format(key.replace("_", "-"), old[key])
        return "metrics is now a hook. Take metrics out and add: \"hooks\": {}".format(
            json.dumps([{"at": at, "run": command} for at in ("post:issue", "post:pr")]))
    hooks = cfg.get("hooks")
    if hooks is None:
        return None
    if not isinstance(hooks, list):
        return "hooks isn't a list"
    for position, hook in enumerate(hooks, 1):
        why = hook_problem(hook)
        if why:
            return "hooks entry {} {}".format(position, why)
    return None


def with_json(cmd):
    """A claude command with --output-format json added, so it reports what it cost. Any other command,
    or a claude command that already names an output format, is left as it is."""
    if Path(cmd[0].replace("\\", "/")).stem.lower() != "claude":
        return cmd
    if any(word == "--output-format" or word.startswith("--output-format=") for word in cmd):
        return cmd
    return cmd + ["--output-format", "json"]


def reply_and_cost(out):
    """(what the agent said, dollars) from its output. claude's JSON result gives its reply and its
    total_cost_usd. Anything else is the reply as it is, with no cost (None)."""
    for line in reversed(out.splitlines()):
        if not line.lstrip().startswith("{"):
            continue
        try:
            found = json.loads(line)
        except ValueError:
            continue
        if not isinstance(found, dict) or found.get("type") != "result":
            continue
        text = found.get("result") if isinstance(found.get("result"), str) else ""
        cost = found.get("total_cost_usd")
        number = isinstance(cost, (int, float)) and not isinstance(cost, bool) and math.isfinite(cost)
        return text, (cost if number else None)
    return out, None


def parse_verdict(text):
    """PASS or FIX from the last VERDICT line. No verdict counts as FIX."""
    found = VERDICT.findall(text or "")
    return found[-1].upper() if found else "FIX"


def findings(text, limit=3):
    """The first few lines of a review that aren't the verdict, for the log and the lessons."""
    lines = [l.strip() for l in (text or "").splitlines() if l.strip() and not VERDICT.match(l)]
    return " / ".join(lines[:limit])[:300]


def ready(issues, me, cfg):
    """Every issue the loop may take, lowest number first.

    Skips one already labelled blocked, and one assigned to someone who isn't you.
    """
    out = []
    for issue in sorted(issues, key=lambda i: i["number"]):
        labels = {l["name"] for l in issue.get("labels", [])}
        if cfg["blocked_label"] in labels or cfg["ready_label"] not in labels:
            continue
        who = [a["login"] for a in issue.get("assignees", [])]
        if who and me not in who:
            continue
        out.append(issue)
    return out


def pick(issues, me, cfg, only=None):
    """The lowest-numbered issue the loop may take, or None. With only=N, that issue alone."""
    for issue in ready(issues, me, cfg):
        if only is None or issue["number"] == only:
            return issue
    return None


def shape_prompt(issue):
    return (
        "You are planning, not building. Do not edit any file.\n"
        "Read the ticket below and the rules in AGENTS.md. Write the smallest version of "
        "this change that would count as done, as plain markdown under 40 lines: what "
        "changes, in which files, what check proves it, and what you are leaving out.\n\n"
        "TICKET #{number}: {title}\n{body}\n".format(
            number=issue["number"], title=issue["title"], body=issue.get("body") or "")
    )


def tail(text, size=20_000):
    """The end of a long text, which is where a test failure is."""
    text = text or ""
    return text if len(text) <= size else "...\n" + text[-size:]


def build_prompt(number, plan, review="", tests=""):
    """Everything goes in the prompt: an agent in a worktree can't read the loop's own folder."""
    prompt = (
        "Make the change for issue #{n} in this git worktree.\n"
        "Keep to the plan below. Don't commit, push or use git for anything but reading. "
        "Don't run the test suite: the loop runs it. When the change is in place, say in "
        "two lines what you changed.\n\nPLAN:\n{plan}\n"
    ).format(n=number, plan=plan)
    if review or tests:
        prompt += (
            "\nAn earlier round failed. Fix exactly what it says.\n\n"
            "REVIEW OF THE LAST ROUND:\n{review}\n\nTEST OUTPUT OF THE LAST ROUND:\n{tests}\n"
        ).format(review=review.strip(), tests=tail(tests))
    return prompt


def review_prompt(plan, diff, tests, code):
    """The reviewer's prompt. code is the tests' exit code, or None when test_command is empty and none ran."""
    if code is None:
        return (
            "You are the reviewer, in a fresh context. Do not edit any file.\n"
            "Below are the plan and the diff. No tests ran: this factory's test_command is empty, so you are "
            "the only check. Say whether the change does what the plan asks, and list the problems that "
            "matter, most important first, one line each.\n"
            "Your last line must be exactly VERDICT: PASS or VERDICT: FIX. PASS only if the diff matches "
            "the plan.\n\n"
            "PLAN:\n{plan}\n\nDIFF:\n{diff}\n"
        ).format(plan=plan.strip(), diff=tail(diff, 60_000))
    return (
        "You are the reviewer, in a fresh context. Do not edit any file.\n"
        "Below are the plan, the diff, and the test output (the tests exited {code}). Say "
        "whether the change does what the plan asks, and list the problems that matter, "
        "most important first, one line each.\n"
        "Your last line must be exactly VERDICT: PASS or VERDICT: FIX. PASS only if the "
        "tests exited 0 and the diff matches the plan.\n\n"
        "PLAN:\n{plan}\n\nDIFF:\n{diff}\n\nTEST OUTPUT:\n{tests}\n"
    ).format(code=code, plan=plan.strip(), diff=tail(diff, 60_000), tests=tail(tests))


UNTESTED = "Untested: test_command is empty, so no tests ran and only the reviewer checked this change."


def pr_body(number, tested=True, where=".loop"):
    """Closes the issue when the pull request merges into the default branch."""
    return ("Closes #{n}.\n\n{untested}Opened by the loop. Plan, test output and review are in "
            "{where}/issue-{n}/ on the machine that ran it.\n").format(
        n=number, where=where, untested="" if tested else "**" + UNTESTED + "**\n\n")


def pr_comment(url, rounds, tested=True):
    return "The loop opened {} after {} round{}: {}. It doesn't merge; a person does.".format(
        url, rounds, "" if rounds == 1 else "s",
        "the tests and the review passed" if tested else "no tests ran, and only the review passed")


# What a blocked issue's comment says to fix before it's tried again: the ticket, for a change that kept failing;
# the budget, for one that spent it; the machine, for anything that stopped before the work could be judged.
FIX_TICKET = "fix the ticket (usually the Done means)"
FIX_BUDGET = "raise max_issue_cost_usd in loop.json, or split the issue so one run spends less"
FIX_MACHINE = "fix what stopped it on the machine that ran it (its log is {where}/loop.log)"


def block_comment(number, why, rounds, cfg, fix=FIX_TICKET, where=".loop"):
    """Why it stopped and how to put it back. The reason is the loop's own words, never agent output."""
    took = " after {} round{}".format(rounds, "" if rounds == 1 else "s") if rounds else ""
    return ("The loop stopped on this issue{took}: {why}. The plan, test output and review are in "
            "{where}/issue-{n}/ on the machine that ran it. To try again, {fix}, then take {blocked} off and put "
            "{ready} back.").format(took=took, why=why, n=number, fix=fix.format(where=where), where=where,
                                    blocked=cfg["blocked_label"], ready=cfg["ready_label"])


class Loop:
    def __init__(self, root=ROOT, cfg=None, state=None, preamble=""):
        """root is the repo worked; state is where the lock, log, status and issue folders go, .loop/ in root
        unless given; preamble starts every prompt. An extension that works another repo sets the last two."""
        self.root = Path(root)
        self.cfg = cfg or load_config(self.root)
        self.dir = Path(state) if state else self.root / ".loop"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.preamble = preamble
        self.me = None
        self.status = self.read_status()
        self.current = None  # the issue whose agents are running, so their cost is charged to it
        self.spent = {}  # dollars each issue's agents reported this run
        self.costless = set()  # issues already told that an agent reported no cost
        self.kept = set()  # (issue, why) tidy() has already said it kept, so it says each once a run
        self.said = set()  # (issue, text) once() has logged this run
        self.repo = None  # owner/repo, read once a hook needs it

    def where(self):
        """The state folder as a person reads it: .loop in the repo worked, else relative to the factory."""
        if self.dir == self.root / ".loop":
            return ".loop"
        try:
            return self.dir.resolve().relative_to(ROOT.resolve()).as_posix()
        except ValueError:
            return ".loop"

    # -- plumbing ---------------------------------------------------------

    def log(self, step, text, number=None):
        """One line per event: time, issue, step, detail. The whole monitor is tail -f."""
        who = "#{}".format(number) if number else "-"
        line = "{} {} {} {}".format(datetime.now().isoformat(timespec="seconds"), who, step, text)
        with open(self.dir / "loop.log", "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
        print(line, flush=True)

    def read_status(self):
        try:
            found = json.loads((self.dir / "status.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            found = {}
        found.setdefault("queue", [])
        found.setdefault("issues", [])
        return found

    def save_status(self, **fields):
        """Rewrite .loop/status.json whole, so a reader never sees half a file."""
        self.status.update(fields)
        self.status["updated"] = datetime.now().isoformat(timespec="seconds")
        self.status["issues"] = self.status["issues"][:STATUS_KEEP]
        part = self.dir / "status.json.part"
        part.write_text(json.dumps(self.status, indent=2) + "\n", encoding="utf-8")
        for attempt in range(10):
            try:
                os.replace(part, self.dir / "status.json")
                return
            except PermissionError:
                # Windows refuses to replace a file another program has open, such as a monitor reading it.
                if attempt == 9:
                    raise
                time.sleep(0.1)

    def mark(self, number, **fields):
        """Update one issue's entry and move it to the top: it's the one the loop is on."""
        row = self.row(number) or {"number": number, "title": "", "step": "", "state": "", "round": 0, "tests": None,
                                   "review": None, "pr": None, "note": "", "cost_usd": None}
        row.update(fields)
        row["updated"] = datetime.now().isoformat(timespec="seconds")
        # A new list, not the old one changed: a during hook's thread may be reading it.
        self.status["issues"] = [row] + [r for r in self.status["issues"] if r is not row]
        if row["state"] in ENDED:
            # Off the queue the moment it ends, as its label is: the next look at GitHub agrees.
            self.status["queue"] = [q for q in self.status["queue"] if q["number"] != number]
        if fields.get("state") in ENDED and row.get("started"):
            took = datetime.now() - datetime.fromisoformat(row["started"])
            row["minutes"] = round(took.total_seconds() / 60, 1)
        self.save_status()

    def row(self, number):
        return next((r for r in self.status["issues"] if r["number"] == number), None)

    # -- hooks ------------------------------------------------------------

    def event(self, at, number=None, outcome=None, closed_at=None):
        """What a hook is told, as JSON text: the same keys at every point, null where there's nothing to say.
        Never the issue's title or body, or anything an agent wrote, since a hook may build a command from it."""
        # At post:discover the issue isn't started, so a row it has is from an earlier run.
        row = {} if number is None or at == "post:discover" else self.row(number) or {}
        ended, minutes = row.get("state") not in ("working", "stopped", None), row.get("minutes")
        if not ended and row.get("started"):
            minutes = round((datetime.now() - datetime.fromisoformat(row["started"])).total_seconds() / 60, 1)
        checkout = self.worktrees() / "issue-{}".format(number)
        if self.repo is None:
            self.repo = self.repo_name()
        return json.dumps({
            "v": 1, "at": at, "time": datetime.now().isoformat(timespec="seconds"), "repo": self.repo,
            "issue": number, "round": row.get("round"), "outcome": outcome or (row["state"] if ended else None),
            "tests": row.get("tests"), "review": row.get("review"), "cost_usd": row.get("cost_usd"),
            "minutes": minutes, "pr": row.get("pr"), "pr_closed_at": closed_at,
            "folder": None if number is None else str(self.dir / "issue-{}".format(number)),
            "checkout": str(checkout) if number is not None and checkout.exists() else None}, sort_keys=True) + "\n"

    def hooks_at(self, at):
        return [hook for hook in self.cfg.get("hooks") or [] if hook["at"] == at]

    def hook_output(self, number):
        """The file a hook's output goes to: the issue's own folder, or the state folder outside an issue."""
        folder = self.dir if number is None else self.dir / "issue-{}".format(number)
        folder.mkdir(parents=True, exist_ok=True)
        return folder / "hooks.txt"

    def hook_failed(self, hook, code, number):
        self.log("WARN", "the {} hook failed ({}): {}. Its output is in {}".format(
            hook["at"], "timed out" if code == 124 else "exit {}".format(code), hook["run"],
            self.hook_output(number)), number)

    def hooks(self, at, number=None, **told):
        """Run the hooks at one point, in loop.json's order, from the factory's root. None, or, when one that may
        block failed, the reason, which names the point and not the command: it goes in a comment on GitHub."""
        for hook in self.hooks_at(at):
            code, out = self.sh(hook["run"], cwd=ROOT, stdin=self.event(at, number, **told), shell=True,
                                timeout=hook.get("timeout", HOOK_TIMEOUT), which="hook")
            with open(self.hook_output(number), "a", encoding="utf-8") as handle:
                handle.write("== {} {}: exit {}\n{}\n".format(
                    datetime.now().isoformat(timespec="seconds"), at, code, out[-OUTPUT_CAP:]))
            if code != 0:
                self.hook_failed(hook, code, number)
                if hook.get("on_fail") == "block":
                    return "the {} hook failed ({})".format(at, "timed out" if code == 124 else "exit {}".format(code))
        return None

    @contextmanager
    def during(self, point, number=None):
        """Run a point's during hooks beside the work in the with block, and end them, and anything they
        started, when it ends, however it ends."""
        over = threading.Event()
        beside = [threading.Thread(target=self.beside, args=(hook, number, over, "{}-{}".format(point, i)), daemon=True)
                  for i, hook in enumerate(self.hooks_at("during:" + point))]
        for thread in beside:
            thread.start()
        try:
            yield
        finally:
            over.set()
            for thread in beside:
                thread.join()

    def beside(self, hook, number, over, name):
        """One during hook, on its own thread: once, or again every so many seconds, until over is set. It says a
        failure once, not on every repeat."""
        said, every = False, hook.get("every")
        limit = hook.get("timeout", HOOK_TIMEOUT if every else None)
        child = self.dir / "child-{}".format(name)
        while not over.is_set():
            with open(self.hook_output(number), "a", encoding="utf-8") as out:
                proc = subprocess.Popen(hook["run"], cwd=str(ROOT), shell=True, stdin=subprocess.PIPE, stdout=out,
                                        stderr=out, text=True, encoding="utf-8", **own_group())
            self.record_child(child, proc.pid, "hook", hook["run"], ROOT, True, number)
            try:
                proc.stdin.write(self.event(hook["at"], number))
                proc.stdin.close()
            except OSError:
                pass  # it ended without reading what it was told
            began = time.monotonic()
            while proc.poll() is None and not over.is_set() and (limit is None or time.monotonic() - began < limit):
                over.wait(0.1)
            code = proc.poll()
            if code is None and not on_windows():
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                    proc.wait(timeout=3)  # reaped here, or end_group would wait for a process already gone
                except (OSError, subprocess.TimeoutExpired):
                    pass
            if code is None or not on_windows():  # on POSIX the group outlives a command that left a child behind
                end_group(proc.pid)
            proc.wait()
            child.unlink(missing_ok=True)
            if not over.is_set() and code != 0 and not said:
                said = True
                self.hook_failed(hook, 124 if code is None else code, number)
            if not every:
                return
            over.wait(every)

    def record_child(self, path, pid, which, cmd, cwd, shell, number):
        """Say in the state folder what is running, so a run killed outright leaves recover() what to end."""
        path.write_text(json.dumps({"pid": pid, "which": which, "issue": number, "cwd": str(cwd),
                                    "name": program_name(cmd, shell), "started": time.time()}), encoding="utf-8")

    def repo_name(self):
        """owner/repo from origin, or the folder's name: never a URL, which can carry a token."""
        out = self.git("remote", "get-url", "origin")[1].strip()
        found = re.search(r"[:/]([^/:]+/[^/]+?)(\.git)?$", out)
        return found.group(1) if found else self.root.name

    def sh(self, cmd, cwd=None, stdin=None, timeout=None, shell=False, which=None, apart=False):
        """(exit code, combined output), or with apart (exit code, stdout, stderr). A missing command or a
        timeout is a code, not a crash, its message on stderr.

        The command runs in a process group of its own, which a timeout, a Ctrl-C or a SIGTERM ends whole, so
        nothing it started keeps running. which names an agent or the test command: while it runs, .loop/child
        records it, so a run killed outright leaves recover() what to end."""
        try:
            proc = subprocess.Popen(cmd, cwd=str(cwd or self.root), shell=shell,
                                    stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                    encoding="utf-8", errors="replace", **own_group())
        except FileNotFoundError:
            said = "command not found: {}".format(cmd if shell else cmd[0])
            return (127, "", said) if apart else (127, said)
        child = self.dir / "child"
        if which:
            self.record_child(child, proc.pid, which, cmd, cwd or self.root, shell, self.current)
        try:
            out, err = proc.communicate(stdin, timeout=timeout)
        except subprocess.TimeoutExpired:
            end_group(proc.pid)
            proc.communicate()
            said = "timed out after {}s".format(timeout)
            return (124, "", said) if apart else (124, said)
        except BaseException:
            end_group(proc.pid)
            proc.wait()
            raise
        finally:
            if which:
                child.unlink(missing_ok=True)
        if apart:
            return proc.returncode, out or "", err or ""
        return proc.returncode, (out or "") + (err or "")

    def git(self, *args, cwd=None):
        return self.sh(["git"] + list(args), cwd=cwd)

    def gh(self, *args):
        return self.sh(GH + list(args))

    def stopped(self):
        return (self.dir / "STOP").exists()

    def whoami(self):
        if self.me is None:
            code, out = self.gh("api", "user", "-q", ".login")
            self.me = out.strip() if code == 0 else ""
        return self.me

    def agent(self, which, prompt, cwd):
        """Run a fresh agent session. Returns (exit code, what it said).

        What it said is its stdout. Its stderr goes to .loop/issue-N/<which>.stderr.txt, since codex exec, for
        one, prints its whole session there, the prompt included; only an agent that fails, or says nothing on
        stdout, has its stderr in what it said too, so the reason it failed is seen. What it reports it cost is added to the current issue's spend. Under a budget, the first agent of an
        issue that reports no cost gets one BUDGET line, since the budget can't see what it spent.
        """
        cmd = with_json(split_command(self.cfg[which]))
        code, out, err = self.sh(cmd, cwd=cwd, stdin=self.preamble + prompt, timeout=self.cfg["agent_timeout"], which=which,
                                 apart=True)
        number = self.current
        if number is not None and err.strip():
            (self.dir / "issue-{}".format(number) / "{}.stderr.txt".format(which)).write_text(err, encoding="utf-8")
        if code != 0 or not out.strip():
            out += err
        said, cost = reply_and_cost(out)
        if number is not None and cost is not None:
            self.spent[number] = self.spent.get(number, 0.0) + cost
            self.mark(number, cost_usd=round(self.spent[number], 2))
        elif number is not None and cost_budget(self.cfg)[0] is not None and number not in self.costless:
            self.costless.add(number)
            self.log("BUDGET", "{} reported no cost, so max_issue_cost_usd can't see its spend".format(which), number)
        return code, said

    def tested(self):
        """Whether the loop runs tests: test_command set to something other than blanks."""
        return bool((self.cfg.get("test_command") or "").strip())

    def over_budget(self, number):
        """Why the issue's next agent must not start, or None when it may."""
        limit = cost_budget(self.cfg)[0]
        spent = self.spent.get(number, 0.0)
        if limit is None or spent <= limit:
            return None
        return "spent ${:,.2f} this run, over max_issue_cost_usd ${:,.2f}".format(spent, limit)

    # -- the flywheel -----------------------------------------------------

    def discover(self, only=None):
        code, out = self.gh("issue", "list", "--state", "open", "--label", self.cfg["ready_label"],
                            "--limit", str(ISSUE_LIMIT), "--json", "number,title,body,labels,assignees")
        if code != 0:
            self.log("ERROR", "could not list issues: " + out.strip()[:200])
            return None
        waiting = ready(json.loads(out or "[]"), self.whoami(), self.cfg)
        self.save_status(queue=[{"number": i["number"], "title": i["title"]} for i in waiting])
        if self.cfg.get("stop_on_block"):
            code, out = self.gh("issue", "list", "--state", "open", "--label", self.cfg["blocked_label"],
                                "--limit", "1", "--json", "number")
            held = json.loads(out or "[]") if code == 0 else []
            if code != 0 or held:
                why = "#{} is blocked".format(held[0]["number"]) if held else "blocked issues can't be listed"
                self.once("-", "WAIT", why + ", and stop_on_block is on, so no other issue is taken until it's "
                                        "unblocked")
                return None
        for issue in waiting:
            if only is None or issue["number"] == only:
                work = self.epic_step(issue)
                if work is not None:
                    return work
        return None

    def find(self, only):
        """discover() with its hooks around it. A pre:discover that blocks holds the loop: it takes no issue now,
        and asks again at the next look."""
        why = self.hooks("pre:discover")
        if why:
            self.once("-", "WAIT", why + ", so no issue is taken until it passes")
            return None
        with self.during("discover"):
            issue = self.discover(only)
        self.hooks("post:discover", issue and issue["number"])
        return issue

    def once(self, number, step, text):
        """A log line said once a run, for something a poll would otherwise repeat every minute."""
        if (number, text) not in self.said:
            self.said.add((number, text))
            self.log(step, text, None if number == "-" else number)

    def epic_step(self, issue):
        """The issue to work for a ready issue: itself, or, for an epic, its first open sub-issue, in the epic's
        order. None while that one is blocked, someone else's or has a pull request open, and once every one is
        closed, when the epic's ready label comes off."""
        number = issue["number"]
        code, out = self.gh("api", "repos/{owner}/{repo}/issues/" + str(number) + "/sub_issues?per_page=100")
        try:
            subs = json.loads(out) if code == 0 else []
        except ValueError:
            subs = []
        if not isinstance(subs, list) or not subs:
            return issue
        left = [s for s in subs if s.get("state", "").lower() == "open"]
        if not left:
            self.gh("issue", "edit", str(number), "--remove-label", self.cfg["ready_label"])
            self.comment(number, "Every sub-issue is closed, so the loop is done with this epic and took {} "
                                 "off.".format(self.cfg["ready_label"]))
            self.log("EPIC", "every sub-issue is closed; took {} off".format(self.cfg["ready_label"]), number)
            return None
        step = left[0]
        labels = {l["name"] for l in step.get("labels", [])}
        who = [a["login"] for a in step.get("assignees", [])]
        code, out = self.gh("pr", "list", "--state", "open", "--head", "loop/issue-{}".format(step["number"]),
                            "--json", "number", "-q", "length")
        if self.cfg["blocked_label"] in labels:
            why = "#{} is blocked".format(step["number"])
        elif who and self.whoami() not in who:
            why = "#{} is assigned to someone else".format(step["number"])
        elif code != 0 or out.strip() not in ("", "0"):
            why = "#{}'s pull request is open; it goes on once that merges".format(step["number"])
        else:
            return step
        self.once(number, "WAIT", "epic #{} waits: {}".format(number, why))
        return None

    def worktrees(self):
        if self.cfg["worktree_dir"]:
            return Path(self.cfg["worktree_dir"]).expanduser()
        return Path.home() / ".sanvio-loop" / self.root.name

    def worktree(self, number):
        path = self.worktrees() / "issue-{}".format(number)
        branch = "loop/issue-{}".format(number)
        if path.exists():
            return path, branch
        self.forget(path)
        self.git("fetch", "-q", "origin", self.cfg["base"])
        path.parent.mkdir(parents=True, exist_ok=True)
        known = self.git("rev-parse", "--verify", "-q", branch)[0] == 0
        args = ["worktree", "add", "-q", str(path), branch] if known else \
            ["worktree", "add", "-q", "-b", branch, str(path), "origin/" + self.cfg["base"]]
        code, out = self.git(*args)
        if code != 0:
            raise RuntimeError("could not make the worktree: " + out.strip()[:200])
        return path, branch

    def forget(self, path):
        """Drop git's record of a checkout whose folder is gone, as after `docker run --rm`: while it stands, git
        won't check its branch out again or delete it. This path only, never `git worktree prune`: from inside a
        container that would drop the machine's own checkouts too, since their folders aren't there to see."""
        self.git("worktree", "remove", "--force", str(path))

    def comment(self, number, text):
        """One comment on the issue, so it tells its story without this machine. A failure is logged, not fatal."""
        code, out = self.gh("issue", "comment", str(number), "--body", text)
        if code != 0:
            self.log("ERROR", "could not comment on the issue: " + out.strip()[:200], number)

    def block(self, number, why, rounds=None, fix=FIX_TICKET):
        """Take the issue off the queue: drop the ready label first, then mark it blocked."""
        self.gh("issue", "edit", str(number), "--remove-label", self.cfg["ready_label"])
        self.gh("issue", "edit", str(number), "--add-label", self.cfg["blocked_label"])
        self.log("BLOCKED", why, number)
        self.comment(number, block_comment(number, why, rounds, self.cfg, fix, self.where()))
        self.mark(number, state="blocked", note=why)

    def lesson(self, number, rounds, problems, passed):
        """Append an entry in the shape the learn skill reads: what went wrong, what should have happened."""
        right = ("the change on loop/issue-{} passed the tests and the review".format(number)
                 if passed else "unknown: a person decides")
        entry = "## {} #{}: {} round{}\n**What went wrong:** {}\n**What should have happened:** {}\n\n".format(
            datetime.now().strftime("%Y-%m-%d"), number, rounds, "" if rounds == 1 else "s",
            " | ".join(problems) or "the run stopped", right)
        with open(self.dir / "lessons.md", "a", encoding="utf-8") as handle:
            handle.write(entry)

    def process(self, issue):
        """Work one issue, with its hooks around it. post:issue runs once it has ended, not when it was stopped."""
        number = issue["number"]
        with self.during("issue", number):
            self.work(issue)
        if self.row(number)["state"] in ENDED:
            self.hooks("post:issue", number)

    def work(self, issue):
        number = issue["number"]
        folder = self.dir / "issue-{}".format(number)
        folder.mkdir(exist_ok=True)
        (folder / "ticket.md").write_text("# #{}: {}\n\n{}\n".format(
            number, issue["title"], issue.get("body") or ""), encoding="utf-8")
        self.log("DISCOVER", 'picked "{}"'.format(issue["title"]), number)
        self.current = number
        self.spent[number] = 0.0
        self.mark(number, title=issue["title"], step="SHAPE", state="working", round=0,
                  tests=None, review=None, pr=None, note="", cost_usd=None, max_rounds=self.cfg["max_rounds"],
                  started=datetime.now().isoformat(timespec="seconds"), minutes=None)

        why = self.hooks("pre:issue", number) or self.hooks("pre:shape", number)
        if why:
            return self.block(number, why, fix=FIX_MACHINE)
        with self.during("shape", number):
            code, plan = self.agent("reader_agent", shape_prompt(issue), self.root)
        if code != 0 or not plan.strip():
            return self.block(number, "shape failed (agent exit {})".format(code), fix=FIX_MACHINE)
        (folder / "plan.md").write_text(plan, encoding="utf-8")
        self.log("SHAPE", "done plan.md", number)
        self.hooks("post:shape", number)

        try:
            tree, branch = self.worktree(number)
        except RuntimeError as err:
            return self.block(number, str(err), fix=FIX_MACHINE)

        problems = []
        for round_no in range(1, self.cfg["max_rounds"] + 1):
            if self.stopped():
                self.mark(number, state="stopped", note="stopped before round {}".format(round_no))
                return self.log("STOPPED", "before round {}".format(round_no), number)
            self.mark(number, step="BUILD", round=round_no)
            over = self.over_budget(number)
            if over:
                return self.block(number, over, rounds=round_no - 1, fix=FIX_BUDGET)

            last_review = (folder / "review.md").read_text(encoding="utf-8") if (folder / "review.md").exists() else ""
            last_tests = ((folder / "test-output.txt").read_text(encoding="utf-8")
                          if (folder / "test-output.txt").exists() else "")
            why = self.hooks("pre:build", number)
            if why:
                return self.block(number, why, rounds=round_no - 1, fix=FIX_MACHINE)
            with self.during("build", number):
                code, said = self.agent("agent", build_prompt(number, plan, last_review, last_tests), tree)
            if code != 0:
                return self.block(number, "build failed (agent exit {})".format(code), fix=FIX_MACHINE)
            self.git("add", "-A", cwd=tree)
            changed = self.git("diff", "--cached", "--name-only", cwd=tree)[1].split()
            if changed:
                self.git("commit", "-q", "-m", "loop: issue {} round {}".format(number, round_no), cwd=tree)
            self.log("BUILD", "round {} done {} file{}".format(
                round_no, len(changed), "" if len(changed) == 1 else "s"), number)
            self.hooks("post:build", number)
            self.mark(number, step="VALIDATE")
            why = self.hooks("pre:validate", number)
            if why:
                return self.block(number, why, rounds=round_no, fix=FIX_MACHINE)

            self.discard_edits(tree, number, "HOOK", "a hook")  # or the tests would pass on edits never committed
            with self.during("validate", number):
                if self.tested():
                    tcode, tout = self.sh(self.cfg["test_command"], cwd=tree, shell=True,
                                          timeout=self.cfg["test_timeout"], which="test_command")
                else:
                    tcode, tout = None, "No tests ran: test_command is empty.\n"
                (folder / "test-output.txt").write_text(tout[-OUTPUT_CAP:], encoding="utf-8")
                diff = self.git("diff", "origin/{}...HEAD".format(self.cfg["base"]), cwd=tree)[1]
                (folder / "diff.patch").write_text(diff[:OUTPUT_CAP], encoding="utf-8")

                over = self.over_budget(number)
                if over:
                    return self.block(number, over, rounds=round_no, fix=FIX_BUDGET)
                rcode, review = self.agent("reader_agent", review_prompt(plan, diff, tout or "(no output)", tcode), tree)
            self.discard_edits(tree, number, "REVIEW", "reviewer")
            (folder / "review.md").write_text(review, encoding="utf-8")
            verdict = parse_verdict(review) if rcode == 0 else "FIX"

            passed = tcode in (0, None) and verdict == "PASS"
            tests = "passed" if tcode == 0 else "skipped" if tcode is None else "failed ({})".format(tcode)
            self.log("VALIDATE", "round {} tests {} review {}".format(
                round_no, tests, verdict), number)
            self.mark(number, tests=tests, review=verdict)
            why = self.hooks("post:validate", number)
            if why:
                return self.block(number, why, rounds=round_no, fix=FIX_MACHINE)
            if passed:
                return self.scale(issue, branch, round_no, problems)
            problems.append("round {}: {}".format(
                round_no, findings(review) if rcode == 0 else "review did not run"))

        self.lesson(number, self.cfg["max_rounds"], problems, passed=False)
        self.block(number, "still failing after {} rounds, see {}/issue-{}/".format(
            self.cfg["max_rounds"], self.where(), number), rounds=self.cfg["max_rounds"])

    def discard_edits(self, tree, number, step, who):
        if self.git("status", "--porcelain", cwd=tree)[1].strip():
            self.git("checkout", "--", ".", cwd=tree)
            self.git("clean", "-fdq", cwd=tree)
            self.log(step, "{} edited files; discarded".format(who), number)

    def scale(self, issue, branch, rounds, problems):
        number = issue["number"]
        self.mark(number, step="SCALE")
        code, state = self.gh("issue", "view", str(number), "--json", "state", "-q", ".state")
        if code == 0 and state.strip() != "OPEN":
            self.mark(number, state="skipped", note="issue is {}".format(state.strip().lower()))
            return self.log("SCALE", "skipped: issue is {}, no pull request opened".format(state.strip().lower()), number)
        why = self.hooks("pre:scale", number)
        if why:
            return self.block(number, why, rounds=rounds, fix=FIX_MACHINE)
        with self.during("scale", number):
            code, out = self.git("push", "-q", "-u", "origin", branch)
            if code != 0:
                return self.block(number, "push failed: " + out.strip()[:200], fix=FIX_MACHINE)
            body = pr_body(number, self.tested(), self.where())
            code, out = self.gh("pr", "create", "--base", self.cfg["base"], "--head", branch,
                                "--title", "{} (#{})".format(issue["title"], number), "--body", body)
        if code != 0:
            return self.block(number, "could not open the pull request: " + out.strip()[:200], fix=FIX_MACHINE)
        self.gh("issue", "edit", str(number), "--remove-label", self.cfg["ready_label"])
        url = out.strip().splitlines()[-1]
        self.log("SCALE", "PR opened " + url, number)
        self.mark(number, state="pr", pr=url)
        self.comment(number, pr_comment(url, rounds, self.tested()))
        if problems:
            self.lesson(number, rounds, problems, passed=True)
        self.hooks("post:scale", number)

    def tidy(self):
        """Remove the checkout and local branch of each issue whose pull request was merged or closed, so
        checkouts don't pile up in worktree_dir. One is kept, with a KEPT line once a run, while it holds
        changes nobody committed or its branch has commits the pull request doesn't: those may be a person's."""
        for row in [r for r in self.status["issues"] if r.get("state") == "pr" and r.get("pr")]:
            number = row["number"]
            code, out = self.gh("pr", "view", row["pr"], "--json", "state,headRefOid,closedAt",
                                "-q", '.state + " " + .headRefOid + " " + (.closedAt // "")')
            words = out.split()
            if code != 0 or len(words) not in (2, 3) or words[0] not in ("MERGED", "CLOSED"):
                continue
            state, head = words[0].lower(), words[1]
            if row.get("recorded") != [row["pr"], state]:  # once, though a kept checkout brings the row back
                row["recorded"] = [row["pr"], state]
                self.save_status()
                self.hooks("post:pr", number, outcome=state, closed_at=words[2] if len(words) == 3 else None)
            path, branch = self.worktrees() / "issue-{}".format(number), "loop/issue-{}".format(number)
            if path.exists():
                if self.git("status", "--porcelain", cwd=path)[1].strip():
                    self.keep(number, "its checkout has changes nobody committed")
                    continue
                if self.git("merge-base", "--is-ancestor", branch, head)[0] != 0:
                    self.keep(number, "{} has commits its pull request doesn't".format(branch))
                    continue
                code, out = self.git("worktree", "remove", str(path))
                if code != 0:
                    self.log("ERROR", "could not remove the checkout: " + out.strip()[:200], number)
                    continue
            else:
                self.forget(path)
            self.git("branch", "-D", branch)
            row["state"] = state
            self.save_status()
            self.log("CLEANUP", "pull request {}, removed its checkout and {}".format(state, branch), number)

    def keep(self, number, why):
        if (number, why) not in self.kept:
            self.kept.add((number, why))
            self.log("KEPT", why, number)

    # -- running ----------------------------------------------------------

    def recover(self):
        """Mark every issue still shown as working as interrupted. Only one loop holds the lock, so a row left
        working is from a run that ended without finishing: a crash, a kill or a reboot. The issue keeps its
        ready label, so the next pass takes it again, on the same branch. An agent or test command that run left
        running is ended first, so it can't keep editing the checkout the next run builds in."""
        for path in sorted(self.dir.glob("child*")):
            self.end_left_child(path)
        for row in [r for r in self.status["issues"] if r.get("state") == "working"]:
            note = ("the run on it ended without finishing at {} round {}; taken again while it carries {}".format(
                row.get("step") or "?", row.get("round") or 0, self.cfg["ready_label"]))
            self.log("ERROR", note, row["number"])
            self.mark(row["number"], state="interrupted", note=note)
            self.discard_unfinished(row["number"])

    def discard_unfinished(self, number):
        """Put an interrupted issue's checkout back to its branch's last commit. Its run ended part way, so
        edits nobody committed are from an agent nobody saw finish. Only here: a checkout an issue that ended
        cleanly left behind keeps what a person may have changed in it."""
        path = self.worktrees() / "issue-{}".format(number)
        if not path.exists() or not self.git("status", "--porcelain", cwd=path)[1].strip():
            return
        self.git("reset", "-q", "--hard", cwd=path)
        self.git("clean", "-fdq", cwd=path)
        self.log("ERROR", "discarded the edits nobody committed in issue-{}'s checkout".format(number), number)

    def end_left_child(self, path):
        """End the agent, test command or hook .loop/child* says a killed run left running, and its process group.
        Only while its pid is still that process: one that started after the record was written, or on POSIX
        doesn't lead its own group as sh() started it, is another program by now, and is left alone with a
        WARN line."""
        try:
            left = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            left = None
        path.unlink(missing_ok=True)
        if not isinstance(left, dict):
            return
        pid, recorded, number = left.get("pid"), left.get("started"), left.get("issue")
        if isinstance(pid, bool) or not isinstance(pid, int) or not isinstance(recorded, (int, float)):
            return
        if not pid_alive(pid):
            return
        began = started_at(pid)
        same = began is not None and began <= recorded + 1  # ps reads to the second
        if same and not on_windows():
            try:
                same = os.getpgid(pid) == pid
            except OSError:
                return
        what = left.get("which") or "a command"
        if not same:
            self.log("WARN", "pid {} isn't the {} a run that ended without finishing left, so it was left "
                             "alone".format(pid, what), number)
            return
        end_group(pid)
        self.log("ERROR", "a run that ended without finishing left {} running in {} (pid {}); stopped it".format(
            what, left.get("cwd") or "?", pid), number)

    def take_lock(self):
        lock = self.dir / "lock"
        if lock.exists():
            try:
                holder = int(lock.read_text())
            except (ValueError, OSError):
                holder = None
            if holder is not None and pid_alive(holder):
                return False
            lock.unlink()
        lock.write_text(str(os.getpid()))
        return True

    def run(self, once=False, only=None, dry_run=False):
        why = cost_budget(self.cfg)[1]
        if why:
            self.log("ERROR", "max_issue_cost_usd {}. Fix it in loop.json, or set 0 for no budget.".format(why))
            return 1
        if not isinstance(self.cfg.get("stop_on_block", False), bool):
            self.log("ERROR", "stop_on_block must be true or false in loop.json")
            return 1
        why = hooks_problem(self.cfg)
        if why:
            self.log("ERROR", why + ". Fix it in loop.json.")
            return 1
        if not self.take_lock():
            print("The loop is already running here (see {}/lock).".format(self.where()), file=sys.stderr)
            return 1
        try:
            with stop_on_signals():
                if dry_run:
                    return self.loop_until_done(once, only, dry_run)
                why = self.hooks("pre:loop")
                if why:
                    self.log("STOPPED", why + ", so the loop didn't start")
                    return 1
                outcome = "interrupted"
                try:
                    with self.during("loop"):
                        code = self.loop_until_done(once, only, dry_run)
                    outcome = "ended"
                    return code
                finally:
                    self.hooks("post:loop", outcome=outcome)
        except KeyboardInterrupt:
            self.log("STOPPED", "by Ctrl-C, part way through; the next run takes it again")
            raise
        except SystemExit as stop:
            if isinstance(stop.code, int) and stop.code > 128:
                self.log("STOPPED", "by signal {}, part way through; the next run takes it again".format(
                    stop.code - 128))
            raise
        finally:
            self.save_status(running=False, pid=None)
            (self.dir / "lock").unlink(missing_ok=True)

    def loop_until_done(self, once, only, dry_run):
        """run()'s work, with the lock held and signals set to end the loop the way Ctrl-C does."""
        (self.dir / "STOP").unlink(missing_ok=True)  # no other loop holds the lock, so an old stop is stale
        self.recover()
        self.save_status(running=True, pid=os.getpid())
        if dry_run:
            for hook in self.cfg.get("hooks") or []:
                self.log("HOOK", "would run at {}: {}".format(hook["at"], hook["run"]))
        idle = False
        while not self.stopped():
            if dry_run:
                issue = self.discover(only)
            else:
                self.tidy()
                issue = self.find(only)
            if issue is None:
                if not idle:
                    self.log("IDLE", "nothing ready")
                    idle = True
                if once or dry_run:
                    break
                time.sleep(self.cfg["poll_seconds"])
                continue
            idle = False
            if dry_run:
                self.log("DISCOVER", 'would pick "{}"'.format(issue["title"]), issue["number"])
                break
            self.process(issue)
            if once:
                break
        if self.stopped():
            self.log("STOPPED", "stop file found")
            (self.dir / "STOP").unlink()
        return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="take ready issues until none are left, or stopped")
    run.add_argument("--once", action="store_true", help="one issue, then exit")
    run.add_argument("--issue", type=int, help="only this issue number")
    run.add_argument("--dry-run", action="store_true", help="say which issue it would take, then exit")
    sub.add_parser("stop", help="ask a running loop to stop after its current step")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        # A console that can't show a character, such as Windows' cp1252, prints a ? instead of stopping the loop.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    loop = Loop()
    if args.command == "stop":
        (loop.dir / "STOP").write_text("")
        print("Stop requested. The loop ends at its next step.")
        return 0
    return loop.run(once=args.once, only=args.issue, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
