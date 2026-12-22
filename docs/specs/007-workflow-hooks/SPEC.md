---
id: SPEC-007
status: ready
created: 2026-12-21
updated: 2026-12-21
owner: Pat
---

# SPEC-007: Steps around every workflow call

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

Every workflow run goes through one entry point, `workflows.py invoke`, and
ends at one exit, `workflows.py finish`, whichever way it was started: from
chat, from the loop, on a schedule, or handed on by another workflow. Between
the two, the same steps run in the same order every time. The ones every
factory needs are built in: who asked, a request id, no duplicate run, the
workflow's own refusals, one run at a time, and one record per call. Anything
else a team wants around a workflow it adds as a hook, in SPEC-006's format,
at the request around the call or at any step inside it.

## Problem

A workflow run is the `run-workflow` skill's eight steps, followed by an agent,
plus a few pieces of `scripts/workflows.py`. What should happen around every
run is spread across them, and differs by how the run started:

- **The lock.** Only `due`, the scheduled path, takes a workflow's lock. A run
  from chat or the loop can overlap a scheduled run of the same workflow.
- **The record.** Recording the run is step 7, done by the agent. A run that
  stops early leaves no line, and `run_agent` can only notice afterwards that
  nothing was recorded.
- **A hand-off.** The next workflow is started by step 8 of the one before it.
  Nothing makes it pass the same checks a run started by a person does.
- **What a team adds.** A notice to whoever approves, a scan of the draft, a
  spend ceiling, a message in the team's chat: each would be written into the
  skill or into `workflows.py`, which updates replace.

SPEC-006 solves the last of these for the loop: commands a team names, run
before, during and after each step, declared in one place, with the loop's
own code unchanged. Workflows need the same, and they need the built-in steps
to sit in code rather than in a skill an agent follows.

## Goals

1. Every workflow call, from any of the four doors, passes the same built-in
   steps in the same order, and leaves exactly one record.
2. A team adds behaviour around a call, or at a step inside it, by naming a
   command in SPEC-006's format, without editing `workflows.py` or a skill.
3. A hand-off goes back through the request steps, so the next workflow is
   checked as if a person had started it, never on its caller's clearance.
4. With no hooks set, a workflow runs as it does today, plus the lock and the
   record on every door.

## Non-Goals

- Changing a step's input or result. As in SPEC-006, a hook sees an event and
  answers with its exit code; it never edits a draft, a gate's output or a
  verdict.
- Sending anything. A hook runs as the person who set it, and the factory still
  never sends: what a hook does is that person's, outside the agent's limits.
- A new way to approve. The approval lines, and a pull request for `--as loop`,
  stay where they are.
- Workflows in the skeleton's core. They stay in the `workflows` extension, and
  the core stays under SPEC-001's line budget.

## Affected Areas

```
Affected:
- the workflows extension's source, SanvioLabs/sanvio-factory, built here first:
  scripts/workflows.py (invoke, finish, the request and run steps, hook points),
  scripts/hooks.py (the one runner, shared with the loop once it takes SPEC-006),
  skills/run-workflow/SKILL.md (calls invoke first and finish last),
  scripts/workflow_runs.py (finish writes through it), tests
- this repo: scripts/hooks.py, SPEC-006's runner moved out of scripts/loop.py
  before #38 merges (Q4); docs for the workflow hook points
- a factory that has the workflows extension: the same files, by its update PR
```

## Terms

| Term | Means |
|---|---|
| **Door** | How a run was started: `chat`, `loop`, `schedule` (the modes `workflows.py` already knows) or a hand-off from another workflow |
| **Request** | One call to run one workflow, from `invoke` to `finish` |
| **Request id** | What makes two requests the same request (REQ-004) |
| **Run** | The work inside a request: draft, gate, review, approval lines |
| **Built-in step** | A step `workflows.py` always runs, in a fixed place, that no setting turns off |
| **Hook** | A command a team names, in SPEC-006's format, at a point in the table below |

## How it works

