---
spec: SPEC-022
status: ready
created: 2026-12-27
updated: 2026-12-27
---

# Implementation Plan: SPEC-022

## Specification

Link: [`./SPEC.md`](SPEC.md). Its status when this plan was written: `ready` as of
2026-12-27.

## Repository Analysis

Read from `monitor` as drafted in the extensions repo's #45, which this builds on.

| Inspected | What it showed |
|---|---|
| `monitor.py` `Monitor.state()` | Returns `{"repos": [...], "cards": [...]}`. Each card already has its column, tag, reason, facts in words and pull request link. The room needs nothing more |
| `place()`, `to_place()`, `card()` | Every issue gets exactly one column, from here alone. `vr` reuses them through `state()` and never reads `status.json` itself (FS-001) |
| `Handler.local()` | Already accepts `127.0.0.1:<port>` and `localhost:<port>` as `Host`. The headset's request passes with no change to `monitor` |
| `Handler.allowed()` | The key comes in an `X-Monitor-Key` header, from the address's `#`, which a browser never sends |
| `Handler.do_GET()` | The page at `/` gets a nonce and a content security policy with `script-src 'nonce-…'`. Three API paths need the key. There is no POST |
| `Server.__init__()` | Binds `127.0.0.1` and passes `Handler` in directly, so `vr` subclasses both rather than asking `monitor` for a hook |
| `too_old()` | Refuses a core without `loop.running` and `Tracker.item`. `vr` asks the same, then whether `monitor` is there |
| `extension.json` | `commands`, `files` and `rows`. `vr` adds `requires: ["monitor"]` |

## Architecture Impact

None in the core. `vr.py` sits beside `monitor.py` in the factory's `scripts/`, imports
it, and subclasses its `Handler` and `Server`. It adds:

- **`layout(state)`**: a pure function from `monitor`'s state to where each column and
  card stands on a curved wall, in metres and degrees. Same state, same answer. A
  card keeps its order within a column as long as its number does, so cards don't
  shuffle when one moves.
- **Three paths**: `/vr`, the room's page; `/vr/three.module.min.js`, the copied
  library; and `/api/layout`, the state with each card's place, behind the key.
- **`--quest`**: the `adb` steps, each with a stand-in in the tests.

If `monitor`'s handler changes shape, `vr`'s tests fail in the same CI run, since
`tests/in_skeleton.py` tests every extension together.

## Files Expected to Change

| File | Change |
|---|---|
| `extensions/known.json`, `README.md` (this repo) | A row for `vr` |
| `CHANGELOG.md` (extensions repo) | The new extension |

## New Files Expected

All in the extensions repo.

| File | Purpose |
|---|---|
| `extensions/vr/extension.json` | `requires: ["monitor"]`, the `vr` command, its files and rows, the three.js version and SHA-256, and the setup steps |
| `extensions/vr/scripts/vr.py` | `layout()`, the server's extra paths, the hash check at start, and `--quest` |
| `extensions/vr/scripts/vr.html` | The room |
| `extensions/vr/scripts/vr/three.module.min.js` | three.js, copied by hand from a pinned release |
| `extensions/vr/scripts/vr/LICENSE-three.txt` | three.js's MIT licence |
| `extensions/vr/tests/test_vr.py` | The tests |
| `extensions/vr/docs/vr.md` | The guide: developer mode on the Quest, `adb`, what the room shows, what it never does |

## Data Model Changes

None. The room reads `monitor`'s state and keeps nothing.

## Security Impact

- SEC-001: `vr` binds through `monitor`'s `Server`, so `127.0.0.1` and the `Host`
  check come with it. A test asks with a `Host` of the machine's own network
  address and expects a refusal.
- SEC-002: the page has no `innerHTML`, `insertAdjacentHTML`, `outerHTML` or
  `document.write`, which a test checks in the served text. Every word is drawn on a
  canvas with `fillText`. Links are drawn as text and never followed.
- SEC-003: the page's policy is `monitor`'s plus `'self'` in `script-src`, because a
  module's imports don't carry the nonce. The server answers only its fixed paths,
  so `'self'` reaches the page and the copied library and nothing else. At start,
  `vr.py` hashes the library and refuses to serve on a mismatch.
- SEC-004: `--quest` passes `adb` one fixed port, its own. The address goes to
  `adb shell` in single quotes, since the headset's shell would read the `#` before
  the key as the start of a comment. The key is in `adb`'s arguments for a moment,
  visible to other accounts on this machine, the same exposure as a browser's
  command line. The guide says so.

## Test Strategy

Test first. `layout()` is tested with no server, from `monitor`'s own saved states.
The server is tested over HTTP on a free port, as `monitor` is. `--quest` is tested
with a stand-in `adb` on `PATH` that records its arguments and can say "no device",
"one" or "two". The page is tested as served text: no address but its own, no HTML
writes, the nonce on every script. Each check is proved by breaking the code it
covers. Linux, macOS and Windows, Python 3.9 and 3.13.

What no test here can see: whether it draws, at what frame rate, and whether
it's comfortable. Those are AC-006 and AC-007, done by a person.

## How the factory builds it

A factory loop takes T002 to T007, one issue each, in order, labelled by Pat after
reading each one. Three steps aren't the loop's:

- **T001, copying three.js.** The builder can't run commands, and shouldn't type a
  library out. A person fetches the release from npm, checks it against npm's
  published integrity, and commits it with its hash.
- **T008 in this repo**, `known.json` and the README, after the extensions release.
- **T010 and T011**, in a browser and in a headset.

The loop's issues are filed once `monitor` (this repo's #146, the extensions repo's
#45) is on `staging`, since the loop builds from `staging`.

## Rollout Plan

1. After the January 19 cut, `monitor` merges.
2. T001 by hand, then T002 to T007 through the loop.
3. Review, the desktop check and the headset check.
4. Ships as `2027.03`, beside `monitor`'s Trends.
