---
id: SPEC-023
status: draft
created: 2026-12-27
updated: 2026-12-27
owner: Pat
---

# SPEC-023: Talking to the room

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

In the headset room (`vr`, SPEC-022), hold a button on the controller, ask about the
board, and let go. The answer is read out loud and shown as text. "Why is this
blocked?" works on the card you have open, and "show me that one" on the issue it
just named. It answers questions and moves you around the board. It can't change
anything.

## Problem

The room shows the whole board at once, but finding one issue among a hundred, or
asking what matters first, still means turning, pointing and reading. There's no
keyboard in a headset. Saying it is quicker, and an answer you hear leaves your eyes
on the wall.

## Goals

1. Someone in the room can ask what needs them, and open an issue, without pointing.
2. Every answer is heard and seen, so it works with the sound off or for someone who
   can't hear it.
3. Nothing said can start, stop, label or change anything.
4. People know where their voice goes before the microphone is on.

## Non-Goals

- Starting or stopping the loop. The room only looks, as SPEC-022 rules. Asked to, it
  says to use `monitor`'s page.
- Open questions that need an agent. The `voice` extension's page answers those.
- Listening all the time, or for a name.
- A character. The answer is a panel and a voice.

## Design

### What you can say

| Say | What happens |
|---|---|
| "What needs me?" | How many issues do, and the first one, with why |
| "What's happening?" | What each loop is doing |
| "What's in the queue?" | How many wait, and which is next |
| "Show issue 146", "open 146" | Opens that card and says where it stands |
| "Why is issue 146 blocked?" | Opens it and gives the reason the board has |
| "Why is this blocked?", "review that one" | The same, for the issue in question (below) |
| "Close" | Closes the open card |
| Anything else | It says what it heard, and two things it can answer |

*This*, *that* and *it* mean the open card. With none open, they mean the last issue an
answer named. With neither, it asks which one. When two repos have an issue with the
same number, it asks which repo.

"Review" opens the card. It never approves or merges anything.

### Listening

The headset's own browser turns speech into text, only while the grip button is held,
and for about 0.7 seconds after, since people let go on their last word. With hands
instead of controllers, a *Talk* button on the answer panel does the same. What it
heard shows as you talk.

The microphone is asked for only when someone presses *Allow the microphone* on the
page, before they enter the room. The line beside it says that the headset's browser
turns speech into text, and that its maker doesn't say where the audio goes.

### Understanding and answering

The text goes to `vr`'s server, which matches it against fixed phrases and answers
from `monitor`'s board. No model is asked, so it costs nothing. The phrases come from
the `voice` extension's `understand()`, with a few of the room's own. `vr` doesn't
require `voice`: without it, the room works as SPEC-022 has it and shows no way to talk.

`voice`'s own answers aren't used, because they cover the factory's own loop and not
its projects'. The board covers both.

### Speaking

The Quest's browser has no speech of its own, so the server makes the answer with the
computer's built-in voice and the page plays it. Making it uses no online service.

| System | Voice |
|---|---|
| macOS | `say`, with a named voice. The default one writes an empty file |
| Windows | The speech built into Windows, through PowerShell |
| Linux | `espeak-ng`, when it's installed |

With no voice, or when making one fails, the answer is shown as text and the page
says why once. Talking again stops an answer that's still playing.

### What a test showed

A throwaway version ran on a Quest 2 (browser 158) on 2026-12-27, on made-up issues.
It listened inside the room, opened a card by number, and read answers out loud. The
voice took about 0.6 seconds to make on a Mac. Letting go early had cut off the last
words, and "let's go ahead and review that one" wasn't understood. Both are in this
design.

## Affected Areas

