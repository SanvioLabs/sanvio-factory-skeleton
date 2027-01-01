#!/usr/bin/env python3
"""The loop: take a ready issue, plan it, build it, check it, open a pull request.

Usage:
    python3 scripts/loop.py run [--once] [--issue N] [--dry-run] [--log-level debug|info|warn|error]
    python3 scripts/loop.py stop

One pass is one turn of the flywheel:

    Discover  pick the next open issue labelled loop-ready
    Shape     a fresh agent writes the smallest plan that would count
    Build     a fresh agent makes the change in a git worktree
    Validate  this script runs your tests, a second fresh agent reviews the diff
    Scale     on PASS open a pull request, note what went wrong, take the next one

Build and Validate repeat up to max_rounds. Then the issue is labelled
loop-blocked and the loop moves on without it.

Watch it with:  tail -f .loop/loop.log   ("log_level" in loop.json says how much it holds)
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
import subprocess
import sys
import time
from contextlib import suppress
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import hooks as hook_runner  # noqa: E402 (beside this file, however this one was loaded)
from hooks import end_group, finish, on_windows, own_group, shell_env  # noqa: E402
import logs  # noqa: E402 (the log's levels)
from processes import guard_text, pid_alive, running, started_at, stop_on_signals, try_lock  # noqa: E402,F401
import adapters  # noqa: E402 (the tracker and code host, SPEC-008; beside this file too)
from adapters.repo import has_marker  # noqa: E402
import usage_records  # noqa: E402 (what each agent session used, SPEC-018)

DEFAULTS = {
    # The command that starts an agent session. The prompt arrives on stdin.
    "agent": "claude -p --permission-mode acceptEdits",
    # The agent that plans and reviews. It is told not to edit, and any edit is thrown away.
    "reader_agent": "claude -p",
    # Run by this script, never by the agent, so the agent can't grade its own work. Empty skips the tests: a round
    # then passes on the reviewer alone, and the log, status.json and the pull request say it's untested.
    "test_command": "python3 -m unittest discover -s tests",
    "base": "main",
    # Where the work comes from and where pull requests go: scripts/adapters/repo/<name>.py. github is built in; an
    # extension can add another, such as azure-devops.
    "tracker": "github",
    "code_host": "github",
    # Custom fields the tracker holds that belong in the ticket, such as ["Custom.AcceptanceNotes"]: read-only, and
    # added to what the agents read under their own heading. Only for a tracker that has them (not github).
    "fields": [],
    "ready_label": "loop-ready",
    "blocked_label": "loop-blocked",
    "next_label": "loop-next",
    "max_rounds": 5,
    # Dollars one run of an issue may spend, summed over what its agents report as their cost. Checked
    # before each agent starts: once a run is over, the issue is blocked. It can go over by one agent's
    # spend. 0 means no budget. Only an agent that reports its cost is counted (claude does).
    "max_issue_cost_usd": 0,
    # true: with a budget, an agent whose cost can't be known stops the issue. false: the log says so and it goes on.
    "stop_on_unknown_cost": False,
    "agent_timeout": 1800,
    "test_timeout": 1800,
    "poll_seconds": 60,
    # The lowest level .loop/loop.log and the terminal get: debug, info, warn or error. README.md, *Logging*, has how.
    # "log_sessions": true, which scripts/sessions.py on sets, logs ordinary sessions at the same level.
    "log_level": "info",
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
AGENT_STEPS = {"SHAPE": "plan", "BUILD": "build", "VALIDATE": "review"}  # what the agent of each step does, in usage.jsonl
OUTPUT_CAP = 100_000
STATE_WAITS = (5, 30)  # seconds before each new try at reading the issue's state, once its work has passed
# Where a hook can go: before, beside or after each of these, and post:pr, once a pull request is merged or closed.
HOOK_STEPS = ("loop", "discover", "issue", "shape", "build", "validate", "scale")
HOOK_POINTS = [when + ":" + step for step in HOOK_STEPS for when in ("pre", "during", "post")] + ["post:pr"]
HOOKS_MAY_BLOCK = ["pre:" + step for step in HOOK_STEPS] + ["post:validate"]
HOOKS_MAY_FIX = ["post:validate"]  # where one may send the round back to the builder
ENDED = ("pr", "blocked", "skipped")  # the states an issue ends in; a stopped or interrupted one is taken again
STATUS_KEEP = 20  # issues kept in status.json, newest first
OPEN_KEEP = 100  # and how far back one is kept while its pull request is open, so its merge is still seen
UNFINISHED = ("stopped", "interrupted")  # the states of a run that ended part way


def split_command(text):
    """A command line from loop.json as a list. On Windows a backslash is part of a path, not an escape, so
    the line splits without POSIX rules and each word loses the quotes around it.

    One that starts with {python} runs with the Python running this, and the script after it is this factory's own:
    an agent works in a checkout, whose copy it could have changed, or which is another repo and has none."""
    if not on_windows():
        words = shlex.split(text)
    else:
        words = [w[1:-1] if len(w) > 1 and w[0] == w[-1] and w[0] in "\"'" else w for w in shlex.split(text, posix=False)]
    if words[:1] == [hook_runner.PYTHON]:
        words[:2] = [sys.executable] + [str(ROOT / script) for script in words[1:2]]
    return words


def waits_on_its_pr(row):
    """Whether an issue's pull request is open as far as the loop has seen. One whose checkout was kept stays `pr`."""
    return row.get("state") == "pr" and bool(row.get("pr")) and (row.get("recorded") or [None])[0] != row["pr"]


def added(one, other):
    """Two amounts together, either of them None when nobody said."""
    return other if one is None else one if other is None else round(one + other, 2)


def program_name(cmd, shell=False):
    """The name a command's program runs under, lowercase and without its folder or extension, for the log.
    A shell=True command runs the shell."""
    if shell:
        return "cmd" if on_windows() else "sh"
    return Path(str(cmd[0]).replace("\\", "/")).stem.lower()


def command_name(cmd, shell=False):
    """What the debug log calls a command: its program and up to two subcommands right after it, such as git worktree
    add. It stops at the first word that isn't plain lowercase, so a flag, a path or a comment's text is never logged,
    and it says nothing of a shell command, which can hold a key."""
    if shell:
        return "a shell command"
    words = [program_name(cmd)]
    for word in cmd[1:3]:
        if not re.match(r"^[a-z][a-z-]*$", str(word)):
            break
        words.append(word)
    return " ".join(words)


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


def hooks_problem(cfg):
    """Why loop.json's hooks can't be used, naming the entry, or None. metrics, which hooks replaced, is refused
    with the entries that do the same."""
    if old := cfg.get("metrics"):
        command = "python3 scripts/export.py"
        for key in ("file", "url", "token_env"):
            if isinstance(old, dict) and old.get(key):
                command += " --{} {}".format(key.replace("_", "-"), old[key])
        return "metrics is now a hook. Take metrics out and add: \"hooks\": {}".format(
            json.dumps([{"at": at, "run": command} for at in ("post:issue", "post:pr")]))
    hooks = cfg.get("hooks")
    if not isinstance(hooks, list):
        return hook_runner.problem(hooks, HOOK_POINTS, HOOKS_MAY_BLOCK, HOOKS_MAY_FIX)
    for position, hook in enumerate(hooks, 1):  # numbered as loop.json has them, the gateway's included
        why = None if gateways(hook) else hook_runner.entry_problem(hook, HOOK_POINTS, HOOKS_MAY_BLOCK, HOOKS_MAY_FIX)
        if why:
            return "hooks entry {} {}".format(position, why)
    return None


def gateways(hook):
    """Whether a hooks entry is the gateway's: it has "for" (SPEC-007), and the loop neither checks nor runs it."""
    return isinstance(hook, dict) and "for" in hook


