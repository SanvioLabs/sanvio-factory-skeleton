---
id: SPEC-019
status: in-progress
created: 2026-12-25
updated: 2026-12-30
owner: Pat
---

# SPEC-019: A page that shows what the loop is doing, and how it's going

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension, `monitor`, serves a page on the person's own machine with two views.
**Board** has a column for each step of the loop, and each issue is a card that
moves as the loop works. One column, *Needs you*, holds what waits on a person and
says why. **Trends** shows the last weeks: what finished, what it cost, and how long
work waited for a person. Four buttons cover what a person decides: put an issue
on the loop, try a blocked one again, and start or stop the loop. [`mockup.html`](mockup.html) is a clickable sketch with made-up issues.

## Problem

The loop says what it's doing in `.loop/loop.log` and `.loop/status.json`. Reading
them takes a terminal. What a person most needs, the pull requests to review and
the issues that stopped, is spread over GitHub and those two files, and nothing
says how long either has waited. Nothing shows how it's going over time either:
`status.json` forgets all but the last 20 issues.

## Goals

1. Someone who never opens a terminal after starting the loop can see what it's on.
2. Whatever waits on a person is in one place, with the reason and the next step.
3. The four things a person decides can be done there, each only after a yes.
4. The page never shows something as true that it hasn't read.
5. A person can see whether the loop is getting better or worse, and whether it
   or they are what work waits for.

## Non-Goals

- A board a team shares. If that's needed, the loop can move cards on the
  tracker's own board through hooks, in a spec of its own.
- Dragging a card. The loop decides a step, so dropping a card on Done wouldn't
  make it done.
- Merging, reviewing or commenting. The card links to the pull request.
- A loop on another machine. See *Out of Scope*.

## Design

```bash
./factory add monitor
./factory monitor               # serve the page and open the browser
./factory monitor --no-open     # serve it and print the address
```

### Where a card goes

The page reads `.loop/status.json`, and each project's own when the `projects`
extension is on. It uses no agent and no model tokens.

| Column | What puts a card there |
|---|---|
| Waiting | In the queue, or its run was stopped or interrupted, so the loop takes it again |
| Planning | Working, at `SHAPE` |
| Building | Working, at `BUILD`, with its round |
| Checking | Working, at `VALIDATE` or `SCALE` |
| Needs you | Its pull request is open, or it's blocked, with the loop's reason. Also one the loop left part way that has neither label now and is still open, since nothing will take it |
| Done | Its pull request was merged or closed, or the issue was closed before it finished |

An issue back in the queue is Waiting, whatever its older row says. One whose pull
request is known to be open stays in *Needs you*, since the loop leaves it until
that's merged or closed. A loop works one issue at a time, so there's one moving card for each loop that's running.

`status.json` keeps the last 20 issues, and its queue is from when the loop last
looked. The page also asks the tracker for every ready and every blocked issue, and the code host whether each open pull request it shows has been
merged, once a minute at most, so a card doesn't wait for the loop to run again.
When either can't be read, the page says so and when it last could.

### What a card shows

Its number, title, repo when there's more than one, round, how long it has been
worked on or has waited, and its cost when the agent reported one. Clicking it
opens the plan, the test output, the review and the diff from `.loop/issue-<N>/`,
and links to the issue and the pull request.

### The four buttons

| Button | Before the yes | On the yes |
|---|---|---|
| Put an issue on the loop | Takes a number, then shows the issue's whole text and comments as written, and points out any hidden HTML comment | Adds the ready label |
| Try again, on a blocked card | Shows why it stopped, and the issue's text as it is now | Takes the blocked label off and puts the ready label on |
| Start the loop | Says which issue it would take, from the loop's own dry run, and that it uses your model account | Runs it as `./factory run` does, on its own, so closing the page doesn't end it |
| Stop the loop | Says which issue it's on, and that it ends at its next step. If it has moved to another by the yes, it says so and asks again | What `./factory stop` does |

