"""Your own commands before (pre), beside (during) and after (post) a step: the one hook runner (SPEC-006, SPEC-007).

scripts/loop.py runs the hooks loop.json names through it, and anything else with steps of its own can too. The
caller says which points it has, what each hook is told, and where output and warnings go; the format, the order,
the timeouts and what a failure does are here, so they're the same everywhere. README.md, *Hooks*, has the format.

A hook is a separate process in a group of its own, so one that crashes or hangs can't take its caller with it.
Not run by itself. Standard library only, Python 3.9+.

From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
"""
import math
import os
import shlex
import signal
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime

TIMEOUT = 60  # seconds one hook may take, unless its entry says; a during hook without every has no limit
OUTPUT_CAP = 100_000
FOUND = 3  # how a hook with on_fail "fix" says it found something: a script that crashes exits 1
PYTHON = "{python}"  # what a command starts with to be run by the Python that runs its caller (SPEC-012)


def on_windows():
    """Whether this is Windows. Every Windows choice asks this, so a test can answer it."""
    return os.name == "nt"


# Windows looks for a program in the current folder before PATH, unless this is set. Its value says who set it.
PATH_ONLY, OURS = "NoDefaultCurrentDirectoryInExePath", "sanvio-factory"
if on_windows():
    os.environ.setdefault(PATH_ONLY, OURS)


def shell_env(env=None):
    """The environment for a command the factory's owner wrote, such as test_command: a script in its folder still
    runs by its bare name."""
    env = dict(os.environ if env is None else env)
    if env.get(PATH_ONLY.upper(), env.get(PATH_ONLY)) == OURS:  # os.environ holds names in capitals on Windows
        env.pop(PATH_ONLY.upper(), None)
        env.pop(PATH_ONLY, None)
    return env


def own_group():
    """Popen's arguments that start a command in a process group of its own, so its caller can end it and
    everything it started together. A Ctrl-C at the terminal then reaches only the caller, which ends the group."""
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


def command(run):
    """An entry's command as the shell gets it. A settings file can be shared, and python3 isn't on every machine, so
    {python} at its start stands for the Python running this."""
    if not run.startswith(PYTHON + " "):
        return run
    return ('"{}"'.format(sys.executable) if on_windows() else shlex.quote(sys.executable)) + run[len(PYTHON):]


def finish(proc, text=None, timeout=None):
    """proc.communicate(), which a Ctrl-C can cut short. On Windows, Python can't answer one while it waits for
    another program, so there it waits half a second at a time."""
    if not on_windows():
        return proc.communicate(text, timeout=timeout)
    ends = None if timeout is None else time.monotonic() + timeout
    while True:
        try:
            return proc.communicate(text, timeout=0.5 if ends is None else max(0, min(0.5, ends - time.monotonic())))
        except subprocess.TimeoutExpired:
            if ends is not None and time.monotonic() >= ends:
                raise subprocess.TimeoutExpired(proc.args, timeout) from None
            text = None  # it's been given


def entry_problem(hook, points, may_block, may_fix=()):
    """Why one entry can't be used, or None."""
    if not isinstance(hook, dict):
        return "isn't an object"
    extra = sorted(set(hook) - {"at", "run", "timeout", "every", "on_fail"}, key=str)
    if extra:
        return "has an unknown key: {}".format(", ".join(map(str, extra)))
    if not isinstance(hook.get("run"), str) or not hook["run"].strip():
        return "needs run, the command, as text"
    if hook.get("at") not in points:
        return "has at {!r}, which isn't one of {}".format(hook.get("at"), ", ".join(points))
    for key in ("timeout", "every"):
        value = hook.get(key)
        if key in hook and (isinstance(value, bool) or not isinstance(value, (int, float))
                            or not math.isfinite(value) or value <= 0):
            return "{} isn't a number of seconds above 0".format(key)
    if "every" in hook and not hook["at"].startswith("during:"):
        return "every is for a during hook only"
    if hook.get("on_fail", "warn") not in ("warn", "block", "fix"):
        return "on_fail isn't warn, block or fix"
    if hook.get("on_fail") == "fix" and hook["at"] not in may_fix:
        return "on_fail fix is only for {}".format(", ".join(may_fix) or "the loop's own hooks")
    if hook.get("on_fail") == "block" and hook["at"] not in may_block:
        return "on_fail block is only for {}".format(", ".join(may_block))
    return None


def problem(hooks, points, may_block, may_fix=()):
    """Why a list of hooks can't be used, naming the entry by its place from 1, or None. points is every `at` the
    caller has, such as "pre:build", may_block those where a hook may stop the step, and may_fix those where it may
    send the work back."""
    if hooks is None:
        return None
    if not isinstance(hooks, list):
        return "hooks isn't a list"
    for position, hook in enumerate(hooks, 1):
        why = entry_problem(hook, points, may_block, may_fix)
        if why:
            return "hooks entry {} {}".format(position, why)
    return None


