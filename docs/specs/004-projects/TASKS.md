---
spec: SPEC-004
status: complete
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

- [x] T004 Create the repo public, MIT, with README, SECURITY.md, CI that checks out the skeleton at a pinned commit; branch protection on `main`
  - Requirements: REQ-012
  - Depends on: T003, released to the skeleton's `main`
  - Verification: `gh repo view SanvioLabs/sanvio-factory-extensions --json visibility,licenseInfo`
  - Evidence: 2026-12-21, created public, MIT, CI on four runners against the skeleton at 5ddb26f; main and staging protected (four required checks, linear history on main); private vulnerability reporting on
- [x] T005 `projects.py`: the name check and the folder, clone and github.com checks
  - Requirements: REQ-004, SEC-002, AC-003
  - Depends on: T004
  - Verification: `python3 -m unittest tests.test_projects -k refuses`
  - Evidence: 2026-12-21, `tests.test_projects` Refuses: name, folder, clone and github.com refusals pass
- [x] T006 The settings: four levels in order, the five allowed keys, `test_command` required
  - Requirements: REQ-005, REQ-006, REQ-013, SEC-001, AC-003, AC-004
  - Depends on: T005
  - Verification: `python3 -m unittest tests.test_projects -k settings`
  - Evidence: 2026-12-21, Settings and Refuses: order, five keys, test_command required, values checked (a `base` that starts with `-`, a null timeout); a mutation dropping the key check fails the suite
- [x] T007 The preamble: factory `AGENTS.md`, the add-never-loosen line, the project's `AGENTS.md` or `CLAUDE.md`
  - Requirements: REQ-007, AC-005
  - Depends on: T005
  - Verification: `python3 -m unittest tests.test_projects -k preamble`
  - Evidence: 2026-12-21, Preamble: factory rules first; a symlinked AGENTS.md or CLAUDE.md is refused (CISO review)
- [x] T008 `run`: the core loop on the project, state in `.loop/projects/<name>/`, checkouts in `~/.sanvio-loop/<factory>/<name>/`, flags passed through
  - Requirements: REQ-003, REQ-008, REQ-011, AC-002
  - Depends on: T006, T007
  - Verification: `python3 -m unittest tests.test_projects -k run`
  - Evidence: 2026-12-21, Run: a stand-in project's issue reaches a pull request with its log in `.loop/projects/app/` and none in the factory's
- [x] T009 `stop <name>` and `list`
  - Requirements: REQ-009, REQ-010
  - Depends on: T008
  - Verification: `python3 -m unittest tests.test_projects -k "stop or list"`
  - Evidence: 2026-12-21, StopAndList: stop touches only that project; list prints labelled lines and carries on past an unreadable status
- [x] T010 `projects/extension.json`, `docs/projects.md`; `check-outbound` on the repo before its first release
  - Requirements: REQ-012
  - Depends on: T009
  - Verification: `python3 -m unittest tests.test_projects` in the repo's CI
  - Evidence: 2026-12-21, check-outbound: mechanical sweep clean (two reserved example.* addresses only), six reviews read and every finding fixed; CI green on all four runners (extensions #1, #2); `extensions.py add projects --from ... --path projects --dry-run` plans the three files

## Phase 3: Listed and tried (this repo and the sandbox)

- [x] T011 `known.json` lists `projects`; README's Extensions names it
  - Requirements: REQ-012
  - Depends on: T010
  - Verification: `python3 -m unittest tests.test_extensions`
  - Evidence: 2026-12-21, skeleton #23: known.json lists projects; `tests.test_extensions` passes with exactly the two public sources
- [x] T012 In the sandbox: `add projects`, run one project issue to a pull request, `remove projects`, the tree as before apart from `CHANGELOG.md`
  - Requirements: AC-002, AC-006, Goal 5
  - Depends on: T011
  - Verification: the sandbox PRs, and `git diff <before> HEAD -- . ':!CHANGELOG.md'` empty
  - Evidence: 2026-12-21, sandbox #20 (add, by `--from`), a private throwaway app repo cloned to projects/app, `projects.py run app --once --issue 1`: five steps, 1 round, PR opened in the app repo, state only in `.loop/projects/app/`, the factory's loop.log untouched, checkout in `~/.sanvio-loop/skeleton-sandbox/app`; sandbox #21 (remove): `git diff <before add> HEAD -- . ':!CHANGELOG.md'` empty. Found the PR body naming `.loop/issue-1/`; fixed in skeleton #24

## Final Verification

- [x] Acceptance criteria pass
- [x] Unit tests pass, here and in the extensions repo
- [x] Security requirements verified
- [x] Documentation updated

- [x] Independent review: 2026-12-21, a correctness reviewer (probe) found one HIGH (projects sharing a checkout when the factory sets `worktree_dir`), one MEDIUM (`list` trusting a stale `running`) and five LOW; all fixed with tests in sanvio-factory-extensions #3 and skeleton #28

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
