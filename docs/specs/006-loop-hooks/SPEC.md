---
id: SPEC-006
status: complete
created: 2026-12-21
updated: 2026-12-21
owner: Pat
---

# SPEC-006: Your own commands before, during and after each step of the loop

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

## Summary

The loop runs commands you name before (`pre`), during (`during`) and after
(`post`) the whole loop and each of its steps, in the manner of aspect-oriented programming: the
loop's own code stays as it is, and what you add sits beside it, declared in
one place. Sending metrics becomes the first such command, `scripts/export.py`,
instead of code inside the loop.

## Problem

Anything a team wants at a point in the loop has to be written into
`scripts/loop.py`: metrics were (SPEC-005), and a chat message, a ticket update
in another tool, a scan before a pull request or a liveness signal would be
next. Each one grows a file held to 1,500 lines, puts a team's own needs in a
file updates replace, and has to be maintained by everyone who doesn't use it.

## Goals

1. A team adds behaviour at any step by naming a command, in any language,
   without editing `scripts/loop.py`.
2. Metrics leave `loop.py` and work the same way as anything a team adds.
3. With no hooks set, the loop behaves exactly as it does today.

## Non-Goals

- Changing a step's input or result: a hook can't edit a prompt, a plan or a
  verdict (Open Question 4, and 1).
- Replacing a step with a command of your own.
- Hooks on an agent's tool calls. The agent's own settings do that.
- Sanvio Factory's loop, which can take the same format later (Open Question 2).

## Design

`hooks` in `loop.json` is a list. Each entry says when, and what to run:

```json
"hooks": [
  {"at": "post:issue", "run": "python3 scripts/export.py --file metrics.jsonl"},
  {"at": "post:pr",    "run": "python3 scripts/export.py --file metrics.jsonl"},
  {"at": "pre:scale",  "run": "./scripts/scan.sh", "on_fail": "block"},
  {"at": "during:loop", "run": "./scripts/alive.sh", "every": 60}
]
```

**Where a hook can go.** `at` is `pre`, `during` or `post`, then a point:

| Point | `pre` | `during` | `post` |
|---|---|---|---|
| `loop` | Before anything | While the loop runs, idle or not | It ended, or was interrupted |
| `discover` | Before each look for an issue | While it looks | It looked, whether or not it took one |
| `issue` | An issue is picked | While it's worked | It ends: pull request, blocked or skipped. A stopped one is taken again, so it hasn't ended |
| `shape` | Before the plan | While it's written | The plan is saved |
| `build` | Before each round's build | While the agent builds | The round's commit is made |
| `validate` | Before the tests | While tests and review run | The verdict is in |
| `scale` | Before the push | While the pull request is opened | It's open |
| `pr` | (none) | (none) | It was merged or closed |

**What a hook gets.** One JSON object on stdin, and the same object at every
point, `null` where a value isn't known yet:

```json
{"v": 1, "at": "post:validate", "time": "2026-12-21T18:04:11", "repo": "acme/app",
 "issue": 12, "round": 2, "outcome": null, "tests": "passed", "review": "PASS",
 "cost_usd": 1.06, "minutes": 14.2, "pr": null, "pr_closed_at": null,
 "folder": "/home/me/app/.loop/issue-12", "checkout": "/home/me/.sanvio-loop/app/issue-12"}
```

It holds no title, body or agent output. `folder` and `checkout` are paths: a
hook you wrote can read the plan, the diff or the review there if it needs to.

**What a hook can do to the loop.** Its exit code, and nothing else. By default
a failure is one `WARN` line and the loop goes on. With `"on_fail": "block"`,
allowed on `pre` hooks and `post:validate`, the step doesn't happen: the issue is
blocked, its comment naming the point and not the command, which is how a scan
holds back a pull request. Before `discover`, no issue is taken until the hook
passes. Before `loop`, the loop doesn't start.

