# Security

## Reporting a problem

Report a security problem privately through GitHub: on this repo's
**Security** tab, choose **Report a vulnerability**. Please don't open a
public issue for it.

Say what you found, how to reproduce it, and which commit you ran. Support is
best effort, with no service level, and fixes land on `main` only.

## What's in scope

The code in this repo: [`scripts/loop.py`](scripts/loop.py), [`scripts/extensions.py`](scripts/extensions.py), the hook in
[`.githooks/`](.githooks/) and the CI workflow. The agents the loop runs (Claude Code,
Codex) and GitHub itself are their makers' to fix.

## Running it safely

The loop runs an agent without anyone watching, then runs your tests on what
it wrote, as the user that started it. The README's *Where to run it* says how
to keep that contained: a container, a VM or a user of its own, a token scoped
to one repo, and `loop-ready` applied only by people you trust.
