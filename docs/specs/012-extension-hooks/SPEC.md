---
id: SPEC-012
status: in-progress
created: 2026-12-24
updated: 2026-12-24
owner: Pat
---

# SPEC-012: Turn an extension's hooks on with one command

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension can say which hooks it offers. `./factory hooks on <extension>`
shows a person exactly what would run and when, and adds it to `loop.json` after
a yes. `./factory hooks off` takes it out. Adding an extension still turns no
hook on.

## Problem

Some extensions are only finished once a hook is in `loop.json`.
`review-replies` answers comments by itself only with a `pre:discover` hook, and
SPEC-010's check on a fix is a `pre:scale` hook. Today a person copies JSON out of
a guide and into the right place in the right file. A missing comma stops the
loop. Nothing connects the entry to the extension either: take the extension out
and the hook stays, pointing at a script that's gone. If that hook may block, it
then blocks every issue.

## Goals

1. Turning a hook on takes one command and no JSON.
2. A person sees what will run, when, and what it can stop, before it's on.
3. Taking an extension out never leaves a hook that breaks the loop.

## Non-Goals

- Turning a hook on when an extension is added. SPEC-006 SEC-002 stands: an
  extension never adds a hook by itself.
- Managing hooks a person wrote. `show` lists them, and nothing here edits them.
- New points for a hook, or letting a hook add to a prompt (SPEC-006 Q4).

## Design

### What an extension says

In `extension.json`:

```json
"hooks": {
  "answer": {
    "at": "pre:discover",
    "script": "scripts/replies.py",
    "args": ["run", "--send"],
    "timeout": 3600,
    "help": "Answer new review comments before each look for an issue. Posts to GitHub"
  }
}
```

It names a script and its arguments, not a shell line. `needs` can name settings
`loop.json` has to hold first, each with a line on what goes there:
`"needs": {"findings.scans": "..."}`. `add` and `update` record
it in `factory.json`, in the pull request a person reviews. An older factory
ignores the field.

### What a person does

```
$ ./factory hooks on review-replies
review-replies offers 1 hook:

  answer    before each look for an issue (pre:discover), for up to 60 minutes
            Answer new review comments before each look for an issue. Posts to GitHub
            Runs: scripts/replies.py run --send
            If it fails: the loop says so and goes on

This applies to every repo this factory's loop works, those in projects/ included.
Turn it on? [y/N] y
On, in loop.json. The loop is running: stop it and start it again to use it.
```

| Command | Does |
|---|---|
| `./factory hooks` or `hooks show` | Lists every hook in `loop.json`, whose it is, and those on offer that are off |
| `./factory hooks on <extension> [<hook>]` | Shows them, asks, and adds them |
| `./factory hooks off <extension> [<hook>]` | Takes them out |

### What goes in `loop.json`

```json
{"at": "pre:discover", "run": "{python} scripts/replies.py run --send", "timeout": 3600}
```

`{python}` is new. The hook runner replaces it with the Python that runs the
loop. `loop.json` can be committed and shared, so a full path to one machine's
Python would break the next, and on Windows `python3` is often missing or the
Store's stand-in. Entries that say `python3` go on working as they do now.

The entry carries no mark saying whose it is, because the runner refuses a key it
doesn't know. So the command says it: an entry that starts with `{python}` and a
script the extension placed is one `on` wrote. An edited one can't be told from
one an update has since changed, so both count (REQ-007).

## Affected Areas

```
Affected:
- this repo: scripts/extensions.py (reads and records hooks; the on, off and show
  commands), scripts/cli.py (the hooks command), scripts/hooks.py ({python}),
  scripts/check_setup.py, extensions/known.json's tests, the README, the guides
- SanvioLabs/sanvio-factory-extensions: review-replies, and findings (SPEC-010)
```

`pqc` has a gate, but it checks the folder it's run in and doesn't read what a
hook is told, so it would need a change before it could offer one.

## User Stories

| ID | Story |
|---|---|
| US-001 | As a factory owner, I want to turn an extension's hook on without editing JSON, so that I don't break the loop with a typo. |
| US-002 | As a factory owner, I want to see what a hook can do before it's on, so that nothing posts or blocks by surprise. |
| US-003 | As an extension's author, I want to offer a hook in `extension.json`, so that my guide doesn't have to teach `loop.json`. |

## Requirements

### Offering a hook

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Optional | Where `extension.json` has `hooks`, `add` and `update` shall check them, record them in the extension's `factory.json` entry, and list them in the pull request as offered and off. |
| REQ-002 | Unwanted | If a hook's `at`, `timeout`, `every` or `on_fail` breaks the runner's rules, its script isn't one the same extension places, it has no `help`, or an argument holds anything but letters, digits and `. _ / = : -`, then `add` and `update` shall refuse and change nothing. |

### Turning it on and off

