---
spec: SPEC-002
status: ready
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

- [ ] T001 The extension's folder, the format's schemas at `131a6e04ef01` with their MIT notice, and a sample factory that passes them
  - Requirements: AC-001, AC-003
  - Depends on: None
  - Verification: `Fixtures`
- [ ] T002 CI installs `pyyaml` and `jsonschema` at fixed versions, and a missing one fails there and skips anywhere else
  - Requirements: Q1, Q2, FS-004
  - Depends on: T001
  - Verification: CI on all four runners, and a run with neither package

## Phase 2: Export

- [ ] T003 A YAML writer for the export's shapes, read back through PyYAML in the test
  - Requirements: NFR-001, REQ-001
  - Depends on: T002
  - Verification: `Writer`
- [ ] T004 `export <dir>`: `factory.yaml`, workers, stages, skills and `x-sanvio`, each refusal, and nothing from outside the tracked files
  - Requirements: REQ-001, REQ-002, REQ-009, REQ-011, PRIV-001, AC-002, AC-007
  - Depends on: T003
  - Verification: `Export`
- [ ] T005 The export passes the pinned schemas, with each harness and on Azure Repos
  - Requirements: AC-001, FS-003
  - Depends on: T001, T004
  - Verification: `Export`
- [ ] T006 `EXPORT-REPORT.md`: each setting's meaning, the defaults, what was left out, and that the loop runs the tests
  - Requirements: REQ-003, FS-002
  - Depends on: T004
  - Verification: `Export`

## Phase 3: Import

- [ ] T007 Read a tree: the three versions, and each refusal before anything is written
  - Requirements: REQ-005, REQ-012, SEC-003, SEC-005, AC-002
  - Depends on: T002
  - Verification: `Read`
- [ ] T008 Carry skills and agent settings onto `import/<name>`, with `.imported` beside a file that differs
  - Requirements: REQ-004, REQ-006, REQ-011, SEC-001, SEC-002, AC-007
  - Depends on: T007
  - Verification: `Import`
- [ ] T009 `IMPORT-REPORT.md`: the commands first, then carried, changed and everything left over, and self-review
  - Requirements: REQ-007, REQ-008, SEC-004, AC-003, AC-004, FS-001, FS-005
  - Depends on: T008
  - Verification: `Import`
- [ ] T010 Start again through `uv` when PyYAML isn't there
  - Requirements: Q1, NFR-001
  - Depends on: T007
  - Verification: `Packages`, and by hand with the Mac's own Python

## Phase 4: Round trip and docs

- [ ] T011 Export then import reproduces `loop.json` and `skills/`
  - Requirements: REQ-010, AC-005
  - Depends on: T005, T009
  - Verification: `RoundTrip`
- [ ] T012 Both directions under 5 seconds on 50 skills
  - Requirements: NFR-002
  - Depends on: T011
  - Verification: `Speed`
- [ ] T013 Warp's 26 public examples, imported by hand
  - Requirements: AC-006
  - Depends on: T009
  - Verification: a run over a copy outside both repos, its numbers recorded here
- [ ] T014 The guide, the README row, the changelogs, and `open-factory` in the skeleton's `known.json`
  - Requirements: none; the changelog rule in AGENTS.md
  - Depends on: T011
  - Verification: `in_skeleton.py`'s own checks, and read
- [ ] T015 An independent review of the diff, its findings fixed
  - Requirements: all
  - Depends on: T014
  - Verification: the findings and what became of each

## Final Verification

- [ ] Acceptance criteria pass
- [ ] Tests pass on Linux, macOS and Windows, in this skeleton and in 2026.12 (CI)
- [ ] Security requirements verified
- [ ] Documentation updated

## Requirement Traceability

| Requirement | Tasks | Status |
|---|---|---|
| REQ-001 | T003, T004 | NOT STARTED |
| REQ-002 | T004 | NOT STARTED |
| REQ-003 | T006 | NOT STARTED |
| REQ-004 | T008 | NOT STARTED |
| REQ-005 | T007 | NOT STARTED |
| REQ-006 | T008 | NOT STARTED |
| REQ-007 | T009 | NOT STARTED |
| REQ-008 | T009 | NOT STARTED |
| REQ-009 | T004 | NOT STARTED |
| REQ-010 | T011 | NOT STARTED |
| REQ-011 | T004, T008 | NOT STARTED |
| REQ-012 | T007 | NOT STARTED |
| SEC-001 | T008 | NOT STARTED |
| SEC-002 | T008 | NOT STARTED |
| SEC-003 | T007 | NOT STARTED |
| SEC-004 | T009 | NOT STARTED |
| SEC-005 | T007 | NOT STARTED |
| PRIV-001 | T004 | NOT STARTED |
| NFR-001 | T003, T010 | NOT STARTED |
| NFR-002 | T012 | NOT STARTED |
| AC-001 | T001, T005 | NOT STARTED |
| AC-002 | T004, T007 | NOT STARTED |
| AC-003 | T001, T009 | NOT STARTED |
| AC-004 | T009 | NOT STARTED |
| AC-005 | T011 | NOT STARTED |
| AC-006 | T013 | NOT STARTED |
| AC-007 | T004, T008 | NOT STARTED |