```
 chat (/run-workflow)    loop issue    schedule (due)    hand-off
        \                    |               |               /
         +------------> workflows.py invoke <name> --as <door> --------+
         |                                                             |
         |  REQUEST: before                                            |
         |   1 IDENTIFY  who or what asked: the person, the issue,     |
         |               the schedule's trigger, or the parent run     |
         |   2 ENVELOPE  run id, request id, workflow, door, parent    |
         |   3 DEDUPE    a request with this id open or done? stop     |
         |     pre:request hooks  (a spend ceiling, a scan, a notice)  |
         |                                                             |
         |  RUN                                                        |
         |   4 POLICY    the refusals `show` makes today               |
         |   5 LOCK      no other open run of this workflow            |
         |     pre:invoke hooks                                        |
         |       draft ---- gate ---- review ---- approval lines       |
         |       each with pre:, during: and post: hooks               |
         |     post:invoke hooks                                       |
         |                                                             |
         +------------> workflows.py finish <run id> ------------------+
         |   6 RECORD    one line in workflow-runs, whatever happened  |
         |   7 UNLOCK                                                  |
         |     post:request hooks  (tell the approver, post to chat)   |
         |   8 HAND ON   an approved run's next workflow calls invoke  |
         |               again, at step 1, with this run as parent     |
         |  on any error: one line naming the step, never input text,  |
         |  and the record still gets its line                         |
         +-------------------------------------------------------------+
```

`invoke` and `finish` are a pair because the run itself happens in an agent:
in the person's session for `chat` and `loop`, in `claude -p` started by `due`
for `schedule`. The script can't wrap a session the way a function wraps a
call, so it opens the request, hands back a run id, and closes it when the
skill calls `finish`. A request that is opened and never finished is closed by
the next `invoke` of that workflow once it is older than the run's timeout,
recorded as `abandoned`, so the record (Goal 1) holds even when an agent stops
partway.

**Where a hook can go.** SPEC-006's `pre`, `during` and `post`, at these
points:

| Point | `pre` | `during` | `post` |
|---|---|---|---|
| `request` | After the built-in request steps, before any run step | While the request is open | After the record, before a hand-off |
| `invoke` | After policy and the lock | While the run's steps run | The run's steps are done, approved or not |
| `draft` | Before the agent drafts | (none) | The draft is in `output` |
| `gate` | Before the gate | (none) | Its result is in, after the one round of fixes |
| `review` | Before the reviewer reads | (none) | Its findings are in |
| `approve` | Before the approval lines are shown | (none) | The lines are shown, or the pull request opened |
| `handoff` | Before the next workflow is called | (none) | (none) |

`during` hooks run only at `request` and `invoke`, and only where
`workflows.py` started the process: on a schedule, beside the `claude -p` that
`due` starts. That process drafts, gates and reviews inside itself, so no
`during` point exists at those steps (Pat, 2026-12-21). In chat and the loop
the agent does every step in the session, and `during` hooks don't run.

**What a hook gets.** One JSON object on stdin, SPEC-006's shape with the
workflow's keys, the same at every point, `null` where a value isn't known yet:

```json
{"v": 1, "at": "post:gate", "time": "2026-12-21T18:04:11", "workflow": "weekly-report",
 "door": "schedule", "run": "wr-20261221-1804-3f2a", "request": "weekly-report:schedule mon 08:00:2026-12-21T08:00",
 "parent": null, "caller": "schedule", "gate": "pass", "review": null, "outcome": null,
 "minutes": 3.1, "folder": "/home/me/factory/workflows/weekly-report"}
```