Showing the text first keeps the rule in [`skills/loop-control/SKILL.md`](../../../skills/loop-control/SKILL.md): an issue is an
instruction to an agent that runs with nobody watching, so a person reads it before
it's labelled. If the text changed between showing it and the yes, the page shows
it again instead of labelling.

A label alone starts nothing, so when no loop is running, the page says so beside
the Start button and again after a yes to the other two.

**When it can't tell.** A loop in a container on a Mac or Windows has a lock and a
process number this machine can't check. On Linux it can, while the container runs.
`.loop/lock.guard` also names the machine, so a loop that
died here reads as not running. If `.loop/lock` is there, nobody is seen holding it
and it isn't from this machine, the page says it can't tell, and when the loop last
wrote anything. It then shows the command instead of a Start button, since a second loop
in one clone could work the same issue twice.

### Trends

| Shows | From |
|---|---|
| Issues finished each day, merged and blocked | The history below |
| Spend each day, and for each merged pull request | The same, with how many issues reported no cost |
| How many passed their tests and review in the first round | Its `rounds` |
| The usual time an issue is worked on, beside the usual time its pull request waits for a person | Its `minutes`, and the time between the issue ending and `pr_closed_at` |

The loop already gives a hook that record when an issue ends and when its pull
request closes. The extension brings two hooks, turned on with one yes (SPEC-012),
that append it to the factory's `.loop/history.jsonl`, each project's included.
**History starts the day they're turned on, so they ship with the board, before
Trends does.**
Lines are kept 90 days, or `SANVIO_KEEP_DAYS`, and none are dropped while `SANVIO_HOLD` is on.

Sanvio Factory has the same two ideas as panes inside Claude Code, the factory floor
and the factory dashboard. This is one page for both, for any browser and whichever
agent the loop uses.

### Serving it

As the `voice` extension does: Python's standard library, `127.0.0.1` only, a key
made at each start that every request needs, a check on the request's `Host`, and a
content security policy that loads nothing from anywhere else.

### What the core needs

- **One function that says whether a loop is running** on a state folder.
  `projects` and `voice` each read the process number in `.loop/lock` today. After a
  power cut that number can belong to another program, which `take_lock()` now
  handles and they don't. All three should ask the core.
- **Where the code host is**, as the address of the repo's own page.
- **Reading one issue by number**, with its comments, in the tracker interface
  (SPEC-008). Before this it listed only issues that already carry a label.
- **Every blocked issue**, with its title. Before this the GitHub side asked for one, since
  the loop only needs to know whether there is any.

## Affected Areas

