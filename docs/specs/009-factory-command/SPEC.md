---
id: SPEC-009
status: in-progress
created: 2026-12-24
updated: 2026-12-24
owner: Pat
---

# SPEC-009: One command for the factory

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

`./factory`, one command at the root of the factory's repo, runs everything a
person runs today by naming a Python file. `python3 scripts/loop.py run`
becomes `./factory run`. It's a thin launcher: it finds Python, finds the
script and hands over. Extensions add commands of their own, so `./factory
voice` works once `voice` is on. The scripts stay where they are and keep
working.

## Problem

A person using the factory has to know which file does what, and types its path:
`python3 scripts/extensions.py add voice`, then `python3 scripts/voice.py`. The
names don't match what they're doing (`check_setup.py`, `replies.py` for the
`review-replies` extension), nothing lists what's available, and `scripts/` also
holds files no person should run (`hooks.py`, `logs.py`). On Windows, `python3`
is often the wrong name for Python. Each extension adds another path to learn.

## Goals

1. A person runs everything in the guides by typing `./factory` and a word.
2. `./factory` alone shows what they can run, extensions included.
3. An extension brings its own command, with no edit to the core.
4. Nothing that runs a script by its path today has to change.

## Non-Goals

- A package to install from PyPI, npm or Homebrew. The scripts live in each
  factory's repo at the version its owner last merged. A command installed
  apart from them could be newer or older than they are; one that lives in the
  repo always matches. A small installed command that finds the nearest factory
  and hands over to its `./factory` could follow.
- New behaviour, apart from `new` and `try` (added by Pat, 2026-12-24). Every
  other command does what its script does today. A `status`
  command, shell completion and a `--version` are separate work.
- Taking away the `scripts/*.py` paths, or warning people who use them.
- Sanvio Factory, the full product. Its `bin/factory` runs a skill without
  opening a session. It should take this command later, in a spec of its own,
  with `./factory skill <name>` reaching what `bin/factory` does now, so the
  word means the same in both. This spec only keeps `skill` free for that.

## Design

### The commands

| Command | Runs today's |
|---|---|
| `./factory` | nothing: it lists the commands |
| `./factory run [--once] [--issue N] [--dry-run]` | `scripts/loop.py run` |
| `./factory stop` | `scripts/loop.py stop` |
| `./factory check` | `scripts/check_setup.py` |
| `./factory add <extension>` | `scripts/extensions.py add` |
| `./factory update <extension>` | `scripts/extensions.py update` |
| `./factory remove <extension>` | `scripts/extensions.py remove` |
| `./factory list` | `scripts/extensions.py list` |
| `./factory sessions on`, `off`, `show` | `scripts/sessions.py` |
| `./factory new <name>` | nothing: it's new, and makes an extension's starter files |
| `./factory try <name> [command]` | nothing: it's new, and runs an extension before it's pushed |

Each extension names its own:

| Extension | Command | Runs |
|---|---|---|
| `discovery` | `./factory discovery start acme` | `scripts/discovery.py` |
| `pqc` | `./factory pqc scan projects/app` | `scripts/pqc.py` |
| `projects` | `./factory projects run app` | `scripts/projects.py` |
| `review-replies` | `./factory replies show 34` | `scripts/replies.py` |
| `voice` | `./factory voice` | `scripts/voice.py` |
| `azure-devops` | none: a person runs nothing | |

`workflows` comes from Sanvio Factory's repo and names a command when that repo
adds one. `export.py`, `gateway.py`, `hooks.py` and `logs.py` get no command:
a setting, a skill or another script runs them, not a person.

### The files

```
your-factory/
├── factory              starts scripts/cli.py, on macOS, Linux and Git Bash
├── factory.cmd          the same, for PowerShell and Command Prompt
├── factory.json         names each extension's commands, beside its files
└── scripts/
    ├── cli.py           the launcher: finds the command and runs its script
    └── loop.py, ...     unchanged paths
```

### How an extension names a command

In `extension.json`:

```json
"commands": {
  "voice": {"script": "scripts/voice.py", "help": "Talk to the factory"}
}
```

`add` and `update` copy it into the extension's entry in `factory.json`, in the
pull request a person reviews. `remove` takes it out with the rest of the entry.
A factory from before this spec ignores the field.

### What a trial showed

A throwaway launcher ran on 2026-12-24 on macOS and on a GitHub Windows runner:

