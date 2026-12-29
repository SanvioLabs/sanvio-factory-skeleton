---
id: SPEC-010
status: in-progress
created: 2026-12-24
updated: 2026-12-24
owner: Pat
---

# SPEC-010: Findings: from a scanner's report to a checked fix

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension, `findings`, that reads a scanner's report, drafts a few tickets a
person picks from, and checks each fix by running the scanner again before the
pull request opens. One path serves two jobs: paying down technical debt, and
fixing security findings. The loop does the fixing, as it does today.

## Problem

A team with a scanner has a list of hundreds of problems and nobody working
through it. The factory could, but getting there is all by hand: read the
report, decide what's real, write tickets the loop can work, then run the scan
again to see whether the fix worked. The last step is the one that gets skipped.
The loop's tests and reviewer can both pass a change that leaves the scanner's
finding where it was, or that silences the scanner instead of fixing the code.

## Goals

1. A person goes from a report to a few good tickets in one sitting.
2. A pull request for a finding opens only if a new scan says the finding is
   gone, or it says plainly that nothing was checked.
3. Silencing the scanner never counts as a fix.
4. No secret and no unfixed vulnerability leaks through a ticket.

## Non-Goals

- Being a scanner, or choosing one. The person brings the tool.
- Labelling a ticket `loop-ready`. A person does that, as for any other ticket.
- Fixing everything. It drafts at most five tickets at a time.
- Operations work, such as alarms and incidents. That starts from a live system
  and not from a report on code, so it needs a spec of its own.
- New problems a fix brings in. The next scan shows those.

## Design

### What a person does

```bash
./factory add findings                                  # once
ruff check --output-format sarif --output-file ruff.sarif projects/app
./factory findings read ruff.sarif --in projects/app --kind debt
```

Then they ask their agent to "work through the findings". The `fix-findings`
skill confirms each one by reading the code, groups them, drafts tickets and
asks which to open.

| Command | Does |
|---|---|
| `findings read <report> --in <folder> --kind debt or security` | Reads a report and saves what it found, under `.sanvio/findings/` |
| `findings list [--in <folder>]` | Findings grouped by rule, most serious first |
| `findings draft <id> [<id> ...]` | Writes one ticket for those findings, for the skill or a person to finish |
| `findings verify` | Scans again and says whether a ticket's findings are gone. The loop runs it as a hook |

`--kind` defaults to `security`, the more careful of the two.

### What reports look like in practice

SARIF 2.1.0 is the one format read. It's a standard, and many scanners write it.
Four tools ran on a throwaway file on 2026-12-24, and no two agreed:

| Tool | What its report did |
|---|---|
| Ruff 0.16.5 | Wrote full `file:///` paths, and no fingerprint |
| Semgrep 1.175.0 | Put its fingerprint under `fingerprints`, and the severity on the rule and not the result |
| Gitleaks 8.30.1 | **Copied the secret itself into the report's snippet**, unless run with `--redact`. Gave no severity. Its `partialFingerprints` are fields for the commit, the author's email among them, and don't identify the finding |
| Bandit 1.9.4 | Writes no SARIF as installed |

So `findings` makes its own ID and ignores the report's fingerprints: a hash of
the tool, the rule, the file's path, the text of the line and, where a file has
the same line twice, which one it is. The ID survives lines moving up or down.
For a secret, the line's text is left out of the hash.

SonarQube's documentation covers reading SARIF, and nothing found says it writes
it, so its reports aren't promised here.

### Where the fix gets checked

The loop has three places that could run the scan, and they differ:

| Place | If the finding is still there | Works for a repo in `projects/`? |
|---|---|---|
| `pre:scale` hook that may block | The issue is blocked and a person is told. No pull request opens | Yes: the hook runs from the factory and is told where the checkout is |
| `test_command` | The builder sees the output and tries again | Only with a scanner the repo runs itself. The factory's scripts aren't in its checkout |
| `post:validate` hook that may block | Blocked at the first round, even with rounds left | Yes |

The design uses the first. A team that wants the builder to try again adds its
scanner to `test_command` as well, which needs nothing from this extension.

The person names each repo's scan in the factory's `loop.json`:

```json
{
  "findings": {"scans": {"acme/app": {
    "Ruff": "ruff check --output-format sarif --output-file {report} ."
  }}},
  "hooks": [
    {"at": "pre:scale", "run": "python3 scripts/findings.py verify",
     "timeout": 900, "on_fail": "block"}
  ]
}
```

