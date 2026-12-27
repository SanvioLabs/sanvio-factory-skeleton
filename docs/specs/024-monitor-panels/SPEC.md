---
id: SPEC-024
status: draft
created: 2026-12-27
updated: 2026-12-27
owner: Pat
---

# SPEC-024: A team's own panels on the monitor

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

A team can add panels of its own to `monitor` (SPEC-019): open support tickets, sales
today, whatever it wants beside the loop's board. A panel is a small script that prints
what to show, as JSON. `monitor` runs it and draws the answer on its page, and the
headset room (`vr`, SPEC-022) shows the same panels.

A script runs only on a machine where a person has said yes to it.

## Problem

`monitor` shows what the loop is doing. What the work is for sits somewhere else: the
support queue, the shop's orders, the error count. To put them side by side today, a
team would have to edit the extension's own page, and its next update would undo that.

## Goals

1. Someone who doesn't write code can get a panel by asking their coding agent for it.
2. A panel is made once, and shows on the page and in the headset.
3. A panel that's slow, wrong or broken never harms the board or another panel.
4. Nothing new runs on a person's machine until they've seen it and said yes.
5. Updating `monitor` or `vr` leaves a team's panels as they were.

## Non-Goals

- A team's own code in the page or the room, such as a 3D view. It could read
  everything the page can, and break with an update.
- Panels that do something. They only show.
- Panels an extension brings. See *Out of Scope*.

## Design

### A panel

A script in the factory, in any language, that prints one JSON object and ends:

```json
{
  "title": "Open support tickets",
  "number": 5,
  "note": "oldest is 4 days",
  "table": {"columns": ["Ticket", "About", "Days"],
            "rows": [["T-31", "Charged twice for one order", 4]]}
}
```

| Field | Holds |
|---|---|
| `title` | Needed. Up to 60 characters |
| `number` | One large figure or word, up to 14 characters |
| `note` | A few words beside it, up to 60 characters |
| `text` | A paragraph, up to 600 characters |
| `table` | 1 to 4 `columns`, and `rows` of the same length. The first 50 are kept |
| `bars` | 1 to 24 pairs of a label and a number from 0 up |

A panel has one of `text`, `table` and `bars`, or none. Longer words are cut with an
ellipsis. A field that isn't in this table is left out.

### Naming it

In the factory's `loop.json`, which the team shares:

```json
{"monitor": {"panels": {"tickets": {"run": "{python} panels/tickets.py", "every": 60}}}}
```

`every` is in seconds, 60 when left out and never under 10. There can be 6 panels. The
command runs in the factory's folder, with no shell. `{python}` is the Python that runs
`monitor`, as SPEC-012 has it for hooks. A script in the folder that isn't named here
never runs.

### The yes

```
$ ./factory monitor panels on tickets
tickets runs on this machine, with your own access, while someone has the monitor open:

  {python} panels/tickets.py
  every 60 seconds, for up to 10 seconds each time
  its script: panels/tickets.py, 9 lines, last changed in a1b2c3d

Read the script first. Turn it on here? [y/N] y
On. ./factory monitor shows it.
```

| Command | Does |
|---|---|
| `./factory monitor panels` | Lists each panel, whether it's on here, and its last problem |
| `./factory monitor panels try <name>` | Runs it once after the same yes, and prints what it printed, its errors, and what the panel would show |
| `./factory monitor panels on <name>` | Shows it, asks, and turns it on |
| `./factory monitor panels off <name>` | Turns it off here |

The yes is kept in `.loop/`, which git ignores, so it's for this machine only: a panel a
teammate merged waits here for a yes of its own. It covers the command and the contents
of each of the factory's files the command names. When either changes, the panel stops,
and says it changed and how to turn it on again. It doesn't cover what that script
loads or reads, and `on` says so.

### Where it shows

| Where | What |
|---|---|
| `monitor`'s page | A view of its own, *Panels*, beside the board. Under the board, where the trial had them, they took a long scroll to find |
| The room | To the left of the wall, and a *Your panels* button under *Right now* that brings them in front |
| Neither, when `loop.json` names no panel | No view and no button |

Each says when it was last read. When a script fails, its panel keeps the last good
answer, says it's old and from when, and why. One that never worked says why.

### Making one

The guide has the fields above, two examples, and a passage to give a coding agent. The
extension brings a skill, `monitor-panel`, that has an agent write the script, run
`panels try` once the person has said yes, and stop there: turning a panel on is the
person's.

### What the trial showed

A throwaway version ran in the test room and on a copy of `monitor`'s page on 2026-12-27,
with made-up data and three panels. A coding agent wrote one of them, 33 lines, from a
description of the fields, and it worked the first time. A change in the data showed
within about 13 seconds, with `every` at 10. Scripts that hung, started something
that hung, printed without end, failed, or printed something wrong were each stopped
or refused, and the rest went on. It had no yes, and hasn't run on Windows or Linux.

## Affected Areas

