# What's new

Newest first. Each entry has a dated heading, what it adds, the files it
touched, and **Do:** what you need to do to take it.

Any noticeable change gets an entry at the top, in the same change: something
new, something that works differently, something that moved, or anything
someone has to act on.

## 2026-12-17 · The first skeleton

The folders, a README in each, the loop, a setup check, two skills, a reviewer
agent, the pre-commit hook and CI. The loop is the one-file version Sanvio
Factory shipped on 2026-10-09, with checkouts in `~/.sanvio-loop/`.

Files: everything.

**Do:** `git config core.hooksPath .githooks`, then `python3 scripts/check_setup.py`.
