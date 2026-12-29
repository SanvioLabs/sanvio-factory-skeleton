---
spec: SPEC-021
status: in-progress
created: 2026-12-26
updated: 2026-12-26
---

# Tasks: SPEC-021

Execution state for this spec. A fresh session resumes from the checkboxes. Each
task: the spec IDs it serves, what it depends on, and the command that proves it.
Test first in every task. All of it is in `SanvioLabs/sanvio` unless it says otherwise.

## Phase 1: Handing over

- [x] T001 The repo, private, with CI on Linux, macOS and Windows and `main` protected. On Pat's yes to creating it
  - Requirements: Q3, Q4, NFR-001
  - Depends on: None
  - Verification: `go vet ./... && go test ./...` passes in CI on all three
- [x] T002 Find the machine's Python, and start a factory's `cli.py` with everything passed through
  - Requirements: REQ-012, REQ-013, REQ-018, SEC-003, FS-001, FS-003, NFR-002, AC-006, AC-008
  - Depends on: T001
  - Verification: `go test -run 'Python|Handover' ./...`, and the timing in CI's log
- [x] T003 Ctrl-C ends the factory as it ends `./factory`, on macOS, Linux and Windows
  - Requirements: AC-007
  - Depends on: T002
  - Verification: `go test -run Interrupt ./...`, and by hand on the Windows PC
  - Note: on the Windows PC, over a real terminal, Ctrl-C on a waiting loop gives the same line and exit code 130 through `sanvio` as through `scripts\cli.py`
- [x] T004 The list of factories: the nearest listed one runs, an unlisted one asks, no terminal refuses
  - Requirements: REQ-014, REQ-015, SEC-001, FS-005, PRIV-001, AC-009
  - Depends on: T002
  - Verification: `go test -run Factories ./...`
- [x] T005 No factory, one from before 2027.01, help, the version, and no network for any of them
  - Requirements: REQ-016, REQ-017, REQ-019, AC-010
  - Depends on: T004
  - Verification: `go test -run 'Missing|Help|Offline' ./...`

## Phase 2: Installing

- [x] T006 The checks, all reported together with their fixes, and nothing changed
  - Requirements: REQ-001, REQ-010, REQ-021, REQ-022, SEC-002, SEC-004, AC-001
  - Depends on: T001
  - Verification: `go test -run Checks ./...`
- [x] T007 The questions, the options, the plan, and what happens with no terminal
  - Requirements: REQ-002, REQ-004, REQ-011, AC-002, AC-014
  - Depends on: T006
  - Verification: `go test -run Plan ./...`
- [x] T008 The steps, `loop.json` included, ending in `check` and what to do next
  - Requirements: REQ-003, REQ-005, REQ-006, REQ-007, AC-003, AC-016
  - Depends on: T007
  - Verification: `go test -run Steps ./...`
- [x] T009 Stopping at any step, and picking up from there
  - Requirements: REQ-008, REQ-009, REQ-010, FS-004, AC-005
  - Depends on: T008
  - Verification: `go test -run Resume ./...`
- [x] T010 A live install beside one made by hand, and one stopped by a refused push. On Pat's yes to the private repos it makes
  - Requirements: AC-004, AC-005, AC-015
  - Depends on: T005, T009
  - Verification: the two factories' remotes, labels, default repo and history, side by side
  - Note: done live on 2026-12-26 from `staging`: one straight through in 11 seconds, one with its push refused and then finished, and one by hand from the README. They match, but for the label colours, which `gh` picks at random

## Phase 3: Packages

- [x] T011 `release.yml`: every system's build, the `.deb` and `.rpm`, checksums and the signed record, held for approval
  - Requirements: SEC-005, NFR-001
  - Depends on: T005, T009
  - Verification: a trial run that builds every file and publishes nothing
  - Note: the approval is set up once the repo is public. No version tag before that
- [x] T012 The tap and its formula. On Pat's yes to creating the repo
  - Requirements: SEC-006, AC-013
  - Depends on: T011
  - Verification: `brew audit --strict` and `brew test`
  - Note: the repo is there, private. Its first formula comes with the first release
- [x] T013 The Mac package on a clean Mac, and the `.deb` and `.rpm` in clean containers, with no warning that stops them
  - Requirements: FS-002, AC-013
  - Depends on: T012
  - Verification: the output of each install and of `sanvio --version`
  - Note: every build installs and runs all three on fresh machines in CI. On 2026-12-26 the Mac one also installed and ran, unsigned, on a Mac with an empty home folder and Gatekeeper on. A new account on that Mac was dropped (Pat, 2026-12-26): Gatekeeper covers the whole Mac, so it would add very little
- [x] T014 The Windows zip on the Windows PC, from a local winget entry
  - Requirements: AC-006, AC-007, AC-013
  - Depends on: T011
  - Verification: `winget validate`, then `winget install --manifest`
  - Note: installed, run and uninstalled through winget 1.30 on the Windows PC on 2026-12-26. Windows marks the program as downloaded and it's unsigned, and it still ran from PowerShell with no refusal. That was over SSH, so someone still has to look for a pop-up window before the release
- [x] T015 An independent review of the code and the release, its findings fixed
  - Requirements: SEC-001 to SEC-006
  - Depends on: T010, T013, T014
  - Verification: the review's report
  - Note: two reviews on 2026-12-26 and two more on 2026-12-27, one for security and one for correctness each time. None found anything critical or high, and what they found in the code is fixed (`sanvio` #7). One finding was this repo's: on Windows, the factory now starts programs from `PATH` only. The tag rule is in place; SEC-005's other two settings are T016's

## Phase 4: Out, on or after January 26, 2027

- [ ] T016 The repo and the tap made public, and the first release. On Pat's yes, once 2027.01 is out
  - Requirements: AC-013, NFR-003
  - Depends on: T015
  - Before the tag: one live install without `--ref`, which can't work until 2027.01, and SEC-005's three settings, in place and read back. The Windows screen was watched on 2026-12-27, and nothing popped up. `sanvio` refuses to make a repo from a release with no `./factory`. `sanvio`'s README loses its "Not released yet" note
  - Verification: each command in the spec's table, on a clean machine
- [ ] T017 The winget entry sent to Microsoft. On Pat's yes
  - Requirements: AC-013
  - Depends on: T016
  - Verification: `winget install SanvioLabs.sanvio` on the Windows PC
- [ ] T018 The website's `/factory` shows it, for each system that works
  - Requirements: US-001
  - Depends on: T016
  - Verification: the live page
- [ ] T021 docs.sanviolabs.com gets a *Quick install* page, made from `sanvio`'s README, on the day of the first release
  - Requirements: US-001
  - Depends on: T016, since the site can only read a public repo and anyone can open its staging copy
  - Verification: the live page, and its links
- [ ] T019 This repo: `README.md`, `INSTALL.md`, `docs/start-here.md` and the changelog, for `2027.02`
  - Requirements: REQ-020, AC-012, AC-015
  - Depends on: T016
  - Verification: Claude Code and Codex each follow `INSTALL.md` and ask before `--yes`
- [ ] T020 One person on a Mac and one on Windows who haven't seen the factory, from the one line to a passing check
  - Requirements: Goal 1, AC-011
  - Depends on: T017, T018
  - Verification: what each did, and where they stopped