In the extensions repo: `extensions/monitor/` (the runner, `/api/panels`, the view, the
command, the skill and the guide) and `extensions/vr/` (drawing them). In this repo, the
README's Extensions section. The core doesn't change.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Ubiquitous | `monitor` shall run only the commands named in `loop.json` that a person has turned on, on this machine. |
| REQ-002 | Event-Driven | When a panel is turned on or tried, the command shall show what would run, how often, for how long, whose access it has and the files the yes covers, and go on only after a yes typed at a terminal, or `--yes`. Without either, it shall change nothing, run nothing and exit 2. |
| REQ-003 | Unwanted | If a panel's command, or a file the yes covers, isn't as it was at the yes, then the panel shall not run, and shall say that it changed and how to turn it on again. |
| REQ-004 | State-Driven | While someone has the page or the room open, each panel that's on shall be read again every `every` seconds, one run of it at a time. When nobody has asked for 30 seconds, none shall start. |
| REQ-005 | Unwanted | If a run takes over 10 seconds or prints over 64,000 bytes, then it and everything it started shall be ended. |
| REQ-006 | Unwanted | If a run fails, is ended, or prints anything but a sound panel, then the panel shall say why in words, and keep the last good answer marked as old with its time. |
| REQ-007 | Ubiquitous | A panel's trouble shall not delay or change the board or another panel. |
| REQ-008 | Ubiquitous | The page and the room shall show the same panels from the same answer, in the order `loop.json` has them. |
| REQ-009 | Ubiquitous | The view shall work with a keyboard alone and at 400 pixels wide, and a chart's values shall be readable as words. |
| REQ-010 | Unwanted | If an entry in `loop.json` is wrong, or there are more than 6, then `monitor` shall name what's wrong and go on with the board and the sound ones. |
| REQ-011 | Event-Driven | When `monitor` stops, every run it started shall be ended. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001 to REQ-003 | A script that's only in the folder, one named but not on, no, no terminal, `--yes`, a changed command, a changed script, and a clone with no yes: only what was agreed to runs | unit tests |
| AC-002 | REQ-005, REQ-006, REQ-011 | Scripts that hang, start a child that hangs, print without end, fail, aren't there, and print each kind of wrong answer. No process is left after any, or after a stop | unit tests, on Linux, macOS and Windows |
| AC-003 | REQ-004, REQ-007, REQ-010 | One panel that hangs beside one that works, with the board asked for throughout; nobody looking, then someone | unit tests |
| AC-004 | SEC-001 to SEC-003 | Markup, control characters and text direction marks come out as plain words; a failing script's own error text is in no reply; `/api/panels` refuses without the key | unit tests |
| AC-005 | REQ-008, REQ-009 | The same three panels on the page, with a keyboard and at 400 pixels, and in a Quest 2, with one script broken partway | live, a person |
| AC-006 | Goal 1 | Someone who doesn't write code gets a panel they asked for, with their coding agent and the guide, and no other help | one person, watched |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Running every script in a folder | REQ-001 |
| FS-002 | Keeping the yes in a file git shares | SEC-004 |
| FS-003 | A yes button on the page, or `on` run by the skill | REQ-002 |
| FS-004 | Letting a panel give HTML, a link, an image or a color | SEC-001 |
| FS-005 | Showing a script's error output on the page to help with a fault | SEC-002 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | What a panel prints is other people's words, a customer's ticket for one. It shall be drawn as plain text, on the page and in the room, with control characters and text direction marks taken out, and never as HTML or a link. |
| SEC-002 | A script's error output can hold a password or a key. It shall show only in the terminal, from `panels try`. The page says that it failed, with its exit code. |
| SEC-003 | The panels shall come from `monitor`'s own server under its key, its `Host` check and its content security policy, unchanged. No request can run a panel, name a command, or turn one on: a request only reads the last answers. |
| SEC-004 | The yes shall be for one machine. This is a guard against a merge that adds or changes a command, and not a lock: an agent that can write `.loop/` on this machine can write a yes. |
| SEC-005 | A command shall run without a shell, with nothing on its input. |

A panel's script runs with the person's own access, as their tests and hooks do. It can
do whatever they can. The time and size limits stop accidents, not a script that means
harm, so reading it before the yes is what counts.

## Privacy and Compliance Requirements

A panel can show whatever its script can reach, customers' names included. `monitor`
keeps the last answer in memory only, writes it to no file or log, and sends it nowhere.
The guide says to print counts instead of names where a count will do.

## Evaluation Requirements

None identified for this spec.

## Dependencies

- SPEC-019's board, its server and page.
- SPEC-022's T012, for the room's part. The page's part doesn't wait for it.
- `scripts/hooks.py` in the core, whose `own_group()` and `end_group()` end a run and
  what it started on each system.

## Out of Scope

- Asking about a panel out loud. SPEC-023's live voice would send its words to OpenAI,
  so a panel would have to be offered to it one at a time, with a yes. It belongs in
  that spec.
- Panels brought by an extension. They'd need the same yes, and a way to be updated.
- Line charts, pictures, and panels that open into more detail.
- Panels for each project when `projects` is on. These are the factory's.
- Alerts when a figure passes a limit.

## Open Questions

Answered by Pat, 2026-12-27:

- [x] It's a script that prints what to show, not a team's own 3D code.
- [x] It's part of `monitor`, and the headset room shows the same panels.

Still open:

- [ ] Q1. Is the yes for one machine, asked again when the script changes? Proposed: yes.
  Each teammate says yes once for each panel, and again after a change to it. The other
  way is one yes for the whole team, kept in `loop.json` as hooks are, which is less
  asking, and means a merge can start something new on everyone's machine.
- [ ] Q2. When does it ship? Proposed: `2027.04`, the month after Trends and `vr`, so it
  joins a page and a room that people already use.
