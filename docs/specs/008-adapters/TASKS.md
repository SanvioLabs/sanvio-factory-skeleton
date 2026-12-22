---
spec: SPEC-008
status: ready
created: 2026-12-21
updated: 2026-12-21
---

# Tasks: SPEC-008

Execution state for this spec. A fresh session resumes from the checkboxes and
the traceability table. Test first in every task.

## Phase 1: The seam (this repo, by hand)

- [x] T001 `scripts/adapters/__init__.py`: the `Tracker` and `CodeHost` interfaces, `AdapterError`, and `load(kind, name)`, which refuses a name with no file and an adapter missing a method, naming the setting
  - Requirements: REQ-002, REQ-004; AC-003
  - Depends on: None
  - Verification: `python3 -m unittest tests.test_adapters`
  - Evidence: 2026-12-21, `tests.test_adapters`: 12 tests, seen failing first (no module), pass; the whole suite passes; Bandit clean. A dash in a name is an underscore in its file (`azure-devops` is `azure_devops.py`), since a Python module can't have one. `CORE` waits for T006, as planned
- [x] T002 `scripts/adapters/github.py`: both adapters through `gh`, each call's arguments as `loop.py` makes them today, items returned in the one shape; `GH` lives here
  - Requirements: REQ-003, REQ-005, REQ-006, SEC-002
  - Depends on: T001
  - Verification: `python3 -m unittest tests.test_adapters`
  - Evidence: 2026-12-21, `tests.test_adapters`: 14 GitHub tests, seen failing first (no `github.py`), pass; 26 in all; the whole suite passes; Bandit clean. Each call's arguments are the loop's today except `open_pr`, which asks `pr list` for the URL (`--json url -q '.[0].url // empty'`) instead of a count, since the interface returns the link; T003 changes the stand-in `gh` to answer that. `has_fields` is False on GitHub, for T004's refusal
