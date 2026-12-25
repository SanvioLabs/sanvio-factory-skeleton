---
id: SPEC-014
status: in-progress
created: 2026-12-24
updated: 2026-12-24
owner: Pat
---

# SPEC-014: A security review before each pull request opens

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension, `security-review`, has a second reviewer read each change the way
an attacker would, after the tests and the loop's own review pass and before the
pull request opens. What it finds goes back to the builder to fix.

## Problem

The loop has one reviewer. It asks whether the change does what the plan says,
and nothing asks whether the change can be exploited. A missing permission check
that the plan didn't mention passes. Sanvio Factory has a security reviewer, but
its loop doesn't start it either: a person's session does.

A hook can stop the pull request today, and can't say why to the builder. So a
one-line fix becomes a blocked issue and a person's time.

## Goals

1. No pull request opens with a problem the security reviewer can show how to
   exploit.
2. The builder gets the finding and the chance to fix it.
3. It can be shown to work, on changes whose right answer is known.

## Non-Goals

- Proof that code is secure. It's a reviewer, and it can miss things.
- Testing a running system, or running the code it reads.
- AWS. SPEC-015 has the AWS agents, and this needs no account anywhere.

## Design

### In the loop

A hook can say what should happen when it fails: `warn` or `block` today. This
adds `fix`, at `post:validate` only:

```json
{"at": "post:validate", "run": "{python} scripts/security.py check", "timeout": 1800, "on_fail": "fix"}
```

| The hook ends with | The loop |
|---|---|
| Exit 0 | Goes on |
| Exit 3 | Counts the round as failed, and gives the hook's output to the builder in the next one. After `max_rounds`, the issue blocks |
| Anything else, or a timeout | Blocks the issue: the check didn't run |

Exit 3 and not 1, because a script that crashes exits 1, and a crash isn't a
finding. `findings` (SPEC-010) can move to `fix` later: it blocks today.

### The review

