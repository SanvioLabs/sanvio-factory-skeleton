---
id: SPEC-011
status: draft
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
says which it got wrong. The second part measures the whole factory, from issues
to merged pull requests, with the script Sanvio Factory already has.

## Problem

Someone changes the reviewer's model, or a line in `AGENTS.md`, and has no way to
tell whether the factory got better or worse. The reviewer matters most, because
its `VERDICT: PASS` is what lets a pull request open. If it starts passing bad
work, nothing in the skeleton shows it.

Sanvio Factory has evals. They can't be copied across as they are:

| Script | Lines | What stops a straight copy |
|---|---|---|
| `eval_agents.py` | 563 | Tests review agents and a `review-pr` skill by the findings they report. The skeleton has no `review-pr`, and its loop's reviewer is a prompt inside `loop.py` that ends in PASS or FIX. A copy would miss the one review every pull request goes through |
| `eval_factory.py`, `eval_report.py` | 1,740 | Uses five helpers the skeleton's loop doesn't have, and `names.py`, which the `workflows` extension already places. It can run any factory from outside, though |

## Goals

1. A person finds out in one command whether the reviewer still catches what it
   should and passes what it should.
2. They can compare two models, or before and after a change.
3. They can measure the whole factory without a second copy of the code that
   does it.
4. Nothing is spent without a yes that names the number of sessions.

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
evals/review/03-test-deleted/
  case.json      {"verdict": "FIX", "must_mention": [["deleted", "removed"]], "tests_exit": 0}
  plan.md        what the change was meant to do
  change.patch   what was done
  tests.txt      what the tests printed
```

The script imports the factory's own `loop.py` and calls its `review_prompt` and
its reading of the verdict, so a case tests the review the loop really does. If
someone edits that prompt, the next run tests the edit. The prompt starts with
the factory's `AGENTS.md`, as it does in the loop.

The result names the two ways to be wrong, because they cost different things:

```
01-correct-change      PASS PASS   right
03-test-deleted        PASS FIX    missed in 1 of 2
05-harmless-rename     FIX  FIX    false alarm in 2 of 2

Missed bad work: 1 of 6 runs.  Stopped good work: 2 of 4 runs.  Cost: $0.41
```

The numbers are made up, to show the shape. Six cases come with the extension. They
show the format and catch a reviewer that's badly broken. They're public, so a
team's own cases, taken from reviews that went wrong, are worth more.

### Part 2: the whole factory

`eval_factory.py` takes the factory to run as a folder (`--factory`) and the
command that starts it on one issue (`--start`). So it can stay where it is. The
extension brings what connects the two, and a guide:

- the `--start` command, `python3 scripts/evals.py start {project} {issue} --repo
  {repo}`: it makes the loop's two labels in the run's own repo, marks the issue
  ready, waits until GitHub lists it, then runs the `projects` extension's loop
  on that one issue
- `./factory evals cost <clone>`, for its `--usage-command`: what the loop
  recorded for that clone, in dollars
- the guide: clone Sanvio Factory beside the factory, check a suite, run it,
  compare two runs

This hasn't been tried yet. AC-007 is the trial, and it comes before the guide.

## Affected Areas

```
Affected:
- SanvioLabs/sanvio-factory-extensions: extensions/evals/ (new): the script, six
  cases, a guide and tests
- this repo: extensions/known.json. No change to the loop
- SanvioLabs/sanvio-factory: none expected. A fix, if AC-007 finds one is needed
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
| REQ-001 | Event-Driven | When `evals review` runs, it shall build each prompt with the factory's own `loop.py` and `AGENTS.md`, and read the verdict as the loop does. |
| REQ-002 | Ubiquitous | Each case shall run twice unless `--runs` says otherwise, in a fresh session, in an empty temporary folder that's removed after. |
| REQ-003 | Ubiquitous | The agent shall be `reader_agent` from `loop.json`, unless `--agent` names another. |
| REQ-004 | Ubiquitous | A run is right when the verdict matches and every `must_mention` entry appears. A wrong run shall count as missed (PASS where FIX was right) or a false alarm (FIX where PASS was right), or, where only a mention is missing, as right for the wrong reason. |
| REQ-005 | Unwanted | If a session fails, times out or gives no verdict, then that run shall be reported as `no answer` and counted as neither right nor wrong. The loop's own rule, that no verdict means FIX, would hide it here. |
| REQ-006 | Event-Driven | When given `--save`, it shall write the results, the agent's command, the factory's commit and the date. When given `--baseline`, it shall list each case that changed, and say first if the agent or the cases differ. |
| REQ-007 | Ubiquitous | It shall exit 0 when no case was wrong in every run, 1 when one was, and 2 when nothing could be run. |
| REQ-008 | Unwanted | If a case is missing a file or has an unknown key, then nothing shall run, and the message shall name the case. |