### How `verify` decides

A ticket made by `draft` carries its findings' IDs, tool and rule. For the issue
the hook names, `verify`:

1. Reads those lines from the issue. A ticket with none passes, and `verify`
   says nothing was checked.
2. Runs the scan on a clean copy of the commit the branch started from, and
   again on the checkout.
3. Counts how many of the ticket's IDs were there at the start.
4. Passes if those findings are gone, and that rule's number fell by at least that
   many, both in their files and in the whole repo.
5. Fails if none of the ticket's findings were there at the start, because the
   scan isn't the one the report came from. Fails too if the scanner couldn't read
   something it could before: Ruff reports nothing else in a file with a syntax
   error, so breaking the file would look like a fix.

No one of the three is enough. Changing the name of a variable changes the ID
while the problem stays. Moving the problem to another file lowers its own file's
number. Fixing different findings of the same rule lowers the repo's.

## Affected Areas

```
Affected:
- SanvioLabs/sanvio-factory-extensions: extensions/findings/ (new): the script,
  the fix-findings skill, a guide and tests
- this repo: extensions/known.json. No change to the loop
```

## User Stories

| ID | Story |
|---|---|
| US-001 | As a tech lead, I want a few tickets out of a report of hundreds, so that the debt starts going down without a week of sorting. |
| US-002 | As a security lead, I want proof a finding is gone before I review the fix, so that I don't check each one by hand. |
| US-003 | As a repo owner, I want a fix that only silences the scanner to be stopped, so that the numbers mean something. |

## Requirements

### Reading a report

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Event-Driven | When `read` is given a SARIF 2.1.0 file, it shall save each finding's ID, tool, rule, severity, path and line, and print how many there are by rule. |
| REQ-002 | Unwanted | If the file isn't SARIF 2.1.0, or is over 50 MB, then `read` shall refuse, say why, and save nothing. |
| REQ-003 | Ubiquitous | Severity shall come from the result, then its rule, then read `unknown`. |
| REQ-004 | Unwanted | If a finding's path is outside the folder given, then `read` shall leave it out and say how many it left out. |
| REQ-005 | Ubiquitous | An ID shall stay the same when lines are added or removed elsewhere in the file. |
| REQ-006 | Event-Driven | When a report from the same tool is read again, `read` shall say which findings are new, which are gone and which are still there. |

### Drafting tickets

| ID | Pattern | Requirement |
|---|---|---|
| REQ-007 | Event-Driven | When `draft` is run, it shall write one ticket in the shape of `.github/ISSUE_TEMPLATE/loop-task.md`, for findings of one rule in one repo, at most 10, with a *Done means* line naming the scan. |
| REQ-008 | Ubiquitous | The `fix-findings` skill shall read the code at each finding before drafting, drop those that aren't real and say why, and draft at most five tickets at a time. |
| REQ-009 | Ubiquitous | The skill shall open only the tickets the person picks, and shall never add `loop-ready`. |
| REQ-010 | Optional | Where the factory's tracker isn't GitHub, the skill shall leave the tickets as files for a person to paste, and `verify` shall say it can't check that tracker's issues. |

### Checking a fix

