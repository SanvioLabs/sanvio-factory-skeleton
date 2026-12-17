---
id: SPEC-002
status: draft
created: 2026-12-17
updated: 2026-12-17
owner: Pat
---

# SPEC-002: Import and export the Open Factory Spec

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

A command that writes a Sanvio factory out as an Open Factory Spec tree, and
reads an Open Factory Spec tree into a Sanvio factory, reporting every part
that doesn't carry across instead of dropping it. Sanvio Factory keeps its own
layout (Pat, 2026-12-17: "customers alrady have our factory layout"); this is
the bridge, asked for the same day.

## Problem

The Open Factory Spec (v0.2.0, MIT, published 2026-12-10) is a file format for
declaring a software factory: workers, skills, a blueprint of stages and human
gates, automations, runners, scorers and benchmarks, rooted at `factory.yaml`.
At least two runtimes read it. A team that already has a factory in that format
can't bring it to Sanvio without rewriting it by hand, and a Sanvio factory
can't be shown or handed over in a format another runtime reads.

## Goals

1. `export` writes a Sanvio factory as an Open Factory Spec v0.2.0 tree that
   passes the spec's JSON Schemas.
2. `import` reads an Open Factory Spec tree into a Sanvio factory's files on a
   new branch, and writes a report listing every part it carried, changed or
   couldn't carry.
3. Nothing is dropped silently, in either direction. The spec requires a
   runtime to report an error for a reference it can't resolve rather than
   omit the component; this command holds itself to the same rule.
4. Export then import gives back the same `loop.json` settings and skills.

## Non-Goals

- Running an Open Factory Spec tree. The Sanvio loop runs Sanvio's layout.
- Resolving shared components (`extends: warp/...`). They live in a hosted
  catalog and need its runtime; import reports each one.
- Changing Sanvio Factory's own layout.
- Syncing. Each run is a one-time conversion a person reviews.

## Affected Areas

```
Affected:
- scripts/factory_spec.py (new)
- tests/test_factory_spec.py (new)
- README.md, CHANGELOG.md
```

## User Stories

| ID | Story |
|---|---|
| US-001 | As a team with an Open Factory Spec factory, I want to import it, so that I keep my skills and model choices and see exactly what needs redoing. |
| US-002 | As a Sanvio customer, I want to export my factory to the open format, so that another runtime can read it and I'm never locked in. |
| US-003 | As a reviewer, I want one report per conversion, so that I can check what changed meaning on the way across. |

## How the two map

| Sanvio | Open Factory Spec | Carries |
|---|---|---|
| `skills/<name>/SKILL.md` | `skills/<name>/SKILL.md` | As is. Same convention |
| `agent`, `reader_agent` in `loop.json` (`claude`, `codex`, `gemini`) | `workerDefaults.harness` and per-worker `harness` (`claude-code`, `codex`, `gemini`) | As is, with `--model` mapped to `model` |
| The loop's plan, build and review steps | A `blueprint` with stages `shape`, `build`, `review`, a FIX edge back to `build`, and a `handoff` gate before `end` | Shape only. See below |
| The loop's prompts | `stages/<name>.md` | As is |
| The loop running `test_command` itself | No equivalent. A stage would make an agent run the tests | **Meaning changes.** Exported under `x-sanvio`; reported |
| `max_rounds`, `max_issue_cost_usd`, labels, `base` | No equivalent | Exported under `x-sanvio`; reported |
| The reviewer as a fresh session that never edits | A separate `reviewer` worker | As is on export. On import, a `review` stage staffed by the same worker as `build` is reported as self-review |
| `.githooks/pre-commit`, gates, CI | `hooks` are agent hooks, not git hooks | Not carried; reported |
| Sanvio's own repo as the factory's repository | `repositories` (required) | From the git remote |
| (none) | `automations`, `runners`, `webhooks`, `scorers`, `benchmarks`, `mcpServers`, custom stages and gates | Import reports each one; nothing is invented to hold them |

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Event-Driven | When `export <dir>` runs, the command shall write an Open Factory Spec v0.2.0 tree to `<dir>`, with `factory.yaml` declaring `schemaVersion`, `name`, `repositories`, `workerDefaults` and a `blueprint`, and shall copy `skills/**`. |
| REQ-002 | Unwanted | If `<dir>` exists and isn't empty, then `export` shall refuse and write nothing. |
| REQ-003 | Ubiquitous | `export` shall put every Sanvio setting the spec has no field for under `x-sanvio`, and list each in `EXPORT-REPORT.md` with what it means in Sanvio. |
| REQ-004 | Event-Driven | When `import <dir>` runs, the command shall create a branch `import/<factory name>`, write the skills, the agent settings and the prompts it can carry into Sanvio's layout there, and write `IMPORT-REPORT.md` listing each file and setting as carried, changed or not carried, with why. |
| REQ-005 | Unwanted | If the tree names a `schemaVersion` other than `0.2.0`, then `import` shall refuse before writing anything. |
| REQ-006 | Unwanted | If `import` would overwrite a file that differs, then it shall leave the existing file, write the incoming one beside it as `<name>.imported`, and list both in the report. |
| REQ-007 | Unwanted | If the tree has an `extends` reference, an automation, a runner, a webhook, a scorer, a benchmark, an MCP server, a stage or gate outside the loop's shape, then `import` shall list it as not carried and name what would replace it, if anything. |
| REQ-008 | Unwanted | If the tree's `review` stage is staffed by the same worker as its build stage, then the report shall say so as self-review, since the Sanvio loop's reviewer is always a separate session. |
| REQ-009 | Ubiquitous | Neither direction shall read, write or copy a secret's value. `secrets` names carry across as names. |
| REQ-010 | Ubiquitous | `export` followed by `import` of the result shall reproduce the original `loop.json` settings and skills byte for byte. |

