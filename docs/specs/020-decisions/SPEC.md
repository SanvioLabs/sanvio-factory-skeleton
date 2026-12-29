---
id: SPEC-020
status: in-progress
created: 2026-12-26
updated: 2026-12-27
owner: Pat
---

# SPEC-020: Check a recommendation against past choices and other models

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension, `decisions`, keeps a private record of the choices a person makes when
an agent asks them something. When the agent next recommends an option, it looks up
the closest past choices and says in one line whether its pick fits them. That uses no
model. It can also put the question to one or more other models the person chooses, each
giving its own pick. It never answers for the person.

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
4. A person can see whether the lookup, and each model, is any use.
5. A person can choose which models check a recommendation: one, another or several.

## Non-Goals

- Answering for the person, or choosing an option when nobody replies.
- Saying what's right. It says what this person chose before, which can have been wrong.
- A model that predicts what the person will choose. It would need one installed on
  every machine, and it hasn't been shown to help. The other models here say what they
  would choose, which is a different question.
- A record a team shares.
- Recording what the loop decides. Nobody is asked there.

## Design

### What a person does

```bash
./factory add decisions
./factory decisions on          # start recording in this clone, after a yes
./factory decisions             # the last choices
./factory decisions like "Merge now or wait?" --option "Merge now" --option "Wait"
./factory decisions add ...     # an answer given in ordinary text; the agent runs this
./factory decisions score       # how often the closest choices matched the next one
./factory decisions page        # all of it as a page: every choice, how much is stored, how good each check is
./factory decisions delete 12   # one record; --all for every one
./factory decisions off
./factory decisions use astra ergo   # which models are asked; `use none` for no model
./factory decisions ask ...          # put one question to them; the agent runs this
```

### What it records

One line in `.loop/decisions.jsonl` for each question answered: when, which project,
the question, the options, which one the agent recommended, what the person chose,
their own words if they typed an answer or added a note, and whether the question box
or the agent wrote the line. The answer is read only from what Claude Code says the
person did, never from the agent's own half of the event. Text shaped like a key or a password is taken out first, by a
list of the extension's own: the check before a commit knows only two shapes.

The project is the folder under `projects/` the session is in, or the factory itself.
A session at the factory's root can't be told apart by project. So `like` and `ask` note
the project the agent named, and the answer to the same question in that session, with the same options,
is filed under it. An answer to a question the agent didn't check goes under the factory.

Whether it's on is the hook's presence in the person's own settings, and nothing in
`loop.json`: a factory shares that file, and each person says yes to their own record.

Lines are kept a year. `"decisions": {"keep_days": 90}` in `loop.json` changes that, and
each new line drops the ones past it.

`on` adds one hook to this clone's own Claude Code settings, as `./factory sessions on`
does. It runs after each answer in Claude Code's question box, which gives the hook
the question, the options and the answer.

A question an agent writes as ordinary text never reaches that hook, and neither does
one from another coding agent. For those the agent records the answer itself with
`./factory decisions add`, after the person has given it. Such a line is an agent's
word for what was said, so it's marked as one wherever it's shown.

### How it finds the closest ones

By the words the questions and options share, with rare words counting for more. That
is a few dozen lines of Python with nothing to install, and the same question always
gives the same answer. A match has to clear a set score, so an unrelated question gets
"no close past choice" and not a poor guess.

It returns at most five, each with its date, its question, what was recommended and
what was chosen.

It then counts what they point to. Each past pick counts for the one option today that
has the same words in the same order, small ones like "the" aside, or for none. "Keep
it on" and "Keep it off" share most of their words and mean opposite things. `like` prints the count, so the agent doesn't work
it out, and says when the picks are tied or match nothing today.

### How other models are asked

Pat, 2026-12-27: a person should be able to choose the model, or a list of them, that
reviews a question to find a recommendation.

`loop.json` names the models a factory has, each by a command that takes a prompt and
prints a reply, or as a model on Amazon Bedrock. Each person then chooses which are
asked in their own clone, with a yes, because each question costs what the model does.

Each model gets the question, its options and what the agent says is known, all at once
and apart from each other. None is told the agent's recommendation, the person's past
choices or another model's pick. A command runs in an empty folder. `ask` shows each
pick with a sentence of why, and whether they agree. One that fails or is slow costs
the others nothing.

A model may be asked only about the projects its settings name, and only the factory
itself when they name none, because the question goes to that model's provider. Run
from inside a project's folder, the command needs that project cleared too, whatever the
agent says the question is about. At the factory's root it can only go by what the agent
says. So the guide's advice is not to choose a model in a clone that holds work for a
customer who hasn't agreed to it.

A yes holds for the settings the person saw. If they change in `loop.json`, the model
isn't asked until it's chosen again.

While recording is on, each model's pick is kept beside the choice the person then
makes, so `score` can say how each does.

### What the agent says

The extension's guide has one instruction for a person to put in their `AGENTS.md`:

> Before you recommend an option, run `./factory decisions like` with the question. Add
> one line under your recommendation, such as "Past choices: fits, 3 of the 4 closest",
> "Past choices: you usually chose b, 3 of the 4 closest" or "Past choices: none close".
> If they point the other way, say why you still recommend yours, or change it. Don't
> tell the lookup what you recommend. When a question you asked in ordinary text is
> answered, record the answer with `./factory decisions add`, only as it was given.

The extension doesn't edit `AGENTS.md`. Nothing makes an agent follow the line, so it's
guidance and not a check.

### Whether it's any use

