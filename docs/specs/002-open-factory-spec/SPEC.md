---
id: SPEC-002
status: in-progress
created: 2026-12-17
updated: 2026-12-25
owner: Pat
---

# SPEC-002: Import and export the Open Factory Spec

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension, `open-factory`, with a command that writes a Sanvio factory out as
an Open Factory Spec tree, and reads an Open Factory Spec tree into a Sanvio
factory, reporting every part that doesn't carry across instead of dropping it.
Sanvio Factory keeps its own layout (Pat, 2026-12-17), since copies already run on
it; this is the bridge, asked for the same day.

## Problem

The Open Factory Spec (v0.2.0, MIT, published 2026-12-10) is a file format for
declaring a software factory: workers, skills, a blueprint of stages and human
gates, automations, runners, scorers and benchmarks, rooted at `factory.yaml`.
At least two runtimes read it. Warp's own product writes a close relative of it,
version `v1alpha1`, which adds a few settings and spells some values differently
(*Versions*). A team that already has a factory in that format
can't bring it to Sanvio without rewriting it by hand, and a Sanvio factory
can't be shown or handed over in a format another runtime reads.

## Goals

1. `export` writes a Sanvio factory as an Open Factory Spec v0.2.0 tree that
   passes the spec's JSON Schemas.
2. `import` reads an Open Factory Spec tree, or one Warp Factories wrote, into a
   Sanvio factory's files on a new branch, and writes a report listing every part it carried, changed or
   couldn't carry.
3. Nothing is dropped silently, in either direction. The spec requires a
   runtime to report an error for a reference it can't resolve rather than
   omit the component; this command holds itself to the same rule.
4. Export then import gives back the same `loop.json` settings and skills.

## Non-Goals

- Running an Open Factory Spec tree. The Sanvio loop runs Sanvio's layout.
- Resolving shared components, whether Warp's (`extends: warp/...`) or a team's
  own (`imports/`). They live in another place and need a runtime to fetch them;
  import reports each one.
- Stage prompts of your own. The loop's three prompts are in `scripts/loop.py`,
  and changing that is a spec of its own (Q7).
- Changing Sanvio Factory's own layout.
- Syncing. Each run is a one-time conversion a person reviews.

## Affected Areas

```
Affected:
- SanvioLabs/sanvio-factory-extensions: extensions/open-factory (new), its CI
- this repo: extensions/known.json, CHANGELOG.md
```

## User Stories

| ID | Story |
|---|---|
| US-001 | As a team with an Open Factory Spec factory, I want to import it, so that I keep my skills and model choices and see exactly what needs redoing. |
| US-002 | As a Sanvio customer, I want to export my factory to the open format, so that another runtime can read it and I'm never locked in. |
| US-003 | As a reviewer, I want one report per conversion, so that I can check what changed meaning on the way across. |

## Commands

```bash
./factory open-factory export ../acme-factory   # write this factory out
./factory open-factory import ../their-factory  # read one in, on a branch of its own
```

## Versions

| `schemaVersion` | Written by | Import | Export |
|---|---|---|---|
| `0.2.0` | The open format | Reads it | Writes it |
| `v1alpha1`, and its alias `v1alpha2` | Warp Factories | Reads it | Never |
| Anything else | | Refuses it | Never |

Checked 2026-12-25: all 26 factories in Warp's public examples say `v1alpha1`.
Read as `0.2.0`, their `factory.yaml` files differ in four settings the open
format doesn't have, such as `alias`, and their workers in role names written in
capitals and in what they call a stored secret.

The open format also changes without a new number. Between 2026-12-14 and
2026-12-18 it gained `imports/`, shared settings, and a factory with no
`workerDefaults`, all still `0.2.0`. So import doesn't look for a list of things it
can't carry. It marks what it used, and reports everything else (REQ-007).

## How the two map

