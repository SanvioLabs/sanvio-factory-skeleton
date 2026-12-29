# Tests

```bash
python3 -m unittest discover -s tests
```

The loop's tests use a temporary git repo, a stand-in agent and a stand-in
`gh`, so they spend no tokens and touch no real issue. CI runs the same
command on every pull request. Add a test here for each gate you write.
A test that makes a git repo imports [`quiet_git.py`](quiet_git.py), so git's
own background upkeep isn't writing in a folder the test is removing.

`test_extensions.py` checks `scripts/extensions.py` the same way: local
repos through `file://` URLs and a stand-in `gh`, so nothing reaches the
network.

## Parallel runs

| File | Purpose |
|---|---|
| [parallel.py](parallel.py) | Optional process runner for this skeleton |
| [test_parallel.py](test_parallel.py) | Checks the runner against tiny passing, skipped, failed and interrupted suites |

From the root, try `python3 tests/parallel.py 2` or set `test_command` to
that command in `loop.json`. Choose 1 to 8 workers. Start with two and measure
on your machine. Each worker needs memory and may start other programs.
The default command above stays serial. Keep to it on Windows: some of these
tests fail there when others run beside them.

Workers share a read-only view of the same source by convention and get
separate temporary folders. Each discovers the suite in the same order and
runs every nth case. The parent checks the executed IDs against its own list.
Failures and missing results fail the command. A worker's OK covers only its
own cases. Check the final exit status. The loop can stop the whole group.

Use serial discovery if you add tests that depend on order, share writable
files, change the checkout, need a fixture to run just once across cases,
or rely on a custom suite runner. Parallel runs may repeat class and module
fixtures. Discovery must be stable with unique IDs.
