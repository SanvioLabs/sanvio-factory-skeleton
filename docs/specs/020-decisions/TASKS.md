---
spec: SPEC-020
status: in-progress
created: 2026-12-26
updated: 2026-12-27
---

# Tasks: SPEC-020

Execution state for this spec. A fresh session resumes from the checkboxes. Each
task: the spec IDs it serves, what it depends on, and the command that proves it.
Test first in every task. All of it is in the extensions repo until T010.

## Phase 1: The record

- [x] T001 Save the real events Claude Code gives a hook after its question box, with made-up questions, and write down what each holds
  - Requirements: REQ-001, AC-001
  - Depends on: None
  - Verification: the saved events, in the tests' folder
  - Done 2026-12-26 with Claude Code 2.1.358: one pick, several with typed words, typed words alone, and a cancelled question, which gives a hook nothing. Each had the shape T002 was built on. Typed words with a comma come in double quotes
- [x] T002 The hook turns an event into one line: a pick, several, typed words, a cancelled question and a malformed one
  - Requirements: REQ-001, REQ-002, AC-001
  - Depends on: T001
  - Verification: `python3 -m unittest tests.test_decisions -k event`
- [x] T003 Text shaped like a secret is taken out, the file is its owner's only, and a link is refused
  - Requirements: SEC-001, SEC-002, AC-004
  - Depends on: T002
  - Verification: `python3 -m unittest tests.test_decisions -k private`
- [x] T004 `on` asks, then adds the hook; `off` takes it out; `sessions`' hooks are left alone in both orders
  - Requirements: REQ-006, AC-005
  - Depends on: T002
  - Verification: `python3 -m unittest tests.test_decisions -k turn`
- [x] T005 `add` writes the same line, marked as the agent's, and refuses while recording is off
  - Requirements: REQ-008, AC-007
  - Depends on: T003
  - Verification: `python3 -m unittest tests.test_decisions -k add`
- [x] T006 The list, `delete`, and dropping lines past the set number of days
  - Requirements: REQ-007, REQ-009, AC-005, AC-007
  - Depends on: T003
  - Verification: `python3 -m unittest tests.test_decisions -k keep`

## Phase 2: The lookup

- [x] T007 `like` finds the closest past choices in one project, or says there are none
  - Requirements: REQ-003, REQ-004, SEC-003, SEC-004, FS-003, AC-002
  - Depends on: T003
  - Verification: `python3 -m unittest tests.test_decisions -k like`
- [x] T008 `score` looks up only earlier choices, and shows the plain rule beside its result
  - Requirements: REQ-005, AC-003
  - Depends on: T007
  - Verification: `python3 -m unittest tests.test_decisions -k score`

- [x] T013 `use` and `ask`: one or several models, each cleared by project, with their picks scored
  - Requirements: REQ-010 to REQ-014, SEC-005, SEC-006, AC-008
  - Depends on: T008
  - Verification: `python3 -m unittest tests.test_decisions -k models`
- [x] T014 Two real models each answer a made-up question. On Pat's yes to the cost
  - Requirements: Goal 5, AC-009
  - Depends on: T013
  - Verification: each model's pick and reason

## Phase 3: Ready for people, for `2027.03`

- [x] T009 The guide, with the lines for `AGENTS.md`, what's kept and where, and what it can't take out
  - Requirements: FS-001, FS-002, Goals 1 to 4
  - Depends on: T005, T006, T008
  - Verification: `python3 tests/in_skeleton.py skeleton decisions`
- [ ] T010 The README row and `known.json` here
  - Requirements: Goal 1
  - Depends on: T009
  - Verification: `python3 -m unittest tests.test_cli tests.test_extensions`
- [x] T011 An independent review of the diff, its findings fixed
  - Requirements: SEC-001 to SEC-006
  - Depends on: T009
  - Verification: the review's report
  - Done 2026-12-27: one review for security and one for correctness, both NOT-READY. The findings are fixed in the extensions repo's pull request, each with a test where one could be written. A second review, of the fixes alone, was NOT-READY too, and its findings are fixed the same way. Nobody else has reviewed that second set
- [x] T015 The page: `./factory decisions page`
  - Requirements: REQ-015, SEC-007, AC-010
  - Depends on: T009
  - Verification: `python3 tests/in_skeleton.py skeleton decisions`, and the page used in a browser
  - Done 2026-12-26. Two reviews, one of them NOT-READY; the findings are fixed in the extensions repo's pull request, each with a test. Nobody else has reviewed those fixes
- [x] T012 One live session: a recommendation close to three past choices carries the line, and the line is right. On Pat's yes to the cost
  - Requirements: Goal 2, AC-006
  - Depends on: T011
  - Verification: the record beside what the agent said
  - First session, 2026-12-26: in one session the agent checked every question by itself, and each line it wrote was right, but only one past choice was close. The session found that answers were filed under the factory while lookups named the project, now fixed
  - Done 2026-12-26: a second session had three close past choices. The line said two of the three fit, which matched the lookup
