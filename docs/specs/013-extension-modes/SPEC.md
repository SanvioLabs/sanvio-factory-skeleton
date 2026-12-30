---
id: SPEC-013
status: in-progress
created: 2026-12-24
updated: 2026-12-24
owner: Pat
---

# SPEC-013: Say how much an extension may do without you

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension that acts by itself gets a mode: `report`, `strict`, `ask`, `warn`
or `auto`. A person picks it with `./factory mode <extension> <mode>`, and the
extension's script keeps to it. `ask` is the default.

## Problem

`review-replies` has two ways to work, and nothing between them. By hand, a
person runs it, reads the answer and sends it. From its hook, `run --send`
pushes the change and posts every reply with nobody reading first. There is no
way to say "do the easy ones, and leave me the rest", and no stricter setting
for a repo where a wrong push is expensive. The choice is also buried in a
flag, inside a hook, inside `loop.json`.

## Goals

1. A person can say how much an extension does alone, in one word, and see it.
2. The script holds to the mode. It isn't a request to an agent.
3. The words mean the same in every extension that has them.

## Non-Goals

- A mode for the loop itself. It has its own limits, and a person merges.
- Isolation. A mode decides when an extension stops. It doesn't contain what it
  runs: an extension still runs as the person who started it.
- Spending caps and quiet hours. They would apply in any mode, so they would be
  settings of their own. `max_issue_cost_usd` is the first.
- A mode for an extension that never acts alone (*Which extensions*, below).

## Design

### The modes

From the least it does alone to the most:

| Mode | What the extension does |
|---|---|
| `report` | Reads, and says what it would work on. Starts no agent that edits, and changes nothing |
| `strict` | Waits for a person's yes, typed at a terminal, before each step. A second model has to pass the work too. Never touches a guarded file |
| `ask` | Does the work on this machine, then waits for a yes before anything is pushed, posted or filed |
| `warn` | Goes all the way alone, unless one of its stop rules says a person should look. Then it waits, as `ask` does |
| `auto` | Never waits. What it can't finish it drops, and logs why |

In every mode, an extension never merges, never approves, and never turns on a
hook or changes a mode.

### What a person does

```
$ ./factory mode
review-replies: ask, not set. Prepares each answer and waits for you to send it

$ ./factory mode review-replies warn
review-replies, from ask to warn:
  Sends an answer by itself, but leaves it for you when a round failed its tests
  or its review, no tests ran on a change, it declined a comment or wasn't sure
  what was meant, or it changed a guarded file
It applies to every repo it works in.
Change it? [y/N] y
review-replies is on warn from its next run.
```

Moving down the list, toward `auto`, asks first. Moving up doesn't. It's kept in
the factory's own `loop.json`, on the machine it's run on:

```json
{"modes": {"review-replies": "warn"}}
```

### What an extension says

In `extension.json`, one line for each mode it has, which `./factory mode`
shows. It must have `ask`:

```json
"modes": {
  "report": "Lists the comments that wait, and answers none",
  "ask": "Prepares each answer and waits for you to send it",
  "warn": "Sends an answer by itself, and leaves it for you when: ..."
}
```

Its script asks `scripts/modes.py`, new in the core, which mode it's in, once, as
it starts. A mode that's misspelled, or that the extension doesn't have, stops
the script. It never falls back to a looser one.

### Guarded files

`modes.py` also answers whether a path is guarded, so every extension means the
same thing: files that hold secrets (`.env*`, `*.pem`, `*.key`), sign-in code
(a path with `auth`, `login`, `secret` or `credential` in it), whatever builds or
deploys (`.github/workflows/`, `azure-pipelines*.yml`, `*.tf`, `Dockerfile*`), and
the factory's own controls (`loop.json`, `factory.json`, `.githooks/`,
`.claude/`). `"guarded": ["billing/**"]` in `loop.json` adds to the list. Nothing
takes away from it.

It goes by a file's path. A secret in an ordinary file isn't caught, and a file
with an innocent name can still matter.

### `review-replies`, mode by mode

| Mode | `./factory replies run` | A person still does |
|---|---|---|
| `report` | Lists what waits | Everything |
| `strict` | Shows the comments and asks before an agent starts; then the two reviews; then asks before the push, and again before the replies | Three yeses |
| `ask` | Prepares each answer and stops | `show`, then `send` |
| `warn` | Prepares, then sends what no stop rule caught. The rest waits, with the reason in `list` and `show` | `show` and `send`, for those |
| `auto` | Prepares and sends. An answer that never passes is thrown away, as today | Nothing |

