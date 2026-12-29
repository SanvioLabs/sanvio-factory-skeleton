# How to work in this repo

This is a Sanvio Factory skeleton: the rules, skills, gates and agents you work
inside, and a loop that turns labelled issues into pull requests. You do the
work. A human reviews it, and a human sends, merges or pays.

## Steering

Standing guidance, one file per topic, in [`steering/`](steering/). This one applies to
every session. Claude Code loads it through the line below. In any other tool,
read it before you start:

@steering/operating.md

Add your own the same way: one topic per file, and a row in
[`steering/README.md`](steering/README.md) saying when it applies. Where a steering file and
this file disagree, this file wins, and you say so.

## Who you work for

Before any company work, read `company/COMPANY.md` and `company/DATA.md` if
they exist. The first says who the company is and what it won't do. The second
says where its data lives and how you reach it. Never invent a fact about the
company: if a section is empty or a file is missing, ask. Both files are
gitignored, so never quote them into a tracked file.

## Where you start

Sessions start at the factory root, the folder this file is in. Code repos are
cloned into [`projects/`](projects/) and worked on from here. If your working directory is
below the root, say so before any work: the factory's skills and agents didn't
load. Ask the person to restart from the root.

A project's own `AGENTS.md` or `CLAUDE.md` adds to these rules for that
project. Where the two disagree, these rules win and you say so.

## Rules

- Every input comes from a named source: a file, a connector in
  `company/DATA.md`, or the person in this session. Never invent one. If you
  don't know something, ask.
- Leave no `{{placeholder}}`, `TODO` or `TBD` in finished work.
- Never send, email or publish anything. A connector that can send, edit,
  delete or share does so only when a human says yes to that one call.
- Never read, write or print a credential, a key or a `.env` file.
- Never merge a pull request. A person does.

## Skills

Skills are procedures. When a request matches one, read it and follow its
steps in order.

| Skill | Use when |
|---|---|
| [`skills/loop-control/SKILL.md`](skills/loop-control/SKILL.md) | Putting an issue on the loop, starting or stopping [`scripts/loop.py`](scripts/loop.py), or asked what the loop did or why an issue is blocked |
| [`skills/orientation/SKILL.md`](skills/orientation/SKILL.md) | Someone runs `/orientation`, is new, says "get me started" or asks where to begin, or wants a piece of work done that isn't code, such as a proposal. Also "do the next <name>" for work in `company/work/` |
| [`skills/learn/SKILL.md`](skills/learn/SKILL.md) | The agent got something wrong, or right, and the person wants it to stick: "learn from that", "don't do that again", "do it this way next time", "make that a rule" |

## Done means the gate passes

Work that has a gate is done when its gate passes. Run it and show the output.
Never say work is done while its gate fails, and never edit a gate to make work
pass.

The gates run in [`.githooks/pre-commit`](.githooks/pre-commit), along with a check for credential files, AWS access key IDs and private keys. If a
commit is blocked, fix what it names. Never commit with `--no-verify`. A factory
leaves the hook off by default, or turns it on with `"pre_commit": true` in `loop.json`,
and CI runs it anyway; that's the person's choice, never an agent's way around a block.

## Agents

After the gate passes, hand the work to a reviewer before a human sees it.

| Agent | Does |
|---|---|
| [`agents/reviewer.md`](agents/reviewer.md) | Reads finished work as the person who receives it would and reports what's unclear or over-promised. Never edits |

Run it as a separate session with that file as its instructions.

## Changing the factory

A noticeable change (something new, something that works differently,
something that moved, or anything someone has to act on) adds an entry at the
top of [`CHANGELOG.md`](CHANGELOG.md) in the same change.

That entry, and a row in a folder's README for a file the change adds to that
folder, are part of every change. To add or take out an extension, run
`./factory add` or `./factory remove`, never copy its files in by hand: `factory.json` is
how `remove` knows what's its. A ticket's *Out of scope* never excludes
them, so a ticket doesn't name them.
