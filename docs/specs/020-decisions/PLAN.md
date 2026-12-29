---
spec: SPEC-020
status: ready
created: 2026-12-26
updated: 2026-12-27
---

# Implementation Plan: SPEC-020

## Specification

Link: [`./SPEC.md`](SPEC.md). Its status when this plan was written: `ready` as of
2026-12-26.

## Repository Analysis

| Inspected | What it showed |
|---|---|
| `scripts/sessions.py` `turn_on()`, `turn_off()`, `without_ours()` | Hooks go in `.claude/settings.local.json`, run by this Python's full path with no shell, and come out with everything else left as it was. `without_ours()` finds its hooks by the script's name, a constant there |
| `scripts/sessions.py` `record()` | Skips the loop's own agents through `SANVIO_LOOP`. A hook that exits 0 and prints nothing can't touch the session |
| `.githooks/pre-commit` | Looks for two shapes only, an AWS key and a private key. Not enough for SEC-001 |
| `scripts/extensions.py`, `extension.json` | An extension brings a command, scripts, tests and a guide with no change to the core |
| Claude Code's question box, as a hook sees it | The hook after it gets `tool_input.questions` (question, options, whether several can be picked) and `tool_response.answers`, by question. Several picks come as one string, with a label that has a comma in quotes. A recommended option's label ends in "(Recommended)" |

The last row is from hooks in use with Claude Code, not from its documentation. T001
checks it against a saved event before anything rests on it.

## Architecture Impact

None on the core. Everything is one script in the extension.

- **The hook changes settings with `sessions.py`'s own reading and writing.** It finds
  its own entry by its own script's name, so either extension's `off` leaves the
  other's hooks in place.
- **The lookup is a pure function**: past choices and a question in, a scored list out.
  `like` and `score` both use it, so what's measured is what's used.
- **Other models run as the loop's agents do**: a command from `loop.json`, split as the
  core splits it, with the prompt on stdin. Bedrock is built in because its command line
  takes a file and not a prompt.
- **A line says who wrote it**, `box` or `agent`, since only the first came from the
  person's own click.

## Files Expected to Change

| File | Change |
|---|---|
| `extensions/known.json`, `README.md`, `CHANGELOG.md` | `decisions`, once it's merged in the extensions repo |

## New Files Expected

All in the extensions repo:

| File | Purpose |
|---|---|
| `extensions/decisions/extension.json` | Its files, the `decisions` command and its rows |
| `extensions/decisions/scripts/decisions.py` | The hook, the record, the lookup and the commands |
| `extensions/decisions/tests/test_decisions.py`, `docs/decisions.md` | Tests, and the guide with the lines for `AGENTS.md` |

## Data Model Changes

`.loop/decisions.jsonl`, a line for each answer:

```json
{"v": 1, "id": 12, "at": "2027-03-02T10:15:00Z", "project": "shop", "by": "box",
 "question": "...", "options": ["...", "..."], "recommended": "...", "chosen": ["..."], "said": null}
```

`said` holds the person's own words, an answer they typed or a note they added. The
file's first line holds the last `id` given out, so one is never used again after a
delete. Each write replaces the whole file under a lock, so two sessions can't lose
each other's lines. A reader skips a version it doesn't know and says how many.

## Security Impact

- SEC-001: a list of shapes in the script: cloud and code host keys, tokens in a URL or
  a header, private keys, and `password=` with its value. It can't know every shape, and
  the guide says so.
- SEC-002: the file is made readable by its owner only, and opened so that a link is
  refused. On Windows it relies on the folder's own permissions.
- SEC-003, SEC-004: `like` prints each past choice as one JSON line under a sentence
  saying it's a record and gives no permission.

## Test Strategy

Test first. The hook is given saved events: one pick, several, a comma in a label,
typed words, a cancelled question and one that's malformed. The lookup is tested on a
made-up record where the right matches are known. `on` and `off` are tested beside
`sessions`' hooks, in both orders. Each check is proved by breaking the code it covers.
The suite runs on Linux, macOS and Windows, on Python 3.9 and 3.13.

## Rollout Plan

1. The record: the hook, `on`, `off`, `add`, the list and `delete`.
2. The lookup and `score`.
3. The guide, then one live session. Ships as `2027.03`.

## Rollback Plan

`./factory decisions off`, then `./factory remove decisions`. The record stays until
the person runs `./factory decisions delete --all` or deletes the file.

## Risks

| Risk | Handling |
|---|---|
| The person nearly always takes the recommendation, so the lookup adds little | `score` shows that beside the plain rule. The extension is optional |
| A session at the factory's root works on a project, so its choices go under the factory | `like` and `add` take `--project`, and the guide tells the agent to give it. The hook can't know, so T001 looks at what the event holds |
| A question about a customer's project reaches a provider they haven't agreed to | A model is cleared by project, and only for the factory itself unless someone says more |
| Asking models for every small question costs money | Nothing is asked until a person chooses a model, and the guide's lines leave it to recommendations |
| Two people use one clone | The record is one person's. The guide says so |
| Shared words miss a question asked another way | Measured by `score`. A model is the next step if that's what falls short |
| An agent records something the person didn't say | It's marked as the agent's, listed, and can be deleted |
| Claude Code changes what the hook is given | A line that can't be read is skipped and said once, and the answer is never held up |