class Runner:
    """Runs one list of hooks that problem() has passed.

    root       the folder every hook runs in
    event      event(at, subject, **told) gives the JSON text a hook gets on stdin; during hooks call it from
               their own threads
    output     output(subject) gives the file hook output is appended to
    warn       warn(text, subject) says one line about a hook that failed
    started    started(name, pid, subject), when a hook's process starts, so a caller that's killed outright
               leaves a record of what to end; ended(name) once it's over
    subject    whatever the caller's steps are about, such as an issue number, or None
    """

    def __init__(self, hooks, root, event, output, warn, started=None, ended=None):
        self.all, self.root, self.event, self.output, self.warn = hooks or [], str(root), event, output, warn
        self.started, self.ended = started or (lambda *a: None), ended or (lambda *a: None)

    def at(self, at):
        return [hook for hook in self.all if hook["at"] == at]

    def failed(self, hook, code, subject):
        """Say a hook failed, and return the reason, which names the point and never the command: a caller may
        show it where other people read, such as a comment on GitHub."""
        how = "timed out" if code is None else "exit {}".format(code)
        self.warn("the {} hook failed ({}): {}. Its output is in {}".format(
            hook["at"], how, hook["run"], self.output(subject)), subject)
        return "the {} hook failed ({})".format(hook["at"], how)

    def run(self, at, subject=None, found=None, **told):
        """Run the hooks at one point, one at a time, in the list's order. None, or, when one that may block
        failed, the reason. One with on_fail "fix" that exits FOUND adds what it said to found, a list. Any other
        way it fails, it couldn't check, and that blocks."""
        for hook in self.at(at):
            code, said = self.one(hook, "hook", self.event(at, subject, **told), subject)
            fixes = hook.get("on_fail") == "fix"
            if fixes and code == FOUND and found is not None:
                found.append(said.strip() or "The {} hook asked for a fix, and didn't say what.".format(at))
            elif code != 0:
                why = self.failed(hook, code, subject)
                if fixes or hook.get("on_fail") == "block":
                    return why
        return None

    def one(self, hook, name, text, subject):
        """Run one hook to its end or its timeout. (its exit code, or None when it timed out; what it said)."""
        # nosec B602: a hook is a command the factory's owner wrote in loop.json, run through the shell on purpose
        proc = subprocess.Popen(command(hook["run"]), cwd=self.root, shell=True, env=shell_env(),  # nosec B602
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace", **own_group())
        self.started(name, proc.pid, subject)
        code, said = None, ""
        try:
            said = finish(proc, text, hook.get("timeout", TIMEOUT))[0]
            code = proc.returncode
        except subprocess.TimeoutExpired:
            end_group(proc.pid)
            said = proc.communicate()[0]
        except BaseException:
            end_group(proc.pid)
            proc.wait()
            raise
        finally:
            self.ended(name)
        with open(self.output(subject), "a", encoding="utf-8") as handle:
            handle.write("== {} {}: {}\n{}\n".format(
                datetime.now().isoformat(timespec="seconds"), hook["at"],
                "timed out" if code is None else "exit {}".format(code), (said or "")[-OUTPUT_CAP:]))
        return code, said or ""

    @contextmanager
    def during(self, point, subject=None):
        """Run a point's during hooks beside the work in the with block, and end them, and anything they
        started, when it ends, however it ends."""
        over = threading.Event()
        beside = [threading.Thread(target=self.beside, args=(hook, subject, over, "{}-{}".format(point, i)), daemon=True)
                  for i, hook in enumerate(self.at("during:" + point))]
        for thread in beside:
            thread.start()
        try:
            yield
        finally:
            over.set()
            for thread in beside:
                thread.join()

    def beside(self, hook, subject, over, name):
        """One during hook, on its own thread: once, or again every so many seconds, until over is set. It says a
        failure once, not on every repeat."""
        said, every = False, hook.get("every")
        limit = hook.get("timeout", TIMEOUT if every else None)
        while not over.is_set():
            with open(self.output(subject), "a", encoding="utf-8") as out:
                proc = subprocess.Popen(command(hook["run"]), cwd=self.root, shell=True, env=shell_env(),  # nosec B602
                                        stdin=subprocess.PIPE, stdout=out, stderr=out, text=True, encoding="utf-8",
                                        **own_group())
            self.started(name, proc.pid, subject)
            try:
                proc.stdin.write(self.event(hook["at"], subject))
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
            self.ended(name)
            if not over.is_set() and code != 0 and not said:
                said = True
                self.failed(hook, code, subject)
            if not every:
                return
            over.wait(every)
