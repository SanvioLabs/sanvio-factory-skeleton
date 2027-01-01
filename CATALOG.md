# Catalog

Everything this factory can switch on, in one place. The core below ships with
the factory. Each extension is one command away, and arrives as a pull request
you read and merge ([*Extensions*](README.md#extensions)).

**19 extensions available. 3 skills in the core, 11 more across the extensions, 14 in all.**

## Core

Shipped with no extension, in [`skills/`](skills/).

| Skill | Does |
|---|---|
| [`loop-control`](skills/loop-control/) | Puts a read issue on the loop, starts and stops it, and says what it did |
| [`orientation`](skills/orientation/) | Gets someone started: coding work to its first issue, or any other work from their rules to a checked first draft |
| [`learn`](skills/learn/) | Turns a mistake, or a choice that worked, into a rule, in the file that governs it |

## Extensions

The ones [`extensions/known.json`](extensions/known.json) names, so `add` finds
them by name. Each follows its source's branch until `add` pins the commit it
fetched. The source link shows everything an extension brings: skills, scripts,
docs and tests.

| Extension | Turns on | Skills | Source | Follows | Turn it on |
|---|---|---|---|---|---|
| `agents` | Have the loop build with OpenCode, Goose, GitHub Copilot CLI or Kiro, and plan and review with a model on your own machine, each held to its checkout | none | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/agents) | `main` | `./factory add agents` |
| `aws-code-review` | Keep the AWS Security Agent and AWS DevOps Agent on your factory's rules, and have the Security Agent scan each change before its pull request opens | none | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/aws-code-review) | `main` | `./factory add aws-code-review` |
| `aws-well-architected-review` | Review a system on AWS against the Well-Architected Framework's questions: what the code shows, what the team says, a source for every answer, and up to five draft tickets | `well-architected-review` | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/aws-well-architected-review) | `main` | `./factory add aws-well-architected-review` |
| `azure-devops` | Azure Boards as the loop's tracker and Azure Repos as its code host, signed in through az with your organisation's own Microsoft Entra ID | none | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/azure-devops) | `main` | `./factory add azure-devops` |
| `discovery` | A discovery session that shows a team where the factory could help: reads their repo and wiki, asks ten questions, and writes a sourced report with draft tickets | `discovery` | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/discovery) | `main` | `./factory add discovery` |
| `evals` | Test the loop's reviewer on changes whose right answer is known, and compare two models or before and after a change | none | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/evals) | `main` | `./factory add evals` |
| `findings` | Work down a scanner's report: pick what's real, draft a few tickets for the loop, and scan again before a fix's pull request opens | `fix-findings` | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/findings) | `main` | `./factory add findings` |
| `jira` | Jira Cloud as the loop's tracker, with your code on GitHub: labels queue a ticket, epics are worked child by child, and the loop never changes a ticket's status | none | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/jira) | `main` | `./factory add jira` |
| `kanban` | Keep one `kanban:` label on each GitHub ticket, Backlog, Ready, Building, Blocked, Review or Done, so a board in your tracker shows where the loop has it | none | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/kanban) | `main` | `./factory add kanban` |
| `monitor` | A page on your own machine that shows what the loop is doing and what waits on you, and puts issues on the loop, starts it and stops it when you say yes | none | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/monitor) | `main` | `./factory add monitor` |
| `open-factory` | Write your factory out in the Open Factory Spec's format, or read a factory in from it | none | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/open-factory) | `main` | `./factory add open-factory` |
| `pqc` | Review a repo's cryptography for what a quantum computer would break: an inventory, a ranked review with draft tickets, and a gate on new weak cryptography | `pqc-review` | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/pqc) | `main` | `./factory add pqc` |
| `projects` | Run the loop on each code repo cloned under projects/, with the factory's rules in every prompt and each project's state kept in the factory | none | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/projects) | `main` | `./factory add projects` |
| `review-replies` | Answer review comments on the loop's pull requests: an agent makes the change and drafts each reply, your tests and a second agent check them, and you send | `review-replies` | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/review-replies) | `main` | `./factory add review-replies` |
| `security-review` | Have a second reviewer read each change the way an attacker would, before its pull request opens, and send what it finds back to be fixed | none | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/security-review) | `main` | `./factory add security-review` |
| `tickets` | Ask your agent for a ticket from a rough idea, or for tickets for a spec: it drafts one, or one per phase under a parent the loop works in order, asks what it can't tell, and shows you before it creates any | `create-ticket` | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/tickets) | `main` | `./factory add tickets` |
| `usage` | See what the loop's agents and your own sessions used and about what it cost: by issue, step, agent, model, repo or day | none | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/usage) | `main` | `./factory add usage` |
| `voice` | Talk to the factory: a local page that listens, answers out loud, says when an issue ends, and starts or stops the loop | none | [sanvio-factory-extensions](https://github.com/SanvioLabs/sanvio-factory-extensions/tree/main/extensions/voice) | `main` | `./factory add voice` |
| `workflows` | Run, build and check workflows: one piece of work done the same way every time, drafted by an agent, checked by a script and a second reader, approved by a named person | `blueprint-workflow`, `build-workflow`, `check-workflow`, `run-workflow`, `workflow-updates` | [sanvio-factory](https://github.com/SanvioLabs/sanvio-factory/tree/main/extensions/workflows) | `main` | `./factory add workflows` |

## Keeping this page right

In the skeleton's own repo, `tests/test_catalog.py` fails when this page and `known.json` disagree about
which extensions exist, when a core skill folder has no row, or when a total
above doesn't match the rows. An extension's skills are written here by hand:
when an extension's source changes, check its row.