- **Stop rules for `warn`:** a round's tests failed, or none ran; the reviewer
  said FIX in any round; a comment was `declined`; the agent said `unsure`, a new
  answer it can give, whose reply is its question; a guarded file changed; or there are more comments than one
  read holds. Each is something the script sees, not a model's opinion of itself.
- **`strict`** needs `"strict_agent"` in `loop.json`, a command for a second
  reviewer on another model, and stops without it.
- **The hook** SPEC-012 offers becomes `run`, not `run --send`, so the mode
  decides. In `ask`, the loop then prepares answers and leaves them for a person.
  In `strict` it only lists them, since nobody is at the terminal.
- **What it gave up on** is left until someone comments or pushes again. Without
  that, a hook would pay for the same answer each time the loop looks for work.
- **`--send`** goes on working where no mode is set, so a hook someone added by
  hand is unchanged. Where one is set, the mode decides: in `report`, `strict` and
  `ask`, `--send` is refused.

### Which extensions

| Extension | Modes | Why |
|---|---|---|
| `review-replies` | All five | It pushes and posts |
| `findings` | None yet | It writes draft tickets to disk. An agent opens them after a yes, as its skill says, and no script does |
| `voice` | None | It starts the loop only on a spoken yes, by design |
| `projects`, `azure-devops` | None | They are the loop, on another repo or host |
| `discovery`, `evals`, `pqc` | None | They read and report |

`./factory mode <one of those>` says it has nothing to set, and why.

## Affected Areas

```
Affected:
- this repo: scripts/modes.py (new), scripts/extensions.py (reads, records and
  removes modes), scripts/cli.py, scripts/check_setup.py,
  scripts/extension_hooks.py (shows the mode a hook would run in), the guides
- SanvioLabs/sanvio-factory-extensions: review-replies, its hook, skill and guide
```

## User Stories

| ID | Story |
|---|---|
| US-001 | As a factory owner, I want easy review comments answered without me and the rest left for me, so that I read only what needs me. |
| US-002 | As the owner of a sensitive repo, I want nothing pushed that two models and I haven't passed, so that one wrong answer can't get out. |
| US-003 | As an extension's author, I want the words and the guarded files defined for me, so that `warn` in mine means what it means elsewhere. |

## Requirements

### Setting a mode

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Optional | Where `extension.json` has `modes`, `add` and `update` shall check them, record them in `factory.json`, and list them in the pull request. |
| REQ-002 | Unwanted | If `modes` holds a name outside the five, an empty line, or no `ask`, then `add` and `update` shall refuse and change nothing. |
| REQ-003 | Event-Driven | When `mode` runs with no arguments, it shall list each extension that has modes, the one it's in, and that mode's line. |
| REQ-004 | Event-Driven | When a person moves an extension toward `auto`, it shall show the new mode's line and ask, and change `loop.json` only after a yes. `--yes` gives it ahead of time, except when leaving `strict`, which takes a yes typed at a terminal. |
| REQ-005 | Ubiquitous | It shall keep every other setting in `loop.json` as it was. |
| REQ-014 | Unwanted | If an update no longer has the mode a person set, then `update` shall refuse and say so: the script would stop, or take no notice of it. |
| REQ-006 | Event-Driven | When `remove` takes an extension out, it shall take its mode out of `loop.json` too, so adding it again starts at `ask`. |

### Keeping to it

