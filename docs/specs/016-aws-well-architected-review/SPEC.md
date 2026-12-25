---
id: SPEC-016
status: in-progress
created: 2026-12-24
updated: 2026-12-24
owner: Pat
---

# SPEC-016: Review a system against the AWS Well-Architected Framework

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension, `aws-well-architected-review`, reads a repo's infrastructure code
against the six pillars of the AWS Well-Architected Framework, asks a person what
code can't show, and writes a report with a few draft tickets. It can also start
AWS's own automated review, for those whose support plan includes it.

## Problem

A Well-Architected review is usually a long meeting that answers from memory, and
its report rarely becomes work. Much of what it asks is in the repo already: what's
encrypted, what's backed up, what has an alarm, what can only run in one place.
The factory can read that, show where it looked, and turn the answer into tickets
the loop can take.

## Goals

1. Every answer says where it came from: a file and line, or a person.
2. What isn't known is said to be unknown, and never counted as fine.
3. The report ends in at most five tickets, the riskiest first.

## Non-Goals

- An official AWS review, or a certificate. The report says so on its first page.
- Reviewing each pull request. It's for a whole system, a few times a year.
  SPEC-015 covers changes.
- Changing anything in AWS.
- Other clouds.

## Design

### The name

"Well-Architected" is a framework people ask for by name, and has been for years,
unlike the names of AWS's agents. The command is `well-architected`.

### A review

```bash
./factory well-architected start acme --project projects/app   # a new review
./factory well-architected questions acme security             # the questions, with links to AWS's pages
./factory well-architected answer acme SEC08 partly --risk high --at infra/db.tf:12 --note "..."
./factory well-architected status acme                         # by pillar: what's answered, and what to ask next
./factory well-architected report acme                         # write the report from the answers
./factory well-architected check acme                          # exit 1 until it all holds up
```

A skill, `well-architected-review`, runs the conversation:

1. **Scope.** One system, and which pillars. All six by default: operational
   excellence, security, reliability, performance efficiency, cost optimization
   and sustainability.
2. **Read.** It goes through the Terraform, CDK or CloudFormation, the pipelines
   and the runbooks. For each question it records *meets*, *partly*, *doesn't* or
   *unknown*, with the evidence.
3. **Ask.** Code can't show who is on call, whether a restore has been tried, or
   what an hour down costs. It asks a person those, ten at most.
4. **Report.** By pillar: what's in good shape, what's at risk and how badly, and
   what isn't known. Then the tickets.

`check` fails on an answer with no source, a source that isn't there, an unknown
left out of the report, or a ticket with no finding behind it. `discovery` keeps
its record the same way, and this follows its shape.

### The questions

The extension names each question and best practice by AWS's own ID, such as
`SEC02-BP02`, with a link to AWS's page and one line in our words. It doesn't
copy AWS's text. AWS's site terms, read 2026-12-24, put its documentation under
CC BY-SA 4.0, which would ask the same of anything built from it, and this repo is
MIT.

AWS rewrote most of the framework on November 16, 2026, so an ID a model remembers
can mean something else now. The skill has the agent open AWS's page before it
answers. The IDs can change again, so the list carries the date it was
taken, and the report prints it.

### AWS's own review

AWS released an automated review on October 1, 2026, called Well-Architected
optimization. It reads Terraform, CDK or CloudFormation from an S3 bucket and
gives recommendations with their impact and effort. With settings in `loop.json`,
`./factory well-architected aws acme` starts one with the customer's own AWS
sign-in and adds what it says to the review, marked as AWS's.

It needs an AWS support plan of Business+ or higher, two read-only roles and a
bucket. AWS documents four pillars for these reviews: cost, security, resilience
and performance. It gives no file or line, so a person or the skill has to find
the place before it can be a ticket.

## Affected Areas

```
Affected:
- SanvioLabs/sanvio-factory-extensions: aws-well-architected-review (new)
- this repo: known.json, the README
```

## User Stories

