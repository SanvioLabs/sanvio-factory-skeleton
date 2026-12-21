---
spec: SPEC-003
status: draft
created: 2026-12-18
updated: 2026-12-18
---

# Tasks: SPEC-003

Execution state for this spec. A fresh session resumes from the checkboxes and
the traceability table. Each task: the spec IDs it serves, what it depends on,
and the command that proves it. Test first in every task.

## Phase 1: The manifest and the plan (skeleton)

- [x] T001 `factory.json` (empty), `extensions/known.json` (`workflows` only) and `extensions/README.md`; a test that `known.json` names no private repo
  - Requirements: REQ-003, PRIV-001
  - Depends on: None
  - Verification: `python -m unittest tests.test_extensions.Manifest`
  - Evidence: 2026-12-18, Manifest: 10 tests OK
- [x] T002 Read, validate and write `factory.json` and read `extension.json`: full-commit pins only, `https` with no credentials, every field the spec names; written canonically (sorted keys, two-space indent, trailing newline)
  - Requirements: REQ-001, REQ-003, REQ-004, SEC-004
  - Depends on: T001
  - Verification: `python -m unittest tests.test_extensions.Manifest`
  - Evidence: 2026-12-18, Manifest: 10 tests OK
- [x] T003 `to`-path checks: absolute, `..`, outside the allowed folders, a core file, a symlink already in the factory
  - Requirements: REQ-002
  - Depends on: T002
  - Verification: `python -m unittest tests.test_extensions.Paths`
  - Evidence: 2026-12-18, Paths: 4 tests OK
- [x] T004 The plan function for `add`: files to write, rows to add, manifest entry; refuses an existing unmanaged file and a missing `requires`
  - Requirements: REQ-006, REQ-008
  - Depends on: T003
  - Verification: `python -m unittest tests.test_extensions.PlanAdd`
  - Evidence: 2026-12-18, PlanAdd: 5 tests OK
- [x] T005 Hashes after CRLF normalisation; adapted-file detection
  - Requirements: REQ-010, REQ-012, REQ-016
  - Depends on: T002
  - Verification: `python -m unittest tests.test_extensions.Hashes`
  - Evidence: 2026-12-18, Hashes: 2 tests OK
- [x] T006 The plan for `update`: changed, new and removed files, adapted ones left and named
  - Requirements: REQ-009, REQ-010
  - Depends on: T004, T005
  - Verification: `python -m unittest tests.test_extensions.PlanUpdate`
  - Evidence: 2026-12-18, PlanUpdate: 4 tests OK
- [x] T007 The plan for `remove`: exactly the listed files and rows, adapted kept unless `--drop-adapted`, files the extension didn't place listed and kept, refused while another extension requires it
  - Requirements: REQ-011, REQ-012, REQ-013, REQ-014
  - Depends on: T004, T005
  - Verification: `python -m unittest tests.test_extensions.PlanRemove`
  - Evidence: 2026-12-18, PlanRemove: 5 tests OK

## Phase 2: Fetching and landing (skeleton)

- [x] T008 Fetch a source's pinned commit into a temp bare repo (no working tree, hooks off, no submodules or LFS); read files with `git cat-file blob`; refuse symlinks, submodules and files over 1 MB; test with a smudge filter from `GIT_CONFIG_GLOBAL` named by the source's `.gitattributes`, whose marker file must never appear
  - Requirements: REQ-005, SEC-002, SEC-003
  - Depends on: T002
  - Verification: `python -m unittest tests.test_extensions.Fetch` (AC-006)
  - Evidence: 2026-12-18, Fetch: 3 tests OK, the smudge filter shown live on a plain clone first
- [x] T009 Packs: clone each at a pin, place each item where the extension says, give a workflow item its `source` block
  - Requirements: REQ-007
  - Depends on: T008, T004
  - Verification: `python -m unittest tests.test_extensions.Packs`
  - Evidence: 2026-12-18, Packs: 1 test OK
- [x] T010 Apply a plan in a worktree on `extension/<op>-<name>` from `origin/<base>`, with the CHANGELOG entry and its **Do:**, commit, push, `gh pr create`; the person's checkout untouched; `--dry-run` changes nothing
  - Requirements: REQ-006, REQ-009, REQ-011, FS-001, SEC-001
  - Depends on: T004, T006, T007, T008
  - Verification: `python -m unittest tests.test_extensions.Land`
  - Evidence: 2026-12-18, Land: 4 tests OK, including a refused add leaving no branch
- [x] T011 The round trip in temp repos: `add`, merge, `remove`, merge; every file but `CHANGELOG.md` equals the pre-`add` commit, and `CHANGELOG.md` gained exactly the two entries
  - Requirements: AC-002, REQ-015
  - Depends on: T010
  - Verification: `python -m unittest tests.test_extensions.RoundTrip`
  - Evidence: 2026-12-18, RoundTrip: 1 test OK
- [x] T012 `list`
  - Requirements: REQ-017
  - Depends on: T005
  - Verification: `python -m unittest tests.test_extensions.List`
  - Evidence: 2026-12-18, List: 1 test OK

## Phase 3: Checks and docs (skeleton)

- [x] T013 `check_setup.py`'s `check_extensions()`
  - Requirements: REQ-016
  - Depends on: T005
  - Verification: `python -m unittest tests.test_check_setup`
  - Evidence: 2026-12-18, test_check_setup: 3 new tests OK
- [x] T014 `loop.py` opens no socket and reads no `factory.json` during a stand-in run, and runs the same without it
  - Requirements: AC-007, FS-004
  - Depends on: None
  - Verification: `python -m unittest tests.test_extensions.CoreIsolation`
  - Evidence: 2026-12-18, CoreIsolation: 2 tests OK, an audit hook watching a full stand-in run