- `./factory` works in PowerShell 7, Windows PowerShell 5 and Git Bash.
  Command Prompt takes `factory` or `.\factory`, not `./factory`, and passed every
  character below unchanged.
- The exit code, spaces in an argument, standard input and the current folder
  reached the script. So did Ctrl-C, tried on macOS only.
- It added about 25 milliseconds on macOS.
- **`factory.cmd` can't pass everything PowerShell gives it.** Windows reads the
  line again on the way into any `.cmd` file, and the file can't stop it:

  | Typed in PowerShell | What the script got |
  |---|---|
  | `'a b & c'`, `'100%'`, `'a)b'` | the same text |
  | `'https://x.example/r?a=1&b=2'` | the text up to `&`; Windows then ran `b=2` as a command |
  | `'a\|b'` | nothing: Windows tried to run `b` |
  | `'a^b'` | `ab` |
  | `'%PATH%'` | the variable's value |
  | `'say "hi" now'` | `say hi now` |

  So a pasted link holding `&` goes wrong unless the argument also has a space
  in it. SEC-002 and SEC-003 follow from this. A `factory.ps1` would avoid it,
  but Windows blocks scripts by default on a personal machine, so the command
  would fail for the people it's meant to help.
- A plain launcher failed when reached through a symlink, and argparse went on
  printing `usage: loop.py`. REQ-004 and REQ-006 cover both.

## Affected Areas

```
Affected:
- this repo: factory, factory.cmd, scripts/cli.py (new); scripts/extensions.py
  (reads, checks and records commands); extensions/known.json;
  scripts/check_setup.py; .gitattributes; the README, AGENTS.md, skills and the
  messages scripts print; ci.yml
- SanvioLabs/sanvio-factory-extensions: five extension.json files, their guides
  and messages, tests/in_skeleton.py
- docs.sanviolabs.com: pages come from the two repos' guides, so they follow
```

About 55 lines here and 80 in the extensions repo name a script a person runs.

## User Stories

| ID | Story |
|---|---|
| US-001 | As a factory owner, I want one command for everything, so that I don't have to know which file does what. |
| US-002 | As someone new to a factory, I want to see what I can run, so that I don't have to read the README first. |
| US-003 | As an extension's author, I want to name its command in `extension.json`, so that it works as soon as the extension is on. |
| US-004 | As someone with hooks, schedules or permission rules that name `scripts/*.py`, I want them to keep working, so that an update breaks nothing. |

## Requirements

### Running a command

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Event-Driven | When `./factory <command> [arguments]` is run, the launcher shall run the command's script with the same arguments, current folder, environment, standard input and output, and exit with its exit code. Through `factory.cmd`, the characters *What a trial showed* lists are the one exception. |
| REQ-002 | Ubiquitous | The core commands shall be `run`, `stop`, `check`, `add`, `update`, `remove`, `list`, `sessions`, `new` and `try`, as the table in *Design* maps them. |
| REQ-003 | Event-Driven | When Ctrl-C is pressed, the script shall get it as it does when run by its path, and the launcher shall add no traceback of its own. |
| REQ-004 | Ubiquitous | `factory` shall work from any folder, by its full path, through an alias or through a symlink. |
| REQ-005 | Ubiquitous | `factory` and `factory.cmd` shall use the first Python on the machine that is 3.9 or newer, trying `python3`, `python` and, on Windows, `py -3`. If there is none, they shall say so in one line and exit 2. |
| REQ-006 | Ubiquitous | Help and usage text shall name the command as typed (`usage: factory voice`), and shall name the script when the script is run by its path. |
| REQ-007 | Event-Driven | When `check` is given `--help`, it shall print its usage and check nothing. |

### Finding out what there is

| ID | Pattern | Requirement |
|---|---|---|
| REQ-008 | Event-Driven | When `./factory`, `./factory help` or `./factory --help` is run, it shall list the core commands, then those of each extension that's on, with one line on each, then the names of known extensions that aren't on, and exit 0. It shall make no network call. |
| REQ-009 | Unwanted | If the command belongs to an extension in `extensions/known.json` that isn't on, then the launcher shall name the extension and print the `./factory add` line that turns it on. |
| REQ-010 | Unwanted | If the extension is on but was added before it named a command, then the launcher shall print the `./factory update` line that brings it. `update` shall record the commands even when the pin and files haven't changed. |
| REQ-020 | Unwanted | If the folder `factory.json` records for an extension is no longer in its source, and `extensions/known.json` names that extension in the same repo, then `update` shall use the folder `known.json` gives and say so in the pull request. Today it refuses, and a person has to edit `factory.json` first, as anyone who added `projects` or `azure-devops` before 2026-12-24 does. |
| REQ-011 | Unwanted | If nothing has that name, then the launcher shall say so, offer the closest command if one is close, and exit 2. |