| ID | Pattern | Requirement |
|---|---|---|
| REQ-003 | Event-Driven | When `hooks on` runs, it shall show, for each hook, when it runs, its command, its help and what a failure does, and that it applies to every repo the loop works, then ask. |
| REQ-004 | Ubiquitous | It shall change `loop.json` only after a yes. `--yes` gives it ahead of time. Without a terminal and without `--yes`, it shall change nothing and exit 2. |
| REQ-005 | Ubiquitous | It shall add entries at the end of the list, keep every other setting and entry as it was, and create `loop.json` if there is none. Turning on one that's on changes nothing. |
| REQ-006 | Unwanted | If `loop.json` isn't valid, or its hooks already break the runner's rules, then it shall change nothing and say what's wrong. |
| REQ-007 | Event-Driven | When `hooks off` runs, it shall take out, and print, each entry whose `run` starts with `{python}` and one of the extension's scripts, edited since or not. An entry that runs its script any other way is a person's: it shall be shown and left. |
| REQ-008 | State-Driven | While the loop is running, `on` and `off` shall say that it has to be stopped and started again. |
| REQ-009 | Event-Driven | When a hook's `run` starts with `{python}`, the runner shall put the Python that runs the loop in its place, quoted for the shell in use. |

### When the extension changes

| ID | Pattern | Requirement |
|---|---|---|
| REQ-010 | Event-Driven | When `remove` runs and the extension's hooks are on, it shall take them out of `loop.json` as `hooks off` does, say which, then open the pull request. If the pull request can't be opened, or is closed without merging, the hooks stay off and `hooks on` brings them back. |
| REQ-014 | Unwanted | If a hook `needs` a setting `loop.json` doesn't hold, then `on` shall change nothing, name the setting and give the extension's line on it. |
| REQ-013 | Unwanted | If an entry a person wrote (REQ-007) runs the extension's script, then `remove` shall refuse, show it, and change nothing: `off` leaves such an entry for the person, and removing the script would break it. |
| REQ-011 | Unwanted | If an update changes a hook that's on, then the entry in `loop.json` shall stay as the person approved it, the pull request shall show the old and the new, and `hooks on` shall offer the change as a new question. |
| REQ-015 | Unwanted | If an update would drop a script that a hook in `loop.json` runs, then `update` shall refuse, show the hook and say to turn it off first. |
| REQ-012 | Event-Driven | When `check` runs, it shall report as FAIL a hook whose script is missing, and as WARN one that differs from what its extension offers now. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001, REQ-002 | Each refusal changes nothing; a sound hook is recorded, listed, and not in `loop.json` | unit tests |
| AC-002 | REQ-003, REQ-004 | The text for a hook that may block and for one that can't; no, no terminal, and `--yes` | unit tests |
| AC-007 | REQ-014 | Missing, empty and present, by a dotted name | unit tests |
| AC-003 | REQ-005 to REQ-007 | `on` then `off` leaves the same settings and hooks, with a hand-written hook in the list; an edited `{python}` entry is taken out and printed, and a person's own is left and named | unit tests |
| AC-004 | REQ-008, REQ-010 to REQ-013, REQ-015 | Each, with the extension updated, removed, and its script deleted by hand | unit tests |
| AC-005 | REQ-009 | A `{python}` hook runs on Linux, macOS and Windows, from a Python whose path has a space | CI |
| AC-006 | Goals 1 to 3 | In a sandbox: `add review-replies`, merge, `hooks on`, one round of the loop, `remove` with the hook still on | live |

AC-006, 2026-12-24, on a trial branch of the private sandbox: all of it, with the
loop running the hook from `{python}` and nothing waiting to be answered. No
agent session ran. AC-005 is CI's.

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Turning hooks on inside `add`, even with a flag | SEC-001 |
| FS-002 | Letting an extension give a shell line | SEC-002 |
| FS-003 | Updating an entry in `loop.json` because the extension did | REQ-011 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | SPEC-006 SEC-002 stands. No `add`, `update`, `try` or loop run changes the hooks in `loop.json`. `remove` only takes out. |
| SEC-002 | An extension offers a script it placed, which was in the pull request a person read, and arguments with nothing a shell acts on. |
| SEC-003 | The guides and skills tell an agent to show a person what `hooks on` prints and wait for their yes before using `--yes`. This is a rule and not a lock: an agent that can edit `loop.json` can already add a hook, and git shows it only where the file is committed. |

## Privacy and Compliance Requirements

None identified for this spec.

## Infrastructure Requirements

None identified for this spec.

## Observability Requirements

None identified for this spec. The runner logs hooks as it does today.

## Database Requirements

None identified for this spec.

## Evaluation Requirements

None identified for this spec. No model is called.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | Standard library only, Python 3.9+, on Linux, macOS and Windows. |

## Dependencies

- SPEC-006, for the runner and its rules. SPEC-009, for the command.
- SPEC-010. `review-replies` and `findings` are the first two with a hook to offer.

## Out of Scope

- The gateway's own entries (SPEC-007), the ones with `for`. `show` lists them,
  and `on` and `off` leave them alone.

## Open Questions

All answered by Pat, 2026-12-24:

- [x] Q1. `hooks on` changes `loop.json` on this machine, as `./factory sessions
  on` does. A person who shares that file commits the change.
- [x] Q2. Removing an extension turns its hooks off as part of the removal.
- [x] Q3. `findings` can't check a fix without its scan command, and its hook
  would block every ticket made from a finding. So `on` refuses until the setting
  is there (REQ-014).
- [x] Q4. An agent may turn a hook on with `--yes`, once the person has seen what
  `on` prints and said yes (SEC-003).
- [x] Q5. Built for `2027.02`, then merged early, so it ships in `2027.01` (Pat, 2026-12-29).
