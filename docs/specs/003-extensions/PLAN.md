---
spec: SPEC-003
status: draft
created: 2026-12-18
updated: 2026-12-18
---

# Implementation Plan: SPEC-003

## Specification

Link: [`./SPEC.md`](SPEC.md). Its status when this plan was written: `ready` as of
2026-12-18, on `spec-003-extensions`, after `029ef13`. If the spec changes after
this plan is written, this line is how a later reader knows the plan may be
stale. Planning added `examples/` to REQ-002's folders (see *Risks*).

## Repository Analysis

| Inspected | What it showed |
|---|---|
| `scripts/loop.py` (skeleton) | `split_command()`, `on_windows()`, `Loop.sh()` with own process groups; `DEFAULTS["base"]`; nothing reads a manifest, and nothing should (FS-004) |
| `scripts/check_setup.py` | One `check_*()` per line, each returning `(status, line, fix)`; `run()` collects them and exits 1 on any FAIL. REQ-016 is one more check |
| `scripts/README.md`, `skills/README.md`, `AGENTS.md` | Each has one Markdown table with a header and `|---|` row; a new row goes after the last row of that table |
| `tests/test_loop.py` | Temp git repos with a bare `origin`, stand-in `gh` and agent scripts on `PATH` through `GH` and `AGENT` strings; the same stand-ins serve `extensions.py`'s `gh pr create` |
| `.github/workflows/ci.yml` | `python -m unittest discover -s tests` on four platforms, no packages, no network needed by any test |
| sanvio-factory `main` at `3648d519`: `scripts/workflows.py` (156 lines), `check_workflow.py` (416), `check_blueprint.py` (102), `workflow_runs.py` (1,139, imports `log_chain.py`, 126), `workflow_updates.py` (330, imports `workflows`) | The machinery is six standard-library scripts. `bedrock_workflow.py` and `review-pr-workflow` are the factory's PR review, not workflows, and stay out |
| sanvio-factory skills `run-workflow`, `build-workflow`, `check-workflow`, `blueprint-workflow`, `workflow-updates` | One `SKILL.md` each. Between them they link `docs/building-workflows.md`, `examples/blueprints/*.md`, `examples/workflows/*/`, `workflows/` and the six scripts |
| sanvio-factory tests `test_workflows_script.py`, `test_check_workflow.py` (+ `tests/fixtures/check-workflow/`), `test_workflow_updates.py` (imports `stand_ins`), `test_example_workflows.py`, `test_workflow_runs.py` | The first three test only the machinery. `test_workflow_runs.py` asserts on factory-wide files (`.claude/hooks`, `skills/standup`, `steering/data-and-tools.md`, `CHANGELOG.md`), so it can't come along as it is |
| sanvio-factory `examples/workflows/{event-contacts,supplier-terms}/workflow.json` | Each names `"blueprint": "../../blueprints/<name>.md"`. From a copy in `workflows/<name>/` that is `blueprints/<name>.md` at the root, which is where `blueprint-workflow` writes a real one and where the examples' READMEs say to copy theirs. The path is right; the pack has to bring the file |

## Existing Patterns

- One standard-library script per job, `main(argv)` with `argparse`
  subcommands, pure functions at module level, I/O in a thin layer, as
  `loop.py` and `check_setup.py` do.
- `git` and `gh` through `subprocess` with list arguments, never a shell.
- Sanvio Factory's `workflow.json` `source` block (`repo`, `ref`, `path`,
  `commit`) and `workflows.py`'s checks of it (https only, no credentials, a
  40-hex commit). The manifest's source entries use the same shape and the
  same checks.
- Tests: temp repos and stand-ins, no network. A "source repo" in a test is a
  local bare repo reached through a `file://` URL built with
  `Path(...).as_uri()` (a joined string breaks on Windows), which the code
  accepts only when a test sets it (REQ-004 holds `https` for everyone else).

## Architecture Impact

