---
spec: SPEC-021
status: ready
created: 2026-12-26
updated: 2026-12-26
---

# Implementation Plan: SPEC-021

## Specification

Link: [`./SPEC.md`](SPEC.md). Its status when this plan was written: `ready` as of
2026-12-26.

## Repository Analysis

| Inspected | What it showed |
|---|---|
| `factory`, `scripts/cli.py` | `factory` tries `python3`, `python`, then `py -3`, takes the first that's 3.9 or newer, and starts `cli.py` with the arguments as given. `sanvio` does the same in Go and skips the shell script |
| `scripts/check_setup.py` `check_agents()` | Fails when the program `loop.json` starts isn't installed, and `claude` is the default. So someone with only Codex needs `loop.json` written before the check, and on Windows an npm-installed `claude` has to be named `claude.cmd` |
| `INSTALL.md` steps 2 to 5 | The checks, the commands, their order and what to say about a refused push. The installer follows them |
| `.github/workflows/ci.yml` | `main` takes releases only, and guides ship with the monthly release |
| `gh auth status --json hosts` | Gives the account and its permissions, and leaves the token out unless asked |
| Homebrew's own code | Only casks are marked as downloaded from the internet, the mark that makes macOS stop an unsigned program. A formula isn't. T013 checks it on a clean Mac |
| `microsoft/winget-pkgs`, the entry for `fzf` | A zip holding one `.exe` is accepted, as `InstallerType: zip` with a nested `portable` |

## Architecture Impact

None on this repo's scripts. Everything new is in `SanvioLabs/sanvio`.

- **Handing over replaces the process** on macOS and Linux, so Ctrl-C, input, output
  and the exit code are the factory's own. Windows can't do that: there `sanvio` starts
  the script, ignores Ctrl-C itself, waits, and exits with its code.
- **Every step of the install is a value**: its name, the command it runs, and how to
  tell it's done. The plan people read, the run, and picking up later all go through the
  same list, so the plan can't promise something the run doesn't do.
- **`git` and `gh` are reached through one function**, which tests replace with
  stand-ins. Nothing else in the program starts them.
- **It knows no factory commands.** What follows `sanvio factory` is passed on unread.

## Files Expected to Change

| File | Change |
|---|---|
| `README.md` (*Set up*), `INSTALL.md` (steps 1 to 5), `docs/start-here.md` | The one command first, the commands by hand kept below it |
| `CHANGELOG.md` | An entry |

## New Files Expected

In `SanvioLabs/sanvio`:

| File | Purpose |
|---|---|
| `main.go` | Reads the command line, prints help and the version |
| `products.go` | `factory`: its repo and branch |
| `install.go`, `steps.go`, `progress.go` | The checks and questions; the list of steps; `.git/sanvio-install.json` |
| `handover.go`, `handover_unix.go`, `handover_windows.go` | Finding the factory and its Python, and starting it |
| `factories.go` | The list of factories it may run |
| `*_test.go` | Tests beside each |
| `.github/workflows/ci.yml`, `release.yml` | Tests on three systems; the build, held for approval |
| `packaging/` | The Homebrew formula's template, and what goes in the `.deb` and `.rpm` |
| `README.md`, `CHANGELOG.md`, `SECURITY.md`, `LICENSE` | MIT |

In `SanvioLabs/homebrew-tap`: `Formula/sanvio.rb` and a README.

## Data Model Changes

`.git/sanvio-install.json`, in the new factory until the install ends:

```json
{"v": 1, "product": "factory", "owner": "acme", "repo": "my-factory", "max_cost": 5,
 "agent": "claude", "ref": "main", "steps": {"clone": "done", "create-repo": "started"}}
```

`factories.json`, in the person's settings folder:

```json
{"v": 1, "factories": ["/Users/sam/my-factory"]}
```

Each write goes to a new file that then takes the old one's place. A version it doesn't
know is refused by name, never overwritten.

## Security Impact

- SEC-001: the list holds real paths, with links followed, so a link can't stand in for
  a listed factory.
- SEC-002: `gh` is never called with `--show-token`, and no output of `gh auth` is printed.
- SEC-003: Go starts programs from a list of arguments and won't run one found only in
  the current folder. On Windows it starts `python.exe` or `py.exe`, never `factory.cmd`.
- SEC-005: `release.yml` runs in an environment that waits for Pat. Every action is
  pinned to a full commit. GitHub signs a record of the build for each file.
- No packages beyond Go's own library, so there's nothing else to audit.

## Test Strategy

Test first. `git` and `gh` are stand-ins that record what they're asked and can fail at
any step, so stopping and picking up is tested at every point without a network. The
handover is tested against a real clone of 2027.01 and of the latest release. CI runs on
Linux, macOS and Windows. The live runs make real private repos, so each needs a yes and
the repos are named for Pat to delete.

## Rollout Plan

1. The handover, then the install, in the private repo.
2. A trial on Pat's Mac and the Windows PC, copying `staging`.
3. The repo goes public, then a first release and the tap, on or after January 26, 2027,
   once 2027.01 is out.
4. The first winget entry goes to Microsoft for review.
5. The website's `/factory` shows the Mac and Linux lines, and Windows' once Microsoft
   accepts it.
6. The guides here change for `2027.02`, cut February 16 and out February 23. They can't
   go in `2027.01`, which is cut before `sanvio` is out.

## Rollback Plan

A bad version: the formula goes back to the one before it by pull request, the release is
marked as withdrawn, and the winget version is removed by pull request. Nobody is stuck,
since the commands by hand and `./factory` never depend on `sanvio`.

## Risks

| Risk | Handling |
|---|---|
| 2027.01 is late | The release waits. The trial copies `staging`, so building doesn't |
| macOS or Windows warns about an unsigned program | T013 and T014 find out before anything is public. If it does, signing goes to Pat as a cost |
| Microsoft takes weeks, or asks for changes | Windows is added to the website last, and people there use the commands by hand |
| The installer and `INSTALL.md` drift apart | A test compares the factory it makes with one made by the guide's commands (AC-004) |
| Windows has a `python3` that only opens the Store | It's asked for its version, fails, and the next name is tried |
| A repo is created, then the connection drops before that's written down | The name is written before the repo is asked for, and a later run looks at what's there |
| The team hasn't worked in Go | The program stays small, with no packages, and each file does one thing |