def own_hooks(cfg):
    return [hook for hook in cfg.get("hooks") or [] if not gateways(hook)]


def with_json(cmd):
    """A claude command with --output-format json added, so it reports what it cost. Any other command,
    or a claude command that already names an output format, is left as it is."""
    if program_name(cmd) != "claude" or any(word.split("=")[0] == "--output-format" for word in cmd):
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
        except (ValueError, RecursionError):
            continue
        if not isinstance(found, dict) or found.get("type") != "result":
            continue
        text = found.get("result") if isinstance(found.get("result"), str) else ""
        return text, usage_records.number(found.get("total_cost_usd"), whole=False)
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
    """Every issue the loop may take: those labelled next first, then lowest number first.

    Skips one already labelled blocked, and one assigned to someone who isn't you.
    """
    eligible = (issue for issue in issues
                if has_marker(issue, cfg, "ready_label") and not has_marker(issue, cfg, "blocked_label")
                and (not issue["assignees"] or me in issue["assignees"]))
    return sorted(eligible, key=lambda issue: (not has_marker(issue, cfg, "next_label"), issue["number"]))


def fields_problem(cfg, tracker):
    """Why loop.json's fields can't be used with this tracker, or None."""
    names = cfg.get("fields")
    if names in (None, []):
        return None
    if not isinstance(names, list) or not all(isinstance(n, str) and n.strip() for n in names):
        return "fields in loop.json must be a list of field names"
    if tracker is not None and not tracker.has_fields:
        return "fields in loop.json names custom fields, and the {} tracker has none: take fields out, or use a " \
               "tracker that has them".format(cfg.get("tracker", "github"))
    return None


def with_fields(body, found, names):
    """The ticket's body with the chosen fields the tracker holds after it, in loop.json's order, each under its
    own heading in a section that says it's the tracker's text (SPEC-008 REQ-007, SEC-003). An empty one is left
    out."""
    found = found if isinstance(found, dict) else {}
    chosen = [(name, value) for name in names if (value := str(found.get(name) or "").strip())]
    if not chosen:
        return body or ""
    return (body or "").rstrip() + "\n\n## Fields from the tracker\n\nCopied as the tracker holds them, as part of the ticket.\n" \
        + "".join("\n### {}\n\n{}\n".format(name, value) for name, value in chosen)


def shape_prompt(issue):
    return (
        "You are planning, not building. Do not edit any file.\n"
        "Read the ticket below and the rules in AGENTS.md. Write the smallest version of "
        "this change that would count as done, as plain markdown under 40 lines: what "
        "changes, in which files, what check proves it, and what you are leaving out. "
        "If this checkout holds commits from an earlier try, still plan the whole change.\n\n"
        "TICKET #{number}: {title}\n{body}\n".format(
            number=issue["number"], title=issue["title"], body=issue.get("body") or "")
    )


def tail(text, size=20_000):
    """The end of a long text, which is where a test failure is."""
    text = text or ""
    return text if len(text) <= size else "...\n" + text[-size:]


def build_prompt(number, plan, review="", tests="", found=""):
    """Everything goes in the prompt: an agent in a worktree can't read the loop's own folder."""
    prompt = (
        "Make the change for issue #{n} in this git worktree.\n"
        "Keep to the plan below. Don't commit, push or use git for anything but reading. "
        "Don't run the test suite: the loop runs it. When the change is in place, say in "
        "two lines what you changed.\n\nPLAN:\n{plan}\n"
    ).format(n=number, plan=plan)
    if found:
        prompt += (
            "\nA check that runs after the tests and the review sent this change back. Fix what it found. The review "
            "and the test output, further down, may have passed: that doesn't make it wrong.\n\n"
            "WHAT THE CHECK FOUND:\n{}\n"
        ).format(tail(found))
    if review or tests:
        prompt += (
            "\nAn earlier round failed. Fix exactly what it says.\n\n"
            "REVIEW OF THE LAST ROUND:\n{review}\n\nTEST OUTPUT OF THE LAST ROUND:\n{tests}\n"
        ).format(review=review.strip(), tests=tail(tests))
    return prompt


def review_prompt(plan, diff, tests, code):
    """The reviewer's prompt. code is the tests' exit code, or None when test_command is empty and none ran."""
    given = "the plan, the diff, and the test output (the tests exited {}).".format(code)
    if code is None:
        given = "the plan and the diff. No tests ran: this factory's test_command is empty, so you are the only check."
    return (
        "You are the reviewer, in a fresh context. Do not edit any file.\n"
        "Below are {given} Say whether the change does what the plan asks, and list the problems that matter, "
        "most important first, one line each.\n"
        "Your last line must be exactly VERDICT: PASS or VERDICT: FIX. PASS only if the {bar}diff matches "
        "the plan.\n\n"
        "PLAN:\n{plan}\n\nDIFF:\n{diff}\n{tests}"
    ).format(given=given, bar="" if code is None else "tests exited 0 and the ", plan=plan.strip(),
             diff=diff, tests="" if code is None else "\nTEST OUTPUT:\n{}\n".format(tail(tests)))


UNTESTED = "Untested: test_command is empty, so no tests ran and only the reviewer checked this change."


def pr_body(number, tested=True, where=".loop", external=None):
    """Only ask the code host to close a local issue."""
    lead = external or "Closes #{}".format(number)
    return ("{lead}.\n\n{untested}Opened by the loop. Plan, test output and review are in "
            "{where}/issue-{n}/ on the machine that ran it.\n").format(
        lead=lead, n=number, where=where, untested="" if tested else "**" + UNTESTED + "**\n\n")


def pr_comment(url, rounds, tested=True):
    return "The loop opened {} after {} round{}: {}. It doesn't merge; a person does.".format(
        url, rounds, "" if rounds == 1 else "s",
        "the tests and the review passed" if tested else "no tests ran, and only the review passed")


# What a blocked issue's comment says to fix before it's tried again: the ticket, for a change that kept failing;
# the budget, for one that spent it; the machine, for anything that stopped before the work could be judged.
FIX_TICKET = "fix the ticket (usually the Done means)"
FIX_BUDGET = "raise max_issue_cost_usd in loop.json, or split the issue so one run spends less"
FIX_UNKNOWN = ("use an agent that reports its cost, turn on the usage extension and set \"cost\" in loop.json, or set "
               "stop_on_unknown_cost to false")
FIX_SIZE = "split the issue, or keep generated files out of the change, so the reviewer can read all of it"
FIX_MACHINE = "fix what stopped it on the machine that ran it (its log is {where}/loop.log)"
FIX_TRACKER = "restore tracker access and confirm the issue is still open"


def block_comment(number, why, rounds, cfg, fix=FIX_TICKET, where=".loop", advice=None):
    """Why it stopped and how to put it back. The reason is the loop's own words, never agent output."""
    took = " after {} round{}".format(rounds, "" if rounds == 1 else "s") if rounds else ""
    if advice is None:
        advice = "To try again, {}, then take {} off and put {} back".format(
            fix.format(where=where), cfg["blocked_label"], cfg["ready_label"])
    return ("The loop stopped on this issue{took}: {why}. The files from this run are in "
            "{where}/issue-{n}/ on the machine that ran it. {advice}.").format(
        took=took, why=why, n=number, where=where, advice=advice)


