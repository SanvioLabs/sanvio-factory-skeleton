# Sanvio Factory Skeleton

Built and maintained by [Sanvio Labs](https://sanviolabs.com).

The smallest Sanvio Factory that still does the job. You label an issue
`loop-ready`. An agent plans it, a second agent builds it in a checkout of its
own, the loop runs your tests itself, a third agent that never edits reviews
the diff, and a pull request comes out for you to decide on. It never merges.

Everything else Sanvio Factory does (more projects at once, dashboards, evals,
other trackers, workflows) is meant to come as extensions you switch on at a
version you pin. That part is still being designed:
[`docs/specs/001-skeleton/SPEC.md`](docs/specs/001-skeleton/SPEC.md).

## Set up

```bash
git clone <this repo> my-factory && cd my-factory
git config core.hooksPath .githooks
python3 scripts/check_setup.py
```

Don't skip the middle line. Git won't run the hook in [`.githooks/`](.githooks/) unless you
point it there, the setting doesn't travel with a clone, and without it every
check in the hook silently does nothing.

You need Python 3.9 or newer, `git`, and the GitHub CLI signed in
(`gh auth login`). No packages. CI runs the tests on Linux, macOS and Windows.

On Windows, a command installed as a `.cmd` file, such as `claude` installed
with npm, has to be named with its extension in `loop.json`
(`"agent": "claude.cmd -p --permission-mode acceptEdits"`): Windows only
finds a bare name when it's an `.exe`.

## Where things live

| Folder | Holds |
|---|---|
| [`AGENTS.md`](AGENTS.md) | The rules every session works under. [`CLAUDE.md`](CLAUDE.md) imports it for Claude Code |
| [`steering/`](steering/) | Standing guidance, one topic per file |
| [`skills/`](skills/) | Procedures the agent follows step by step |
| [`agents/`](agents/) | Second readers that report and never edit |
| [`gates/`](gates/) | Scripts that block work that isn't ready |
| [`company/`](company/) | Who the agent works for. Yours, and gitignored |
| [`projects/`](projects/) | Your code repos, each its own clone. Gitignored |
| [`scripts/`](scripts/) | The loop and the setup check |
| [`tests/`](tests/) | Tests for the loop, the setup check and your gates |
| [`docs/`](docs/) | Specs and longer write-ups |

Each folder has a README that says what goes in it and how to add your own.

## The loop

```bash
python3 scripts/loop.py run --dry-run    # which issue it would take, and nothing else
python3 scripts/loop.py run --once       # take one issue
python3 scripts/loop.py run              # keep taking issues until none are ready
python3 scripts/loop.py stop             # end at the next step
tail -f .loop/loop.log                   # watch it
```

One issue is one turn of five steps:

| Step | What happens |
|---|---|
| Discover | Takes the lowest-numbered open issue labelled `loop-ready` that isn't blocked or someone else's |
| Shape | A fresh agent writes the smallest plan that would count as done |
| Build | A fresh agent makes the change in a git worktree in `~/.sanvio-loop/`, outside this clone |
| Validate | The loop runs your tests itself, then a fresh agent reads the plan, the diff and the test output and ends with `VERDICT: PASS` or `VERDICT: FIX` |
| Scale | On a pass, it opens a pull request that closes the issue. What went wrong goes to `.loop/lessons.md`, where the `learn` skill turns a repeated mistake into a rule |

A round passes only when the tests pass **and** the reviewer says PASS. After
`max_rounds` failures the issue is labelled `loop:blocked` and the loop moves
on. Everything a round produced is in `.loop/issue-N/`.

Settings go in a `loop.json` at the root. Every key is optional:

| Key | Default |
|---|---|
| `agent` | `claude -p --permission-mode acceptEdits` |
| `reader_agent` | `claude -p` |
| `test_command` | `python3 -m unittest discover -s tests`. Empty (`""`) skips the tests |
| `base` | `main` |
| `max_rounds` | `5` |
| `max_issue_cost_usd` | `0` (no budget) |
| `agent_timeout`, `test_timeout` | `1800` seconds each |

**Skipping the tests.** Set `"test_command": ""` to start before your project
has tests, or while they're too slow to run every round. A round then passes
on the reviewer alone. The log says `tests skipped`, `status.json` says
`skipped`, and the pull request and the issue comment both say the change is
untested. The setup check warns while it's empty. Tests stay on by default.

**Set a budget.** `max_issue_cost_usd` is the most one issue may spend, added
up from what each agent reports. It's checked before each agent starts, so an
issue can go over by one agent's spend, and then it's blocked. Claude reports
its cost: the loop asks it for JSON output to read it. An agent that reports
none counts as $0, and the log says so once per issue.

Label only issues you wrote or have read. A ticket is an instruction to an
agent that runs without anyone watching. The `loop-control` skill checks one
before it goes on.

## Licence

MIT ([`LICENSE`](LICENSE)). Parts that came from elsewhere keep their own
licence, and their folder says which.
