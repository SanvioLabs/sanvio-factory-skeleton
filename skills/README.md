# Skills

A skill is a procedure the agent follows step by step: one folder, one
`SKILL.md`, with a `name` and a `description` that says when it applies.
Claude Code, Codex, Kiro and Gemini CLI all read the same format.

| Skill | Does |
|---|---|
| [`loop-control/`](loop-control/) | Puts a read issue on the loop, starts and stops [`scripts/loop.py`](../scripts/loop.py), and says what it did |
| [`learn/`](learn/) | Turns a mistake into a rule, in the one file that governs it |
| [`review-replies/`](review-replies/) | Answers the review comments on the loop's pull requests, and sends only on a yes. From the `review-replies` extension |

Add your own as `skills/<name>/SKILL.md`, and a row in [`AGENTS.md`](../AGENTS.md)'s skills
table saying when to use it. A skill from somewhere else gets read before it's
added: it's an instruction to an agent.
