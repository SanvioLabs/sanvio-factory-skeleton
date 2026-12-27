---
id: SPEC-007
status: in-progress
created: 2026-12-21
updated: 2026-12-25
owner: Pat
---

# SPEC-007: A gateway around every call, in the core

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

**Amended 2026-12-21 (Pat, Q7):** the steps around a call live in the
skeleton's core as a generic gateway, `scripts/gateway.py`, rather than in
Sanvio Factory's `workflows.py`. The workflows extension is the first caller.
This replaces the version merged in #39 and planned in #40 and #42.

## Summary

The core gains `scripts/gateway.py`: one entry, `invoke`, and one exit,
`finish`, for any named job a caller runs, whether it was started from chat,
the loop, a schedule or by another job. Between the two, the same steps run in
the same order every time:
- who asked;
- a request id;
- no duplicate run;
- the caller's own refusals;
- one run of a job at a time;
- one record per call.

Anything else a team wants around a call, it adds as a hook, in SPEC-006's
format. Hooks go at the request, around the run, and at each step the caller
names. The workflows extension is the first caller, and its workflows are the
jobs.

## Problem

A workflow run is the `run-workflow` skill's eight steps plus a few pieces of
`workflows.py`, all in the workflows extension. What should happen around
every run is spread across them, and differs by how the run started:

- **The lock.** Only the scheduled path takes a workflow's lock. A run from
  chat or the loop can overlap a scheduled run of the same workflow.
- **The record.** Recording the run is a step the agent does, so a run that
  stops early leaves no line.
- **A hand-off.** Nothing makes the next workflow pass the same checks a run
  started by a person does.
- **What a team adds.** A notice to whoever approves, a scan, a spend ceiling:
  each would be written into the skill or `workflows.py`, which updates
  replace.
