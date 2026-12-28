---
spec: SPEC-024
status: ready
created: 2026-12-27
updated: 2026-12-27
---

# Tasks: SPEC-024

Execution state for this spec. A fresh session resumes from the checkboxes. Each
task: the spec IDs it serves, what it depends on, who does it, and the command that
proves it. Test first in every task.

Nothing here starts before `monitor`'s Trends (SPEC-019's T019) is on the extensions
repo's `staging`.

## Phase 1: Panels on the page (extensions repo, the factory loop, one issue each)

The tests run inside a skeleton that has `monitor` copied in, which
`python3 tests/in_skeleton.py skeleton monitor` does. Run a task's own command in that
`skeleton` folder afterwards.

- [ ] T001 The settings and the answer: `read_settings()` gives the sound panels in `loop.json`, up to 6, and says what's wrong with the others; `checked()` gives a sound panel or says why not
  - Requirements: REQ-010, SEC-001, AC-004
  - Depends on: SPEC-019's T019
  - Verification: `python3 -m unittest tests.test_monitor_panels -k answer`
- [ ] T002 `run_once()`: no shell, nothing on its input, ended with everything it started at 10 seconds, at 64,000 bytes, and after a good run too. Proved on Windows before anything is built on it
  - Requirements: REQ-005, REQ-006, SEC-002, SEC-005, AC-002
  - Depends on: T001
  - Verification: `python3 -m unittest tests.test_monitor_panels -k run`
- [ ] T003 The yes: `./factory monitor panels`, `try`, `on` and `off`, `.loop/panels.json`, and `agreed()`, which a changed command or file fails
  - Requirements: REQ-001, REQ-002, REQ-003, SEC-002, SEC-004, AC-001
  - Depends on: T002, SPEC-012 merged
  - Verification: `python3 -m unittest tests.test_monitor_panels -k yes`
- [ ] T004 The clock and `/api/panels`: each panel read again while someone looks, one run of it at a time, `agreed()` before each, the last good answer kept, and every run ended when `monitor` stops
  - Requirements: REQ-004, REQ-006, REQ-007, REQ-011, SEC-003, AC-003, AC-004
  - Depends on: T003
  - Verification: `python3 -m unittest tests.test_monitor_panels -k clock`
- [ ] T005 The *Panels* view: in `VIEWS`, there only when `loop.json` names a panel, by keyboard, at 400 pixels, with a chart's values as words, what's old, what failed, and what waits for a yes
  - Requirements: REQ-006, REQ-008, REQ-009, SEC-001
  - Depends on: T004
  - Verification: `python3 -m unittest tests.test_monitor_panels -k page`
- [ ] T006 The `monitor-panel` skill, the guide with its two examples, `extension.json`'s files and rows, and the changelog. A test runs both examples from the guide's own text
  - Requirements: Goal 1, FS-003
  - Depends on: T005
  - Verification: `python3 tests/in_skeleton.py skeleton monitor`

## Phase 2: Panels in the room (extensions repo, the factory loop)

- [ ] T007 The same panels in the headset room: to the left of the wall, and in front from a *Your panels* button, in the order `loop.json` has them, from `/api/panels`
  - Requirements: REQ-006, REQ-008, SEC-001
  - Depends on: T004, SPEC-022's T012
  - Verification: `python3 -m unittest tests.test_vr -k panels`

## Phase 3: Release and the checks a person does

- [ ] T008 An independent review of the diff, its findings fixed
  - Requirements: SEC-001 to SEC-005
  - Depends on: T006, and T007 if it's in the same release
  - Verification: the review's report
- [ ] T009 A line in this repo's README, *Extensions*, after the extensions release
  - Requirements: Goal 1
  - Depends on: T008
  - Who: by hand, in this repo
  - Verification: `python3 -m unittest tests.test_cli tests.test_extensions`
- [ ] T010 Three panels on the page, by keyboard only and at 400 pixels, then in a Quest 2, with one script broken partway, one changed after its yes, and one a teammate added
  - Requirements: REQ-003, REQ-006, REQ-008, REQ-009, AC-005
  - Depends on: T008
  - Who: Pat
  - Verification: what each showed at each step
- [ ] T011 Someone who doesn't write code gets a panel they asked for, with their coding agent and the guide, and no other help
  - Requirements: Goal 1, AC-006
  - Depends on: T008
  - Who: one person, watched
  - Verification: how long it took and where they stopped, noted here without their name
