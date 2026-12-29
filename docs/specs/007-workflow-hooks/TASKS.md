---
spec: SPEC-007
status: ready
created: 2026-12-21
updated: 2026-12-26
---

# Tasks: SPEC-007

Execution state for this spec, as amended for Q7. A fresh session resumes from
the checkboxes and the traceability table. Test first in every task.

## Phase 1: The gateway (this repo, by hand)

- [x] T001 `scripts/gateway.py` `invoke`, `finish` and their commands: envelope, request ids, dedupe, one open run per job, `abandoned`, the call log in `.loop/calls/`, pruning and `SANVIO_HOLD`, errors that name the step
  - Requirements: REQ-001 to REQ-007, REQ-013, REQ-014; AC-001 to AC-004, AC-008
  - Depends on: None
  - Verification: `python3 -m unittest tests.test_gateway`
  - Evidence: 2026-12-21, `tests.test_gateway`: 25 tests, seen failing first (no module), pass; the whole suite, 216 tests, passes. `CORE`, `scripts/README.md`, README (*The gateway*) and the changelog are done here too, ahead of T004
- [x] T002 Hook points: `request`, `invoke`, the caller's steps through `at`, `handoff`; `for` entries; a job's own hooks; `block` where allowed; the event
  - Requirements: REQ-008 to REQ-010, REQ-012, REQ-016, REQ-017; AC-005, AC-006
  - Depends on: T001
  - Verification: `python3 -m unittest tests.test_gateway`
  - Evidence: 2026-12-21, `tests.test_gateway`: 11 hook tests, seen failing first (no `at`, `during` or `for`), pass; 36 in all. A hand-off's `pre:handoff` runs in the next job's own `invoke`, the call with a parent. Bandit clean; gateway.py 477 lines
- [x] T003 `loop.py` checks and runs only entries without `for`
  - Requirements: REQ-015, REQ-018; AC-007
  - Depends on: T002
  - Verification: `python3 -m unittest tests.test_loop`
  - Evidence: 2026-12-21, `tests.test_loop`: 3 tests, seen failing first (a `for` entry stopped the loop), pass; whole suite passes. As the other skeleton session advised, the loop filters before checking and names entries by their place in `loop.json`; `hooks.py` is unchanged, so Sanvio Factory's pinned copy holds
- [x] T004 `gateway.py` and its test in `extensions.py`'s `CORE`; README (*Hooks*, *Gateway*); `scripts/README.md` row; changelog; the whole suite
  - Requirements: REQ-001, REQ-015
  - Depends on: T003
  - Verification: `python3 -m unittest discover -s tests`
  - Evidence: 2026-12-21, done across #44 and #45: `gateway.py` and `test_gateway.py` in `CORE`, the `scripts/README.md` row, README (*The gateway* and its hooks paragraph), two changelog entries. The whole suite passes in #45's CI on Linux, macOS and Windows

## Phase 2: The first caller (Sanvio Factory, on its loop)

- [x] T005 A hash-pinned copy of `scripts/gateway.py` and its tests, as #1117 did for `hooks.py`
  - Requirements: REQ-017
  - Depends on: T004 released to `main`, Sanvio Factory #1119 merged
  - Verification: `python3 -m unittest tests.test_gateway`
  - Evidence: 2026-12-25, Sanvio Factory #1132, merged to its `staging`. The copy is byte for byte the file at `95af83f`, which `main` still has, and its tests differ only by the hash test. `staging` here has a newer `gateway.py` (#130), so the copy and its hash are updated after the next release
- [x] T006 `workflows.py invoke`/`at`/`finish` call the gateway with `refusal()` as policy and `draft`, `gate`, `review`, `approve` as steps; `workflow_runs.py record --run`; refusal without the gateway
  - Requirements: REQ-002, REQ-007, REQ-020; AC-009
  - Depends on: T005
  - Verification: `python3 -m unittest tests.test_workflows_script tests.test_workflow_runs`
  - Evidence: 2026-12-26, Sanvio Factory #1145, merged to its `staging` (`163f6cf`). Its CI passes on Linux and Windows. A run whose approval takes over 30 minutes is closed as abandoned once another run of the workflow starts, and `record --run` still takes it; T007's ticket (#1130) has the skill do that
- [x] T007 `run-workflow` calls the gateway first and last; `due` opens the request and passes its run id to the agent; `run_agent` judges by that run's line; a hand-off goes through `invoke`
  - Requirements: REQ-011, REQ-019; AC-009
  - Depends on: T006
  - Verification: `python3 -m unittest tests.test_workflows_script tests.test_workflow_runs`
  - Evidence: 2026-12-26, Sanvio Factory #1149, merged to its `staging` (`602e3f5`). Its CI passes on Linux and Windows. When the only reason `due` is refused is another open run, it prints `waiting` and tries the firing again (Pat, 2026-12-26)

## Phase 3: Proof

