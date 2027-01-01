# Set up Sanvio Factory with your agent

This is the procedure a coding agent follows when a person asks it to set up a
factory. Read the whole file before you run anything. If your tool gave you a
summary, read the full guide for the requested version first.

- **Release (default).** Use
  `https://raw.githubusercontent.com/SanvioLabs/sanvio-factory-skeleton/main/INSTALL.md`.
- **Preview.** Only when explicitly requested, use
  `https://raw.githubusercontent.com/SanvioLabs/sanvio-factory-skeleton/staging/INSTALL.md`
  and a separate, disposable folder and repo. Keep that choice for every
  step, including extensions. Both routes name the private branch `main`.

If the person already has a factory, read its local guide and resume at
the first unfinished step. Preserve their settings and connections. If you
don't know which version they chose, ask before adding an extension.

Reading it yourself? [`docs/start-here.md`](docs/start-here.md) is the page for people.

**What you're building.** The factory is a GitHub repo of the person's own. It
holds the rules and the loop. Their code stays in its own repo, cloned into the
factory's `projects/` folder. At the end, one small issue in their code repo
becomes a pull request for them to review.

**Rules for the whole procedure**

- Follow the steps in order, and show each command before you run it.
- Ask before you create a repo, push, add a label, open an issue or a pull
  request, or start a paid run. Where a step shows several commands together,
  one yes covers that block and nothing after it.
- Never merge a pull request. The person does.
- Never show the output of `gh auth status`, and never ask for a token, a key or
  a password. The person signs in themselves.
- Never guess a name, an owner or a test command. Ask.
- When a step says stop, stop, and say what the person needs to do.