### Commands from extensions

| ID | Pattern | Requirement |
|---|---|---|
| REQ-012 | Optional | Where `extension.json` has `commands`, each shall map a name to a `script` and a one-line `help`, and `add` and `update` shall record them in the extension's `factory.json` entry and list them in the pull request. |
| REQ-013 | Unwanted | If a command's name isn't lowercase letters, digits and dashes, is a core command, is reserved (`help`, `skill`, `status`, `version`), or belongs to another extension that's on, or if its script isn't a `.py` file under `scripts/` that the same extension places, then `add` and `update` shall refuse and change nothing. |
| REQ-014 | Ubiquitous | `extensions/known.json` shall list each extension's command names, so REQ-009 works offline, and they shall not be recorded as part of an extension's source. |
| REQ-015 | Event-Driven | When `check_setup.py` runs, it shall report as FAIL a command in `factory.json` that breaks REQ-013. |

### Making an extension

Added by Pat, 2026-12-24, once `./factory` was built: `add` takes only a pushed
`https` repo, so every change to a new extension meant a push and a merge.

| ID | Pattern | Requirement |
|---|---|---|
| REQ-021 | Event-Driven | When `new <name>` is run, it shall make an `extension.json`, a script and a test that `try` passes as they are, in `projects/my-extensions/<name>`, making `projects/my-extensions` a git repo if it isn't one. Given a folder, it shall make them there. |
| REQ-022 | Unwanted | If the name can't be a command, the folder holds anything, or it would be in the factory's own repo, then `new` shall refuse and change nothing. |
| REQ-023 | Event-Driven | When `try <name>` is run, it shall refuse whatever `add` would refuse, run the extension's tests in a copy of the factory that holds it, and print the `./factory add` line to use once it's pushed. |
| REQ-024 | Event-Driven | When `try <name> <command> [arguments]` is run, it shall run that command in such a copy, with the current folder, standard input, output and exit code REQ-001 gives. |
| REQ-025 | Ubiquitous | `try` shall change nothing in the factory, and leave no copy behind, on an error and on Ctrl-C too. The copy shall hold no git history, `.loop/` or `projects/`, so a command that starts the loop can't start a second one on the factory's repo. |

### Keeping what works today

