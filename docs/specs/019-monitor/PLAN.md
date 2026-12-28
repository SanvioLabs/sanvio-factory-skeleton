---
spec: SPEC-019
status: ready
created: 2026-12-25
updated: 2026-12-25
---

# Implementation Plan: SPEC-019

## Specification

Link: [`./SPEC.md`](SPEC.md). Its status when this plan was written: `ready` as of
2026-12-25.

## Repository Analysis

| Inspected | What it showed |
|---|---|
| `scripts/loop.py` `mark()`, `save_status()` | Each row has the step, state, round, tests, review, link, reason, cost, `started` and `updated`. The file is replaced whole, so a reader never sees half of it, and keeps 20 rows |
| `tidy()` | A row whose pull request closed gets `recorded`, but only while a loop runs. The page has to ask the code host itself |
| `take_lock()`, `release_lock()` | The guard holds the loop's process number since #136. `release_lock()` deletes `lock`, so a lock file nobody holds means a crash or a loop this machine can't see |
| `voice.py` `running()`, `projects.py` `describe()` | Both trust the number in `lock` alone |
| `scripts/adapters/repo/github.py` | No way to read one issue's text and comments. `blocked()` asks for one issue and only its number |
| `voice.py` `Handler`, `Server`, `start()` | The local server, its key, `Host` check and content policy, and starting a loop that outlives the page. All of it was reviewed and is in use |
| `scripts/export.py` `FIELDS` | The record Trends needs: outcome, rounds, minutes, cost, repo and when the pull request closed. No title or text |
| SPEC-012 | An offered hook has to run a script the extension placed, so `monitor.py` writes the history itself and doesn't point at `export.py` |

## Architecture Impact

The core gains two small functions other extensions use too. The page is the
extension's.

- **`loop.running(folder)`** in the core: `True`, `False` or `None` for can't tell.
  It tries the guard, as `take_lock()` does, and lets go at once. `take_lock()` will try
  for up to half a second, so a look can never turn a starting loop away.
- **`Tracker.item(number)`**: one `item()` with its comments and a link. An adapter
  without it still loads, and the page then offers no labelling and says why.
- **The local server isn't shared code.** `monitor.py` carries its own copy of about
  60 lines from `voice.py`, because an extension can't rely on another one being
  there. If a third needs it, it moves to the core.

## Files Expected to Change

| File | Change |
|---|---|
| `scripts/loop.py` | `running()`, and `take_lock()` trying more than once |
| `scripts/adapters/repo/__init__.py`, `github.py` | `item()`, and `blocked()` listing them all with titles |
| `extensions/known.json`, `README.md`, `CHANGELOG.md` | `monitor`, and what an extension can now ask the core |
| In the extensions repo, `projects.py` and `voice.py` | They ask `loop.running()` |
| In the extensions repo, `azure_devops.py` | `item()`, and `blocked()` with titles |

## New Files Expected

| File | Purpose |
|---|---|
| `extensions/monitor/extension.json` | Files, the `monitor` command, its rows and its two hooks |
| `extensions/monitor/scripts/monitor.py` | The server, the columns, the four actions and `record`, which the hooks run |
| `extensions/monitor/scripts/monitor.html` | The page, from [`mockup.html`](mockup.html) |
| `extensions/monitor/tests/test_monitor.py`, `docs/monitor.md` | Tests and the guide |

## Data Model Changes

`.loop/history.jsonl`, in the factory's own `.loop/`: `export.py`'s record with
`"v": 1` added, one line for each issue that ends and each pull request that closes. A
reader skips a version it doesn't know and says how many. `time` carries this machine's zone,
which the loop's own record leaves out, since a loop in a container can be on another.
Several loops can write at once, so each line is added under the system's lock on
`history.lock`.

## Security Impact

- SEC-001: `voice`'s checks and their tests come with the copied code.
- SEC-002: the page builds every element with `textContent`. A test puts HTML and a
  `javascript:` link in every field the page shows.
- SEC-003: an action is a fixed name, a repo from the server's own list and a whole
  number. A yes carries a code the server made for the message it showed, good once
  and for that text only (REQ-007).
- SEC-004: files are opened by name from a fixed list, and a link is refused.

## Test Strategy

Test first. The column rules are one function from a status, a queue and the
tracker's answers to a list of cards, tested without a server. The server is tested
over HTTP on a free port, as `voice` is. Each check is proved by breaking the code it
covers. The suite runs on Linux, macOS and Windows, on Python 3.9 and 3.13.

## Rollout Plan

1. The core's two functions, with `projects` and `voice` using the first. That
   fixes a wrong "running" after a power cut whether or not the page ships.
2. The board, to look at only.
3. The four actions.
4. The history hooks, then the live and watched checks. Ships as `2027.02`.
5. Trends, in `2027.03`.

## Rollback Plan

`./factory hooks off monitor`, then `./factory remove monitor`. Nothing in the core
depends on it, and the history file stays until someone deletes it.

## Risks

| Risk | Handling |
|---|---|
| February already holds `usage`, `agents`, hooks, modes and the AWS reviews | The board depends on hooks alone. If hooks slip, it ships without history |
| Asking GitHub once a minute for each open pull request adds up | One question for each card shown, and none while no page is open |
| `running()` can't see into a container | It says it can't tell (REQ-012). T013 checks what each system really shows |
| Trends is thin at first | It says how many issues each figure rests on (REQ-011) |
| Two copies of the local server drift | The guide for extension authors names both, and the same security tests run on each |