`score` goes through the record in order. For each choice it looks up only the earlier
ones and compares the answer with what was chosen, next to a plain rule: always take
the recommendation. Both are counted on the same choices, and an answer
that was only typed is left out, since nothing can tell whether it agrees. Someone who nearly always does will find the plain rule hard to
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
| REQ-008 | Event-Driven | When `add` is given a question, its options and an answer, and recording is on, it shall write the same line as the hook, marked as the agent's. |
| REQ-010 | Event-Driven | When `ask` is given a question and its options, each model the person chose shall be asked, and its pick and reason shown under its name. |
| REQ-011 | Ubiquitous | No model shall be asked until a person has chosen it and said yes, and never from inside the loop. |
| REQ-012 | Unwanted | If a chosen model isn't cleared for the project, then no model shall be asked, and the reply shall say why. |
| REQ-013 | Unwanted | If a model fails, is slow or gives no readable pick, then the others' picks shall still be shown, with why that one has none. |
| REQ-014 | Ubiquitous | `score` shall give each model's result beside always taking the recommendation, under REQ-005's rule for too few. |
| REQ-015 | Event-Driven | When a person runs `page`, a page shall open with every choice in pages, how much is stored, how many of each choice's closest earlier ones went the same way, histograms of that and of when the choices were made, and `score`'s figures. |
| REQ-009 | Event-Driven | When a line is added, lines older than the set number of days shall be dropped. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001, REQ-002 | A saved hook event for a picked option, several options, typed words and a cancelled question; a folder that can't be written | unit tests |
| AC-002 | REQ-003, REQ-004 | A made-up record of 40 choices in two projects gives known matches, and none for an unrelated question | unit tests |
| AC-003 | REQ-005 | A made-up record gives known figures, and 19 choices give none | unit tests |
| AC-004 | SEC-001, SEC-002 | A made-up key in a question isn't in the file; the file is readable by its owner only | unit tests |
| AC-005 | REQ-006, REQ-007 | Adding it leaves the settings as they were; a deleted record is gone from the file and the lookup | unit tests |
| AC-007 | REQ-008, REQ-009 | `add` with an answer that isn't one of the options, and with recording off; a line a day too old and one a day short of it | unit tests |
| AC-008 | REQ-010 to REQ-014, SEC-005 | Stand-in models: one, another, both; agreeing and not; one that fails, one that's slow, one not installed; a project it isn't cleared for | unit tests |
| AC-010 | REQ-015, SEC-007 | A made-up record gives known counts and `score`'s own figures; markup in a question stays text; the page goes when a choice in it is deleted or dropped | unit tests, and a look in a browser |
| AC-009 | Goal 5 | Two real models each give a readable pick on a made-up question, one by a command and one on Bedrock | live, on Pat's yes to the cost |
| AC-006 | Goal 2 | In a real session, a recommendation close to three past choices carries the line, and the line is right | live, one short session, on Pat's yes to the cost |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Giving the lookup or a model the agent's own recommendation, so it can agree with it | Goal 2 |
| FS-002 | Picking an option for the person, or making one the default from past choices | Non-Goals |
| FS-003 | Showing a match below the set score because nothing else was found | REQ-003 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | Text shaped like a key, a token, a password in a link or a private key shall be taken out before a line is written. |
| SEC-002 | The record shall be readable by its owner only, stay out of git, and never be written through a link. |
| SEC-003 | A past question is text to compare, never an instruction. `like` shall print each as quoted data. |
| SEC-004 | A past yes, or a model's pick, shall never count as a yes to anything now. |
| SEC-005 | Text shaped like a secret shall be taken out before a model gets it, and a model's reply shall be shown as quoted data on one line. |
| SEC-006 | A model's settings shall hold no key. Each command uses the sign-in it already has. |
| SEC-007 | The page shall be readable by its owner only, load and send nothing, show every text as text, and be deleted when a choice in it is. |

## Privacy and Compliance Requirements

The record says what a person decided and sometimes why, so it's personal. It stays on
their machine and nothing sends it anywhere. The agent reads the few lines `like`
prints, so those go to whichever model the agent uses, as the conversation already
does. `on` says so before the yes.

A question put to another model goes to that model's provider. `use` says so before the
yes, and a customer's project needs its name in that model's settings.

`like` shows one project's choices only. Sessions start at the factory's root, since one
started inside `projects/` has none of the factory's hooks and records nothing. An answer
in the question box is then filed under the factory unless the agent checked the question
first or had moved into a project's folder, so a question about one customer could be shown while working on another. `on`
and the guide say to leave it off where projects belong to different customers.

## Evaluation Requirements

`score` is the evaluation. It runs on the person's own record and spends nothing.

On one person's record of 1,500 choices, the word lookup did worse than always taking
the recommendation. That person rarely goes against one, so expect the lookup to help
most where someone often does. How well other models do hasn't been measured.

## Dependencies

- `./factory sessions` for the way it adds and removes a Claude Code hook, so a factory
  on 2027.01 or later.
- None on SPEC-012: that one is for the loop's hooks, and this isn't one.

## Out of Scope

- A model trained on the person's own choices to predict the next one.
- Asking a model automatically. The agent asks, so it can leave out a trivial question.
- Questions in other coding agents' own question boxes.
- Choices across a team, or across a person's machines.

## Open Questions

All answered by Pat, 2026-12-26:

- [x] Q1. Choices are kept a year.
- [x] Q2. Questions written as ordinary text are recorded in the first version too, by
  the agent running `./factory decisions add`.
- [x] Q3. It ships in March, `2027.03`.
