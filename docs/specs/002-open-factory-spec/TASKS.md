---
spec: SPEC-002
status: in-progress
created: 2026-12-17
updated: 2026-12-25
---

# Tasks: SPEC-002

Execution state for this spec. A fresh session resumes from the checkboxes and
the traceability table. Each task: the spec IDs it serves, what it depends on,
and the command that proves it. Test first in every task.

The tests live in the extensions repo and run inside a skeleton:
`python3 tests/in_skeleton.py <a skeleton clone> open-factory`.

## Phase 1: Fixtures and CI

- [x] T001 The extension's folder, the format's schemas at `131a6e04ef01` with their MIT notice, and a sample factory that passes them
  - Requirements: AC-001, AC-003
  - Depends on: None
  - Verification: `Fixtures`
- [x] T002 CI installs `pyyaml` and `jsonschema` at fixed versions, and a missing one fails there and skips anywhere else
  - Requirements: Q1, Q2, FS-004
  - Depends on: T001
  - Verification: CI on all four runners, and a run with neither package

## Phase 2: Export

- [x] T003 A YAML writer for the export's shapes, read back through PyYAML in the test
  - Requirements: NFR-001, REQ-001
  - Depends on: T002
  - Verification: `Writer`
- [x] T004 `export <dir>`: `factory.yaml`, workers, stages, skills and `x-sanvio`, each refusal, and nothing from outside the tracked files
  - Requirements: REQ-001, REQ-002, REQ-009, REQ-011, PRIV-001, AC-002, AC-007
  - Depends on: T003
  - Verification: `Export`
- [x] T005 The export passes the pinned schemas, with each harness and on Azure Repos
  - Requirements: AC-001, FS-003
  - Depends on: T001, T004
  - Verification: `Export`
- [x] T006 `EXPORT-REPORT.md`: each setting's meaning, the defaults, what was left out, and that the loop runs the tests
  - Requirements: REQ-003, FS-002
  - Depends on: T004
  - Verification: `Export`

## Phase 3: Import

- [x] T007 Read a tree: the three versions, and each refusal before anything is written
  - Requirements: REQ-005, REQ-012, SEC-003, SEC-005, AC-002
  - Depends on: T002
  - Verification: `Read`
- [x] T008 Carry skills and agent settings onto `import/<name>`, with `.imported` beside a file that differs
  - Requirements: REQ-004, REQ-006, REQ-011, SEC-001, SEC-002, AC-007
  - Depends on: T007
  - Verification: `Import`
- [x] T009 `IMPORT-REPORT.md`: the commands first, then carried, changed and everything left over, and self-review
  - Requirements: REQ-007, REQ-008, SEC-004, AC-003, AC-004, FS-001, FS-005
  - Depends on: T008
  - Verification: `Import`
- [x] T010 Start again through `uv` when PyYAML isn't there
  - Requirements: Q1, NFR-001
  - Depends on: T007
  - Verification: `Packages`, and by hand with the Mac's own Python

## Phase 4: Round trip and docs

- [x] T011 Export then import reproduces `loop.json` and `skills/`
  - Requirements: REQ-010, AC-005
  - Depends on: T005, T009
  - Verification: `RoundTrip`
- [x] T012 Both directions under 5 seconds on 50 skills
  - Requirements: NFR-002
  - Depends on: T011
  - Verification: `Export` and `RoundTrip`, one timed test each
- [x] T013 Warp's 26 public examples, imported by hand
  - Requirements: AC-006
  - Depends on: T009
  - Verification: a run over a copy outside both repos. 2026-12-25, at `3701a87`: 26 of 26 imported, and every file and top-level setting was in the report. Four of the six other public factories import too; the other two are `0.1`, which this refuses
- [ ] T014 The guide, the README row, the changelogs, and `open-factory` in the skeleton's `known.json`
  - Requirements: none; the changelog rule in AGENTS.md
  - Depends on: T011
  - Verification: `in_skeleton.py`'s own checks, and read
  - Open: the by-name entry is its own pull request, and waits for the extensions release
- [x] T015 An independent review of the diff, its findings fixed
  - Requirements: all
  - Depends on: T014
  - Verification: 2026-12-25, 12 findings, all reproduced, 3 of them high. All 12 are fixed, each with a test:
    1. (High) A `uv.toml` in the tree could supply its own PyYAML, and run. `uv` now starts in the factory's folder; the attack was tried again and did nothing
    2. (High) A skill folder that differed from yours only in case was lost, and reported as carried. It's now the same place, and a file git didn't take stops the import
    3. (High) Settings that aren't commands, such as empty tests, weren't in the report. Every setting is now
    4. A failed checkout, or a broken uncommitted `loop.json`, left the branch behind, and a console that couldn't print a character ended in a traceback
    5. The default harness was reported as used when no worker leaned on it
    6. One worker building and reviewing, and `tests_run_by`, went unsaid for an export
    7. Git's settings could change a skill's contents unsaid
    8. Credential-shaped text in a setting was copied into the report
    9. A small file could unfold into a huge one
    10. Some odd values ended in a traceback
    11. The export wrote two kinds of key it couldn't read back, and took `python3 -m` for a model
    12. Uncommitted changes were exported unsaid

    The same reviewer replayed all 12 on the fixed code: 11 held, and the seventh had a way round it. It found 7
    smaller problems, 2 of them medium: a disguised spelling of `.gitattributes` got through, and Windows line endings
    made an import too slow. All 7 are fixed, each with a test.
    A third check found the accented-name fix didn't hold, and one more small problem; both are fixed, and the
    reviewer's own steps now pass

## Final Verification

- [ ] Acceptance criteria pass
- [ ] Tests pass on Linux, macOS and Windows, in this skeleton and in 2026.12 (CI)
- [ ] Security requirements verified
- [ ] Documentation updated

## Requirement Traceability

| Requirement | Tasks | Status |
|---|---|---|
| REQ-001 | T003, T004 | BUILT, not merged |
| REQ-002 | T004 | BUILT, not merged |
| REQ-003 | T006 | BUILT, not merged |
| REQ-004 | T008 | BUILT, not merged |
| REQ-005 | T007 | BUILT, not merged |
| REQ-006 | T008 | BUILT, not merged |
| REQ-007 | T009 | BUILT, not merged |
| REQ-008 | T009 | BUILT, not merged |
| REQ-009 | T004 | BUILT, not merged |
| REQ-010 | T011 | BUILT, not merged |
| REQ-011 | T004, T008 | BUILT, not merged |
| REQ-012 | T007 | BUILT, not merged |
| SEC-001 | T008 | BUILT, not merged |
| SEC-002 | T008 | BUILT, not merged |
| SEC-003 | T007 | BUILT, not merged |
| SEC-004 | T009 | BUILT, not merged |
| SEC-005 | T007 | BUILT, not merged |
| PRIV-001 | T004 | BUILT, not merged |
| NFR-001 | T003, T010 | BUILT, not merged |
| NFR-002 | T012 | BUILT, not merged |
| AC-001 | T001, T005 | BUILT, not merged |
| AC-002 | T004, T007 | BUILT, not merged |
| AC-003 | T001, T009 | BUILT, not merged |
| AC-004 | T009 | BUILT, not merged |
| AC-005 | T011 | BUILT, not merged |
| AC-006 | T013 | BUILT, not merged |
| AC-007 | T004, T008 | BUILT, not merged |