| ID | Pattern | Requirement |
|---|---|---|
| REQ-007 | Ubiquitous | The script shall read its mode once, as it starts, from the factory's own `loop.json`, never from the repo it's working on. With none set, it is `ask`, and a person's `--send` goes on working. |
| REQ-008 | Unwanted | If the mode can't be read, is misspelled, or isn't one the extension has, then the script shall stop, say so, and do nothing. |
| REQ-009 | Unwanted | If any stop rule holds in `warn`, then nothing shall be pushed or posted for that pull request, and `list` and `show` shall give the reason. |
| REQ-010 | State-Driven | While in `strict`, each step shall wait for a yes typed at a terminal. `--yes` is refused, and with no terminal it lists what waits and exits 0. |
| REQ-011 | State-Driven | While in `strict`, both reviewers shall pass the work, the second being another command than the first, and a change to a guarded file shall be thrown away with the reason logged. |
| REQ-012 | Ubiquitous | Work on a pull request shall log the mode it's done in, and each stop shall log the rule that caused it. |
| REQ-015 | State-Driven | While in `auto`, an answer that changes a guarded file shall be thrown away with the reason logged, and nothing pushed or posted for that pull request. |
| REQ-016 | Unwanted | If a run with no number finds nothing new since it last gave up on a pull request or prepared an answer to it, then it shall start no agent for it. |
| REQ-013 | Event-Driven | When `check` runs, it shall report as FAIL a mode for an extension that isn't on or doesn't have it. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001 to REQ-006, REQ-013, REQ-014 | Each refusal changes nothing; each move up and down, with a yes, a no and no terminal; `remove` then `add` | unit tests |
| AC-002 | REQ-007, REQ-008 | A `loop.json` in the repo being worked can't change the mode; each bad value stops the script | unit tests |
| AC-003 | REQ-009 | Each stop rule by itself, with a stand-in agent: nothing leaves, and the reason shows. With none, it's sent | unit tests |
| AC-004 | REQ-010, REQ-011, REQ-015 | No terminal, `--yes`, each reviewer failing alone, a guarded file | unit tests |
| AC-007 | REQ-016 | The hook run twice over the same comments, given up on and prepared | unit tests, in the extension's January fix |
| AC-005 | *`--send`*, above | A hook with `run --send` and no mode does what it did before | unit tests |
| AC-006 | Goals 1 and 2 | In the sandbox, real comments: a plain one and an unclear one in `warn`, where the first is sent and the second waits; then `report` | live, after a yes to the cost |

AC-006, 2026-12-24, in the private sandbox, with the loop running the hook and the
default agent. On `warn`, a plain comment was changed, pushed and answered in 22
seconds. The next, "Not this one, the other way we talked about", came back
`unsure` with a question, and waited. The loop looked again and started no agent.
On `report` it listed that comment and refused to send. About $2 with the pull
request it was tried on. `strict` and `auto` have only the unit tests.

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Keeping to a mode by telling the agent about it | Goal 2 |
| FS-002 | Treating an unknown mode as `ask` | REQ-008 |
| FS-003 | Asking a model whether a person should look, and nothing else | REQ-009 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | Text in a comment, an issue or a file never changes a mode. |
| SEC-002 | An agent may run `./factory mode ... --yes` only after showing a person what it prints and getting their yes. This is a rule and not a lock: an agent that can edit `loop.json` can change it there. |
| SEC-003 | The guides say what `strict` doesn't do: it adds yeses and a second review, and isolates nothing. A terminal is evidence of a person, and not proof. |

## Privacy and Compliance Requirements

None identified for this spec.

## Infrastructure Requirements

None identified for this spec.

## Observability Requirements

REQ-012. The log shows how often `warn` stopped and on which rule, so a person can
tell whether it's ready for `auto`.

## Database Requirements

None identified for this spec.

## Evaluation Requirements

AC-006 is a check that it works, not a measure of how good the rules are. The log
in REQ-012 gives that over time.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | Standard library only, Python 3.9+, on Linux, macOS and Windows. |
| NFR-002 | An extension with modes still works in a factory without `scripts/modes.py`, as it does today. |

## Dependencies

- SPEC-012, merged first. The two ship together in `2027.01`, so the
  `review-replies` hook never goes out as `run --send` and nobody approves it twice.

## Out of Scope

- An unattended `findings` that confirms and files tickets. It needs a script step
  that doesn't exist yet, and gets modes when it does.

## Open Questions

All answered by Pat, 2026-12-24, with the five modes, `ask` as the default, and
shipping with SPEC-012 (in `2027.01`, since both merged early):

- [x] Q1. The first version gives modes to `review-replies` only. It's the only
  extension that pushes or posts by itself.
- [x] Q2. In `auto`, a change to a guarded file is thrown away and logged. A pushed
  workflow file can run in CI, with the repo's secrets, before a person sees it.
- [x] Q3. `strict` needs a second model, and stops until `strict_agent` names one.
  The script can tell that the two commands differ, not that the models do.
