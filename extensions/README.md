# Extensions

An extension is a set of skills, scripts, docs and tests from another git repo,
turned on with one command and taken out with another, each as a pull request.
[`scripts/extensions.py`](../scripts/extensions.py) does both, and
[`factory.json`](../factory.json) at the root records what each one placed.
[SPEC-003](../docs/specs/003-extensions/SPEC.md) has the design.

| File | Holds |
|---|---|
| [`known.json`](known.json) | The extensions `add` finds by name alone: each one's repo, its folder there, and the branch it follows. Public sources only |

To use a source that isn't listed here, name it: `add <name> --from <repo>
--path <folder>`.
