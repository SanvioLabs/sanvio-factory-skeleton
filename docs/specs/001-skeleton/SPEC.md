---
id: SPEC-001
status: in-progress
created: 2026-12-17
updated: 2026-12-27
owner: Pat
---

# SPEC-001: The skeleton factory

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

The smallest Sanvio Factory that takes a labelled issue to a reviewed pull
request, plus a way for a factory to take Sanvio's later improvements as
pinned, versioned extensions instead of a copy merged back by hand. It is for a
team starting out, and for every existing copy that needs updates it can read
before they land.

## Problem

Sanvio Factory is taken by copying the whole repository. A copy then adapts its
own files, and the `factory-updates` skill brings upstream changes back commit
by commit, flagging each one that touches an adapted file. That was cheap while
the factory was small. It isn't now:

| | 2026-10-09 | 2026-12-16 |
|---|---|---|
| Tracked files in sanvio-factory | 97 | 925 |
| Lines in `scripts/loop.py` | 475 | 13,710 |

A team that wants tickets in and reviewed pull requests out now starts from
925 files, and each copy carries all of them into every future merge. The
lightweight loop spec in sanvio-factory (`docs/specs/lightweight-loop.md`)
promised "one standard-library file, small enough to read in one sitting". The
loop no longer is.

## Goals

1. A factory built from this repo takes a `loop-ready` issue to a pull request
   through plan, build, test and a fresh review, and nothing else is required
   to do that.
2. The loop is one standard-library Python file that a person can read in one
   sitting, under a line budget of 1,500 lines (Q3).
3. Anything beyond the core is an extension a factory switches on by name at a
   pinned version.
4. One pin fixes every part a factory runs. A factory's behaviour changes only
   when a commit in the factory's own repo changes it.
5. Nothing is fetched from Sanvio while a factory runs. An update arrives as a
   pull request into the factory's repo.
6. The layout of the files is Sanvio Factory's own, so an existing copy can
   move to the skeleton without renaming its files.

## Non-Goals

- The Open Factory Spec format, or any other vendor's factory format. Ruled out
  by Pat, 2026-12-17, because customers already have Sanvio Factory's layout.
  An importer or exporter is possible later if a buyer asks.
- A hosted service, a registry Sanvio runs, or anything that resolves a
  component over the network while a run is in progress.
- Merging by default. A person merges unless the owner turns on `auto_merge`,
  which is an extension, not core.
- Running many projects or many issues at once in core.

## Affected Areas

```
Affected:
- this repo: the loop, the harness files, the extension manifest, the update path
- SanvioLabs/sanvio-factory: becomes a consumer of this repo (see Open Questions)
- existing copies of Sanvio Factory: their move onto the skeleton
```

## User Stories

| ID | Story |
|---|---|
| US-001 | As a team lead starting out, I want the smallest factory that turns issues into reviewed pull requests, so that I can read all of it before I trust it. |
| US-002 | As the owner of an existing factory, I want Sanvio's improvements as a pull request I review, so that nothing changes my factory without a commit I approved. |
| US-003 | As the owner of a factory, I want to switch a capability on or off by name at a version I choose, so that I carry only what I use. |
| US-004 | As a customer leaving Sanvio, I want everything my factory runs to be in my own repo, so that it keeps working without Sanvio. |

## Requirements

### The core loop

