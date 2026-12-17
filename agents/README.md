# Agents

A second reader for finished work. An agent here reads and reports; it never
edits, so it can't quietly fix what it was meant to find.

| Agent | Reads for |
|---|---|
| [`reviewer.md`](reviewer.md) | What the person who receives the work would find unclear, wrong or over-promised |

The loop has its own reviewer built in: a fresh agent session that reads the
plan, the diff and the test output and ends with `VERDICT: PASS` or
`VERDICT: FIX`. It never shares a session with the agent that built the
change.

Add a reviewer for a particular job as `agents/<job>-reviewer.md`: who
receives the work, what they need from it, and what counts as a problem.
