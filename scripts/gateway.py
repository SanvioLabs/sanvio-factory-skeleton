#!/usr/bin/env python3
"""One way in and one way out for every call a caller makes to run a job (SPEC-007).

    python3 scripts/gateway.py invoke <job> --caller NAME --as chat|loop|schedule [--request ID] [--parent RUN]
                                            [--timeout SECONDS]
    python3 scripts/gateway.py finish <run> [--outcome done|failed] [--field KEY=VALUE ...]

A caller, such as an extension that runs named jobs, imports this or runs it. `invoke` opens a request and prints
`run <run id>`, or refuses. `finish` closes it. Between the two, in this order, every time:

    envelope  a run id, the request id, who asked
    dedupe    a request id that is open or finished is refused; a refused one isn't finished, so it can be retried
    policy    the caller's own refusals, when it passes one
    lock      another open run of the same job is refused, from every door; one older than its timeout is
              closed first as abandoned

Every request that gets past the name checks leaves exactly one line in the call log, .loop/calls/<job>.jsonl:
done, failed, refused (naming the step) or abandoned. Open requests and finished request ids are kept beside it in
<job>.json, each job's files read and written only under <job>.lock. Lines and finished ids older than
SANVIO_KEEP_DAYS (90 by default) are pruned, and nothing is pruned while SANVIO_HOLD is on. SANVIO_GATEWAY_CALLS
moves the folder, for tests. A refusal is one line on stderr and exit 1; an unexpected error is one line naming the
step and the run, never a caller's input, and exit 2, and the call log still gets its line.

Standard library only, Python 3.9+. README.md, *The gateway*, has how a caller uses it.
"""
import argparse
import getpass
import json
import os
import re
import sys
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CALLS = Path(os.environ.get("SANVIO_GATEWAY_CALLS") or ROOT / ".loop" / "calls")
DOORS = ("chat", "loop", "schedule")
TIMEOUT = 1800  # seconds a request may stay open before the next invoke of its job closes it as abandoned
KEEP_DAYS = 90
NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
LOCK_WAIT = 60  # seconds invoke or finish waits for a job's lock
LOCK_STALE = 30  # seconds after which a lock nobody released is taken: it's only held for a read and a write
VERSION = 1


class Refused(Exception):
    """The request may not go on. Its message is one line, fit to show wherever the call came from."""


class Failed(Exception):
    """An unexpected error. Its message names the step and the run, never the error's own text."""


def clock():
    return datetime.now()


def keep_days():
    try:
        return int(os.environ.get("SANVIO_KEEP_DAYS") or KEEP_DAYS)
    except ValueError:
        return KEEP_DAYS


def held():
    return (os.environ.get("SANVIO_HOLD") or "").strip().lower() in ("on", "1", "true", "yes")


def job_of(run):
    job = run.rsplit("-", 1)[0]
    if not NAME.match(job):
        raise Refused("{} isn't a run this gateway made".format(run))
    return job


@contextmanager
def locked(job):
    """Hold <job>.lock for one read and write. It waits rather than refuses, and takes a lock older than
    LOCK_STALE, which only a killed process leaves behind."""
    CALLS.mkdir(parents=True, exist_ok=True)
    path = CALLS / (job + ".lock")
    give_up = time.monotonic() + LOCK_WAIT
    while True:
        try:
            os.close(os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            break
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > LOCK_STALE:
                    path.unlink()
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() > give_up:
                raise Failed("couldn't take {}'s lock in {} seconds".format(job, LOCK_WAIT))
            time.sleep(0.02)
    try:
        yield
    finally:
        try:
            path.unlink()
        except FileNotFoundError:
            pass  # taken as stale by a waiter after LOCK_STALE: the work under it is already written


def read_state(job):
    path = CALLS / (job + ".json")
    if not path.exists():
        return {"open": {}, "done": {}}
    state = json.loads(path.read_text(encoding="utf-8"))
    state.setdefault("open", {})
    state.setdefault("done", {})
    return state


def replace(source, target):
    """os.replace, tried again for a moment on Windows, where a reader holding the file refuses it."""
    for attempt in range(20):
        try:
            os.replace(str(source), str(target))
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.05)


def write_state(job, state):
    path = CALLS / (job + ".json")
    spare = path.with_suffix(".json.new")
    spare.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    replace(spare, path)


def append_line(job, line):
    with open(str(CALLS / (job + ".jsonl")), "a", encoding="utf-8") as out:
        out.write(json.dumps(line, sort_keys=True) + "\n")


def prune(job, state, now):
    """Drop finished ids and call-log lines older than the keep days, unless a hold is on."""
    if held():
        return
    cutoff = (now - timedelta(days=keep_days())).isoformat()
    state["done"] = {request: done for request, done in state["done"].items() if done["closed"] >= cutoff}
    path = CALLS / (job + ".jsonl")
    if path.exists():
        lines = path.read_text(encoding="utf-8").splitlines()
        kept = [text for text in lines if text.strip() and json.loads(text).get("time", "") >= cutoff]
        if len(kept) != len(lines):
            spare = path.with_suffix(".jsonl.new")
            spare.write_text("".join(text + "\n" for text in kept), encoding="utf-8")
            replace(spare, path)


