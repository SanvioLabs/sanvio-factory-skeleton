# What's new

Newest first. Each entry has a dated heading, what it adds, the files it
touched, and **Do:** what you need to do to take it.

Any noticeable change gets an entry at the top, in the same change: something
new, something that works differently, something that moved, or anything
someone has to act on.

## 2026-12-17 · No issue goes unseen, and no issue stays "working"

The loop asks GitHub only for open issues labelled `loop-ready`, up to 1,000,
instead of the 50 newest open issues of any label, so an old ready issue in a
busy repo is no longer missed. When the loop starts, any issue
`.loop/status.json` still shows as working (from a run that crashed or was
killed) is marked `interrupted`, with an ERROR line saying where it stopped.

Files: `scripts/loop.py`, `tests/test_loop.py`, `skills/loop-control/SKILL.md`.

**Do:** nothing.

## 2026-12-17 · The setup check reads branch protection

`scripts/check_setup.py` now fails when the base branch (`base` in
`loop.json`, else `main`) doesn't require a pull request and at least one
check, since CI can report a failure without blocking the merge. It warns
when it can't read the protection, and never passes then.

Files: `scripts/check_setup.py`, `tests/test_check_setup.py`.

**Do:** run `python3 scripts/check_setup.py` and fix any FAIL.

## 2026-12-17 · A dollar budget per issue

`max_issue_cost_usd` in `loop.json` blocks an issue once its agents have
reported spending more than that, checked before each agent starts. `0`, the
default, means no budget, and a value that isn't a number stops the loop
before it starts. A `claude` agent now runs with `--output-format json` so it
reports its cost, and each issue's spend shows as `cost_usd` in
`.loop/status.json`.

Files: `scripts/loop.py`, `tests/test_loop.py`, `README.md`.

**Do:** set `max_issue_cost_usd` in `loop.json`.

## 2026-12-17 · The first skeleton

The folders, a README in each, the loop, a setup check, two skills, a reviewer
agent, the pre-commit hook and CI. The loop is the one-file version Sanvio
Factory shipped on 2026-10-09, with checkouts in `~/.sanvio-loop/`.

Files: everything.

**Do:** `git config core.hooksPath .githooks`, then `python3 scripts/check_setup.py`.