- **Where it lives.** Built inside the extension, it would reach a skeleton
  only through an extension whose source carries no licence today, and the
  next caller (a job that isn't a workflow) would build it again.

SPEC-006 put hooks around the loop's steps. A call needs the same, plus the
built-in steps, in code rather than in a skill an agent follows.

## Goals

1. Every call through the gateway, from any of the four doors, passes the
   same built-in steps in the same order, and leaves exactly one record.
2. A team adds behaviour around a call, or at a step inside it, by naming a
   command in SPEC-006's format, without editing the gateway, the caller or a
   skill.
3. A hand-off goes back through the gateway from the top, so the next job is
   checked as if a person had started it, never on its caller's clearance.
4. The gateway knows nothing about workflows. A caller tells it the job, the
   door, its refusals and its step names.
5. With no hooks set and no caller using it, the core behaves as it does
   today.

## Non-Goals

- Changing a step's input or result. A hook sees an event and answers with
  its exit code.
- Sending anything. A hook runs as the person who set it; the factory still
  never sends.
- A new way to approve. Approval stays the caller's.
- Workflows in the core. They stay in the `workflows` extension; only the
  gateway is core.
- The loop calling the gateway for its own issues. The loop keeps SPEC-006's
  hooks; whether it goes through the gateway is later work.

## Affected Areas

```
Affected:
- this repo (core): scripts/gateway.py and tests/test_gateway.py (new);
  scripts/loop.py checks only its own hook entries; scripts/extensions.py
  lists the gateway as core; README (Hooks, and a Gateway section)
- Sanvio Factory, the workflows extension's source: a hash-pinned copy of
  scripts/gateway.py, as #1117 copies hooks.py; scripts/workflows.py,
  scripts/workflow_runs.py and skills/run-workflow call it
- a factory with the workflows extension: the same, by its update PR
```

## Terms

| Term | Means |
|---|---|
| **Caller** | The code that runs a job through the gateway: the workflows extension first |
| **Job** | What a caller runs by name: a workflow, for the workflows extension |
| **Door** | How a call was started: `chat`, `loop`, `schedule`, or a hand-off from another job |
| **Request** | One call, from `invoke` to `finish` |
| **Request id** | What makes two requests the same request (REQ-004) |
| **Call log** | The gateway's own record: one line per request, in `.loop/calls/<job>.jsonl` |
| **Built-in step** | A step the gateway always runs, in a fixed place, that no setting turns off |
| **Hook** | A command a team names, in SPEC-006's format, at a point in the table below |

## How it works

```
 chat           loop issue        schedule          hand-off
   \                |                 |                 /
    +--> caller (e.g. workflows.py) --+--> gateway.invoke(job, door, ...)
                                              |
  REQUEST, before                             |
   1 IDENTIFY  who or what asked              |
   2 ENVELOPE  run id, request id, job, door, parent
   3 DEDUPE    this request id open or done? refuse
     pre:request hooks
  RUN
   4 POLICY    the caller's refusals (for a workflow: retired,
               mode not in runs, restricted data on a schedule)
   5 LOCK      no other open run of this job, else refuse;
               one past the timeout is closed as abandoned
     pre:invoke hooks
       the caller's steps, each with pre: and post: hooks
       (for a workflow: draft, gate, review, approve)
     post:invoke hooks
                                              |
    +--> caller --> gateway.finish(run, outcome, ...)
   6 RECORD    one call-log line, whatever happened; then
               the caller's own record (workflow_runs.py)
   7 UNLOCK
     post:request hooks
   8 HAND ON   the caller calls invoke again for the next
               job, from step 1, with this run as parent
  on any error: one line naming the step and the run, never
  input text, and the call log still gets its line
```

The gateway is a module the caller imports and a command a skill runs:
`python3 scripts/gateway.py invoke`, `at` and `finish`. `invoke` and `finish`
are a pair because the run itself often happens in an agent: in the person's
session for `chat` and `loop`, in `claude -p` for `schedule`. A request opened
and never finished is closed by the next `invoke` of that job once it is
older than its timeout, recorded as `abandoned`.

**Where a hook can go.** SPEC-006's `pre`, `during` and `post`:

| Point | `pre` | `during` | `post` |
|---|---|---|---|
| `request` | After the built-in request steps | While the request is open, where the gateway started the process | After the record, before a hand-off |
| `invoke` | After policy and the lock | While the run's steps run, where the gateway started the process | The run's steps are done |
| a caller's step | Before it | (none) | After it |
| `handoff` | Before the next job is called | (none) | (none) |

A caller names its steps when it calls the gateway; the workflows extension's
are `draft`, `gate`, `review` and `approve`. `during` hooks run only at
`request` and `invoke`, and only where the gateway started the process that
does the work: on a schedule, beside the `claude -p` the caller's scheduler
starts (Q6).

**Which hooks.** The `hooks` list in `loop.json`, SPEC-006's, holds the
gateway's entries too, each marked with `"for"`: the caller's name, such as
`"workflows"`, or one job, `"workflows/weekly-report"`. The loop checks and
runs only entries without `for`; the gateway only those with it (Q8). A job's
own manifest may add entries, after the factory's at the same point, and never
removes one (Q1).

**What a hook gets.** One JSON object on stdin, SPEC-006's shape with the
call's keys, the same at every point, `null` where a value isn't known yet:

```json
{"v": 1, "at": "post:gate", "time": "2026-12-21T18:04:11", "caller": "workflows",
 "job": "weekly-report", "door": "schedule", "run": "weekly-report-20261221T180411",
 "request": "weekly-report:schedule mon 08:00:2026-12-21T08:00", "parent": null,
 "outcome": null, "minutes": 3.1, "fields": {"gate": "pass"},
 "folder": "/home/me/factory/workflows/weekly-report"}
```

`fields` are what the caller chooses to add, never text: for a workflow, the
gate's result and the reviewer's verdict. It holds no input, no draft, no
approved copy and nothing an agent wrote.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Ubiquitous | `scripts/gateway.py` shall be core: standard library only, Python 3.9 or newer, listed in `extensions.py`'s core files, with no reference to workflows or any other caller. |
| REQ-002 | Ubiquitous | `invoke(caller, job, door, request=None, parent=None, policy=None, steps=(), job_hooks=())` and `gateway.py invoke` shall open a request and return its run id, or refuse. `finish(run, outcome, fields=None)` and `gateway.py finish` shall close it. |
| REQ-003 | Ubiquitous | `invoke` shall record who or what asked: the OS user for `chat`, the request id for `loop` and `schedule`, the parent run for a hand-off. It adds no check on who may ask beyond what each door already has. |
| REQ-004 | Ubiquitous | Each request shall carry a request id: given by the caller for `loop` (the repo, issue and round), `schedule` (the job, trigger and time it fired) and a hand-off (the parent run and the next job), and new for each `chat` call. `loop` and `schedule` without one are refused. |
| REQ-005 | Unwanted | If a request with the same id is open or finished, then `invoke` shall refuse it, naming the run that has it. A refused id is not finished, so a retry can run. |
| REQ-006 | Unwanted | If another run of the same job is open and younger than its timeout, then `invoke` shall refuse, from every door. An older one is closed first, recorded as `abandoned`. This holds within one checkout: the call log and the lock are kept in it, so a loop run, which works in a checkout of its own, can overlap a run in the main one (Q10). |
| REQ-007 | Ubiquitous | Every request that reaches `invoke` with a readable job shall leave exactly one call-log line, with its outcome: `refused`, `failed`, `abandoned`, or `done`. A caller's own record, such as `workflow_runs.py`'s, is written by the caller in `finish`, after the call-log line. |
| REQ-008 | Event-Driven | When a call reaches a point in the table, the gateway shall run that point's hooks through `scripts/hooks.py` (SPEC-006): one at a time, in order, from the factory's root, the event on stdin, with SPEC-006's timeout and `on_fail`. |
| REQ-009 | Unwanted | If a gateway entry names a point outside the table and the caller's steps, or a `during` hook anywhere but `request` and `invoke`, then `invoke` shall refuse and name the entry. |
| REQ-010 | Ubiquitous | `on_fail: block` shall be allowed on `pre:request`, `pre:invoke`, `pre:` of a caller's step, and `pre:handoff`. A block stops the request there and records it `refused` at that point. |
| REQ-011 | Ubiquitous | A hand-off shall call `invoke` for the next job with the parent's run id, so it passes steps 1 to 5 itself. Which door it comes in by is the caller's rule (for workflows, the receiver's own `runs`, as Sanvio Factory's SPEC-017 says: Q2). |
| REQ-012 | Ubiquitous | The event shall hold the keys in *What a hook gets* at every point, and never an input's text, a draft's, or anything an agent wrote. |
| REQ-013 | Unwanted | If a step fails with an error, then the gateway shall print one line naming the step and the run, with no input text, exit non-zero, and still write the call-log line. |
| REQ-014 | Ubiquitous | The open requests and the call log shall live in `.loop/calls/`, which git ignores, each job's file written under its own lock that is held only for the read and write. Finished request ids and call-log lines older than `SANVIO_KEEP_DAYS` (90 by default) are pruned, and nothing is pruned while `SANVIO_HOLD` is on (Q9). |
| REQ-015 | Ubiquitous | With no caller using it and no `for` entries in `hooks`, the core shall start no process and write no file it doesn't today, and the loop's tests pass unchanged. |
| REQ-016 | Ubiquitous | A job's own hooks, passed by its caller, run after the factory's at the same point, and may add entries but never remove one or change a factory entry's `on_fail` (Q1). |
| REQ-017 | Ubiquitous | The hook runner is `scripts/hooks.py`, the one SPEC-006 made, and the gateway imports it (Q4). |
| REQ-018 | Ubiquitous | `scripts/loop.py` shall check and run only `hooks` entries without `for`, and the gateway only entries whose `for` names its caller or one of that caller's jobs (Q8). |
| REQ-019 | Ubiquitous | The workflows extension shall call the gateway for every run from all four doors: `run-workflow` first and last, `due` around the agent it starts (passing its run id on, so the agent doesn't open a second request), and a hand-off through `invoke`. |
| REQ-020 | Unwanted | If the workflows extension finds no `scripts/gateway.py` beside it, then it shall refuse to run, saying the core needs updating. |

## Acceptance Criteria

| ID | Requirements | Criterion | Check |
|---|---|---|---|
| AC-001 | REQ-001, REQ-002 | `invoke` then `finish` from each door gives one open request, then one call-log line and no open request | `tests/test_gateway.py` |
| AC-002 | REQ-004, REQ-005 | The same request id twice is refused the second time, naming the first run; a refused id can be retried | `tests/test_gateway.py` |
| AC-003 | REQ-006 | A `chat` call while a `schedule` call of the same job is open is refused; one past the timeout is recorded `abandoned` and the new one starts | `tests/test_gateway.py` |
| AC-004 | REQ-007, REQ-013 | A refused, a failed, an abandoned and a done request each leave exactly one call-log line with that outcome | `tests/test_gateway.py` |
| AC-005 | REQ-008, REQ-012 | A stand-in hook at every point, a caller's steps included, records what it got: the right points, in order, every key, no input text | `tests/test_gateway.py` |
| AC-006 | REQ-009, REQ-010, REQ-016 | A malformed entry, a `during` hook on a step, `block` where it isn't allowed, and a job entry that removes or re-sets a factory one each stop `invoke`, naming the entry | `tests/test_gateway.py` |
| AC-007 | REQ-015, REQ-018 | The loop's suite passes unchanged; a `for` entry doesn't stop the loop starting and never runs in it | `tests/test_loop.py` |
| AC-008 | REQ-014 | The call log and open requests are under `.loop/calls/`, pruned by age, kept under `SANVIO_HOLD` | `tests/test_gateway.py` |
| AC-009 | REQ-011, REQ-019, REQ-020 | In Sanvio Factory, each door goes through the gateway, a hand-off starts the next workflow through `invoke` with the parent set, and a factory without the gateway refuses with the fix | Sanvio Factory's `tests/test_workflows_script.py`, `tests/test_workflow_runs.py` |
| AC-010 | all | In the skeleton sandbox, with the workflows extension added: a chat run, a scheduled run and a hand-off, with a `post:request` hook writing to a file, each leave one call-log line and one hook line | the sandbox |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | Hooks come from the factory root's `loop.json` and the job's own manifest in the factory's clone, never from an input, a draft, an issue or a loop checkout. A job's hooks change only as its manifest does, through a reviewed pull request. |
| SEC-002 | An extension never adds a hook by itself, as SPEC-006 SEC-002 says. |
| SEC-003 | The event carries no input or draft text, so whoever wrote an input can't put words on a hook's command line. |
| SEC-004 | A hand-off never inherits its parent's clearance: the next job's own refusals decide, at its own `invoke`. |
| SEC-005 | A refusal or a block names the point and the run, never the hook's command or its output, wherever it's shown. |

The README says plainly, as SPEC-006's does, that a hook runs as you, outside
the agent's limits, with your files and sign-ins.

## Forbidden Shortcuts

- Leaving the lock or the record as a step a skill asks an agent to do.
- A second hook runner beside `scripts/hooks.py`.
- Anything about workflows in `scripts/gateway.py`.
- Passing an input's text to a hook.

## Constraints

- `scripts/gateway.py` stays standard library only, Python 3.9 or newer.
- `scripts/loop.py` stays under SPEC-001's 1,500 lines.

## Dependencies

- SPEC-006 (#38): the hook format and `scripts/hooks.py`.
- SPEC-003: the `workflows` extension, the first caller.
- Sanvio Factory #1117: its copy of `scripts/hooks.py`, which the gateway's copy there needs.

## Open Questions

Answered by Pat, 2026-12-21:

- [x] Q1. Hooks are declared in both places: the factory's `hooks` list in
  `loop.json`, and a job's own manifest, which adds entries and never removes
  one (REQ-016).
- [x] Q2. A hand-off comes in by the door the caller's rule gives; for
  workflows, the receiving workflow's own `runs`, as Sanvio Factory's SPEC-017
  REQ-010 and REQ-014 say. It goes through `invoke` with the parent's run id.
  Pat first ruled "the parent's door", then, shown the conflict with SPEC-017,
  kept SPEC-017's rule the same day.
- [x] Q3. A call that never reaches `finish` is closed as `abandoned` by the
  next `invoke` of that job once past the timeout. A Claude Code Stop hook can
  come later.
- [x] Q4. One runner, `scripts/hooks.py` (REQ-017).
- [x] Q5. Superseded by Q7: it was "built first in Sanvio Factory's
  `workflows.py`".
- [x] Q6. `during` hooks run only at `request` and `invoke`, on a schedule.
- [x] Q7. The steps around a call are a generic gateway in the skeleton's core,
  `scripts/gateway.py`; the workflows extension calls it (Pat, 2026-12-21).

- [x] Q8. The gateway's hooks sit in the same `hooks` list in `loop.json`,
  each marked with `"for"`; the loop ignores them (REQ-018).
- [x] Q9. The call log and open requests live in `.loop/calls/` (REQ-014).
- [x] Q10. A loop run may overlap another run of the same job (Pat,
  2026-12-25). Each drafts in its own checkout, so neither can overwrite the
  other, and a person approves each draft. The loop saves a run's record and
  call-log line to the main checkout before it removes its own: Sanvio Factory
  #1142.
- [x] Q11. In a checkout linked to another folder, as the loop's are, hooks come
  from the main folder's `loop.json` and the job's manifest there, and run from
  there (Pat, 2026-12-26; SEC-001).
