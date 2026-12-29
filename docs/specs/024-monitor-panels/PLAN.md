---
spec: SPEC-024
status: ready
created: 2026-12-27
updated: 2026-12-27
---

# Implementation Plan: SPEC-024

## Specification

Link: [`./SPEC.md`](SPEC.md). Its status when this plan was written: `ready` as of
2026-12-27.

## Repository Analysis

Read from `monitor` as drafted in the extensions repo, up to its Trends branch
(`monitor-trends`, at `d14733f`), and from this repo's `staging`. Read them again before
the first task: neither is merged.

| Inspected | What it showed |
|---|---|
| `monitor.py` `main()` | Takes one word, `record`, for the hooks. `panels` and its own words are handed on before the arguments are read, so `monitor`'s own don't change |
| `Handler.do_GET()` | A fixed list of paths, each behind `allowed()`. `/api/panels` joins it. `vr`'s handler passes any path that isn't its own to this one, so the room gets the same answer with no code of its own |
| `Monitor.signature()`, `build()` | How a changed `loop.json` is noticed while the server runs. Panels are noticed the same way |
| `read_plain()` | Reads a file under a loop's folder and never through a link. The yes is read with it |
| `monitor.html` `VIEWS` | Each view is one entry: a name, its own controls, and what it asks for when opened. *Panels* is a third entry |
| `hooks.py` `own_group()`, `end_group()` | Start a command in a group of its own, and end the group. On macOS a child left by a script that had already ended was ended too, tried on 2026-12-27. On Windows `taskkill /T` starts from the script, so it can't find a child once the script is gone. See *Risks* |
| `hooks.py` `finish()` | Reads everything a command prints before it answers, so it can't hold a run to 64,000 bytes. Panels need a reader of their own |
| `loop.py` `split_command()` | Splits a command line as `loop.json` has it, on Windows too |
| `loop.py` `load_config()` | Lays `loop.json` over the defaults and passes over what it doesn't know, so `monitor.panels` needs no change in the core |
| `scripts/extension_hooks.py` (#99, a draft) | How a yes is asked for: shown first, no terminal and no `--yes` changes nothing and exits 2. `{python}` comes from here too |
| The trial's runner | 94 lines. Its checks of what a script prints, and its 16 test scripts, carry over. It had no yes, and ended only the scripts it had to |

## Architecture Impact

None in the core. `monitor` gets a second module, `monitor_panels.py`, since
`monitor.py` is already over 1,200 lines. It holds four things, each usable alone:

- **`read_settings(config)`**: the panels in `loop.json` and what's wrong with any of
  them. **`checked(text)`**: what a script printed as a sound panel, or why not. Both
  pure.
- **`run_once(command, folder)`**: one run, ended at 10 seconds or 64,000 bytes. Its group
  is ended after every run, a good one included, so nothing a script started stays.
- **The yes**: `.loop/panels.json`, one entry a panel, with the command and the SHA-256
  of each file the command names inside the factory. `agreed(panel)` compares them
  just before each run. A file is named when a word of the command is the path of a plain
  file in the factory's folder, and not a link.
- **`Panels`**: a thread for each panel that's on, the last answer of each, and the time
  someone last asked. `monitor`'s server owns one, and `/api/panels` only reads it.

A panel that's named in `loop.json` and not on here is in the answer too, with
*Waiting for your yes* and the command to type. That's how a teammate finds out about it.

## Files Expected to Change

| File | Change |
|---|---|
| `extensions/monitor/scripts/monitor.py` | `panels` in `main()`, `/api/panels`, and starting and stopping `Panels` with the server |
| `extensions/monitor/scripts/monitor.html` | The *Panels* view |
| `extensions/monitor/extension.json` | The new files, the skill, their rows |
| `extensions/monitor/docs/monitor.md`, `CHANGELOG.md` | The guide's part and the entry |
| `extensions/vr/scripts/vr.html`, `extensions/vr/docs/vr.md` | The panels in the room |
| `README.md` (this repo) | A line in *Extensions* |

## New Files Expected

All in the extensions repo.

| File | Purpose |
|---|---|
| `extensions/monitor/scripts/monitor_panels.py` | The above |
| `extensions/monitor/tests/test_monitor_panels.py` | Its tests |
| `extensions/monitor/skills/monitor-panel/SKILL.md` | How a coding agent makes a panel, and where it stops |

The two example scripts are in the guide as text. Nothing is placed in a factory's
`panels/` folder, which is the team's.

## Data Model Changes

`.loop/panels.json`, on one machine, ignored by git. If it's missing or can't be read, no
panel is on.

## Security Impact

- SEC-001: `checked()` takes out control and direction characters. The page writes with
  `textContent`, the room with `fillText`. A test reads both for any other way in.
- SEC-002: a run's error output is dropped, except by `panels try`, which leaves it on the
  person's own terminal. A test has a script print a made-up password to its error output
  and looks for it in every reply.
- SEC-003: no path takes a panel's name or a command. `/api/panels` has no parameters.
- SEC-004: the yes is checked just before each run, not only when the server starts.
- SEC-005: the command is a list, with no shell and `DEVNULL` as its input.

## Test Strategy

Test first. The settings and `checked()` need no process. `run_once()` is tested with
small Python scripts that hang, start a child that hangs, leave a child behind, print
without end, fail and print each wrong answer. Each test then looks for the process by
number. The yes is tested with a stand-in terminal, as SPEC-012's is. The clock is tested
with the time limits made short. The page is tested as served text, as `monitor`'s is.
Each check is proved by breaking the code it covers. Linux, macOS and Windows, Python 3.9
and 3.13.

What no test here can see is whether a panel reads well on the page and in a headset, and
whether someone who doesn't write code can get one made. A person checks those.

## How the factory builds it

A factory loop takes T001 to T007, one issue each, in order, labelled by Pat after
reading each one. T003, the yes, comes before T004, which is the first to run a panel by
itself, so at no point does `staging` run one that nobody agreed to.

The issues are filed once `monitor`'s Trends is on `staging`, since the page's part adds
to its views. T007 also waits for SPEC-022's T012, and nothing else here waits for it.

## Rollout Plan

1. `monitor`'s board, buttons, history and Trends merge, after the January 19 cut.
2. T001 to T006 through the loop, then T007 once the room is there.
3. Review, then the checks a person does.
4. Ships as `2027.03`, beside Trends and `vr`. If `vr` is late, T007 and the headset
   half of T010 move to `vr`'s release, and the rest ships.

## Rollback Plan

Taking the panels out of `loop.json` ends them. An earlier `monitor` passes over the
setting and never reads `.loop/panels.json`.

## Risks

| Risk | What's done about it |
|---|---|
| On Windows, a child left by a script that has ended may not be found | T002 proves it on Windows first. If `taskkill` can't, the run goes in a Windows job object through `ctypes`, which ends everything in it when it's closed |
| A yes covers the files a command names, not what they load | `on` says so, and the guide says to keep a panel in one file |
| People stop reading before they say yes | `on` shows the script's path, its length and its last commit, and asks for one panel at a time |
| A script that's slow for good reason, such as a large query | The guide has it save its answer to a file on a schedule, and the panel print the file |
| March also has Trends and `vr` | The page's part doesn't wait for `vr` |