`scripts/loop.py`, `scripts/adapters/repo/`, `extensions/known.json`, and in the
extensions repo a new `extensions/monitor/` and changes to `projects`, `voice` and
`azure-devops`.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Event-Driven | When `status.json` changes, the page shall show it within 3 seconds, with no reload. |
| REQ-002 | Ubiquitous | Each issue shall be in exactly one column, by the table above. |
| REQ-003 | Ubiquitous | A blocked card shall give the loop's own reason, and a pull request card its link. |
| REQ-004 | State-Driven | While no loop is running, the page shall say so and show no card as being worked on. |
| REQ-005 | Unwanted | If the tracker, the code host or `status.json` can't be read, then the page shall keep the last cards, say what it couldn't read, and give the time of the last good read. |
| REQ-006 | Ubiquitous | A button shall change nothing until the person has said yes to a message naming the issue or the loop it affects. |
| REQ-007 | Unwanted | If an issue's text or comments changed after they were shown, then the page shall show them again and change no label. |
| REQ-008 | Where | Where `projects` is on, the page shall cover the factory and every project, and filter by repo. |
| REQ-010 | Event-Driven | When an issue ends or its pull request closes, and the hooks are on, one line shall be added to the history. |
| REQ-011 | Ubiquitous | Trends shall say which day its history starts, how many issues each figure rests on, and show no middle value from fewer than five. |
| REQ-012 | Unwanted | If the page can't tell whether a loop is running, then it shall say so, give the time of the loop's last write, and offer no Start button. |
| REQ-013 | Ubiquitous | One line at the top shall say what the loop is working on, by title, and how many issues need the person, or that it can't tell. |
| REQ-014 | Event-Driven | When a person asks to be shown around, the page shall explain its parts one at a time, with the words on screen. It shall speak them only with a voice kept on that computer. |
| REQ-009 | Ubiquitous | The page shall work with a keyboard alone, at 400 pixels wide, and never tell a state by colour alone. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-002 to REQ-004 | A saved `status.json` for each state and step, a requeued issue and a dead loop's lock each give the expected column | unit tests |
| AC-008 | REQ-012 | A lock file nobody holds, from this machine and from another | unit tests, then a loop in the container |
| AC-002 | REQ-005 | A tracker that fails, then works again, and a half-written file | unit tests |
| AC-003 | REQ-006, REQ-007 | A yes with no message shown first, and one for text that has since changed, change no label | unit tests |
| AC-004 | REQ-008 | A factory and two projects, one never run | unit tests |
| AC-007 | REQ-010, REQ-011 | A made-up history gives known totals; an empty one, four issues, and issues with no cost each say so | unit tests |
| AC-005 | REQ-001, REQ-009 | A person follows one sandbox issue from label to merge on the page, then repeats the buttons with a keyboard only | live, a few dollars of model use, on Pat's yes |
| AC-006 | Goal 1 | Someone who doesn't write code says what the loop is on and what waits on them, within a minute and with no help | one person, watched |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Labelling from a number alone, without showing the issue | REQ-006, REQ-007 |
| FS-002 | Taking `status.json`'s word that a loop is running | REQ-004 |
| FS-003 | Loading a font, a script or an image from the internet | SEC-002 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | The server shall listen on `127.0.0.1` only and refuse a request without this start's key, or whose `Host` isn't its own. |
| SEC-002 | Titles, issue text, plans, test output and reviews are other people's or an agent's words. The page shall show them as plain text, never as HTML, and a link only from the tracker, or one on the code host's own host, and only `https`. `status.json` can be written from inside a container, so its word alone sends nobody, and no command, to another site. |
| SEC-003 | The page shall offer the four actions above and no others. Nothing it reads can press a button. |
| SEC-004 | The server shall open a file only under a loop's own `issue-<N>` folder, by a fixed list of names, and never through a link. It opens only ordinary files, and reads a set amount of each. Outside those it reads only `status.json` and the factory's `history.jsonl`, and writes only `monitor-run.txt`, none through a link. Only `record`, which the hooks run, writes `history.jsonl`, with its lock and its part file beside it. |

## Privacy and Compliance Requirements

The page shows what's already on the machine and in the tracker, and sends nothing
anywhere else. It keeps no record of who looked or clicked. A label change shows in
the tracker under the person's own sign-in, as it does today.

## Evaluation Requirements

None identified for this spec.

## Dependencies

- SPEC-004's per-project state, for REQ-008.
- SPEC-008's tracker interface, for the buttons.
- SPEC-012, to turn the history hooks on.
- None on SPEC-018. When `usage` is on, a card can show its estimate as well.

## Out of Scope

- A loop on another machine, such as a small always-on computer. It needs a safe way to read that
  machine's files, so it gets a spec of its own once this one has been used.
- Alerts when a card reaches *Needs you*.
- A team's own panels beside the board. SPEC-024 has them.
- Spend by step, model or agent. The `usage` extension (SPEC-018) reports that.

## Open Questions

All answered by Pat, 2026-12-25:

- [x] It's first for the person running the loop, on their own machine.
- [x] It has buttons, each asking first, and isn't only for looking.
- [x] The first version covers this machine only.
- [x] Q1. The page can start the loop too, after asking.
- [x] Q2. Board and Trends are two views of one extension.
- [x] Q3. The board and its history ship in January, `2027.01` (first planned for
  February), and Trends in March, `2027.03`.
