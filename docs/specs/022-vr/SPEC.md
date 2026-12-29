---
id: SPEC-022
status: ready
created: 2026-12-27
updated: 2026-12-27
owner: Pat
---

# SPEC-022: The loop's board, in a headset

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension, `vr`, shows the `monitor` board (SPEC-019) as a room you sit in,
wearing a Meta Quest. The six columns stand around you as a curved wall, each
issue a card that moves as the loop works, with *Needs you* in front. A very full
column counts the ones that don't fit. A panel beside the wall shows what the loop is
doing right now. Pointing at a card opens its details, and a button opens `monitor`'s
own page in the headset's browser. The room only shows: to put an issue on the loop,
try one again, start or stop, run `./factory monitor`.

The headset reaches the page over its USB cable, so the server still listens on
this machine only, as `monitor`'s does.

## Problem

`monitor` puts what the loop is doing on one page. A page is one window among
many on a laptop, and the loop's work is spread over hours. A room that holds the
whole board at once, life size, makes it something you glance at rather than look
up, and it shows the factory working in a way a screen doesn't.

## Goals

1. Someone in a headset can tell what the loop is on, and what waits on them,
   without taking it off.
2. The room never shows something `monitor`'s page wouldn't: one source for both.
3. Nothing about it reaches beyond this machine and the headset on its cable.
4. It's comfortable for the length of a glance and for half an hour.

## Non-Goals

- The four buttons. Each one shows an issue's whole text before it labels it,
  and reading a long issue in a headset is poor. The room says how many things
  wait on you and leaves the yes to the page.
- Walking around. It's a seated room; nothing moves you.
- A headset on the local network, or one without a cable. See *Out of Scope*.
- A room several people share.

## Design

```bash
./factory add vr                # needs monitor on
./factory vr                    # serve the board and the room, print the address
./factory vr --quest            # also connect a Quest on USB and open the room in it
```

### What it stands on

`vr` `requires` `monitor` (SPEC-003). It runs `monitor`'s server, with the same key,
checks and board data, and adds one page, the room, beside the board. It reads
no file and asks no tracker that `monitor` doesn't, and uses no agent and no model
tokens.

Where each card stands is worked out in Python, from `monitor`'s columns, and
sent with the board. The page only draws. That keeps the layout where the loop's
own tests reach it.

### Reaching the headset

A Quest on USB in developer mode, with `adb` from Android's platform tools on
this machine. `--quest`:

1. Checks `adb` is there and sees exactly one headset, and says what's wrong if not.
2. Runs `adb reverse tcp:<port> tcp:<port>`, so `localhost:<port>` on the headset
   is the server here. Nothing listens on the network.
3. Opens the room's address, key included, in the headset's browser with
   `adb shell am start`, so nobody types the key.
4. On stop, removes that one reverse with `adb reverse --remove`.

The browser counts `localhost` as secure, which WebXR needs, so there's no
certificate to make. Without `--quest`, the address works in any desktop browser
as a flat 3D view with the mouse, and in a WebXR emulator.

### The room

| Where | What |
|---|---|
| In front, a curved wall | The six columns, left to right as `monitor` orders them, *Needs you* nearest the middle of your view |
| A card | Its number, title, repo when there's more than one, round, how long, cost when reported, and the column's word, never its colour alone |
| A column with more than five cards | The first five in full, and the rest below them as small tiles: the number, and in *Needs you* a word for why. A tile opens the same details. A column holds 45. With more than that it shows 44, and a last tile says how many it doesn't show: 2 of 46, 56 of 100 |
| Point at a card | A panel with its details from `monitor`, one part at a time, as plain text: *About* (its words from the board, the issue, and its links as text), then a tab for each file `monitor` gives, such as the plan, test output and review. Long text turns by the page. *Close* shuts it |
| Right of the wall | *Right now*: the issue being worked on, its step out of plan, build, and test and review, the round, how long and cost, and the end of its last finished tests. Pointing at it opens that issue's tests. With more than one loop working it shows one at a time, says how many, and has a *Next* button |
| Under *Right now* | *Open monitor's page*: leaves the room and shows the flat page in the headset's browser. *Back* returns to the room's page, where *Enter the room* is |
| *Needs you* | The longest wait first, whether it's blocked or a pull request to review, with the wait in large words: *Waiting 3 days*. One whose wait isn't known goes last |
| Further right | Trends, once `monitor` has them: its four figures as charts, with the day its history starts and how many issues they rest on. That's a long turn from a chair, so *Trends in front*, under *Right now*, brings them forward, and puts them back |
| Above the wall | Whether a loop is running, as `monitor` says it, and when the board last read cleanly |

