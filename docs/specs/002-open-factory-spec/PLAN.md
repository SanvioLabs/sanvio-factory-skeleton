---
spec: SPEC-002
status: draft
created: 2026-12-17
updated: 2026-12-17
---

# Implementation Plan: SPEC-002

## Specification

Link: [`./SPEC.md`](SPEC.md). Its status when this plan was written: `ready` as of
2026-12-17, at commit `03c7b04` on `spec-002-rulings`. If the spec changes after
this plan is written, this line is how a later reader knows the plan may be
stale.

## Repository Analysis

| Inspected | What it showed |
|---|---|
| `scripts/loop.py` | `DEFAULTS` and `load_config()` hold every setting export maps; `shape_prompt()`, `build_prompt()`, `review_prompt()` hold the three prompts; `split_command()` and `with_json()` already read an agent command line |
| `tests/test_loop.py` | Stand-ins run through Python and temp git repos; `mock.patch.object` on module names is the pattern |
| `.github/workflows/ci.yml` | One job, four platforms, bash, `python -m unittest discover -s tests`, no packages installed |
| `open-factory-spec` `SPEC.md` v0.2.0 and `schemas/*.schema.json` at `b1eb020dfc8d` | `factory.yaml` needs `schemaVersion`, `name`, `repositories` (`owner`, `name`), `workerDefaults` with exactly one of `model` or `harness` (`type`, `model`); exactly one `workerRole: foreman`; a blueprint stage needs `to`, a gate needs `prompt` and `outputs`; edges are a stage name or a list of `{stage, when}`; harness types include `claude-code`, `codex`, `gemini` |
| `factory-components` `blueprints/core/blueprint.yaml` at `b7382dbce167` | The published example for AC-003: `extends`-free graph whose workers are `warp/core/...@^1` references, nested `work` scope, `scoping`, `approval` and `handoff` gates, `review` staffed by the build worker |

## Existing Patterns

- One standard-library script per job in `scripts/`, with a `main(argv)` and
  `argparse` subcommands, as `scripts/loop.py` does.
- Pure functions at module level, tested directly; I/O in a thin layer.
- Platform answers through `loop.on_windows()`, reused by importing `loop`.
- **New dependency, justified:** PyYAML for `import` only (SPEC Q1), loaded
  inside the import path so `export` and the loop never need it. `jsonschema`
  in CI only (Q2). Nothing in the repo reads YAML or validates JSON Schema.

## Architecture Impact

One new script beside the loop. It reads the loop's settings and prompts by
importing `loop`, so the export can't drift from what the loop runs. Nothing in
the loop changes.

Export builds a plain dict and writes it with a small YAML writer for that
dict's shapes (mappings, lists, strings, numbers, booleans, null), quoting
every string, which keeps it standard library. Import reads with PyYAML,
walks the tree, and writes files on a new git branch.

## Files Expected to Change

| File | Change |
|---|---|
| `.github/workflows/ci.yml` | Install pinned `pyyaml` and `jsonschema` before the tests |
| `README.md` | A short *Open Factory Spec* section: the two commands and the reports |
| `CHANGELOG.md` | An entry |

## New Files Expected

| File | Purpose |
|---|---|
| `scripts/factory_spec.py` | `export <dir>` and `import <dir>` |
| `tests/test_factory_spec.py` | The acceptance criteria |
| `tests/fixtures/open-factory-spec/` | The spec's schemas and the `core` blueprint example, pinned by commit with their MIT notice, so tests never fetch |

## Data Model Changes

None identified.

## API and Interface Changes

Two commands: `python3 scripts/factory_spec.py export <dir>` and
`uv run --with pyyaml python scripts/factory_spec.py import <dir>`.

## Infrastructure Changes

None identified.

## Security Considerations

| ID | How |
|---|---|
| SEC-001 | Import commits to `import/<name>` only and never checks out or touches `main`; `IMPORT-REPORT.md` opens with "read every imported skill and prompt before merging" |
| SEC-002 | Import reads files and writes files. It runs no command from the tree, and the code calls `git` only for branch and commit |
| SEC-003 | Import walks the tree with `os.walk(followlinks=False)` and refuses any symlink it finds, before writing anything |
| REQ-009 | `secrets` carry as names; no value field exists in the format, and export reads no environment |
| PRIV-001 | Export reads `loop.json`, `skills/` and `loop.py` only; a test asserts `company/` and `projects/` are never opened |

## Observability

None identified. The two report files are the record.

## The mapping, concretely

Export writes:

- `factory.yaml`: `schemaVersion: "0.2.0"`, `name` from the repo folder,
  `repositories` from `git remote get-url origin`, `codeForges: [github]`,
  `workerDefaults.harness` from `agent` (`claude` → `claude-code`, `codex` →
  `codex`, `gemini` → `gemini`, model from `--model`, else `""`), and a
  `blueprint`: `worker: foreman`, `start.to: shape`, stages `shape` →
  `build` → `review`, `review.to` as `[{stage: build, when: "VERDICT: FIX"},
  {stage: end, when: "VERDICT: PASS and the tests passed"}]`, and a `handoff`
  gate on `review` (`prompt`: the PR is open, a person merges or closes;
  `outputs`: merge or close).
- `workers/foreman/worker.md` (`workerRole: foreman`), `planner`, `builder`,
  `reviewer`, each with its harness from `reader_agent` or `agent`.
- `stages/shape.md`, `stages/build.md`, `stages/review.md` from the loop's
  prompt functions, with the ticket, plan and diff as named inputs.
- `skills/**` copied.
- `x-sanvio`: every `loop.json` key, plus `tests_run_by: loop`.
- `EXPORT-REPORT.md`: each `x-sanvio` key and what it means in Sanvio.

Import reverses what it can and reports the rest, as SPEC's mapping table says.

## Rollout

Behind nothing: two new commands no one runs by accident. Ported to the full
factory after (SPEC Q4), as its own spec.

## Risks

| Risk | Mitigation |
|---|---|
| The hand-written YAML writer emits something PyYAML or the schema reads differently | Round-trip and schema tests on every export the tests make (AC-001, AC-005) |
| A Windows path in a command line | `split_command()` from the loop, already tested on Windows |
| The spec moves to 0.3.0 | Import refuses any other version (REQ-005); a new version is a new spec |
