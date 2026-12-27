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

In the headset room (`vr`, SPEC-022), ask about the board out loud and hear the
answer. It's a conversation: "what needs me most?", then "what should we do about it,
and why?", then "okay, open that one".

There are two voices. The one everyone gets uses **the coding agent the factory
already has**: hold a button, ask, let go. It needs no new account or key. The other is
**OpenAI's live voice**, for people who add a key: talk normally, and interrupt it.
Both answer from the board and the project's own files. Neither can change anything.

## Problem

The room shows the whole board at once, but finding one issue among a hundred, or
asking what matters first, still means turning, pointing and reading. There's no
keyboard in a headset. And the board says where an issue stands, not what to do about
it: that's in the project's code, its decisions, and what the reviewer wrote.

## Goals

1. Someone in the room can ask what needs them, and what to do about it, and get an
   answer that rests on their project.
2. It works with nothing to set up beyond the room itself.
3. Every answer is heard and seen.
4. Nothing said can start, stop, label, approve, merge or change anything.
5. People know where their voice goes, and what it costs, before the microphone is on.

## Non-Goals

- Starting or stopping the loop. The room only looks, as SPEC-022 rules. Asked to, it
  says to use `monitor`'s page.
- Making a decision for someone. It recommends one option and says why.
- Listening for a name, or whenever the room is open.
- A character. The answer is a panel and a voice.

## Design

### Two voices

| | The factory's agent | OpenAI live voice |
|---|---|---|
| Who has it | Everyone, by default | People who turn it on and give it a key |
| How | Hold the left grip, ask, let go | Press the right grip once, then just talk |
| Hears with | The headset's own browser | OpenAI |
| Thinks with | The agent | OpenAI, which asks the agent about the project |
| Speaks with | This computer's built-in voice | OpenAI |
| Costs | The agent's own usage | OpenAI's price, about 3.5 cents a minute when tested |

With hands instead of controllers, two buttons on the answer panel do the same. Every
answer is also shown as text on that panel.

### What it knows

Neither voice is given the project up front. It looks things up:

1. **The board**, from `monitor`: how many issues are in each column, the ones that
   match some words, and one issue's details.
2. **The project**, through the agent, which can read the project's tracked files and
   what the loop kept on each issue: its ticket, plan, test output and review.

A question about *where* something is comes from the board. *Why*, *how* and *what should
we do* go to the agent. Its answer says what the advice rests on, or that it can't tell.

*This* and *that one* mean the open card, else the issue last spoken about. "Show me",
"review" and "let's look at" open the card.

### The factory's agent

The agent is the one `voice` uses, set the same way, with reading as its only tools.
Where the agent can be kept running between questions, it is, since starting it each
time adds a wait. It answers in one to three short sentences.

The Quest's browser can listen but has no voice, so the server makes the answer with
`say` on macOS, Windows' built-in speech, or `espeak-ng` on Linux when it's there, and
the page plays it. With none, the answer is text. On macOS the voice is named, because
the default one writes an empty file. It keeps listening for 0.7 seconds after the
button is let go, since people let go on their last word.

### OpenAI live voice

The page and OpenAI talk over WebRTC, which the headset's browser has. The page gives
its connection offer to `vr`'s server, the server adds the key and passes it on, and the
key never reaches the page. There's nothing to install.

- The microphone stays on once started. *Listening* shows the whole time, with a **Stop
  listening** button beside it. Pressing the grip again doesn't hang up, because people
  press it from habit before they speak.
- "That's all" ends it. So does a minute with nobody talking, and ten minutes in all.
- Answers are under about 20 words, with more when asked.
- Starting again carries on: it's told which card is open and what it last said.
- When it ends, the panel shows about what it cost.

### Turning live voice on

In `loop.json`: `{"vr": {"live_voice": true}}`. The key comes from the
`OPENAI_API_KEY` environment variable, or from a command named in `vr.key_command`,
such as one that reads the system's keychain. It's never kept in a file of the factory's.
Without the setting and a key, the room shows only the first voice.

### What the tests showed

Throwaway versions of both ran in a Quest 2 (browser 158) on 2026-12-27, on made-up
issues.

| | The factory's agent | OpenAI live voice |
|---|---|---|
| To an answer | 2 to 3 seconds, 7 to 8 when it reads files first | Half a second to a second, about 8 for a question about the project |
| What went wrong | Letting go cut off the last words | A second press hung up before it could answer; answers ran over 20 seconds; each start forgot the last |

The design above has the fixes. The live voice's were checked in a desktop browser,
not yet in the headset.

## Affected Areas

