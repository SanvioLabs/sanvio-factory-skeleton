---
spec: SPEC-002
status: draft
created: 2026-12-17
updated: 2026-12-17
---

# Tasks: SPEC-002

Execution state for this spec. A fresh session resumes from the checkboxes and
the traceability table. Each task: the spec IDs it serves, what it depends on,
and the command that proves it. Test first in every task.

## Phase 1: Fixtures and CI

- [ ] T001 Pin the spec's `schemas/` and the `core` blueprint example under `tests/fixtures/open-factory-spec/` with their source commits and MIT notice
  - Requirements: AC-001, AC-003
  - Depends on: None
  - Verification: `python -m unittest tests.test_factory_spec.Fixtures`
- [ ] T002 CI installs pinned `pyyaml` and `jsonschema`; a test skips with a clear reason where they're missing locally
  - Requirements: Q1, Q2
  - Depends on: None
  - Verification: CI on all four platforms

## Phase 2: Export

- [ ] T003 A YAML writer for the export's shapes, round-tripped through PyYAML in the test
  - Requirements: NFR-001, REQ-001
  - Depends on: T002
  - Verification: `python -m unittest tests.test_factory_spec.Writer`
- [ ] T004 `export <dir>`: `factory.yaml`, workers, stages, skills, `x-sanvio`; refuses a non-empty dir
  - Requirements: REQ-001, REQ-002, REQ-003, REQ-009, PRIV-001
  - Depends on: T003
  - Verification: `python -m unittest tests.test_factory_spec.Export`
- [ ] T005 The export validates against the pinned schemas
  - Requirements: AC-001
  - Depends on: T001, T004
  - Verification: `python -m unittest tests.test_factory_spec.Export.test_the_export_passes_the_specs_schemas`
- [ ] T006 `EXPORT-REPORT.md` lists every `x-sanvio` key with its meaning, including that the loop runs the tests
  - Requirements: REQ-003, FS-002
  - Depends on: T004
  - Verification: `python -m unittest tests.test_factory_spec.Export`

## Phase 3: Import

- [ ] T007 Read a tree: refuse a wrong `schemaVersion` and any symlink before writing
  - Requirements: REQ-005, SEC-003, AC-002
  - Depends on: T002
  - Verification: `python -m unittest tests.test_factory_spec.Import`
- [ ] T008 Carry skills, harness to agent commands, stage prompts; write on `import/<name>`; `.imported` beside a differing file
  - Requirements: REQ-004, REQ-006, SEC-001, SEC-002
  - Depends on: T007
  - Verification: `python -m unittest tests.test_factory_spec.Import`
- [ ] T009 Report every part not carried, and self-review
  - Requirements: REQ-007, REQ-008, AC-003, AC-004, FS-001
  - Depends on: T008
  - Verification: `python -m unittest tests.test_factory_spec.Import`

## Phase 4: Round trip and docs

- [ ] T010 Export then import reproduces `loop.json` and `skills/`
  - Requirements: REQ-010, AC-005
  - Depends on: T005, T009
  - Verification: `python -m unittest tests.test_factory_spec.RoundTrip`
- [ ] T011 README section and CHANGELOG entry
  - Requirements: none; the changelog rule in AGENTS.md
  - Depends on: T010
  - Verification: read
- [ ] T012 NFR-002: both directions under 5 seconds on 50 skills
  - Requirements: NFR-002
  - Depends on: T010
  - Verification: `python -m unittest tests.test_factory_spec.Speed`

## Final Verification

- [ ] Acceptance criteria pass
- [ ] Unit tests pass on Linux, macOS and Windows (CI)
- [ ] Security requirements verified
- [ ] Documentation updated
- [ ] Independent review completed

## Requirement Traceability

| ID | Tasks |
|---|---|
| REQ-001 | T003, T004 |
| REQ-002 | T004 |
| REQ-003 | T004, T006 |
| REQ-004 | T008 |
| REQ-005 | T007 |
| REQ-006 | T008 |
| REQ-007 | T009 |
| REQ-008 | T009 |
| REQ-009 | T004 |
| REQ-010 | T010 |
| SEC-001 | T008 |
| SEC-002 | T008 |
| SEC-003 | T007 |
| PRIV-001 | T004 |
| NFR-001 | T003 |
| NFR-002 | T012 |

## Verification Evidence

None yet.