`extensions/vr/` in the extensions repo, and its guide. `voice` and `monitor` don't
change. In this repo, the README's Extensions section.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | State-Driven | While the grip or *Talk* is held, and for 0.7 seconds after, the room shall listen. At any other time it shall not. |
| REQ-002 | Event-Driven | When speech has been turned into text, the room shall show what it heard, then the answer. |
| REQ-003 | Ubiquitous | Every answer shall come from the board `monitor` gave, and agree with the card on the wall. |
| REQ-004 | Ubiquitous | Every answer shall be shown as text, whether or not it's spoken. |
| REQ-005 | Event-Driven | When a voice is there, the answer shall start playing within 2 seconds of the text being ready. |
| REQ-006 | Event-Driven | When someone says *this*, *that* or *it*, the answer shall be about the open card, else the last issue named, else it shall ask which. |
| REQ-007 | Unwanted | If a number is in more than one repo, then the room shall ask which rather than pick. |
| REQ-008 | Unwanted | If something isn't understood, then the room shall say what it heard and what it can answer, and do nothing else. |
| REQ-009 | Unwanted | If the browser can't listen, the microphone is refused, or no voice can be made, then the room shall say which and keep working. |
| REQ-010 | Ubiquitous | No phrase shall start or stop a loop, change a label, run an agent, approve, merge or write a file. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-003, REQ-006 to REQ-008 | Each phrase in the table and its close variants, on saved boards, with a card open, with none, and with two repos sharing a number | unit tests |
| AC-002 | REQ-010, SEC-001 | Every start and stop phrase `voice` knows gets the refusal, and nothing in `vr` can reach `Factory.start`, `Factory.stop` or an agent | unit tests |
| AC-003 | REQ-005, REQ-009, SEC-003 | A stand-in voice that works, fails, hangs and writes an empty file; text with quotes, dashes and shell characters reaches it unchanged | unit tests |
| AC-004 | SEC-001, SEC-002 | A question without the key, too long, or not text is refused; nothing heard is written to a file or the terminal | unit tests |
| AC-005 | REQ-001, REQ-002, REQ-004, Goal 1 | Pat asks every phrase in the table in a Quest 2, once with controllers and once with hands, then with the sound off | live, a person |
| AC-006 | REQ-005 | A spoken answer on macOS and on Windows | live, a person |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Calling `voice`'s `Voice.hear()`, which can start and stop a loop and run an agent | REQ-010 |
| FS-002 | Passing an answer to a voice as part of a command line | SEC-003 |
| FS-003 | Sending audio or text to an online speech service from the server | Goal 4 |
| FS-004 | Keeping the microphone open between questions | REQ-001 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | Asking is one new request, a `POST` to `/api/ask`, with the same key and `Host` check as the board. It shall read and answer only. Every other `POST` stays refused, as in SPEC-022. |
| SEC-002 | A question shall be at most 500 characters. It shall be matched as text, never run, and never written down. |
| SEC-003 | An answer can hold an issue's title, which anyone who can open an issue wrote. It shall reach the voice program on its input, never in its arguments, and be drawn on a canvas as SPEC-022's SEC-002 has it. |
| SEC-004 | The page's security policy shall stay `monitor`'s, unchanged. |

## Privacy and Compliance Requirements

- What someone says goes through the headset's browser. Meta doesn't say whether it
  leaves the headset. The guide and the page say so, and say not to talk about
  anything confidential.
- The microphone is off until someone turns it on, and hears nothing between questions.
- `vr` keeps no recording and no transcript. The spoken answer is made in a temporary
  file, deleted once it's sent.

## Evaluation Requirements

None. It matches fixed phrases and asks no model.

## Dependencies

- SPEC-022, built and checked. This comes after it.
- The `voice` extension, for its phrases.

## Out of Scope

- Turning speech into text on the computer, with Whisper for example. It keeps the
  audio on the machine, and gets a spec of its own if someone needs that.
- Languages other than English.
- Announcing by itself that an issue has finished.

## Open Questions

Answered by Pat, 2026-12-27:

- [x] It answers questions and moves you around the board. It doesn't start or stop the loop.
- [x] It answers out loud.

Still open:

- [ ] Q1. Which systems speak in the first version? Proposed: macOS and Windows, whose
  voices are built in, and Linux when `espeak-ng` is there.
