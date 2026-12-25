---
id: SPEC-018
status: draft
created: 2026-12-25
updated: 2026-12-25
owner: Pat
---

# SPEC-018: What every agent used, and about what it cost

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

The loop keeps one record for each agent session: which agent and model, and how
many tokens it used. An extension, `usage`, prices those records from a dated
price list and reports by issue, step, agent and model. With it on, a spending
limit also works for agents that report tokens and no dollars, such as Codex.

## Problem

The loop records one dollar figure for each issue, and only from an agent that
prints one. Claude Code does. Codex reports tokens and no dollars, so its
sessions count as $0, `max_issue_cost_usd` can't stop them, and nobody can compare
the two. Claude's own output also says how many tokens each model used, and the
loop throws that away.

So three ordinary questions have no answer: what did this issue really use, which
step spends the most, and would another agent or model cost less.

What each agent gives a script, from its documentation or source on 2026-12-25:

| Agent | Tokens | Model | Dollars | Where |
|---|---|---|---|---|
| Claude Code | yes, by model | yes | yes | its JSON result |
| Codex | yes | in its session file only | no | `codex exec --json`, and `~/.codex/sessions/` |
| OpenCode | yes | in its database | yes | `run --format json` |
| Goose | yes | in its database | yes, at API prices | `run --output-format json` |
| Copilot CLI | yes, by model | yes | credits, at $0.01 each | its session file |
| Kiro | not documented | not documented | credits only | `/usage` |

The Codex row was also checked against a session file on a real machine. The
others weren't.

## Goals

1. Every agent session the loop starts leaves a record, whichever agent it was.
2. A person can see what an issue, a step, an agent or a model used, and about
   what that costs.
3. The spending limit works for any agent whose tokens and model are known.
4. A figure says what it is: reported, estimated, or unknown. Unknown never shows
   as $0.

## Non-Goals

- Matching a bill. On a subscription, included use isn't billed by the token. An
  estimate says what the same tokens would cost at API prices.
- Sitting between an agent and its provider. See *Why not a proxy first*.
- Sending records anywhere. A person can add a hook that does.
- Reading or keeping prompts, replies, file names or commands.

## Design

### One record for each session

The loop appends a line to `.loop/usage.jsonl`, which git ignores, when an agent
session ends, a failed one included:

```json
{"v": 1, "time": "2026-12-25T18:04:11Z", "repo": "you/shop", "issue": 12, "round": 1, "step": "build",
 "agent": "codex", "model": "example-model", "input": 11538, "cache_read": 9000, "cache_write": 0, "output": 168,
 "reported_usd": null, "credits": null, "seconds": 74, "ok": true}
```

A session that used two models leaves a line for each. `input` never includes
cached tokens. Claude reports it that way. Codex, Copilot and Goose include them, so
the reader takes them out. Without that, cached tokens are priced at the full rate.

### Who reads what

- **Claude Code and Codex** are read by the loop itself, since they're the two it
  supports. For Codex it adds `--json`, as it already adds `--output-format json`
  for Claude, and finds the model in the session file whose ID Codex printed.
- **Every other agent** goes through the `agents` extension (SPEC-017), which
  already ends its output with a result line. That line gains the same fields.
- An agent that gives nothing leaves a record with nulls, so it's counted.

### The extension

```bash
./factory add usage
./factory usage                    # the last 30 days: by agent and model, with a total
./factory usage --issue 12         # each session of one issue
./factory usage --by step          # or agent, model, repo, day
./factory usage --compare          # the same tokens at each priced model's rates
./factory usage --csv usage.csv
./factory usage prices             # the list's date, and the models used that it lacks
```

Each figure is marked `reported`, when the agent gave it, or `estimated`, when it
comes from the price list. A total with any unknown session in it says how many.

`--compare` says plainly that another model would use a different number of
tokens, so it's a guide and not a forecast.

### Prices

`prices.json` ships with the extension: a few dozen models, four rates each, the
date they were checked and where from. The rates come from LiteLLM's published
price file (MIT) at a fixed commit, checked against models.dev. Only that JSON is
copied. The LiteLLM package is never installed: two of its releases carried
credential-stealing code in March 2026.

A person can add or correct a price in `loop.json`. Nothing fetches prices while
the factory runs. A list older than 60 days gets a warning.

