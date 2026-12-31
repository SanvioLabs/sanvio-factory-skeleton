---
id: SPEC-021
status: in-progress
created: 2026-12-26
updated: 2026-12-26
owner: Pat
---

# SPEC-021: Install a factory with `sanvio`

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

A small command, `sanvio`, installed the way each system installs things:
Homebrew on a Mac, winget on Windows, a package on Linux. `sanvio install
factory` turns today's setup commands into one: it copies the skeleton, makes
the person's own private repo, and checks the result. `sanvio factory run`
hands over to the `./factory` of the factory they're in. It holds none of the
factory's own code.

## Problem

Setting up a factory by hand takes eight commands, in order, with the person's
account name typed into three of them. Leaving one out goes wrong quietly:
without `gh repo set-default`, `gh` can read Sanvio Labs' issues instead of
theirs. A step that fails partway, such as a push refused for a missing
permission, leaves a half-made factory and no word on how to go on.

There's also no short line to put in front of someone new. Today it's a
paragraph to paste to an agent, or the eight commands.

SPEC-009 left a package out, because a command installed apart from a factory
could be newer or older than the scripts in it. It left room for "a small
installed command that finds the nearest factory and hands over to its
`./factory`". This is that command, with the install in front of it.

## Goals

1. One command makes a working factory in a private repo of the person's own.
2. Nothing is created on GitHub before the person has seen what will be, and
   said yes.
3. An install that fails partway can be run again and finishes.
4. `sanvio factory <command>` does exactly what `./factory <command>` does, at
   the version that factory holds.
5. Another product can be added later without renaming anything.

## Non-Goals

- Putting the loop, the extensions or any other factory code in the package.
- Replacing `./factory`. Everything works without `sanvio` installed.
- Installing git, Python, the GitHub CLI or a coding agent. It names what's
  missing and where to get it.

## Design

### The commands

| Command | Does |
|---|---|
| `sanvio` | Lists the commands and what can be installed |
| `sanvio install factory [folder]` | Makes a factory. The folder is `my-factory` unless one is given |
| `sanvio factory [command] [arguments]` | Runs `./factory` in the factory you're in, with the same arguments |
| `sanvio --version` | Its own version, not the factory's |

The pattern is `sanvio install <product>`, then `sanvio <product> <command>`.
`install` isn't called `new`, because `./factory new` already starts an
extension.

### What installing does

1. **Checks, changing nothing.** `git`, Python 3.9 or newer, the GitHub CLI
   signed in, Claude Code or Codex, a name and email in git's settings,
   permission to push workflow files, a folder that doesn't exist yet, and a
   repo name that's free. The repo takes the folder's name.
2. **Asks.** Which account or organisation owns it, the most one issue may
   spend, in US dollars, and which agent does the work if both are installed.
3. **Shows the plan**, as the commands it will run, and asks once.
4. **Makes it.** The steps are the ones in the README and `INSTALL.md`: clone,
   write and commit `loop.json`, create the private repo, set `upstream` and
   `origin`, push, set the default repo, add the two labels.
5. **Runs `./factory check`** and says what to do next.

```
$ sanvio install factory
  git, Python, GitHub CLI, Claude Code: ok
  Who owns it? [your-name]
  Most one issue may spend, in US dollars? [5]

  This will:
    copy Sanvio Factory 2027.01 into ./my-factory
    create github.com/your-name/my-factory, private
    push to it, and add the labels loop-ready and loop-blocked
  Go ahead? [y/N]
```

An agent runs the same command, with the answers as options. With no terminal to
ask in, it prints the plan and stops, so the agent can show it to the person.
After their yes, the agent runs it again with `--yes`.

| Option | Answers | Left out |
|---|---|---|
| `--owner <name>` | Who owns the repo | Asks. With no terminal, the plan says it's needed and which accounts there are |
| `--max-cost <dollars>` | The most one issue may spend. `0` is no limit | Asks. With no terminal, the plan says there's no limit |
| `--agent claude` or `codex` | Which does the work | The one that's installed. If both are, asks; with no terminal, `claude` |
| `--ref staging` | Copy what's coming next | `main`, the last release |
| `--yes` | Go ahead | Asks. With no terminal, prints the plan and stops |

