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
| `monitor.py` `Monitor.state()` | Returns `{"repos": [...], "cards": [...]}`. Each card already has its column, tag, reason, facts in words and pull request link. The wall needs nothing more. A card's details come from `monitor`'s own `/api/files` and `/api/issue`, which `vr`'s server keeps |
| `place()`, `to_place()`, `card()` | Every issue gets exactly one column, from here alone. `vr` reuses them through `state()` and never reads `status.json` itself (FS-001) |
| `Handler.local()` | Already accepts `127.0.0.1:<port>` and `localhost:<port>` as `Host`. The headset's request passes with no change to `monitor` |
| `Handler.allowed()` | The key comes in an `X-Monitor-Key` header, from the address's `#`, which a browser never sends |
| `Handler.do_GET()` | The page at `/` gets a nonce and a content security policy with `script-src 'nonce-…'`. Three API paths need the key. There is no POST |
| `Server.__init__()` | Binds `127.0.0.1` and passes `Handler` in directly, so `vr` subclasses both rather than asking `monitor` for a hook, and sets `RequestHandlerClass` after `super().__init__()` |
| `Handler.reply()` | Encodes text or JSON, not bytes. Both three.js files are UTF-8, so they're served as text, with `text/javascript` given as the kind: the default is JSON, which a browser won't run as a module |
| `address()`, `main()` | Give `monitor`'s page and make `monitor`'s own `Server`, so `vr` has its own of each. Its address is `http://localhost:<port>/vr#<key>` |
| `too_old()` | Refuses a core without `loop.running` and `Tracker.item`. `vr` asks the same, then whether `monitor` is there |
| `Repo.files()` | Gives `[{"title", "text"}]`: the plan, tests, review, changes and ticket that exist. A title ends in *, from an earlier run* when the file is older than this run |
| `loop.py`, where it tests | `test-output.txt` is written once, when the tests end. *Right now* can't show them as they run |
| `monitor.html` | Keeps its key in the tab's `sessionStorage` as `monitor-key`, and takes it out of the address. `vr`'s page is on the same server, so with the same name each finds the other's key, *Back* included |
| The drafted buttons, extensions #46 | Come with `do_POST()` on `monitor`'s handler, which `vr`'s handler would inherit. The page shows an `{"error": ...}` answer in words |
| `extension.json` | `commands`, `files` and `rows`. `vr` adds `requires: ["monitor"]`. The file itself isn't copied into a factory |
| `scripts/extensions.py` `MAX_BYTES` | `./factory add` refuses a file over 1 MB |
| `tests/in_skeleton.py` | Copies in only the extensions it's given, so `vr`'s tests need `monitor` named too. An `extension.json` with no tests fails |
| three.js on npm | Its build is two files, `three.module.min.js` importing `./three.core.min.js`. From 0.186.0 the minified pair is gone, and the full `three.core.js` is over 1 MB, so `./factory add` would refuse it. **0.185.1 is the last release that fits** |

A throwaway room on `monitor`'s drafted server, with 100 made-up cards, was opened
in desktop Chrome and in an emulated Quest 3 (`iwer`). It drew, entered the headset
view, and picked a card with the mouse and with a controller, all under `monitor`'s
content security policy as it is. It took about 140 draw calls a frame for both eyes. An
emulator says nothing about frame rate or comfort, which stay with AC-006.

The same room then opened in a real Quest 2 over USB, with `adb reverse` and
`am start` as this plan has them, and kept asking for the board. Pat sat in it and said
it felt good, so the layout stands. Its frame rate wasn't measured.

A later version added *Right now*, a card's parts as tabs, and the button to `monitor`'s
page. A controller worked all three in the emulator, and the button worked from inside
the room on the Quest 2. Nobody has said yet how the small test text reads there.
Its tests filled in line by line, which was made up: the loop can't do that.

## Architecture Impact

None in the core. `vr.py` sits beside `monitor.py` in the factory's `scripts/`, imports
it, and subclasses its `Handler` and `Server`. It adds:

- **`layout(state)`**: a pure function from `monitor`'s state to where each column and
  card stands on a curved wall, in metres and degrees. Same state, same answer. A
  card keeps its order within a column as long as its number does, except *Needs you*,
  which is in order of wait, longest first, then by number. So cards don't
  shuffle when one moves. The wall is 2.6 m away. Column `i` of `monitor.COLUMNS` is at
  `(i - 4) * 21 + 8` degrees, which puts *Needs you* at 8. Heights are to a card's
  middle: full card `n` at `2.1 - 0.27 * n`, and tile row `r` at `0.82 - 0.095 * r`,
  five tiles a row, 3.8 degrees apart. That's five full cards and eight rows, from
  0.11 m to 2.23 m. A column that doesn't show everything gives its last tile's place too.
  A card is told apart by its repo and number together, since two repos can each have a #7.