It holds no input, no draft, no approved copy, and nothing an agent wrote.
`folder` is the workflow's folder, so a hook that needs the draft reads it
from `output` there.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Ubiquitous | `workflows.py invoke <name> --as <door>` shall be the only way a run starts, from all four doors, and shall print the run's id and the manifest `show` prints today, or refuse. |
| REQ-002 | Ubiquitous | `workflows.py finish <run id>` shall close the request: write its record, release its lock, run its `post:request` hooks and, for an approved run with a next workflow, start the hand-off. |
| REQ-003 | Ubiquitous | `invoke` shall record who or what asked: the person for `chat`, the issue for `loop`, the trigger for `schedule`, the parent run for a hand-off. It adds no check on who may ask beyond what each door already has. |
| REQ-004 | Ubiquitous | Each request shall carry a request id: for `loop`, the repo, issue and round; for `schedule`, the workflow, trigger and the time it fired; for a hand-off, the parent run and the next workflow; for `chat`, a new id each call. |
| REQ-005 | Unwanted | If a request with the same id is open or finished, then `invoke` shall refuse it, naming the run that has it. |
| REQ-006 | Unwanted | If another run of the same workflow is open and younger than the run's timeout, then `invoke` shall refuse, from every door. An older one is closed first, recorded as `abandoned`. |
| REQ-007 | Ubiquitous | Every request that reaches `invoke` shall leave exactly one record line, through `workflow_runs.py`, with its outcome: `refused`, `failed`, `abandoned`, `stopped at gate`, or the approval state the record carries today. |
| REQ-008 | Event-Driven | When a run reaches a point in the table, `workflows.py` shall run that point's hooks as SPEC-006 runs the loop's: one at a time, in the list's order, from the factory's root, the event on stdin, with SPEC-006's timeout and `on_fail`. |
| REQ-009 | Unwanted | If a hook entry names a point outside the table, or a `during` hook anywhere but `request` and `invoke`, then `invoke` shall refuse to start any run and name the entry. |
| REQ-010 | Ubiquitous | `on_fail: block` shall be allowed on `pre:request`, `pre:invoke`, `pre:draft`, `pre:approve`, `pre:handoff` and `post:gate`. A block stops the request there and records it as refused at that point. |
| REQ-011 | Ubiquitous | A hand-off shall call `invoke` for the next workflow with the parent's run id, so it passes steps 1 to 5 itself, at the door Sanvio Factory's SPEC-017 REQ-010 picks from the receiver's own `runs` (Q2). |
| REQ-012 | Ubiquitous | The event shall hold the keys in *What a hook gets* at every point, and never an input's text, a draft's, an approved copy's, or anything an agent wrote. |
| REQ-013 | Unwanted | If a step fails with an error, then `workflows.py` shall print one line naming the step and the run, with no input text, exit non-zero, and still write the record. |
| REQ-014 | Ubiquitous | `run-workflow` shall call `invoke` as its first step and `finish` as its last, on every path, including a stop at the gate. |
| REQ-016 | Ubiquitous | A workflow's `workflow.json` may hold `hooks` in the same format. They run after the factory's at the same point, and may add entries but never remove one or change a factory entry's `on_fail` (Q1). |
| REQ-017 | Ubiquitous | The hook runner shall be one module, `scripts/hooks.py`, that `scripts/loop.py` and `scripts/workflows.py` both import (Q4). |
| REQ-015 | Ubiquitous | With no hooks set, the only changes from today shall be the lock on every door, the record on every path, and the refusal of a duplicate request. |

## Acceptance Criteria

