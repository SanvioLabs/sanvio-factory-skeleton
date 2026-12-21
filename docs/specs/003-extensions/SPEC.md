---
id: SPEC-003
status: complete
created: 2026-12-18
updated: 2026-12-18
owner: Pat
---

# SPEC-003: Extensions, with workflows as the first

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

A command that turns an extension on, updates it, or uninstalls it, each time
by opening a pull request in the factory's own repo. Turning one on downloads
it at a pinned commit into a temporary folder, copies the files it declares
into the factory, records the pin and each file's hash in `factory.json`, and
opens the pull request. `workflows` is the first extension: it brings the
machinery for building and running workflows, plus the workflows in one pack.
This builds SPEC-001's *Extensions and pins* (REQ-019 to REQ-024).

## Problem

The skeleton is small on purpose (SPEC-001), so anything beyond the core loop
has to be added. Today that means copying files from Sanvio Factory by hand:
nothing records where they came from or at which commit, an update is another
hand copy, and taking a capability out again means finding every file it
brought. Sanvio Factory installs single workflows with a `source` block in each
`workflow.json`, but has nothing for a capability made of skills, scripts and
docs together, and nothing that removes one.

## Goals

1. `python3 scripts/extensions.py add workflows` turns workflows on, as a pull
   request a person reviews and merges.
2. Every file an extension brings is listed in `factory.json` with the commit it
   came from and its hash, so one file says everything the factory runs.
3. `python3 scripts/extensions.py remove workflows` takes it out again as a
   pull request, leaving the factory as it would be had it never been added,
   apart from anything a person made or changed.
4. Nothing is fetched while the loop runs, and nothing downloaded is run.

## Non-Goals

- Claude Code's plugin system. It installs per machine, outside the repo, and
  only for Claude; an extension lives in the factory's repo and works with any
  agent that reads `AGENTS.md`.
- A registry or catalog Sanvio runs. An extension comes from a git repo the
  person names, or from the short list of Sanvio's public ones in
  `extensions/known.json`.
- Updating the core (SPEC-001 REQ-022 for the core is separate work).
- Running anything an extension brings at install time. Setup a person has to
  do is listed in the pull request.

## Affected Areas

```
Affected:
- this repo: scripts/extensions.py, factory.json, extensions/known.json,
  check_setup.py, AGENTS.md's Skills table, the README
- SanvioLabs/sanvio-factory: publishes extensions/workflows/extension.json,
  the extension's own manifest, naming the files it already ships publicly
```

## User Stories

| ID | Story |
|---|---|
| US-001 | As a factory owner, I want to turn on workflows with one command, so that I can build and run workflows without copying files by hand. |
| US-002 | As a factory owner, I want each extension to arrive as a pull request, so that nothing changes my factory until I've read it. |
| US-003 | As a factory owner, I want to uninstall an extension as cleanly as I added it, so that trying one costs nothing. |
| US-004 | As a factory owner with a private pack of workflows, I want to install it with my own git access, so that no token is stored in my repo. |

## Terms

| Term | Means |
|---|---|
| **Extension** | A named set of files (skills, scripts, agents, steering, gates, docs, tests) declared by an `extension.json` in a folder of a git repo |
| **Pack** | A folder of content an extension takes, from any git repo, each item placed where the extension says. For `workflows`, each pack item is a folder with a `workflow.json` |
| **Pin** | The full 40-character commit an extension or pack was taken from |
| **Adapted file** | A file an extension placed whose hash no longer matches the one recorded when it was placed |

## How it works

![Add and update download the extension and its pack at a pinned commit into a temporary clone that nothing runs from, check the pin, the paths and any overwrite, and open a pull request that copies the files in, pins them in factory.json and adds the rows; a bad pin, path or overwrite is refused with nothing changed. Remove reads factory.json, downloads nothing, and opens a pull request that deletes the listed files. You read and merge each pull request, and only then does factory.json change.](flow.png)