The core keeps the sixteen requirements of sanvio-factory's lightweight loop
spec (`docs/specs/lightweight-loop.md`, REQ-001 to REQ-016, 2026-10-09). They
are restated here so this spec stands alone.

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Event-Driven | When `run` starts and no other loop holds the lock, the loop shall take the lowest-numbered open issue labelled `ready_label` that does not carry `blocked_label` and is unassigned or assigned to the signed-in user. |
| REQ-002 | Event-Driven | When an issue is taken, the loop shall write `ticket.md`, then a fresh reader agent's plan to `plan.md`, under `.loop/issue-N/`. |
| REQ-003 | Event-Driven | When a plan exists, the loop shall build in a git worktree on `loop/issue-N`, started from `origin/<base>`, outside the clone, using a fresh agent session whose prompt carries the plan and, after a failed round, the last review and test output. |
| REQ-004 | Event-Driven | When a round is built, the loop shall run `test_command` itself in the worktree and save its output, then run a fresh reader agent on the plan, the whole diff and that output. If Git can't give the diff, or it is over 100,000 characters, the loop shall block the issue before the reviewer runs. |
| REQ-005 | Ubiquitous | The loop shall count a round as passed only when any configured tests pass, the reviewer exits 0 and the last `VERDICT:` line of the review is PASS. A reviewer that exits 0 without a verdict counts as FIX. If the reviewer exits nonzero, the verdict stays unknown and REQ-007 applies. |
| REQ-006 | Unwanted | If the reader agent leaves uncommitted changes in the worktree, then the loop shall discard them and log it. |
| REQ-007 | Unwanted | If a round fails `max_rounds` times, or an agent exits non-zero, then the loop shall remove `ready_label`, add `blocked_label`, append a lesson and log BLOCKED. Once the tracker confirms the label changes, the loop shall go on to the next issue if the queue policy allows it. |
| REQ-008 | Event-Driven | When a round passes, the loop shall push the branch, open a pull request against `base` without merging it, remove `ready_label`, and append a lesson if it took more than one round. |
| REQ-009 | Ubiquitous | The loop shall append one line per event to `.loop/loop.log` as `time LEVEL #issue STEP detail`, leaving out events below `log_level` (level added 2026-12-24), and shall write no agent output or credential to it at any level. |
| REQ-010 | Ubiquitous | The loop shall write each lesson to `.loop/lessons.md` as a heading, **What went wrong** and **What should have happened**, the shape the `learn` skill reads. |
| REQ-011 | Unwanted | If another live process holds `.loop/lock`, then `run` shall refuse and exit 1. A lock whose process is gone is replaced. |
| REQ-012 | Event-Driven | When `stop` is run, a running loop shall end at its next step and log STOPPED. |
| REQ-013 | Optional | Where `--dry-run`, `--once` or `--issue N` is given, the loop shall only name the issue it would take, take one issue, or take only that issue. |
| REQ-014 | Ubiquitous | The loop shall read its settings from `loop.json` at the repo root, each key defaulting when absent. |
| REQ-015 | Unwanted | If the issue is no longer open when a round passes, then the loop shall not push or open a pull request, and shall log that it skipped. |
| REQ-016 | Event-Driven | When the loop opens a pull request, its body shall say `Closes #N` for a local issue or name the tracker and item when the tracker and code host differ, and the loop shall comment the link and the round count on the issue. When it blocks an issue, it shall comment the reason and how to put it back. |

### Added to core

| ID | Pattern | Requirement |
|---|---|---|
| REQ-017 | Unwanted | If an issue's reported agent cost is over `max_issue_cost_usd`, then the loop shall start no further agent for it and block it as in REQ-007. A loop that can spend without a ceiling isn't safe to hand anyone. Built 2026-12-17. |
| REQ-018 | Unwanted | If `scripts/check_setup.py` finds `core.hooksPath` unset, or finds the base branch does not require the factory's CI check before a merge, then it shall report FAIL and name the command that fixes it. Built 2026-12-17. Amended 2026-12-19 (Pat: make the pre-commit hook optional): with `"pre_commit": false` in `loop.json`, an unset hooks path is a WARN, and CI runs the hook over every tracked file. |

### Extensions and pins

| ID | Pattern | Requirement |
|---|---|---|
| REQ-019 | Ubiquitous | A factory shall declare each extension it uses by name and exact version in one manifest at its root. A version range shall be refused. |
| REQ-020 | Ubiquitous | The manifest shall pin the core and every extension, and every part an extension depends on, so that one file fixes everything the factory runs. |
| REQ-021 | Ubiquitous | Every file a run reads shall be in the factory's own repo. The loop shall open no network connection to fetch a part of the factory. |
| REQ-022 | Event-Driven | When an update is asked for, the update path shall open a pull request in the factory's repo that changes the pins and the files they bring, with each upstream change listed, and shall change nothing until that pull request is merged. |
| REQ-023 | Unwanted | If an update would change a file the factory has adapted, then the update pull request shall name that file and leave the factory's version in place for a person to reconcile. |
| REQ-024 | Optional | Where an extension is switched off, the factory shall run with none of its files read, and removing the extension shall leave the core passing its tests. |

## Acceptance Criteria

| ID | Requirement | Criteria | Verification |
|---|---|---|---|
| AC-001 | REQ-001 to REQ-016 | The lightweight loop's acceptance tests pass against the skeleton's loop | the ported `tests/test_loop.py` cases, by name |
| AC-002 | REQ-017 | An issue whose stand-in agent reports cost over the cap is blocked between agents | `test_an_issue_over_its_cost_budget_is_blocked_before_the_next_agent` |
| AC-003 | REQ-018 | `check_setup.py` reports FAIL on a repo with no hooks path, and on a base branch with no required check | `tests/test_check_setup.py` |
| AC-004 | REQ-019, REQ-020 | A manifest with a range, or with a part missing its pin, is refused before any agent starts | a unit test |
| AC-005 | REQ-021 | A run in a sandbox with no network beyond the agent and `gh` completes with every part read from the repo | a live run, recorded |
| AC-006 | REQ-022, REQ-023 | An update against a factory with one adapted file opens a pull request that names that file and leaves it unchanged | a test against a temporary repo |
| AC-007 | REQ-024 | With every extension removed, the core's tests pass | the test suite run on the bare core |
| AC-008 | Goal 2 | The loop file is under the line budget | `test_the_loop_file_stays_under_its_line_limit` |