- [x] T015 README *Extensions* section with the picture, `scripts/README.md` row, `AGENTS.md` line, CHANGELOG entry
  - Requirements: Goals 1 to 3
  - Depends on: T011
  - Verification: `python -m unittest discover -s tests`; CI on four platforms (AC-008)
  - Evidence: 2026-12-18, the docs are written and `discover -s tests` is 119 OK on macOS, and PR #13's CI is green on ubuntu (3.9, 3.13), macOS and Windows

## Phase 4: The workflows extension (sanvio-factory)

- [x] T016 A pack places the files its items name under `packs.follow` (a workflow's blueprint), where the path points from the copy, so `workflows/<name>/` still resolves it. Changed 2026-12-18 from moving each example's blueprint in sanvio-factory: the examples' path already matches the factory's convention (see PLAN.md *Risks*). Built in the skeleton
  - Requirements: REQ-007
  - Depends on: T009
  - Verification: `python -m unittest tests.test_extensions.Packs tests.test_extensions.RoundTrip`
  - Evidence: 2026-12-18, Packs: 4 tests OK (the blueprint lands, a path leaving `blueprints/` or the repo is refused, a missing one is refused); RoundTrip: `remove` takes the blueprint out
- [x] T017 `extensions/workflows/extension.json`: the six scripts, five skills, `docs/building-workflows.md`, `examples/`, `workflows/README.md`, the three standalone tests and their fixtures and helpers, the rows, `examples/workflows/` as the default pack, following `blueprint` into `blueprints/`
  - Requirements: REQ-001, Dependencies
  - Depends on: T016
  - Verification: sanvio-factory `python3 -m unittest tests.test_extensions_manifest`
  - Evidence: 2026-12-18, sanvio-factory PR #1081: `extensions/workflows/extension.json` lists the five skills, seven scripts (`names.py` added: `workflow_runs.py` imports it), the docs, examples, four standalone tests and fixtures, the rows and the default pack with `follow`
- [x] T018 `tests/test_extensions_manifest.py`: every `from` exists, every link the listed files make lands in the list or in the skeleton's core, and the listed tests pass in a skeleton-shaped temp tree
  - Requirements: REQ-015
  - Depends on: T017
  - Verification: the same, in sanvio-factory CI
  - Evidence: 2026-12-18, sanvio-factory PR #1081: `test_extensions_manifest` 5 tests OK; CI green on Python 3.9, 3.13 and Windows; every link checks where it lands, pack copies included, with no allowances (three factory-only pointers moved in that PR)

## Phase 5: Live

- [x] T019 In `skeleton-sandbox`: `add workflows --dry-run`, then `add workflows`; CI green on the PR; merge; run `workflows.py list` and one example's gate
  - Requirements: AC-001
  - Depends on: T015, T018
  - Verification: the PR's CI, and the commands' output
  - Evidence: 2026-12-19, in SanvioLabs/sanvio-factory-skeleton-sandbox: `add workflows --dry-run` (330 files), then `add workflows` opened #16 from sanvio-factory main at 627e7759; its CI failed one skeleton test that required an empty `factory.json` (fixed here and in the sandbox, #17), then passed on all four platforms with the extension's 250 tests; merged; `workflows.py list` lists both examples and `check_workflow.py` prints PASS for each; `check_setup.py` says `extensions: 1 on, every file in place`
- [x] T020 `remove workflows`; CI green; merge; `git diff <pre-add> HEAD -- . ':!CHANGELOG.md'` is empty
  - Requirements: AC-002
  - Depends on: T019
  - Verification: the empty diff, and the two CHANGELOG entries
  - Evidence: 2026-12-19, `remove workflows` opened #18; CI green on all four; merged; `git diff da03af3 HEAD -- . ':!CHANGELOG.md'` is empty and CHANGELOG.md gained exactly the two entries. The run left local `extension/*` branches that refused the next add; fixed here

## Requirement Traceability

| Requirement | Tasks | Test or check |
|---|---|---|
| REQ-001 | T002, T017 | `Manifest`, `test_extensions_manifest` |
| REQ-002 | T003 | `Paths` |
| REQ-003 | T001, T002 | `Manifest` |
| REQ-004 | T002 | `Manifest` |
| REQ-005 | T008 | `Fetch` |
| REQ-006 | T004, T010 | `PlanAdd`, `Land` |
| REQ-007 | T009, T016 | `Packs` |
| REQ-008 | T004 | `PlanAdd` |
| REQ-009 | T006, T010 | `PlanUpdate`, `Land` |
| REQ-010 | T005, T006 | `Hashes`, `PlanUpdate` |
| REQ-011 | T007, T010 | `PlanRemove`, `Land` |
| REQ-012 | T005, T007 | `Hashes`, `PlanRemove` |
| REQ-013 | T007 | `PlanRemove` |
| REQ-014 | T007 | `PlanRemove` |
| REQ-015 | T011, T018, T020 | `RoundTrip`, live |
| REQ-016 | T005, T013 | `Hashes`, `test_check_setup` |
| REQ-017 | T012 | `List` |
| SEC-001 | T010 | `Land` |
| SEC-002 | T008 | `Fetch` |
| SEC-003 | T008 | `Fetch` |
| SEC-004 | T002 | `Manifest` |
| PRIV-001 | T001 | `Manifest` |
| AC-001 | T019 | live |
| AC-002 | T011, T020 | `RoundTrip`, live |
| AC-003 | T007 | `PlanRemove` |
| AC-004 | T002, T003, T004 | `Manifest`, `Paths`, `PlanAdd` |
| AC-005 | T006 | `PlanUpdate` |
| AC-006 | T008 | `Fetch` |
| AC-007 | T014 | `CoreIsolation` |
| AC-008 | T015 | CI |

## Next

T001.
