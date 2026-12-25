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