### Where things land

What `add workflows` places in a factory, marked `+`, beside the core it never
touches:

```
your-factory/
├── AGENTS.md                  core; add puts rows in its Skills table
├── CHANGELOG.md               each add, update and remove adds an entry
├── factory.json               the manifest: each extension, its pins, every file and its hash
├── loop.json                  the loop's settings; extensions don't use it for themselves
├── extensions/
│   └── known.json             core: public sources by name, such as workflows
├── scripts/
│   ├── loop.py                core; no extension may touch it
│   ├── check_setup.py         core; checks every file factory.json lists is there
│   ├── extensions.py          core: add, update, remove, list
│   └── workflows.py         + workflows
├── skills/
│   ├── learn/, loop-control/  core
│   ├── blueprint-workflow/  + workflows
│   ├── build-workflow/      + workflows
│   ├── check-workflow/      + workflows
│   ├── run-workflow/        + workflows
│   └── workflow-updates/    + workflows
├── workflows/               + workflows, the folder its packs fill
│   ├── README.md            + workflows
│   ├── event-contacts/      + from the pack, its workflow.json carrying a source block
│   ├── supplier-terms/      + from the pack
│   └── my-own-workflow/       yours, built with its skills: remove keeps it
├── docs/
│   └── building-workflows.md + workflows
├── examples/                + workflows: the worked examples its build skills link to
├── tests/
│   └── test_workflows.py    + workflows
└── agents/, steering/, gates/, .githooks/, .github/   core; no extension may touch them
```

An extension's source is a folder holding one `extension.json`. Its `files`
name paths anywhere in that source repo, so Sanvio Factory publishes
`workflows` without moving any file:

```
sanvio-factory/                  the source, public
├── extensions/workflows/
│   └── extension.json           name, files (from → to), rows, packs, requires, setup
├── scripts/workflows.py         ← named in files
├── skills/run-workflow/ ...     ← named in files
└── examples/workflows/          ← the default pack
```

And what `factory.json` records for it:

```json
{
  "extensions": {
    "workflows": {
      "source": {"repo": "https://github.com/SanvioLabs/sanvio-factory",
                 "path": "extensions/workflows", "commit": "<40 hex>"},
      "files": {"scripts/workflows.py": "<sha256>", "skills/run-workflow/SKILL.md": "<sha256>"},
      "packs": [{"repo": "https://github.com/SanvioLabs/sanvio-factory",
                 "path": "examples/workflows", "commit": "<40 hex>",
                 "files": {"workflows/event-contacts/workflow.json": "<sha256>"}}]
    }
  }
}
```

## Requirements

### Declaring an extension

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Ubiquitous | An extension shall declare, in `extension.json` at its folder's root: its `name`, a one-line `description`, the `files` it places (each a `from` path anywhere in its source repo and a `to` path in the factory), the rows it adds to `AGENTS.md`'s Skills table and to folder READMEs, the `loop.json` keys it reads, the extensions it `requires`, any `packs` it takes and where each item goes, and the `setup` steps a person does after merging. |
| REQ-002 | Unwanted | If a `to` path is absolute, holds `..`, lands outside `skills/`, `scripts/`, `agents/`, `steering/`, `gates/`, `docs/`, `examples/`, `tests/` or a folder the extension's `packs` names, or names a core file (`scripts/loop.py`, `scripts/check_setup.py`, `AGENTS.md`, `CLAUDE.md`, `factory.json`, anything under `.githooks/` or `.github/`), then `add` shall refuse the extension and change nothing. |

### The manifest

| ID | Pattern | Requirement |
|---|---|---|
| REQ-003 | Ubiquitous | `factory.json` shall list each extension by name with its source (an `https` repo and the folder in it), its pin, each file it placed with that file's SHA-256, and each pack with its own source, pin and files, written in one canonical form (sorted keys, two-space indent, a trailing newline) so removing every extension gives back `{"extensions": {}}` byte for byte. |
| REQ-004 | Unwanted | If `factory.json` names a branch, a tag, a range or a short commit instead of a full commit, or a source URL holding a user or password, then `extensions.py` and `check_setup.py` shall refuse it and say which entry. |