**Picking up where it stopped.** Progress is kept in
`.git/sanvio-install.json` in the new folder: the answers, and each step as it's
about to start and once it's done. The repo's name is written there before the
repo is created, so a later run can tell one it made from one that was already
there. The last step deletes the file and adds the factory to the list `sanvio
factory` may run. A folder with no such file isn't an unfinished install.

### Where it comes from

`sanvio` is one compiled program with nothing to install beside it, so each
system can carry it its own way (Pat, 2026-12-26):

| System | Command | How it gets there |
|---|---|---|
| macOS | `brew install sanviolabs/tap/sanvio` | A tap of our own |
| Windows | `winget install SanvioLabs.sanvio` | Microsoft's public list, which reviews each version |
| Linux | `sudo apt install ./sanvio_amd64.deb`, or `sudo dnf install` with the `.rpm` | A file from the release page |
| Linux with Homebrew | `brew install sanviolabs/tap/sanvio` | The same tap |

- **It's written in Go**, which builds for all three systems from one machine.
  The factory itself stays Python and still needs Python 3.9 or newer.
- **Homebrew.** Since Homebrew 6, a tap that isn't Homebrew's has to be trusted.
  Installing by the full name trusts that one formula and nothing else in the
  tap, so `brew tap` and then `brew install sanvio` isn't documented.
- **winget** already carries command-line programs this way, as a zip holding
  one `.exe`.
- **Linux.** Someone who installs the file takes a new version by downloading it
  again. A package list of our own, which would update it with the rest of the
  system, needs hosting and a signing key. It can follow.

There's no script to pipe into a shell. PyPI and npm are left out: see *What a
trial showed*.

### The files

```
SanvioLabs/sanvio (new repo)
├── main.go                 reads the command line
├── install.go              the checks, the plan and the steps
├── handover.go             finds the factory and starts it
├── products.go             product name -> repo and branch
├── *_test.go
└── .github/workflows/      tests on all three systems; builds a release

SanvioLabs/homebrew-tap (new repo)
└── Formula/sanvio.rb
```

On the person's machine, `~/.config/sanvio/factories.json` (`%APPDATA%\sanvio`
on Windows) lists the factories `sanvio` may run.

### What a trial showed

Two throwaway versions ran on 2026-12-26, on macOS, against a clone of
`staging`: a Python package started by uv, and a compiled Go program.

| | `./factory` | Go | Python, installed | Python, `uvx` |
|---|---|---|---|---|
| `list`, middle of 10 runs | 61 to 63 ms | 55 ms | 75 ms | 93 ms |

- Both passed the arguments, the current folder and the exit code through.
- **The Python package brought a second Python with it.** `uvx` puts its own
  first on `PATH`, so a `test_command` of `python3 -m pytest` would run in the
  wrong one and fail every round. And `./factory sessions on` writes the path of
  the Python running it into the person's settings, which would be a cache uv
  can clear. Both can be worked around. A compiled program has neither problem.
- The Go program is 1.7 MB, and built for Intel Macs and both kinds of Linux
  from this machine.
- **A code repo can look like a factory.** A repo in `projects/` holding its own
  `factory.json` and `scripts/cli.py` was run without a word. SEC-001 follows
  from this.

Not tried: Windows, any of the packages, Ctrl-C, the install itself, and whether
macOS or Windows warns about a program that isn't signed.

## Affected Areas

```
Affected:
- SanvioLabs/sanvio, SanvioLabs/homebrew-tap: new repos
- microsoft/winget-pkgs: a pull request for each release
- this repo: README.md (Set up), INSTALL.md (steps 1 to 5), docs/start-here.md
- docs.sanviolabs.com: a *Quick install* page from `sanvio`'s README on the day of its
  first release. Set up comes from this README, so it follows in 2027.02
- sanviolabs.com: the commands on /factory
```