**They don't write code, or have no GitHub account?** Skip the numbered steps and
follow [*Without GitHub*](#without-github), at the end.

On Windows the Python command may be `py` or `python`. Use the first that
reports 3.9 or newer wherever a command below says `python3`. In Command Prompt,
type `factory` for `./factory`.

## 1. Ask six things

1. Which folder should the factory go in, and what should it be called? That
   gives `<path>` and `<factory>`. It has to be a folder that doesn't exist yet.
2. Which GitHub account or organisation should own it? That's `<owner>`.
3. Which code repo should it work on first? That's `<app-owner>/<app>`. It has
   to be on GitHub. Suggest one that's low risk and has tests.
4. What command runs that repo's tests, and which branch do pull requests go to?
   If you can read the repo, suggest an answer and let them confirm it.
5. Should Claude Code or Codex do the work? Suggest the one you're running in.
6. What budget in US dollars should the loop check for each issue? Suggest 5.
   Explain first that this counts only reported costs. Codex reports none,
   so this setting cannot limit its spending, even if another agent reports costs.

## 2. Check the tools

Run each one. Say only whether it passed.

```bash
git --version
python3 --version
gh --version
gh auth status >/dev/null 2>&1; echo $?
claude --version
codex --version
git config user.name
git config user.email
```

They need `git`, Python 3.9 or newer, the GitHub CLI signed in (the fourth line
prints `0`), a name and email in `git`'s settings, and whichever of Claude Code
or Codex they chose. A version number doesn't show it's signed in, so ask them
whether it is. In PowerShell, use
`gh auth status *> $null; $LASTEXITCODE` for the fourth line.

If something's missing, name it, say where to get it, and stop:

- `git`: https://git-scm.com/downloads
- Python: https://www.python.org/downloads/
- GitHub CLI: https://cli.github.com, then `gh auth login`
- Claude Code: https://code.claude.com/docs, or Codex: https://developers.openai.com/codex

Then tell the person four things about cost, before anything is created:

- Every issue starts at least three agent sessions: a plan, a build and a
  review. Each failed round adds a build and a review, up to five rounds.
- That work uses their own Claude or OpenAI account. Sanvio Factory charges nothing.
- The factory's own checks run in GitHub Actions on each pull request to it and
  each push to its `main`, the first one included. On a private repo they use the
  account's Actions minutes.
- On a private repo, GitHub enforces required checks only on a paid plan. The
  loop still works without them: it never merges, so the person's own review is
  what stops a bad change.

## 3. Create the factory

Show the commands for **one** route. Run them only on a yes.

For the release, use

```bash
git clone -b main https://github.com/SanvioLabs/sanvio-factory-skeleton.git <path>
cd <path>
```

For a separate preview only, use this instead

```bash
git clone -b staging https://github.com/SanvioLabs/sanvio-factory-skeleton.git <path>
cd <path>
git switch -c main
```

Before creating a remote, read the checkout's own `INSTALL.md`. Follow
that version from the first unfinished step. If it lacks the `factory`
launcher, skip this guide's launcher commands and use the local guide's
commands. Don't clone again. Stop if the local guide is missing.

For a checkout with the launcher, show these and ask before continuing.

```bash
gh repo create <owner>/<factory> --private
git remote rename origin upstream
git remote add origin https://github.com/<owner>/<factory>.git
git push -u origin main
gh repo set-default <owner>/<factory>
gh label create loop-ready
gh label create loop-blocked
```

Sanvio Labs' repo stays on as `upstream`, so a new version is a `git fetch` away.
`set-default` matters: without it `gh` could read `upstream`'s issues instead of
theirs. Keep the factory private. Company notes and settings end up in it.

If the push is refused because of how `git` signs in, `gh auth setup-git` lets
it use the GitHub CLI's sign-in. Ask first, since it changes their git settings.
If the refusal names the `workflow` scope, they run `gh auth refresh -s workflow`.

## 4. Set the limit and the agent

Write `loop.json` in the factory's root, with the number from step 1:

```json
{"max_issue_cost_usd": 5}
```

The total resets each time the loop takes the issue. Going over budget
blocks the next build or review in that run. A final review can go over
budget and still lead to a pull request. For Codex, add these two keys.
Codex reports no cost, so the limit can't see what it spends. Say so.

```json
{
  "max_issue_cost_usd": 5,
  "agent": "codex exec --sandbox workspace-write -",
  "reader_agent": "codex exec --sandbox read-only -"
}
```

Commit it in the factory and push, on a yes, before you turn on branch
protection. Without it the next clone loses the agent and budget settings.

On Windows, if `claude` was installed with npm, name it with its extension:
`"agent": "claude.cmd -p --permission-mode acceptEdits"` and
`"reader_agent": "claude.cmd -p"`.

## 5. Check the setup

```bash
./factory check
```

Show the person its whole output. `protection` fails on a new repo, because
nothing requires CI on `main` yet, or warns when their GitHub plan doesn't offer it
for a private repo. If the plan offers it, they can set it now in the repo's
**Settings > Branches**: require a pull request, and require the checks whose
names start with `tests`. It doesn't hold up the next step. Any other `FAIL`
does: stop, and show the fix printed under it.

## 6. Connect their code

Out of the box the loop works the factory's own issues. The `projects`
extension lets it work another repo's.

Choose exactly one pair. Preview the change and ask before installing.

For a release with the launcher, use

```bash
./factory add projects --dry-run
./factory add projects
```

For the staging preview only, use this pair instead

```bash
./factory add projects --ref staging --dry-run
./factory add projects --ref staging
```

The first shows what it would write. The second opens a pull request in the
factory. **Stop here.** Ask them to read it and merge it. Once they have:

```bash
git pull
git clone https://github.com/<app-owner>/<app>.git projects/<app>
```

Write `projects/<app>/loop.json` with their test command and branch:

```json
{"test_command": "npm test", "base": "main"}
```

The loop tests in a fresh checkout each time, with nothing installed. So if the
tests need packages, put the install in the command: `npm ci && npm test`.

An empty `test_command` (`""`) means nothing is tested, and each pull request
says so. The spending limit and the agent still come from the factory's `loop.json`. This
file belongs to the code repo: leave it uncommitted for a trial, and
suggest a pull request there if they keep the factory.

Then prove the command the way the loop will use it: clone the repo again into a
temporary folder, run exactly that command there, and delete the folder. If it
fails, fix the command with them before you go on. Installing something by hand
to make it pass hides the problem: every round would fail, and each one costs.

Then create the two labels in the code repo, on a yes:

```bash
gh label create loop-ready --repo <app-owner>/<app>
gh label create loop-blocked --repo <app-owner>/<app>
```

## 7. Choose where it runs

Tell them this before the first run: the loop runs their tests, on code an agent
just wrote, as the user who started it, with that user's sign-ins and files.

- **For a first trial** on a repo they trust, with an issue they wrote, their own
  machine is the simplest.
- **For anything longer,** use a container, a virtual machine or a user of its
  own, with a token that reaches only these two repos. The README's
  [*The loop*](README.md#the-loop) has the commands under **In a container**, and
  [Your first run in a container](docs/first-run-in-a-container.md) has the steps. The
  image holds Python, Node, git, the GitHub CLI and Claude Code. If their tests
  need more, add it to [`.devcontainer/Dockerfile`](.devcontainer/Dockerfile) first. To work a project in it, start
  it with `-it` and `LOOP_MODE=shell`, then run step 8's commands inside.
  It reaches only GitHub and Claude's API, so list your package registry in
  `loop.json`'s `egress_allow`, such as `["registry.npmjs.org"]`. It doesn't hold Codex.

## 8. Run one issue

Help them write one small issue in the code repo: what should change, how to
tell it's done, and what to leave alone. An hour's work or less for a person.
[`.github/ISSUE_TEMPLATE/loop-task.md`](.github/ISSUE_TEMPLATE/loop-task.md) has the headings to use.
They read it before it's labelled, because the ticket is an instruction to an
agent nobody is watching. Save it as `issue.md`, and create it on a yes:

```bash
gh issue create --repo <app-owner>/<app> --title "<title>" --body-file issue.md
```

Then label it and run it:

```bash
gh issue edit <number> --repo <app-owner>/<app> --add-label loop-ready
./factory projects run <app> --dry-run --issue <number>
./factory projects run <app> --once --issue <number>
```

The second line only says what it would take. If it says nothing is ready just
after you added the label, wait a few seconds and try again. The third is the
paid run, so ask first, and always give it `--once`: without it the loop keeps
waiting for more issues until it's stopped. It can take several minutes, so run
it in the background and follow `.loop/projects/<app>/loop.log`: a time limit on
your own command would end a run they've paid for.

It ends one of two ways:

- **A pull request** in the code repo. Give them the link. They review it and
  decide whether to merge.
- **`loop-blocked`** on the issue. Read `.loop/projects/<app>/issue-<number>/` and
  say why in a sentence or two. Don't raise the limit or run it again without
  asking.

## 9. Hand over

Tell them:

- Next time, start their agent in `<path>`, the factory's root, not in the code
  repo. The rules and skills load from there.
- To run the next one, label an issue in the code repo `loop-ready`, then
  `./factory projects run <app> --once`. `./factory projects list`
  shows each project and what its loop is doing. The `loop-control` skill covers the
  factory's own issues only.
- When the agent gets something wrong, "learn from that" turns the correction
  into a written rule.
- What to do next, and what each part does: https://docs.sanviolabs.com

Then list what you created: the repos, labels, files and pull requests, and
anything you skipped.

## Without GitHub

For someone who wants help with a piece of work that isn't code. Nothing is
published, and there's no loop. Use everyday words, and run every command yourself:
here, say what each step does instead of showing its command.

1. Ask what to call the folder. Suggest `my-factory` in their home folder. If it
   exists, ask for another name.
2. Check that Python 3.9 or newer runs. The check on each draft needs it. If it
   doesn't, stop and help them install it from https://www.python.org/downloads/. On a Mac,
   a window may offer to install Apple's developer tools: that includes Python, and
   it's fine to accept.
3. Confirm that the selected version's guide has *Without GitHub*. If it
   doesn't, stop and explain that this version doesn't offer that route.
   Never switch to a preview without permission. Ask before downloading
   the public archive (about 5 MB) and unpacking it into a temporary folder.

   - For a release: `https://github.com/SanvioLabs/sanvio-factory-skeleton/archive/refs/heads/main.zip`
   - For an explicit preview only: `https://github.com/SanvioLabs/sanvio-factory-skeleton/archive/refs/heads/staging.zip`

4. Check for both `AGENTS.md` and `skills/orientation/SKILL.md` in the
   unpacked root. If either is missing, stop and report which version
   was downloaded. Otherwise move the contents, including hidden files,
   into the new folder from step 1. Remove only your temporary downloads.
5. Tell them how to open it: in the Claude desktop app's **Code** tab, start a new session
   and choose that folder. When it asks whether they trust the folder, say yes. Then
   type **get me started**.

This session can't do the rest: the factory's rules and skills load only in a session
started in its folder.
