---
spec: SPEC-004
status: in-progress
created: 2026-12-21
updated: 2026-12-21
---

# Tasks: SPEC-004

Execution state for this spec. A fresh session resumes from the checkboxes and
the traceability table. Each task: the spec IDs it serves, what it depends on,
and the command that proves it. Test first in every task.

## Phase 1: The core seam (this repo)

- [x] T001 `Loop(root, cfg, state=None, preamble="")`: the state folder holds the lock, log, status, lessons and `issue-N/`; defaults unchanged
  - Requirements: REQ-001, REQ-011, AC-001
  - Depends on: None
  - Verification: `python3 -m unittest tests.test_loop -k state`
  - Evidence: 2026-12-21, `tests.test_loop -k state`: the state-folder test, seen failing first, passes
- [x] T002 `agent()` starts every prompt with the preamble when there is one
  - Requirements: REQ-002, AC-001
  - Depends on: T001
  - Verification: `python3 -m unittest tests.test_loop -k preamble`
  - Evidence: 2026-12-21, `tests.test_loop -k preamble`: both preamble tests, seen failing first, pass
- [x] T003 The whole suite passes unchanged, `CoreIsolation` included, and the seam adds no more than 40 lines
  - Requirements: AC-001, NFR-001
  - Depends on: T002
  - Verification: `python3 -m unittest discover -s tests`
  - Evidence: 2026-12-21, `unittest discover -s tests`: all pass, CoreIsolation included; the seam is 7 lines, loop.py 898

## Phase 2: The extension (SanvioLabs/sanvio-factory-extensions)

- [ ] T004 Create the repo public, MIT, with README, SECURITY.md, CI that checks out the skeleton at a pinned commit; branch protection on `main`
  - Requirements: REQ-012
  - Depends on: T003, released to the skeleton's `main`
  - Verification: `gh repo view SanvioLabs/sanvio-factory-extensions --json visibility,licenseInfo`
- [ ] T005 `projects.py`: the name check and the folder, clone and github.com checks
  - Requirements: REQ-004, SEC-002, AC-003
  - Depends on: T004
  - Verification: `python3 -m unittest tests.test_projects -k refuses`
- [ ] T006 The settings: four levels in order, the five allowed keys, `test_command` required
  - Requirements: REQ-005, REQ-006, REQ-013, SEC-001, AC-003, AC-004
  - Depends on: T005
  - Verification: `python3 -m unittest tests.test_projects -k settings`
- [ ] T007 The preamble: factory `AGENTS.md`, the add-never-loosen line, the project's `AGENTS.md` or `CLAUDE.md`
  - Requirements: REQ-007, AC-005
  - Depends on: T005
  - Verification: `python3 -m unittest tests.test_projects -k preamble`
- [ ] T008 `run`: the core loop on the project, state in `.loop/projects/<name>/`, checkouts in `~/.sanvio-loop/<factory>/<name>/`, flags passed through
  - Requirements: REQ-003, REQ-008, REQ-011, AC-002
  - Depends on: T006, T007
  - Verification: `python3 -m unittest tests.test_projects -k run`
- [ ] T009 `stop <name>` and `list`
  - Requirements: REQ-009, REQ-010
  - Depends on: T008
  - Verification: `python3 -m unittest tests.test_projects -k "stop or list"`
- [ ] T010 `projects/extension.json`, `docs/projects.md`; `check-outbound` on the repo before its first release
  - Requirements: REQ-012
  - Depends on: T009
  - Verification: `python3 -m unittest tests.test_projects` in the repo's CI

## Phase 3: Listed and tried (this repo and the sandbox)

- [ ] T011 `known.json` lists `projects`; README's Extensions names it
  - Requirements: REQ-012
  - Depends on: T010
  - Verification: `python3 -m unittest tests.test_extensions`
- [ ] T012 In the sandbox: `add projects`, run one project issue to a pull request, `remove projects`, the tree as before apart from `CHANGELOG.md`
  - Requirements: AC-002, AC-006, Goal 5
  - Depends on: T011
  - Verification: the sandbox PRs, and `git diff <before> HEAD -- . ':!CHANGELOG.md'` empty

## Final Verification

- [ ] Acceptance criteria pass
- [ ] Unit tests pass, here and in the extensions repo
- [ ] Security requirements verified
- [ ] Documentation updated

## Requirement Traceability

| Requirement | Tasks |
|---|---|
| REQ-001, REQ-002 | T001, T002 |
| REQ-003 | T008 |
| REQ-004 | T005 |
| REQ-005, REQ-006, REQ-013 | T006 |
| REQ-007 | T007 |
| REQ-008 | T008 |
| REQ-009, REQ-010 | T009 |
| REQ-011 | T001, T008 |
| REQ-012 | T004, T010, T011 |
| SEC-001 | T006, T007 |
| SEC-002 | T005 |
| NFR-001 | T003 |
| AC-001 | T001 to T003 |
| AC-002 | T008, T012 |
| AC-003 | T005, T006 |
| AC-004 | T006 |
| AC-005 | T007 |
| AC-006 | T012 |
