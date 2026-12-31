# Steering

Standing guidance the agent reads, one topic per file. Steering shapes what the
agent does; it can't stop it. A rule that has to hold even when the agent
decides otherwise belongs in a gate ([`gates/`](../gates/)).

| File | Read when |
|---|---|
| [`operating.md`](operating.md) | Every session. [`AGENTS.md`](../AGENTS.md) loads it |

Add a file per topic as you need one: how you write, how you test, how you
deploy, what data may go where. Give it a row here with the moment it applies,
and if it applies to every session, an `@steering/<file>.md` line in
[`AGENTS.md`](../AGENTS.md). OpenCode doesn't follow that line, so if you use it, add the
file to `instructions` in [`opencode.json`](../opencode.json) too.