- [x] T003 `loop.py` through the adapters: `tracker` and `code_host` settings, every `gh` call replaced, `ready()` and `epic_step` on the one shape, one log line naming the action and adapter on a failure; the stand-in's patch line moves
  - Requirements: REQ-001, REQ-010, REQ-011; AC-001, AC-002
  - Depends on: T002
  - Verification: `python3 -m unittest tests.test_loop tests.test_adapters`
  - Evidence: 2026-12-21, `tests.test_adapters`: 3 loop tests (no `gh` or `github.com` in `loop.py`; an unknown `tracker` or `code_host` stops the run, naming the setting), seen failing first, pass; `tests.test_loop` 98 pass with no assertion changed. Test inputs that changed: the stand-in `gh`'s patch line (`loop.GH` to `adapters.github.GH`), its `pr list` answer (a link or nothing, for T002's `open_pr`), and `ready()`/`pick()` fed items through `github.as_item`. A failure that fell back silently before (sub-issues, an open pull request, a pull request's state) now logs one line, once a run; the fallback is unchanged. `loop.py` 1,126 lines. The `projects` extension's tests patch `loop.GH`, so they need the same one-line move when its CI pin passes this commit
- [x] T004 `fields`: the tracker's `fields(number)` added to the prompt and `ticket.md` under a heading marking them as the tracker's text; refused at start with a tracker that has none
  - Requirements: REQ-007, SEC-003
  - Depends on: T003
  - Verification: `python3 -m unittest tests.test_loop tests.test_adapters`
  - Evidence: 2026-12-21, `tests.test_loop -k fields`: 4 tests, seen failing first, pass; the whole suite passes. Chosen fields go into `ticket.md` and the shape prompt under *Fields from the tracker*, each under its own heading, in `loop.json`'s order, empty ones left out; a field's text never reaches a `gh` command line. Fields that can't be read block the issue (fix the machine), quoting the reason, not the fields. `loop.py` 1,167 lines
- [x] T005 `check_setup.py` checks tools, sign-in and the base's protection through the configured adapters
  - Requirements: REQ-008
  - Depends on: T003
  - Verification: `python3 -m unittest tests.test_check_setup`
  - Evidence: 2026-12-21, `tests.test_check_setup`: 4 adapter tests, seen failing first, pass; every earlier setup test passes with no assertion changed; the whole suite passes; Bandit clean. New `adapters:` line (FAIL naming the setting); the tools and the sign-in command in the fix come from each adapter's `TOOLS` and `SIGN_IN`; protection is read through the code host, whose `PROTECT` says how to fix it. Sign-in is checked by that read, which is signed in: a failure says why (for GitHub, no access or not signed in), so no extra network call was added. `protection()` now returns how many checks are required, not just whether, so the line still counts them
- [x] T006 A stand-in adapter in a test drives the loop end to end (ready item, an epic's children in order, fields, a pull request); the package and its tests in `CORE`; README, `scripts/README.md`, changelog; the whole suite; `loop.py` under 1,500 lines
  - Requirements: REQ-002, REQ-006, REQ-007, REQ-011; AC-002, AC-004
  - Depends on: T004, T005
  - Verification: `python3 -m unittest discover -s tests`
  - Evidence: 2026-12-21, `tests.test_loop -k another_tracker`: a stand-in tracker and code host, loaded from a folder of their own, drive the loop end to end: a feature's first open child in the tracker's order (33, listed before 32), its field in `ticket.md`, the pull request through the code host, the marker off, the comment, and no `gh` call at all. It passed on its first run, since T003 and T004 built what it checks. `scripts/adapters/__init__.py`, `github.py` and `tests/test_adapters.py` in `CORE`; README (*Trackers and code hosts*), `scripts/README.md`, changelog. The whole suite passes; `loop.py` 1,167 lines, under 1,500

- [x] T006a The repo adapters move into `scripts/adapters/repo/` (Q1 as amended by Pat, 2026-12-21: other kinds of adapter may follow, each in a folder of its own)
  - Requirements: REQ-002, REQ-003, REQ-004
  - Depends on: T006
  - Verification: `python3 -m unittest discover -s tests`
  - Evidence: 2026-12-21, the tests pointed at the new layout first (`tests.test_adapters` failed: no `adapters.repo`), then the move; the whole suite passes. `KINDS` maps each setting to its folder and interface, so a new kind is a folder and a row. The paths in T001 to T006 above are where those files were then

## Phase 2: The `azure-devops` extension (`sanvio-factory-extensions`)

- [x] T007 The client ported from Sanvio Factory's `scripts/azure_devops.py` under MIT (Q5) into `scripts/adapters/repo/azure_devops.py`, with its fake REST backend: fixed calls, `az` token per need and none kept, throttling, HTML to Markdown
  - Requirements: REQ-009, SEC-001, SEC-004
  - Depends on: T006 released to the skeleton's `main`
  - Verification: the extension's tests inside the pinned skeleton
  - Evidence: 2026-12-21, sanvio-factory-extensions #8: `tests.test_azure_devops`, 41 ported tests with the generic fake, run inside the released skeleton (`95af83f`); they failed without the module and pass on Python 3.9 and 3.12; the whole skeleton suite passes with it in place; Bandit clean. The call list is trimmed to what T008 and T009 use; `az` may be an argv list, so the tests' stand-in runs on Windows. No `Tracker` or `CodeHost` yet, so the loader still refuses `azure-devops`
- [x] T008 The Azure Boards tracker: `ready` and `blocked` by tag, `children` in backlog order (Q2, the rank field read from Microsoft's docs), `mark`, `comment`, `state`, `fields`; an item whose description hides text a person never sees on the page (`hides_text()`) is never taken, as in Sanvio Factory, since an agent would read what a reviewer of the ticket didn't
  - Requirements: REQ-005, REQ-006, REQ-007, REQ-009, SEC-002, SEC-003
  - Depends on: T007
  - Verification: the extension's tests
  - Evidence: 2026-12-21, sanvio-factory-extensions #9: `tests.test_azure_devops`, 59 tests on the fake with Boards state, one through the skeleton's own `loop.load_config`, `loop.fields_problem` and `loop.ready`; they failed before the class and pass on Python 3.9 and 3.12; the whole skeleton suite passes with the files in place; Bandit clean at medium. A tag in another case comes back as loop.json spells it. An item or child hiding text comes back blocked and is never taken. Rank direction (lower is nearer the top) is not stated in Microsoft's docs: T011 confirms it live
- [x] T009 The Azure Repos code host: `open_pr`, `create_pr` linked to the work item and never completed, `pr_state`, `protection` from branch policies
  - Requirements: REQ-009
  - Depends on: T007
  - Verification: the extension's tests
  - Evidence: 2026-12-21, sanvio-factory-extensions #10: `tests.test_azure_devops`, 68 tests, one through `check_setup.check_protection` (FAIL, PASS, WARN); they failed before the class and pass on Python 3.9 and 3.12; the whole skeleton suite passes; Bandit clean at medium. Protection counts required build validations only, since the Status policy's type id isn't in the docs read; the policy list isn't paged past 1000. T011 checks both live
- [x] T010 `azure-devops/extension.json`, `docs/azure-devops.md` (sign-in with `az login`, the tags, `fields`), setup lines, README and changelog, CI pinned to a skeleton commit with the seam
  - Requirements: REQ-009; AC-005
  - Depends on: T008, T009
  - Verification: the extension repo's CI
  - Evidence: 2026-12-21, sanvio-factory-extensions #11: `azure-devops/extension.json` and `docs/azure-devops.md`; `extensions.py add azure-devops --dry-run` at that commit, in a clean skeleton at `95af83f`, plans the four files; a CI step reads every `extension.json` with `extensions.read_extension` and `check_to`; the extension's CI is green on Linux, macOS and Windows, pinned to `95af83f`

## Phase 3: Proof

- [ ] T011 In an Azure DevOps sandbox project: one work item, then a feature's three children in backlog order, each to an Azure Repos pull request
  - Requirements: AC-006
  - Depends on: T010, Open Implementation Question 1
  - Verification: the pull requests and the loop's log

## Final Verification

- [ ] Every acceptance criterion passes (AC-001 to AC-006)
- [ ] Security requirements verified (SEC-001 to SEC-004)
- [ ] Independent review completed (`review-spec`)

## Requirement Traceability

| Requirement | Task | Status |
|---|---|---|
| REQ-001 | T003 | PASS (`scripts/loop.py`) |
| REQ-002 | T001, T006 | PASS (`scripts/adapters/__init__.py`, `scripts/adapters/repo/__init__.py`) |
| REQ-003 | T002 | PASS (`scripts/adapters/repo/github.py`) |
| REQ-004 | T001 | PASS (`scripts/adapters/__init__.py`) |
| REQ-005 | T002, T008 | PASS (GitHub labels; Azure Boards tags, spelled back as loop.json spells them) |
| REQ-006 | T002, T006, T008 | PASS (GitHub sub-issues; Azure Child links in backlog order); Azure live in T011 |
| REQ-007 | T004, T006, T008 | PASS (`scripts/loop.py` `with_fields()`; the extension's `fields()`) |
| REQ-008 | T005 | PASS (`scripts/check_setup.py`) |
| REQ-009 | T007 to T010 | PASS (sanvio-factory-extensions `azure-devops/`); live proof is T011 |
| REQ-010 | T003 | PASS (`scripts/loop.py`) |
| REQ-011 | T003, T006 | PASS (`tests/test_loop.py`) |
| AC-001 | T003 | PASS (`tests/test_adapters.py`) |
| AC-002 | T003, T006 | PASS (the whole suite) |
| AC-003 | T001 | PASS (`tests/test_adapters.py`) |
| AC-004 | T006 | PASS (`tests/test_loop.py`) |
| AC-005 | T010 | PASS (the extension's `tests/test_azure_devops.py`, on a fake on 127.0.0.1) |
| AC-006 | T011 | NOT STARTED |
| SEC-001 | T007 | PASS (extensions `scripts/adapters/repo/azure_devops.py`) |
| SEC-002 | T002, T008 | PASS (GitHub's `scripts/adapters/repo/github.py`; Azure's errors carry an action and a status, tested in the extension) |
| SEC-003 | T004, T008 | PASS (`scripts/loop.py`; the extension's tracker never hands over an item or field hiding text) |
| SEC-004 | T007 | PASS (the client signs in as `az`'s identity and reaches its own project alone) |

## Review Findings

| Severity | Finding | Status |
|---|---|---|