def record(entry, outcome, now, step=None, fields=None):
    """The request's one call-log line."""
    started = datetime.fromisoformat(entry["started"])
    append_line(entry["job"], {
        "v": VERSION, "time": now.isoformat(), "caller": entry["caller"], "job": entry["job"],
        "door": entry["door"], "run": entry["run"], "request": entry["request"], "parent": entry["parent"],
        "asked_by": entry["asked_by"], "outcome": outcome, "step": step,
        "minutes": round((now - started).total_seconds() / 60, 1), "fields": fields or {}})


def close(state, entry, outcome, now, step=None, fields=None):
    record(entry, outcome, now, step, fields)
    state["open"].pop(entry["run"], None)
    state["done"][entry["request"]] = {"run": entry["run"], "closed": now.isoformat(), "outcome": outcome}


def holder(state, request):
    """The run that has this request id, open or finished, or None."""
    for run, entry in state["open"].items():
        if entry["request"] == request:
            return run
    done = state["done"].get(request)
    return done["run"] if done else None


def invoke(caller, job, door, request=None, parent=None, policy=None, timeout=TIMEOUT):
    """Open a request for one run of job and return its run id, or raise Refused or Failed. policy(job, door)
    returns a reason the job may not run, or None."""
    if not NAME.match(caller or "") or not NAME.match(job or ""):
        raise Refused("a caller and a job are lowercase letters, digits, - and _: {!r}, {!r}".format(caller, job))
    if door not in DOORS:
        raise Refused("a call comes in by {}, not {!r}".format(", ".join(DOORS), door))
    if request is None:
        if door != "chat":
            raise Refused("a {} call needs a request id".format(door))
        request = "chat-" + uuid.uuid4().hex
    now = clock()
    run = "{}-{}".format(job, now.strftime("%Y%m%dT%H%M%S%f"))
    entry = {"caller": caller, "job": job, "door": door, "run": run, "request": request, "parent": parent,
             "asked_by": parent or (getpass.getuser() if door == "chat" else request),
             "started": now.isoformat(), "timeout": timeout}
    with locked(job):
        state, step = None, "envelope"
        try:
            state = read_state(job)
            prune(job, state, now)
            step = "lock"
            for other in list(state["open"].values()):
                if now - datetime.fromisoformat(other["started"]) > timedelta(seconds=other["timeout"]):
                    close(state, other, "abandoned", now)
            step = "dedupe"
            has = holder(state, request)
            if has:
                return refuse(state, entry, now, step, "duplicate request {}: {} has it".format(request, has))
            step = "policy"
            reason = policy(job, door) if policy else None
            if reason:
                return refuse(state, entry, now, step, "{} may not run: {}".format(job, reason))
            step = "lock"
            if state["open"]:
                return refuse(state, entry, now, step, "{} is already open: {}".format(job, next(iter(state["open"]))))
            state["open"][run] = entry
            write_state(job, state)
            return run
        except (Refused, Failed):
            raise
        except Exception:
            record(entry, "failed", now, step)
            if state is not None:
                write_state(job, state)
            raise Failed("the gateway failed at {} for {}".format(step, run))


def refuse(state, entry, now, step, why):
    """Record a refused request and raise. A refused request id isn't finished, so it isn't added to done."""
    record(entry, "refused", now, step)
    write_state(entry["job"], state)
    raise Refused(why)


def finish(run, outcome="done", fields=None):
    """Close an open request with done or failed, writing its call-log line. Refused when the run isn't open."""
    if outcome not in ("done", "failed"):
        raise Refused("a run finishes done or failed, not {!r}".format(outcome))
    job = job_of(run)
    now = clock()
    with locked(job):
        state = read_state(job)
        entry = state["open"].get(run)
        if entry is None:
            for done in state["done"].values():
                if done["run"] == run:
                    raise Refused("{} was already closed as {}".format(run, done["outcome"]))
            raise Refused("no open run {}".format(run))
        try:
            close(state, entry, outcome, now, fields=fields)
            prune(job, state, now)
            write_state(job, state)
        except Exception:
            raise Failed("the gateway failed at finish for {}".format(run))


def fields_of(pairs):
    out = {}
    for pair in pairs or []:
        key, sep, value = pair.partition("=")
        if not sep or not NAME.match(key):
            raise Refused("--field takes KEY=VALUE, with a lowercase key: {!r}".format(pair))
        out[key] = value
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description="Open and close a call to run a job.")
    commands = parser.add_subparsers(dest="command", required=True)
    opening = commands.add_parser("invoke", help="open a request and print its run id, or refuse")
    opening.add_argument("job")
    opening.add_argument("--caller", required=True)
    opening.add_argument("--as", dest="door", required=True, choices=DOORS)
    opening.add_argument("--request")
    opening.add_argument("--parent")
    opening.add_argument("--timeout", type=int, default=TIMEOUT)
    closing = commands.add_parser("finish", help="close an open request")
    closing.add_argument("run")
    closing.add_argument("--outcome", default="done", choices=("done", "failed"))
    closing.add_argument("--field", action="append", default=[], metavar="KEY=VALUE")
    args = parser.parse_args(argv)
    try:
        if args.command == "invoke":
            print("run " + invoke(args.caller, args.job, args.door, args.request, args.parent,
                                  timeout=args.timeout))
        else:
            finish(args.run, args.outcome, fields_of(args.field))
            print("closed " + args.run)
    except Refused as why:
        print(why, file=sys.stderr)
        return 1
    except Failed as why:
        print(why, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
