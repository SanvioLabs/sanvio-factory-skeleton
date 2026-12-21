---
id: SPEC-004
status: draft
created: 2026-12-21
updated: 2026-12-21
owner: Pat
---

# SPEC-004: Projects, an extension that runs the loop on the repos in projects/

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension, `projects`, that lets the loop work a code repo cloned under
`projects/` as well as the factory's own: that repo's issues, its pull
requests and its tests, with the factory's rules in every prompt and the
loop's state kept in the factory. Each project runs as its own loop, beside
the factory's. The core loop gains one seam to make that possible, and reads
nothing new.

## Problem

`projects/README.md` already tells people to clone their code repos into
`projects/`, so one set of rules, skills and gates covers all of them. But the
loop only works the factory's own repo: it reads `loop.json` and keeps
`.loop/` at the repo it was started in, and its build agent finds `AGENTS.md`
in its checkout. Pointed at a project, it would put `.loop/` in the project,
take the project's `loop.json` as a complete set of settings, and start agents
in a checkout that holds none of the factory's rules.

Sanvio Factory does this with `--project` inside its own loop, which is about
13,700 lines. The skeleton keeps that out of its core (SPEC-001's line
budget) and adds it as an extension, the second after `workflows`.

## Goals

1. `python3 scripts/projects.py run app` works `projects/app`'s ready issues
   and opens pull requests in its repo, never merging.
2. Every agent the loop starts for a project gets the factory's `AGENTS.md`
   first, and the project's own rules can add to it, never loosen it.
3. The project's state (`status.json`, `loop.log`, `issue-N/`, its lock) stays
   in the factory, in `.loop/projects/<name>/`, and nothing but the loop's
   branches and checkouts reaches the project's repo.
4. A project's own `loop.json` can say how to test it and which branch it
   merges to, and nothing that decides what runs or what it spends.
5. `extensions.py remove projects` leaves the factory's own loop exactly as it
   was.

## Non-Goals

- A dashboard of every loop. `projects.py list` prints each project's state; a
  pane is later work.
- Code hosts other than GitHub, and trackers other than GitHub Issues.
- Running several projects in one process. Each is a process of its own.
- Changing how a person works in a project by hand (`projects/README.md`).

## Affected Areas

```
Affected:
- this repo (core): scripts/loop.py gains the seam in REQ-001; its tests
- this repo: known.json lists projects
- SanvioLabs/sanvio-factory-extensions (new, public, MIT): the extension's
  source, projects/extension.json, scripts/projects.py, tests/test_projects.py,
  docs/projects.md
- a factory that adds it: scripts/projects.py, tests/test_projects.py,
  docs/projects.md, a row in AGENTS.md's Skills table, a README row
```

## User Stories

| ID | Story |
|---|---|
| US-001 | As a factory owner with two code repos, I want the loop to work both, so that one factory's rules cover all my code. |
| US-002 | As the person who owns a project's repo, I want to set how it's tested without being able to change what the loop runs or spends, so that anyone who can merge there can't widen the loop. |
| US-003 | As a factory owner, I want to stop one project's loop without stopping the others. |

## Terms

| Term | Means |
|---|---|
| **Project** | A folder directly under `projects/` that is a git clone of its own, with `origin` on github.com |
| **Project settings** | The keys a project's own `loop.json` may set (REQ-006) |
| **State folder** | Where a loop keeps `status.json`, `loop.log`, `issue-N/`, `lessons.md` and its lock: `.loop/` for the factory, `.loop/projects/<name>/` for a project |
| **Preamble** | Text the loop puts at the head of every agent's prompt |

## How it works

```
your-factory/
├── loop.json                  the factory's settings, and a "projects" block per project
├── scripts/
│   ├── loop.py                core, with the seam: repo, state folder, preamble
│   └── projects.py          + projects: run, stop, list
├── .loop/
│   ├── loop.log               the factory's own loop
│   └── projects/
│       ├── app/               app's state: status.json, loop.log, issue-N/, lock
│       └── billing/
└── projects/
    ├── app/                   a clone; gets only loop/issue-N branches
    │   └── loop.json          test_command, base, labels, test_timeout only
    └── billing/
```