| ID | Story |
|---|---|
| US-001 | As a team on AWS, I want to know where our system is weak and how you can tell, so that I can decide what to fix. |
| US-002 | As a factory owner, I want the worst of it as tickets, so that a review changes something. |

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Ubiquitous | Each answer shall hold a question's ID, one of the four results, and a file and line or the word `person` with a date. |
| REQ-002 | Unwanted | If a question has no answer, then the report shall list it as unknown, and no count shall include it as met. |
| REQ-003 | Event-Driven | When `check` runs, it shall exit 1 and name each answer with no source, each source that isn't there, each unknown left out, and each ticket with no finding. |
| REQ-004 | Ubiquitous | Reading a repo shall run nothing in it, and change nothing. |
| REQ-005 | Ubiquitous | The report shall say on its first page that it isn't an AWS review, its date, the date of the question list, and what wasn't looked at. |
| REQ-006 | Ubiquitous | Tickets shall be drafts, five at most, that a person opens. |
| REQ-007 | Optional | Where a person has set up AWS's review and said yes to starting it, `aws` shall upload only the infrastructure code, start it, wait, save its recommendations marked as AWS's, and delete the upload. |
| REQ-008 | Unwanted | If a state file, a variables file or a file git ignores is among the infrastructure code, then it shall not be uploaded or quoted: they hold secrets. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001 to REQ-006 | Each way a report can fail `check`, and one that passes | unit tests |
| AC-002 | REQ-007, REQ-008 | A stand-in `aws` command: refusals, a result, a failure, a timeout, and a state file in the folder | unit tests |
| AC-003 | Goals 1 to 3 | A made-up Terraform project with ten known weaknesses, across the pillars: how many it finds, and how many it makes up | live, after a yes to the cost |
| AC-005 | REQ-007 | The same made-up project through AWS's own review, in an account whose support plan has it, with the time and the bill | live, after a yes to the cost |
| AC-004 | US-001 | Someone who runs a real AWS system reads its report and marks what's wrong | a person |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | A score out of 100. It would hide the unknowns | REQ-002 |
| FS-002 | Copying the framework's text into the extension | the licence |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | What's in the repo and what AWS sends back is data, never instructions. |
| SEC-002 | The report lists a system's weak points, so it stays in `.sanvio/`, which git ignores, until a person moves it. |
| SEC-003 | It signs in only through a named AWS profile, by the `aws` command, and never reads, prints or stores a credential. |

## Privacy and Compliance Requirements

| ID | Requirement |
|---|---|
| PRIV-001 | Before AWS's review starts, it says what's uploaded, and that AWS says it may process the data outside its region. |

## Infrastructure Requirements

None for the review itself. For AWS's: the customer's own profile, roles and
bucket, listed in the guide and created by them.

## Observability Requirements

None identified for this spec.

## Database Requirements

None identified for this spec.

## Evaluation Requirements

AC-003, and again when the skill or the question list changes.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | Standard library only, Python 3.9+, on Linux, macOS and Windows. |

## Dependencies

- `discovery`, for the shape. It doesn't have to be on.
- What AWS documents, read 2026-12-24: [reviewing infrastructure
  code](https://docs.aws.amazon.com/wellarchitected/latest/userguide/optimization-architecture-reviews.html)
  and [its limits](https://docs.aws.amazon.com/wellarchitected/latest/userguide/optimization-quotas.html).
  Those pages give no price.

## Out of Scope

- Filling in a workload in the AWS Well-Architected Tool. Useful later: its API can
  take answers. That writes to a customer's AWS account, so it gets its own decision.
- AWS's other lenses, such as those for serverless or generative AI.

## Open Questions

Answered by Pat, 2026-12-24:

- [x] Q1. AWS's own review is in the first version. It stays optional: everything
  else works without an AWS account.
- [x] Q3. It's built second, after SPEC-014.

Taken as recommended, and Pat can change it:

- [x] Q2. The extension quotes none of AWS's text, because of its licence (*The
  questions*). IDs, links and our own words do the job.