No script in this repo changes.

## User Stories

| ID | Story |
|---|---|
| US-001 | As a developer who just heard of the factory, I want one line to paste, so that I can try it before I lose interest. |
| US-002 | As someone setting up a factory, I want to see what will be created before it is, so that nothing appears in my GitHub account that I didn't agree to. |
| US-003 | As someone whose install failed, I want to run it again, so that I don't have to work out what's half done. |
| US-004 | As a factory owner working in `projects/app`, I want to run a factory command from there, so that I don't have to change folder. |
| US-005 | As a coding agent setting a factory up for a person, I want one command that shows its plan first, so that I can get a real yes. |

## Requirements

### Installing

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Event-Driven | When `sanvio install factory [folder]` is run, it shall make every check in *What installing does* before it changes anything, and report all that fail together, each with its fix. |
| REQ-002 | Event-Driven | When the checks pass, it shall print each thing it will create and each command it will run, and go on only after a yes. No answer is a no. |
| REQ-003 | Ubiquitous | The repo it creates shall be private. No option shall make it public. |
| REQ-004 | Ubiquitous | It shall copy the skeleton's `main`, the last release. `--ref staging` shall copy what's coming next, and the plan shall say it has no support. |
| REQ-005 | Ubiquitous | The finished factory shall match one made with the README's commands: the same remotes, default repo, labels and history. |
| REQ-006 | Event-Driven | When a spending limit is given, or the agent isn't what the factory starts by default on this machine, it shall write them to `loop.json` and commit it before the first push. If there's no limit, the plan shall say on a line of its own that nothing limits what an issue spends. With Codex, it shall say so once, beside the amount: nothing enforces the limit, since Codex doesn't report what it spends. It asks which agent before it asks for the amount. |
| REQ-021 | Unwanted | If neither Claude Code nor Codex is installed, then it shall refuse and say where to get each. It shall say it can't tell whether the agent is signed in. |
| REQ-022 | Unwanted | If it can't tell whether the push will be allowed to include workflow files, as with some kinds of token, then it shall warn and go on. If it can tell it won't, that's a failed check. |
| REQ-007 | Event-Driven | When the steps are done, it shall run `./factory check`, show its output, and print the next step. `protection` failing on a new repo shall be named as expected. |
| REQ-008 | Unwanted | If a step fails, then it shall stop, say which steps are done and which failed, show the command and its error, and exit 1. It shall delete nothing. |
| REQ-009 | Event-Driven | When it's run again for a folder where an earlier install stopped, it shall show what's left and go on from there after a yes. Until the repo is made, `--owner` can name another account. If it stopped while copying, it shall say to delete the folder. |
| REQ-010 | Unwanted | If the folder exists and isn't an unfinished install, or the repo name is taken by one this install didn't create, then it shall refuse and change nothing. A repo counts as this install's only if the progress file names it, and a progress file counts only if this machine's own note, `unfinished.json` beside the list of factories, has its ID for that folder. |
| REQ-011 | State-Driven | While there's no terminal to ask in, it shall print the plan, change nothing and exit 2, unless `--yes` is given. With `--yes` and no `--owner`, it shall refuse. |

### Handing over

| ID | Pattern | Requirement |
|---|---|---|
| REQ-012 | Event-Driven | When `sanvio factory [arguments]` is run, it shall run that factory's `scripts/cli.py` with the same arguments, current folder, standard input and output, and exit with its exit code. |
| REQ-013 | Ubiquitous | It shall run the factory with the machine's own Python 3.9 or newer, found the way `factory` finds it, and pass on the environment unchanged. If there's none, it shall say so in one line and exit 2. |
| REQ-014 | Ubiquitous | It shall look for the factory in the current folder, then each folder above, and use the nearest one on its list. If it passed over a nearer one that isn't listed, it shall say so in one line on standard error. |
| REQ-015 | Unwanted | If no listed factory is found but an unlisted one is, then it shall show the full path and ask before running it, and add it to the list on a yes. With no terminal, it shall refuse and exit 2. |
| REQ-016 | Unwanted | If there's no factory, then it shall say so, name `sanvio install factory`, and exit 2. |
| REQ-017 | Unwanted | If the factory is from before `./factory`, which came in 2027.01, then it shall say so and link the README's *Updates*. |
| REQ-018 | Ubiquitous | It shall hold no list of a factory's commands. An unknown one is the factory's to answer. |