### The spending limit

With `usage` on, a session with no reported dollars counts at its estimate toward
`max_issue_cost_usd`. A session whose cost can't be known is still named in a
`BUDGET` line, as today. `"stop_on_unknown_cost": true` blocks the issue instead.

### Why not a proxy first

A gateway that every model call passes through would see agents that report
nothing. It would also hold every prompt and sign-in, and be one more thing that has
to be up. The need is small: of the six agents above, only Kiro documents no
tokens, and it has no setting for a proxy address. For Copilot's own models the
only route found was decrypting its traffic.

A proxy fits a different need: one place to enforce a limit across a team, or to
hold API keys so machines don't. If that need comes up, it gets a spec of its own
and writes the same records.

## Affected Areas

`scripts/loop.py`, `scripts/README.md`, `README.md`, `.gitignore`,
`extensions/known.json`, and in the extensions repo a new `extensions/usage/` and a
change to `extensions/agents/`.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Event-Driven | When an agent session ends, the loop shall append a record for each model it used, with nulls for what isn't known. |
| REQ-002 | Ubiquitous | `input` shall leave out cached tokens, whichever agent reported them. |
| REQ-003 | Unwanted | If an agent's output or session file can't be read, then the loop shall record nulls, log one `WARN` line and carry on. |
| REQ-004 | Unwanted | If a session's model has no price, then the report shall name the model and count the session as unknown, never as $0. |
| REQ-005 | Ubiquitous | Every dollar figure shall say whether it was reported or estimated, and an estimate shall give its price list's date. |
| REQ-006 | Where | Where `usage` is on, `max_issue_cost_usd` shall count the estimate for a session that reported no dollars. |
| REQ-007 | Ubiquitous | Records shall be kept 90 days, or `SANVIO_KEEP_DAYS`, and none dropped while `SANVIO_HOLD` is on. |
| REQ-008 | Event-Driven | When the loop works a project (SPEC-004), its records shall name that repo, and one report shall cover the factory and its projects. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001 to REQ-003 | Saved output from each agent gives the expected record; truncated, empty and changed formats give nulls | unit tests |
| AC-002 | REQ-002 | A mostly cached session is priced the same from Claude's and Codex's ways of counting | unit tests |
| AC-003 | REQ-004, REQ-005 | An unpriced model, an old list and a mixed total each say so | unit tests |
| AC-004 | REQ-006 | A Codex issue over its limit stops before its next agent | unit tests, then live |
| AC-005 | Goals 1 to 3 | One small issue each with Claude Code and Codex. Claude's estimate is within 5% of the dollars it reports, and Codex's tokens match its session file | live, paid, on Pat's yes |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Showing $0 for a session that reported nothing | REQ-004 |
| FS-002 | Guessing tokens from the length of the text | Goal 4 |
| FS-003 | Fetching prices during a run | SEC-002 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | Readers take named number fields, the model's name and the session's ID. Nothing else read from an agent's output or session file is kept in a record or a log. |
| SEC-002 | Nothing in the extension opens a network connection. Prices change only by a pull request a person reads. |
| SEC-003 | A session file is opened only when its ID matches the session the loop just ran. |

## Privacy and Compliance Requirements

A record names a repo and an issue number, and no person. If question 2 adds a
person's own sessions, those records could show how someone works. They stay on
that person's machine unless they add a hook that sends them.

## Evaluation Requirements

None identified for this spec.

## Dependencies

- SPEC-017 for every agent but Claude Code and Codex.
- SPEC-004's per-project state, for REQ-008.

## Out of Scope

- Kiro's credits in dollars.
- A team's records in one place.
- A chart or a dashboard.

## Open Questions

- [ ] Q1. What comes first? **a)** reading what agents report, as above
  (recommended), or b) a gateway every call passes through.
- [ ] Q2. What does it cover? **a)** the loop's sessions first, and a person's own
  Claude Code and Codex sessions as a second phase (recommended), b) both from the
  start, or c) the loop only.
- [ ] Q3. What happens when a session's cost can't be known and a limit is set?
  **a)** say so and carry on, with a setting to stop instead (recommended), or b)
  stop the issue by default.
- [ ] Q4. When does it ship? **a)** February, `2027.02`, after `agents`
  (recommended), or b) January, with Claude Code and Codex only.
