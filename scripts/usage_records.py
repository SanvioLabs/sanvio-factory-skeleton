#!/usr/bin/env python3
"""What each agent session used: one line for each session and model in .loop/usage.jsonl (SPEC-018).

The loop calls keep() when an agent it ran ends, a failed or timed-out one included. A record holds counts, the
model's name, the session's id and where the work was. It never holds a prompt, a reply, a path or a command: each
reader below takes named numbers out of what the agent printed or saved, and nothing else.

    {"v": 1, "time": "2026-12-25T18:04:11Z", "who": "loop", "session": "...", "repo": "you/shop", "issue": 12,
     "round": 1, "step": "build", "agent": "codex", "model": "...", "input": 3, "cache_read": 0,
     "cache_write": 11779, "output": 261, "reported_usd": null, "credits": null, "seconds": 74.2, "ok": true}

null means the agent didn't say, and never means none. "input" leaves out cached tokens, read or written, whichever
agent reported them, so the four counts can be priced apart and added up. Codex counts both inside its input.

Lines older than SANVIO_KEEP_DAYS (90 by default) are dropped when the loop starts, and none while SANVIO_HOLD is on.
Standard library only, Python 3.9+.

From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gateway import held, keep_days  # noqa: E402 (one rule for how long the factory keeps a record)

VERSION = 1
MOST = 10 ** 15
FILE = "usage.jsonl"
COUNTS = ("input", "cache_read", "cache_write", "output")
MONEY = ("reported_usd", "credits")
CODEX_SESSION = re.compile(r"^session id:\s*([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})\s*$", re.M)
NAME = re.compile(r"[\w.:/@\[\]-]{1,120}")
SESSION = re.compile(r"[\w-]{1,80}")
READS = ("claude", "codex")  # the agents this file reads by itself, so silence from one is worth a warning


def number(value, whole=True):
    """value when it's a count (or an amount, with whole=False) from 0 up, else None: a bool or NaN isn't one, nor is
    a number too big to be a session's."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= MOST:
        return None
    return int(value) if whole else value


def name(value, shape=NAME):
    """A model's name, or with SESSION a session's id, as given. None for anything that doesn't look like one."""
    return value if isinstance(value, str) and shape.fullmatch(value) else None


def used(model=None, reported_usd=None, credits=None, **counts):
    found = {"model": name(model)}
    found.update({key: number(counts.get(key)) for key in COUNTS})
    found.update(reported_usd=number(reported_usd, whole=False), credits=number(credits, whole=False))
    return found


def json_lines(text):
    for line in text.splitlines():
        if line.lstrip().startswith("{"):
            try:
                found = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if isinstance(found, dict):
                yield found


def last_result(out):
    """The last {"type": "result"} line an agent printed, or None."""
    result = None
    for found in json_lines(out):
        if found.get("type") == "result":
            result = found
    return result


def from_result(out):
    """(session id, [used]) from the last {"type": "result"} line an agent printed. Claude Code's has modelUsage, by
    model. Another agent's wrapper can give "usage" as a list in this file's own names. ([] when neither is there.)"""
    result = last_result(out)
    if result is None:
        return None, []
    session, models, total = name(result.get("session_id"), SESSION), result.get("modelUsage"), result.get("usage")
    if isinstance(models, dict) and models:
        return session, [used(model, row.get("costUSD"), input=row.get("inputTokens"), output=row.get("outputTokens"),
                              cache_read=row.get("cacheReadInputTokens"),
                              cache_write=row.get("cacheCreationInputTokens"))
                         for model, row in models.items() if isinstance(row, dict)]
    if isinstance(total, list):
        return session, [used(**{key: row.get(key) for key in ("model",) + COUNTS + MONEY})
                         for row in total if isinstance(row, dict)]
    if isinstance(total, dict):
        return session, [used(None, result.get("total_cost_usd"), input=total.get("input_tokens"),
                              output=total.get("output_tokens"), cache_read=total.get("cache_read_input_tokens"),
                              cache_write=total.get("cache_creation_input_tokens"))]
    cost = number(result.get("total_cost_usd"), whole=False)
    return session, [used(None, cost)] if cost is not None else []