### Itself

| ID | Pattern | Requirement |
|---|---|---|
| REQ-019 | Ubiquitous | `sanvio`, `sanvio help` and `sanvio --version` shall make no network call. Only `install` shall reach the network, through `git` and `gh`. |
| REQ-020 | Ubiquitous | The README and `INSTALL.md` shall keep the commands by hand, for a machine where `sanvio` can't be installed. |

## Acceptance Criteria

| ID | Covers | Check | Method |
|---|---|---|---|
| AC-001 | REQ-001, REQ-010 | Each missing tool, a signed-out `gh`, a missing `workflow` permission, a folder that exists and a taken name: all reported together, nothing changed | unit tests with stand-ins for `git` and `gh` |
| AC-002 | REQ-002, REQ-011 | No, an empty answer and no terminal each change nothing; `--yes` goes on | unit tests |
| AC-003 | REQ-003 | The repo-creating command always holds `--private` | unit test |
| AC-004 | REQ-005, REQ-006 | Remotes, default repo, labels and `git log` match a factory made by hand, apart from the commit of `loop.json` | live, on a throwaway repo |
| AC-016 | REQ-006, REQ-021, REQ-022 | Only Claude Code, only Codex, both and neither; `claude` as a `.cmd` file on Windows; a token whose permissions can't be read. Each finished one passes `check`'s `agents` line | unit tests, and CI on `windows-latest` |
| AC-005 | REQ-008, REQ-009 | Stopped during and after each step in turn, repo creation included, then run again, it ends the same as one that never stopped | unit tests, and once live with the push refused |
| AC-006 | REQ-012 | Arguments with spaces, quotes, `&`, `%`, `\|`, `^` and an empty one, standard input and exit code 7 match `./factory` on macOS and Linux, and `py -3 scripts\cli.py` on Windows | CI on all three |
| AC-007 | REQ-012 | Ctrl-C ends `sanvio factory run` as it ends `./factory run`, with no traceback | unit test on macOS and Linux; by hand on Windows |
| AC-008 | REQ-013 | The factory's Python and the environment match `./factory`'s; with only a stand-in Python 3.8, one line and exit 2 | CI on all three |
| AC-009 | REQ-014, REQ-015, SEC-001 | From a repo in `projects/` that looks like a factory, the real one runs; an unlisted one alone asks, and is refused with no terminal | unit tests |
| AC-010 | REQ-016 to REQ-019 | No factory; one at 2026.12.1; an unknown command; the network cut off | unit tests |
| AC-014 | REQ-004, REQ-007 | It copies `main`; with `--ref staging` it copies that and the plan says so; the last lines show `check`'s output, call `protection` expected, and give the next step | unit tests, and the live run in AC-004 |
| AC-015 | REQ-020 | The README and `INSTALL.md` still hold the commands by hand, and they still work | reading the diff, and AC-004's factory made by hand |
| AC-011 | Goal 1 | Someone who hasn't seen the factory gets from the one line to a passing `check`, apart from `protection`, with no help | live, one person on macOS and one on Windows |
| AC-012 | US-005 | Claude Code and Codex each follow the new `INSTALL.md` and ask before `--yes` | live |
| AC-013 | *Where it comes from* | Each command in that table works on a clean machine, with no security warning that stops it | CI after each release; by hand on a Mac and a Windows PC before the first |

## Forbidden Shortcuts

