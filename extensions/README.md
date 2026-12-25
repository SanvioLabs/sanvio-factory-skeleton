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

## Making your own

```bash
./factory new hello --about "Say hello to someone"   # the starter files, in projects/my-extensions/hello
./factory try hello                                  # check it, and run its tests
./factory try hello hello Pat                        # run its hello command, giving it Pat
```

`new` makes an `extension.json`, a script and a test. Extensions live in a git
repo of their own, so a bare name goes in `projects/my-extensions/`, which `new`
makes a repo the first time. To put it elsewhere, give a folder:
`./factory new ../our-extensions/hello`.

`try` runs what's on your disk now, committed or not. It checks everything `add`
would refuse, then works in a throwaway copy of your factory, so nothing in the
factory changes. The copy has your factory's files and `loop.json`, but no git
history, `.loop/` or `projects/`. The script is still your code, running as you,
in the folder you're in, so it can change files it's told to.

When it works, push its repo and turn it on like any other. `try` prints the
line: `./factory add hello --from https://github.com/you/my-extensions --path hello`.
`add` takes only `https` repos, so everyone with your factory gets the same files.
After that, `./factory update hello` brings each change you push.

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

## Offering a hook

An extension can also offer a hook for the loop (*Hooks* in the
[README](../README.md)):

```json
"hooks": {
  "check": {"at": "pre:scale", "script": "scripts/notes.py", "args": ["check"], "timeout": 300,
            "on_fail": "block", "help": "Check the notes before each pull request opens"}
}
```

It's off until a person runs `./factory hooks on <name>`, which shows them what
you wrote here. Say in `help` what it does that they'd want to know, such as
posting to GitHub. `every`, `timeout` and `on_fail` work as they do in
`loop.json`. The script is one your extension places, and an argument can hold
letters, digits and `. _ / = : -`.

If it can't work without a setting, name that and say what goes there, and `on`
refuses until `loop.json` has it:
`"needs": {"notes.folder": "Name the folder your notes are in"}`.

**An agent never turns a hook on by itself.** It shows the person what
`./factory hooks on <name>` prints, waits for their yes, and only then adds
`--yes`.

## Having modes

If yours pushes, posts or files anything without a person, give it modes, so they
can say how much it does alone. Name those it has, `ask` among them, with a line
on what it does in each. The [README](../README.md) (*How much an extension does
alone*) says what the five mean:

```json
"modes": {"ask": "Drafts the note and waits for you to post it",
          "warn": "Posts it, but leaves it for you when a link in it is dead"}
```

Your script then keeps to the one it's in. Read it once, as it starts:

```python
import loop, modes
settings = loop.load_config(ROOT)
mode, was_set = modes.current(settings, "notes", ROOT)   # raises modes.Refused: then do nothing
touched = modes.guarded(changed_paths, settings)         # those a person should see first
```

Decide with what the script can see, such as a failed test. Telling the agent
which mode it's in isn't keeping to it. **An agent never moves a mode toward
`auto` by itself**: it shows the person what `./factory mode` prints first, as
with a hook.
