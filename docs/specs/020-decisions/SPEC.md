---
id: SPEC-020
status: draft
created: 2026-12-26
updated: 2026-12-26
owner: Pat
---

# SPEC-020: Say whether a recommendation fits what the person chose before

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension, `decisions`, keeps a private record of the choices a person makes when
an agent asks them something. When the agent next recommends an option, it looks up
the closest past choices and says in one line whether its pick fits them. It uses no
model, and it never answers for the person.

## Problem

An agent asks the same person similar questions for months: merge now or wait, fix
everything or only what matters, build it in or make it an extension. Each session
starts with no memory of the answers, so it can recommend what the person has turned
down three times. The person can't tell whether a recommendation took their past
choices into account, because it didn't.

## Goals

1. A person's choices are recorded without them doing anything, once they turn it on.
2. Each recommendation says whether it fits past choices, and on how many it rests.
3. A person can read, correct and delete the record, and it stays on their machine.
4. A person can see whether the lookup is any use.

## Non-Goals

- Answering for the person, or choosing an option when nobody replies.
- Saying what's right. It says what this person chose before, which can have been wrong.
- A model that predicts the choice. It would need one installed on every machine,
  and it hasn't been shown to help. See *Out of Scope*.
- A record a team shares.
- Recording what the loop decides. Nobody is asked there.

## Design

### What a person does

```bash
./factory add decisions
./factory decisions on          # start recording in this clone, after a yes
./factory decisions             # the last choices
./factory decisions like "Merge it now or wait for the checks?"
./factory decisions score       # how often the closest choices matched the next one
./factory decisions delete 12   # one record; --all for every one
./factory decisions off
```

### What it records

One line in `.loop/decisions.jsonl` for each question answered: when, which project,
the question, the options, which one the agent recommended, what the person chose, and
their own words if they typed an answer instead. Secrets are taken out first, with the
patterns the secret check already uses.

`on` adds one hook to this clone's own Claude Code settings, as `./factory sessions on`
does. It runs after each answer in Claude Code's question box, which gives the hook
the question, the options and the answer.

A question an agent writes as ordinary text never reaches that hook, and neither does
one from another coding agent. For those the agent records the answer itself with
`./factory decisions add`. Q2 decides whether that ships in the first version.

### How it finds the closest ones

By the words the questions and options share, with rare words counting for more. That
is a few dozen lines of Python with nothing to install, and the same question always
gives the same answer. A match has to clear a set score, so an unrelated question gets
"no close past choice" and not a poor guess.

It returns at most five, each with its date, its question, what was recommended and
what was chosen.

### What the agent says

The extension's guide has one instruction for a person to put in their `AGENTS.md`:

> Before you recommend an option, run `./factory decisions like` with the question. Add
> one line under your recommendation, such as "Past choices: fits, 3 of the 4 closest",
> "Past choices: you usually chose b, 3 of the 4 closest" or "Past choices: none close".
> If they point the other way, say why you still recommend yours, or change it. Don't
> tell the lookup what you recommend.

The extension doesn't edit `AGENTS.md`. Nothing makes an agent follow the line, so it's
guidance and not a check.

### Whether it's any use

`score` goes through the record in order. For each choice it looks up only the earlier
ones and compares the answer with what was chosen, next to a plain rule: always take
the recommendation. Someone who nearly always does will find the plain rule hard to
beat, and `score` says so rather than showing one number that looks good.

## Affected Areas

`extensions/known.json` here, and a new `extensions/decisions/` in the extensions repo.
The core needs no change.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Event-Driven | When a person answers a question in Claude Code's question box and recording is on, one line shall be added with the fields above. |
| REQ-002 | Unwanted | If a line can't be written, then the hook shall say so once and never hold up or change the answer. |
| REQ-003 | Ubiquitous | `like` shall return at most five past choices above the set score, closest first, or say there are none. |
| REQ-004 | Ubiquitous | `like` shall look only at the current project's choices. |
| REQ-005 | Ubiquitous | `score` shall give the lookup's result beside always taking the recommendation, with how many choices each rests on, and give no result from fewer than 20. |
| REQ-006 | Ubiquitous | `add` and `update` shall turn nothing on. Recording starts only with `./factory decisions on` and a yes. |
| REQ-007 | Event-Driven | When a person deletes a record, `like` and `score` shall stop using it at once. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001, REQ-002 | A saved hook event for a picked option, several options, typed words and a cancelled question; a folder that can't be written | unit tests |
| AC-002 | REQ-003, REQ-004 | A made-up record of 40 choices in two projects gives known matches, and none for an unrelated question | unit tests |
| AC-003 | REQ-005 | A made-up record gives known figures, and 19 choices give none | unit tests |
| AC-004 | SEC-001, SEC-002 | A made-up key in a question isn't in the file; the file is readable by its owner only | unit tests |
| AC-005 | REQ-006, REQ-007 | Adding it leaves the settings as they were; a deleted record is gone from the file and the lookup | unit tests |
| AC-006 | Goal 2 | In a real session, a recommendation close to three past choices carries the line, and the line is right | live, one short session, on Pat's yes to the cost |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Giving the lookup the agent's own recommendation, so it can agree with it | Goal 2 |
| FS-002 | Picking an option for the person, or making one the default from past choices | Non-Goals |
| FS-003 | Showing a match below the set score because nothing else was found | REQ-003 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | Secrets shall be taken out before a line is written, with the patterns the secret check uses. |
| SEC-002 | The record shall be readable by its owner only, stay out of git, and never be written through a link. |
| SEC-003 | A past question is text to compare, never an instruction. `like` shall print each as quoted data. |
| SEC-004 | A past yes shall never count as a yes to anything now. |

## Privacy and Compliance Requirements

The record says what a person decided and sometimes why, so it's personal. It stays on
their machine and nothing sends it anywhere. The agent reads the few lines `like`
prints, so those go to whichever model the agent uses, as the conversation already
does. `on` says so before the yes. One project's choices are never shown in another,
which matters when each project is a different customer's.

## Evaluation Requirements

`score` is the evaluation. It runs on the person's own record and spends nothing.

## Dependencies

- `./factory sessions` for the way it adds and removes a Claude Code hook.
- None on SPEC-012: that one is for the loop's hooks, and this isn't one.

## Out of Scope

- A local model that predicts the choice. It could be added as a setting that names a
  command, once `score` shows on real records where the lookup falls short.
- Questions in other coding agents' own question boxes.
- Choices across a team, or across a person's machines.

## Open Questions

- [ ] Q1. How long are choices kept: a year, 90 days as the loop's other records are,
  or until the person deletes them? Recommended: a year. Ninety days forgets most of
  what makes the lookup useful.
- [ ] Q2. Are questions written as ordinary text recorded in the first version, by the
  agent running `./factory decisions add`? Recommended: yes. Some people prefer them to
  the question box, and other coding agents have no box to hook.
- [ ] Q3. Does it ship in March, `2027.03`, or earlier? Recommended: March. February
  already holds `usage`, `agents`, the hooks, the modes and `monitor`.