| ID | Pattern | Requirement |
|---|---|---|
| REQ-011 | Event-Driven | When `verify` runs as a hook, it shall decide as *How `verify` decides* says, and exit 0 only on a pass or when the ticket names no findings. |
| REQ-012 | Unwanted | If the change adds or widens a comment that silences the scanner, changes the scanner's own settings or baseline, or the new report marks the finding as suppressed, then `verify` shall fail and name what it saw. |
| REQ-013 | Unwanted | If the ticket names findings and the repo has no scan for that tool, or the scan fails or writes no report, then `verify` shall fail and say the fix wasn't checked. |
| REQ-014 | Ubiquitous | `verify` shall never say a fix is good when no scan ran. |
| REQ-015 | Event-Driven | When a person runs `verify --issue N --checkout <folder>`, it shall do the same check outside the loop. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001 to REQ-004 | Sample reports in the shapes Ruff, Semgrep and Gitleaks write are read; each refusal saves nothing | unit tests |
| AC-002 | REQ-005, REQ-006 | Twenty lines added above a finding: same ID, "still there" | unit test |
| AC-003 | REQ-007, SEC-001, SEC-002 | A ticket from a hostile report holds no text from it beyond the rule's name and the path, and a secret appears in no file or output | unit tests |
| AC-004 | REQ-011, REQ-014 | A real fix passes. A renamed variable, a moved problem, other findings fixed instead, one of two identical lines fixed, a new syntax error and no change at all each fail | unit tests with a stand-in scanner |
| AC-005 | REQ-012 | `noqa`, `nosec`, `nosemgrep`, `eslint-disable`, `NOSONAR` and `gitleaks:allow`, and an edit to the scanner's settings, each fail | unit tests |
| AC-006 | REQ-013 | No scan named, a scan that crashes, and one that writes nothing, each fail | unit tests |
| AC-007 | Goals 1 and 2 | In a sandbox: a Ruff report on a repo in `projects/`, two tickets, one fixed honestly and one with `noqa`. The first opens a pull request and the second is blocked | live |
| AC-008 | NFR-001, NFR-002 | The tests pass on Linux, macOS and Windows, a report of 5,000 findings among them | the extensions repo's CI |
| AC-009 | REQ-010, REQ-015, SEC-003, SEC-004 | A secret is refused; a security finding in a public repo, or one that can't be looked up, waits for a yes; another tracker's tickets are never called checked; `verify` by hand gives the hook's answer | unit tests |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Trusting the builder or the reviewer to say a finding is gone | Goal 2 |
| FS-002 | Checking only that the ID is gone | REQ-011 |
| FS-003 | Using the report's own fingerprints as the ID | REQ-005 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | A report is untrusted text, and a ticket becomes a prompt. `read` keeps only the tool, the rule's name, the severity, the path and the line number, each checked against a strict pattern, and leaves out a finding that fails. The scanner's message is never saved, printed or copied. |
| SEC-002 | The code snippet in a report is never saved, printed or put in a ticket. |
| SEC-003 | A secret in the code never becomes a loop ticket, because a commit that removes it leaves it in the history. `findings` lists it apart, says to replace the secret first, and `draft` refuses it. |
| SEC-004 | In a public repo, `draft` warns before it writes a ticket for a finding of kind `security`, because the ticket would publish a hole before it's fixed, and names GitHub's private vulnerability reporting. It goes on only after a person's yes. An agent passes that yes on with `--public-ok`, after asking. If it can't tell whether the repo is public, it treats it as public. |
| SEC-005 | The scan commands come only from the factory's own `loop.json`, never from a report, a ticket or the repo being worked. |

## Privacy and Compliance Requirements

Reports can hold names and email addresses: Gitleaks' has fields for both. Only the fields in
REQ-001 are saved, on this machine, in a folder git ignores.

## Infrastructure Requirements

None identified for this spec.

## Observability Requirements

`verify` prints one line for each finding and one for the verdict. The loop keeps
a hook's output in the issue's folder.

## Database Requirements

None identified for this spec.

## Evaluation Requirements

None identified for this spec. The check on a fix is a script's, not a model's.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | Standard library only, Python 3.9+, on Linux, macOS and Windows. |
| NFR-002 | `read` takes under 10 seconds for a report of 5,000 findings on the CI machines. |

## Dependencies

- SPEC-006, for the hook, and SPEC-004 for repos in `projects/`.
- Not SPEC-012. Until that's built, a person pastes the hook into `loop.json`,
  as they do for any hook today.

## Out of Scope

- Reading a scanner's own format, SonarQube's service, or GitHub's code scanning
  alerts. Each could follow as a way to get a report.
- Moving `pqc` onto this. It has its own scan and its own gate.

## Open Questions

All answered by Pat, 2026-12-24:

- [x] Q1. What happens when the finding is still there after the fix?
  The issue is blocked and a person looks. The loop doesn't change, and a
  scanner in `test_command` gives the builder another try.
- [x] Q2. A security finding in a public repo: warn, and allow it on a yes.
- [x] Q3. Factories on Azure DevOps: draft files to paste, with no check in the
  loop, for the first version.
- [x] Q4. `findings` tries for `2027.01`, cut on January 19. It goes in if AC-007
  and AC-008 have passed by January 12, as SPEC-009 asks of itself. SPEC-011's
  reviewer check ships in `2027.01` too (Pat, 2026-12-24, after its live run).
  SPEC-012 ships in `2027.01` as well (Pat, 2026-12-29).
