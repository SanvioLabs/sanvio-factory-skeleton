# Extensions

An extension is a set of skills, scripts, docs and tests from another git repo,
turned on with one command and taken out with another, each as a pull request.
`./factory add` and `./factory remove` do it, and
[`factory.json`](../factory.json) at the root records what each one placed.
[SPEC-003](../docs/specs/003-extensions/SPEC.md) has the design.

| File | Holds |
|---|---|
| [`known.json`](known.json) | The extensions `add` finds by name alone: each one's repo, its folder there, the branch it follows, and the commands it brings to `./factory`. Public sources only |

To use a source that isn't listed here, name it: `add <name> --from <repo>
--path <folder>`.

## Bringing a command

An extension's `extension.json` can name commands, each run as
`./factory <name>` once it's on:

```json
"commands": {"notes": {"script": "scripts/notes.py", "help": "Take notes"}}
```

The script is a `.py` file in `scripts/` that the extension places. It gets what
the person typed after the name as its arguments, and its `--help` should say
what it does. A name is lowercase letters, digits and dashes. It can't be one
of the core's or another extension's, or `help`, `skill`, `status` or `version`.
