---
spec: SPEC-018
status: ready
created: 2026-12-25
updated: 2026-12-25
---

# Tasks: SPEC-018

Execution state for this spec. A fresh session resumes from the checkboxes. Each
task: the spec IDs it serves, what it depends on, and the command that proves it.
Test first in every task.

## Phase 1: The record (this repo)

- [x] T001 `usage_records.py` reads Claude's result into a record for each model, with nulls for a truncated, empty or unknown result
  - Requirements: REQ-001, REQ-003, SEC-001, AC-001
  - Depends on: None
  - Verification: `python3 -m unittest tests.test_usage_records -k claude`
  - Evidence: 2026-12-25, Claude: 4 tests OK
- [x] T002 The same for Codex: the model and totals from the session file whose ID it printed, with cached tokens taken out of `input`
  - Requirements: REQ-001, REQ-002, SEC-003, AC-001, AC-002
  - Depends on: T001
  - Verification: `python3 -m unittest tests.test_usage_records -k codex`
  - Evidence: 2026-12-25, Codex: 6 tests OK, on made-up session files in the shape real ones have. No paid Codex run yet: T016
- [x] T003 The loop appends a record for every plan, build and review, a failed or timed-out one included
  - Requirements: REQ-001, REQ-003
  - Depends on: T002
  - Verification: `python3 -m unittest tests.test_usage_records.InTheLoop`
  - Evidence: 2026-12-25, InTheLoop: 6 tests OK. Fifteen deliberate breaks across T001 to T004 were each caught
- [x] T004 A project's records name its repo and are found from the factory; records are pruned after 90 days unless held
  - Requirements: REQ-007, REQ-008
  - Depends on: T003
  - Verification: `python3 -m unittest tests.test_usage_records -k keep`
  - Evidence: 2026-12-25, Keep: 5 tests OK. A project's state folder is the loop's own, so its records name its repo; one report over both is T006

## Phase 2: Prices and the report (extensions repo)

- [x] T005 The price list from LiteLLM's JSON at a fixed commit, each rate checked against models.dev, with its date, source and licence
  - Requirements: REQ-005, SEC-002
  - Depends on: None
  - Verification: `python3 -m unittest tests.test_usage -k prices`
  - Evidence: 2026-12-25, extensions #40: 44 models kept, 33 left out and named, among them five Gemini models whose prices disagree. 4 tests OK. The list also holds Claude's price for a cache kept an hour
- [x] T006 `./factory usage` with `--issue`, `--by`, `--csv` and `prices`: reported, estimated and unknown each shown as what they are
  - Requirements: REQ-004, REQ-005, AC-003
  - Depends on: T003, T005
  - Verification: `python3 -m unittest tests.test_usage.Report`
  - Evidence: 2026-12-25, extensions #40: 17 tests OK, fifteen deliberate breaks caught. Run end to end in a rehearsal factory with a stand-in agent. Against the one real Claude result on this machine, the estimate matched the reported dollars at the hour price and was 36% low at the five-minute price
- [x] T007 `--compare`, with its caution
  - Requirements: Goal 2
  - Depends on: T006
  - Verification: `python3 -m unittest tests.test_usage.Compare`
  - Evidence: 2026-12-25, extensions #40: 2 tests OK

## Phase 3: The limit (both repos)

- [x] T008 The `cost` seam, and `max_issue_cost_usd` counting an estimate where no dollars were reported
  - Requirements: REQ-006, AC-004
  - Depends on: T003, T005
  - Verification: `python3 -m unittest tests.test_loop -k budget`
  - Evidence: 2026-12-25: seam in `adapters/cost/`, 4 loop tests and 1 adapter test OK
- [x] T009 `stop_on_unknown_cost`, and the setup check's warning
  - Requirements: REQ-006, Q3
  - Depends on: T008
  - Verification: `python3 -m unittest tests.test_loop tests.test_check_setup -k cost`
  - Evidence: 2026-12-25: 3 loop tests and 1 setup-check test OK. Only Codex gets the setup check's warning, since it's the one agent known to report no dollars

## Phase 4: Your own sessions (extensions repo)

- [x] T010 Claude Code's files: each message ID once, subagents included, the cache's hour and five-minute tokens apart, only this factory's folder and its projects, only since it was turned on
  - Requirements: REQ-009, SEC-003, AC-006
  - Depends on: T006
  - Verification: `python3 -m unittest tests.test_usage_sessions -k claude`
  - Evidence: 2026-12-25: 6 tests OK. On one Mac's real files for two days (16 sessions), all four counts matched a separate plain count exactly
- [x] T011 Codex's files, the same way; sessions the loop recorded are left out; unread files are counted
  - Requirements: REQ-009, REQ-010, AC-006
  - Depends on: T010
  - Verification: `python3 -m unittest tests.test_usage_sessions`
  - Evidence: 2026-12-25: 3 Codex tests and the skipped-file test OK. No real Codex session here in that window
- [x] T012 `sessions on` and `off`, kept in this clone and never in a tracked file
  - Requirements: REQ-009
  - Depends on: T010
  - Verification: `python3 -m unittest tests.test_usage_sessions -k turned`
  - Evidence: 2026-12-25: 2 tests OK. The time it was turned on is in `.loop/usage-sessions.json`, which git ignores

## Phase 5: The other agents, the guide and the live check

- [x] T013 The `agents` extension's result line carries tokens, model and, for Copilot and Kiro, credits where it can read them
  - Requirements: REQ-001, REQ-002
  - Depends on: T003, SPEC-017 merged
  - Verification: `python3 -m unittest tests.test_agents -k tokens`
  - Evidence: 2026-12-30: OK, and OpenCode 2.5.1, Goose 1.64.0 and Copilot CLI 1.0.129 each ran a session on a local model
    and gave its tokens. Kiro gives none. Credits are left out: Copilot gives a figure in its own unit, and with no hosted
    session here nobody has checked what it's worth
- [x] T014 The guide, the README and `known.json`
  - Requirements: Goals 2 and 4
  - Depends on: T009, T012
  - Verification: `python3 -m unittest tests.test_cli tests.test_extensions`
  - Evidence: 2026-12-25: OK, and `docs/usage.md` ships with the extension. T013 waits for the `agents` extension to merge
- [x] T015 An independent review of the diff, its findings fixed
  - Requirements: SEC-001 to SEC-003
  - Depends on: T014
  - Verification: the review's report
  - Evidence: 2026-12-25: 11 findings, 1 high, 7 medium and 3 low, all fixed, each with a test but one that changed only the guide. 499 tests pass with `usage` on, and 455 without
- [x] T016 One small paid issue each with Claude Code and Codex in the sandbox, on Pat's yes
  - Requirements: AC-004, AC-005
  - Depends on: T015
  - Verification: `./factory usage --issue <n>` beside each agent's own figures
  - Evidence: 2026-12-30: Claude Code, 15 sessions of Opus 5.6 over five issues: the estimate matched the $4.67 it reported to
    within 0.1%. Codex on gpt-6.3-astra, four sessions over two issues: every count matched its session file, about $0.61.
    With a limit under the plan's cost, Codex's issue stopped before its build
