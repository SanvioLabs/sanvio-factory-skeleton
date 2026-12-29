---
spec: SPEC-002
status: ready
created: 2026-12-17
updated: 2026-12-25
---

# Implementation Plan: SPEC-002

Rewritten on 2026-12-25, before anything was built: the format had changed, the
skeleton has extensions now, and Pat ruled Q5 to Q8.

## Specification

Link: [`./SPEC.md`](SPEC.md), as it is in the same change as this plan.

## Repository Analysis

| Inspected | What it showed |
|---|---|
| `scripts/loop.py` on `staging` | `DEFAULTS` has every setting. `shape_prompt()`, `build_prompt()` and `review_prompt()` hold the three prompts, and no setting replaces them. All of it is in 2026.12 too |
| `scripts/extensions.py` | An extension may place files in `docs/`, `scripts/`, `tests/` and five more folders, each up to 1 MB. `land()` works in a temporary worktree, so the person's checkout is never touched |
| `scripts/cli.py` | Runs a command's script in the Python the person has, which won't hold PyYAML |
| `.gitignore` | `loop.json` isn't ignored, so an imported one sits on the branch until a person merges it |
| The extensions repo's CI | Runs each extension's tests in the skeleton and in 2026.12, on four runners, with no packages installed. A file `extension.json` doesn't list fails |
| `open-factory-spec` at `131a6e04ef01` | The schemas point at each other by file name with no `$id`, so a validator needs them registered by name. `factory.yaml` needs one of `workerDefaults`, `agentDefaults` or `extends`. A blueprint's root worker is the foreman, stage names are unique, and `end` is reachable |
| Warp's 26 public examples at `3701a87` (MIT) | All `v1alpha1`. Stages are most often `implement`, `review` and `handoff`. Harness types are `claude` and `codex`. `skills/core-skills.yaml` is a file in `skills/` that isn't a skill |
| PyYAML 6.0.3 and `jsonschema` | Both install on Python 3.9 and 3.13. 3.9 gets `jsonschema` 4.25.1, the last to support it |

## Existing Patterns

- One standard-library script with `argparse` subcommands, a `Refused` exception
  for anything that stops it, and a guide in `docs/`, as `findings` has.
- `git` through one small function that returns its code and output.
- **New packages, justified.** PyYAML, for `import` only (Q1): nothing in the
  standard library reads YAML. `jsonschema`, in CI only (Q2).

## Architecture Impact

One extension, `open-factory`, and nothing in the core but its line in
`known.json`. The script imports the factory's own `loop.py` for the defaults and
prompts, so an export can't drift from what the loop runs.

**Export** builds plain dicts and writes them with a small YAML writer that quotes
every string.

**Import** walks the tree once and keeps a list of every file and every setting in
`factory.yaml` and each worker. Each part that's used is ticked off. What's left is
the "not carried" list, so a setting nobody has heard of is in it.

**PyYAML.** When it isn't installed and `uv` is, `import` starts itself again
through `uv run --no-project --with pyyaml==6.0.3`, and says so. With neither, it
prints both ways to get it and exits 2.

**The branch.** Import makes `import/<name>` from the commit the person has checked
out, in a temporary worktree, commits there with the factory's own hooks, and
removes the worktree. It prints the `git push` and pull request lines.

## New Files Expected

In the extensions repo, under `extensions/open-factory/`:

| File | Purpose |
|---|---|
| `extension.json` | Its files, the `open-factory` command and its rows |
| `scripts/open_factory.py` | `export <dir>` and `import <dir>` |
| `docs/open-factory.md` | The guide: both commands, what carries, what to do with a report |
| `tests/test_open_factory.py` | The acceptance criteria |
| `tests/fixtures/open-factory/schemas/` | The format's schemas, with their commit and MIT notice, so tests never fetch |
| `tests/fixtures/open-factory/sample/` | A factory written for these tests, using every kind of file |

## Files Expected to Change

| File | Change |
|---|---|
| Extensions: `.github/workflows/ci.yml` | Install the two packages at fixed versions, and set `OPEN_FACTORY_TESTS=all` |
| Extensions: `README.md`, `CHANGELOG.md` | The extension |
| Here: `extensions/known.json`, `CHANGELOG.md` | `open-factory` by name |

