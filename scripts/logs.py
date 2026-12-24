"""Log levels, for the loop, ordinary sessions (sessions.py) and anything beside them that keeps a log.

One line per event: time, level, issue, step, detail.

    2026-12-24T10:15:02 INFO #12 BUILD round 1 done 3 files
    2026-12-24T10:17:40 WARN #12 BLOCKED still failing after 5 rounds
    2026-12-24T10:17:41 ERROR #12 could not comment on the issue: HTTP 403

Four levels, lowest first: debug, info, warn, error. The one chosen is the lowest that's written. It comes from, in
order: run's --log-level, SANVIO_LOG_LEVEL in the environment, "log_level" in loop.json, or info.

A log line never holds a prompt, an agent's output or a credential, at any level.
Standard library only, Python 3.9+. README.md, *Logging*, has how to use it.
"""
import os
from datetime import datetime

LEVELS = {"debug": 10, "info": 20, "warn": 30, "error": 40}
ALSO = {"warning": "warn", "err": "error"}  # what other tools call them
DEFAULT = "info"
VARIABLE = "SANVIO_LOG_LEVEL"
# A step whose lines aren't info. A step named for its level is left out of the line: the level says it.
STEPS = {"ERROR": "error", "WARN": "warn", "BLOCKED": "warn", "STOPPED": "warn", "BUDGET": "warn", "DEBUG": "debug"}


def named(value):
    """A level's own name for what someone wrote, such as WARNING, or None."""
    word = value.strip().lower() if isinstance(value, str) else ""
    word = ALSO.get(word, word)
    return word if word in LEVELS else None


def chosen(cfg, flag=None):
    """(level, None) from the first place that sets one, or (info, why) when that one isn't a level."""
    for value, where in ((flag, "--log-level"), (os.environ.get(VARIABLE) or None, VARIABLE),
                         (cfg.get("log_level"), "log_level in loop.json")):
        if value is not None:
            level = named(value)
            if level is None:
                return DEFAULT, "{} is {!r}, and must be one of {}".format(where, value, ", ".join(LEVELS))
            return level, None
    return DEFAULT, None


def level_of(step):
    return STEPS.get(step, "info")


def written(level, lowest):
    """Whether a line at level is written when lowest is the lowest wanted."""
    return LEVELS[level] >= LEVELS[lowest]


def line(level, step, text, number=None, who=None):
    """One log line, without its newline. A newline in the text would start a line with no time or level. who stands
    where the issue does, for a log that isn't about issues."""
    said = " ".join(str(text).splitlines())
    return "{} {} {} {}".format(datetime.now().isoformat(timespec="seconds"), level.upper(),
                                who or ("-" if number is None else "#{}".format(number)),
                                said if step == level.upper() else "{} {}".format(step, said))
