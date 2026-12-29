# Scripts

Standard library Python, 3.9 or newer. Each one runs on its own. A person types
[`./factory`](../factory) instead, which lists the ones meant for them.

| Script | Does |
|---|---|
| [`cli.py`](cli.py) | What [`../factory`](../factory) and [`../factory.cmd`](../factory.cmd) start: it finds a command's script, the core's or an extension's, and runs it. [SPEC-009](../docs/specs/009-factory-command/SPEC.md) has the design |
| [`loop.py`](loop.py) | The loop: takes a `loop-ready` issue to a pull request. [`README.md`](../README.md) (*The loop*) has how |
| [`logs.py`](logs.py) | The log's levels: debug, info, warn and error, and where the one to use comes from. `loop.py` imports it. Not run by itself. [`README.md`](../README.md) (*Logging*) has how |
| [`processes.py`](processes.py) | Whether a loop, or something it started, is still running: its lock, its PID and what ends it. `loop.py` imports it, and an extension asks `loop.running(folder)`. Not run by itself |
| [`sessions.py`](sessions.py) | Logs ordinary sessions, the ones you hold with the agent yourself, at the loop's log levels: `on`, `off`, `show`. Off by default. [`README.md`](../README.md) (*Logging*) has how |
| [`usage_records.py`](usage_records.py) | What each agent session used: a line for each model in `.loop/usage.jsonl`. `loop.py` imports it. Not run by itself. [`README.md`](../README.md) (*What each session used*) has how |
| [`adapters/`](adapters/) | What the loop talks to outside this repo, one kind per folder; `__init__.py` loads them. [`repo/`](adapters/repo/) is where the work comes from and its pull requests go: the tracker and code host interfaces, and `github.py`, the default. An extension can add another, such as `azure-devops`. [`cost/`](adapters/cost/) prices a session whose agent gave no dollars, and only an extension fills it. [`README.md`](../README.md) (*Trackers and code hosts*) has how |
| [`check_setup.py`](check_setup.py) | Says whether this clone is wired up: Python, `git` and the tracker's and code host's own tools, `gh` for GitHub, signed in and working on origin's repo with issues on, the commands your agents start with, that `origin` answers and has the base branch, the loop's labels, the hook path, `CLAUDE.md`'s import, session logging where it's asked for, every file an extension placed, and whether the base branch requires a pull request and a CI check |
| [`extensions.py`](extensions.py) | Turns an extension on, updates it or takes it out, each as a pull request: `add`, `update`, `remove`, `list`. [`README.md`](../README.md) (*Extensions*) has how |
| [`extension_hooks.py`](extension_hooks.py) | Shows the hooks your extensions offer and turns them on and off in `loop.json`: `./factory hooks`. [`README.md`](../README.md) (*Hooks from an extension*) has how |
| [`modes.py`](modes.py) | How much each extension may do without you, and which files are guarded: `./factory mode`. An extension's script imports it. [`README.md`](../README.md) (*How much an extension does alone*) has how |
| [`make_extension.py`](make_extension.py) | Starts an extension of your own and runs it before you push it: `./factory new` and `./factory try`. [`extensions/README.md`](../extensions/README.md) (*Making your own*) has how |
| [`hooks.py`](hooks.py) | Runs the hooks: the format, the order, the timeouts and what a failure does. `loop.py` imports it. Not run by itself. [`README.md`](../README.md) (*Hooks*) has how |
| [`gateway.py`](gateway.py) | One way in and one way out for a caller's jobs: `invoke` opens a request or refuses, `finish` closes it, one call-log line each. [`docs/gateway.md`](../docs/gateway.md) has how |
| [`export.py`](export.py) | A hook that sends the loop's events to a file or an HTTP endpoint, such as one metrics record per finished issue. [`README.md`](../README.md) (*Metrics*) has how |