- [x] T008 In the skeleton sandbox with the workflows extension added: a chat run, a scheduled run and a hand-off, with a `post:request` hook, each leave one call-log line and one hook line
  - Requirements: AC-010
  - Depends on: T007
  - Verification: the sandbox; evidence recorded here
  - Evidence: 2026-12-26, in the skeleton sandbox on its branch `proof/spec-007`: this repo's `staging` at `9f131e9`, then `./factory add workflows --ref staging` (Sanvio Factory `602e3f5`), all with real Claude sessions on the example workflows. Each run left one call-log line and one `post:request` line with the same run id: chat, `supplier-terms-20261226T102049968228`; hand-off, `supplier-setup-20261226T102248739915`, its parent the first; schedule, `supplier-setup-20261226T102417783198`. All three finished `done` with the gate passed. A second `due` started nothing
- [x] T009 In a linked checkout, the hooks are the main folder's: `gateway.py` here, then Sanvio Factory's copy, whose `workflows.py` reads a workflow's own hooks there too
  - Requirements: SEC-001, Q11
  - Depends on: T007
  - Verification: `python3 -m unittest tests.test_gateway`; Sanvio Factory's `tests.test_workflows_script`
  - Evidence: 2026-12-27, #144, merged to `staging` (`d5fd4e2`), and Sanvio Factory #1153, merged to its `staging` (`405f697`), whose `gateway.py` is byte for byte the file at `d5fd4e2`. CI passes on both, on Linux and Windows. In a real linked checkout the main folder's hook ran and the branch's own didn't (2026-12-26)
- [x] T010 The pull request `./factory add` or `update` opens lists every hook in the files it writes
  - Requirements: SEC-002
  - Depends on: T007
  - Verification: `python3 -m unittest tests.test_extensions`
  - Evidence: 2026-12-27, #163, with a test that failed first

## Requirement Traceability

| ID | Task | Status |
|---|---|---|
| REQ-001 | T001, T004 | PASS (`scripts/gateway.py`) |
| REQ-002 | T001, T006 | PASS (`scripts/gateway.py`; `scripts/workflows.py`, Sanvio Factory #1145) |
| REQ-003 | T001 | PASS (`scripts/gateway.py`) |
| REQ-004 | T001 | PASS (`scripts/gateway.py`) |
| REQ-005 | T001 | PASS (`scripts/gateway.py`) |
| REQ-006 | T001 | PASS (`scripts/gateway.py`) |
| REQ-007 | T001, T006 | PASS (`scripts/gateway.py`; `scripts/workflow_runs.py`, Sanvio Factory #1145) |
| REQ-008 | T002 | PASS (`scripts/gateway.py`) |
| REQ-009 | T002 | PASS (`scripts/gateway.py`) |
| REQ-010 | T002 | PASS (`scripts/gateway.py`) |
| REQ-011 | T007 | PASS (Sanvio Factory #1149) |
| REQ-012 | T002 | PASS (`scripts/gateway.py`) |
| REQ-013 | T001 | PASS (`scripts/gateway.py`) |
| REQ-014 | T001 | PASS (`scripts/gateway.py`) |
| REQ-015 | T003, T004 | PASS (`scripts/loop.py`) |
| REQ-016 | T002 | PASS (`scripts/gateway.py`) |
| REQ-017 | T002, T005 | PASS (`scripts/hooks.py`, Sanvio Factory #1119 and #1132) |
| REQ-018 | T003 | PASS (`scripts/loop.py`) |
| REQ-019 | T007 | PASS (Sanvio Factory #1149) |
| REQ-020 | T006 | PASS (`scripts/workflows.py`, Sanvio Factory #1145) |
| AC-001 to AC-006, AC-008 | T001, T002 | PASS (`tests/test_gateway.py`) |
| AC-007 | T003 | PASS (`tests/test_loop.py`) |
| AC-009 | T006, T007 | PASS (Sanvio Factory #1145 and #1149) |
| AC-010 | T008 | PASS (the sandbox) |
| SEC-001 | T002, T009 | PASS (`scripts/gateway.py`; `scripts/workflows.py`, Sanvio Factory #1153) |
| SEC-002 | T010 | PASS (`scripts/extensions.py`) |
| SEC-003 | T002, T007 | PASS (the review) |
| SEC-004 | T007 | PASS (the review) |
| SEC-005 | T002, T009 | PASS (`scripts/gateway.py`), but see below |

## Verification Evidence

Each task's own evidence is above. SEC-001 to SEC-005 were checked by an independent
security review on 2026-12-26, in two rounds. The first found SEC-001, SEC-002 and SEC-005 not met. The second, after
the fixes, found SEC-001, SEC-003, SEC-004 and SEC-005 met. SEC-002's fix (T010) came after it and has its own test.

What the review left, none of it needed by a criterion above:

- A hook's block names its point and run. A refusal by the gateway's own checks (policy, dedupe, a bad `hooks` list)
  prints the reason alone. Its call-log line has the run and the step.
- Sanvio Factory's `workflows.py` makes two refusals before it reaches the gateway, so they leave no call-log line:
  the main folder's copy of a workflow can't be read, or the gateway is too old for a linked checkout.
- One narrow case of SEC-001 needs an agent that can already change the checkout's own scripts. It's accepted.
- A half-written last line in the call log stopped a job until a person mended it. Fixed on 2026-12-27 (#145).