Controllers and hands both point. A card that moves column slides there over a
second; nothing else moves on its own, and nothing flashes.

The loop writes its test output when the tests end, not as they run. So while they
run, *Right now* says the step it's on and still shows the last tests that finished,
under that name. Before any have finished in this run, it says so.

`monitor`'s page opens from `vr`'s own server, which refuses every change. If the page
has buttons, pressing one says that this copy only looks, and to run
`./factory monitor` for that.

### Drawing it

three.js 0.185.1, MIT, its two minified files copied into the extension with their
licence. `vr.py` holds the version and each file's SHA-256, since `extension.json`
isn't copied into a factory. The page loads them from the server like everything
else and nothing from the internet. It uses nothing from three.js's `examples/`
folder: the controller models there are fetched from a public address. Each card's
words are drawn onto a canvas, so text from an issue can never become markup.

## Affected Areas

In the extensions repo, a new `extensions/vr/`. `monitor` changes in one way: a card
in *Needs you* also gives its wait as a number of minutes, beside the words it gives
now. `vr` builds on its server and handler, and `monitor`'s `Host` check already
accepts `localhost:<port>`. In this repo, `extensions/known.json` and the README's
Extensions section.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Ubiquitous | Each issue shall be in the column `monitor`'s page shows it in, from the same board data: on a card of its own or, in a column of more than 45, counted on the last tile. The cards shown and that count shall add up to the column's issues. |
| REQ-002 | Event-Driven | When the board changes, the room shall show it within 3 seconds, without reloading. |
| REQ-003 | Ubiquitous | Where each column and card stands shall be worked out by the server, from the board, and be the same for the same board. |
| REQ-004 | Event-Driven | When a person points at a card and selects it, the room shall show that card's details as `monitor` gives them, one part at a time. |
| REQ-005 | State-Driven | While no loop is running, or `monitor` can't tell, the room shall say so above the wall and show no card as being worked on. |
| REQ-006 | Unwanted | If the board can't be read, then the room shall keep the last cards, say what couldn't be read, and when the last good read was. |
| REQ-007 | Ubiquitous | The room shall offer no action that changes a label, the loop or a file. |
| REQ-008 | Event-Driven | When `--quest` is given, the command shall reverse the port, open the room in the headset, and remove that reverse when it stops. |
| REQ-009 | Unwanted | If `adb` is missing, or sees no headset or more than one, then `--quest` shall say which, and serve the page anyway. |
| REQ-010 | Ubiquitous | The room shall hold 72 frames a second on a Quest 2 with 100 cards on the board. |
| REQ-011 | Ubiquitous | The room shall need no movement, move the view only with the person's head, show nothing flashing, and never tell a state by colour alone. |
| REQ-012 | Ubiquitous | The same address shall work in a desktop browser as a flat 3D view. |
| REQ-013 | State-Driven | While a loop is working on an issue, the room shall show that issue's step, round, time, cost when reported, and last finished tests, without anything being opened. Tests from an earlier run shall not be shown there. |
| REQ-014 | Event-Driven | When a person chooses *Open monitor's page*, the room shall end the headset view and open `monitor`'s page from the same server, with no key in the address. Going back shall reach the room's page with nothing to paste. |
| REQ-015 | Unwanted | If something on that page asks for a change, then the server shall refuse it and say to run `./factory monitor`. |
| REQ-016 | Ubiquitous | *Needs you* shall show the longest wait first, from the time `monitor` gives, and say each full card's wait in words. |
| REQ-017 | Event-Driven | When `monitor` has Trends, the room shall show the same figures from the same data, to the right or in front as the person chooses, and show no figure `monitor` leaves out. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001, REQ-003 | `monitor`'s saved boards for every column give the expected places, twice the same; a card that moves keeps its slot order; *Needs you* is in order of wait, ties and unknown waits included; columns of 45, 46 and 100 lose no issue from the count | unit tests |
| AC-002 | REQ-005, REQ-006 | A dead loop, a lock nobody can vouch for, and a board that fails then reads again | unit tests |
| AC-003 | REQ-007, SEC-002 | The room's page carries no request that writes, and the server refuses one from it | unit tests |
| AC-004 | REQ-008, REQ-009 | A stand-in `adb` with no headset, one, and two; the reverse is removed on stop and on Ctrl-C | unit tests |
| AC-005 | SEC-001 to SEC-004 | The served page names no address but its own; each copied three.js file matches its SHA-256; a `Host` of `localhost:<port>` is let in and any other refused | unit tests |
| AC-006 | REQ-002, REQ-004, REQ-010, REQ-011, Goal 1 | Pat follows one sandbox issue from label to merge in a Quest, seated, for the whole run, and points at its card at each step. Then a made-up board of 100 cards, with the lowest frame rate seen at 72 or more | live, watched, a few dollars of model use, on Pat's yes |
| AC-007 | REQ-005, REQ-006, REQ-012 | The same issue followed in a desktop browser and in a WebXR emulator, then the made-up boards and failures T010 lists | live, a person |