One new script, `scripts/extensions.py`, beside the loop, plus `factory.json`
at the root and `extensions/known.json`. Nothing in `loop.py` changes.
`check_setup.py` gets one check. All three write paths (`add`, `update`,
`remove`) share one shape:

```
read factory.json ─┐
(add/update) clone source at pin into tempdir, no hooks/filters/submodules ─┤
validate extension.json + paths + pins + overwrites ─┤──> plan: files to write/delete, rows, manifest
                                                     └──> refuse, nothing changed
plan ─> git worktree on extension/<op>-<name> from origin/<base> ─> apply ─> commit ─> push ─> gh pr create
```

The plan is a pure function of (the manifest, the source tree, the factory
tree), so every refusal and every adapted-file decision is unit-tested without
git. The worktree keeps the person's own checkout untouched (FS-001).

## Files Expected to Change

| File | Change |
|---|---|
| `scripts/check_setup.py` | `check_extensions()`: every listed file present (FAIL if not), adapted ones noted (REQ-016) |
| `scripts/README.md` | A row for `extensions.py` |
| `README.md` | An *Extensions* section with the picture from the spec, the commands, and uninstalling |
| `AGENTS.md` | One line under its Skills table saying an extension adds its rows there and `remove` takes them out |
| `CHANGELOG.md` | An entry |
| `tests/test_check_setup.py` | The new check |

## New Files Expected

| File | Purpose |
|---|---|
| `scripts/extensions.py` | `add`, `update`, `remove`, `list` |
| `factory.json` | The manifest, empty: `{"extensions": {}}` |
| `extensions/known.json` | `workflows` → sanvio-factory, `extensions/workflows` |
| `extensions/README.md` | What the folder holds and how to add a known source |
| `tests/test_extensions.py` | Every requirement's unit tests and the refusal table |

In sanvio-factory, one PR to `main`:

| File | Purpose |
|---|---|
| `extensions/workflows/extension.json` | The files, rows, the default pack, setup steps |
| `tests/test_extensions_manifest.py` | Every `from` exists; every file the machinery's own code and skills link to is in the list or in core; the listed tests pass in a skeleton-shaped temp tree |

## API Changes

None. `extensions.py`'s command line:

```
extensions.py add <name> [--from <repo> --path <folder>] [--ref <ref>] [--pack <repo>[//<folder>]] [--dry-run]
extensions.py update <name> [--ref <ref>] [--dry-run]
extensions.py remove <name> [--drop-adapted] [--dry-run]
extensions.py list
```

`--dry-run` prints the plan and changes nothing; the live checks use it first.

## Data Model Changes

`factory.json`, as the spec's *Where things land* shows: per extension, its
`source` (`repo`, `path`, `ref`, `commit`), `files` (`to` path → SHA-256),
`rows` (file → the exact row text, so `remove` takes out exactly those), and
`packs` (each with its own `source` and `files`). A file's hash is of its bytes
as written, so a `core.autocrlf` checkout on Windows is compared after
normalising line endings (see *Risks*).

## Infrastructure Changes

None.

## Security Impact

- SEC-002: `git init --bare` a temp repo and `git fetch --depth 1 <url>
  <commit>` into it, with `-c core.hooksPath=<empty temp dir>` and
  `GIT_LFS_SKIP_SMUDGE=1`: there is no working tree, so no checkout happens and
  no `.gitattributes` filter, whether the source's own or one the person's git
  config defines, ever runs. Files are listed with `git ls-tree -r <commit>`
  and read with `git cat-file blob <commit>:<path>`. Submodules are never
  fetched. Nothing from the source is imported or executed. A source host that
  refuses fetching a commit by SHA is fetched by its `ref` and the commit
  checked to be on it.
- SEC-003: `git ls-tree -r` modes refuse `120000` (symlink) and `160000`
  (submodule); `git cat-file -s` refuses anything over 1 MB.
