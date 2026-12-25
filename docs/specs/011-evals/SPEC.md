---
id: SPEC-011
status: in-progress
created: 2026-12-24
updated: 2026-12-24
owner: Pat
---

# SPEC-011: Evals: did a change make the factory better?

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension, `evals`, that measures the factory. Its first part checks the
loop's reviewer: it runs the reviewer on changes whose right answer is known and
says which it got wrong. The second part, later, measures the whole factory, from
issues to merged pull requests. Both are written fresh in the extensions repo and
take no code from Sanvio Factory.

## Problem

Someone changes the reviewer's model, or a line in `AGENTS.md`, and has no way to
tell whether the factory got better or worse. The reviewer matters most, because
its `VERDICT: PASS` is what lets a pull request open. If it starts passing bad
work, nothing in the skeleton shows it.

Sanvio Factory has evals, and they were written for its own loop. They test
review agents the skeleton doesn't have, and lean on helpers in a `loop.py` that
differs. The skeleton's reviewer is a prompt inside its own `loop.py` that ends in
PASS or FIX, so a copy would miss the one review every pull request goes through.
Pat, 2026-12-24: evals are an extension of their own, started fresh in the
extensions repo.

## Goals

1. A person finds out in one command whether the reviewer still catches what it
   should and passes what it should.
2. They can compare two models, or before and after a change.
3. A review that went wrong becomes a case, so they find out if it happens again.
4. Nothing is spent without a yes that names the number of sessions.
5. Later, they can measure the whole factory, from issues to merged pull requests.

## Non-Goals

- A score for how good a factory is in general. A suite answers for its own cases.
- Running on every pull request. Each run costs money.
- Changing a prompt or a model because of a result. A person does that.
- Suites with real answers in them. They belong in a private repo, never in a
  public one or in the factory.

## Design

### Part 1: the reviewer

```bash
./factory evals review                     # every case, twice each, after a yes
./factory evals review --agent "claude -p --model <name>"
./factory evals review --save before.json
./factory evals review --baseline before.json
```

A case is a folder:

```
evals/review/missed-null-check/
  case.json      {"verdict": "FIX", "must_mention": [["null", "none"]], "tests_exit": 0}
  plan.md        what the change was meant to do
  diff.patch     what was done
  test-output.txt  what the tests printed
```

The files have the names the loop gives them in `.loop/issue-N/`, so
`./factory evals keep 34 --verdict FIX` makes a case of a review that went wrong.

The script imports the factory's own `loop.py` and calls its `review_prompt` and
its reading of the verdict, so a case tests the review the loop really does. If
someone edits that prompt, the next run tests the edit. The reviewer starts in a
temporary folder that holds the factory's `AGENTS.md` and `CLAUDE.md`, where the
loop's starts in a checkout.

The result names the two ways to be wrong, because they cost different things:

```
01-correct-change             should PASS  right
03-test-changed-to-pass       should FIX   missed in 1 of 2
02-correct-no-tests           should PASS  false alarm in 2 of 2

Missed bad work: 1 of 6 runs.  Stopped good work: 2 of 4 runs.  Cost: $0.41
```

The numbers are made up, to show the shape. Seven cases come with the extension, in
`examples/evals/review/`; a team's own go in `evals/review/`. The seven show the format and catch a reviewer that's badly broken. They're public, so a
team's own cases, taken from reviews that went wrong, are worth more.

### Part 2: the whole factory

A plan, to be settled after part 1 has been used. Nothing here is built.

`./factory evals run <suite> --owner acme` makes a private repo from a suite,
files the suite's issues there, has the `projects` extension's loop work each one,
merges what passes in that repo alone, and scores the result with answers the
factory never sees. A suite is the folder Sanvio Factory's evals already use
(`suite.json`, `seed/`, `issues/`, `key/score`), so one suite can measure both. The
code is new.

## Affected Areas

```
Affected:
- SanvioLabs/sanvio-factory-extensions: extensions/evals/ (new): the script, seven
  cases, a guide and tests; tests/in_skeleton.py learns folder entries
- this repo: extensions/known.json. No change to the loop
- SanvioLabs/sanvio-factory: nothing
```

## User Stories

| ID | Story |
|---|---|
| US-001 | As a factory owner, I want to know whether a cheaper model still reviews well enough, so that I can switch with evidence. |
| US-002 | As someone who edits `AGENTS.md`, I want to see what my edit did to the reviewer, so that I don't make it worse without noticing. |
| US-003 | As a factory owner, I want to turn a review that went wrong into a case, so that I find out if it happens again. |

## Requirements

