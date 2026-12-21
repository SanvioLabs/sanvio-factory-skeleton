---
spec: SPEC-004
status: complete
created: 2026-12-21
updated: 2026-12-21
---

# Implementation Plan: SPEC-004

## Specification

Link: [`./SPEC.md`](SPEC.md). Its status when this plan was written: `ready` as of
2026-12-21, on `spec/004-projects`, after `3e18e6c`.

## Repository Analysis

| Inspected | What it showed |
|---|---|
| `scripts/loop.py` (895 lines) `Loop.__init__` | `self.root` is the repo worked, `self.dir = root / ".loop"` is the state folder; `cfg` defaults to `load_config(root)`. Lock (`self.dir / "lock"`, line 806), `loop.log`, `status.json`, `lessons.md` and `issue-N/` all hang off `self.dir` |
| `Loop.agent()` (line 512) | Every prompt (shape, build, review) goes through it, as stdin. One place to put a preamble |
| `Loop.worktrees()` (line 561) | Checkouts in `worktree_dir`, else `~/.sanvio-loop/<root.name>`. For a project, `projects.py` sets `worktree_dir` to `~/.sanvio-loop/<factory>/<name>` unless the factory set one |
| `Loop.sh()` | Runs `gh` and `git` in `cwd or self.root`, so a `Loop` rooted at a project works that project's GitHub repo with no other change |
| `main()` | Builds `Loop()` with defaults; `stop` writes `self.dir / "STOP"` |
| `tests/test_loop.py` `TestAPass` | Builds `loop.Loop(self.work, self.cfg)` over a temporary repo with stand-in `gh` and agents. The projects tests reuse this harness |
| `tests/test_extensions.py` `CoreIsolation` | Asserts `loop.py` never names `factory.json` and a run opens no socket. Unchanged by the seam |
| `scripts/extensions.py` `Source`, `known.json` | An extension's source is any https repo and folder; `known.json` maps a name to repo, path and ref |

## Existing Patterns

- Settings overlay as in `load_config()`: a dict of defaults updated in order.
- Refusals as one line on stderr and exit 1, as `extensions.py`'s `Refused`.
- Stand-in `gh` and agents written into a temporary folder, as `tests/test_loop.py` does.

## Architecture Impact

The core gains two keyword arguments, `state` and `preamble`, both defaulting
to today's behaviour. Everything project-specific is in `projects.py`, which
imports `loop` and builds `Loop(projects/<name>, cfg, state=.loop/projects/<name>, preamble=...)`.

## Files Expected to Change

| File | Change |
|---|---|
| `scripts/loop.py` | `Loop(root, cfg, state=None, preamble="")`; `agent()` prepends the preamble |
| `tests/test_loop.py` | the seam's tests |
| `extensions/known.json` | `projects` → `SanvioLabs/sanvio-factory-extensions`, folder `projects` |
| `CHANGELOG.md`, `README.md` (Extensions) | the seam, and `projects` |

## New Files Expected

In the new repo `SanvioLabs/sanvio-factory-extensions` (public, MIT):

| File | Purpose |
|---|---|
| `README.md`, `LICENSE`, `SECURITY.md`, `.github/workflows/ci.yml` | the repo's own |
| `projects/extension.json` | files: `scripts/projects.py`, `tests/test_projects.py`, `docs/projects.md`; a row in `AGENTS.md`'s Skills table; `requires` the skeleton commit with the seam |
| `scripts/projects.py` | `run`, `stop`, `list` |
| `tests/test_projects.py` | AC-002 to AC-005, against the skeleton's `loop.py` |
| `docs/projects.md` | how to add a project and what its `loop.json` may set |

## API Changes

`python3 scripts/projects.py run <name> [--once] [--issue N] [--dry-run]`,
`stop <name>`, `list`.

## Data Model Changes

None. A project's `loop.json` is read; the factory's `loop.json` gains an
optional `projects` block.

## Security Impact

- SEC-001: `projects.py` overlays only the five allowed keys from a project and
  refuses any other (REQ-006); the preamble puts the factory's `AGENTS.md`
  first (REQ-007).
- SEC-002: the name is checked with the same rule as `extensions.py`'s names,
  then resolved and required to be a direct child of `projects/`.

## Test Strategy

Test first. The seam's tests go in the skeleton's `tests/test_loop.py`. The
extension's tests run in the new repo's CI against a pinned skeleton checkout,
and in any factory that adds it (copied by `add`, as `workflows`' tests are).

## Rollout Plan

1. The seam, in this repo (phase 1), released to `main`.
2. The new repo created public, with the extension (phase 2), after
   `check-outbound`.
3. `known.json` lists it (phase 3); the sandbox adds and removes it.

## Rollback Plan

Remove `projects` from `known.json`; the seam's defaults leave the core as it was.

## Risks

| Risk | Handling |
|---|---|
| The extension's tests need the skeleton's `loop.py` | Its CI checks out the skeleton at the commit `requires` names |
| A project's `CLAUDE.md` is large | The preamble carries it whole; the agent's own context limit is the bound, as for `AGENTS.md` |
| Creating a public repo | Pat's go on Q1 (2026-12-21); `check-outbound` before its first release |