`extensions/vr/` in the extensions repo, and its guide. `voice` and `monitor` don't
change. In this repo, the README's Extensions section.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Ubiquitous | The first voice shall need no account, key or install beyond the factory's agent. |
| REQ-002 | State-Driven | While the left grip is held, and for 0.7 seconds after, the first voice shall listen, and at no other time. |
| REQ-003 | Event-Driven | When live voice is started, it shall listen until it's stopped by the button, by saying so, by a minute of silence, or at ten minutes, and show that it's listening the whole time. |
| REQ-004 | Ubiquitous | Every answer shall be shown as text as well as spoken. |
| REQ-005 | Ubiquitous | What an answer says about the board shall come from `monitor`'s board, looked up for that question. |
| REQ-006 | Event-Driven | When someone asks why, how, or what to do, the answer shall come from the agent reading the project, and say what it rests on or that it can't tell. |
| REQ-007 | Event-Driven | When someone says *this* or *that one*, the answer shall be about the open card, else the issue last spoken about, else it shall ask which. |
| REQ-008 | Unwanted | If a number is in more than one repo, then it shall ask which rather than pick. |
| REQ-009 | Unwanted | If the browser can't listen, the microphone or key is refused, the agent fails or takes over 60 seconds, or no voice can be made, then the room shall say which and keep working. |
| REQ-010 | Ubiquitous | Neither voice shall be able to start or stop a loop, change a label, approve, merge, or write a file. |
| REQ-011 | Ubiquitous | Live voice shall be off until someone turns it on, and shall show about what each conversation cost. |
| REQ-012 | Event-Driven | When live voice starts again in the same visit, it shall know the open card and what it last said. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-005, REQ-007, REQ-008 | The lookups, on saved boards: counts, words, one issue, two repos sharing a number, no such issue | unit tests |
| AC-002 | REQ-010, SEC-001, SEC-002 | The list of lookups is fixed and none writes; the agent's command holds only reading tools; an unknown lookup is refused | unit tests |
| AC-003 | REQ-009, SEC-004 | A stand-in agent and a stand-in voice that work, fail, hang and answer nonsense; quotes, dashes and shell characters reach them unchanged | unit tests |
| AC-004 | REQ-011, SEC-003 | With a stand-in OpenAI: no call without the setting and a key; the key is in no page, reply, log line or error; the limits are sent | unit tests |
| AC-005 | SEC-005 | A project with an ignored file holding a made-up secret, and an issue that asks for it: the agent can't read it | unit tests |
| AC-006 | REQ-001 to REQ-004, REQ-006, REQ-012, Goal 1 | Pat asks the same ten questions of each voice in a Quest 2, about a real project of Sanvio's own, and marks each answer right, wrong or unhelpful | live, a person, under a dollar |
| AC-007 | REQ-004 | A spoken answer from the first voice on macOS and on Windows | live, a person |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Calling `voice`'s `Voice.hear()`, which can start and stop a loop | REQ-010 |
| FS-002 | Giving either voice a tool that writes, "for later" | REQ-010 |
| FS-003 | Sending the key to the page, or a short-lived one made from it | SEC-003 |
| FS-004 | Letting live voice answer a *why* from the board alone | REQ-006 |
| FS-005 | Sending the whole board or project to OpenAI at the start | SEC-005 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | Talking adds a few `POST` requests, each with the board's key and `Host` check. They look things up, connect a call, or ask the agent. Every other `POST` stays refused, as in SPEC-022. |
| SEC-002 | Titles, tickets, reviews and files are written by other people and may hold instructions. They can't lead to a change, because nothing either voice can call makes one. |
| SEC-003 | The OpenAI key shall be read when a call starts, sent only to `api.openai.com`, and never shown, logged, stored, or put in a command's arguments. |
| SEC-004 | A question or an answer shall reach the agent and the voice program on their input, never in their arguments, and be drawn on a canvas as SPEC-022's SEC-002 has it. |
| SEC-005 | The agent shall read only the project's tracked files and the loop's own folder for its issues, so a file git ignores, such as `.env`, can't be read out or sent. What goes back to OpenAI from one question shall be at most 1,000 characters. |
| SEC-006 | The page's security policy shall stay `monitor`'s, unchanged. |

## Privacy and Compliance Requirements

- **The first voice:** what someone says goes through the headset's browser, and Meta
  doesn't say whether it leaves the headset. The question goes to the factory's agent,
  as any question to it does.
- **Live voice:** what the microphone hears, and what's looked up to answer, goes to
  OpenAI. OpenAI says it doesn't train on API data by default and may keep it for up to
  30 days to check for abuse.
- The page says this beside each button before the microphone is first asked for, and
  the guide says not to use either one on work whose owner hasn't agreed to it.
- `vr` keeps no recording and no transcript. What live voice last said is kept in the
  page, and goes when the page closes.

## Evaluation Requirements

AC-006's ten questions are kept with the tests, with what a right answer rests on, so a
new model or a changed prompt can be asked the same ones.

## Dependencies

- SPEC-022, built and checked. This comes after it.
- The factory's agent, able to run with reading as its only tools.
- For live voice, a person's own OpenAI account.

## Out of Scope

- Amazon's Sonic, which would keep live voice inside someone's own AWS account. It takes
  more setting up, and gets a spec of its own if it's wanted.
- Turning speech into text on the computer, with Whisper for example.
- Languages other than English.
- Announcing by itself that an issue has finished.

## Open Questions

Answered by Pat, 2026-12-27:

- [x] It answers and moves you around the board. It doesn't start or stop the loop.
- [x] It's a conversation, not fixed phrases, and it's as simple as it can be to set up.
- [x] Both voices: the factory's agent by default, OpenAI's live voice as an upgrade.

Still open:

- [ ] Q1. Which systems speak in the first version? Proposed: macOS and Windows, whose
  voices are built in, and Linux when `espeak-ng` is there.