- REQ-002: `to` paths normalised with `posixpath`, refused if absolute, if any
  part is `..`, if the first part isn't an allowed folder, or if it is a core
  file. Checked again against the real path on disk before writing, so a
  symlink already in the factory can't redirect a write.
- SEC-004: `https` only, no `user@` or `user:pass@`, never written into
  `factory.json` or a commit message.

## Privacy Impact

PRIV-001: `extensions/known.json` names only `SanvioLabs/sanvio-factory`, which
is public. A test fails if it names any other `SanvioLabs` repo.

## Observability

Each command prints one line per file it would write or delete and the PR URL.
No log file; the pull request is the record.

## Test Strategy

| Level | What |
|---|---|
| Unit (`tests/test_extensions.py`) | The plan function over in-memory trees: every REQ-002, REQ-004 and REQ-008 refusal, adapted-file handling on update and remove, rows added and removed exactly, `requires` both ways, CRLF-normalised hashes |
| Integration (same file) | A local bare "source" repo and a bare `origin` through `file://`, the stand-in `gh`: `add` opens one PR on `extension/add-x`; after merging it, `remove` returns every file but `CHANGELOG.md` to the pre-`add` commit byte for byte, and `CHANGELOG.md` gained exactly two entries (AC-002 in miniature). AC-006: `GIT_CONFIG_GLOBAL` points at a temp config defining a smudge filter that writes a marker file, the source's `.gitattributes` names it, the source also holds a hook and a script; after `add` the marker doesn't exist |
| Core isolation | `loop.py` opens no socket and reads no `factory.json` (AC-007), by patching `socket.socket` and `open` during a stand-in run |
| Cross-platform | All of the above in CI on four platforms (AC-008) |
| Live | AC-001 and AC-002 in `skeleton-sandbox` with real `gh` and the published `workflows` extension |

## Rollout Plan

1. Skeleton PR to `staging`: `extensions.py`, `factory.json`, `known.json`,
   the check, the tests and docs. Works with any extension; `workflows` isn't
   published yet, so the live check waits.
2. sanvio-factory PR to `main`: `extensions/workflows/extension.json` and its
   test.
3. Live check in `skeleton-sandbox`: `add workflows`, merge, run one workflow
   from the pack, `remove workflows`, merge, `git diff` against the pre-`add`
   commit: empty apart from the two CHANGELOG entries.
4. Promote the skeleton through `release/N`.

## Rollback Plan

Each step is a PR: revert it. A factory that already added an extension can
`remove` it first; `factory.json` is all `remove` needs.

## Risks

| Risk | Handling |
|---|---|
| The build skills link to `examples/`, which REQ-002 didn't allow | Added `examples/` to REQ-002's folders while planning, recorded in the spec. `workflows` places `examples/blueprints/` and `examples/workflows/` as the skills' read-only references, and the default pack places live copies in `workflows/`. The same two examples sit in both places, as in Sanvio Factory |
| A pack item's `"blueprint": "../../blueprints/<name>.md"` points at nothing once copied to `workflows/<name>/` | Changed 2026-12-18 while building: the examples' path already matches the factory's convention, so the factory is left alone. The pack follows it instead: `packs.follow` maps an item key (`blueprint`) to the one folder its file may land in (`blueprints`), and `add` places the file where the path points from the copy, recorded in the pack's `files` so `remove` takes it out. A path leaving that folder or the source repo is refused |
| Tests that come with an extension depend on the source repo's other files | `extension.json` lists only tests that pass in a skeleton-shaped tree; sanvio-factory's `test_extensions_manifest.py` proves it on every factory PR. `test_workflow_runs.py` stays out until it's split |
| A hash differs on Windows only because of line endings | Hash after normalising `\r\n` to `\n`; a test writes a CRLF copy and expects it unadapted |
| `gh pr create` needs the person signed in | Checked before any work, as `check_setup.py` already checks `gh`; refused with the sign-in command |

## Open Questions

None.