**`during`.** The command runs beside the step and is ended when the step ends.
With `every`, it's started again that many seconds after it finishes, for a
liveness signal.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Ubiquitous | `loop.json` may hold `hooks`, a list of objects with `at` and `run`, where `at` is any point in the Design's table, the whole loop and `discover` included, and optionally `timeout` (seconds, default 60), `on_fail` (`warn`, the default, or `block`) and `every` (seconds, `during` only). |
| REQ-002 | Unwanted | If an entry has an unknown key, an `at` outside the Design's table, or a setting its point doesn't allow, then the loop shall refuse to start and name the entry. |
| REQ-003 | Event-Driven | When the loop reaches a point, it shall run that point's hooks one at a time in the list's order, from the factory's root, with the event as JSON on stdin. |
| REQ-004 | State-Driven | While a step runs, its `during` hooks shall run beside it, and the loop shall end them, and anything they started, when the step ends. |
| REQ-005 | Unwanted | If a hook fails or passes its timeout, then the loop shall log one `WARN` line naming it and go on, or, with `on_fail` `block`, stop the step as the Design says. |
| REQ-006 | Ubiquitous | The event shall hold the Design's keys at every point, and never the issue's title, its body, or anything an agent wrote. |
| REQ-007 | Ubiquitous | `post:issue` shall run once for each time an issue ends, and `post:pr` once for each pull request found merged or closed. |
| REQ-008 | Ubiquitous | `scripts/export.py` shall read an event on stdin and append it to `--file`, POST it to `--url` with a bearer token from the variable `--token-env` names, or both, holding SPEC-005 REQ-009's fields. |
| REQ-009 | Unwanted | If `loop.json` still has `metrics`, then the loop shall refuse to start and print the two `hooks` entries that replace it. |
| REQ-010 | Ubiquitous | With no `hooks`, the loop shall start no process and write no line that it doesn't today. |
| REQ-012 | Ubiquitous | The runner shall be one module, `scripts/hooks.py`, that knows nothing of the loop: a caller gives it its points, what each hook is told, and where output and warnings go. `scripts/loop.py` shall have no runner of its own (SPEC-007 REQ-017). |
| REQ-011 | Event-Driven | When `run --dry-run` runs, it shall list the hooks it would run and run none. |

## Acceptance Criteria

| ID | Requirements | Criterion | Check |
|---|---|---|---|
| AC-001 | REQ-001, REQ-002 | A well-formed list starts; each malformed one stops the loop, naming the entry | `tests/test_loop.py` |
| AC-002 | REQ-003, REQ-006, REQ-007 | A stand-in hook at every point records what it got: the right points, in order, with every key and no title | `tests/test_loop.py` |
| AC-003 | REQ-004 | A `during` hook that never ends is gone, with its child, once the step is; `every` starts it again | `tests/test_loop.py`, on Linux, macOS and Windows |
| AC-004 | REQ-005 | A failing and a hanging hook each give one `WARN`; with `block`, no pull request opens | `tests/test_loop.py` |
| AC-005 | REQ-008, REQ-009 | SPEC-005's metrics tests pass against `scripts/export.py`; an old `metrics` key names its replacement | `tests/test_export.py` |
| AC-006 | REQ-010, REQ-011 | The existing suite passes unchanged with no hooks, and a dry run starts none | `tests/test_loop.py` |
| AC-008 | REQ-012 | A caller with points of its own runs its hooks through `scripts/hooks.py`, and the loop has no second runner | `tests/test_hooks.py` |
| AC-007 | REQ-003, REQ-008 | One real issue in the sandbox, with export at `post:issue` and `post:pr`, and a `pre:scale` hook that blocks another | the sandbox |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | Hooks come only from the `loop.json` in the clone the loop runs from, read once when it starts. An agent's change to hooks in its checkout does nothing until a person merges it and restarts the loop. |
| SEC-002 | An extension never adds a hook by itself. `extensions.py add` may print the entry to add, and a person adds it. |
| SEC-003 | The event carries no issue text, so a hook that builds a command line from it can't be given one by whoever wrote the issue. |
| SEC-005 | A hook's command and output stay on this machine: the comment on a blocked issue names only the point. An edit a hook makes to the checkout after the round's commit is discarded, so the tests never pass on something that isn't pushed. |
| SEC-004 | `export.py` keeps SPEC-005's rules: `https`, or `http` to this machine only, and the token never logged. It refuses a redirect, so the token reaches only the host named. |

The README says plainly that a hook runs as you, outside the agent's limits,
with your files and sign-ins.

## Forbidden Shortcuts

- Loading hooks as Python modules inside the loop. A hook is a separate
  process, so one that crashes or hangs can't take the loop with it.
- A special case for metrics left in `loop.py`.
- Reading hooks from the issue's checkout.

## Constraints

- `scripts/loop.py` stays standard library only and under SPEC-001's 1,500 lines.
- `CoreIsolation`: `loop.py` opens no socket at all once metrics leave it.

## Open Questions

All answered by Pat, 2026-12-21, one at a time:

- [x] Q1. `during` runs beside the step. It isn't handed the step and doesn't
  decide whether it runs; a `pre` hook that may block does that.
- [x] Q2. The skeleton first, then Sanvio Factory takes the same format.
- [x] Q3. A hook may block, when its entry says `"on_fail": "block"`.
- [x] Q4. A hook can't add text to an agent's prompt in this version.
- [x] Q5. The `metrics` setting is replaced, with an error naming the new entries.

Added the same day, on Pat's instruction: hooks wrap every step of the flywheel,
`discover` included, and the whole loop. The runner moved to `scripts/hooks.py`,
so workflows can use the same one (Pat, SPEC-007 Q4).