| ID | Requirements | Criterion | Check |
|---|---|---|---|
| AC-001 | REQ-001, REQ-002, REQ-014 | `invoke` then `finish` from each door gives one open request, then one record and no lock | `tests/test_workflows.py` |
| AC-002 | REQ-004, REQ-005 | The same `loop` issue and round, or the same fired trigger, asked twice, is refused the second time, naming the first run | `tests/test_workflows.py` |
| AC-003 | REQ-006 | A `chat` run while a `schedule` run of the same workflow is open is refused; one past the timeout is recorded `abandoned` and the new one starts | `tests/test_workflows.py` |
| AC-004 | REQ-007, REQ-013 | A refused, a failed, an abandoned and a gate-stopped request each leave exactly one record line with that outcome | `tests/test_workflows.py` |
| AC-005 | REQ-008, REQ-012 | A stand-in hook at every point records what it got: the right points, in order, every key, no input or draft text | `tests/test_workflows.py` |
| AC-006 | REQ-009, REQ-010 | A malformed entry, a `during` hook on a session step, and `block` where it isn't allowed each stop `invoke`, naming the entry; a blocking `pre:draft` hook leaves a refused record and no draft | `tests/test_workflows.py` |
| AC-007 | REQ-011 | An approved run with a next workflow starts it through `invoke` with the parent set, at the door its own `runs` gives, and the receiver's own refusals apply | `tests/test_workflows.py` |
| AC-008 | REQ-015 | The workflows suite passes with no hooks, changed only where a test assumed a second run could overlap or a stopped run left no record | `tests/test_workflows.py` |
| AC-010 | REQ-016 | A workflow's own hook runs after the factory's at the same point; one that names a factory entry to drop, or sets a factory entry's `on_fail`, is refused | `tests/test_workflows.py` |
| AC-011 | REQ-017 | The loop's and the workflows' hook tests both run through `scripts/hooks.py`, and neither file has a runner of its own | `tests/test_hooks.py` |
| AC-009 | all | In the skeleton sandbox, one workflow run from chat, one on a schedule and one handed on, with a `post:request` hook writing to a file, each leave one record and one hook line | the sandbox |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | Hooks come from the factory root's `loop.json` and the workflow's own `workflow.json` in the factory's clone, never from a workflow's inputs, a draft, an issue or a loop checkout. A workflow's hooks change only as its manifest does, through a reviewed pull request. |
| SEC-002 | An extension never adds a hook by itself, as SPEC-006 SEC-002 says. |
| SEC-003 | The event carries no input or draft text, so whoever wrote an input can't put words on a hook's command line. |
| SEC-004 | A hand-off never inherits its parent's clearance: the next workflow's own `runs` and `restricted_data` decide, at its own `invoke`. |
| SEC-005 | A refusal or a block names the point and the run, never the hook's command or its output, wherever it's shown: a chat reply, an issue comment, a cron log. |

The docs say plainly, as SPEC-006's do, that a hook runs as you, outside the
agent's limits, with your files and sign-ins.

## Forbidden Shortcuts

- Leaving the lock or the record as a step the skill asks the agent to do. Both
  are in `invoke` and `finish`.
- A second hook runner beside SPEC-006's. There is one, `scripts/hooks.py`.
- Passing an input's text to a hook "for convenience".

## Constraints

- `workflows.py` stays standard library only.
- The skeleton's `scripts/loop.py` stays under SPEC-001's 1,500 lines.

## Dependencies

- SPEC-006 (pull request #38): the hook format, the runner and its rules. Its
  runner moves to `scripts/hooks.py` before it merges (Q4).
- SPEC-003: the `workflows` extension this changes.

## Open Questions

All answered by Pat, 2026-12-21:

- [x] Q1. Workflow hooks are declared in both places: the `hooks` list in
  `loop.json`, as SPEC-006, and a workflow's own `workflow.json`, which adds
  entries and never removes one (REQ-016).
- [x] Q2. A hand-off comes in by the door the receiving workflow's own `runs`
  gives, as Sanvio Factory's SPEC-017 REQ-010 and REQ-014 already say, and
  goes through `invoke` with the parent's run id, so it gets every check of
  its own. Pat first ruled "the parent's door" (2026-12-21), then, shown the
  conflict with SPEC-017, kept SPEC-017's rule the same day.
- [x] Q6. `during` hooks run only at `request` and `invoke`, on a schedule
  (Pat, 2026-12-21, after planning found the run steps can't be seen inside
  the scheduled agent).
- [x] Q3. A chat run that never calls `finish` is closed as `abandoned` by the
  next `invoke` of that workflow once past the timeout. A Claude Code Stop
  hook can come later, once that's been tried.
- [x] Q4. One runner, `scripts/hooks.py`, moved out of SPEC-006's `loop.py`
  before #38 merges, imported by `loop.py` and `workflows.py` (REQ-017).
- [x] Q5. Built first in Sanvio Factory's `scripts/workflows.py`, the
  extension's source, so both factories get it.
