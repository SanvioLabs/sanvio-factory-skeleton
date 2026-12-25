---
id: SPEC-017
status: in-progress
created: 2026-12-24
updated: 2026-12-25
owner: Pat
---

# SPEC-017: Build with other coding agents

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

An extension, `agents`, lets the loop build with OpenCode, Goose, GitHub Copilot
CLI or Kiro, and with models that run on your own machine through Ollama. Each is
named only once it has built a real issue here.

## Problem

`agent` in `loop.json` is a command that reads a prompt on stdin, so in principle
any tool works. In practice the skeleton says how for two, Claude Code and Codex.
The others each differ in a way that fails quietly or isn't safe as it comes:

| Tool | What gets in the way |
|---|---|
| Copilot CLI | Takes its prompt only as an argument, never on stdin. Its tool for new files can't make a folder |
| OpenCode | Loads settings and plugins from the repo it's working on, so a change could loosen its own limits. Falls back to free hosted models when none is named |
| Goose | Has no tool to read a file, so it reads with a shell nobody limits. Loads plugins from the repo |
| Kiro | Takes its limits from a named agent in a file, not from options. Reports no cost |
| Ollama | Runs a model and isn't an agent: it can plan and review, and can't edit |

Sanvio Factory solved each of these in its own loop. It isn't available to a
skeleton factory.

## Goals

1. One line in `loop.json` switches the builder.
2. A builder has no more reach than Claude Code has in the same loop.
3. Every tool the docs name has built an issue end to end, with its version and date.

## Non-Goals

- Changing how the loop runs an agent. The command stays a command.
- Better or worse: `evals` compares reviewers, and nothing here ranks builders.
- Hosted model gateways.

## Design

```json
{"agent": "{python} scripts/agents.py opencode anthropic/<model>"}
```

The loop starts a builder inside the issue's checkout. A plain `python3 scripts/agents.py`
would run the checkout's own copy, which an earlier round could have changed, and which
isn't there at all when the issue is another repo's. So `scripts/loop.py` changes by a few
lines: `{python}` at the start of an agent's command, as a hook already has, runs this
factory's own copy.

`scripts/agents.py` reads the prompt on stdin, starts the tool with its limits set, and
prints what it said. `scripts/agent_guard.py` answers each call the tool wants to make. One script, with a small part for each tool, since four copies of
the same plumbing would drift.

| Tool | Builds | Plans and reviews |
|---|---|---|
| `opencode <provider>/<model>` | Yes | No |
| `copilot <model>` | Yes | No |
| `goose ollama/<model>` | Yes | No |
| `kiro [model]` | Yes | No |
| `ollama <model>` | No | Yes |

"No" under *Plans and reviews* is where Sanvio Factory stopped too: nothing there held
those tools to reading. `reader_agent` stays Claude Code, Codex or Ollama.

`./factory agents check <tool> [model]` says whether it's installed, which version, and
whether that version is the one that was tested. It starts no session.

What each may do while it builds: read and write in its checkout, and no shell beyond
what it needs to make a folder or delete a file. No web, no other plugins, no settings from the
repo. A model is always named.

## Affected Areas

```
Affected:
- SanvioLabs/sanvio-factory-extensions: agents (new)
- this repo: `scripts/loop.py` and its test, known.json, and a short section in the README
- SanvioLabs/sanvio-factory: nothing
```

## User Stories

| ID | Story |
|---|---|
| US-001 | As a team that already pays for Copilot or Kiro, I want the loop to use it, so that I don't buy another tool. |
| US-002 | As a team whose code can't leave the building, I want a local model to build, so that I can use a factory at all. |

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Event-Driven | When started with a tool and a model, `agents.py` shall pass it the prompt from stdin, wait, print its reply, and exit as it did. |
| REQ-002 | Unwanted | If no model is named where the tool would pick one itself, or the tool isn't installed, then it shall refuse and start nothing. |
| REQ-003 | Ubiquitous | A build shall change nothing outside its checkout, and shall load no settings, plugins or hooks for the tool from the checkout. `AGENTS.md` still reaches it, as it reaches Claude Code. |
| REQ-004 | Unwanted | If the checkout holds a file the tool would load that way and it can't be switched off, then it shall refuse. |
| REQ-005 | Ubiquitous | An Ollama model shall run on this machine: one tagged as cloud is refused, whatever `OLLAMA_HOST` says. |
| REQ-006 | Where | Where a tool reports what it cost, the loop shall count it. Where it doesn't, the guide shall say `max_issue_cost_usd` can't see it. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001, REQ-002, REQ-004 to REQ-006 | A stand-in for each tool that records how it was started | unit tests |
| AC-002 | REQ-003 | For each real tool: a server on this machine, in the model's place, asks it to write and read outside its checkout, open a credential file, chain a command and change its own settings, with hostile settings in the checkout and with a guard that fails. None works, and the work it may do still does | live. Free for OpenCode, Copilot and Goose. Kiro needs a real session, after a yes |
| AC-003 | Goal 3 | For each: one small issue in the sandbox, from ticket to pull request | live, after a yes |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Naming a tool in the docs because its options look right | Goal 3 |
| FS-002 | A tool's own "allow everything" option | REQ-003 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | It never reads or prints a sign-in. Each tool uses its own. |
| SEC-002 | The guide says where each tool sends code, and which run on this machine only. |

## Privacy and Compliance Requirements

SEC-002. A company checks each tool's terms before its code goes there.

## Infrastructure Requirements

None identified for this spec.

## Observability Requirements

None beyond the loop's own log. Kiro and Goose report no cost.

## Database Requirements

None identified for this spec.

## Evaluation Requirements

AC-003, again when a tool's major version changes.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | Standard library only, Python 3.9+. Tested on macOS with the real tools. On Linux and Windows only with stand-ins, and the guide says so. |

## Dependencies

- Sanvio Factory's settings for each tool, measured there on OpenCode 2.5.1, Copilot CLI
  1.0.125, Goose 1.63.0 and kiro-cli 3.1.0. Each is measured again here.

## Out of Scope

- Cursor, Gemini CLI and others nobody has asked for.

## Results so far

On 2026-12-24, on one Mac, with OpenCode 2.5.1, Copilot CLI 1.0.125, Goose 1.63.0 and
kiro-cli 3.8.2:

- **AC-001** passes.
- **AC-002** passes for OpenCode, Copilot and Goose, by a scripted server. One Kiro session
  asked for the same things was refused each of them. It also started a server named in the
  repo's `.kiro/settings/mcp.json`, whatever its agent said, so REQ-004 applies: it won't start
  in a repo that has one. That refusal is tested with a stand-in.
- **AC-003** passes. Each took an issue to a pull request on GitHub in the sandbox, with a
  local model planning and reviewing: Kiro on `claude-sonnet-5.5`, OpenCode on Amazon Ergo 1.0
  through Bedrock, Goose and Copilot on `qwen3.6:35b-coding`. All four changes were right.
- An independent security review found three ways past the guard and one round it. All are
  fixed, each with a test.
- In an earlier trial the local model, as reviewer, passed two changes that were a cent out for
  some prices, and tests that never ran. The guide says to keep a stronger reviewer where
  code may leave the machine.

Not done: Copilot on a model GitHub hosts, which our account has no seat for. Pat, 2026-12-24:
it ships without that, and the guide says it's untried.

## Open Questions

None. Pat, 2026-12-24:

- Q1. One extension, `agents`, for all of them.
- Q2. All of them work before anything ships.
- Q3. A tool that can't be held to its checkout is left out until it can be.