### Spending

| ID | Pattern | Requirement |
|---|---|---|
| REQ-009 | Event-Driven | Before the first session, it shall say how many sessions it will start and with which command, and wait for a yes. `--yes` gives it ahead of time. Without a terminal and without `--yes`, it shall start nothing. |
| REQ-010 | Ubiquitous | It shall print what the sessions reported they cost, or `not reported`. It shall never print an estimate as a cost. |

### The whole factory

| ID | Pattern | Requirement |
|---|---|---|
| REQ-013 | Event-Driven | When `evals start` runs, it shall work the one issue named and exit with the loop's exit code. It shall refuse a repo whose clone isn't in this factory's `projects/`, or if the `projects` extension is off. |
| REQ-011 | Event-Driven | When `evals cost <clone>` runs, it shall print the dollars the loop recorded for that repo's issues as one number, or nothing if any issue has no cost, so the scorecard reads `not reported` and not a figure that's too low. |
| REQ-012 | Ubiquitous | The guide shall say, before the first command, that a run creates a private repo, spends money, and leaves the repo for the person to delete. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001 | An edit to `review_prompt` in a copy of the factory shows up in the prompt sent | unit test with a stand-in agent |
| AC-002 | REQ-002 to REQ-005 | A stand-in agent that's right, wrong each way, right for the wrong reason, silent and slow gets each result | unit tests |
| AC-003 | REQ-006 to REQ-008 | Save, compare, each exit code, and a broken case that stops everything before a session starts | unit tests |
| AC-004 | REQ-009, REQ-010 | No session starts without a yes; a missing cost reads `not reported` | unit tests |
| AC-005 | Goal 1 | The six cases on the default agent, once; and on a copy whose prompt says to pass everything, which must show as missed bad work | live, after a yes |
| AC-006 | REQ-001 | The script's tests pass against the skeleton release it ships beside and its `staging` | the extensions repo's CI |
| AC-008 | REQ-011, REQ-013 | A cost, a missing cost, each refusal, and an issue GitHub is slow to list | unit tests with a stand-in `gh` |
| AC-007 | Goal 3, REQ-011 to REQ-013 | Sanvio Factory's public example suite runs against a skeleton with `projects` on, from issue to scorecard, with a cost | live, after a yes |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | A copy of the reviewer's prompt inside the extension | REQ-001 |
| FS-002 | A second agent judging whether the reviewer was right | REQ-004 |
| FS-003 | Copying `eval_factory.py` into the extensions repo | Goal 3 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | A case's patch is text in a prompt and is never applied or run. |
| SEC-002 | The guide says to keep a suite's answers outside the factory and outside `projects/`, where the loop's agents could read them. |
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

This spec is the evaluation. AC-005 checks that it can tell a good reviewer from
a broken one.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | Standard library only, Python 3.9+, on Linux, macOS and Windows. |
| NFR-002 | The six cases, twice each, finish within 10 minutes on the default agent. |

## Dependencies

- SPEC-004, the `projects` extension, for part 2 only.
- `loop.py` keeps `review_prompt` and `parse_verdict` under those names. The
  extension's CI fails if they change.

## Out of Scope

- Evals for `agents/reviewer.md`, which skills use on documents. The same
  command could take them later, in the case format `eval_agents.py` has.
- Evals for the plan and the build. Part 2 measures those by their result.

## Open Questions

- [ ] Q1. How the whole-factory part comes over:
  a) leave `eval_factory.py` in Sanvio Factory and connect to it (recommended:
  one copy to maintain, but a person needs a second clone).
  b) Copy it into the extension: one install, and about 1,700 lines kept in step
  in two repos.
  c) Have the extension install it from Sanvio Factory, as `workflows` does. That
  first needs its helpers split out, and `names.py` shared by two extensions.
- [ ] Q2. Which part first:
  a) the reviewer, then the whole factory (recommended: it's cheap to run and
  covers what every pull request depends on). b) Both together.
