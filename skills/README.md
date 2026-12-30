# Skills

A skill is a procedure the agent follows step by step: one folder, one
`SKILL.md`, with a `name` and a `description` that says when it applies.
Claude Code, Codex, Kiro and Gemini CLI all read the same format.

| Skill | Does |
|---|---|
| [`loop-control/`](loop-control/) | Puts a read issue on the loop, starts and stops [`scripts/loop.py`](../scripts/loop.py), and says what it did |
| [`orientation/`](orientation/) | Gets someone started: coding work to its first issue, or any other piece of work from their rules to a checked first draft, with no GitHub |
| [`learn/`](learn/) | Turns a mistake, or a choice that worked, into a rule, in the one file that governs it |

[`CATALOG.md`](../CATALOG.md) lists these with every skill an extension adds.

Add your own as `skills/<name>/SKILL.md`, and a row in [`AGENTS.md`](../AGENTS.md)'s skills
table saying when to use it, and a row under *Core* in the catalog. A skill from somewhere else gets read before it's
added: it's an instruction to an agent.