- **Four more paths**: `/vr`, the room's page; `/vr/three.module.min.js` and
  `/vr/three.core.min.js`, the copied library; and `/api/layout`, the state with
  each card's place, behind the key.
- **A refusal for every write**: `vr`'s handler answers POST, PUT, PATCH and DELETE
  itself, with 403 and `{"error": "This copy only looks. Run ./factory monitor for
  that."}`, and never calls `monitor`'s. It reads a small body first, as `monitor` does,
  so the answer isn't lost on Windows.
- **Watching the loop**: *Right now* takes the working card from `/api/layout` and asks
  `/api/files` for it every 5 seconds. It's 1.15 by 1.45 m, 2.35 m away, 57 degrees to
  the right with its middle at 1.5 m, which clears *Done* by about 4 degrees. The way to
  `monitor`'s page ends the headset view, waits for it to end, then opens `/`.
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
| `extensions/vr/extension.json` | `requires: ["monitor"]`, the `vr` command, its files and rows, and the setup steps |
| `extensions/vr/scripts/vr.py` | `layout()`, the server's extra paths, the three.js version and hashes, the check of them at start, and `--quest` |
| `extensions/vr/scripts/vr.html` | The room |
| `extensions/vr/scripts/vr/three.module.min.js`, `three.core.min.js` | three.js 0.185.1, copied by hand |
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
- SEC-003: the page's policy is `monitor`'s, unchanged. The page's one module script
  carries the nonce, and the browser passes it on to what that script imports, so
  `script-src` doesn't need `'self'`. At start, `vr.py` hashes both library files and
  refuses to serve on a mismatch. It reads `\r\n` as `\n` first, as `extensions.py`
  does, since the extensions repo has no `.gitattributes` and a Windows checkout can
  change line endings.
- SEC-004: `--quest` passes `adb` one fixed port, its own, and names the headset by its
  serial number each time. It looks at `adb reverse --list` first. If that port is there
  already, it isn't `vr`'s, so it's left alone and the headset step is skipped. Every
  `adb` call has a time limit, so one that hangs can't keep the page from being served.
  The address goes to `adb shell` in single quotes, since the headset's shell would read the `#` before
  the key as the start of a comment. The key is in `adb`'s arguments for a moment,
  visible to other accounts on this machine, the same exposure as a browser's
  command line. The guide says so.

## Test Strategy

Test first. `layout()` is tested with no server, from `monitor`'s own saved states.
The server is tested over HTTP on a free port, as `monitor` is. `--quest` is tested
with a stand-in `adb` on `PATH` that records its arguments and can say "no device",
"one" or "two". The page is tested as served text: no address but its own, no HTML
writes, the nonce on every script. The address check covers the page and not the
library, whose own text holds two addresses it never loads. Each check is proved by
breaking the code it covers. Linux, macOS and Windows, Python 3.9 and 3.13.

What no test here can see: whether it draws, at what frame rate, and whether
it's comfortable. Those are AC-006, AC-007 and AC-009, done by a person.

## How the factory builds it

A factory loop takes T013, then T002 to T007 with T012 between T005 and T006, one
issue each, labelled by Pat after reading each one. Three steps aren't the loop's:

- **T001, copying three.js.** The builder can't run commands, and shouldn't type a
  library out. A person fetches the release from npm, checks it against npm's
  published integrity, and commits it with the smallest `vr` that passes CI:
  `extension.json`, a `vr.py` that holds the hashes, and a test that checks them.
- **T008 in this repo**, `known.json` and the README, after the extensions release.
- **T010 and T011**, in a browser and in a headset.

The loop's issues are filed once `monitor` (this repo's #146, the extensions repo's
#45) is on `staging`, since the loop builds from `staging`.

## Rollout Plan

1. After the January 19 cut, `monitor` merges.
2. T001 by hand, then T013, T002 to T007 and T012 through the loop. T014 follows
   `monitor`'s Trends.
3. Review, the desktop check and the headset check.
4. Ships as `2027.03`, beside `monitor`'s Trends.