def codex_home():
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def from_codex(err, home=None):
    """(session id, [used]) for the session Codex named on stderr, from the file it saved. Its totals only ever grow, so
    each step up belongs to the model in use at the time."""
    named = CODEX_SESSION.search(err)
    if not named:
        return None, []
    session = named.group(1).lower()
    files = sorted((home or codex_home()).glob("sessions/*/*/*/rollout-*{}.jsonl".format(session)))
    if len(files) != 1:
        return session, []
    model, inside, last, by_model = None, None, {}, {}
    with files[0].open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            for found in json_lines(line):
                body = found.get("payload")
                if not isinstance(body, dict):
                    continue
                if found.get("type") == "session_meta":
                    inside = inside or body.get("id")
                elif found.get("type") == "turn_context":
                    model = name(body.get("model"))
                elif body.get("type") == "token_count":
                    info = body.get("info")
                    total = info.get("total_token_usage") if isinstance(info, dict) else None
                    if isinstance(total, dict):
                        now = {key: number(total.get(key, 0 if key == "cache_write_input_tokens" else None)) for key in
                               ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens")}
                        if None in now.values():  # not the format this knows, and a 0 would be a guess
                            return session, []
                        row = by_model.setdefault(model, dict.fromkeys(now, 0))
                        for key, value in now.items():
                            row[key] += max(0, value - last.get(key, 0))
                        last = now
    if not isinstance(inside, str) or inside.lower() != session:
        return session, []
    return session, [used(model, output=row["output_tokens"], cache_read=row["cached_input_tokens"],
                          cache_write=row["cache_write_input_tokens"],
                          input=max(0, row["input_tokens"] - row["cached_input_tokens"]
                                    - row["cache_write_input_tokens"]))
                     for model, row in by_model.items()]


def program(cmd):
    return Path(cmd[0].replace("\\", "/")).stem.lower() if cmd else ""


def read(cmd, out, err):
    """(agent, session id, [used]) for one agent run. An agent that said nothing has one used of nulls, so its session
    is still counted. A wrapper runs as python3 or the like, so its result line can say which "agent" it ran."""
    agent = program(cmd)
    if agent not in READS:
        agent = name((last_result(out) or {}).get("agent"), SESSION) or agent
    session, found = from_codex(err) if agent == "codex" else from_result(out)
    return agent, session, found or [used()]


def keep(folder, cmd, out, err, **where):
    """Append a line for each model a session used to folder's usage.jsonl. where is what the loop knows: repo, issue,
    round, step, seconds, ok. Returns (the records, what to warn about or None). It never raises for what an agent
    printed or a file it can't write: a record is never a reason to stop the work."""
    agent, why = program(cmd), None
    try:
        agent, session, found = read(cmd, out, err)
    except (OSError, ValueError, TypeError, AttributeError, RecursionError):
        session, found = None, [used()]
    if agent in READS and all(row[key] is None for row in found for key in COUNTS):
        why = "couldn't read what {} used, so {} counts it as unknown".format(agent, FILE)
    base = {"v": VERSION, "time": stamp(datetime.now(timezone.utc)), "who": "loop", "session": session, "agent": agent}
    base.update({key: where.get(key) for key in ("repo", "issue", "round", "step", "seconds", "ok")})
    records = [dict(base, **row) for row in found]
    try:
        with (Path(folder) / FILE).open("a", encoding="utf-8") as lines:
            lines.write("".join(json.dumps(record) + "\n" for record in records))
    except OSError as error:
        why = "couldn't write {}: {}".format(FILE, error.strerror or type(error).__name__)
    return records, why


def stamp(when):
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def prune(folder, now=None):
    """Drop lines older than the days kept. A line this version can't read stays: it may be a later version's.
    Returns what to warn about, or None."""
    path = Path(folder) / FILE
    if held() or not path.is_file():
        return None
    try:
        oldest = stamp((now or datetime.now(timezone.utc)) - timedelta(days=keep_days()))
    except OverflowError:  # longer than there are dates for, so nothing is that old
        return None
    fresh = path.with_name(FILE + ".new")
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        kept = [line for line in lines if not old(line, oldest)]
        if len(kept) != len(lines):
            fresh.write_text("".join(kept), encoding="utf-8")
            os.replace(fresh, path)
    except OSError as error:  # Windows, for one, won't replace a file another program has open
        fresh.unlink(missing_ok=True)
        return "couldn't drop old lines from {}: {}".format(FILE, error.strerror or type(error).__name__)
    return None


def old(line, oldest):
    found = next(json_lines(line), {})
    return found.get("v") == VERSION and isinstance(found.get("time"), str) and found["time"] < oldest
