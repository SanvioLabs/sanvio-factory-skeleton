# Projects

Your code repos live here, inside the factory, so every one of them works
under the same rules, skills and gates. Each folder is its own git clone. The
factory tracks nothing in this folder except this file.

```bash
cd projects
git clone <your repo>        # or several
cd ..                         # then start your agent from the factory root
```

## Start the agent at the factory root, not in the project

Then point it at the project: "in projects/billing, fix the failing test".

Claude Code started inside `projects/<repo>` reads the factory's
[`CLAUDE.md`](../CLAUDE.md) from the folder above, but not the [`AGENTS.md`](../AGENTS.md) that file
imports, and none of the factory's skills or agents. Nothing tells you so.
[`CLAUDE.md`](../CLAUDE.md) carries one warning outside the import for exactly this.

## Why `.ignore` is at the root

This folder is gitignored so the factory never commits your code. Search tools
skip gitignored folders, so [`.ignore`](../.ignore) tells them to look here anyway.

## Clone here, don't link

Put each project in this folder as a real clone, not a symbolic link to a
clone somewhere else. Search tools don't follow links: started at the root,
ripgrep, which Claude Code's Grep uses, finds nothing inside a linked project
unless it's given the project's path. And any rule that names a path in this
folder sees the link's real location instead.

If you want the repo at its old place too, turn it around: clone it here, and
put the link at the old place, pointing to this one.

## What each project keeps for itself

- **Its own instructions.** A project's own `AGENTS.md` or `CLAUDE.md` adds
  what's specific to it. It adds to the factory's rules and never loosens one.
- **Its own git hooks and CI.** The factory's [`.githooks/pre-commit`](../.githooks/pre-commit) doesn't
  run on a project's commits. Wire the project's own checks there.
- **Its own history.** Commit and push inside the project folder.