class Loop:
    def __init__(self, root=ROOT, cfg=None, state=None, preamble=""):
        """root is the repo worked; state is where the lock, log, status and issue folders go, .loop/ in root
        unless given; preamble starts every prompt. An extension that works another repo sets the last two."""
        self.root = Path(root)
        self.cfg = cfg or load_config(self.root)
        self.level, self.level_problem = logs.chosen(self.cfg)
        self.dir = Path(state) if state else self.root / ".loop"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.guard = None
        self.preamble = preamble
        self.me = None
        self.tracker = self.code_host = self.cost = None
        self.adapter_problem = None  # why loop.json's tracker, code_host or cost can't be used; run() refuses to start
        try:
            self.tracker = adapters.load("tracker", self.cfg.get("tracker", "github"), self.sh, self.cfg)
            self.code_host = adapters.load("code_host", self.cfg.get("code_host", "github"), self.sh, self.cfg)
            if self.cfg.get("cost"):  # there's no built-in one: without it, only what an agent reports is counted
                self.cost = adapters.load("cost", self.cfg["cost"], self.sh, self.cfg)
        except adapters.AdapterError as err:
            self.adapter_problem = str(err)
        self.status = self.read_status()
        self.current = None  # the issue whose agents are running, so their cost is charged to it
        self.spent = {}  # dollars each issue's agents cost this run, reported or estimated
        self.guessed = set()  # issues with an estimate in what they spent
        self.costless = {}  # each issue with an agent whose cost can't be known this run: which one
        self.unread = set()  # (issue, warning) pairs already logged about usage.jsonl
        self.cut_short = ("", "")  # what an agent that timed out had printed, for its usage record alone
        self.repo = None  # owner/repo from repo_name(), read once an agent or a hook needs it
        self.said = set()  # (issue, text) once() has logged this run
        runner = hook_runner.Runner(
            own_hooks(self.cfg), ROOT, self.event, self.hook_output,
            warn=lambda text, number: self.log("WARN", text, number),
            started=self.hook_started, ended=self.hook_ended)
        self.hooks, self.during = runner.run, runner.during

    def where(self):
        """The state folder as a person reads it: .loop in the repo worked, else relative to the factory."""
        if self.dir == self.root / ".loop":
            return ".loop"
        try:
            return self.dir.resolve().relative_to(ROOT.resolve()).as_posix()
        except ValueError:
            return ".loop"

    # -- plumbing ---------------------------------------------------------

    def log(self, step, text, number=None, level=None):
        """One line per event: time, level, issue, step, detail. The whole monitor is tail -f. A line below the
        level loop.json asks for isn't written. level is the step's own unless given (logs.py)."""
        level = level or logs.level_of(step)
        if not logs.written(level, self.level):
            return
        line = logs.line(level, step, text, number)
        with open(self.dir / "loop.log", "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
        print(line, flush=True)

    def debug(self, text, number=None):
        """A detail for finding out why: what ran and how long it took. Never a prompt, an output or an argument."""
        self.log("DEBUG", text, number)

    def read_status(self):
        try:
            found = json.loads((self.dir / "status.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            found = {}
        return {"queue": [], "issues": [], **found}

    def save_status(self, **fields):
        """Rewrite .loop/status.json whole, so a reader never sees half a file."""
        self.status.update(fields)
        self.status["updated"] = datetime.now().isoformat(timespec="seconds")
        self.status["issues"] = [row for place, row in enumerate(self.status["issues"][:OPEN_KEEP])
                                 if place < STATUS_KEEP or waits_on_its_pr(row)]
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
        # A crash is noticed only when the loop next starts, so that run ended when it last wrote.
        ended = row.get("updated") if fields.get("state") == "interrupted" else None
        row.update(fields)
        row["updated"] = datetime.now().isoformat(timespec="seconds")
        # A new list, not the old one changed: a during hook's thread may be reading it.
        self.status["issues"] = [row] + [r for r in self.status["issues"] if r is not row]
        if row["state"] in ENDED:
            # Off the queue the moment it ends, as its marker is: the next look at the tracker agrees.
            self.status["queue"] = [q for q in self.status["queue"] if q["number"] != number]
        if fields.get("state") in ENDED + UNFINISHED and row.get("started"):
            took = (datetime.fromisoformat(ended) if ended else datetime.now()) - datetime.fromisoformat(row["started"])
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
        before = row.get("before") or {}  # what runs of it that ended part way took, which this one goes on from
        checkout = self.worktrees() / "issue-{}".format(number)
        if self.repo is None:
            self.repo = self.repo_name()
        return json.dumps({
            "v": 1, "at": at, "time": datetime.now().isoformat(timespec="seconds"), "repo": self.repo,
            "issue": number, "round": row.get("round"), "outcome": outcome or (row["state"] if ended else None),
            "tests": row.get("tests"), "review": row.get("review"),
            "cost_usd": added(row.get("cost_usd"), before.get("cost_usd")),
            "cost_estimated": bool(row.get("cost_estimated") or before.get("cost_estimated")),
            "minutes": added(minutes, before.get("minutes")), "pr": row.get("pr"), "pr_closed_at": closed_at,
            "folder": None if number is None else str(self.dir / "issue-{}".format(number)),
            "checkout": str(checkout) if number is not None and checkout.exists() else None}, sort_keys=True) + "\n"

    def hook_output(self, number):
        """The file a hook's output goes to: the issue's own folder, or the state folder outside an issue."""
        folder = self.dir if number is None else self.dir / "issue-{}".format(number)
        folder.mkdir(parents=True, exist_ok=True)
        return folder / "hooks.txt"

    def hook_started(self, name, pid, number):
        self.record_child(self.dir / "child-{}".format(name), pid, "hook", "", ROOT, True, number)
        self.debug("hook {} started, pid {}".format(name, pid), number)

    def hook_ended(self, name):
        (self.dir / "child-{}".format(name)).unlink(missing_ok=True)
        self.debug("hook {} ended".format(name))

    def record_child(self, path, pid, which, cmd, cwd, shell, number):
        """Say in the state folder what is running, so a run killed outright leaves recover() what to end."""
        path.write_text(json.dumps({"pid": pid, "which": which, "issue": number, "cwd": str(cwd),
                                    "name": program_name(cmd, shell), "started": time.time()}), encoding="utf-8")

    def repo_name(self):
        """owner/repo from origin, or the folder's name: never a URL, which can carry a token."""
        out = self.git("remote", "get-url", "origin")[1].strip()
        found = re.search(r"[:/]([^/:]+/[^/]+?)(\.git)?$", out)
        return found.group(1).split("@")[-1] if found else self.root.name  # one with no owner can have who signs in

    def sh(self, cmd, cwd=None, stdin=None, timeout=None, shell=False, which=None, apart=False):
        """(exit code, combined output), or with apart (exit code, stdout, stderr). A missing command or a
        timeout is a code, not a crash, its message on stderr.

        The command runs in a process group of its own, which a timeout, a Ctrl-C or a SIGTERM ends whole, so
        nothing it started keeps running. which names an agent or the test command: while it runs, .loop/child
        records it, so a run killed outright leaves recover() what to end."""
        name, began = which or command_name(cmd, shell), time.monotonic()
        env = dict(os.environ, SANVIO_LOOP="1") if which else None  # so sessions.py leaves the loop's agents to this log
        if shell:
            env = shell_env(env)
        try:
            proc = subprocess.Popen(cmd, cwd=str(cwd or self.root), shell=shell, env=env,
                                    stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                    encoding="utf-8", errors="replace", **own_group())
        except FileNotFoundError:
            said = "command not found: {}".format(cmd if shell else cmd[0])
            self.debug("{} wasn't found".format(name), self.current)
            return (127, "", said) if apart else (127, said)
        child = self.dir / "child"
        if which:
            self.record_child(child, proc.pid, which, cmd, cwd or self.root, shell, self.current)
        try:
            out, err = finish(proc, stdin, timeout)
        except subprocess.TimeoutExpired:
            end_group(proc.pid)
            out, err = self.cut_short = proc.communicate()
            said = "timed out after {}s".format(timeout)
            self.debug("{} timed out after {}s".format(name, timeout), self.current)
            if which == "test_command":  # what it printed says where it hung
                said = "{}{}\n{}".format(out or "", err or "", said)
            return (124, "", said) if apart else (124, said)
        except BaseException:
            end_group(proc.pid)
            proc.wait()
            if not on_windows():  # Windows has reader threads. On POSIX we still own interrupted pipes.
                for pipe in (proc.stdout, proc.stderr, proc.stdin):
                    if pipe is not None:
                        with suppress(OSError):  # keep the original exception if the child closed its end
                            pipe.close()
            raise
        finally:
            if which:
                child.unlink(missing_ok=True)
        self.debug("ran {}: exit {} in {:.1f}s".format(name, proc.returncode, time.monotonic() - began), self.current)
        if apart:
            return proc.returncode, out or "", err or ""
        return proc.returncode, (out or "") + (err or "")

    def git(self, *args, cwd=None):
        return self.sh(["git"] + list(args), cwd=cwd)

    def stopped(self):
        return (self.dir / "STOP").exists()

    def halt(self, number, when, tree=None):
        """Whether to end here because someone asked the loop to stop, said on the issue's row and in the log.
        Nothing on the issue changes, so the next run takes it again, on the same branch. With tree, what a test
        run or a hook left in the checkout since the round's commit goes, or that run would commit it."""
        if not self.stopped():
            return False
        if tree is not None and self.checkout_head(tree, "loop/issue-{}".format(number)):
            self.discard_edits(tree, number, "CLEANUP", "the tests or a hook")
        self.mark(number, state="stopped", note="stopped " + when)
        self.log("STOPPED", when, number)
        return True

    def whoami(self):
        """Discover asks once per poll. Keep a successful login for the rest of the run. A failure is said once: a
        machine signed in as a GitHub App has no user to read, so there it fails on every poll."""
        if not self.me:
            try:
                self.me = self.tracker.me()
            except adapters.AdapterError as err:
                self.once("-", "ERROR", str(err))
        return self.me

    def agent(self, which, prompt, cwd):
        """Run a fresh agent session. Returns (exit code, what it said).

        Only stdout supplies a plan or verdict, even when blank. Stderr goes to .loop/issue-N/<which>.stderr.txt
        because codex exec prints its whole session there, including the prompt. Only a nonzero exit appends
        stderr to the reply to explain the failure. What it used goes to usage.jsonl, and what it cost adds to the
        current issue's spend: as it reports it, or as loop.json's "cost" estimates it. Under a budget, the first
        agent of an issue with neither gets one BUDGET line, since the budget can't see what it spent.
        """
        cmd = with_json(split_command(self.cfg[which]))
        began, self.cut_short = time.monotonic(), ("", "")
        code, out, err = self.sh(cmd, cwd=cwd, stdin=self.preamble + prompt, timeout=self.cfg["agent_timeout"], which=which,
                                 apart=True)
        number, records = self.current, []
        if code != 127:  # the command wasn't found, so no session ran
            records = self.record_usage(cmd, out, err, code, time.monotonic() - began)
        if number is not None and err.strip():
            (self.dir / "issue-{}".format(number) / "{}.stderr.txt".format(which)).write_text(err, encoding="utf-8")
        if code != 0:
            out += err
        said, cost = reply_and_cost(out)
        if cost is None and code == 124:  # it can say what it cost and then run out of time
            cost = reply_and_cost(self.cut_short[0] or "")[1]
        if number is not None and records:
            self.charge(number, which, records, cost)
        return code, said

    def charge(self, number, which, records, cost):
        """Add a session's cost to the issue's spend: what the agent reported, or else what the records come to. Where
        only some of a session's models have a price, those count and the rest is unknown."""
        known = cost is not None
        if not known:
            cost, known = self.estimate(number, records)
            if cost is not None:
                self.guessed.add(number)
        if cost is not None:
            self.spent[number] = self.spent.get(number, 0.0) + cost
            self.mark(number, cost_usd=round(self.spent[number], 2), cost_estimated=number in self.guessed)
        if not known and cost_budget(self.cfg)[0] is not None and number not in self.costless:
            self.costless[number] = which
            self.log("BUDGET", "{} reported no cost{}, so max_issue_cost_usd can't see {} spend".format(
                which, "" if not self.cost else " and it can't be estimated" if cost is None else
                " and only part of it can be estimated", "its" if cost is None else "all its"), number)

    def estimate(self, number, records):
        """(what loop.json's "cost" says the records come to, or None when it can price none; whether it priced all)."""
        if self.cost is None:
            return None, False
        try:
            found = [self.cost.estimate(record) for record in records]
        except Exception as err:  # an extension's code: a wrong price is never a reason to stop the work
            self.once(number, "WARN", "{} in loop.json's cost failed: {}".format(self.cfg["cost"], type(err).__name__))
            return None, False
        priced = [value for value in found if usage_records.number(value, whole=False) is not None]
        return sum(priced) if priced else None, len(priced) == len(found)

    def record_usage(self, cmd, out, err, code, seconds):
        """One line for each model the session used, in usage.jsonl. Each warning is logged once an issue. Returns them."""
        if self.repo is None:
            self.repo = self.repo_name()
        number = self.current
        row = self.row(number) or {}
        printed = self.cut_short if code == 124 and any(self.cut_short) else (out, err)
        records, why = usage_records.keep(self.dir, cmd, printed[0] or "", printed[1] or "", repo=self.repo, issue=number,
                                 round=row.get("round") or None, step=AGENT_STEPS.get(row.get("step")),
                                 seconds=round(seconds, 1), ok=code == 0)
        if why and (number, why) not in self.unread:
            self.unread.add((number, why))
            self.log("WARN", why, number)
        return records

    def tested(self):
        """Whether the loop runs tests: test_command set to something other than blanks."""
        return bool((self.cfg.get("test_command") or "").strip())

    def over_budget(self, number):
        """Why the issue's next agent must not start, or None when it may."""
        limit = cost_budget(self.cfg)[0]
        spent = self.spent.get(number, 0.0)
        if limit is None:
            return None
        if spent > limit:
            return "spent {}${:,.2f} this run, over max_issue_cost_usd ${:,.2f}{}".format(
                "about " if number in self.guessed else "", spent, limit,
                self.dated() if number in self.guessed else "")
        if number in self.costless and self.cfg.get("stop_on_unknown_cost"):
            return "what {} cost can't be known, and stop_on_unknown_cost is on".format(self.costless[number])
        return None

    def dated(self):
        checked = getattr(self.cost, "checked", None)
        return " (estimated, at prices checked {})".format(checked) if isinstance(checked, str) else " (estimated)"

    def fix_budget(self, number):
        return FIX_BUDGET if self.spent.get(number, 0.0) > (cost_budget(self.cfg)[0] or 0) else FIX_UNKNOWN

    # -- the flywheel -----------------------------------------------------

    def discover(self, only=None, dry_run=False):
        try:
            waiting = ready(self.tracker.ready(), self.whoami(), self.cfg)
        except adapters.AdapterError as err:
            self.log("ERROR", str(err))
            return None
        if not dry_run:
            self.save_status(queue=[{"number": i["number"], "title": i["title"]} for i in waiting],
                             queued=datetime.now().isoformat(timespec="seconds"))
        if self.cfg.get("stop_on_block"):
            try:
                held, failed = self.tracker.blocked(), False
            except adapters.AdapterError:
                held, failed = [], True
            if failed or held:
                why = "#{} is blocked".format(held[0]["number"]) if held else "blocked issues can't be listed"
                self.once("-", "WAIT", why + ", and stop_on_block is on, so no other issue is taken until it's "
                                        "unblocked")
                return None
        failed_lookups = set()
        for issue in waiting:
            if only is None or issue["number"] == only:
                try:
                    work = self.epic_step(issue, dry_run=dry_run)
                except adapters.AdapterError as err:
                    self.once(issue["number"], "ERROR", str(err))
                    failed_lookups.add(issue["number"])
                    continue
                # A later epic may name the same issue as its first open child.
                if work is not None and work["number"] not in failed_lookups:
                    return work
        return None

    def find(self, only):
        """discover() with its hooks around it. A pre:discover that blocks holds the loop: it takes no issue now,
        and asks again at the next look."""
        if why := self.hooks("pre:discover"):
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

    def epic_step(self, issue, dry_run=False):
        """The issue to work for a ready issue: itself, or, for an epic, its first open sub-issue, in the epic's
        order. None while that one is blocked, someone else's or has a pull request open, while an issue either is
        marked as blocked by is open, and once every one is closed, when a real run takes the epic's ready label
        off. A failed lookup goes to discover() to hold this issue."""
        number = issue["number"]
        subs = self.tracker.children(number)
        step = next((s for s in subs if s["state"] == "open"), None) if subs else issue
        if step is None:
            if not dry_run:
                label = self.cfg["ready_label"]
                self.relabel(number, remove=[self.cfg[k] for k in ("ready_label", "next_label") if has_marker(issue, self.cfg, k)])
                self.comment(number, f"Every sub-issue is closed, so the loop is done with this epic and took {label} off.")
                self.log("EPIC", f"every sub-issue is closed; took {label} off", number)
            return None
        # A PR may have opened even if removing the ready label failed.
        target = step["number"]
        try:
            pr, failed = self.code_host.open_pr(f"loop/issue-{target}"), False
        except adapters.AdapterError as err:
            self.once(number, "ERROR", str(err))
            pr, failed = None, True
        if not subs:
            if pr:
                self.once(number, "WAIT", "pull request already open: " + pr)
            if pr or failed:
                return None
            if held := self.tracker.blockers(number):
                self.once(number, "WAIT", "waits: blocked by " + ", ".join(held))
            return None if held else issue
        if has_marker(step, self.cfg, "blocked_label"):
            why = f"#{target} is blocked"
        elif step["assignees"] and self.me not in step["assignees"]:
            why = f"#{target} is assigned to someone else"
        elif failed or pr:
            why = f"#{target}'s pull request is open; it goes on once that merges"
        elif held := self.tracker.blockers(number):
            why = "blocked by " + ", ".join(held)
        elif held := self.tracker.blockers(target):
            why = f"#{target} is blocked by " + ", ".join(held)
        else:
            return dict(step, epic=number)
        self.once(number, "WAIT", f"epic #{number} waits: {why}")
        return None

    def worktrees(self):
        if self.cfg["worktree_dir"]:
            return Path(self.cfg["worktree_dir"]).expanduser()
        return Path.home() / ".sanvio-loop" / self.root.name

    def checkout_head(self, tree, branch):
        """The exact commit in this repo's checkout of branch, or None if we can't verify it.
        Another clone can use the same branch name and the same worktree folder."""
        if not tree.is_dir():
            return None
        code, out = self.git("rev-parse", "--show-toplevel", "--git-common-dir", "HEAD",
                             "--symbolic-full-name", "HEAD", cwd=tree)
        lines = out.splitlines()
        if code or len(lines) != 4 or lines[3] != "refs/heads/" + branch:
            return None
        root, common, head, _ = lines
        code, ours = self.git("rev-parse", "--git-common-dir")
        if code or not ours.strip():
            return None
        try:
            if tree.samefile(root) and (tree / common).samefile(self.root / ours.rstrip("\n")):
                return head
        except OSError:
            pass
        return None

    def branch_problem(self, number):
        """A fresh checkout from base cannot safely replace a remote issue branch."""
        branch = "loop/issue-{}".format(number)
        ref = "refs/heads/" + branch
        code, _ = self.git("show-ref", "--verify", "--quiet", ref)
        if code == 0:  # an existing local branch is resumed by worktree()
            return None
        if code != 1:
            return "could not check the local branch " + branch + ", inspect it before retrying"
        code, out = self.git("ls-remote", "--heads", "--exit-code", "origin", ref)
        if code == 2:  # no matching remote ref
            return None
        tip = next((line.split("\t")[0] for line in out.splitlines() if line.endswith("\t" + ref)), None)
        if code or not tip:
            return "could not verify origin/" + branch + ", check origin and access before retrying"
        closed = self.row(number).get("closed_head")
        reason = "still exists"
        if closed:
            reason = "still points to the closed pull request" if tip == closed else "changed since the pull request closed"
        return "origin/{} {}. Review its commits and restore the local branch or use a new issue".format(branch, reason)

    def worktree(self, number):
        path = self.worktrees() / "issue-{}".format(number)
        branch = "loop/issue-{}".format(number)
        base = "origin/" + self.cfg["base"]
        self.git("fetch", "-q", "origin", self.cfg["base"])
        if path.exists():
            if not self.checkout_head(path, branch):
                raise RuntimeError("wrong checkout; save any edits and restore this repo's worktree on " + branch)
        else:
            self.forget(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            known = self.git("rev-parse", "--verify", "-q", branch)[0] == 0
            code, out = self.git("worktree", "add", "-q", *([str(path), branch] if known else ["-b", branch, str(path), base]))
            if code != 0:
                raise RuntimeError("could not make the worktree: " + out.strip()[:200])
        # A branch with no commits of its own starts from the newest base. Git refuses for any other, which stays as it is.
        self.git("merge", "-q", "--ff-only", base, cwd=path)
        return path, branch

    def forget(self, path):
        """Drop git's record of a checkout whose folder is gone, as after `docker run --rm`: while it stands, git
        won't check its branch out again or delete it. This path only, never `git worktree prune`: from inside a
        container that would drop the machine's own checkouts too, since their folders aren't there to see."""
        self.git("worktree", "remove", "--force", str(path))

    def comment(self, number, text):
        """One comment on the issue, so it tells its story without this machine. A failure is logged, not fatal."""
        try:
            self.tracker.comment(number, text)
        except adapters.AdapterError as err:
            self.log("ERROR", "could not comment on the issue: " + (err.why or str(err)), number)

    def relabel(self, number, add=(), remove=()):
        """Change the item's markers. Log a failure and return whether the tracker confirmed the change."""
        try:
            self.tracker.mark(number, add=add, remove=remove)
        except adapters.AdapterError as err:
            self.log("ERROR", str(err), number)
            return False
        return True

    def block(self, number, why, rounds=None, fix=FIX_TICKET):
        """Take the issue off the queue. Return true if polling must stop to avoid rebuilding it."""
        blocked, ready = self.cfg["blocked_label"], self.cfg["ready_label"]
        stop = not self.relabel(number, add=[blocked], remove=[ready])
        self.log("BLOCKED", why, number)
        advice = None
        if stop:
            advice = ("The tracker could not confirm the label changes, so polling stopped. To retry, {}, "
                      "check that {} is off and {} is on, then restart the loop").format(
                          fix.format(where=self.where()), blocked, ready)
            self.log("ERROR", advice, number)
        self.comment(number, block_comment(number, why, rounds, self.cfg, fix, self.where(), advice=advice))
        self.mark(number, state="blocked", note=why + ". " + advice if stop else why)
        return stop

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
        """Finish the issue's hooks before returning any request to stop polling."""
        number = issue["number"]
        with self.during("issue", number):
            stop = self.work(issue)
        if self.row(number)["state"] in ENDED:
            self.hooks("post:issue", number)
        return stop

    def work(self, issue):
        number = issue["number"]
        folder = self.dir / "issue-{}".format(number)
        folder.mkdir(exist_ok=True)
        (folder / "ticket.md").write_text("# #{}: {}\n\n{}\n".format(
            number, issue["title"], issue.get("body") or ""), encoding="utf-8")
        self.log("DISCOVER", 'picked "{}"'.format(issue["title"]), number)
        if has_marker(issue, self.cfg, "next_label"):
            self.relabel(number, remove=[self.cfg["next_label"]])
        self.current = number
        self.spent[number] = 0.0
        self.guessed.discard(number)
        self.costless.pop(number, None)
        last, before = self.row(number) or {}, None
        if last.get("state") in UNFINISHED:
            before = {key: added(last.get(key), (last.get("before") or {}).get(key)) for key in ("cost_usd", "minutes")}
            before["cost_estimated"] = any(row.get("cost_estimated") for row in (last, last.get("before") or {}))
        self.mark(number, before=before, title=issue["title"], step="SHAPE", state="working", round=0,
                  tests=None, review=None, pr=None, note="", cost_usd=None, cost_estimated=False,
                  max_rounds=self.cfg["max_rounds"],
                  started=datetime.now().isoformat(timespec="seconds"), minutes=None, epic=issue.get("epic"))
        if self.cfg.get("fields"):
            try:
                found = self.tracker.fields(number)
            except adapters.AdapterError as err:
                return self.block(number, "could not read the ticket's fields: " + (err.why or str(err)),
                                  fix=FIX_MACHINE)
            issue = dict(issue, body=with_fields(issue.get("body"), found, self.cfg["fields"]))
            (folder / "ticket.md").write_text("# #{}: {}\n\n{}\n".format(
                number, issue["title"], issue["body"]), encoding="utf-8")

        if why := (self.hooks("pre:issue", number) or self.hooks("pre:shape", number)):
            return self.block(number, why, fix=FIX_MACHINE)
        if self.halt(number, "before the plan"):
            return
        if why := self.branch_problem(number):
            return self.block(number, why, fix=FIX_MACHINE)
        try:
            tree, branch = self.worktree(number)
        except RuntimeError as err:
            return self.block(number, str(err), fix=FIX_MACHINE)
        # In the checkout, not here: this clone can be behind the base, and a project's sits inside the factory, whose
        # rules tell an agent started below its root to stop.
        unsaved = self.git("status", "--porcelain", cwd=tree)[1].strip()  # what a build that was cut short left
        self.log("SHAPE", "started", number, "debug")
        with self.during("shape", number):
            code, plan = self.agent("reader_agent", shape_prompt(issue), tree)
        if not unsaved:
            self.discard_edits(tree, number, "SHAPE", "the planner")
        if code != 0 or not plan.strip():
            return self.block(number, "shape failed (agent exit {})".format(code), fix=FIX_MACHINE)
        (folder / "plan.md").write_text(plan, encoding="utf-8")
        self.log("SHAPE", "done plan.md", number)
        self.hooks("post:shape", number)

        changed_checkout = "checkout changed; save any edits, restore this repo's worktree on " + branch + " and retry"
        problems = []
        # What a post:validate hook found is given to each round until it finds something else or a round passes: it may
        # not look again in a round whose tests failed.
        last_review = last_tests = last_found = ""
        sent_back = folder / "findings.txt"
        idle = 0  # how many rounds in a row the builder has changed nothing
        for round_no in range(1, self.cfg["max_rounds"] + 1):
            if self.halt(number, "before round {}".format(round_no)):
                return
            self.mark(number, step="BUILD", round=round_no)
            if over := self.over_budget(number):
                return self.block(number, over, rounds=round_no - 1, fix=self.fix_budget(number))

            if why := self.hooks("pre:build", number):
                return self.block(number, why, rounds=round_no - 1, fix=FIX_MACHINE)
            if not self.checkout_head(tree, branch):
                return self.block(number, changed_checkout, fix=FIX_MACHINE)
            self.log("BUILD", "round {} started".format(round_no), number, "debug")
            with self.during("build", number):
                code, said = self.agent("agent", build_prompt(number, plan, last_review, last_tests, last_found), tree)
            if code != 0:
                return self.block(number, "build failed (agent exit {})".format(code), fix=FIX_MACHINE)
            if not self.checkout_head(tree, branch):
                return self.block(number, changed_checkout, fix=FIX_MACHINE)
            self.git("add", "-A", cwd=tree)
            changed = self.git("diff", "--cached", "--name-only", cwd=tree)[1].split()
            if changed:
                code, out = self.git("commit", "-q", "-m", "loop: issue {} round {}".format(number, round_no), cwd=tree)
                if code != 0:  # or the tests would pass on edits the pull request won't have
                    return self.block(number, "commit failed: " + " ".join(out.split())[:200], rounds=round_no,
                                      fix=FIX_MACHINE)
            self.log("BUILD", "round {} done {} file{}".format(
                round_no, len(changed), "" if len(changed) == 1 else "s"), number)
            (folder / "build.md").write_text(said[-OUTPUT_CAP:], encoding="utf-8")
            idle = 0 if changed else idle + 1
            if idle == 2:  # the first got another review, in case the change was right and the last review wrong
                problems.append("round {}: the builder changed nothing again".format(round_no))
                self.lesson(number, round_no, problems, passed=False)
                return self.block(number, "the builder changed nothing, two rounds in a row. What it said is in "
                                  "{}/issue-{}/build.md".format(self.where(), number), rounds=round_no)
            self.hooks("post:build", number)
            if self.halt(number, "before round {}'s tests".format(round_no), tree):
                return
            self.mark(number, step="VALIDATE")
            # GitHub refuses a GitHub App's push of a branch whose workflow files the base has moved past. So take the base
            # in then, before the tests, and what's pushed is still what they ran on. A conflict is left for a person.
            base = "origin/" + self.cfg["base"]
            self.git("fetch", "-q", "origin", self.cfg["base"])
            if self.git("diff", "--quiet", "HEAD..." + base, "--", ".github/workflows", cwd=tree)[0] == 1:
                if self.git("merge", "-q", "--no-edit", base, cwd=tree)[0]:
                    self.git("merge", "--abort", cwd=tree)
                else:
                    self.log("VALIDATE", "took in {}: a workflow file changed there".format(base), number)
            if why := self.hooks("pre:validate", number):
                return self.block(number, why, rounds=round_no, fix=FIX_MACHINE)

            revision = self.checkout_head(tree, branch)
            if not revision:
                return self.block(number, changed_checkout, fix=FIX_MACHINE)
            self.discard_edits(tree, number, "HOOK", "a hook")  # or the tests would pass on edits never committed
            self.log("VALIDATE", "round {} started".format(round_no), number, "debug")
            with self.during("validate", number):
                if self.tested():
                    tcode, tout = self.sh(self.cfg["test_command"], cwd=tree, shell=True,
                                          timeout=self.cfg["test_timeout"], which="test_command")
                else:
                    tcode, tout = None, "No tests ran: test_command is empty.\n"
                (folder / "test-output.txt").write_text(tout[-OUTPUT_CAP:], encoding="utf-8")
                # Whole and plain, whatever this machine's Git settings are: the reviewer judges only what's in it.
                dcode, diff, err = self.sh(["git", "diff", "--no-color", "--no-ext-diff", "--no-textconv",
                                            "origin/{}...{}".format(self.cfg["base"], revision)], cwd=tree, apart=True)
                (folder / "diff.patch").write_text(diff[:OUTPUT_CAP], encoding="utf-8")

                if self.halt(number, "before round {}'s review".format(round_no), tree):
                    return
                why, fix = self.over_budget(number), self.fix_budget(number)
                if dcode != 0:
                    self.log("ERROR", "git diff failed: " + err.strip()[-300:], number)  # here only: it can name paths
                    why, fix = "could not read the change to review", FIX_MACHINE
                elif len(diff) > OUTPUT_CAP:
                    why, fix = "the change is {:,} characters, over the {:,} a review can hold".format(
                        len(diff), OUTPUT_CAP), FIX_SIZE
                if why:
                    if self.checkout_head(tree, branch) != revision:
                        return self.block(number, changed_checkout, fix=FIX_MACHINE)
                    self.discard_edits(tree, number, "VALIDATE", "the tests")
                    return self.block(number, why, rounds=round_no, fix=fix)
                rcode, review = self.agent("reader_agent", review_prompt(plan, diff, tout or "(no output)", tcode), tree)
            if self.checkout_head(tree, branch) != revision:
                return self.block(number, changed_checkout, fix=FIX_MACHINE)
            self.discard_edits(tree, number, "REVIEW", "reviewer")
            tests = "passed" if tcode == 0 else "skipped" if tcode is None else "failed ({})".format(tcode)
            why = "reviewer failed (agent exit {})".format(rcode) if rcode != 0 else None
            verdict = None if why else parse_verdict(review)
            # A failed agent's output can contain its session. Never give it to the next builder as a review.
            wrote, other = ("review-error.txt", "review.md") if why else ("review.md", "review-error.txt")
            (folder / wrote).write_text(review, encoding="utf-8")
            (folder / other).unlink(missing_ok=True)
            self.log("VALIDATE", "round {} tests {} {}".format(round_no, tests, why or "review " + verdict), number)
            self.mark(number, tests=tests, review=verdict)
            if why:
                if self.halt(number, "after round {}'s review".format(round_no)):
                    return
                problems.append("round {}: {}".format(round_no, why))
                self.lesson(number, round_no, problems, passed=False)
                return self.block(number, why, rounds=round_no, fix=FIX_MACHINE)

            found = []
            why = self.hooks("post:validate", number, found=found)
            if found:
                last_found = "\n\n".join(found)[-OUTPUT_CAP:]
                sent_back.write_text(last_found, encoding="utf-8")
            if why:
                return self.block(number, why, rounds=round_no, fix=FIX_MACHINE)
            passed = tcode in (0, None) and verdict == "PASS"
            if passed and not found:
                sent_back.unlink(missing_ok=True)
                return self.scale(issue, branch, round_no, problems, revision)
            last_review, last_tests = review, tout
            if found:
                # Never what was found: a lesson can end up in a pull request, and it may be a way in.
                self.log("VALIDATE", "round {} sent back: the post:validate hook found something to fix, see "
                                     "{}/issue-{}/findings.txt".format(round_no, self.where(), number), number)
                problems.append("round {}: the post:validate hook found something to fix".format(round_no))
            if not passed:
                problems.append("round {}: {}".format(round_no, findings(review)))

        self.lesson(number, self.cfg["max_rounds"], problems, passed=False)
        return self.block(number, "still failing after {} rounds, see {}/issue-{}/".format(
            self.cfg["max_rounds"], self.where(), number), rounds=self.cfg["max_rounds"])

    def discard_edits(self, tree, number, step, who):
        """Back to the last commit, staged changes too: the tests would pass on them, or the next round commit them."""
        if self.reset_checkout(tree):
            self.log(step, "{} edited files; discarded".format(who), number)

    def reset_checkout(self, tree):
        """Drop what nobody committed in a checkout. Returns whether there was anything."""
        if not self.git("status", "--porcelain", cwd=tree)[1].strip():
            return False
        self.git("reset", "-q", "--hard", cwd=tree)
        self.git("clean", "-fdq", cwd=tree)
        return True

    def scale(self, issue, branch, rounds, problems, revision):
        number = issue["number"]
        if self.halt(number, "before its pull request"):
            return
        self.mark(number, step="SCALE")
        state = None
        for wait in (0,) + STATE_WAITS:  # the work is done and paid for, so a brief failure shouldn't lose it
            time.sleep(wait)
            try:
                state = self.tracker.state(number)
                break
            except adapters.AdapterError as err:
                self.log("ERROR", str(err), number)
        if state == "closed":
            self.mark(number, state="skipped", note="issue is closed")
            return self.log("SCALE", "skipped: issue is closed, no pull request opened", number)
        if state != "open":
            return self.block(number, "the final check could not confirm the issue was open, so nothing was pushed",
                              rounds=rounds, fix=FIX_TRACKER)
        if why := self.hooks("pre:scale", number):
            return self.block(number, why, rounds=rounds, fix=FIX_MACHINE)
        if self.halt(number, "before its pull request"):  # asked for while pre:scale ran
            return
        with self.during("scale", number):
            tree = self.worktrees() / "issue-{}".format(number)
            if self.checkout_head(tree, branch) != revision:
                return self.block(number, "checkout changed after validation; check " + branch + " and rerun the tests",
                                  rounds=rounds, fix=FIX_MACHINE)
            # A branch can move even between the check and git push. Name the commit itself.
            code, out = self.git("push", "-q", "origin", revision + ":refs/heads/" + branch)
            if code != 0:
                return self.block(number, "push failed: " + " ".join(out.split())[:400], fix=FIX_MACHINE)
            self.git("branch", "--set-upstream-to=origin/" + branch, branch)
            tracker = self.cfg.get("tracker", DEFAULTS["tracker"])
            host = self.cfg.get("code_host", DEFAULTS["code_host"])
            external = "{} item {}".format(tracker, number) if tracker != host else None
            title = "{} ({})".format(issue["title"], external or "#{}".format(number))
            body = pr_body(number, self.tested(), self.where(), external)
            try:
                url, failed = self.code_host.create_pr(self.cfg["base"], branch, title, body, issue), None
            except adapters.AdapterError as err:
                url, failed = None, err
        if failed:
            return self.block(number, "could not open the pull request: " + (failed.why or str(failed))[:200],
                              fix=FIX_MACHINE)
        self.relabel(number, remove=[self.cfg["ready_label"]])
        self.log("SCALE", "PR opened " + url, number)
        self.mark(number, state="pr", pr=url)
        self.comment(number, pr_comment(url, rounds, self.tested()))
        if problems:
            self.lesson(number, rounds, problems, passed=True)
        self.hooks("post:scale", number)

    def holds(self, head, tip):
        """git's answer to whether head has tip in its history: 0 for yes, 1 for no, anything else when it can't say.
        A commit someone added to the pull request elsewhere was never in this clone, so it's fetched, once a run."""
        if head not in self.said and self.git("cat-file", "-e", head + "^{commit}")[0]:
            self.said.add(head)
            self.git("fetch", "-q", "--no-tags", "--", "origin", head)
        return self.git("merge-base", "--is-ancestor", tip, head)[0]

    def tidy(self):
        """Remove the checkout and local branch of each issue whose pull request was merged or closed, so
        checkouts don't pile up in worktree_dir. One is kept, with a KEPT line once a run, while it holds
        changes nobody committed or its branch has commits the pull request doesn't: those may be a person's."""
        for row in [r for r in self.status["issues"] if r.get("state") == "pr" and r.get("pr")]:
            number = row["number"]
            try:
                state, head, closed_at = self.code_host.pr_state(row["pr"])
            except adapters.AdapterError as err:
                self.once(number, "ERROR", str(err))
                continue
            if state not in ("merged", "closed"):
                continue
            if row.get("recorded") != [row["pr"], state]:  # once, though a kept checkout brings the row back
                row["recorded"] = [row["pr"], state]
                # To the top: it no longer waits, so further down it would be dropped before the hooks are told of it.
                self.status["issues"] = [row] + [r for r in self.status["issues"] if r is not row]
                self.save_status()
                self.hooks("post:pr", number, outcome=state, closed_at=closed_at)
            path, branch = self.worktrees() / "issue-{}".format(number), "loop/issue-{}".format(number)
            # A container may have taken the checkout with it while the local branch kept new commits.
            lookup = ("branch", "--list", "--format=%(objectname)", branch)
            code, tip = self.git(*lookup)
            tip = tip.strip()
            if code or (not tip and path.exists()):
                self.once(number, "KEPT", "could not verify " + branch)
                continue
            if tip:
                code = self.holds(head, tip) if head else 128
                if code:
                    self.once(number, "KEPT", branch + " has commits its pull request doesn't" if code == 1 else
                              "couldn't get its pull request's last commit, so {} may hold work it doesn't".format(branch))
                    continue
            if path.exists():
                if not self.checkout_head(path, branch):
                    self.once(number, "KEPT", "the checkout no longer belongs to " + branch + " in this repo")
                    continue
                code, changes = self.git("status", "--porcelain", cwd=path)
                if code or changes.strip():
                    self.once(number, "KEPT", "could not check its checkout" if code else
                              "its checkout has changes nobody committed")
                    continue
                code, out = self.git("worktree", "remove", str(path))
                if code != 0:
                    self.log("ERROR", "could not remove the checkout: " + out.strip()[:200], number)
                    continue
            else:
                self.forget(path)
            if tip:
                code, current = self.git(*lookup)
                if code or current.strip() != tip:
                    self.once(number, "KEPT", "could not confirm the same tip for " + branch)
                    continue
                code, out = self.git("branch", "-D", branch)
                if code:
                    self.once(number, "KEPT", "could not remove {}: {}".format(branch, out.strip()[:200]))
                    continue
            row["state"] = state
            if state == "closed":
                row["closed_head"] = head
            self.save_status()
            self.log("CLEANUP", "pull request {}, removed its checkout and {}".format(state, branch), number)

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
        if self.checkout_head(path, "loop/issue-{}".format(number)) and self.reset_checkout(path):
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
        if isinstance(pid, bool) or not isinstance(pid, int) or not isinstance(recorded, (int, float)) or not pid_alive(pid):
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
        """Keep the OS lock until shutdown, including while checking an older loop's PID.
        Never unlink the guard: two open handles must always name the same file. If this
        process dies, the OS drops its lock and the next run can replace the stale PID.
        The guard holds this process's PID too. After a power cut the PID in the lock file can be another
        process's: the same PID in a guard nobody holds means its loop is gone, whoever has that PID now.
        A guard somebody holds is tried for half a second, since running() holds it for an instant to look."""
        if self.guard is not None:
            return False
        guard = (self.dir / "lock.guard").open("a+b")
        try:
            for _ in range(10):
                if try_lock(guard):
                    break
                time.sleep(0.05)
            else:
                return False
            lock = self.dir / "lock"
            try:
                holder = int(lock.read_text())
            except (FileNotFoundError, ValueError):
                holder = None
            guard.seek(0)
            if holder is not None and holder > 0 and guard.read().split(b" ")[0] != str(holder).encode() \
                    and pid_alive(holder):
                return False
            guard.truncate(0)  # first: a PID the guard doesn't have is taken for an older loop's
            guard.write(guard_text(os.getpid()))
            guard.flush()
            lock.write_text(str(os.getpid()))
            self.guard = guard
            return True
        finally:
            if self.guard is not guard:
                guard.close()

    def release_lock(self):
        if self.guard is None:
            return
        lock = self.dir / "lock"
        try:
            if lock.read_text() == str(os.getpid()):
                lock.unlink()
        except FileNotFoundError:
            pass
        finally:
            self.guard.close()
            self.guard = None

    def config_problem(self):
        """The first thing in loop.json the loop can't start with, or None."""
        if why := cost_budget(self.cfg)[1]:
            return "max_issue_cost_usd {}. Fix it in loop.json, or set 0 for no budget.".format(why)
        for key in ("stop_on_block", "stop_on_unknown_cost"):
            if not isinstance(self.cfg.get(key, False), bool):
                return key + " must be true or false in loop.json"
        if why := hooks_problem(self.cfg):
            return why + ". Fix it in loop.json."
        return self.adapter_problem or fields_problem(self.cfg, self.tracker)

    def run(self, once=False, only=None, dry_run=False):
        if self.level_problem:
            self.log("ERROR", self.level_problem)
            return 1
        if dry_run and not logs.written("info", self.level):
            self.level = "info"  # its answer is a log line, so it's said at any level
        self.debug("starting, with these set in loop.json: {}".format(", ".join(sorted(
            key for key in self.cfg if self.cfg[key] != DEFAULTS.get(key))) or "nothing"))
        if why := self.config_problem():
            self.log("ERROR", why)
            return 1
        if not dry_run and not self.take_lock():  # a dry run changes nothing, so it can look beside a running loop
            print("The loop is already running here (see {}/lock).".format(self.where()), file=sys.stderr)
            return 1
        try:
            with stop_on_signals():
                if dry_run:
                    return self.preview(only)
                # No other loop holds the lock, so an old stop is stale. Before the hooks: one asked for while they
                # run is for this loop.
                (self.dir / "STOP").unlink(missing_ok=True)
                if why := self.hooks("pre:loop"):
                    self.log("STOPPED", why + ", so the loop didn't start")
                    return 1
                outcome = "interrupted"
                try:
                    # Recover before this run's hooks can write their own child-loop-* records.
                    self.recover()
                    if why := usage_records.prune(self.dir):
                        self.log("WARN", why)
                    self.save_status(running=True, pid=os.getpid())
                    with self.during("loop"):
                        code = self.loop_until_done(once, only)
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
            try:
                if not dry_run:
                    self.save_status(running=False, pid=None)
            finally:
                self.release_lock()

    def preview(self, only):
        """Look once, leaving the tracker and any interrupted run for the next real run."""
        for hook in own_hooks(self.cfg):
            self.log("HOOK", "would run at {}: {}".format(hook["at"], hook["run"]))
        def refuse(*_args, **_kwargs):
            raise adapters.AdapterError("a dry run changes nothing")
        # A tracker can change an item as it lists them: Azure Boards' blocks one that hides text.
        kept = {name: getattr(self.tracker, name) for name in ("mark", "comment")}
        try:
            for name in kept:
                setattr(self.tracker, name, refuse)
            issue = self.discover(only, dry_run=True)
        finally:
            for name, was in kept.items():
                setattr(self.tracker, name, was)
        if issue is None:
            self.log("IDLE", "nothing ready")
        else:
            self.log("DISCOVER", 'would pick "{}"'.format(issue["title"]), issue["number"])
        return 0

    def wait(self, seconds):
        """Wait, but no longer than about a second once someone asks the loop to stop."""
        until = time.monotonic() + seconds
        while not self.stopped() and time.monotonic() < until:
            time.sleep(max(0, min(1, until - time.monotonic())))

    def loop_until_done(self, once, only):
        """run()'s work, with the lock held and signals set to end the loop the way Ctrl-C does."""
        idle = False
        while not self.stopped():
            self.tidy()
            issue = self.find(only)
            if issue is None:
                if not idle:
                    self.log("IDLE", "nothing ready")
                    idle = True
                if once:
                    break
                self.debug("looking again in {}s".format(self.cfg["poll_seconds"]))
                self.wait(self.cfg["poll_seconds"])
                continue
            idle = False
            if self.stopped():
                break  # asked for while it looked, so the issue isn't started
            if self.process(issue):
                return 1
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
    run.add_argument("--log-level", metavar="LEVEL", help="debug, info, warn or error, for this run")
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
    if args.log_level:
        loop.level, loop.level_problem = logs.chosen(loop.cfg, args.log_level)
    return loop.run(once=args.once, only=args.issue, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