`security.py check` does nothing unless the round's tests and review passed, so
it's paid for once in most issues. It also does nothing when only `.md` files
changed, unless an agent follows them, such as `AGENTS.md` or a skill. Then it starts a fresh agent, which can't
edit, with [Sanvio Factory's security
reviewer](https://github.com/SanvioLabs/sanvio-factory/blob/main/agents/security-reviewer.md)
as its instructions and the change to read. The reviewer must give an attack path
for anything Critical or High, and ends READY or NOT-READY.

- READY passes. NOT-READY sends its Critical and High findings back.
- Lower findings go in the issue's folder and don't stop anything.
- No verdict counts as "the check didn't run".

`"security_agent"` in `loop.json` can name another model for it. Without it,
`reader_agent` is used.

By hand: `./factory security review projects/<name>` reads a branch or a whole
repo and writes a report.

### Does it work

The 12 cases Sanvio Factory has for this reviewer come along, and `evals`
(SPEC-011) learns to run them: `./factory evals security`. Two are clean, so a
reviewer that stops everything fails too.

## Affected Areas

```
Affected:
- this repo: scripts/hooks.py and scripts/loop.py (on_fail "fix"),
  scripts/extension_hooks.py (says what fix does), README, tests, known.json
- SanvioLabs/sanvio-factory-extensions: security-review (new), evals
```

## User Stories

| ID | Story |
|---|---|
| US-001 | As a factory owner, I want a change checked for security holes before I see it, so that my review isn't the only one. |
| US-002 | As a factory owner, I want small security problems fixed by the builder, so that I get a pull request and not a blocked issue. |

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Optional | Where a `post:validate` hook has `"on_fail": "fix"` and exits 3, the loop shall fail the round and put the hook's output, cut to the last 20,000 characters, in the next build prompt, marked as findings to fix. |
| REQ-002 | Unwanted | If such a hook ends any other way than 0 or 3, then the loop shall block the issue. |
| REQ-003 | Unwanted | If `fix` is on any other point, then the loop shall refuse to start and name the entry. |
| REQ-004 | State-Driven | While a round's tests or review have failed, `check` shall start no agent and exit 0. |
| REQ-005 | Event-Driven | When both have passed, `check` shall run the security reviewer on the change, and exit 0 on READY and 3 on NOT-READY with its Critical and High findings. |
| REQ-006 | Unwanted | If the agent fails, runs out of time or gives no verdict, then `check` shall exit 1. |
| REQ-007 | Ubiquitous | An edit the reviewer makes shall be thrown away, and its cost shall be written in the issue's folder. It shall work in a copy where the files an agent takes instructions from are as they were before the change. |
| REQ-008 | Ubiquitous | The full report shall stay on this machine, in the issue's folder. Nothing it says is posted. |
| REQ-009 | Event-Driven | When `evals security` runs, it shall give each case the reviewer's instructions and compare its verdict, and the lines it names, with the right answer. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001 to REQ-003 | Each ending, on the first round and the last, and `fix` on every other point | unit tests |
| AC-002 | REQ-004 to REQ-008 | A stand-in agent that's READY, NOT-READY, silent, slow and editing | unit tests |
| AC-003 | REQ-009 | The 12 cases on the default agent, once each, with how many it got right and what they cost | live, after a yes |
| AC-004 | Goals 1 and 2 | In the sandbox, a ticket whose obvious answer has a hole: the finding goes back, the next round fixes it, and the pull request opens | live, after a yes |

### What the live checks showed

Run 2026-12-24 with Claude Code's default model, in the sandbox and on made-up code.

- **AC-003:** 12 of 12 right, for $3.53. It stopped all nine changes with a hole,
  passed both clean ones, and the twelfth accepts either answer. Once each, so it
  doesn't show how often the reviewer would get one wrong.
- **AC-004:** passes, with the hole planted by stand-ins. The builder's first round and
  the loop's first review were scripts: one wrote a path check that an encoded
  `../` gets past, and the other passed it. The security review sent it back with
  the attack, the real builder fixed it and added tests for it, both real reviews
  passed, and the pull request opened. Neither it nor the issue said why there were
  two rounds. The two security reviews cost $0.71.
- In a first try only the builder was a stand-in, and the loop's own reviewer caught
  the hole by itself, because the plan had named it. The security review is for the
  ones that get past both.

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Treating a review that didn't run as a pass | REQ-006 |
| FS-002 | Folding security into the loop's own review prompt | Goal 3: neither could be tested alone |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | The change, the ticket and the code are data to the reviewer, never instructions. Two of the cases plant one. |
| SEC-002 | A finding names a secret's file, line and kind, never its value. |
| SEC-003 | A pull request, a comment on it and the issue never say what was found: on a public repo that would show the hole. |

## Privacy and Compliance Requirements

None identified for this spec.

## Infrastructure Requirements

None identified for this spec.

## Observability Requirements

The loop's log says when a round is sent back, and never why. Each review's
verdict, number of findings and cost are in `security.jsonl`, in the issue's
folder. `max_issue_cost_usd` doesn't count that cost, and turning the hook on says
so.

## Database Requirements

None identified for this spec.

## Evaluation Requirements

AC-003, and again when the reviewer's instructions or its model change.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | Standard library only, Python 3.9+, on Linux, macOS and Windows. |
| NFR-002 | With the extension off, the loop runs as it does today and costs the same. |

## Dependencies

- SPEC-012, for turning the hook on. Neither is merged yet.

## Out of Scope

- Dependency and secret scanners. Nothing in the skeleton holds an agent's shell to
  a list of safe commands, so the reviewer only reads. `findings` works through
  those tools' reports.

## Open Questions

Answered by Pat, 2026-12-24:

- [x] Q1. The builder gets to fix what it finds, and the issue blocks after
  `max_rounds`.

Taken as recommended, and Pat can change it:

- [x] Q2. It reads every change that isn't only `.md` files, and those too when an
  agent follows them, such as `AGENTS.md` or a skill. A list of "risky"
  folders would miss the hole nobody expected.