| Sanvio | Open Factory Spec | Carries |
|---|---|---|
| `skills/<name>/` | `skills/<name>/` | As is. Same convention |
| (none) | `workers/<worker>/skills/<name>/` | On import, as a skill every session sees. Reported as changed |
| `agent`, `reader_agent` in `loop.json` | `harness` on `workerDefaults` and on each worker | `claude` and `codex`, with the model. The tools and limits in the command are the skeleton's own, so an import never loosens them. Any other harness, and Warp's `model` shorthand, is reported |
| The loop's plan, build and review steps | A `blueprint` with stages `shape`, `build`, `review`, a FIX edge back to `build`, and a `handoff` gate before `end` | Shape only. See below |
| The loop's prompts | `stages/<name>.md` | Written on export. On import, reported with the file each is in (Q7) |
| The loop running `test_command` itself | No equivalent. A stage would make an agent run the tests | **Meaning changes.** Exported under `x-sanvio`; reported |
| Every key `loop.json` sets | No equivalent | Exported under `x-sanvio`; reported. Import puts them back |
| The reviewer as a fresh session that never edits | A separate `reviewer` worker | As is on export. On import, a `review` stage staffed by the same worker as the build stage is reported as self-review |
| `.githooks/pre-commit`, gates, CI, `hooks` in `loop.json` | `hooks` are agent hooks, not git's or the loop's | Not carried as `hooks`; reported |
| `AGENTS.md`, `steering/`, `agents/`, extensions | No equivalent. Another runtime reads `AGENTS.md` from the repo itself | Not carried; reported |
| Sanvio's own repo as the factory's repository | `repositories` (required), `codeForges` | From the git remote and `code_host` |
| (none) | Everything else in the tree | Import reports each one; nothing is invented to hold them |

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Event-Driven | When `export <dir>` runs, the command shall write an Open Factory Spec v0.2.0 tree to `<dir>`, with `factory.yaml` declaring `schemaVersion`, `name`, `codeForges`, `repositories`, `workerDefaults` and a `blueprint`, and shall copy `skills/**`. |
| REQ-002 | Unwanted | If `<dir>` exists and isn't empty, then `export` shall refuse and write nothing. |
| REQ-003 | Ubiquitous | `export` shall put every key `loop.json` sets under `x-sanvio`, and list in `EXPORT-REPORT.md` each one with what it means in Sanvio, the defaults in effect for the rest, and each part of the factory it left out. |
| REQ-004 | Event-Driven | When `import <dir>` runs, the command shall create a branch `import/<factory name>`, write the skills and the agent settings it can carry into Sanvio's layout there, and write `IMPORT-REPORT.md` listing each file and setting as carried, changed or not carried, with why. |
| REQ-005 | Unwanted | If the tree names a `schemaVersion` other than `0.2.0`, `v1alpha1` or `v1alpha2`, then `import` shall refuse before writing anything. The report shall say which one it read. |
| REQ-006 | Unwanted | If `import` would overwrite a file that differs, then it shall leave the existing file, write the incoming one beside it as `<name>.imported`, and list both in the report. An earlier import's own report is replaced. |
| REQ-007 | Unwanted | If the tree holds a file or a setting that `import` didn't use, known to it or not, then the report shall list it as not carried, and name what would replace it, if anything. A file or folder at the top that the format doesn't have is listed by its name and never opened, since a `factory.yaml` can sit at the root of a whole code repo. |
| REQ-008 | Unwanted | If the tree's `review` stage is staffed by the same worker as its build stage, then the report shall say so as self-review, since the Sanvio loop's reviewer is always a separate session. |
| REQ-009 | Ubiquitous | Neither direction shall read, write or copy a secret's value. The report names each secret a tree asks for. `export` shall refuse if a skill or `loop.json` holds what the pre-commit hook would block, and shall never write or print the git remote's address, which can hold a token. |
| REQ-010 | Ubiquitous | `export` followed by `import` of the result shall reproduce every setting in `loop.json`, equal in value and order, and every skill's files byte for byte, except a skill's own `.gitattributes`, which import lists and doesn't carry, and line endings the receiving factory's git settings change, which it reports. |
| REQ-011 | Ubiquitous | Neither direction shall change the person's checkout, its branch or its uncommitted work, push, or open a pull request. `import` shall print the lines that do the last two. |
| REQ-012 | Unwanted | If the branch `import/<factory name>` already exists, then `import` shall refuse and leave it as it is. |

## Acceptance Criteria

| ID | Requirement | Criteria | Verification |
|---|---|---|---|
| AC-001 | REQ-001 | The exported tree validates against the spec's v0.2.0 JSON Schemas | a test with the schemas pinned by commit (Q2) |
| AC-002 | REQ-002, REQ-005, REQ-012 | A non-empty target, a wrong version and a branch that's there already are refused with nothing written | unit tests |
| AC-003 | REQ-004, REQ-006, REQ-007 | Importing a sample factory that uses every kind of file and every top-level setting the format has yields a branch whose report names each `extends`, gate, file and setting that wasn't carried. The sample itself passes the format's schemas, and a setting the format doesn't have, added to a copy of it, is reported too | a test over a sample written for it (Q6) |
| AC-004 | REQ-008 | A tree whose `review` stage shares the build worker is reported as self-review | a unit test |
| AC-005 | REQ-010 | Round trip reproduces `loop.json` and `skills/` | a unit test |
| AC-006 | REQ-005, REQ-007 | Each of Warp's 26 public examples imports, and every file and top-level setting in it is in its report | by hand, on a copy outside this repo |
| AC-007 | REQ-009, REQ-011 | A remote with a token in its address, and a checkout with uncommitted work: the token appears nowhere, and the checkout is as it was | unit tests |