`projects.py run app` checks the folder, reads the settings in REQ-005's
order, builds the preamble from the factory's `AGENTS.md` and the project's
own rules file, and starts the core loop on `projects/app` with
`.loop/projects/app/` as its state folder. Everything after that is the core
loop, unchanged: discover, shape, build, validate, scale.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Ubiquitous | The core loop shall take, as arguments, the repo it works, its state folder and a preamble. Each defaults to what it uses today: the factory's root, `.loop/` there, and no preamble. The core shall read no file the extension adds. |
| REQ-002 | Ubiquitous | Where a preamble is given, every prompt the loop sends (shape, build, review) shall start with it. |
| REQ-003 | Event-Driven | When `projects.py run <name>` is run, it shall start the core loop on `projects/<name>`, with `.loop/projects/<name>/` as the state folder, and `--once`, `--issue N` and `--dry-run` passed through. |
| REQ-004 | Unwanted | If `<name>` isn't a folder directly under `projects/`, isn't a git clone of its own, or its `origin` isn't on github.com, then `projects.py` shall refuse in one line and exit 1, before anything runs. |
| REQ-005 | Ubiquitous | A project's settings shall be, in order: the core defaults, the factory's `loop.json` (its `projects` key left out), the factory's `projects.<name>` block, then the project's own `loop.json` for the keys REQ-006 allows. |
| REQ-006 | Unwanted | If a project's own `loop.json` sets any key but `test_command`, `test_timeout`, `base`, `ready_label` and `blocked_label`, then `projects.py` shall refuse in one line naming the key, and exit 1. |
| REQ-007 | Ubiquitous | The preamble shall be the factory's `AGENTS.md`, then a line saying the project's own rules add to it and never loosen it, then the project's `AGENTS.md` or, if it has none, its `CLAUDE.md`. |
| REQ-008 | Ubiquitous | A project's build checkouts shall go in `~/.sanvio-loop/<factory>/<name>/` unless `worktree_dir` says otherwise. |
| REQ-009 | Event-Driven | When `projects.py stop <name>` is run, that project's loop shall stop at its next step, and no other loop shall. |
| REQ-010 | Event-Driven | When `projects.py list` is run, it shall print one line per project: its name, whether its loop is running, the issue it's on, and how many are waiting. |
| REQ-011 | Ubiquitous | Two projects' loops, and the factory's own, shall run at once without sharing a lock, a log or a status file. |
| REQ-012 | Ubiquitous | `projects` shall be an extension under SPEC-003, published from `SanvioLabs/sanvio-factory-extensions`, listed in `extensions/known.json`, and added and removed as a pull request. |
| REQ-013 | Unwanted | If a project's own `loop.json` has no `test_command`, then `projects.py` shall refuse in one line and exit 1. An empty `test_command` is allowed, and skips the tests as the core does. |

## Acceptance Criteria

| ID | Requirements | Criterion | Check |
|---|---|---|---|
| AC-001 | REQ-001, REQ-002 | With no arguments, the core loop behaves byte for byte as today: the existing tests pass unchanged, and `CoreIsolation` still finds no `factory.json` read | `tests/test_loop.py`, `tests/test_extensions.py` |
| AC-002 | REQ-003, REQ-011 | A stand-in project's ready issue goes through the five steps to a pull request in the project's repo, with its log in `.loop/projects/<name>/` and nothing new in the factory's `.loop/loop.log` | `tests/test_projects.py` |
| AC-003 | REQ-004, REQ-006, REQ-013 | Each refusal in REQ-004 and REQ-006 prints one line and exits 1, with nothing written | `tests/test_projects.py` |
| AC-004 | REQ-005 | A key set at each of the four levels lands with the right one winning, and a key the project leaves out is the default, not the factory's | `tests/test_projects.py` |
| AC-005 | REQ-007 | Every prompt a stand-in agent receives starts with the factory's `AGENTS.md`, and includes the project's own rules after the line in REQ-007 | `tests/test_projects.py` |
| AC-006 | REQ-012 | `extensions.py add projects` then `remove projects` in a sandbox factory leaves its tree as before, apart from `CHANGELOG.md` | the sandbox, as SPEC-003's T019 and T020 were |

## Forbidden Shortcuts

- Copying `loop.py` into the extension, or patching it at install time.
- A project setting read from anywhere but the five allowed keys.
- Writing `.loop/` or any harness file into a project's clone.

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | A project's repo can't widen the loop: its `loop.json` can't set the agent, the reader, a budget, rounds or the checkout folder (REQ-006). A project's rules can add to the factory's, never replace them (REQ-007). |
| SEC-002 | `projects.py` takes a name, not a path: a name with `/`, `\`, `..` or that resolves outside `projects/` is refused (REQ-004). |

## Privacy and Compliance Requirements

None beyond the core's: a project's state stays on the machine that runs it,
in the factory's `.loop/`, which git ignores.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | The core seam adds no more than 40 lines to `scripts/loop.py`, which stays under SPEC-001's 1,500. |
| NFR-002 | Standard library only, Python 3.9+, on Linux, macOS and Windows, as the core. |

## Constraints

- The core never reads `factory.json` or anything an extension placed
  (SPEC-003, `CoreIsolation`).
- The settings split matches Sanvio Factory's `--project`, so a person who
  knows one knows the other.

## Dependencies

- SPEC-003, extensions: `add`, `remove`, `known.json`.
- A new public repo, `SanvioLabs/sanvio-factory-extensions`, MIT, created when
  this is built. It runs `check-outbound` before its first release, as the
  skeleton did.

## Out of Scope

- A loop pane or dashboard across projects.
- Projects on Azure Repos, GitLab or a Jira tracker.

## Open Questions

Every question is answered (Pat, 2026-12-21). `ready` is Pat's to set.

- [x] Q1. **Where does the extension's source live?** In a new public repo,
  `SanvioLabs/sanvio-factory-extensions`, MIT, for extensions written for the
  skeleton (REQ-012). `workflows` stays where it is, published from
  `SanvioLabs/sanvio-factory`, whose files it is.
- [x] Q2. **One process per project, or one that works them all?** One per
  project, each with its own lock, log and status (REQ-011).
- [x] Q3. **Which keys may a project's own `loop.json` set?** `test_command`,
  `test_timeout`, `base`, `ready_label`, `blocked_label`; any other is
  refused (REQ-006).
- [x] Q4. **Must a project's `loop.json` set `test_command`?** Yes, and `""`
  is allowed to skip tests (REQ-013).
