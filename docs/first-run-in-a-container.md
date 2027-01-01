# Your first run in a container

The loop runs code an agent just wrote. In the container, that code can't reach
your other files or your network, only your factory's folder, GitHub and the
agent's API. These steps work one issue on GitHub, from Windows, macOS or Linux.

## Before you start

- **Docker Desktop**, running. On Linux, Docker alone is enough.
- **Your own factory.** Do [*Set up*](../README.md#set-up) first. The loop
  pushes branches and opens pull requests, so it needs a GitHub repo of yours and
  not a clone of this one.
- **The folder somewhere of yours**, such as `C:\Users\<you>\my-factory`. A
  PowerShell opened as administrator starts in `C:\Windows\System32`, which
  belongs to Windows, so don't clone there.
- **The GitHub CLI**, signed in with `gh auth login`.
- **Claude Code** on a paid Claude plan, or an Anthropic API key.
- **One small issue** in your factory's repo that you wrote, labelled `loop-ready`.

## Build the container

In a terminal, from your factory's folder:

```bash
docker build -t my-factory .devcontainer
```

The first build takes a few minutes. On GitHub, `--build-arg AZURE_CLI=no` leaves out
about 700 MB you don't need. Build again when you take a new version of the skeleton.

## Sign in

The container takes its sign-ins from your terminal, and they last until you close
it. `claude setup-token` prints a token from your Claude plan to paste at the next
line.

In PowerShell:

```powershell
claude setup-token
$env:CLAUDE_CODE_OAUTH_TOKEN = Read-Host "Claude token"
$env:GH_TOKEN = gh auth token
```

On macOS or Linux, where nothing shows as you paste:

```bash
claude setup-token
read -rs CLAUDE_CODE_OAUTH_TOKEN && export CLAUDE_CODE_OAUTH_TOKEN
export GH_TOKEN="$(gh auth token)"
```

With an API key, set `ANTHROPIC_API_KEY` the same way instead, and name it in place
of `CLAUDE_CODE_OAUTH_TOKEN` in the next command.

Don't share either token, or a screenshot that shows one. The agent in the container
can use both, and this GitHub token reaches every repo you can. Once you run the loop regularly, use a fine-grained one
for this repo alone.

## Run one issue

```bash
docker run --rm --cap-add=NET_ADMIN --cap-add=NET_RAW -v "${PWD}:/workspace" -e LOOP_MODE=once -e GH_TOKEN -e CLAUDE_CODE_OAUTH_TOKEN my-factory
```

The line is the same in PowerShell. The container checks its network limits, works
the issue, opens a pull request in your repo and exits. Read the pull request before
you merge it: the loop never merges.

To keep it working through issues until you stop it, use `LOOP_MODE=run`.

## What it prints

| You see | What it means |
|---|---|
| `init-firewall: checked: GitHub answers, and a host off the list is refused` | The network limits are on |
| `curl: (7) Failed to connect to example.com` | The same check passing, in versions before `2027.01`. The container tries a site it shouldn't reach, and can't |
| `outbound traffic limited to GitHub, the agent's API and 0 host(s) from egress_allow` | Normal. If your tests download packages, list those hosts in `egress_allow` in `loop.json`, then start the container again |
| `loop@...:/workspace$` | A prompt inside the container, from `LOOP_MODE=shell`. The loop isn't running. `exit` leaves it |
| `IDLE nothing ready` | No open issue is ready to take. Check the label, and that the issue isn't assigned to someone else |
| `start-loop: the egress allowlist couldn't be applied` | The command is missing `--cap-add=NET_ADMIN --cap-add=NET_RAW`, or the line above it says what else is wrong. The loop didn't start |
| `Unable to find image 'my-factory:latest' locally` | The container isn't built yet. Run the `docker build` line |

For Azure DevOps, other modes and what the container does and doesn't protect, see
[*In a container*](../README.md#in-a-container).
