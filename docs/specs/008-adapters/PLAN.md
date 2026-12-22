---
spec: SPEC-008
status: ready
created: 2026-12-21
updated: 2026-12-21
---

# Implementation Plan: SPEC-008

## Specification

Link: [`./SPEC.md`](SPEC.md), ready 2026-12-21 with Pat's answers to Q1 to Q5.

## Repository Analysis

| Inspected | What it showed |
|---|---|
| `scripts/loop.py` (1,100 lines) | `GH = ["gh"]` (line 47) and one `gh()` method (567) behind 14 calls: `whoami` (`api user`, 575), `discover` (ready list 619, blocked list 627), `epic_step` (`sub_issues` 665, label off 674, `pr list --head` 682), `comment` (724), `block` (730, 731), `scale` (`issue view` 860, `pr create` 872, label off 876), `tidy` (`pr view` 891). `ready()` (288) and `epic_step` read GitHub's shapes: `labels[].name`, `assignees[].login`, `state` |
| `scripts/loop.py`, the prompt (316) and `ticket.md` (758) | The ticket the agents read is the title and `body`. Custom fields (REQ-007) join the body there |
| `scripts/check_setup.py` (168 lines) | `gh` is a required tool (34) and branch protection is read through `gh api` (128) |
| `tests/test_loop.py` | A stand-in `gh` script (`GH`, line 155) that answers from a state folder, patched in as `loop.GH` (230). Every loop test runs through it |
| `scripts/extensions.py` `CORE` (37) | Core files no extension may write. The adapter package and its tests join it; `scripts/adapters/repo/<name>.py` for any other name stays writable, which is how an extension places one (Q1) |
| Sanvio Factory `scripts/loop.py`, `GitHubTracker`, `AzureTracker`, `AzureCodeHost` (its SPEC-013) | The same split already made in the factory: a tracker and a code host per platform. Its Azure classes answer `(code, output)` in gh's shape; this spec's interface returns values and raises `AdapterError` (SPEC.md, *The interface*), so the port reshapes their returns and keeps their calls |
| Sanvio Factory `scripts/azure_devops.py` (520 lines), `tests/fake_azure_devops.py` (320), `tests/test_loop_azure.py` | The client (fixed list of calls, `az` token, throttling, HTML to Markdown) and a fake REST backend. Released under MIT into the extension (Q5) |
| `sanvio-factory-extensions` `projects/extension.json`, `.github/workflows/ci.yml` | An extension's layout, and CI that tests it inside a skeleton pinned by commit |

## Architecture Impact

A new core package, `scripts/adapters/` (Q1 as amended 2026-12-21): the loader and `AdapterError` in `__init__.py`, and in `repo/` the two interfaces
and `load(kind, name)` in `__init__.py`, and the built-in `github.py`. The
loop builds one tracker and one code host at start from `tracker` and
`code_host` (Q4), hands each a runner for commands (so timeouts, process
groups and logging stay the loop's), and calls only their methods. Items
reach the loop already in one shape: `number`, `title`, `body`, `markers`,
`assignees`, `state`. `ready()` and `epic_step` read that shape, not
GitHub's. `git push` and `git fetch` don't change.

`check_setup.py` asks the configured adapters for their tools, sign-in and the
base's protection.

The `azure-devops` extension places `scripts/adapters/repo/azure_devops.py` (the
client and both adapters), its tests and a doc.

## Decisions this plan makes

- **The stand-in `gh` moves with the calls.** `GH` leaves `loop.py` for
  `scripts/adapters/repo/github.py` (REQ-001), so `tests/test_loop.py`'s one patch
  line moves from `loop.GH` to `adapters.repo.github.GH`. Every test's assertions stay
  as they are, which is how this plan reads REQ-011.
- **`fields` with a tracker that has none is refused at start**, naming the
  setting, as REQ-004 refuses an unknown adapter. The GitHub tracker has no
  custom fields.
- **Backlog order (Q2)** is the children's backlog rank field. Which field name
  the organisation's process template uses is read from Microsoft's
  documentation in T008, not assumed here.

## Implementation Phases

1. **The seam, in this repo, by hand, test first.** Interfaces and loader, the
   GitHub adapters, the loop and `check_setup.py` through them, `fields`, a
   stand-in adapter driving the loop end to end. `CORE`, README, changelog.
   Released to `main`.
2. **The `azure-devops` extension, in `sanvio-factory-extensions`.** The port,
   both adapters, the fake backend, `extension.json`, docs, CI pinned to a
   skeleton commit with the seam.
3. **Proof.** AC-006 in an Azure DevOps sandbox project.

## Risks

- **`loop.py`'s line budget.** It's 1,100 of SPEC-001's 1,500. Moving the
  calls out should shrink it.
- **Every test runs through the stand-in.** If the GitHub adapter changes a
  call's arguments, the stand-in's answers change too. T002 keeps each call's
  arguments exactly as today.
- **AC-006 needs a real Azure DevOps project** and an identity its admin
  granted. That's for Pat to provide (Open Implementation Question 1).

## Open Implementation Questions

1. Which Azure DevOps organisation and project AC-006 runs in, and who signs
   in. Needed before T011, not before.
