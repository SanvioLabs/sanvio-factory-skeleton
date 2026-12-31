---
spec: SPEC-019
status: ready
created: 2026-12-25
updated: 2026-12-25
---

# Tasks: SPEC-019

Execution state for this spec. A fresh session resumes from the checkboxes. Each
task: the spec IDs it serves, what it depends on, and the command that proves it.
Test first in every task.

## Phase 1: What the core needs (this repo, then the extensions repo)

- [x] T001 `loop.running(folder)` says yes, no or can't tell, and a look never stops a loop from starting
  - Requirements: REQ-004, REQ-012, AC-008
  - Depends on: None
  - Verification: `python3 -m unittest tests.test_loop -k running`
- [x] T002 `Tracker.item(number)` with comments and a link, and `blocked()` listing every blocked issue with its title
  - Requirements: REQ-002, REQ-006
  - Depends on: None
  - Verification: `python3 -m unittest tests.test_adapters`
- [x] T003 `projects` and `voice` ask `loop.running()`, and still work with a core that lacks it
  - Requirements: REQ-004
  - Depends on: T001
  - Verification: `python3 tests/in_skeleton.py skeleton projects voice`
- [x] T004 `azure-devops` gains `item()`, and titles in `blocked()`
  - Requirements: REQ-002, REQ-006
  - Depends on: T002
  - Verification: `python3 tests/in_skeleton.py skeleton azure-devops`

## Phase 2: The board, to look at (extensions repo)

- [x] T005 One function puts each issue in one column: every state and step, a requeued issue, a dead loop, a merged pull request the loop hasn't seen
  - Requirements: REQ-002, REQ-003, REQ-004, AC-001
  - Depends on: T001, T002
  - Verification: `python3 -m unittest tests.test_monitor -k column`
- [x] T006 `./factory monitor` serves the page on this machine only, with `voice`'s checks and their tests
  - Requirements: SEC-001, FS-003
  - Depends on: T005
  - Verification: `python3 -m unittest tests.test_monitor -k serve`
- [x] T007 The page: the board, a card's details from its folder, and everything shown as plain text
  - Requirements: REQ-001, REQ-009, SEC-002, SEC-004
  - Depends on: T006
  - Verification: `python3 -m unittest tests.test_monitor -k page`
- [x] T008 A tracker, code host or status file that can't be read keeps the last cards and says so
  - Requirements: REQ-005, AC-002
  - Depends on: T007
  - Verification: `python3 -m unittest tests.test_monitor -k unread`
- [x] T009 Every project's loop on one page, with the repo filter
  - Requirements: REQ-008, AC-004
  - Depends on: T007
  - Verification: `python3 -m unittest tests.test_monitor -k project`

## Phase 3: The buttons (extensions repo)

- [x] T010 Put an issue on the loop, and try a blocked one again: the whole text first, and no label if it changed since
  - Requirements: REQ-006, REQ-007, FS-001, SEC-003, AC-003
  - Depends on: T007
  - Verification: `python3 -m unittest tests.test_monitor -k label`
- [x] T011 Start and stop, with no Start where the page can't tell
  - Requirements: REQ-006, REQ-012, SEC-003
  - Depends on: T010
  - Verification: `python3 -m unittest tests.test_monitor -k loop`

## Phase 4: History, the guide and the checks, for `2027.01`

- [x] T012 `monitor.py record`, and the two hooks that run it: one line each, one file for the factory and its projects, pruned after 90 days unless held
  - Requirements: REQ-010, AC-007
  - Depends on: T005, SPEC-012 merged
  - Verification: `python3 -m unittest tests.test_monitor -k history`
- [x] T013 What the page says about a loop in the container, checked on macOS, Linux and Windows
  - Requirements: REQ-012, AC-008
  - Depends on: T011
  - Verification: the page beside a running container, on each system
  - Note: done 2026-12-30 with the real loop, a made-up `gh` and agent. On a Mac and Windows it can't tell, says when
    the loop last wrote, and offers no Start or Stop. On Linux it sees the loop, and Stop works where the container
    runs as the same user. A killed container and a clean stop read right on all three
- [x] T014 The guide, the README rows and `known.json`
  - Requirements: Goals 1 to 3
  - Depends on: T011, T012
  - Verification: `python3 -m unittest tests.test_cli tests.test_extensions`
- [x] T015 An independent review of the diff, its findings fixed
  - Requirements: SEC-001 to SEC-004
  - Depends on: T014
  - Verification: the review's report
  - Note: two reviewers, security and correctness, 2026-12-30. Neither found a way to label or start without its yes.
    Left as they are: a program already on this machine can tie the page up with connections, a hard link in an issue's
    folder is read, and a clock set months ahead drops old history (`gh` fails on such a clock before anything ends)
- [x] T016 One sandbox issue followed on the page from label to merge, then the buttons by keyboard only, on Pat's yes to the cost
  - Requirements: REQ-001, REQ-009, AC-005
  - Depends on: T015
  - Verification: the issue's log beside what the page showed
  - Note: 2026-12-30, an agent at a real browser, with the keyboard only. One round, $0.94, and each step was in the
    right column. A change took under 2 seconds to show while the page was in view; a page in the background waits until
    it's looked at. Nothing ran past the edge at 400 pixels, in light and dark. It found that an issue just labelled was in no
    column until GitHub's list caught up, that a new pull request's link came up to a minute late, and that Stop lost the
    keyboard's place. All three are fixed in the extension, with tests
- [ ] T017 Someone who doesn't write code says what the loop is on and what waits on them, within a minute
  - Requirements: Goal 1, AC-006
  - Depends on: T015
  - Verification: what they said, noted here without their name
  - Note: tried on 2026-12-31 on a page with made-up issues, and not met. The person got both answers right with no help, but took a few minutes: they didn't know where to start. The page now opens with one line that says both, and has a spoken tour (REQ-013, REQ-014). It needs a second person, since the first knows the page now

## Phase 5: Trends, for `2027.03`

- [ ] T018 The figures from the history, each with how many issues it rests on and where it's too thin to say
  - Requirements: REQ-011, AC-007
  - Depends on: T012
  - Verification: `python3 -m unittest tests.test_monitor -k trends`
- [ ] T019 The Trends view and its part of the guide
  - Requirements: REQ-009, REQ-011, Goal 5
  - Depends on: T018
  - Verification: `python3 -m unittest tests.test_monitor -k page`
