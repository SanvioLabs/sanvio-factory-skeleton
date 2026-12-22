---
spec: SPEC-007
status: ready
created: 2026-12-21
updated: 2026-12-21
---

# Implementation Plan: SPEC-007

## Specification

Link: [`./SPEC.md`](SPEC.md), as amended 2026-12-21 for Q7 (the gateway in the
core). This plan replaces the one merged in #40 and #42, which built the steps
inside Sanvio Factory's `workflows.py`.

## Repository Analysis

| Inspected | What it showed |
|---|---|
| `scripts/hooks.py` (215 lines, #38 and #41) | `problem(hooks, points, may_block)` validates a list against a caller's points; `Runner(hooks, root, event, output, warn, started, ended)` runs a point's hooks with `run(at, subject, **told)` and its `during` hooks beside a `with` block |
| `scripts/loop.py` | `HOOK_POINTS`, `HOOKS_MAY_BLOCK` (lines 80-83); `hook_problem` passes `cfg["hooks"]` whole to `hooks.problem` (line 228), so an entry with a gateway point would stop the loop starting. REQ-018 filters entries with `for` out first |
| `scripts/extensions.py` `CORE` (line 37) | The set of core files an extension may not list. `gateway.py` and its test join it |
| `.gitignore` | `.loop/` is ignored, so `.loop/calls/` needs nothing new |
| Sanvio Factory `scripts/workflows.py`, `scripts/workflow_runs.py`, `skills/run-workflow/SKILL.md` | The first caller. `refusal()` becomes its policy; `run_record` takes `--run` and writes after the call-log line; `due_for` holds `workflow-triggers/<name>.lock` for a whole run, so the gateway's lock must be its own; `run_agent` judges a run by "any new line", which becomes "this run's line" |
| Sanvio Factory #1117 / #1119 | Its hash-pinned copy of `scripts/hooks.py`, the pattern for the gateway's copy |

## Architecture Impact

One new core module, `scripts/gateway.py`, importable and runnable. It owns
the request steps, the lock, the call log and the hook points `request`,
`invoke` and `handoff`, and runs whatever step names its caller gives. It
knows no caller. `loop.py` changes by one filter. The workflows extension's
`workflows.py` becomes a thin caller: its policy is `refusal()`, its steps are
`draft`, `gate`, `review` and `approve`, and its own record is written after
the gateway's.

## Implementation Phases

1. **The gateway, in this repo, by hand, test first.** `invoke`/`at`/`finish`,
   ids, dedupe, lock, abandoned, call log, errors, hook points, `for` entries,
   job hooks; the loop's filter; `CORE`; README and changelog. Released to
   `main`.
2. **The first caller, Sanvio Factory, on its loop.** A hash-pinned copy of
   the gateway; `workflows.py`, `workflow_runs.py`, `run-workflow`, `due` and
   hand-offs through it; the refusal without a gateway.
3. **Proof.** The skeleton sandbox with the workflows extension added.

## Risks

- `due` and the agent it starts both reaching `invoke` for one run: `due`
  passes its run id on (REQ-019), and the agent's `run-workflow` skips its own
  `invoke` when given one.
- Sanvio Factory's `workflows.py` grows a dependency on a core file: a factory
  without it refuses with the fix (REQ-020).
