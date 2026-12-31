---
id: SPEC-005
status: complete
created: 2026-12-21
updated: 2026-12-27
owner: Pat
---

# SPEC-005: Running the loop for a team: container, egress, stop on block, epics, metrics

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

## Summary

What a team needs to run the skeleton's loop for real, from a customer's list
(2026-12-21): a container that runs on Windows, with an egress allowlist; a
loop that can stop rather than move past a blocked item; the pre-commit hook
off unless asked for; the loop's results pushed to a log or an endpoint; and an
epic's sub-issues worked one at a time, in order.

## Problem

The skeleton's loop runs on the user's own machine, with whatever network and
files that user has. It moves on from a blocked issue to the next, which a team
working dependent items doesn't want. Its pre-commit hook is required unless
turned off, which slows a first run. Its results are only in `.loop/` on the
machine that ran it. And it takes issues lowest number first, with no idea that
several make up one piece of work to be done in order.

Sanvio Factory has some of this: a Linux dev container that starts on Docker
Desktop for Windows (its #1083), and a usage export to a folder or a bucket. It
has no egress limit: its container README says so.

## Goals

1. A Linux container that builds and runs the loop with Docker alone, on Docker
   Desktop for Windows as well as macOS and Linux, both as a dev container and
   headless (run, then exit).
2. Inside it, outbound traffic only to an allowlist.
3. `stop_on_block`: optional, `false` by default.
4. `pre_commit`: optional, `false` by default.
5. `metrics`: one record per finished issue, to a file, an HTTP endpoint or
   both, off until configured.
6. An epic labelled ready has its sub-issues worked one at a time, in order.

## Non-Goals

- A Windows-based (Windows Server Core) image.
- Azure DevOps, SSO and custom fields: a separate extension.
- Sanvio Factory's usage store format, dashboards or heartbeats.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Ubiquitous | `.devcontainer/` shall hold a Dockerfile and `devcontainer.json` that build with `docker build` alone and run as a non-root user, with Python, git, `gh` and Claude Code installed in the image, not by dev container features. |
| REQ-002 | Ubiquitous | The container shall start on Docker Desktop for Windows: the workspace marked safe for git, line endings kept as the repo has them, and its README saying to clone with `core.symlinks=true`. |
| REQ-003 | Event-Driven | When the container starts with `LOOP_MODE` set (`run`, `once`, or `issue:N`), it shall run the loop in that mode and exit with the loop's code. |
| REQ-004 | Ubiquitous | The container's sign-ins shall come from environment variables named in its README (`GH_TOKEN`, `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN`), never baked into the image. |
| REQ-005 | Ubiquitous | At start, the container shall allow outbound traffic only to GitHub, the agent's API, and the hosts in `loop.json`'s `egress_allow`, and drop everything else, and shall refuse to start the loop if the rules can't be applied. |
| REQ-006 | Event-Driven | When `stop_on_block` is `true` and any open issue carries the blocked label, the loop shall take no issue and say which one is blocked. `false`, the default, keeps today's behaviour. |
| REQ-007 | Ubiquitous | The pre-commit hook shall be off by default: `check_setup.py` passes with `core.hooksPath` unset unless `pre_commit` is `true`, and CI still runs the hook over every file. |
| REQ-008 | Event-Driven | When an issue ends (pull request, blocked or skipped), or the pull request the loop opened for it is found merged or closed, and `metrics` names a `file`, a `url` or both, the loop shall append one JSON line to the file and POST the same object to the URL, with a bearer token read from the environment variable `token_env` names. A failed push shall log one WARN line and never stop the loop. |
| REQ-009 | Ubiquitous | A metrics record shall hold the time, the repo, the issue number, its outcome, rounds, cost, minutes, tests, review verdict, pull request link and, once it's merged or closed, when, and never the issue's title, body, plan or any agent output. |
| REQ-010 | Event-Driven | When the loop picks a ready issue that has open GitHub sub-issues, it shall work the first open one in the sub-issue order instead, and nothing after it until that one is closed. |
| REQ-011 | Event-Driven | When the first open sub-issue is blocked, or has an open pull request from the loop, the loop shall leave the epic and say why. |
| REQ-012 | Event-Driven | When a ready epic has no open sub-issues left, the loop shall take the ready label off it and comment that every sub-issue is closed. |
| REQ-013 | Ubiquitous | The image shall carry the Azure CLI, unless it's built with `--build-arg AZURE_CLI=no`, and git shall take its credential for Azure Repos from `az`. |
| REQ-014 | Event-Driven | When `loop.json`'s `tracker` or `code_host` is `azure-devops`, the container shall also allow Azure DevOps' and Microsoft Entra ID's published address ranges, and otherwise neither. |
| REQ-015 | Event-Driven | When `AZURE_CLIENT_ID` is set, the container shall sign `az` in as that service principal before the loop starts, keep its secret from the loop, and shall refuse to start the loop if the sign-in fails. |
| REQ-016 | Event-Driven | When git won't commit a round, the loop shall block the issue with git's reason and open no pull request; the container shall give git an identity when the clone has none. |
| REQ-017 | Ubiquitous | `.devcontainer/sandbox-setup.sh` shall make a Docker Sandbox ready for the loop on Azure DevOps: the Azure CLI, git's credential for Azure Repos and a name for commits, with no sign-in in it, and safe to run again. |

REQ-008's `metrics` setting became a hook, `scripts/export.py`, in SPEC-006. The
record REQ-009 describes is unchanged but for `at`, which says which hook sent it.

## Acceptance Criteria

| ID | Requirements | Criterion | Check |
|---|---|---|---|
| AC-001 | REQ-001 to REQ-004 | The image builds in CI; a headless `once` run against the sandbox repo ends with the loop's code; it starts on Docker Desktop for Windows | CI, and a run on Windows |
| AC-002 | REQ-005 | Inside the container, a host on the allowlist answers and one off it doesn't | a test run in CI |
| AC-003 | REQ-006 | With it on, a blocked issue stops the loop taking any other; off, it moves on | `tests/test_loop.py` |
| AC-004 | REQ-007 | A fresh clone passes `check_setup.py` with no hooks path; `pre_commit: true` without one fails | `tests/test_check_setup.py` |
| AC-005 | REQ-008, REQ-009 | Records land in a file and at a stand-in endpoint with the token; a dead endpoint logs a WARN and the run goes on | `tests/test_loop.py` |
| AC-006 | REQ-010 to REQ-012 | Unit tests with a stand-in `gh`, then an epic of three sub-issues worked in order in the sandbox, one pull request each | `tests/test_loop.py`, the sandbox |

## Evidence

Checked 2026-12-25 against `staging` at `a9320fe`, and the headless run on 2026-12-27
at `8746356`. The Windows run was the same day, on the same commit. Everything is built
and every criterion is met.

| ID | State | Evidence |
|---|---|---|
| AC-001 | Met | CI builds the image on every pull request. The start, the modes and the sign-ins pass in `tests/test_container.py`. The two runs below |
| AC-002 | Met | CI's `container` job: GitHub answers, `example.com` doesn't, Azure DevOps only when `loop.json` asks for it, and no loop without the firewall |
| AC-003 | Met | `tests/test_loop.py`, the `stop_on_block` tests |
| AC-004 | Met | `tests/test_check_setup.py`, the `pre_commit` tests |
| AC-005 | Met | `tests/test_export.py` for the file, the endpoint, the token and a dead endpoint; `tests/test_loop.py` for the run going on. It's a hook since SPEC-006 |
| AC-006 | Met | `tests/test_loop.py` and `tests/test_adapters.py`. In the sandbox, 2026-12-21: an epic of three was worked in order, one pull request each, then lost its label with a comment |

The two runs for AC-001:

- [x] A headless `LOOP_MODE=once` run of the built image against the sandbox repo, with a real `GH_TOKEN` and Claude sign-in, ending with the loop's code. 2026-12-27, Docker Desktop on macOS (arm64), image built with `AZURE_CLI=no`: the firewall went on, the loop took one ticket, built it, passed its tests and review, opened a pull request and the container exited 0. The token was limited to that repo, and nothing shaped like a sign-in was in the output or in `.loop/`.
- [x] The built image started on Docker Desktop for Windows. 2026-12-27, Docker 29.10.2 on Windows 10, from a clone with `core.autocrlf` on: the image built with README.md's line, the firewall went on (GitHub answers, `example.com` doesn't), git saw no modified files, and all 487 tests passed inside it, 3 skipped. `LOOP_MODE=once` ran the loop and exited 0, with no sign-in given and so no ticket taken. Without the two `--cap-add` options it exited 1 and the loop didn't start.

REQ-002's `core.symlinks` note left the README in #35: the repo holds no links.

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | No credential in the image, a layer, the log or a metrics record (REQ-004, REQ-009). |
| SEC-002 | The firewall applies before the loop starts, and the loop doesn't start without it (REQ-005). |
| SEC-003 | The firewall is set once in a container's life, before any agent runs, and takes nothing but `loop.json` from the workspace. Nothing the loop starts can become root. |

## Constraints

- `scripts/loop.py` stays standard library only and under SPEC-001's 1,500 lines.
- `CoreIsolation`: `scripts/loop.py` opens no socket (SPEC-006 took metrics out of it).

## Open Questions

All answered (Pat, 2026-12-21): a Linux container that runs on Windows; an
allowlist firewall like Claude Code's reference dev container; metrics to a
file or an HTTP endpoint; an epic is worked by labelling the epic.
`stop_on_block` and `pre_commit` default to `false` (Pat, same day). Set
`ready` on Pat's instruction to build it.