## Acceptance Criteria

| ID | Requirement | Criteria | Verification |
|---|---|---|---|
| AC-001 | REQ-001 | The exported tree validates against the spec's v0.2.0 JSON Schemas | a test with the schemas pinned by commit (Q2) |
| AC-002 | REQ-002, REQ-005 | A non-empty target and a wrong version are refused with nothing written | unit tests |
| AC-003 | REQ-004, REQ-006, REQ-007 | Importing the published `core` blueprint example yields a branch with the report listing every `extends` and gate | a test over a pinned copy of that file |
| AC-004 | REQ-008 | A tree whose `review` stage shares the build worker is reported as self-review | a unit test |
| AC-005 | REQ-010 | Round trip reproduces `loop.json` and `skills/` | a unit test |

## Forbidden Shortcuts

| ID | Shortcut | Fakes |
|---|---|---|
| FS-001 | Dropping a part import can't carry without a line in the report | Goal 3 |
| FS-002 | Mapping `test_command` to a stage an agent runs, without saying the tests are no longer run by the loop | Goal 3 |
| FS-003 | Validating the export against a hand-written subset of the schema instead of the spec's own files | REQ-001 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | An imported tree is someone else's instructions to an agent. Import writes to a branch and changes nothing on `main`; the report says to read every imported skill and prompt before merging. |
| SEC-002 | Import never runs anything from the tree: no hook, no setup command, no script. |
| SEC-003 | Import refuses symlinks inside the tree, as the spec says readers should not follow them. |

## Privacy and Compliance Requirements

| ID | Requirement |
|---|---|
| PRIV-001 | Export writes only what's in the factory's tracked files. `company/` and `projects/` are never read. |

## Infrastructure Requirements

None identified for this spec.

## Observability Requirements

None identified for this spec. The two reports are the record.

## Database Requirements

None identified for this spec.

## Evaluation Requirements

None identified for this spec. No model is called.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | `export` needs the standard library only. |
| NFR-002 | Each direction finishes in under 5 seconds on a factory with 50 skills. |

## Constraints

- Sanvio Factory's layout stays as it is (Pat, 2026-12-17).
- The spec's text and schemas are MIT; hosted shared components are not
  covered by that and are never copied.

## Dependencies

- Open Factory Spec v0.2.0, `warpdotdev/open-factory-spec`, pinned by commit.

## Out of Scope

- Later versions of the Open Factory Spec, one spec per version as it ships.
- The full Sanvio Factory (beyond the skeleton) until SPEC-001 Q1 decides
  whether it builds on the skeleton.

## Open Questions

- [ ] Q1. Python has no YAML reader in its standard library. Import needs one.
  (a) Import runs with PyYAML through `uv run --with pyyaml`, export stays
  standard library (recommended); (b) a small reader for the subset the schemas
  use; (c) accept only trees whose YAML is also JSON. (ask: Pat)
- [ ] Q2. Schema validation needs a JSON Schema library. (a) Only the tests
  and CI validate, with `jsonschema` pinned there (recommended); (b) `export`
  validates every time, needing the library at run time. (ask: Pat)
- [ ] Q3. Name the export `x-sanvio` (recommended) or `x-sanvio-factory`?
  (ask: Pat)
- [ ] Q4. Does this ship in the skeleton (recommended: it's where the layout is
  smallest), the full factory, or both? (ask: Pat)