| ID | Pattern | Requirement |
|---|---|---|
| REQ-016 | Ubiquitous | Every `scripts/*.py` a person or machine runs today shall keep its path, arguments, output and exit codes, apart from the wording in REQ-017 and the usage line REQ-007 adds. |
| REQ-017 | Ubiquitous | The guides, the setup steps and the messages a person reads shall name `./factory`. The README shall say once that Command Prompt takes `factory`. |
| REQ-018 | Ubiquitous | Commands a machine runs shall go on naming the script: hooks in `loop.json`, the container, CI, and the steps a skill has the agent run itself. Permission rules people have already set name those paths. |
| REQ-019 | State-Driven | While an extension is in a factory with no `factory` file, its messages shall name `python3 scripts/<script>.py` instead, and its guide shall say once that an older factory uses that form. A step in `setup`, which `add` copies as it stands into the pull request and the changelog, shall give both forms. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001, REQ-002 | For each core command, the launcher and the script get the same arguments and give the same output and exit code, including arguments with spaces, quotes, `%` and an empty one | unit tests |
| AC-002 | REQ-001, REQ-005 | `./factory` runs in PowerShell 7, Windows PowerShell 5 and Git Bash, and `factory` in Command Prompt, each passing a spaced argument, `%`, `)`, standard input and an exit code of 7. A test pins each limit the trial found, so a change in one is noticed | CI on `windows-latest` |
| AC-003 | REQ-003 | An interrupt sent to `./factory voice` ends it as it ends `scripts/voice.py`, with no traceback | unit test on Linux and macOS; by hand on Windows |
| AC-004 | REQ-004 | It runs from another folder and through a symlink | unit test on Linux and macOS |
| AC-005 | REQ-005 | With only a stand-in Python 3.8 on `PATH`, one line and exit 2 | unit test |
| AC-006 | REQ-006, REQ-007 | Each command's `--help` names the command, each script's names the script, and `check --help` checks nothing | unit tests |
| AC-007 | REQ-008 to REQ-011 | The list with no extension on and with one on; an extension that's off; one on without a command; a misspelt name; no name at all | unit tests |
| AC-014 | REQ-010, REQ-020 | An extension added by 2026.12's `extensions.py` gains its command through `update` at the same pin, and one recorded under its old folder does so with no edit by hand | unit tests |
| AC-008 | REQ-012, REQ-013, REQ-015 | Each refusal, with nothing changed; the command appears after `add` and is gone after `remove`, with `factory.json` back byte for byte | unit tests |
| AC-009 | REQ-014 | Every known extension's command names match its `extension.json` | the extensions repo's CI, against the skeleton it pins |
| AC-010 | REQ-016 | The tests from before this change pass, edited only where they check wording | CI, and reading the diff |
| AC-011 | REQ-017, REQ-018 | No guide or printed message tells a person to run a `scripts/*.py` that has a command | a test over both repos' text, apart from three named exceptions: the machine uses in REQ-018, the older form in REQ-019 and the Windows form in SEC-003 |
| AC-012 | REQ-019 | Each extension's tests pass in the last released skeleton, 2026.12, and in the one with the launcher | the extensions repo's CI |
| AC-013 | Goals 1 to 3 | In a sandbox: `./factory add voice`, merge, `./factory voice`, `./factory run --once`, `./factory remove voice` | live, on macOS and Windows |
| AC-015 | REQ-021 to REQ-025 | A new extension passes `try` untouched; each refusal changes nothing; a command run by `try` gets its arguments and gives its exit code; the factory's files are the same after, and no copy is left | unit tests |
| AC-016 | REQ-023 | `try` passes on each extension in the extensions repo | by hand, 2026-12-24 |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Moving a script's logic into the launcher | REQ-016 |
| FS-002 | A list of extension commands written into `cli.py` | Goal 3 |
| FS-003 | Running any file in `scripts/` whose name matches the word typed | REQ-013, SEC-001 |
| FS-004 | Building a shell command line from the arguments | REQ-001, SEC-002 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | The launcher runs only the core scripts and those `factory.json` names, and checks REQ-013's rules on the script again before running it, so a `factory.json` edited by hand can't point it outside `scripts/` or at another extension's file. |
| SEC-002 | No code of ours starts `factory.cmd` with text someone else wrote, such as an issue's title. It runs the Python script directly, as a list of arguments, because Windows can run part of a `.cmd` file's arguments as a command. |
| SEC-003 | The README and the `voice` and `discovery` guides, whose commands take free text, say that in PowerShell, a link or text holding `&`, `\|`, `^`, `%` or a double quote should go to the Python script instead, and show it: `py -3 scripts\voice.py --ask '...'`. |
| SEC-004 | `factory`, `factory.cmd` and `scripts/cli.py` are core files, which no extension may write. |

## Privacy and Compliance Requirements

None identified for this spec. The launcher records and sends nothing.

## Infrastructure Requirements

None identified for this spec.

## Observability Requirements

None identified for this spec. Each script logs as it does today.

## Database Requirements

None identified for this spec.

## Evaluation Requirements

None identified for this spec. No model is called.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | Standard library only, Python 3.9+, on Linux, macOS and Windows. |
| NFR-002 | The launcher adds less than 100 milliseconds to a command on the CI machines, taken as the middle of 10 runs. |
| NFR-003 | `factory` is committed as executable. `factory` keeps LF line endings, and `factory.cmd` CRLF. |

## Dependencies

- SPEC-003, whose `update` changes (REQ-010, REQ-020) and whose `extension.json`, `factory.json` and `known.json` gain a field.
- The extensions repo's release merges before this repo's, because `known.json`
  reads its `main`. REQ-019 covers the time between the two.

## Out of Scope

- Existing factories get the launcher when they take the new core. How a factory
  updates its core is SPEC-001 REQ-022.

## Open Questions

Both answered by Pat, 2026-12-24, as recommended:

- [x] Q1. The command is `./factory`, at the root of the repo, not
  `bin/factory`, where Sanvio Factory keeps its own.
- [x] Q2. It ships in `2027.01`, cut on January 19, if AC-002 and AC-012 pass by
  January 12. If not, all of it waits for `2027.02`; the guides don't change
  without the launcher.
