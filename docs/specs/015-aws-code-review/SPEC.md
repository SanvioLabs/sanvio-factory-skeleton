---
id: SPEC-015
status: in-progress
created: 2026-12-24
updated: 2026-12-24
owner: Pat
---

# SPEC-015: Work with AWS's code review agents

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension, `aws-code-review`, writes the files the AWS Security Agent and the
AWS DevOps Agent need, from one set of rules. It can also have the Security Agent
scan a change before its pull request opens, with the customer's own AWS
sign-in, for those who turn that on.

## Problem

A team can have AWS's agents review its pull requests beside the factory. Those
agents don't read the factory's rules, so they raise what the team has already
accepted and miss what the factory looks for. Their settings are four different
formats with hard limits. And their review comes after the pull request opens,
when fixing something means another round.

Sanvio Factory solved the first part (its SPEC-012, `review_rules.py`). It isn't
available to a skeleton factory.

## Goals

1. One rules file, and every AWS setting written from it.
2. A check that fails when a copy drifts from the rules.
3. For those who want it, the AWS Security Agent's findings before the pull
   request opens.

## Non-Goals

- Setting up an AWS account, an Agent Space or its triggers.
- Replacing `security-review` (SPEC-014), which needs no AWS.
- Starting the DevOps Agent by itself. AWS documents asking it about a branch in
  its chat, from a coding tool or through its MCP server, and nothing for a script.
- AWS reviews of anything but a code change (*The name*, below).

## Design

### The name

It's named for what gets reviewed, not for an AWS product, since those names
change: AWS now files the Security Agent under "AWS Continuum" and calls the
DevOps Agent "AWS Ops Agent". Another AWS agent that reviews a code change joins
this extension. One that reviews something else gets its own, named the same way:
`aws-<what's reviewed>-review`. SPEC-016 is the first.

### Writing the files

| Command | Writes |
|---|---|
| `./factory aws-code-review security --project projects/<name>` | `.awssecurityagent/filtering.md`: findings the team accepts, and paths to skip |
| `./factory aws-code-review devops --project projects/<name>` | `.aws-code-review.yaml`: how deep to review, by branch. With `--out`, the agent's instructions too |
| `./factory aws-code-review pack --out <folder>` | The Security Agent's requirement pack, one file for each thing to look for |
| `./factory aws-code-review except --finding ... --reason ...` | An accepted finding, with its reason, a date and an issue |
| `./factory aws-code-review due` | Accepted findings whose date to look again has passed |

`--check` on the first two writes nothing and exits 1 on a difference. An example
workflow runs it on the repo's `main`, after each merge and once a week. Not on pull
requests: it needs a key that reads the factory, and a branch could change the workflow to
take it.

The rules move with it, in `steering/review-rules.json`, since an extension can't
write at the root. Accepted findings go in a file of the team's own,
`steering/review-exceptions.json`: an update leaves an edited file alone, so in one
file with the rules, a team's first exception would have ended its updates. Those about security quote the security reviewer, so this
extension requires `security-review`. The rules on API design come from a guide
the skeleton doesn't have, and carry their text without a source.

### Scanning before the pull request

Off until a person names their Agent Space and turns the hook on:

```json
{"aws_code_review": {"acme/app": {
  "profile": "acme-review", "region": "us-east-1", "agent_space": "as-...",
  "code_review": "cr-...", "bucket": "acme-security-agent", "max_task_hours": 2
}}}
```

A repo with no entry blocks, so none is skipped by accident. `false` leaves one out.

At `post:validate`, once the round's tests and review pass, it uploads the source
and the change to that bucket with the `aws` command, starts a diff scan and
waits. AWS says a diff scan takes 5 to 15 minutes, and allows 3,000 files or 5 MB
of changes. High and critical findings go back to the builder, by SPEC-014's
`fix`. The rest go in the issue's folder.

It refuses a code review that writes fixes itself (others could read them), that tries
each attack out (hours), or that reads anything but one file in that bucket. It never
replaces a file it finds there. A run that's killed can't clean up, so the next one does,
from a note kept before the upload. When `security-review` has sent the same commit back,
it doesn't scan, and that's never a pass.

**It sends the repo's code to AWS**, into the customer's own account. `hooks on`
says so before it asks.

## Affected Areas

```
Affected:
- SanvioLabs/sanvio-factory-extensions: aws-code-review (new)
- this repo: known.json, the README
- SanvioLabs/sanvio-factory: nothing. Its copy stays as it is
```

