# Tests

```bash
python3 -m unittest discover -s tests
```

The loop's tests use a temporary git repo, a stand-in agent and a stand-in
`gh`, so they spend no tokens and touch no real issue. CI runs the same
command on every pull request. Add a test here for each gate you write.