| AC-008 | REQ-015, REQ-014 | Every request that writes, on `monitor`'s paths and on `vr`'s, gets the refusal in words and changes nothing; the room opens only the fixed address `/`, without the key | unit tests |
| AC-009 | REQ-004, REQ-013, REQ-014, REQ-016, REQ-017 | In a Quest 2, seated: read the charts' smallest labels, and read *Right now* and a card's tests without leaning in, go to `monitor`'s page and back into the room, and see the same issue and step on both. In a desktop browser: no loop, two loops, no tests yet, and tests from an earlier run | live, a person |
| AC-010 | REQ-017 | `monitor`'s made-up history gives the charts its own totals; an empty history, and four issues, show the words and no figure | unit tests |

The loop builds and proves everything up to AC-006. Its checks run Python and
can't see inside a headset, so AC-006, AC-007 and AC-009 are done by a person.

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Reading `status.json` or the tracker in `vr` instead of taking `monitor`'s board | REQ-001, Goal 2 |
| FS-002 | Listening on the network so the headset can reach it without a cable | SEC-001 |
| FS-003 | Loading three.js, a font or an image from the internet | SEC-003 |
| FS-004 | Putting a card's text into the page as HTML to lay it out | SEC-002 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | The server shall listen on `127.0.0.1` only, as `monitor`'s does. It shall accept `localhost:<port>` as its own `Host` as well, as `monitor` already does, since that's what the headset asks for, and nothing else. |
| SEC-002 | Every word from an issue, a plan, test output or a review shall be drawn as text on a canvas, never as HTML, and no link in the room shall be followed from it. The one address the room opens is its own server's `/`. |
| SEC-003 | The page shall load only from its own server, under `monitor`'s content security policy, and the server shall refuse to start if either copied three.js file doesn't match its SHA-256. |
| SEC-004 | `--quest` shall reverse only the server's own port and remove only that reverse. It shall use nothing else that opens a port, `adb forward` included. The one listener on the headset is that reverse. |

Any app on the headset can reach `localhost:<port>` while the cable is in. The
page and three.js hold nothing private and need no key. Everything from the board, an
issue or a file needs the key made at each start, and that is what keeps them out.

## Privacy and Compliance Requirements

The room shows what `monitor` shows and sends nothing anywhere. The browser gives
the page the headset's position, which it uses only to draw and never keeps or
sends. It keeps no record of who looked.

## Evaluation Requirements

None identified for this spec.

## Dependencies

- SPEC-019 Phase 2: the column function, the server, the page and the unread
  states (T005 to T008), drafted as extensions #45 on this repo's #146. The room
  is built after both merge.
- SPEC-019's Trends, for the Trends panel. Until then the panel isn't shown.
- SPEC-003's `requires`, and SPEC-009's `commands`, for `./factory vr`.

## Out of Scope

- A headset on the local network, or without a cable, such as a Vision Pro. It
  needs the server to listen beyond this machine, with a certificate, and gets a
  spec of its own if it's wanted.
- The four buttons in the room, or working from the page it opens.
- Test output line by line as the tests run. The loop keeps it only when they end, so
  that would be a change to the core.
- Talking to the room. The `voice` extension could join it later.
- A loop on another machine, as for `monitor`.
- A team's own panels in the room. SPEC-024 has them.

## Open Questions

Answered by Pat, 2026-12-27:

- [x] It's the `monitor` board as a room, to look at, not a new view of its own.
- [x] It's for a Meta Quest on USB first, so the server stays on this machine.
- [x] It draws with a copied, pinned three.js, not raw WebGL.
- [x] A factory loop builds it, after `monitor`'s board.
- [x] *Needs you* is in order of how long each has waited, all on the wall at one distance.
  Standing the longest ones nearer was tried in the headset, and looked like odd steps.
- [x] It has both ways to watch the loop: a panel of what it's doing right now, and
  `monitor`'s own page a button away.
- [x] Q1. The live check is on a Quest 2, the headset there is to test on and the slowest of
  the three. A Quest 3 or 3S should do at least as well, and isn't checked. This replaces
  the first answer, which was a Quest 3 or 3S.
