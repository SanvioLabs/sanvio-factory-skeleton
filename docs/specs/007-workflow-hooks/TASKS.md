---
spec: SPEC-007
status: draft
created: 2026-12-21
updated: 2026-12-21
---

# Tasks: SPEC-007

Execution state for this spec. A fresh session resumes from the checkboxes and
the traceability table. Each task: the spec IDs it serves, what it depends on,
and the command that proves it. Test first in every task. Every task is in
`SanvioLabs/sanvio-factory` unless it says otherwise; commands run from its root.

## Phase 1: The runner in the factory

- [ ] T001 Copy `scripts/hooks.py` and its tests (without `OneRunner`, which checks the skeleton's own loop) from the skeleton at `b2d46ad`, after #41 marked the runner's two `shell=True` calls for Bandit; a test checks the copy's SHA-256
  - Requirements: REQ-017, AC-011
  - Depends on: skeleton #38 and #41 merged
  - Issue: SanvioLabs/sanvio-factory#1117, the two files placed by hand on its branch because the build agent can't fetch from GitHub
  - Verification: `python3 -m unittest tests.test_hooks`

## Phase 2: Invoke and finish, no hooks

- [ ] T002 `workflows.py invoke <name> --as <door> [--request <id>] [--parent <run>]`: the policy step as `show`, a run id, the caller and request id in the envelope, the request opened in `local-data/workflow-requests/<name>.json` under the workflow's lock
  - Requirements: REQ-001, REQ-003, REQ-004, AC-001
  - Depends on: T001
  - Issue: SanvioLabs/sanvio-factory#1118 builds T002 to T006 together
  - Verification: `python3 -m unittest tests.test_workflows_script -k invoke`
- [ ] T003 Dedupe: an open or finished request with the same id is refused, naming its run
  - Requirements: REQ-005, AC-002
  - Depends on: T002
  - Verification: `python3 -m unittest tests.test_workflows_script -k duplicate`
- [ ] T004 One open run per workflow from every door; one older than `RUN_TIMEOUT` is recorded `abandoned` and the new one starts
  - Requirements: REQ-006, AC-003
  - Depends on: T002
  - Verification: `python3 -m unittest tests.test_workflows_script -k abandoned`
- [ ] T005 `workflows.py finish <run> --gate ... --approved ...` writes the record through `workflow_runs.py` with `--run`; outcomes `refused`, `failed`, `abandoned`; exactly one line per request
  - Requirements: REQ-002, REQ-007, AC-001, AC-004
  - Depends on: T003, T004
  - Verification: `python3 -m unittest tests.test_workflow_runs -k finish`
- [ ] T006 An error in any step prints one line naming the step and the run, no input text, exits 1, and still records
  - Requirements: REQ-013, AC-004
  - Depends on: T005
  - Verification: `python3 -m unittest tests.test_workflows_script -k error`

## Phase 3: Hook points

- [ ] T007 Read `hooks` from the root `loop.json` and the workflow's `workflow.json`; validate both with `hooks.problem` against the point table; a workflow's entries run after the factory's and can't remove or re-set one
  - Requirements: REQ-009, REQ-016, SEC-001, AC-006, AC-010
  - Depends on: T005
  - Verification: `python3 -m unittest tests.test_workflows_script -k hooks_read`
- [ ] T008 Run `pre:request` and `post:request` in `invoke` and `finish`, `pre:invoke` and `post:invoke` around the run, and `workflows.py at <run> <point>` for the session steps; the event's keys and nothing else
  - Requirements: REQ-008, REQ-012, SEC-003, AC-005
  - Depends on: T007
  - Verification: `python3 -m unittest tests.test_workflows_script -k hook_points`
- [ ] T009 `on_fail: block` where REQ-010 allows it stops the request and records it `refused` at that point; the reason names the point only
  - Requirements: REQ-010, SEC-005, AC-006
  - Depends on: T008
  - Verification: `python3 -m unittest tests.test_workflows_script -k block`

## Phase 4: The doors

- [ ] T010 `run-workflow` calls `invoke` first, `at` around draft, gate, review and approval, and `finish` last on every path, the gate stop included
  - Requirements: REQ-014, AC-001
  - Depends on: T009
  - Verification: `python3 -m unittest tests.test_workflows_script -k skill`
- [ ] T011 `due` calls `invoke` and `finish` around `run_agent`, with `during:request` and `during:invoke` beside it; the request id is the workflow, trigger and fired time. It passes the run id to the agent (`/run-workflow <name> --as schedule --run <id>`), and `run-workflow` given `--run` skips its own `invoke`, so the inner call isn't refused as already open. `run_agent` judges the run by that run id's record line, not by any new line
  - Requirements: REQ-004, REQ-008, AC-002
  - Depends on: T009
  - Verification: `python3 -m unittest tests.test_workflows_script -k due`
- [ ] T012 A hand-off calls `invoke` for the next workflow with the parent's run id, at the door the receiver's own `runs` gives (SPEC-017 REQ-010)
  - Requirements: REQ-011, SEC-004, AC-007
  - Depends on: T010
  - Verification: `python3 -m unittest tests.test_workflow_runs -k handoff`
- [ ] T013 The factory's whole suite passes, changed only where a test assumed overlapping runs or a stopped run with no record
  - Requirements: REQ-015, AC-008
  - Depends on: T012
  - Verification: `python3 scripts/run_tests.py`

## Phase 5: Ship and prove

- [ ] T014 Extension manifest ships `hooks.py`'s tests; `workflows.py` refuses to start, naming the fix, in a skeleton without `scripts/hooks.py`; docs, changelog, the skeleton's README
  - Requirements: REQ-017
  - Depends on: T013
  - Verification: `python3 -m unittest tests.test_workflows_script -k no_runner`
- [ ] T015 In the skeleton sandbox: a chat run, a scheduled run and a hand-off, with a `post:request` hook writing to a file, each leave one record and one hook line
  - Requirements: AC-009
  - Depends on: T014
  - Verification: the sandbox; evidence recorded here

## Requirement Traceability

| ID | Task | Status |
|---|---|---|
| REQ-001 | T002 | NOT STARTED |
| REQ-002 | T005 | NOT STARTED |
| REQ-003 | T002 | NOT STARTED |
| REQ-004 | T002, T011 | NOT STARTED |
| REQ-005 | T003 | NOT STARTED |
| REQ-006 | T004 | NOT STARTED |
| REQ-007 | T005 | NOT STARTED |
| REQ-008 | T008, T011 | NOT STARTED |
| REQ-009 | T007 | NOT STARTED |
| REQ-010 | T009 | NOT STARTED |
| REQ-011 | T012 | NOT STARTED |
| REQ-012 | T008 | NOT STARTED |
| REQ-013 | T006 | NOT STARTED |
| REQ-014 | T010 | NOT STARTED |
| REQ-015 | T013 | NOT STARTED |
| REQ-016 | T007 | NOT STARTED |
| REQ-017 | T001, T014 | NOT STARTED |
| AC-001 | T002, T005, T010 | NOT STARTED |
| AC-002 | T003, T011 | NOT STARTED |
| AC-003 | T004 | NOT STARTED |
| AC-004 | T005, T006 | NOT STARTED |
| AC-005 | T008 | NOT STARTED |
| AC-006 | T007, T009 | NOT STARTED |
| AC-007 | T012 | NOT STARTED |
| AC-008 | T013 | NOT STARTED |
| AC-009 | T015 | NOT STARTED |
| AC-010 | T007 | NOT STARTED |
| AC-011 | T001 | NOT STARTED |
| SEC-001 | T007 | NOT STARTED |
| SEC-002 | (no code: an extension adds no hook, and none does) | NOT STARTED |
| SEC-003 | T008 | NOT STARTED |
| SEC-004 | T012 | NOT STARTED |
| SEC-005 | T009 | NOT STARTED |

## Review Findings

| Severity | Finding | Status |
|---|---|---|
| HIGH | SPEC-007 Q2 (a hand-off comes in by its parent's door) contradicts Sanvio Factory SPEC-017 REQ-010 and REQ-014 (the receiver's own `runs` decides). PLAN.md, Open Implementation Question 1 | Resolved: SPEC-017 holds (SPEC.md Q2) |
| MEDIUM | The point table allows `during` at `draft`, `gate` and `review`, which `workflows.py` can't observe on a schedule. PLAN.md, Open Implementation Question 2 | Resolved: table amended (SPEC.md Q6) |

## Verification Evidence

None yet.