## The mapping, concretely

Export writes:

- `factory.yaml`: `schemaVersion: "0.2.0"`, `name` from the repo's name,
  `codeForges` from `code_host`, `repositories` from the remote (`owner/name`, or
  `organisation/project` and the repo on Azure), `workerDefaults.harness` from
  `agent`, and the blueprint: `start` to `shape`, `shape` to `build`, `build` to
  `review`, and `review` back to `build` on `VERDICT: FIX` or on to `end`, behind a
  `handoff` gate where a person merges or closes the pull request.
- `workers/`: `foreman`, `planner`, `builder` and `reviewer`. `planner` and
  `reviewer` get their harness from `reader_agent`.
- `stages/shape.md`, `build.md` and `review.md`, from the loop's prompt functions.
- `skills/**`, the tracked files, as bytes.
- `x-sanvio`: `loop`, holding each key `loop.json` sets, and `tests_run_by: loop`.
- `EXPORT-REPORT.md`.

An `agent` that isn't Claude Code or Codex is written as its program's name, and
the report says the format may not know it.

Import writes, on the branch:

- `skills/<name>/`, from the factory's skills and then from each worker's. Where both
  have a skill of one name, the factory's is carried and the worker's is reported. The
  format has it the other way round for that worker, but here every session shares one
  `skills/`.
- `loop.json`: what `x-sanvio` holds if the tree came from an export. Otherwise
  only `agent` and `reader_agent`, set to the skeleton's own command for that
  harness with the model added. A factory that has a `loop.json` that differs keeps
  it, and gets the new one beside it as `loop.json.imported` (REQ-006), which the
  loop never reads. The builder is the worker on the stage named `build` or `implement`, the one `staffing` gives that
  stage in a shared blueprint, or the one whose role says so; the reviewer is found the same way. If there's no clear answer, neither is
  set, and the report says so.
- `IMPORT-REPORT.md`.

## Security Considerations

| ID | How |
|---|---|
| SEC-001 | The worktree and the branch are the only things written. The report opens with "read every imported skill before you merge" |
| SEC-002 | The only programs started are `git` in the person's own repo, and `uv`, both from the factory's own folder and not the one the command was typed in |
| SEC-003 | The format's own folders are walked with `os.walk(followlinks=False)` first, and one link refuses it all. Anything else at the top isn't opened. A prompt file is only named in the report |
| SEC-004 | Every value in an imported `loop.json` is printed in the report, in a code block that can't be closed early. A line that carries on is marked, so it can't pass for another setting |
| SEC-005 | A subclass of PyYAML's `SafeLoader` that refuses a repeated key. Names from the tree go into the report as inline code with control characters and backticks taken out, and credential-shaped text replaced |
| REQ-009 | The pre-commit hook's two patterns are checked over what export would write. The remote is matched for its owner and name, and an address that doesn't match is reported as "couldn't be read", without it |
| PRIV-001 | Files come from `git ls-files -- skills loop.json`, and nothing else is opened but the factory's own `loop.py` |

## Test Strategy

Test first. The tests need no network and no agent. Where PyYAML or `jsonschema` is
missing, the tests that need it skip and say so, since a factory's own CI has
neither. In the extensions repo's CI, `OPEN_FACTORY_TESTS=all` makes a missing
package a failure (FS-004).

Before import is called done, each of Warp's 26 examples is imported by hand from a
folder outside both repos (AC-006).

## Rollout

Two draft pull requests in the extensions repo, export and then import on top of it,
and one here for `known.json`. For `2027.02`, so none merges before the January 19
cut. As with the others, the extensions release goes out first.

## Rollback Plan

`./factory remove open-factory`. A converted tree or an `import/` branch is the
person's to keep or delete.

## Risks

| Risk | Handling |
|---|---|
| The YAML writer emits something PyYAML or the schemas read differently | Every export the tests make is read back and validated |
| The sample is right about our reading of the format and wrong about the format | It has to pass the format's own schemas, and 26 real factories are imported by hand |
| The format changes again without a new number | The schemas are pinned, and import reports what it doesn't know |
| `uv` fetches PyYAML the first time | It says so before it does. The version is fixed |
