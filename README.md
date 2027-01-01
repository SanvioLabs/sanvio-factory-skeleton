# Sanvio Factory Skeleton

Built and maintained by [Sanvio Labs](https://sanviolabs.com).

Ideas in, product out. You label an issue
`loop-ready`. An agent plans it, a second agent builds it in a checkout of its
own, the loop runs your tests itself, a third agent that never edits reviews
the diff, and a pull request comes out for you to decide on. It never merges.

Two layers do that. The harness is what one agent session works inside: the
rules it reads, the procedures it follows, the checks that stop it, and the
reviewer it hands work to. The factory is everything between sessions: the
queue of issues, the loop that works them, and the checks between a pull
request and a merge. The model is the engine. The harness holds one run to
your rules, and the factory turns many runs into pull requests you review.

Everything else Sanvio Factory does comes as extensions you switch on at a
version you pin, each as a pull request you review. Workflows is the first:
[Extensions](#extensions).

**On this page:** [Set up](#set-up) · [Where things live](#where-things-live) · [Where something new goes](#where-something-new-goes) · [One file, every tool](#one-file-every-tool) · [Rules versus enforcement](#rules-versus-enforcement) · [Gates](#gates-done-is-a-scripts-call) · [The loop](#the-loop) · [The flywheel](#the-flywheel-and-the-loop-that-improves-it) · [Extensions](#extensions) · [Updates](#updates) · [Support](#support) · [Licence](#licence)

![scripts/loop.py takes issue #12 through five steps. Discover picks the loop-ready issue and writes ticket.md. Shape: a fresh agent writes plan.md. Build: another fresh agent makes the change in a worktree outside the clone. Validate: the script runs the tests and a second agent reads the diff; round 1 fails with review FIX, so it goes back to Build. Round 2 passes the tests and the review says PASS. Scale opens a pull request that closes #12 and doesn't merge it, and what went wrong goes to lessons.md. Each step writes one line to .loop/loop.log as it happens.](docs/one-issue-through-the-loop.png)

[Watch it animated](https://docs.sanviolabs.com/media/skeleton/one-issue-through-the-loop.gif) (GIF, 46 seconds)

## Set up

New here? [Start here](docs/start-here.md) has the line to give your coding agent, and a route
for people who don't write code. The steps by hand below assume a release with the
`factory` launcher. Check the release's [own setup guide](https://github.com/SanvioLabs/sanvio-factory-skeleton/blob/main/INSTALL.md)
first. If your release lacks the launcher, follow that guide throughout.
For a preview use [Trying the next version early](#trying-the-next-version-early)
in a separate folder instead.

The loop pushes branches and opens pull requests on `origin`, so your factory
needs a GitHub repo of its own that you can push to. Copy this one into a private
repo you own:

```bash
git clone https://github.com/SanvioLabs/sanvio-factory-skeleton.git my-factory && cd my-factory
gh repo create <you>/my-factory --private
git remote rename origin upstream
git remote add origin https://github.com/<you>/my-factory.git
git push -u origin main
gh repo set-default <you>/my-factory
gh label create loop-ready && gh label create loop-blocked
./factory check
```

**Keep it private.** Your company notes and settings end up in it. That's why
this is a clone and not a fork: on GitHub, a fork of a public repo stays public.

This repo stays on as `upstream`, so a new version is a `git fetch upstream`
away. `set-default` matters: without it `gh` could read this repo's issues, and
open pull requests here, instead of in yours.

Fork it instead if you're happy for your factory to be public, or want to send
changes back here:

```bash
gh repo fork SanvioLabs/sanvio-factory-skeleton --clone --fork-name my-factory && cd my-factory
gh repo set-default <you>/my-factory
gh repo edit --enable-issues
gh label create loop-ready && gh label create loop-blocked
./factory check
```

A fork starts with issues off, and GitHub runs none of its workflows until you
open its **Actions** tab once and turn them on. The setup check fails on the first
and asks for CI on `main`, which needs the second.

`./factory` on its own lists everything you can run, and
`./factory <command> --help` says more about one. It's a thin launcher for the
Python files in [`scripts/`](scripts/), which you can still run by their paths.

This much works the factory's own issues. To work issues in a code repo of
yours, turn on the `projects` extension ([Extensions](#extensions)):
[`INSTALL.md`](INSTALL.md) has every step, for you or your agent.

The labels are the ones the loop reads and writes. The setup check fails, with
the fix, when `gh` is signed out, your agent's command isn't installed, `origin`
can't be reached, lacks `main` or is still this repo, or `loop-ready` is missing.
It also asks for `main` to require CI before a merge; it names the setting when
it's off, and says so when your GitHub plan doesn't offer that for a private repo.

The hook in [`.githooks/`](.githooks/), which stops a commit holding a credential file or key
and runs any gates you add, is off by default; CI runs it over every file on
each pull request either way. To check commits on your machine too, see
[*Turning on the pre-commit hook*](#turning-on-the-pre-commit-hook).

To keep a log of the sessions you hold with the agent yourself, not only the
loop's, run `./factory sessions on` ([*Logging*](#logging)).

You need Python 3.9 or newer, `git`, the GitHub CLI signed in
(`gh auth login`), and an agent to do the work: Claude Code's `claude` CLI,
signed in, or Codex ([*Using Codex*](#using-codex)). No packages. CI runs the tests on
Linux, macOS and Windows.

On Windows, a command installed as a `.cmd` file, such as `claude` installed
with npm, has to be named with its extension in `loop.json`
(`"agent": "claude.cmd -p --permission-mode acceptEdits"`): Windows only
finds a bare name when it's an `.exe`.

In PowerShell and Git Bash, type `./factory`. In Command Prompt, type `factory`.
PowerShell can't pass every character through it: a link or text holding `&`,
`|`, `^`, `%` or a double quote can arrive cut short or changed, and Windows may
try to run what follows an `&` or a `|`. Give that text to the script itself,
such as `py -3 scripts\voice.py --ask 'your text'`.

## Where things live

The harness holds the method. Everything else is reached where it lives.

![Where things live. The harness holds the method; everything else stays where its owner keeps it. On the left, your factory on disk: my-factory/ holds AGENTS.md, steering/, skills/, gates/ and agents/, the method, tracked in the harness and shared with everyone who uses it. company/ is a clone of your-org/company, holding COMPANY.md (who you are) and DATA.md (where your systems are). projects/ holds billing/ and website/, each a clone of a repo your org owns, keeping its own access and history. DATA.md points to systems you run, such as Confluence, Google Drive, Jira and your CRM, reached through a connector (MCP). A cloned repo and a connector are the same idea: read where it lives, under its owner's access, never copied in.](docs/where-things-live.png)

| Where | What | How the agent reaches it |
|---|---|---|
| In the harness | Rules, skills, gates, reviewers | Tracked here, in this repo |
| In a repo you own | `company/`, [`projects/`](projects/) | Cloned in, under that repo's own access control |
| In a system you run | Wikis, drives, trackers, CRMs | A connector or MCP server, listed in `company/DATA.md`. Read where it lives, never copied in |

Every session reads `company/COMPANY.md` (who the company is) and
`company/DATA.md` (where its data lives) before company work, because
[`AGENTS.md`](AGENTS.md) says so. Both stay on your machine until you choose
otherwise: [`company/README.md`](company/README.md) has how to share them with a team, or
clone a company repo in their place.

Inside this repo:

| Folder | Holds |
|---|---|
| [`AGENTS.md`](AGENTS.md) | The rules every session works under. [`CLAUDE.md`](CLAUDE.md) imports it for Claude Code |
| [`steering/`](steering/) | Standing guidance, one topic per file |
| [`skills/`](skills/) | Procedures the agent follows step by step |
| [`agents/`](agents/) | Second readers that report and never edit |
| [`gates/`](gates/) | Scripts that block work that isn't ready |
| [`company/`](company/) | Who the agent works for. Yours, and gitignored |
| [`projects/`](projects/) | Your code repos, each its own clone. Gitignored |
| [`scripts/`](scripts/) | The loop, the setup check and the extensions command |
| [`extensions/`](extensions/) | The extensions `add` knows by name. What's on is in [`factory.json`](factory.json) |
| [`CATALOG.md`](CATALOG.md) | Everything you can switch on: the core skills and every extension, with totals |
| [`tests/`](tests/) | Tests for the loop, the setup check and your gates |
| [`docs/`](docs/) | Specs and longer write-ups |

Each folder has a README that says what goes in it and how to add your own.

## Where something new goes

Each thing has one home. Start at the top of the list and stop at the first
that fits: the higher it is, the harder it is for the agent to skip.

![Seven examples drop down seven questions, one stopping at each, hardest for the agent to skip first: code goes to your code repo in projects/, a check a script can make goes to gates/ and runs in the hook and CI, a step in a job goes in that job's skill, the company to company/COMPANY.md, where things live to company/DATA.md, a topic to its steering file, and anything else to AGENTS.md.](docs/where-it-goes.png)

[Watch it animated](https://docs.sanviolabs.com/media/skeleton/where-it-goes.gif) (GIF, 49 seconds)

| If it's | It goes in |
|---|---|
| Code | Your code repo, cloned into [`projects/`](projects/) |
| A check a script can make, that must always hold | A gate in [`gates/`](gates/), run by the hook and CI |
| One step in a job the agent does | That job's skill, `skills/<job>/SKILL.md` |
| About your company | `company/COMPANY.md` |
| Where something lives, or how to reach it | `company/DATA.md` |
| How you work on one topic | That topic's file in [`steering/`](steering/) |
| Anything else | [`AGENTS.md`](AGENTS.md), the rules for every session |

A second copy of a rule is worse than none. It drifts, and it still reads as
the rule.

## One file, every tool

[`AGENTS.md`](AGENTS.md) is the real file, and each tool is pointed at it:

| Tool | Reads | Here |
|---|---|---|
| Codex, and any tool that reads `AGENTS.md` | [`AGENTS.md`](AGENTS.md) | The real file |
| Claude Code | [`CLAUDE.md`](CLAUDE.md) | `@AGENTS.md`, plus one warning for a session started in the wrong folder |
| OpenCode | [`AGENTS.md`](AGENTS.md), [`opencode.json`](opencode.json) | The real file, plus the steering file its `@` line names, which OpenCode doesn't load by itself. It also keeps OpenCode from sharing sessions online |

Skills and agents work the same way: the real file lives in [`skills/`](skills/) or
[`agents/`](agents/), and [`AGENTS.md`](AGENTS.md) names it so every tool can find it. For a
tool that reads its own file, make that file a one-line pointer to
[`AGENTS.md`](AGENTS.md), never a copy.

## Rules versus enforcement

[`AGENTS.md`](AGENTS.md) and [`steering/`](steering/) are context. The agent reads them and usually
follows them. The hook and CI are enforcement: they run whatever the agent
decided. Anything you'd hate to get wrong belongs in the second.

| What the agent reads, and can skip | What checks the agent |
|---|---|
| [`AGENTS.md`](AGENTS.md), the rules for every session | [`scripts/check_setup.py`](scripts/check_setup.py), which says when the hook or CI is off |
| [`steering/`](steering/), guidance by topic | [`.githooks/pre-commit`](.githooks/pre-commit), which blocks a commit holding a credential file, an AWS access key ID or a private key (nothing wider), and runs the gates you add to it |
| [`skills/`](skills/), step-by-step procedures | [CI](.github/workflows/ci.yml), which blocks a merge once its check is required |

## Gates: done is a script's call

A gate is a script that fails when work isn't ready. It turns "done" from
something the agent says into something a script checks: no placeholder left
in, every section filled, every total adding up. This skeleton ships with no
gate of its own, because a gate belongs to a job. [`gates/README.md`](gates/README.md) has how
to write one.

One gate runs in three places, and each catches what the one before missed.
The job's skill runs it as its last step, so the agent fixes what it names
before you see the work. That's the cheapest catch, but an agent can skip a
step. The hook runs it on every commit from any tool, unless the hook is off
in that clone or someone uses `--no-verify`. CI runs it on every pull request and every push to `main` and `staging`, and
once it's a required check, it's the one nobody can skip.

A check earns a gate when a script can decide it, missing it costs more than
checking it, and it has to hold even when the agent decides otherwise.
Anything that needs judgement goes to the reviewer in
[`agents/reviewer.md`](agents/reviewer.md) instead. Never edit a gate to make work pass. Fix
the work.

## The loop

```bash
./factory run --dry-run    # which issue it would take, and nothing else
./factory run --once       # take one issue
./factory run              # keep taking issues, and wait for more, until stopped
./factory stop             # end at the next step
tail -f .loop/loop.log     # watch it
```

One issue is one turn of five steps:

| Step | What happens |
|---|---|
| Discover | Takes the lowest-numbered open issue labelled `loop-ready` that isn't blocked, someone else's, or waiting for another issue ([*Issues that wait for others*](#issues-that-wait-for-others)), taking one labelled `loop-next` first ([*Putting an issue first*](#putting-an-issue-first)). For an epic, its next sub-issue ([*Epics*](#epics)) |
| Shape | A fresh agent writes the smallest plan that would count as done |
| Build | A fresh agent makes the change in a git worktree in `~/.sanvio-loop/`, outside this clone |
| Validate | The loop runs your tests itself, then a fresh agent reads the plan, the diff and the test output and ends with `VERDICT: PASS` or `VERDICT: FIX` |
| Scale | On a pass, it opens a pull request. With GitHub Issues and GitHub, merging into the default branch closes the issue. What went wrong goes to `.loop/lessons.md`, where the `learn` skill turns a repeated mistake into a rule |

A round passes only when the configured tests pass **and** the reviewer
exits 0 with PASS. Failed tests, FIX or a missing verdict after a successful
reviewer exit send the change back to Build. After `max_rounds` failures the
loop labels the issue `loop-blocked` and moves on unless `stop_on_block` is
`true` (below). The files from the run are in `.loop/issue-N/`.

The reviewer gets the whole change. Over 100,000 characters, or if Git can't
show it, the loop blocks the issue before the review and says so. Split the
issue, or keep generated files out of the change.

Tests that run past `test_timeout` fail the round like any other failure. The
next build gets what they printed before they were stopped.

If the reviewer times out or exits nonzero, the loop blocks the issue right
away, even if the reviewer printed PASS. There's no verdict, so
`post:validate` doesn't run. Check `review-error.txt` in the issue's folder on
the machine that ran the loop. The next completed review replaces it with
`review.md`.

Two rounds in a row in which the builder changes nothing end the issue as
blocked, since more would cost the same and end the same. The first of the two is
still tested and reviewed. What the builder said is in `build.md`, in the
issue's folder on that machine.

### Issues that wait for others

Mark an issue as blocked by another on GitHub (*Relationships* on its page), and
the loop leaves it until every issue it's blocked by is closed. So you can label
a whole set `loop-ready` at once, and their blockers set the order. One `WAIT`
line names the blockers still open, and other ready issues go meanwhile. An
epic's blockers hold all of it, and a sub-issue's hold its epic at that point.

A closed blocker counts as done whatever it was closed for, so check that its
work was merged if that matters. Two issues that block each other both wait, and
their `WAIT` lines name each other. If GitHub can't say what blocks an issue, the
loop logs an `ERROR` line and leaves it. This is for GitHub Issues. On Azure
Boards or Jira, use an epic.

### Putting an issue first

Add `loop-next` to an issue that's already `loop-ready`, and the loop takes it
before the others, lowest number first if several have it. It never interrupts
the issue under way, and a blocked issue, someone else's or one waiting for
another still waits. The loop takes `loop-next` off when it picks the issue; a
dry run leaves it on. On an epic it stays on until the epic is done, so the
epic keeps going first. The label is optional: make it with
`gh label create loop-next`, or rename it with `next_label` in `loop.json`.

### Epics

Label an issue that has GitHub sub-issues `loop-ready`, and the loop
works its sub-issues one at a time, in the order the epic lists them, each to
a pull request of its own. The sub-issues need no label. It takes the first one
still open, and nothing after it until that one is closed, so a sub-issue
waiting on its pull request's merge, blocked, or assigned to someone else holds
the epic, with one `WAIT` line saying which. Meanwhile other ready issues still
go. Once every sub-issue is closed, the loop takes `loop-ready` off the epic and
says so on it.

Before each pick, the loop removes the checkout and local branch of every
issue whose pull request was merged or closed, so `~/.sanvio-loop/` doesn't
fill up. It keeps one with changes nobody committed, or with commits its pull
request doesn't have, since those may be yours, and logs a `KEPT` line saying
why.

Before spending an agent round on a fresh branch, the loop checks origin.
If origin still has the issue branch, review its commits first. To resume
that work, restore the local branch from the reviewed tip and requeue the
issue. To start separately, use another issue number. The loop never
force-pushes over the retained branch.

### Stopping it

`stop` ends the loop at the next step: the plan, build, test run
or review under way finishes, and nothing after it starts, so no pull request
opens. The issue keeps its label, and the next run plans it again on the same
branch, with every round already committed still there. Ctrl-C, closing the
terminal or a `kill` end it at once, and the agent or test command it was
waiting on ends with it, along with anything that started. A run that dies
outright, from `kill -9` or a power cut, can't do that, so it records the
agent it's running in `.loop/child`. The next run ends that agent first, if it's
still the same process, so nothing keeps editing the checkout. The issue keeps
its label and is taken again, from its branch's last commit: the edits that
run left uncommitted are discarded, and the log says so. A checkout an issue
that ended cleanly left behind keeps any change you made in it.

Settings go in a `loop.json` at the root. Every key is optional:

| Key | Default |
|---|---|
| `agent` | `claude -p --permission-mode acceptEdits` |
| `reader_agent` | `claude -p` |
| `test_command` | `python3 -m unittest discover -s tests`. Empty (`""`) skips the tests |
| `base` | `main`. The branch every round is built from |
| `ready_label`, `blocked_label` | `loop-ready`, `loop-blocked` |
| `next_label` | `loop-next`. A ready issue with it goes first ([*Putting an issue first*](#putting-an-issue-first)) |
| `poll_seconds` | `60`. How long `./factory run` waits before looking again when nothing is ready |
| `worktree_dir` | `~/.sanvio-loop/<your factory's folder name>`. Where each issue's checkout goes |
| `max_rounds` | `5` |
| `max_issue_cost_usd` | `0` (no budget) |
| `cost` | none. The extension that estimates what a session cost when its agent doesn't say, such as `usage` ([*Set a budget*](#set-a-budget)) |
| `stop_on_unknown_cost` | `false`. `true`, with a budget, blocks an issue whose agent's cost can't be known |
| `agent_timeout`, `test_timeout` | `1800` seconds each |
| `egress_allow` | none. Hosts the container may reach besides GitHub and the agent's API ([*In a container*](#in-a-container)) |
| `pre_commit` | `false`. `true` makes the setup check require the pre-commit hook |
| `stop_on_block` | `false`. `true` takes no issue while any open issue is blocked |
| `log_level` | `info`. The lowest level logged: `debug`, `info`, `warn` or `error` ([*Logging*](#logging)) |
| `log_sessions` | `false`. `true` logs ordinary sessions too. Set it with `./factory sessions on` ([*Logging*](#logging)) |
| `hooks` | none. Your own commands before, beside and after the loop's steps ([*Hooks*](#hooks)) |

### Skipping the tests

Set `"test_command": ""` to start before your project
has tests, or while they're too slow to run every round. A round then passes
on the reviewer alone. The log says `tests skipped`, `status.json` says
`skipped`, and the pull request and the issue comment both say the change is
untested. The setup check warns while it's empty. Tests stay on by default.

### Turning on the pre-commit hook

It's off by default, so a first run isn't
held up by it, and CI runs the same hook over every tracked file on each pull
request and push, so a credential file or a failing gate is still caught
before a merge. To catch it before a commit too, run
`git config core.hooksPath .githooks`, and set `"pre_commit": true` so the setup
check fails on a clone that forgot to. Only `true` requires it. Git won't run
the hook unless you point it there, and the setting doesn't travel with a
clone.

### Stopping at a blocked issue

With `"stop_on_block": true`, the loop takes
no issue while any open issue carries `loop-blocked`, and logs one `WAIT` line
naming it. Use it when any failure should stop everything. When only some
issues depend on others, mark those as blocked instead
([*Issues that wait for others*](#issues-that-wait-for-others)), and the rest go on. Take the label off once it's fixed, and the loop goes on.

If the loop tries to block an issue and the tracker can't confirm the label
changes, the loop exits with code 1 even with `stop_on_block` off. Otherwise it
could pick the same issue again and spend more. Follow the advice in
`.loop/loop.log`, check the issue's labels and restart the loop.

### Logging

The loop writes one line for each event to `.loop/loop.log` and to the
terminal: time, level, issue, step, detail.

```
2026-12-24T10:15:02 INFO #12 BUILD round 1 done 3 files
2026-12-24T10:17:40 WARN #12 BLOCKED still failing after 5 rounds, see .loop/issue-12/
2026-12-24T10:17:41 ERROR #12 could not comment on the issue: HTTP 403
```

Set the lowest level you want with `"log_level"` in `loop.json`:

| Level | Adds |
|---|---|
| `error` | Something failed: a label, a comment, a setting it can't use |
| `warn` | Something needs a look: an issue was blocked, the loop was stopped, a hook failed |
| `info` | Each step as it finishes. The default |
| `debug` | Each step as it starts, and each command it runs, with its exit code and time |

For one run, use `./factory run --log-level debug`, or set
`SANVIO_LOG_LEVEL`. The flag wins over the variable, and the variable over
`loop.json`. `debug` never adds a prompt, an agent's output or a command's
arguments. A hook that fails is logged with its command, so keep keys out of
`hooks`: use environment variables. Extensions that run the loop, such as
`projects`, follow the same setting.

**Ordinary sessions.** The loop's log covers the loop. To log the sessions where
you talk to the agent yourself, turn it on once in each clone:

```bash
./factory sessions on     # from the next session you start
./factory sessions show   # the last ten: how long, messages, files changed, failures
./factory sessions off
```

`sessions show` adds up the intervals from each start to its end,
excluding gaps between sessions with the same ID. When an end is
missing, the interval counts only to the last event observed before the
next start. If log filtering removes all starts, the duration is unknown.
Use your provider's records for billing.

Session events go to `.loop/sessions.log`, at the same `log_level`, with the start of the
session's id in place of an issue:

```
2026-12-24T10:15:02 INFO 3f9c21ab ASKED a message of 214 characters
2026-12-24T10:15:31 INFO 3f9c21ab CHANGED docs/setup.md
2026-12-24T10:15:40 WARN 3f9c21ab FAILED Bash after 1.2s
2026-12-24T10:16:12 INFO 3f9c21ab ANSWERED a reply of 890 characters
```

It never holds what anyone typed or was told, a command, an error's text or a
file's contents. It does hold the paths of files changed in the factory. The
log stays on your machine. `on` also sets `"log_sessions": true` in
`loop.json`; commit that and the setup check asks each teammate to turn it on
too. If you log other people's sessions, tell them. Claude Code only, for now.

### Hooks

Run your own commands before (`pre`), beside (`during`) and after
(`post`) the whole loop and each of its steps, without editing `loop.py`. Each
entry in `hooks` says when, and what to run:

```json
"hooks": [
  {"at": "during:loop",  "run": "./scripts/alive.sh", "every": 60},
  {"at": "pre:scale",    "run": "./scripts/scan.sh", "on_fail": "block"},
  {"at": "post:issue",   "run": "python3 scripts/export.py --file metrics.jsonl"},
  {"at": "post:pr",      "run": "python3 scripts/export.py --file metrics.jsonl"}
]
```

| Point | `pre` | `during` | `post` |
|---|---|---|---|
| `loop` | Before anything | While the loop runs, idle or not | It ended, or was interrupted |
| `discover` | Before each look for an issue | While it looks | It looked; `issue` is what it took, or `null` |
| `issue` | An issue is picked | While it's worked | It ended: a pull request, blocked or skipped |
| `shape` | Before the plan | While it's written | The plan is saved |
| `build` | Before each round's build | While the agent builds | The round is committed |
| `validate` | Before the tests | While the tests and review run | The verdict is in |
| `scale` | Before the push | While the pull request is opened | It's open |
| `pr` | | | It was merged or closed |

- **What it's told:** one JSON object on stdin, with the same keys at every
  point: `v` (the format's version, `1`), `at`, `time`, `repo`, `issue`, `round`, `outcome`, `tests`, `review`,
  `cost_usd`, `cost_estimated` (whether any of that is an estimate), `minutes`, `pr`, `pr_closed_at`,
  `folder` and `checkout`, the last two being paths. `cost_usd` and `minutes` include runs of the issue that were
  stopped or cut off before this one. Never the issue's text or anything an agent wrote.
- **When it fails:** one `WARN` line, its output in `hooks.txt` in the issue's
  folder, or in `.loop/` outside an issue, and the loop goes on. With
  `"on_fail": "block"`, on a `pre` hook or `post:validate`, the step doesn't
  happen: the issue is blocked, or, before `discover`, no issue is taken until
  it passes, or, before `loop`, the loop doesn't start.
- **When it finds something to fix:** a `post:validate` hook with
  `"on_fail": "fix"` can send the round back. It exits 3 and prints what's
  wrong, the builder gets that in the next round, and the issue blocks after
  `max_rounds`. Any other failure, or a timeout, means it couldn't look, and
  blocks the issue right away. What it printed stays in `findings.txt` in the
  issue's folder until a round passes, and is never posted or put in a lesson.
- **How long it has:** `timeout` seconds, 60 unless you say, and no limit for a `during`
  hook without `every`. A `during` hook is
  ended when its step ends, and `every` starts it again that many seconds after
  it finishes.
- A `post` hook runs only when its step finished. An edit a hook makes to the
  checkout before the tests is thrown away unless it's made at `pre:build`,
  where the round's commit takes it in.

**A hook runs as you**, from the factory's root, outside the agent's limits,
with your files and sign-ins. The loop reads `hooks` once, when it starts, from
the clone it runs in, so an agent's change to them does nothing until you merge
it and start the loop again. `run --dry-run` lists them and runs none.

### Hooks from an extension

An extension can offer a hook. Adding the extension leaves it off, and you turn
it on when you want it:

```bash
./factory hooks                      # every hook that's on, whose it is, and those on offer
./factory hooks on review-replies    # shows what would run, when, and what a failure does, then asks
./factory hooks off review-replies
```

`on` adds the entry to `loop.json` on this machine, so do it on the one that runs
the loop, then stop the loop and start it again. It applies to every repo the
loop works, except a project with `hooks` of its own under `projects` in
`loop.json`: those replace the factory's, and `on` names it. If an update changes a hook, the one you approved keeps running until
you say yes to the new one. `./factory remove` turns an extension's hooks off
right away, before its pull request is merged. Hooks you wrote yourself are
listed and never changed.

`{python}` at the start of `run` stands for the Python that runs the loop, so the
same `loop.json` works on every machine. An entry that starts with it and runs an
extension's script is one `./factory hooks` looks after, even if you've edited
it: `off` and `remove` take it out, and print it as they do. To keep one of your
own out of that, start it with `python3`.

### How much an extension does alone

An extension that acts by itself, such as `review-replies`, has a mode:

| Mode | What it does |
|---|---|
| `report` | Reads, and tells you what it would work on |
| `strict` | Waits for your yes, typed at a terminal, before each step. A second model has to pass the work too |
| `ask` | Does the work here, then waits for your yes before anything is pushed or posted. The default |
| `warn` | Goes on alone, and waits when one of its rules says you should look |
| `auto` | Never waits. What it can't finish it drops, and logs why |

```bash
./factory mode                         # each extension that has modes, and the one it's in
./factory mode review-replies          # what each does there
./factory mode review-replies warn     # moving toward auto asks first
```

The extension's script keeps to the mode. None of the five merges. The mode is in
`loop.json`, on this machine, and counts from the extension's next run.

`auto` and `strict` never send a change to a **guarded file**, and `warn` leaves it
for you: secrets, sign-in code, whatever builds or deploys, and the factory's own
settings, all told by their path. Add yours in `loop.json`:
`"guarded": ["billing/**"]`.

**`strict` isolates nothing.** It adds your yes and a second review. An extension
still runs as you.

### Metrics

[`scripts/export.py`](scripts/export.py) is a hook that sends the event on: `--file`
appends a JSON line, and `--url https://... --token-env METRICS_TOKEN` POSTs it,
with that variable's value as a bearer token. At `post:issue` it gives one
record for each issue the loop finishes, and at `post:pr` another once its pull
request is merged or closed, with GitHub's time for that in `pr_closed_at`. The
loop looks for merges before each issue it takes, and each `poll_seconds` while
it waits, so one made while no loop runs is recorded at the next run. To count
issues, count the `post:issue` records. A URL must be `https`, or `http` to
`127.0.0.1` or `localhost`. A send that fails isn't tried again.

### What each session used

When an agent session ends, a failed or timed-out one included, the loop adds a
line to `.loop/usage.jsonl` for each model it used: tokens in, read from the
cache, written to it and out, the dollars when the agent gives them, and which
issue, round and step it was for. `null` means the agent didn't say. No prompt,
reply, path or command goes in, and nothing sends the file anywhere.

Claude Code's numbers come from its own result, and Codex's from the session file
it keeps on your machine, opened only for the session the loop just ran. Any other
agent leaves a line of `null`s. `./factory add usage`, then `./factory usage`, adds the
lines up and estimates the dollars where an agent gives none. Lines are dropped after 90 days, or
`SANVIO_KEEP_DAYS`, and none while `SANVIO_HOLD` is `on`. A project's are in
`.loop/projects/<name>/`.

### Trackers and code hosts

The loop never calls GitHub itself. It asks a
tracker for its work (ready items, blocked ones, what each waits for, an epic's children, labels,
comments) and a code host for pull requests, both through
[`scripts/adapters/repo/`](scripts/adapters/repo/). `loop.json`'s `"tracker"` and `"code_host"` name
them, `"github"` by default, so nothing changes on GitHub. Another name loads
`scripts/adapters/repo/<name>.py`, which an extension places, such as
`azure-devops` for Azure Boards and Azure Repos, or `jira` for Jira Cloud; the two can differ, so Azure
Boards can drive code on GitHub. When the adapters differ, the pull request
names the tracker and item (for example, `azure-devops item 12`). It leaves
closing the item to your tracker workflow.

A tracker with custom fields can add the ones
you choose to the ticket the agents read, read-only, under their own heading:
`"fields": ["Custom.AcceptanceNotes"]`. GitHub issues have none, so `fields`
is refused there.

### The gateway

[`scripts/gateway.py`](scripts/gateway.py) opens and closes each run of a named job, such as
an extension's workflow, so none runs twice at once and each leaves a line in a
log. The loop doesn't use it for its own issues, and nothing runs it until
something calls it. [`docs/gateway.md`](docs/gateway.md) has how.

### Using Codex

Any command that takes the prompt on stdin works. For
Codex, set `"agent": "codex exec --sandbox workspace-write -"` and
`"reader_agent": "codex exec --sandbox read-only -"`. Checked end to end on
codex-cli 0.177.4: plan, build, tests, review and pull request. An agent's
reply is what it prints on stdout; Codex prints its whole session on stderr,
and the loop keeps that in `.loop/issue-N/<agent>.stderr.txt`. Codex reports
no cost, so a budget needs the `usage` extension to estimate it ([*Set a budget*](#set-a-budget)).

### Using another tool

The `agents` extension runs other coding agents, and models on your own machine, with
their limits set. To write your own script for one, start the command with `{python}`:
`"agent": "{python} scripts/my_agent.py"` runs this factory's own copy of the script, in
the issue's checkout, on any machine. A copy inside the checkout never runs, since the
agent could have changed it.

### Set a budget

`max_issue_cost_usd` sets a threshold for what one issue's agents cost. Each
time the loop takes the issue, the total starts at zero. If the total goes over
the budget, the loop blocks the next build or review in that run. One session
can take you over budget. If that's the final review, a passing change can
still get a pull request.

The loop reads Claude's cost from its JSON output. Codex reports none. To have
the budget count it, `./factory add usage` and set `"cost": "usage"` in
`loop.json`: the loop then estimates each session from its tokens, at the
provider's standard API prices, and says the total is estimated. On a
subscription that isn't a bill, but it still limits the work.

A session with no cost and no estimate isn't counted, and the log says so once
per issue. Set `"stop_on_unknown_cost": true` to block the issue instead.

Label only issues you wrote or have read. A ticket is an instruction to an
agent that runs without anyone watching. The `loop-control` skill checks one
before it goes on.

### In a container

[`.devcontainer/`](.devcontainer/) holds a Linux image with Python,
git, the GitHub CLI and Claude Code, which builds with `docker build` alone and
runs on Docker Desktop for Windows as well as macOS and Linux. At start it
limits outbound traffic to GitHub, the agent's API and any hosts you list in
`loop.json`'s `egress_allow` (your package registries, say), checks the limit
holds, and won't run the loop if it can't. Open the folder in VS Code's Dev
Containers, or run the loop headless and let it exit:

```bash
docker build -t my-factory .devcontainer
docker run --rm --cap-add=NET_ADMIN --cap-add=NET_RAW -v "${PWD}:/workspace" -e LOOP_MODE=once -e GH_TOKEN -e ANTHROPIC_API_KEY my-factory
```

Both lines work as they are in PowerShell too, braces included.

`LOOP_MODE` is `run` (until stopped), `once`, `issue:12`, or `shell`. Sign-ins
come from the environment, never the image: `GH_TOKEN` for `gh` and git, and
`ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` for Claude Code.

**Your first run on Windows.** Do [*Set up*](#set-up) first, so the folder is your own
factory, with a GitHub repo you can push to. Keep it under your user folder, such
as `C:\Users\<you>\my-factory`, and not in `C:\Windows\System32`, where a
PowerShell opened as administrator starts. Label a small issue `loop-ready`, then
in PowerShell, from that folder, with Docker Desktop running:

```powershell
docker build -t my-factory .devcontainer
claude setup-token    # prints a token from your Claude plan, for the next line
$env:CLAUDE_CODE_OAUTH_TOKEN = Read-Host "Claude token"
$env:GH_TOKEN = gh auth token
docker run --rm --cap-add=NET_ADMIN --cap-add=NET_RAW -v "${PWD}:/workspace" -e LOOP_MODE=once -e GH_TOKEN -e CLAUDE_CODE_OAUTH_TOKEN my-factory
```

Both tokens last as long as that PowerShell window does. With an API key, set
`ANTHROPIC_API_KEY` instead of the Claude token and name it on the last line. The
GitHub token reaches every repo you can, so once you run the loop regularly, use a
fine-grained one for this repo alone.

The container says it checked its network limits, works one issue, opens a pull
request and exits. Before `2027.01`, that check also printed
`curl: (7) Failed to connect to example.com`, which means the limits work. With
`LOOP_MODE=shell` you get a prompt, `loop@...:/workspace$`, and no loop: `exit`
leaves it.

For Azure DevOps, put the `azure-devops` extension and its `loop.json` settings in
your clone first ([*Trackers and code hosts*](#trackers-and-code-hosts)). The container then also
allows Azure DevOps and Microsoft's sign-in, and signs `az` in as a service
principal:

```bash
docker run --rm --cap-add=NET_ADMIN --cap-add=NET_RAW -v "${PWD}:/workspace" -e LOOP_MODE=once -e AZURE_TENANT_ID -e AZURE_CLIENT_ID -e AZURE_CLIENT_SECRET -e ANTHROPIC_API_KEY my-factory
```

It needs Basic access to the organisation and the permissions the extension's
page lists. For a certificate, mount the file and set
`AZURE_CLIENT_CERTIFICATE_PATH` instead of the secret. If the sign-in fails, the
loop doesn't start. The loop and its agents never get the secret in their
environment, but `az` keeps its sign-in in the container's home folder, where an
agent could read it, so give the principal this project only. A team on GitHub
alone can leave the Azure CLI, about 700 MB, out of the image with
`docker build --build-arg AZURE_CLI=no`.

Commits carry the name and email set in your clone (`git config user.name`), or
`factory loop` when it has none. [`.gitattributes`](.gitattributes) keeps LF line endings in a Windows checkout, since git in the
container would call every CRLF file modified; a clone from before
2026-12-21 needs cloning again to pick that up. The container exits with the loop's code. It keeps your machine's
credentials and network out; it doesn't limit what runs inside it among the
hosts it allows, and it can read and change the shared workspace. The list of
hosts is read once, at the start, so restart the container after you change
`egress_allow`. An agent can change `loop.json` in a shared workspace too, for the
next start, so mount a clone you use for nothing else and check that file.

### In a Docker Sandbox

[Docker Sandboxes](https://docs.docker.com/ai/sandboxes/) (`sbx`)
run an agent in a small virtual machine of its own, behind Docker's own list of
allowed hosts. It needs a Docker sign-in and hardware virtualization, so check
it's allowed on a virtual desktop. The container above needs only Docker. From
your clone, for Azure DevOps:

```bash
sbx login
sbx secret set anthropic
sbx create --name my-factory claude .
sbx policy allow network management.azure.com:443 --sandbox my-factory
sbx exec -u root my-factory bash .devcontainer/sandbox-setup.sh
sbx exec -it my-factory az login --service-principal --username <client id> --tenant <tenant id> --allow-no-subscriptions
sbx exec my-factory python3 scripts/loop.py run --once
```

`az login` asks for the secret. The fourth line is needed because `az` calls
that host as it signs in and Docker's list leaves it out. Azure DevOps and
Microsoft's sign-in are on the list already. The setup script adds `az` and
git's credential for Azure Repos. `az` keeps its sign-in inside the sandbox,
where the agent could read it, so give the principal this project only.
`sbx rm my-factory` deletes the sandbox and the sign-in with it.

If `git` or `curl` in the sandbox says a certificate can't be verified, your
antivirus or your network is inspecting traffic with a root certificate of its
own. Your machine trusts it and the sandbox doesn't. Ask whoever runs it for
that certificate, save it in your clone as `root-ca.crt`, don't commit it, and
run this before the setup script:

```bash
sbx exec -u root my-factory sh -c "cp root-ca.crt /usr/local/share/ca-certificates/ && update-ca-certificates"
```

### Where to run it

Run one loop for each repo. The loop's lock covers its own clone, so a second
loop on another machine can build the same issue, and its push is then refused:
you pay for the run, and an issue that has a good pull request gets labelled
`loop-blocked`.

The loop runs your tests, on code an agent just wrote,
as the user you start it as, with that user's `gh` login, SSH keys and any
cloud credentials. A hostile issue can get code onto that path. Run the loop
in a container, a VM or a user of its own that holds only a token scoped to
the factory's repo, and let only people you trust apply `loop-ready`
(triage rights or above).

## The flywheel, and the loop that improves it

Each issue is one turn of the flywheel: Discover, Shape, Build, Validate and
Scale, each ending at a gate, and what one turn learns starts the next.
[`steering/operating.md`](steering/operating.md) has how the agent acts in each phase.

![The main loop. Five phases on a wheel: Discover, Shape, Build, Validate, Scale. Each gate between them lights as the work passes and shows the question it asks, and the last gate starts turn two.](docs/main-loop.png)

[Watch it animated](https://docs.sanviolabs.com/media/skeleton/main-loop.gif) (GIF, 33 seconds)

What makes the wheel better is the smallest loop inside it: **mistake to
rule**. When the agent gets something wrong, don't just fix the output. Write
the rule that stops it happening again, dated, in the file that governs it:
[`AGENTS.md`](AGENTS.md), a skill, or a gate if it has to hold. Say "learn from that"
and the [`learn`](skills/learn/SKILL.md) skill writes it. A correction you only said out loud
hasn't happened, because the next session never heard it. The loop feeds this
too: what went wrong in each turn goes to `.loop/lessons.md`, and `learn` turns
a repeated mistake into a rule.

![In session 1 the agent pushes to main. You say "learn from that", and the rule is written into AGENTS.md with the date. Session 2 starts with fresh context, reads AGENTS.md, and opens a pull request instead.](docs/mistake-to-rule.png)

[Watch it animated](https://docs.sanviolabs.com/media/skeleton/mistake-to-rule.gif) (GIF, 29 seconds)

## Extensions

An extension adds a capability, such as running and building workflows, from
another git repo: its skills, scripts, docs, tests and an optional pack of
ready-made items. One command turns it on and one takes it out, and each opens
a pull request you read and merge, so nothing reaches your factory unreviewed.

```bash
./factory add workflows --dry-run   # what it would write
./factory add workflows             # opens the pull request; on Azure Repos, links to where you open it
./factory list
./factory update workflows          # moves the pin, as a pull request
./factory remove workflows          # takes out exactly what it placed
```

![Two paths, both ending in a pull request you merge. add or update: you name the extension, scripts/extensions.py fetches it and its pack from any git repo at a full commit into a temporary repo that nothing runs from, and checks the pin, the paths and any overwrite. A bad pin, path or overwrite is refused with nothing changed; otherwise it opens a pull request that copies the files in. remove: it reads factory.json, downloads nothing, and opens a pull request that deletes only what the extension placed. You read and merge either pull request, and only then is factory.json updated with the pin and each file's hash.](docs/extensions.png)

Each source is pinned to a full commit, never a branch, and fetched with no
checkout, so none of its hooks or scripts run. [`factory.json`](factory.json)
records every file an extension placed, with its hash. A file you've changed
since is yours: `update` and `remove` leave it and say so, and `remove
--drop-adapted` takes it too. `remove` never touches a file the extension
didn't place, and it's refused while another extension needs this one. The
loop never reads `factory.json` and works the same with no extensions on.

A plain `./factory add <name>` downloads the small release file GitHub keeps
for the extension's latest release, installs the commit it names, and uses the
branch as before when there's none; `--from`, `--ref`, `--dry-run`, `update`
and `remove` never ask for it. GitHub counts those downloads in public, and
nothing is sent to Sanvio Labs: the request carries no token, name or detail
of your factory.

When something an extension or its pack brings has `hooks` of its own, the pull
request lists each one, since a hook is a command that runs as you.

An extension can bring a command of its own, such as `./factory voice`. It
works once the extension's pull request is merged, and `./factory` then lists it.

To write your own, `./factory new <name>` makes the starter files and
`./factory try <name>` runs it before you push it.
[`extensions/README.md`](extensions/README.md) has the steps.

These extensions are listed so far. `workflows` runs and builds workflows, from
[Sanvio Factory](https://github.com/SanvioLabs/sanvio-factory). The others are from
[Sanvio Factory extensions](https://github.com/SanvioLabs/sanvio-factory-extensions). `projects` runs the loop on your other
code repos, cloned under [`projects/`](projects/), with your factory's rules in every
prompt. `azure-devops` runs it on Azure Boards and Azure Repos, signed in
through `az login` with your organisation's own Microsoft Entra ID ([*Trackers
and code hosts*](#trackers-and-code-hosts)). `jira` takes the loop's work from a
Jira Cloud project, with your code on GitHub. `discovery` shows a team where the factory could help,
in a report with draft tickets. `evals` tests whether the loop's reviewer
still catches bad work. `findings` turns a scanner's report into
a few tickets, and scans again before a fix's pull request opens.
`security-review` has a second reviewer look for ways to attack each change.
`aws-code-review` has AWS's Security Agent scan each change, and
`aws-well-architected-review` checks a system against AWS's Well-Architected questions.
`agents` builds with other coding agents, or a model on your own machine.
`open-factory` writes your factory out in the
[Open Factory Spec](https://github.com/warpdotdev/open-factory-spec)'s format, or brings one in.
`review-replies` answers review comments on the
loop's pull requests. `pqc` finds cryptography a quantum computer would break.
`tickets` has your agent split a spec into tickets the loop can work in order.
`usage` adds up what your agents used and about what it cost.
`voice` lets you ask the factory what it's doing, out loud.
`monitor` opens a page that shows what the loop is doing and what waits for you.
It can start or stop the loop when you say yes.
[`extensions/known.json`](extensions/known.json) lists the extensions `add`
finds by name. For any other, name its repo and folder: `add <name> --from
https://... --path <folder>`. [SPEC-003](docs/specs/003-extensions/SPEC.md)
has the design. [`CATALOG.md`](CATALOG.md) lists every extension and skill
in one place, with what each turns on and the command that does it.

## Updates

Your factory shares the skeleton's history, as a fork or a clone of it, so
taking a new version is an ordinary git merge, opened as a pull request you
review and merge like any other. A new version reaches `main` on the last
Tuesday of each month, tagged with its number, such as `2027.01` (an urgent
fix between them is `2027.01.1`), and the
[Releases page](https://github.com/SanvioLabs/sanvio-factory-skeleton/releases)
says what it changes.

Stop the loop and wait for it to exit. Begin with a clean checkout
(`git status --short` prints nothing). Check that `origin` is your factory
and `upstream` points to the Sanvio skeleton. For the reviewer security
fix, follow the [2026.12.4 update and review checks](docs/release-2026.12.4.md).

If `git remote -v` shows no `upstream`, add the skeleton once, and keep `gh`
on your own repo, since it prefers a remote called `upstream`:

```bash
git remote add upstream https://github.com/SanvioLabs/sanvio-factory-skeleton.git
gh repo set-default <you>/<your-factory>
```

Check `gh repo set-default --view` names your own factory. Replace
`2027.01` with a published tag and `main` with your base branch throughout.
Stop on any error and resolve conflicts before testing or pushing. On
Azure Repos skip the `gh` steps and open the pull request there.

```bash
git fetch origin
git fetch upstream tag 2027.01
git switch -c update/2027.01 origin/main
git merge --no-edit refs/tags/2027.01
python3 -m unittest discover -s tests
git push -u origin update/2027.01
gh pr create --base main --fill
```

Git keeps your changes. Where you and the skeleton changed the same lines, the
merge stops on a conflict: keep yours, take ours or combine them, then
`git add` the file and `git commit`. [`CHANGELOG.md`](CHANGELOG.md) keeps both sides by itself
once your factory has this version's `.gitattributes`. Before that, keep both by hand. Each entry's **Do:** line says what a version
asks of you, so read them before you merge the pull request. A version holds
every one before it, so you can skip a month but not part of one. The loop
never takes an update by itself, and extensions update on their own, with
`./factory update <name>`.

**Wait for a person to review and merge the pull request.** Then update
the clean checkout that actually runs the loop. If it's on another machine,
fetch the tag there too.

```bash
git switch main
git pull --ff-only origin main
git merge-base --is-ancestor refs/tags/2027.01 HEAD
python3 -m unittest discover -s tests
```

The ancestry check exits 0 for a normal merge. For a squash or backport,
verify the fixes in the code and their regression tests directly. Restart
from the updated checkout only after the checks pass.

If your factory started from a copy of the files rather than a clone, git sees
no shared history. Add `--allow-unrelated-histories` to the first merge, and
expect a conflict in every file you changed; merges after that are ordinary.

### Trying the next version early

What's merged to `staging` goes out in the next release, which is cut from it
a week before it ships, and the top of its [`CHANGELOG.md`](https://github.com/SanvioLabs/sanvio-factory-skeleton/blob/staging/CHANGELOG.md)
says what's coming. To try it before it reaches `main`, merge it into a branch
of your own in a second working copy, so your factory's `main` and the loop
running on it stay as they are:

```bash
git fetch upstream staging
git worktree add -b try/next ../my-factory-next origin/main
cd ../my-factory-next
git merge upstream/staging
./factory check && python3 -m unittest discover -s tests
```

Read the changes there against your own rules and gates. The loop always
builds from your `main`, so to watch it work on what's coming, use a throwaway
factory instead (*No factory yet?*, below). `staging` passes CI on Linux, macOS and Windows, but it has no
release notes and no support, and what's on it can still change before the
release. Don't merge `try/next` into your `main`: take the release when it's
tagged, as above. That merge brings the whole release, so a conflict you
settled here comes up again there. Until the release, name the branch for every
extension too, `projects` included: `./factory add projects --ref staging`. Found a problem? Open an
issue, and say it's on `staging`. When you're done, `git worktree remove ../my-factory-next` and
`git branch -D try/next`.

No factory yet, or want to watch the loop on what's coming? Start a throwaway one from `staging` instead of `main`, in a
private repo of its own:

```bash
gh repo create my-factory-next --private
git clone -b staging https://github.com/SanvioLabs/sanvio-factory-skeleton.git my-factory-next && cd my-factory-next
git switch -c main
git remote rename origin upstream
git remote add origin https://github.com/<you>/my-factory-next.git && git push -u origin main
gh repo set-default <you>/my-factory-next
gh label create loop-ready && gh label create loop-blocked
./factory check
```

Open an issue there with a small change, label it `loop-ready`, and run
`./factory run --once`. To pick up what lands on `staging` later, run
`git fetch upstream` and merge `upstream/staging` again. Delete the repo when you're done.

## Support

Best effort, with no service level. A new version reaches `main` on the last
Tuesday of each month, and an urgent fix as soon as it's ready; older versions
get none.

### Get help

- **A question:** ask in [Q&A](https://github.com/SanvioLabs/sanvio-factory-skeleton/discussions/categories/q-a).
  Say what you ran, what you expected and what happened. It's public, so leave
  out keys, customers' details and anything private.
- **Something broken:** open [an issue](https://github.com/SanvioLabs/sanvio-factory-skeleton/issues).
- **A security problem:** report it privately, as [`SECURITY.md`](SECURITY.md) says.

Opening a pull request? Send it to `staging`.

### Get updates

- **By email or on GitHub:** choose **Watch > Custom** at the top of the repo.
  *Releases* tells you about each new version, and *Discussions* about every
  announcement and question.
- **In your own Slack:** add Slack's [RSS app](https://slack.com/help/articles/218688467-Add-RSS-feeds-to-Slack),
  then send this in the channel you want. It posts each new version there.

  ```text
  /feed subscribe https://github.com/SanvioLabs/sanvio-factory-skeleton/releases.atom
  ```

The [Releases page](https://github.com/SanvioLabs/sanvio-factory-skeleton/releases)
says what each version changes, and [Coming next](https://docs.sanviolabs.com/skeleton/coming-next/)
what the next one brings.

## Licence

MIT ([`LICENSE`](LICENSE)). A part that ever comes from elsewhere keeps its own
licence, and its folder says which.