| ID | Shortcut | Breaks |
|---|---|---|
| FS-001 | Copying a factory script into the program | Goal 4 |
| FS-002 | Telling people to turn off a macOS or Windows security check to run it | AC-013 |
| FS-003 | Building a shell command line from what was typed | REQ-012, SEC-003 |
| FS-004 | Deleting a folder or repo to clean up after a failure | REQ-008 |
| FS-005 | Adding a factory to the list without asking, because it looks like one | SEC-001 |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | `sanvio factory` runs code from a folder, so it runs only a factory it installed or one the person agreed to by its full path. A repo they cloned to read never runs because of a command typed inside it, and a folder that arrives with a progress file in it isn't one it installed. Another repo put where a listed factory was is asked about too: each has an ID in its git folder, which a clone can't bring. |
| SEC-002 | It never reads, prints or stores a token. It learns the account and permissions from `gh` in a form that leaves the token out. |
| SEC-003 | It starts every program as a list of arguments, never through a shell, and on Windows never through `factory.cmd` (SPEC-009 SEC-002). |
| SEC-004 | Changing the person's sign-in or git settings, such as `gh auth refresh`, is printed for them to run, never run for them. |
| SEC-005 | Releases are built only by the repo's own GitHub Actions, after a person approves that run, with a checksum for every file and a record GitHub signs of where it was built. On our GitHub plan a run can wait for an approval only in a public repo, so the repo is public before the first release. Before the first tag, the `release` environment needs a reviewer, a rule limits who can make, move or delete `v*` tags, and releases can't be changed once out. |
| SEC-006 | The Homebrew formula and the winget entry name each file by its checksum, and change by pull request. |

## Privacy and Compliance Requirements

| ID | Requirement |
|---|---|
| PRIV-001 | It sends Sanvio Labs nothing: no usage counts, no version check. The list of factories holds folder paths and stays on the machine. |

## Infrastructure Requirements

- Two repos, `SanvioLabs/sanvio` and `SanvioLabs/homebrew-tap`. Homebrew needs
  the second name to start with `homebrew-`.
- Signing for macOS or Windows, only if AC-013 shows a warning. Both cost money
  and need an account in Sanvio Labs' name.

## Observability Requirements

None identified for this spec.

## Database Requirements

None identified for this spec.

## Evaluation Requirements

None identified for this spec. No model is called. AC-012 checks how agents
follow the guide.

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-001 | Go's standard library only. macOS, Linux and Windows, on Intel and ARM. |
| NFR-002 | Handing over adds less than 100 milliseconds to `./factory` on the CI machines, taken as the middle of 10 runs. |
| NFR-003 | A factory from any release since 2027.01 works with any later `sanvio`. CI runs the handover against 2027.01 and the latest. |

## Dependencies

- **2027.01**, due January 26. `main` has no `./factory` until then, so nothing
  here can be announced before it.
- winget's review, which happens after each release and isn't ours to time. The
  website names Windows once it's through.
- SPEC-009, whose `scripts/cli.py` this starts.
- The website and the docs change only after AC-013 passes.

## Out of Scope

- `sanvio update factory`. Taking a new version stays a merge the person
  reviews, as the README's *Updates* says.
- Connecting a code repo and running the first issue. They stay steps 6 to 8 of
  `INSTALL.md`.
- The route without GitHub in `INSTALL.md`.
- Azure DevOps.
- Homebrew's own list, so that `brew install sanvio` works. It has a bar for how
  well known a project is. Worth another look once the factory passes it.

## Open Questions

All answered by Pat, 2026-12-26, as recommended:

- [x] Q1. It's written in Go, the first in the factory's repos. One small
  program, one build for every system, and nothing to install beside it.
- [x] Q2. Installing asks for a spending limit and suggests 5. A new factory has
  none, and it's the setting that costs money when it's missed.
- [x] Q3. The code lives in a repo of its own, `SanvioLabs/sanvio`, private while
  it's built and public before the first release. In this repo, every factory
  would carry a copy of the installer.
- [x] Q4. MIT. The factory it installs keeps whatever licence it has.
- [x] Q5. The name on PyPI is left alone. Homebrew and winget list this under
  Sanvio Labs' own name. Someone could publish an unrelated `sanvio` on PyPI, so
  no guide ever prints a `pip` or `uvx` line.
