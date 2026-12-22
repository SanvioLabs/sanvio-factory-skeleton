---
id: SPEC-008
status: draft
created: 2026-12-21
updated: 2026-12-21
owner: Pat
---

# SPEC-008: The loop talks to adapters, not to GitHub

The `status` field in the frontmatter above is the only copy of this spec's
state. Its values, in order: `draft`, `ready`, `in-progress`, `complete`.

A spec enters `plan-spec` only once it is `ready`, and `ready` means every Open
Question below is resolved. A person sets it.

## Summary

The loop stops calling `gh` itself. It talks to two adapters:
- a **tracker**, where the work comes from: ready items, labels, comments, an
  epic's children;
- a **code host**, where the work goes: pull requests and their state.

GitHub is the built-in adapter for both, so nothing changes for a GitHub team.
An `azure-devops` extension supplies the same two adapters for Azure Boards and
Azure Repos, signed in through Entra ID, so a team on Azure DevOps runs the
same loop (Pat, 2026-12-21: "we need to follow the adapter pattern for
commands that talk to a repo, etc. this way the loop can stay clean").

## Problem

`scripts/loop.py` calls `gh` at 14 places. They do these jobs:
- find who the loop is (`api user`);
- list ready issues, list blocked ones, and read an epic's sub-issues;
- read an issue's state;
- add and remove labels;
- comment;
- find an open pull request for a branch, open one, and read a pull request's
  state.

`scripts/check_setup.py` reads branch protection through `gh api`. So the loop
only works where the work is GitHub issues and the code is on GitHub.

A customer list for running the loop for a team (2026-12-21) asks for Azure
DevOps:
- the connector;
- how sign-in works with SSO;
- pointing the loop at a feature inside an epic;
- custom fields.

SPEC-005 left all four to "a separate extension", and no such extension can be
written today: there's no seam to put it in. Sanvio Factory already works Azure
DevOps (its SPEC-011): tags `loop-ready` and `loop-blocked`, the REST API from
the standard library, and a short-lived token from `az login`. But that support
is written into its loop, not behind an interface.

## Goals

1. `scripts/loop.py` has no `gh` call. Every tracker or code-host action goes
   through an adapter.
2. GitHub is the built-in adapter, and a GitHub factory's behaviour, settings
   and tests are unchanged.
3. An extension can supply an adapter for another system without editing
   `scripts/loop.py`. The first is `azure-devops`: work items on Azure Boards
   and pull requests in Azure Repos.
4. Sign-in to Azure DevOps uses the organisation's own Entra ID, with its SSO
   and conditional access, through `az login`. No long-lived token is kept.
5. A team can point the loop at an epic or a feature and have its child items
   worked one at a time, in order. A team can have chosen custom fields shown to
   the agents as part of the ticket.

## Non-Goals

- Azure DevOps Server (on-premises). Services only, as Sanvio Factory's SPEC-011.
- Writing custom fields. The loop reads them; it never sets one.
- Completing (merging) a pull request on any host.
- Moving Sanvio Factory's own loop onto these adapters. That's later work, as
  SPEC-006 was.
- Any tracker beyond GitHub and Azure DevOps in this spec. The interface allows
  more; Jira, say, would be its own extension.

## Affected Areas

```
Affected:
- this repo (core): scripts/loop.py (every gh call goes through an adapter);
  scripts/adapters/__init__.py (the interface and the loader, new);
  scripts/adapters/github.py (the built-in adapters, new);
  scripts/check_setup.py (setup and protection checks through the adapter);
  scripts/extensions.py (CORE); tests; README
- SanvioLabs/sanvio-factory-extensions: azure-devops/ (extension.json,
  scripts/adapters/azure_devops.py, its tests, docs)
```

## Terms

| Term | Means |
|---|---|
| **Tracker** | Where the loop's work items live and are labelled: GitHub Issues, Azure Boards |
| **Code host** | Where the loop's branches go and its pull requests open: GitHub, Azure Repos |
| **Item** | One unit of work in a tracker: a GitHub issue, an Azure Boards work item |
| **Marker** | How a tracker marks an item ready or blocked: a label on GitHub, a tag on Azure Boards, named `loop-ready` and `loop-blocked` on both |
| **Adapter** | A class with the interface below, for one tracker or one code host |

## How it works

```
 scripts/loop.py  ── tracker.* ──>  Tracker adapter   ── GitHub Issues  (gh)            built in
                  │                                    └ Azure Boards   (REST, az token)  azure-devops extension
                  └─ host.*    ──>  CodeHost adapter  ── GitHub         (gh)            built in
                                                       └ Azure Repos    (REST, az token)  azure-devops extension
 git push/fetch stays git: an Azure Repos origin authenticates through git's
 credential helper, signed in the same way.
```

**The interface.** Every method returns plain values, and raises
`AdapterError` with a one-line reason that never quotes an item's text.

| Tracker method | Does | Today's `gh` call |
|---|---|---|
| `me()` | The signed-in identity the loop acts as | `api user` |
| `ready()` | Open items carrying the ready marker, oldest first, each with number, title, body, markers, assignees | `issue list --label ready` |
| `blocked()` | Open items carrying the blocked marker | `issue list --label blocked` |
| `children(number)` | An epic's or feature's child items, in the tracker's order | `api .../sub_issues` |
| `state(number)` | `open` or `closed` | `issue view --json state` |
| `mark(number, add=(), remove=())` | Add and remove markers | `issue edit --add-label/--remove-label` |
| `comment(number, text)` | Comment on an item | `issue comment` |
| `fields(number)` | The custom fields `loop.json` names, read-only, as name and text | (new) |

| CodeHost method | Does | Today's `gh` call |
|---|---|---|
| `open_pr(branch)` | The open pull request for a branch, or None | `pr list --head` |
| `create_pr(base, branch, title, body, item)` | Open one, linked to the item; its link | `pr create` |
| `pr_state(link)` | open, merged or closed, the head commit, when it closed | `pr view --json state,headRefOid,closedAt` |
| `protection(base)` | Whether the base requires a pull request and a check | `check_setup.py`'s `gh api .../protection` |

**Choosing them.** `loop.json` sets `"tracker"` and `"code_host"`, both
`"github"` by default. Any other name loads `scripts/adapters/<name>.py`, which
an extension places, and the loop refuses to start, naming the setting, if
there's no such file (Q1).

**Azure DevOps.**
- **Markers:** the tags `loop-ready` and `loop-blocked`, so any process
  template and board layout works.
- **Order:** an epic's or feature's children come in backlog order (Q2).
- **Ticket text:** a work item's HTML description becomes text, as Sanvio
  Factory's `azure_devops.py` already does.
- **Custom fields:** the ones `loop.json` names under `"fields"`, such as
  `Custom.AcceptanceNotes`, are appended to the ticket the agents read under a
  heading marking them as the tracker's text (Q3).
- **Pull requests:** opened in Azure Repos, linked to the work item, never
  completed.
- **Sign-in:** a token from `az account get-access-token` when one is needed.
  Entra ID decides who can do what, so SSO and conditional access apply as the
  organisation set them. The identity sees only the projects its admin granted.

## Requirements

| ID | Pattern | Requirement |
|---|---|---|
| REQ-001 | Ubiquitous | `scripts/loop.py` shall make no `gh` call and name no host. Every tracker action goes through a Tracker adapter and every pull request action through a CodeHost adapter. |
| REQ-002 | Ubiquitous | The core shall define the two interfaces and `AdapterError` in `scripts/adapters/__init__.py`, standard library only. |
| REQ-003 | Ubiquitous | The core shall ship `scripts/adapters/github.py`, doing through `gh` exactly what the loop does today, and use it when `tracker` and `code_host` are unset or `"github"`. |
| REQ-004 | Unwanted | If `tracker` or `code_host` names an adapter with no file in `scripts/adapters/`, or one missing a method, then the loop shall refuse to start and name the setting. |
| REQ-005 | Ubiquitous | Markers shall be named by `ready_label` and `blocked_label`, defaulting to `loop-ready` and `loop-blocked`, whatever the tracker calls them. |
| REQ-006 | Ubiquitous | `children(number)` shall return child items in the tracker's own order, and the loop shall work them one at a time as it works GitHub sub-issues today (SPEC-005). |
| REQ-007 | Optional | Where `loop.json` names `fields`, the tracker shall return those fields' text for an item, and the loop shall add them to the ticket under a heading that marks them as the tracker's text. |
| REQ-008 | Ubiquitous | `check_setup.py` shall check sign-in and the base branch's protection through the configured adapters. |
| REQ-009 | Ubiquitous | The `azure-devops` extension shall supply a Tracker and a CodeHost for Azure Boards and Azure Repos on dev.azure.com, from the standard library, signed in by a short-lived token from `az`, and keeping none. |
| REQ-010 | Unwanted | If an adapter fails, then the loop shall log one line naming the action and the adapter, never an item's text, and behave as it does today when `gh` fails at that step. |
| REQ-011 | Ubiquitous | With no `tracker`, `code_host` or `fields` set, the loop's existing tests shall pass unchanged against the GitHub adapter. |

## Acceptance Criteria

| ID | Requirements | Criterion | Check |
|---|---|---|---|
| AC-001 | REQ-001 | `scripts/loop.py` has no `gh` and no `github.com` | `tests/test_adapters.py` |
| AC-002 | REQ-003, REQ-011 | The whole suite passes with the GitHub adapter and its stand-in `gh` | `python3 -m unittest discover -s tests` |
| AC-003 | REQ-004 | An unknown adapter name, and one missing a method, each stop the loop, naming the setting | `tests/test_adapters.py` |
| AC-004 | REQ-002, REQ-006, REQ-007 | A stand-in adapter in a test drives the loop end to end: ready item, epic children in order, fields in the ticket, a pull request | `tests/test_adapters.py` |
| AC-005 | REQ-009 | The `azure-devops` adapters' tests pass against a recorded REST stand-in, with no network | the extension's tests |
| AC-006 | REQ-009, REQ-005, REQ-006 | One real work item, then a feature's three children, worked end to end in an Azure DevOps sandbox project, each to an Azure Repos pull request | a sandbox |

## Security Requirements

| ID | Requirement |
|---|---|
| SEC-001 | No adapter keeps a token on disk or in a log. The Azure DevOps adapter takes one from `az` when it needs it. |
| SEC-002 | An adapter's error, and every comment the loop writes, carries no item text or field value. |
| SEC-003 | Custom fields reach an agent only under a heading marking them as the tracker's text. They are never put into a command line. |
| SEC-004 | The identity the loop signs in as sees only the projects its admin granted. The adapter doesn't widen that. |

## Constraints

- `scripts/loop.py` stays under SPEC-001's 1,500 lines, and standard library only.
- The adapters are standard library only.

## Dependencies

- SPEC-003 (extensions), SPEC-005 (epics in order, stop on block).
- Sanvio Factory's SPEC-011 and `scripts/azure_devops.py`, the source of the
  Azure DevOps client, its HTML-to-text and its `az` sign-in.

## Open Questions

- [ ] Q1. **How an adapter is loaded.** (a) A Python module,
  `scripts/adapters/<name>.py`, that an extension places and the loop imports;
  (b) a separate command speaking JSON on stdin and stdout, in any language.
  Recommended: (a). It's simplest, and the extension is reviewed code placed by
  a pull request.
- [ ] Q2. **The order of an Azure DevOps feature's children.** (a) Backlog order
  (the board's stack rank), as the team sees it; (b) by ID. Recommended: (a).
- [ ] Q3. **Custom fields.** (a) Read-only, the ones `loop.json` lists, added
  to the ticket under their own heading; (b) every field on the work item.
  Recommended: (a). A field nobody chose shouldn't reach a prompt.
- [ ] Q4. **Two adapters or one.** (a) A tracker and a code host chosen
  separately, so Azure Boards can drive code on GitHub; (b) one platform
  setting. Recommended: (a). It costs nothing extra in the interface.
- [ ] Q5. **Where the Azure DevOps adapter's code comes from.** It ports Sanvio
  Factory's `scripts/azure_devops.py` into the public, MIT
  `sanvio-factory-extensions`, and that code carries no licence today.
  (a) Release it under MIT there; (b) write it again from the REST
  documentation. Recommended: (a). It's Sanvio's own code; this is your call.
