---
spec: SPEC-018
status: ready
created: 2026-12-25
updated: 2026-12-25
---

# Implementation Plan: SPEC-018

## Specification

Link: [`./SPEC.md`](SPEC.md). Its status when this plan was written: `ready` as of
2026-12-25.

## Repository Analysis

| Inspected | What it showed |
|---|---|
| `scripts/loop.py` `agent()` | Every plan, build and review goes through it, so it's the one place to write a record. It knows the issue, and not the round or the step |
| `reply_and_cost()`, `with_json()` | Claude's JSON result is already asked for. The reply and dollars are kept, and `modelUsage`, its tokens by model, is dropped |
| `sh()` on a timeout | Returns an empty stdout, so whatever a timed-out agent printed is lost. Its tokens were still spent |
| `scripts/adapters/repo/` | How an extension already gives the loop code: a file it places, named by a `loop.json` setting |
| `tests/test_extensions.py` `CoreIsolation` | The loop never reads `factory.json` and opens no socket. Both must stay true |
| A Codex session file on a real machine | `session_meta` has the ID and folder, `turn_context` the model, `token_count` the running totals. `input_tokens` includes `cached_input_tokens` |
| Three Claude Code session files on a real machine | One reply is written over several lines, each with the same message ID and usage: 39% to 57% of lines were repeats. Adding up lines would badly overcount |
| The same folders | Subagents have files of their own, in `subagents/` under the session's folder. Leaving them out would undercount |

## Architecture Impact

The core gains a record and one seam. Prices and reports stay in the extension.

- **`scripts/usage_records.py`**, new in the core: turns an agent's output into
  records, appends them and prunes them. Standard library only.
- **The seam:** `"cost": "usage"` in `loop.json` loads `scripts/adapters/cost/usage.py`,
  which the extension places, and asks it one thing: `estimate(record)`, dollars or
  `None`. Without the setting, the loop's budget works as it does today.

## Files Expected to Change

| File | Change |
|---|---|
| `scripts/loop.py` | `agent()` writes the records; the budget asks the seam; `sh()` keeps what a timed-out agent printed |
| `scripts/adapters/__init__.py` | The `cost` kind |
| `scripts/check_setup.py` | WARN when a limit is set, an agent reports no dollars and `cost` isn't set |
| `README.md`, `scripts/README.md`, `CHANGELOG.md` | The record, the setting and the limit |
| `extensions/known.json` | `usage` |
| In the extensions repo, `extensions/agents/scripts/agents.py` | Its result line also carries tokens and model |

## New Files Expected

| File | Purpose |
|---|---|
| `scripts/usage_records.py`, `tests/test_usage_records.py` | The records, in the core |
| `extensions/usage/extension.json` | Files, the `usage` command and its rows |
| `extensions/usage/scripts/usage.py` | The reports and `sessions on` and `off` |
| `extensions/usage/scripts/adapters/cost/usage.py` | `estimate()` |
| `extensions/usage/scripts/usage_prices.json`, `usage_make_prices.py` | The price list, its date and its source, and what makes it |
| `extensions/usage/scripts/usage_sessions.py` | Reads a person's own session files |
| `extensions/usage/tests/`, `extensions/usage/docs/usage.md` | Tests and the guide |

## Data Model Changes

`.loop/usage.jsonl`, one JSON line for each session and model, `"v": 1`. A reader
skips a line with a version it doesn't know, and says how many.

## Security Impact

- SEC-001: a reader builds a new record from named number fields. It never copies
  an object it read.
- SEC-002: `CoreIsolation`'s no-socket test is extended to the extension.
- SEC-003: a Codex file is chosen by the session ID in its name and checked against
  the one inside. A person's own files are filtered by folder and start time.

## Test Strategy

Test first. Saved outputs are cut down by hand to number fields with invented
values, never copied from a real session. Each agent has a sound, a truncated, an
empty and an unknown-version case. Each check is proved by breaking the code it
covers.

## Rollout Plan

1. The record in the core. Useful alone, and nothing else changes.
2. The extension: prices and the loop's report.
3. The seam and the limit.
4. A person's own sessions.
5. The other agents, once SPEC-017 has merged.
6. The paid check on Pat's yes, then `2027.02`.

## Rollback Plan

Take `cost` out of `loop.json` and the limit works as before. Remove the extension
and the records stay, unread, until they're pruned.

## Risks

| Risk | Handling |
|---|---|
| Codex stops printing its session's ID on stderr, or a command wraps it or adds `--json`, which leaves the ID out | A record of nulls and one warning for the issue. A paid run confirms the ID before this ships |
| Codex keeps a helper agent's tokens in a file of its own | Checked in the paid run. Until then the guide says they may be missing |
| Claude's session file format changes | Marked unread and counted in the report, never guessed |
| Claude charges more for a cache kept an hour than for five minutes, and its result doesn't say which | On a real machine, main sessions used the hour for over 99.9% of what they wrote and subagents never did. A record that doesn't say is priced as an hour, a little high at worst. T010 reads the split from the session files |
| Prices go stale | The date is on every estimate, with a warning after 60 days |
| A long-context or batch rate makes an estimate wrong | The list holds standard rates, and the guide says what they leave out |