## Forbidden Shortcuts

| ID | Shortcut | Fakes |
|---|---|---|
| FS-001 | Moving code out of the loop file into imported helpers to meet the line budget while core still needs them | Goal 2 |
| FS-002 | An update that writes files directly and opens a pull request afterwards | REQ-022 |
| FS-003 | Caching a fetched part on disk at run time and calling it "in the repo" | REQ-021 |
| FS-004 | A reviewer that shares the builder's session or context | REQ-004, REQ-005 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | A ticket is an instruction to an agent. The loop acts only on issues carrying `ready_label`, and the README says to label only issues the team wrote or read. |
| SEC-002 | The loop never holds or reads a credential. It runs on the person's own agent and `gh` sign-in. |
| SEC-003 | The reader agent is told not to edit, and any edit it makes is discarded (REQ-006). |
| SEC-004 | An update pull request comes only from the upstream the manifest names. A fork or another URL is refused. |

## Privacy and Compliance Requirements

| ID | Requirement |
|---|---|
| PRIV-001 | Ticket text, the plan, the diff and the test output go to the agent the team configured. The skeleton adds no other destination. |
| PRIV-002 | The log carries issue numbers, step names and counts, never ticket text or agent output. |
| PRIV-003 | Usage reporting to Sanvio, if any, is an extension, off unless switched on, and disclosed in the README. |

## Infrastructure Requirements

None identified for this spec.

## Observability Requirements

| ID | Requirement |
|---|---|
| OBS-001 | The log is the whole interface (REQ-009). The per-issue files are the second: `ticket.md`, `plan.md`, `test-output.txt`, `diff.patch`, and either `review.md` for a completed review or `review-error.txt` if the reviewer failed. |

## Database Requirements

None identified for this spec.

## Evaluation Requirements

None identified for this spec. Whether the skeleton's reviewer catches what the
full factory's does is an Open Question below.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | The loop is one Python file under its line budget, with what isn't the loop itself in small files beside it (`hooks.py`, `logs.py`, `processes.py`, `adapters/`), standard library only, Python 3.9 or newer, needing only `git` and a signed-in `gh`. |
| NFR-002 | Each agent call times out after `agent_timeout` seconds, and the tests after `test_timeout`. A timeout is a failed round, not a hang, and what the tests printed before one goes to the reviewer and the next build. |

## Constraints

- File layout follows Sanvio Factory's (Pat, 2026-12-17).
- Updates are versioned extends with one pin for the whole tree, delivered as
  a pull request (Pat, 2026-12-17).
- Licence is MIT (Pat, 2026-12-17). A part vendored from elsewhere keeps its
  licence and notices.
- No customer names, and no comparisons with other vendors' products, in this
  repo. Citing the source of a format the factory reads is fine.

## Dependencies

- SanvioLabs/sanvio-factory, as the source of the core loop and the skills.
- `git`, `gh`, and one agent tool that takes a prompt on stdin.

## Out of Scope

- Which of sanvio-factory's capabilities become extensions first, beyond the
  core as Q2 settles it.
- A catalog or hosted listing of extensions.

## Open Questions

None open. Pat ruled all six on 2026-12-18, each as recommended. Two of them,
Q1 and Q5, are rulings to wait, so this spec covers the skeleton on its own.
The status stays `draft` until Pat sets it.

- [x] Q1. **Not yet.** sanvio-factory doesn't become a consumer of the
  skeleton for now. Fixes are ported by hand in both, as they have been, and
  the question comes back once the skeleton has run on a real customer repo.
  The factory's loop is about 15 times the skeleton's, so moving it onto the
  skeleton is a rewrite, not a setting.
- [x] Q2. **Core is what the skeleton ships today:** `AGENTS.md` with its
  `CLAUDE.md` pointer, `steering/operating.md`, the reviewer agent,
  `.githooks/`, `gates/`, `check_setup.py`, and the skills `learn` and
  `loop-control`. `create-ticket`, `review-ticket`, `verify-done`,
  `run-gates` and `test-first` are extensions.
- [x] Q3. **The loop file's line budget is 1,500.**
- [x] Q4. **The manifest is a new file, `factory.json`, at the root.**
  `loop.json` keeps the loop's settings; the manifest governs the whole
  harness.
- [x] Q5. **Waits for Q1.** While the factory doesn't consume the skeleton, no
  existing copy moves onto it, so there is no migration path to choose yet.
- [x] Q6. **Public.** Ruled first as public only after `check-outbound`
  passed; the repo went public before that, and Pat ruled on 2026-12-21 that
  it stays public. `check-outbound` ran on `staging` that day, and its
  findings are fixed in the same change as this line.