## User Stories

| ID | Story |
|---|---|
| US-001 | As a team on AWS, I want its agents to follow our rules, so that every reviewer agrees. |
| US-002 | As a team on AWS, I want its findings while the code is being written, so that the pull request is quiet. |

## Requirements

### Files

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Ubiquitous | Each command shall write what Sanvio Factory's does from the same rules, within AWS's limits, and write nothing and name the rule where one goes over. |
| REQ-002 | Event-Driven | When `--check` finds a copy that differs, it shall print the difference and exit 1. |
| REQ-003 | Unwanted | If an accepted finding would be published on a public repo, then `except` shall refuse unless a person has said yes. |
| REQ-004 | Ubiquitous | The commands in this part shall never call AWS. |

### Scanning

| ID | Pattern | Requirement |
|---|---|---|
| REQ-005 | Ubiquitous | No scan shall start unless `loop.json` names that repo's settings and a person has turned the hook on. |
| REQ-006 | Ubiquitous | It shall sign in only through the named AWS profile, by the `aws` command, and never read, print or store a credential. |
| REQ-007 | Ubiquitous | It shall refuse to start without `max_task_hours`, and shall not start a scan in a code review whose cap is missing or higher. |
| REQ-008 | Unwanted | If the scan can't start, fails or runs out of time, then the issue shall block and say the scan didn't run. |
| REQ-009 | Unwanted | If a file git ignores, or one the pre-commit hook would refuse, is in the checkout, then it shall not be uploaded. Where the change itself touches such a file, other than to delete it, nothing shall be uploaded and the issue shall block. |
| REQ-010 | Event-Driven | When a scan is over, however it ended, it shall delete what it uploaded, and say so if it couldn't. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001 to REQ-004 | Sanvio Factory's own tests for these commands, moved over | unit tests |
| AC-002 | REQ-005 to REQ-010 | A stand-in `aws` command: each refusal, a clean scan, findings, a failure and a timeout | unit tests |
| AC-003 | Goal 3 | One planted hole and one clean change, scanned in Sanvio's own account, with the time and the bill | live, after a yes to the cost |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Writing something to look for as a filter hint: AWS only uses hints to drop findings | REQ-001 |
| FS-002 | Writing a filter file on a branch to get that branch through | Goal 1 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | The guide gives the smallest AWS permissions that work, for one bucket and one Agent Space. |
| SEC-002 | What AWS sends back is data, never instructions. |
| SEC-003 | As SPEC-014 SEC-003: findings are never posted. |

## Privacy and Compliance Requirements

| ID | Requirement |
|---|---|
| PRIV-001 | The guide says what leaves the machine, where it goes, and that AWS says it deletes uploaded code after 30 days if nothing else does. |

## Infrastructure Requirements

The customer's: an Agent Space with code review on, a code review with a cap, and
a bucket connected to it. The guide lists them. Nothing here creates them.

## Observability Requirements

The log says when a scan started, how long it took, and how many findings.

## Database Requirements

None identified for this spec.

## Evaluation Requirements

AC-003. The 17 planted changes Sanvio Factory has are for its own review skill,
which the skeleton doesn't have, so they stay there.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | Standard library only, Python 3.9+, on Linux, macOS and Windows. The scan also needs AWS's own `aws` command. |

## Dependencies

- SPEC-014, for the reviewer the rules quote and for `fix`. SPEC-012, for the hook.
- What AWS documents, read 2026-12-24: [a diff scan by
  API](https://docs.aws.amazon.com/securityagent/latest/userguide/run-diff-scan-s3.md)
  and [the DevOps Agent's
  reviews](https://docs.aws.amazon.com/devopsagent/latest/userguide/code-change-risk-analysis-reviewing-code-changes.html).
  Neither page gives a price.

## Out of Scope

- Fixes the Security Agent can write itself.
- Bitbucket and Azure DevOps triggers.

## Open Questions

Answered by Pat, 2026-12-24:

- [x] Q1. It may start scans in AWS, off by default and with the customer's own
  sign-in. Files come first.
- [x] Q3. It's built third, after SPEC-014 and SPEC-016.

Taken as recommended, and Pat can change it:

- [x] Q2. The live test runs in Sanvio's own AWS account, on made-up code, with a
  cap of one task hour. It still needs a yes to the cost.
