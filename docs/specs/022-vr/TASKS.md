---
spec: SPEC-022
status: ready
created: 2026-12-27
updated: 2026-12-27
---

# Tasks: SPEC-022

Execution state for this spec. A fresh session resumes from the checkboxes. Each
task: the spec IDs it serves, what it depends on, who does it, and the command that
proves it. Test first in every task.

Nothing here starts before `monitor` is on the extensions repo's `staging`: this
repo's #146 and the extensions repo's #45, after the January 19 cut.

## Phase 1: Before the loop (extensions repo, by hand)

- [ ] T001 three.js 0.185.1 copied in: `three.module.min.js`, `three.core.min.js` and the licence from npm, checked against npm's published integrity, with an `extension.json`, a `vr.py` holding the version and both hashes, and a test that checks them, and that both are under the size `./factory add` allows (`extensions.MAX_BYTES`)
  - Requirements: SEC-003, FS-003
  - Depends on: `monitor` on `staging`
  - Who: a person. The builder can't fetch or hash, and mustn't type a library out
  - The hashes, taken 2026-12-27 from npm's 0.185.1 after its integrity matched:
    - `three.module.min.js` `86bcee248b64f44bcfc23c331ae74619061957d59cab040171dcb6fb5900beb6`
    - `three.core.min.js` `05b2609338c76cd65daf74f3ac515bc9a5045e1b3b33edc07d8c9bd55250fa90`
  - Verification: `python3 tests/in_skeleton.py skeleton monitor vr`

## Phase 2: The room (extensions repo, the factory loop, one issue each)

`tests.test_vr` runs inside a skeleton that has `monitor` and `vr` copied in, which
`python3 tests/in_skeleton.py skeleton monitor vr` does. Run a task's own command in
that `skeleton` folder afterwards.

- [ ] T013 In `monitor`: a card in *Needs you* gives `waited`, the whole minutes behind its *waiting for you* words, or null when it has none. Nothing on `monitor`'s page changes
  - Requirements: REQ-016
  - Depends on: `monitor` on `staging`
  - Verification: `python3 -m unittest tests.test_monitor`
- [ ] T002 `layout(state)` places each column and card on a curved wall: the same for the same state, *Needs you* nearest the middle, a card's order kept as cards move, *Needs you* in order of wait, five full cards a column with the rest as tiles, 44 and a counting tile in a column of more than 45, and 100 cards fitting, spread out or in one column
  - Requirements: REQ-001, REQ-003, REQ-016, AC-001
  - Depends on: T001, T013
  - Verification: `python3 -m unittest tests.test_vr -k layout`
- [ ] T003 `./factory vr` serves `/vr`, the copied library and `/api/layout` through `monitor`'s server: its key, its `Host` check, no write of any kind, and a refusal to start when either library file's hash is wrong
  - Requirements: REQ-007, SEC-001, SEC-003, AC-003, AC-005
  - Depends on: T002
  - Verification: `python3 -m unittest tests.test_vr -k serve`
- [ ] T004 `--quest`: one headset or say why, reverse its own port, open the address in single quotes, and remove the reverse on stop and on Ctrl-C
  - Requirements: REQ-008, REQ-009, SEC-004, AC-004
  - Depends on: T003
  - Verification: `python3 -m unittest tests.test_vr -k quest`
- [ ] T005 The room: the wall, each card's words on a canvas, pointing and selecting with controllers or hands, a panel with the selected card's own words, the loop's state above, a flat view in a desktop browser, and no HTML written from data
  - Requirements: REQ-002, REQ-011, REQ-012, SEC-002, FS-004
  - Depends on: T003
  - Verification: `python3 -m unittest tests.test_vr -k page`
- [ ] T012 Watching the loop: the *Right now* panel, a card's details in parts, and *Open monitor's page*, with a refusal in words for anything that page asks to change
  - Requirements: REQ-004, REQ-007, REQ-013, REQ-014, REQ-015, SEC-002, AC-008
  - Depends on: T005
  - Verification: `python3 -m unittest tests.test_vr -k watch`
- [ ] T006 No loop, a loop it can't vouch for, and a board that can't be read: the room says so and keeps the last cards
  - Requirements: REQ-005, REQ-006, AC-002
  - Depends on: T012
  - Verification: `python3 -m unittest tests.test_vr -k unread`
- [ ] T014 Trends in the room: `monitor`'s figures as four charts, to the right or in front, with the day the history starts and the number of issues
  - Requirements: REQ-017, AC-010
  - Depends on: T012, SPEC-019's Trends (its T019)
  - Verification: `python3 -m unittest tests.test_vr -k trends`
- [ ] T007 The guide, `extension.json`'s rows and setup steps, and the changelog
  - Requirements: Goals 1 to 3
  - Depends on: T004, T006
  - Verification: `python3 tests/in_skeleton.py skeleton monitor vr`

## Phase 3: Release and the checks a person does

- [ ] T008 `vr` in this repo's `known.json` and the README's Extensions section, after the extensions release
  - Requirements: Goal 1
  - Depends on: T007
  - Who: by hand, in this repo
  - Verification: `python3 -m unittest tests.test_cli tests.test_extensions`
- [ ] T009 An independent review of the diff, its findings fixed
  - Requirements: SEC-001 to SEC-004
  - Depends on: T007
  - Verification: the review's report
- [ ] T010 One issue followed in a desktop browser and in a WebXR emulator, then what the unit tests can't see, on made-up boards:
  - columns of 6, 45, 46 and 100 cards, a long title, two repos with the same issue number, a long plan paged through, and a card that moves
  - the server stopped after a good read, then started again; an address from an earlier start; a dead loop, one it can't vouch for, and a tracker that fails
  - two loops working at once, a loop with no tests yet, one with tests from an earlier run, and `monitor`'s page opened and come back from
  - Requirements: REQ-005, REQ-006, REQ-012 to REQ-015, AC-007, AC-009
  - Depends on: T009
  - Verification: what the room showed beside `monitor`'s page at each step
- [ ] T011 Pat follows one sandbox issue from label to merge in a Quest 2, seated, pointing at its card at each step, once with a controller and once with a hand. Whether *Right now* and a card's tests can be read without leaning in. `monitor`'s page, and back. Then a made-up board of 100 cards, with the frame rate on screen
  - Requirements: REQ-002, REQ-004, REQ-010, REQ-011, REQ-013, REQ-014, AC-006, AC-009
  - Depends on: T010, Pat's yes to the cost
  - Verification: the issue's log beside what the room showed, and the lowest frame rate seen with 100 cards, against 72