### Adding

| ID | Pattern | Requirement |
|---|---|---|
| REQ-005 | Event-Driven | When `add <name>` is run, `extensions.py` shall take the source from `--from <repo>` and `--path <folder>`, or else from `extensions/known.json`, resolve `--ref` (default the repo's default branch) to a full commit once, and clone it at that commit into a temporary folder outside the factory. |
| REQ-006 | Event-Driven | When the extension is sound, `extensions.py` shall make branch `extension/add-<name>` from `origin/<base>`, copy each declared file to its `to` path, add its table rows, add its entry to `factory.json`, add a CHANGELOG entry whose **Do:** lists its `setup` steps, commit, push and open a pull request whose body lists every file, the pin, and the setup steps. |
| REQ-007 | Optional | Where `--pack <repo>[//<folder>]` is given, or the extension names a default pack, `add` shall clone that pack at a pinned commit the same way and place each of its items where the extension's `packs` says, in the same pull request. For `workflows`, each item gets the `source` block Sanvio Factory's `workflow.json` already uses, so `workflow-updates` can update it. |
| REQ-008 | Unwanted | If a file `add` would place already exists and isn't one this extension placed, or the extension `requires` one that isn't on, then `add` shall refuse, name the file or the extension, and change nothing. |

### Updating

| ID | Pattern | Requirement |
|---|---|---|
| REQ-009 | Event-Driven | When `update <name>` is run, `extensions.py` shall clone the source at the new commit and open a pull request on `extension/update-<name>` that changes the pin, the files and their hashes, and lists each change. |
| REQ-010 | Unwanted | If an update would change an adapted file, then the pull request shall leave the factory's version in place and name the file for a person to reconcile (SPEC-001 REQ-023). |

### Uninstalling

| ID | Pattern | Requirement |
|---|---|---|
| REQ-011 | Event-Driven | When `remove <name>` is run, `extensions.py` shall open a pull request on `extension/remove-<name>` that deletes every file the extension and its packs placed, its table rows and its `factory.json` entry, and adds a CHANGELOG entry. It downloads nothing: `factory.json` already says what to remove. |
| REQ-012 | Unwanted | If a file the extension placed is adapted, then `remove` shall keep it and name it in the pull request, so a person decides; `--drop-adapted` deletes those too. |
| REQ-013 | Ubiquitous | `remove` shall leave alone every file the extension didn't place, such as a workflow a person built with its skills, and shall list any such file inside a folder it would otherwise empty. |
| REQ-014 | Unwanted | If another extension that's on `requires` this one, then `remove` shall refuse and name it. |
| REQ-015 | Ubiquitous | After `remove`, the core's tests shall pass with no file of the extension present (SPEC-001 REQ-024). |

### Checking

| ID | Pattern | Requirement |
|---|---|---|
| REQ-016 | Event-Driven | When `check_setup.py` runs, it shall check that every file `factory.json` lists is present, report each adapted one as a note, and report a missing one as FAIL. |
| REQ-017 | Ubiquitous | `extensions.py list` shall print each extension that's on, its pin, its pack count, and how many of its files are adapted. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-005, REQ-006, REQ-007 | `add workflows` in a sandbox opens one pull request with the machinery, the default pack, the `factory.json` entry, the table rows and a CHANGELOG entry, and CI passes on it | live, in `skeleton-sandbox` |
| AC-002 | REQ-011, REQ-015 | After `add` is merged, `remove workflows` opens a pull request that leaves the tree identical to before `add` apart from `CHANGELOG.md`, which gained exactly the two entries, and CI passes on it | live, then `git diff` against the pre-`add` commit |
| AC-003 | REQ-012, REQ-013 | `remove` keeps an adapted file and a workflow a person built, and names both | unit test |
| AC-004 | REQ-002, REQ-004, REQ-008 | A `to` path outside the allowed folders, a core file, a branch pin, a credential in a URL, an existing unmanaged file and a missing requirement are each refused with nothing changed | unit tests |
| AC-005 | REQ-010 | An update leaves an adapted file as it is and names it | unit test |
| AC-006 | SEC-002 | A source holding a git hook, a script, and a `.gitattributes` naming a filter that the person's own git config defines is cloned and copied with none of them run: the filter writes a marker file, and the marker never appears | unit test |
| AC-007 | Goal 4 | `loop.py` opens no connection to fetch an extension, and runs the same with `factory.json` absent | unit test |
| AC-008 | all | Every test runs on Linux, macOS and Windows in CI | CI |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Writing to the person's checkout instead of a branch and pull request | US-002, REQ-006 |
| FS-002 | Running the source's own install script | SEC-002 |
| FS-003 | Uninstalling by deleting the folders an extension uses, rather than the files `factory.json` lists | REQ-013 |
| FS-004 | Reading `factory.json` or fetching anything from `loop.py` | Goal 4 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | An extension is someone else's instructions to an agent. It lands only through a pull request a person merges; the body says to read every skill and script it adds. |
| SEC-002 | Nothing from a source runs: the clone checks out no working tree, so no filter or hook runs, fetches no submodule or LFS object, and its files are read as blobs; nothing it holds is executed or imported. |
| SEC-003 | Symlinks in a source are refused, and so is any file over 1 MB. |
| SEC-004 | No credential is written anywhere: a private source is reached with the person's own `git` and `gh` sign-in, and a URL with a user or password in it is refused. |

## Privacy and Compliance Requirements

| ID | Requirement |
|---|---|
| PRIV-001 | Nothing in this repo names or links a private Sanvio repo or a private workflow. `extensions/known.json` lists public sources only. A customer's private pack is named in their own `factory.json`, which this repo never sees. |

## Infrastructure Requirements

None identified for this spec.

## Observability Requirements

None identified for this spec. Each pull request is the record of what changed.

## Database Requirements

None identified for this spec.

## Evaluation Requirements

None identified for this spec. No model is called.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | `extensions.py` is one standard-library file, Python 3.9+, apart from the `loop.py` line budget (SPEC-001 Q3), which it doesn't count against. |
| NFR-002 | It needs `git` and `gh`, as the loop does. |

## Constraints

- Called "extension", not "plugin" (Pat, 2026-12-18).
- Each change lands as a pull request (Pat, 2026-12-18).
- `workflows` brings the machinery and a pack (Pat, 2026-12-18).
- A source is any `https` git repo the person's own git can reach, pinned to a
  full commit (Pat, 2026-12-18).
- Removing an extension is as first-class as adding one (Pat, 2026-12-18).

## Dependencies

- SPEC-001's rulings: the manifest is `factory.json` (Q4).
- Sanvio Factory publishing `extensions/workflows/extension.json`, naming its
  public workflow machinery: `scripts/workflows.py`, the skills
  `blueprint-workflow`, `build-workflow`, `check-workflow`, `run-workflow` and
  `workflow-updates`, `docs/building-workflows.md` and their tests. The default
  pack is its public `examples/workflows/`.

## Out of Scope

- Which other capabilities become extensions next.
- Moving an existing factory's hand-copied files under an extension.

## Open Questions

None open. Pat set this spec `ready` on 2026-12-18. Planning added `examples/`
to REQ-002's folders the same day, because the workflow-building skills link to
the worked examples there.

Pat ruled the four that shaped it on 2026-12-18: the name
(extension), how a change lands (a pull request), what `workflows` brings (the
machinery and a pack) and where a source comes from (any git repo, pinned), and
asked for uninstalling as a first-class step the same day.
