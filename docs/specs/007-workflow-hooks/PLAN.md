---
spec: SPEC-007
status: draft
created: 2026-12-21
updated: 2026-12-21
---

# Implementation Plan: SPEC-007

## Specification

Link: [`./SPEC.md`](SPEC.md). Its status when this plan was written: `ready` as of
2026-12-21, merged to `staging` in #39.

## Repository Analysis

The work lands first in Sanvio Factory (Q5), the `workflows` extension's
source. What was read, at `SanvioLabs/sanvio-factory` `main` and this repo's
`staging` and #38:

| Inspected | What it showed |
|---|---|
| factory `scripts/workflows.py` (666 lines) | `MODES = ("chat", "loop", "schedule")`. `refusal(manifest, mode)` is the policy step: retired, mode not in `runs`, restricted data on a schedule. `show` prints the manifest or the refusal. `due`/`due_for` hold a lock (`lock_file`) per workflow only on the schedule path, and `run_agent` starts `claude -p "/run-workflow <name> --as schedule"`, then infers a failure from "no new record line" |
| factory `scripts/workflow_runs.py` | `run_record` builds the run id itself (`<name>-<timestamp>`) at record time, refuses `--approved` other than `waiting` for loop and schedule, and calls `hand_off` when an approved run has `--output`. `approve` and `settle` approve later, and also hand off. `start_next` picks the receiver's door from the receiver's own `runs` (chat, else loop, else schedule) |
| factory `skills/run-workflow/SKILL.md` | Steps 1 to 8: `show`, draft, gate, one fix, reviewer, approval lines, `workflow_runs.py record`, hand the output on. The record is step 7, done by the agent |
| factory `extensions/workflows/extension.json` | Ships `workflows.py`, `workflow_runs.py` and the skills into a skeleton; no core file |
| factory `docs/specs/017-workflow-facets-and-chains/SPEC.md` | REQ-010 and REQ-014: a hand-off starts the receiver only as the receiver's `runs` allows, asking first in chat unless `on_handoff` is `start` |
| skeleton #38 `scripts/hooks.py` (213 lines) | The one runner: `problem(hooks, points, may_block)` validates a list against a caller's points; `Runner` runs a point's `pre`/`post` hooks in order and `during` hooks beside a `with` block, process groups ended on exit; a failure's reason names the point, never the command |
| skeleton `scripts/loop.py` (1,046 lines on `staging`) | Imports nothing for workflows; SPEC-006 moves its runner into `hooks.py` |

## Existing Patterns

- Refusals as one line on stderr and exit 1 (`workflows.py show`, `workflow_runs.py`'s `Refused`).
- JSON-lines records appended under a lock, chained by `log_chain.py`.
- Per-workflow state files under `local-data/` with a lock file beside them (`due_for`).
- Stand-in agents and `gh` from `tests/stand_ins.py`.

## Architecture Impact

`workflows.py` gains three commands: `invoke`, `at` and `finish`. `invoke`
does the request steps and opens a request in
`local-data/workflow-requests/<name>.json`, under that workflow's lock. `at
<run> <point>` runs the hooks at one point, for the steps the agent does in
the session. `finish` closes the request and writes the record through
`workflow_runs.py`, which takes the run id `invoke` made instead of making
one. `due` calls `invoke` and `finish` itself around `run_agent`, and runs
`during:request` and `during:invoke` hooks beside it. The skill calls
`invoke` first, `at` around each of its steps, and `finish` last.

The hook runner is `scripts/hooks.py`, the same file the skeleton's core has
after #38. Sanvio Factory tracks a copy of it until its own loop takes
SPEC-006 (SPEC-006 Q2), and the copy is kept byte-identical by a test against
the skeleton commit the extension pins.

## Files Expected to Change

| File | Change |
|---|---|
| factory `scripts/workflows.py` | `invoke`, `at`, `finish`; request ids; open requests and `abandoned`; the lock on every door; hook points; `due` through `invoke`/`finish` |
| factory `scripts/workflow_runs.py` | `record --run <id>`; outcomes `refused`, `failed`, `abandoned`; hand-off through `invoke` |
| factory `skills/run-workflow/SKILL.md` | `invoke` as step 1, `at` around draft, gate, review and approval, `finish` last on every path |
| factory `tests/test_workflows_script.py`, `tests/test_workflow_runs.py` | AC-001 to AC-008, AC-010 |
| factory `extensions/workflows/extension.json` | ships `tests/test_hooks.py`'s workflow cases; requires a core with `scripts/hooks.py` |
| factory `docs/building-workflows.md`, `CHANGELOG.md` | the hook points, and what a hook runs as |
| skeleton `README.md` (Extensions) | the workflow hook points |

## New Files Expected

| File | Purpose |
|---|---|
| factory `scripts/hooks.py` | the copy of the skeleton's runner (REQ-017) |
| factory `tests/test_hooks.py` | the runner's own tests, as the skeleton's, plus the byte-identity check |

## Implementation Phases

1. **The runner in the factory.** Copy `scripts/hooks.py` and its tests from
   the skeleton once #38 merges. REQ-017, AC-011. Verification:
   `python3 -m unittest tests.test_hooks`.
2. **Invoke and finish, no hooks.** Request ids, dedupe, the lock on every
   door, `abandoned`, one record per request, errors that name the step.
   REQ-001 to REQ-007, REQ-013, REQ-015, AC-001 to AC-004, AC-008.
   Verification: `python3 -m unittest tests.test_workflows_script tests.test_workflow_runs`.
3. **Hook points.** Read `loop.json` and `workflow.json` hooks, validate with
   `hooks.problem`, run them at each point, `block` where allowed. REQ-008 to
   REQ-010, REQ-012, REQ-016, AC-005, AC-006, AC-010. Same verification.
4. **The doors.** The skill and `due` go through `invoke`/`at`/`finish`; a
   hand-off calls `invoke`. REQ-011, REQ-014, AC-007. Same verification, then
   the factory's whole suite.
5. **Ship and prove.** Extension manifest, docs, changelog, the skeleton's
   README, and the sandbox run. AC-009.

## Open Implementation Questions

Both ruled by Pat, 2026-12-21, and written into SPEC.md (Q2, Q6).


1. **The hand-off's door conflicts with SPEC-017.** SPEC-007 Q2 (Pat,
   2026-12-21) says a hand-off comes in by its parent's door. Sanvio Factory's
   SPEC-017 REQ-010 and REQ-014 (ruled 2026-12-19) say the receiver's own
   `runs` decides: chat if it lists chat (asking first unless `on_handoff` is
   `start`), else an issue for the loop, else its schedule. A hand-off also
   happens when the parent is approved, often in a later chat for a scheduled
   parent, so "the parent's door" is ambiguous there. Neither record
   outranks the other. Ruled: SPEC-017's rule holds, and the hand-off goes through `invoke`.
2. **`during` on a run step.** The spec's point table gives `during` at
   `draft`, `gate` and `review`, "on a schedule". On a schedule all three run
   inside one `claude -p` that `workflows.py` can't see into, so it can only
   run `during` hooks at `request` and `invoke`. The plan builds that, and
   REQ-009 refuses `during` at the run steps. Ruled: the table now says so.
3. **A skeleton before #38.** It has no `scripts/hooks.py`. The extension's
   manifest can't require a core commit today (`requires` names other
   extensions). Phase 5 either adds a core-version check to
   `extensions.py add` or has `workflows.py` refuse to start with a line
   saying to update the core. The second needs no core change; the plan uses it.