## Forbidden Shortcuts

| ID | Shortcut | Fakes |
|---|---|---|
| FS-001 | Dropping a part import can't carry without a line in the report | Goal 3 |
| FS-002 | Mapping `test_command` to a stage an agent runs, without saying the tests are no longer run by the loop | Goal 3 |
| FS-003 | Validating the export against a hand-written subset of the schema instead of the spec's own files | REQ-001 |

| FS-004 | Skipping the schema tests in CI because their packages aren't installed, so AC-001 is green without having run | REQ-001 |
| FS-005 | A fixed list of what import can't carry | REQ-007 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | An imported tree is someone else's instructions to an agent. Import writes to a branch and changes nothing on `main`; the report says to read every imported skill before merging. |
| SEC-002 | Import never runs anything from the tree: no hook, no setup command, no script. It works from the factory's own folder, so a `uv.toml` in the tree can't choose where PyYAML comes from. |
| SEC-003 | Import refuses a symlink anywhere in what it reads, as the spec says readers should not follow them, and never opens a prompt file outside the format's own folders. |
| SEC-004 | A `loop.json` that came from an export holds commands the loop would run after the merge, and settings that take effect without looking like commands, such as empty tests or no spending limit. The report opens with every setting in it, word for word. A `base` that git would read as an option is refused. |
| SEC-005 | The tree is data: YAML is read with a loader that builds plain values only, refuses a repeated key, and limits how far repeats can unfold; text that looks like a credential is never copied into the report; and the factory's name is reduced to lowercase letters, digits and dashes before it names a branch. |

## Privacy and Compliance Requirements

| ID | Requirement |
|---|---|
| PRIV-001 | Export writes only what's in the factory's tracked files, so an untracked `loop.json` is reported and not written. `company/` and `projects/` are never read. |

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
| NFR-001 | `export` needs the standard library only. `import` needs PyYAML and nothing else (Q1). Python 3.9+, on Linux, macOS and Windows, in this skeleton and in 2026.12. |
| NFR-002 | Each direction finishes in under 5 seconds on a factory with 50 skills. |

## Constraints

- Sanvio Factory's layout stays as it is (Pat, 2026-12-17).
- The spec's text and schemas are MIT; hosted shared components are not
  covered by that and are never copied.

## Dependencies

- Open Factory Spec v0.2.0, `warpdotdev/open-factory-spec`, pinned at commit
  `131a6e04ef01` (2026-12-18), the newest on 2026-12-25.

## Out of Scope

- Later versions of the Open Factory Spec, one spec per version as it ships.
- The full Sanvio Factory (beyond the skeleton) until SPEC-001 Q1 decides
  whether it builds on the skeleton.

## Open Questions

None open. Pat ruled Q1 to Q4 on 2026-12-17, each as recommended, and set the spec `ready` the same day:

- [x] Q1. Python has no YAML reader in its standard library. **Import runs with
  PyYAML through `uv run --with pyyaml`; export writes YAML itself and stays
  standard library.** The loop keeps no dependencies.
- [x] Q2. **Only the tests and CI validate exports against the spec's JSON
  Schemas**, with `jsonschema` pinned there. `export` needs nothing extra.
- [x] Q3. **The extension key is `x-sanvio`.**
- [x] Q4. **It ships in the skeleton first**, and is ported to the full factory
  after. Q5 says where in the skeleton.

Pat ruled Q5 to Q8 on 2026-12-25, each as recommended, before any of it was built:

- [x] Q5. **It's an extension,** `open-factory`, in the extensions repo. Q4 was
  ruled before the skeleton had extensions, and SPEC-001 Q2 has since fixed what
  the core holds.
- [x] Q6. **The import test uses a sample written for it.** The published `core`
  blueprint AC-003 named is in a repo with no licence, so it can't be copied here.
- [x] Q7. **A stage's own prompt is reported, not carried.** The loop has no place
  for one. The report names its file and suggests `steering/` for what should last.
- [x] Q8. **Import reads Warp Factories' `v1alpha1` too,** since every factory Warp
  has published uses it.
