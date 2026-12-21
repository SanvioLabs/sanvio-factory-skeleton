# Gates

A gate is a script that exits non-zero when work isn't ready. It checks what's
cheap to check and expensive to miss: an empty section, a placeholder left in,
a number that doesn't match its source.

Your gates go here, one per job: `gates/<job>_gate.py`.

- Standard library only, so it runs anywhere Python 3.9 does
- One `PASS` or `FAIL` line per file, and each problem named on its own line
- Exit 1 when anything fails, so the hook and CI can block on it
- With file paths, check those. With none, check every output the job has,
  which is how CI runs it
- A test in [`tests/`](../tests/) for each thing it checks

Then add a block to [`.githooks/pre-commit`](../.githooks/pre-commit) that runs it on the staged files it
covers, and a step to [`.github/workflows/ci.yml`](../.github/workflows/ci.yml).

The hook only runs after `git config core.hooksPath .githooks`, and it's off by
default (`"pre_commit": true` in `loop.json` makes the setup check require it). CI runs it
over every tracked file either way, and only blocks a merge if the branch
requires its check. Set both, and
[`scripts/check_setup.py`](../scripts/check_setup.py) tells you if either is missing.

Never edit a gate to make work pass. Fix the work.