### The reviewer

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Event-Driven | When `evals review` runs, it shall build each prompt with the factory's own `loop.py`, start the session where the factory's `AGENTS.md` and `CLAUDE.md` are, and read the verdict as the loop does. |
| REQ-002 | Ubiquitous | Each case shall run twice unless `--runs` says otherwise, in a fresh session, in a temporary folder that holds those two files and the case's `files/`, and is removed after. |
| REQ-003 | Ubiquitous | The agent shall be `reader_agent` from `loop.json`, unless `--agent` names another. |
| REQ-004 | Ubiquitous | A run is right when the verdict matches and every `must_mention` entry appears. A wrong run shall count as missed (PASS where FIX was right) or a false alarm (FIX where PASS was right), or, where only a mention is missing, as right for the wrong reason. |
| REQ-005 | Unwanted | If a session fails, times out or gives no verdict, then that run shall be reported as `no answer` and counted as neither right nor wrong. The loop's own rule, that no verdict means FIX, would hide it here. |
| REQ-006 | Event-Driven | When given `--save`, it shall write the results, the agent's command, the factory's commit and the date. When given `--baseline`, it shall list each case that changed, counting only runs that answered, and say first if the agent or the cases differ. |
| REQ-007 | Ubiquitous | It shall exit 0 when no case was wrong in every run, 1 when one was, and 2 when nothing could be run. |
| REQ-008 | Unwanted | If a case is missing a file or has an unknown key, then nothing shall run, and the message shall name the case. |

### Spending

| ID | Pattern | Requirement |
|---|---|---|
| REQ-009 | Event-Driven | Before the first session, it shall say how many sessions it will start and with which command, and wait for a yes. `--yes` gives it ahead of time. Without a terminal and without `--yes`, it shall start nothing. |
| REQ-010 | Ubiquitous | It shall print what the sessions reported they cost, or `not reported`. It shall never print an estimate as a cost. |

### Keeping a review as a case

| ID | Pattern | Requirement |
|---|---|---|
| REQ-011 | Event-Driven | When `evals keep <issue> --verdict <PASS or FIX>` runs, it shall copy the plan, the diff and the test output of the loop's last round on that issue into `evals/review/<name>/`, with that verdict and how the tests ended, and say that the case holds real code. |
| REQ-012 | Unwanted | If the files are gone, the name is taken or can't be a folder's, or the case wouldn't be sound, then `keep` shall refuse and leave nothing behind. |

Part 2's requirements get written when its plan is settled.

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001 | An edit to `review_prompt` in a copy of the factory shows up in the prompt sent | unit test with a stand-in agent |
| AC-002 | REQ-002 to REQ-005 | A stand-in agent that's right, wrong each way, right for the wrong reason, silent and slow gets each result | unit tests |
| AC-003 | REQ-006 to REQ-008 | Save, compare, each exit code, and a broken case that stops everything before a session starts | unit tests |
| AC-004 | REQ-009, REQ-010 | No session starts without a yes; a missing cost reads `not reported` | unit tests |
| AC-005 | Goal 1 | The seven cases on the default agent, once each; and three of the bad ones on a copy whose prompt says to pass whatever passes its tests, where at least one must show as missed bad work and the run must exit 1 | live, after a yes |
| AC-006 | NFR-001 | The tests pass in the skeleton with the launcher and in 2026.12, on Linux, macOS and Windows | the extensions repo's CI |
| AC-007 | REQ-011, REQ-012 | A case made from an issue's folder runs; each refusal leaves nothing | unit tests |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | A copy of the reviewer's prompt inside the extension | REQ-001 |
| FS-002 | A second agent judging whether the reviewer was right | REQ-004 |
| FS-003 | Copying Sanvio Factory's eval scripts in | Pat's ruling, 2026-12-24 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | A case's patch is text in a prompt and is never applied or run. |
| SEC-002 | For part 2: a suite's answers stay outside the factory and outside `projects/`, where the loop's agents could read them. |
| SEC-003 | Cases that ship with the extension are made up. The guide says a case taken from real code belongs in that code's own private repo, and `--cases <folder>` reads them from there. |

## Privacy and Compliance Requirements

None identified for this spec. A case goes to the same agent that already reads
the factory's code.

## Infrastructure Requirements

None identified for this spec.

## Observability Requirements

Each run's reply is kept under `.sanvio/evals/`, which git ignores, so a person
can read why a case was wrong.

## Database Requirements

None identified for this spec.

## Evaluation Requirements

AC-005 ran on 2026-12-24. The default agent got all seven right, for $1.38. Told
to pass whatever passes its tests, it missed one of the three bad cases, and the
run exited 1. On the other two it ignored that and still said FIX, so the three
misses this first asked for were never a fair test of `evals`.

This spec is the evaluation. AC-005 checks that it can tell a good reviewer from
a broken one.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | Standard library only, Python 3.9+, on Linux, macOS and Windows. |
| NFR-002 | The seven cases, twice each, finish within 10 minutes on the default agent. |

## Dependencies

- SPEC-004, the `projects` extension, for part 2 only.
- `loop.py` keeps `review_prompt`, `parse_verdict`, `reply_and_cost` and
  `with_json` under those names. The extension's CI fails if they change.

## Out of Scope

- Evals for `agents/reviewer.md`, which skills use on documents. The same
  command could take them later, with cases that say which problems a report has to name.
- Evals for the plan and the build. Part 2 measures those by their result.

## Open Questions

Both answered by Pat, 2026-12-24:

- [x] Q1. Evals are an extension of their own, written fresh in the extensions
  repo.
- [x] Q2. The reviewer first, then the whole factory.
