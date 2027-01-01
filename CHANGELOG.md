# What's new

Newest first. Each entry has a dated heading, what it adds, the files it
touched, and **Do:** what you need to do to take it.

Any noticeable change gets an entry at the top, in the same change: something
new, something that works differently, something that moved, or anything
someone has to act on.

The few changes people would take a release for also say, in one plain sentence,
what they get: **In short:**, on a line of its own above *Files*. The docs site's
*Coming next* page puts those first.

## 2027-01-01 · A first run in the container, step by step

[Your first run in a container](docs/first-run-in-a-container.md) has the steps on
Windows, macOS or Linux, sign-ins included, and what each message means. The
container's start also says what it's doing. It checks that its network
limits refuse `example.com`, and no longer prints that refusal as a `curl` error. With
`LOOP_MODE=shell` it says the loop isn't running, and how to start it.

Files: `docs/first-run-in-a-container.md`, `docs/README.md`, `README.md`, `INSTALL.md`,
`.devcontainer/init-firewall.sh`, `.devcontainer/start.py`, `tests/test_container.py`.

**Do:** nothing. To get the new messages, build the image again
(`docker build -t my-factory .devcontainer`).

## 2026-12-31 · `add` installs an extension's latest release

A plain `./factory add <name>` now reads the release file the extension's repo
publishes with its latest GitHub release, `<name>.json`, and installs the commit
it names. When there's no release file, or it can't be reached within 10
seconds, `add` says so in one line and uses the branch in
`extensions/known.json`, as before. A file over 10 KB, one that names another
extension's name, repo or folder, a commit that isn't a full one, or a redirect
anywhere but GitHub is refused, and nothing is changed. Only the commit is
used; nothing in the file is run. The request sends a generic `User-Agent` and
nothing else. GitHub counts release downloads in public; nothing is sent to
Sanvio Labs. `--from`, `--ref`, `--dry-run`, `update` and `remove` never read
the file.

Once an extension publishes releases, a plain `add` installs the released
commit, which can be older than its `main`.

Files: `scripts/extensions.py`, `tests/test_extensions.py`, `README.md`.

**Do:** nothing. To get the newest `main` instead, use
`./factory add <name> --ref main`.

## 2026-12-31 · `loop-next` puts a ready issue at the front of the line

Add `loop-next` to an issue that's labelled `loop-ready`, and the loop takes it
before the others, lowest number first if several have it. A blocked issue,
someone else's, or one waiting for another still waits, and the issue under way
is never interrupted. The loop takes the label off when it picks the issue; a
dry run leaves it on. On an epic the label stays until the epic is done. The
queue in `.loop/status.json` and `run --dry-run` show the new order. The label
is optional: the setup check still passes without it and only notes it's
missing. `next_label` in `loop.json` renames it.

**In short:** you can tell the loop which ready issue to do next.

Files: `scripts/loop.py`, `scripts/check_setup.py`, `tests/test_loop.py`,
`tests/test_check_setup.py`, `README.md`, `skills/loop-control/SKILL.md`.

**Do:** nothing unless you want it. To use it, make the label
(`gh label create loop-next`, or the tag on Azure Boards or Jira). Once anyone
adds it, the loop picks issues in a different order.

## 2026-12-31 · The container's list of allowed hosts can't be changed while it runs

The container's firewall is now set once, at the start. Before, an agent working in the
container could have set it again with hosts of its own, or used it to act as root inside the
container. Now a second run changes nothing, the script takes only `loop.json` from the
workspace, and nothing the loop starts can become root.

**In short:** an agent in the container can no longer widen its own network access.

Files: `.devcontainer/init-firewall.sh`, `.devcontainer/start.py`,
`.github/workflows/ci.yml`, `README.md`, `tests/test_container.py`,
`docs/specs/005-team-run/SPEC.md`.

**Do:** if you run the loop in the container, take the two `.devcontainer/` files and build
the image again. After you change `egress_allow`, restart the container.

## 2026-12-31 · One page lists everything you can switch on

[`CATALOG.md`](CATALOG.md) lists the three core skills and all 18 extensions `add` knows by name: what each
turns on, the skills it adds, its source and the command that turns it on, with the totals at the top.

**In short:** you can see the whole factory, and how much of it there is, on one page.

Files: `CATALOG.md`, `tests/test_catalog.py`, `tests/own_repo.py`, `README.md`, `skills/README.md`.

**Do:** nothing. If you keep the page and add a skill of your own, you can give it a row under *Core*.

## 2026-12-31 · OpenCode loads the working rules

Start [OpenCode](https://opencode.ai) in your factory and it now loads
`steering/operating.md`, as Claude Code does. Before, it saw only the line that points
there. Sharing a session online is off. The loop doesn't change.

Files: `opencode.json`, `README.md`, `steering/README.md`, `tests/test_opencode.py`,
`tests/own_repo.py`.

**Do:** nothing. If you use OpenCode and add an `@steering/` line to `AGENTS.md`, add the same file to
`instructions` in `opencode.json`.

## 2026-12-31 · The loop waits for an issue's blockers

Mark an issue as blocked by another on GitHub, and the loop leaves it until every blocker
is closed, then takes it by itself. Meanwhile it takes the next ready issue, and one `WAIT`
line names the blockers still open. An epic's blockers hold all of it. An issue whose
blockers can't be read isn't taken, and an `ERROR` line says so. Trackers other than GitHub
work as before.

**In short:** label a whole set of issues at once, and the loop works them in the order
their blockers set.

Files: `scripts/loop.py`, `scripts/adapters/repo/`, `README.md`,
`skills/loop-control/SKILL.md`.

**Do:** nothing, unless an issue you've labelled `loop-ready` is already marked as blocked.
It now waits: remove the blocker on its page if you want it taken anyway.

## 2026-12-31 · A workflow file merged during a build no longer costs the build

GitHub won't let a GitHub App push a branch once the base's files in `.github/workflows`
have moved past it. So an issue could be built, pass, and then be blocked at its push
because someone merged a workflow change meanwhile. Now, when those files have changed, the
loop merges the base into the issue's branch before it runs the tests. The reviewer still
sees the issue's change alone. A conflict is left for a person, and a merge that lands
while the tests or the review run can still block the push. A refused push now says why in full.

Files: `scripts/loop.py`.

**Do:** nothing. For an issue already blocked this way, take `loop-blocked` off and put
`loop-ready` back: its next run merges the base in.

## 2026-12-31 · The setup check asks whether git can commit

`./factory check` has a new line, `author`. It fails when git has no name and email for
commits in this clone, and gives the fix for this repo alone. Before, everything could
pass and the loop would build an issue, then fail to commit it. With Codex and a spending
limit, `check` now gives one warning that nothing enforces the limit, not two.

Files: `scripts/check_setup.py`, `docs/specs/021-sanvio-command/SPEC.md`.

**Do:** run `./factory check`. If `author` fails, run the two commands it gives.

## 2026-12-30 · Usage records name the tool a wrapper ran

A tool that runs through a script, as the `agents` extension's do, was recorded as
`python3`. The script's result line can now give its name as `"agent"`, and
`.loop/usage.jsonl` keeps that. Claude Code and Codex are recorded as before.

Files: `scripts/usage_records.py`, `docs/specs/018-usage/TASKS.md`.

**Do:** nothing. If you wrote such a script, add `"agent"` to its result line.

## 2026-12-30 · A spec becomes tickets

`./factory add tickets` finds the new `tickets` extension by name. With it on, ask your
agent to "create tickets for this spec". It drafts one ticket, or one per phase under a
parent the loop works in order, and creates none until you say yes.

**In short:** your agent can split a spec into tickets the loop can work.

Files: `extensions/known.json`, `README.md`, `tests/test_extensions.py`.

**Do:** nothing, unless you want it. Then run `./factory add tickets`.

## 2026-12-30 · The loop plans from the newest code, and stops when nothing gets built

The loop's planner now works in the issue's own checkout, made from the newest
`base`, as the builder and the reviewer do. It used to read your clone, which could
be many merges behind. For a project in `projects/`, it also read the factory's rule
for a session started in the wrong folder, so its plans told the builder to restart.
An issue's old checkout with no commits of its own now moves to the newest `base` too.

Two rounds in a row in which the builder changes nothing end the issue as blocked,
instead of using every round. What the builder last said is kept in
`.loop/issue-N/build.md`, on your machine only.

**In short:** plans match the code you have now, and an issue that isn't getting built stops sooner.

Files: `scripts/loop.py`, `README.md`, `skills/loop-control/SKILL.md`.

**Do:** the planner now sees only what's in the repo it plans for: no files Git
doesn't track, and for a project in `projects/`, not the factory's own `AGENTS.md`. Put
what its plans need in that repo's `AGENTS.md`.

## 2026-12-30 · A page can tell where your pull requests live

For the `monitor` extension. A code host adapter can now give the address of the
repo's own page, with `home()`, so a page links a pull request only on that host. GitHub's
does. An adapter you wrote works as before without it, and `monitor` then shows no
pull request links. Asking whether a loop is running no longer waits forever when a
pipe stands where the loop's lock should be.

Files: `scripts/adapters/repo/`, `scripts/processes.py`, `docs/specs/019-monitor/`.

**Do:** nothing. If you wrote a code host adapter, give it `home()`.

## 2026-12-29 · A pull request you added commits to is tidied up too

Once a pull request is merged or closed, the loop removes its checkout. When someone
had added a commit to it from another machine, the loop couldn't tell whether its own
branch held anything more, so the checkout stayed for good, with a `KEPT` line at every
start. Now it fetches that last commit first. If it can't, it still keeps the checkout,
and the line says why in plainer words.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing. Checkouts left behind this way go the next time the loop starts.

## 2026-12-29 · A sign-in the loop can't read is logged once

On a machine signed in as a GitHub App there's no user to read, so the loop wrote the
same `ERROR` line at every poll, one a minute. It still asks each time, and now says so
once a run.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing.

## 2026-12-29 · `./factory hooks` names a project its hooks don't reach

A project with `hooks` of its own in `loop.json` runs those instead of the factory's.
`./factory hooks on` said it applied to every project all the same. Now it names the
ones left out and says what to do, and `./factory hooks` lists them.

Files: `scripts/extension_hooks.py`, `README.md`, `tests/test_extension_hooks.py`.

**Do:** nothing. If a project has `hooks` of its own, copy in any of the factory's it
should run too.

## 2026-12-29 · Jira for the loop

`./factory add jira` finds the new `jira` extension by name. With it the loop takes
its work from a Jira Cloud project and opens its pull requests on GitHub. A test
here used `jira` as its made-up name for an adapter that doesn't exist, so it would
have failed in a factory with the extension on. It uses another name now. The setup
check gives nothing it starts the token you pipe to it, and `loop-control` leaves
starting a Jira loop to you.

**In short:** the loop can work your Jira tickets.

Files: `extensions/known.json`, `README.md`, `scripts/check_setup.py`,
`skills/loop-control/SKILL.md`, `tests/test_adapters.py`, `tests/test_check_setup.py`,
`tests/test_extensions.py`.

**Do:** nothing, unless your tickets are in Jira. Then run `./factory add jira`.

## 2026-12-29 · evals can be added again, and extensions don't fail your factory's tests

`./factory add evals` was refused in a factory made from `staging` since December 28,
because the skeleton had its own copy of that extension's examples. The copy is gone.
And with `azure-devops` on, one of the skeleton's tests failed on a line in that
extension's guide. That test now leaves an extension's own files alone.

Files: `examples/evals/`, `tests/test_cli.py`, `tests/test_extensions.py`.

**Do:** nothing.

## 2026-12-29 · One more extension by name: monitor

`./factory add monitor` brings a page on your own machine. It shows each issue the
loop is on and what waits for you, and can put an issue on the loop, start it or
stop it when you say yes.

Files: `extensions/known.json`, `README.md`, `tests/test_extensions.py`.

**Do:** nothing, or add it if you'd rather look at a page than the log.

## 2026-12-29 · One more extension by name: open-factory

`./factory add open-factory` brings two commands. One writes your factory out in
the Open Factory Spec's format, so another tool can read it. The other brings in a
factory written in it, or one from Warp Factories, on a branch of its own.

Files: `extensions/known.json`, `README.md`, `tests/test_extensions.py`.

**Do:** nothing, or add it if you want to move a factory in or out.

## 2026-12-29 · A budget can count agents that report no cost

`max_issue_cost_usd` couldn't see what Codex spent. With the `usage` extension on
and `"cost": "usage"` in `loop.json`, the loop estimates each such session from its
tokens and counts that, and says the total is estimated. Where a cost can't be
known, the log still says so and the issue goes on; `"stop_on_unknown_cost": true`
blocks it instead. The setup check warns about a budget that can't see Codex. What
hooks are told, and the records `scripts/export.py` sends, now have `cost_estimated`.

Files: `scripts/loop.py`, `scripts/adapters/`, `scripts/usage_records.py`,
`extensions/known.json`,
`scripts/check_setup.py`, `scripts/extensions.py`, `README.md`, and their tests.

**Do:** nothing. If you use Codex with a budget, add `usage` and set `cost`.

## 2026-12-29 · The loop records the tokens each agent used

Every plan, build and review now leaves a line in `.loop/usage.jsonl`: the model,
its tokens in, cached and out, the dollars when the agent gives them, and the issue
and step it was for. It works for Claude Code and Codex, whose tokens the loop
couldn't see before. A session that fails or times out is counted too, as far as it
can be read. It holds no prompt or reply, git ignores it, and lines are
dropped after 90 days. The spending limit works as it did: turning Codex's tokens
into an estimate comes with the `usage` extension.

Files: `scripts/usage_records.py`, `scripts/loop.py`, `scripts/extensions.py`,
`README.md`, `scripts/README.md`, `docs/specs/018-usage/`,
`tests/test_usage_records.py`.

**Do:** nothing.

## 2026-12-29 · A tracker can read one issue whole, and lists every blocked one

For a page that shows what the loop is doing (SPEC-019). `Tracker.item(number)` gives
one issue with its comments and its link, and refuses a pull request's number.
`Tracker.blocked()` lists every blocked issue with its title, where it stopped at one.
An adapter without `item()` works as it did. With `stop_on_block` on, the log now names
the oldest blocked issue rather than the newest.

A dry run now changes nothing on any tracker. On Azure DevOps it could block a work
item that hides text, and comment on it. And a stop asked for while a `pre:loop` hook
runs now stops the loop, where it was lost before.

A dry run also takes no lock, so you can ask what the loop would take while it runs.
`status.json` says when the queue was read (`queued`), and which epic a sub-issue is
worked for (`epic`).

Files: `scripts/adapters/repo/__init__.py`, `scripts/adapters/repo/github.py`,
`scripts/loop.py`, `tests/test_adapters.py`, `tests/test_loop.py`,
`docs/specs/019-monitor/`.

**Do:** nothing.

## 2026-12-29 · An agent can be a script of the factory's own

An `agent` or `reader_agent` in `loop.json` can start with `{python}`, as a hook can.
The script after it is always this factory's own copy, whatever checkout the agent
works in. The `agents` extension needs it, and can now be added by name.

Files: `scripts/loop.py`, `tests/test_loop.py`, `tests/test_extensions.py`,
`extensions/known.json`, `README.md`.

**Do:** nothing.

## 2026-12-29 · A check can send work back to the builder

A `post:validate` hook with `"on_fail": "fix"` that exits 3 fails the round, and
what it printed goes to the builder in the next one. Until now a check there
could only block the issue. The `security-review` extension uses it. That one,
`aws-well-architected-review` and `aws-code-review` can now be added by name.

Files: `scripts/hooks.py`, `scripts/loop.py`, `scripts/extension_hooks.py`,
`tests/test_hooks.py`, `tests/test_loop.py`, `tests/test_extension_hooks.py`,
`extensions/known.json`, `README.md`.

**Do:** nothing. Hooks you already have go on working.

## 2026-12-29 · Say how much an extension may do without you

`./factory mode <extension> <mode>` sets one of five: `report`, `strict`, `ask`,
`warn` or `auto`. `ask` is the default: the work is done here, and nothing is
pushed or posted until you say yes. `review-replies` is the first to have them.
With a mode set, a change to secrets, sign-in code, deploy files or the
factory's own settings never goes out without you.

Files: `scripts/modes.py`, `scripts/extensions.py`, `scripts/extension_hooks.py`,
`scripts/cli.py`, `scripts/check_setup.py`, `tests/test_modes.py`, `README.md`,
`extensions/README.md`, `scripts/README.md`,
`docs/specs/013-extension-modes/SPEC.md`.

**Do:** nothing.

## 2026-12-29 · Turn an extension's hooks on with one command

`./factory hooks on <extension>` shows what the extension would run in your loop,
when, and what a failure does, then adds it to `loop.json` once you say yes.
Until now you copied that in by hand. `./factory hooks` lists every hook, and
`./factory remove` turns an extension's hooks off first, so none is left pointing
at a missing script. `./factory check` now fails when a hook's script is gone.
A hook's command can start with `{python}`, the Python that runs the loop.

Files: `scripts/extension_hooks.py`, `scripts/extensions.py`, `scripts/hooks.py`,
`scripts/cli.py`, `scripts/check_setup.py`, `tests/test_extension_hooks.py`,
`README.md`, `extensions/README.md`, `scripts/README.md`,
`docs/specs/012-extension-hooks/SPEC.md`.

**Do:** nothing. Hooks you already have go on working.

## 2026-12-29 · Keep a choice that worked

Say "do it this way next time" and the `learn` skill drafts a rule from what
worked, as it does from a mistake, and writes it once you say yes. Before
`loop-control` labels an issue, it now checks the issue against the rules you've
already written, and tells you if the issue is on the loop already.

From Ori.

Files: `skills/learn/SKILL.md`, `skills/loop-control/SKILL.md`,
`skills/README.md`, `AGENTS.md`, `steering/operating.md`.

**Do:** nothing.

## 2026-12-28 · Checking for a running loop has a file of its own

The part of `scripts/loop.py` that tells whether a loop is running moved to
`scripts/processes.py`, unchanged. That leaves about 150 lines of room under the
1,500 line limit, for what's planned next. `loop.running(folder)` and the other
names still work from `loop.py`.

Files: `scripts/processes.py`, `scripts/loop.py`, `scripts/extensions.py`,
`scripts/README.md`, `tests/test_loop.py`, `docs/specs/001-skeleton/SPEC.md`.

**Do:** take `scripts/processes.py` with `scripts/loop.py`. The loop doesn't start
without it. A test of yours that stands something in for `loop.pid_alive` or
`loop.try_lock` inside `loop.running()` does it on `processes` instead.

## 2026-12-28 · Passing tests print a third as much

The skeleton's tests set off errors on purpose, and their messages filled the
output of a run that passed. The tests now check those messages instead of
printing them, so the reviewer gets less to read and less to mistake for a real
error. A test that fails still shows them.

When a signal such as Ctrl-C stops a command, on macOS and Linux the loop now
closes its connections to that command before it exits.

From Ori.

Files: `scripts/loop.py`, `tests/test_loop.py`, `tests/test_adapters.py`,
`tests/test_gateway.py`.

**Do:** nothing.

## 2026-12-28 · The reviewer reads the whole change

In a change over 60,000 characters, the reviewer was given only the end and
wasn't told, so it could pass work it hadn't seen. Now it gets all of it. A
change over 100,000 characters, or one Git can't show, is blocked before the
review. Your own Git diff settings no longer change what the reviewer reads.

When your tests run past `test_timeout`, the next build now gets what they
printed before they were stopped. It's still a failed round, not a stop.

From Ori's benchmarks.

**In short:** the reviewer sees every line of a change, or the loop stops and tells you.

Files: `scripts/loop.py`, `tests/test_loop.py`, `README.md`,
`docs/specs/001-skeleton/SPEC.md`.

**Do:** nothing. If an issue is blocked for its size, split it, or keep generated
files such as lock files out of the change.

## 2026-12-28 · Run the skeleton's own tests side by side

`python3 tests/parallel.py 4` runs every test once, shared between four
processes. On a Mac that took 41 seconds, against 143 one at a time. The usual
command hasn't changed.

From Ori's benchmarks.

Files: `tests/parallel.py`, `tests/test_parallel.py`, `tests/README.md`,
`scripts/extensions.py`.

**Do:** nothing. To try it, start with two and read `tests/README.md`,
*Parallel runs*. On Windows, keep the usual command.

## 2026-12-28 · The loop is 24 lines shorter, and the tests do less work

- **Loop:** `scripts/loop.py` is 1,472 lines, down from 1,496, and works as before.
- **Extensions:** `add`, `update` and `try` choose files the same way. An update
  reads each installed file once, where it read it up to four times.
- **Tests:** 44 loop tests that never needed Git no longer start it. A new test
  holds a poll with nothing to do to one call to your tracker.

From Ori's size audit.

Files: `scripts/loop.py`, `scripts/extensions.py`, `scripts/make_extension.py`,
`tests/test_loop.py`, `tests/test_extensions.py`, `tests/test_check_setup.py`,
`tests/test_gateway.py`.

**Do:** take `scripts/extensions.py` and `scripts/make_extension.py` together.
If you run single tests by name, some have moved: 44 to `TestWithoutGit`, two to
`PackHooks`, and five are now `test_branch_protection`.

## 2026-12-28 · The four animations are on the docs site

The README's *Watch it animated* links now open them there. The still pictures
stay here, so the guides work offline. Each checkout the loop makes is about
4.5 MB smaller, down from 7. A clone still downloads the history that has them.
Ori's size audit found it.

Files: `README.md`, `docs/README.md`, and the four `docs/*.gif` files.

**Do:** nothing, unless something of yours links to `docs/*.gif`. Point it at
`https://docs.sanviolabs.com/media/skeleton/` and the same file name.

## 2026-12-28 · A test keeps the loop under 1,500 lines

`scripts/loop.py` had grown past the 1,500 lines we hold it to, so one person
can read it in a sitting. Repeated code is gone, it works as before, and a test
now fails if it passes the limit again. Ori's size audit found it.

Files: `scripts/loop.py`, `tests/test_loop.py`, `docs/specs/001-skeleton/SPEC.md`.

**Do:** nothing, unless you've added to `scripts/loop.py` yourself. If yours has
1,500 lines or more, the new test fails: move your addition to a hook or an
extension, or change the limit in `tests/test_loop.py`.

## 2026-12-28 · On Windows, the factory takes programs from `PATH` only

Windows looks for a program in the current folder first. The factory now starts
your agent, `git`, `gh` and Python from `PATH`, and never from the folder it's
working on. `test_command` and hooks run as before.

**Do:** nothing, unless your agent is a program kept inside your repo. Then give
its full path in `loop.json`.

## 2026-12-28 · Resumed sessions exclude time between visits

Two five-minute visits with the same session ID now add up to ten
minutes even when they are a day apart. Missing boundaries are marked
incomplete. Without a start, the duration is unknown.

Files: `scripts/sessions.py`, `tests/test_sessions.py`, `README.md`.

**Do:** Run `./factory sessions show` to read existing logs with
the new calculation. Use the info level to record starts and ends.

## 2026-12-28 · Manual extension pull requests keep their review instructions

After pushing to Azure Repos, or if GitHub PR creation fails, the command
prints the branch, target, title and body, including hooks and setup steps.
A GitHub failure still exits with an error.

Files: `scripts/extensions.py`, `tests/test_extensions.py`.

**Do:** Check for an existing pull request first. If needed, open one
from the pushed branch with the printed title and body.

## 2026-12-28 · GitHub can host pull requests with Issues off

Setup checks for GitHub Issues only when GitHub is the tracker.
With Azure Boards it still checks that GitHub targets the right repo.

Files: `scripts/check_setup.py`, `tests/test_check_setup.py`.

**Do:** If you use a separate tracker, run setup again. You can
leave GitHub Issues off.

## 2026-12-28 · A retained issue branch stops a fresh build before planning

If cleanup removed the local branch but origin still has it, the loop
blocks before spending another agent round. It also stops if the branch
lookup fails. Existing local branches still resume as before.

Files: `scripts/loop.py`, `tests/test_loop.py`, `README.md`.

**Do:** Review the remote commits. Restore the local branch at the
reviewed tip before requeuing, or start fresh with another issue.

## 2026-12-28 · Gateway recovery keeps the logged result together

When a finish line survives a failed state write, retrying finish skips
`post:invoke` and gives `post:request` the original outcome and fields.

Files: `scripts/gateway.py`, `tests/test_gateway.py`.

**Do:** Keep hooks safe to retry. If a failure happens before the log
line is written, `post:invoke` can still run again.

## 2026-12-28 · A recovered refusal leaves the request ID free

When a refusal reaches the call log and the state write fails, finishing
or expiring that run now leaves the same request ID available for retry.
A completed retry still prevents duplicates.

Files: `scripts/gateway.py`, `tests/test_gateway.py`.

**Do:** Retry the refused request with the same ID after recovery.

## 2026-12-28 · Extension pins follow the exact branch or tag

An extension asking for `main` can no longer get `archive/main`.
Annotated tags pin the commit they point to.

Files: `scripts/extensions.py`, `tests/test_extensions.py`.

**Do:** If a branch and a tag share a name, use the full name with
`--ref`, such as `refs/heads/release` or `refs/tags/release`.

## 2026-12-28 · Session logging preserves other commands

Turning session logging on or off leaves commands for other projects and
`sessions.py show` in place. Setup checks for the recorder itself.

Files: `scripts/sessions.py`, `tests/test_sessions.py`.

**Do:** If setup reports a missing recorder, run `./factory sessions on`
in this clone. Restore any previously removed custom hooks from a backup.

## 2026-12-28 · A work item on another tracker keeps its own number

When the tracker and code host differ, the pull request names the tracker
and item in the title and body. This prevents an Azure Boards item from
closing a GitHub issue with the same number.

Files: `scripts/loop.py`, `tests/test_loop.py`, `README.md`,
`docs/specs/001-skeleton/SPEC.md`.

**Do:** For a separate tracker, close the item through that tracker.

## 2026-12-28 · A budget stop cleans up test edits

If the loop reaches the cost limit before review, it discards test edits
so the next attempt cannot commit them. It leaves a changed checkout or
revision alone for inspection.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** If the loop reports a changed checkout, save your edits and
restore the issue checkout before retrying.

## 2026-12-28 · Updates check the extension name

An update stops if the source manifest names a different extension.
The refusal tells you both names before any files are selected.

Files: `scripts/extensions.py`, `tests/test_extensions.py`.

**Do:** If the names differ, check the source folder and its
`extension.json` before retrying.

## 2026-12-27 · The gateway has a page of its own

The README's section on `scripts/gateway.py` is now [`docs/gateway.md`](docs/gateway.md), and the
README keeps four lines and a link. Only something that calls the gateway, such as
the `workflows` extension, needs the rest. Nothing about how it works changed.

Files: `docs/gateway.md`, `README.md`, `docs/README.md`, `scripts/README.md`.

## 2026-12-27 · The loop sees every merge, and counts stopped runs

- The loop kept only its 20 newest issues. If a pull request was still open after 20
  more, the loop never saw it merge: no `post:pr` hook ran, and its checkout was left
  behind. It now keeps an issue while its pull request is open, up to its 100 newest.
- `cost_usd` and `minutes`, as hooks get them, now include runs of the issue that were
  stopped or cut off before this one. The issue budget still counts one run.
- `repo`, as hooks get it, never holds the sign-in name from an unusual git address.

Files: `scripts/loop.py`, `tests/test_loop.py`, `README.md`.

**Do:** nothing, unless you add up `cost_usd` yourself and also add stopped runs from
the log. Then stop adding those.

## 2026-12-27 · A failed reviewer stops the issue

When the reviewer timed out or exited nonzero, the loop treated that as FIX
and sent its output to another build. Now it blocks the issue right away
and keeps the output in `review-error.txt`. A reviewer that exits 0 with
FIX or no verdict still gets another round if there's one left.

Files: `scripts/loop.py`, `tests/test_loop.py`, `README.md`,
`docs/specs/001-skeleton/SPEC.md`, `skills/loop-control/SKILL.md`.

**Do:** If the reviewer fails, check `.loop/issue-N/review-error.txt` on the
machine that ran the loop. Fix the reviewer before requeuing the issue.

## 2026-12-27 · The loop stops if it can't block an issue

If the tracker could list issues but couldn't change their labels, the loop
could pick the same issue again, even after it went over budget. Now whenever
the tracker can't confirm the label changes to block an issue, the loop exits
with code 1 before it polls again.

Files: `scripts/loop.py`, `tests/test_loop.py`, `README.md`.

**Do:** If the loop stops for this reason, restore label access and follow the
retry instructions in `.loop/loop.log` before restarting it.

## 2026-12-27 · A late step hook can no longer let an abandoned run continue

If another call takes over a job while a step's hook runs, the gateway now refuses
the old run when the hook returns, even if it succeeded. Previously the caller could
go ahead with the step while the new run was already open.

Files: `scripts/gateway.py`, `tests/test_gateway.py`.

**Do:** nothing.

## 2026-12-27 · Keep the new loop hook running at startup

The loop now finishes cleaning up after an interrupted run before it starts
`during:loop` hooks. It could mistake a new hook for one the last run left
behind and stop it.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing.

## 2026-12-27 · Ask a question, or get updates

The repo has GitHub Discussions now: *Q&A* for questions and *Announcements* for
news. README.md, *Support*, says where to ask, and how to hear about each version
by email or in your own Slack.

Files: `README.md`.

## 2026-12-27 · Explain what the issue budget can count

Setup warns when a positive budget includes a direct Codex command. Codex
reports no cost, so this setting cannot stop its spending. The setup guide
now says this before anyone chooses a budget.

Files: scripts/check_setup.py, tests/test_check_setup.py, README.md, INSTALL.md,
docs/README.md and docs/release-2026.12.2.md

**Do:** If you use Codex, check usage in your OpenAI account. Maintainers
can replace the 2026.12.2 GitHub release body with docs/release-2026.12.2.md.

## 2026-12-27 · Use matching setup instructions for a release or a preview

Setup now uses the checked-out guide before running newer commands.
An explicit staging preview uses staging for the clone, the projects
extension and the download without GitHub.

Files: `INSTALL.md`, `docs/start-here.md`, `README.md`, `tests/test_cli.py`.

**Do:** Use the guide supplied with your version.

## 2026-12-27 · Finish an upgrade on the machine that runs the loop

The update guide now follows a release through review, merge, local
verification and restart. The security note also covers project reviews.

Files: `README.md`, `docs/README.md`, `docs/release-2026.12.4.md`.

**Do:** Check any affected checkout and open reviews using the security note.

## 2026-12-27 · Keep conditional steps in draft release notes

The monthly draft now skips a **Do:** instruction only when it says
“nothing” on its own. It keeps conditions and follow-up steps such as
updating an extension.

Files: `.github/release.py`, `tests/test_release.py`.

**Do:** nothing.

## 2026-12-27 · A waiting loop stops within a second or so

With nothing ready, the loop waits `poll_seconds`, 60 unless you set it, before it
looks again. `./factory stop` went unnoticed until that wait was over. The loop now
looks for it every second while it waits.

## 2026-12-27 · A power cut can't stop a job through its call log

A power cut could leave half a line at the end of `.loop/calls/<job>.jsonl`. After
that, every new call of the job failed until a person mended the file. Now a line that
can't be read is moved to `<job>.jsonl.bad` with one `WARN` line, and the job carries
on. That file goes after the keep days. A `finish` that fails partway can be run again
and never leaves a second line for its run.

**In short:** A power cut no longer stops a workflow until someone repairs its log.

Files: `scripts/gateway.py`, `tests/test_gateway.py`, `README.md`.

**Do:** nothing. If you see that `WARN` line, look in the `.bad` file. A half line is
usually a run that was closing when the power went.

## 2026-12-27 · An extension's pull request lists the hooks it brings

A workflow from a pack can carry `hooks` of its own, and each one is a command that
runs as you. The pull request `./factory add` or `update` opens now lists every hook
in the files it writes, whole. Before, it said nothing of them.

**In short:** Before you merge an extension, its pull request shows you every hook it would run.

Files: `scripts/extensions.py`, `tests/test_extensions.py`, `README.md`.

**Do:** nothing. To check the workflows you already have, look for `hooks` in each
`workflow.json`.

## 2026-12-26 · On Windows, Ctrl-C stops a working agent

Ctrl-C did nothing on Windows until the agent, test run or hook the loop was waiting
for had finished, so an agent could go on working, and spending, for as long as it
took. The loop now ends it within a second or so, as it always has on macOS and Linux.

**In short:** On Windows, Ctrl-C stops a working agent within a second or so, so it can't go on spending.

Files: `scripts/hooks.py`, `scripts/loop.py`, `tests/test_interrupt.py`.

**Do:** on Windows, take this version. Until you do, stop an agent by ending its
process in Task Manager, since Ctrl-C and `./factory stop` both wait for it.

## 2026-12-26 · The gateway uses the main folder's hooks in every checkout

A run in a checkout linked with `git worktree`, as the loop's are, now gets the hooks
in the main folder's `loop.json`, and they run from the main folder. The call log
stays in the checkout. A checkout whose main folder can't be found, such as one of
a bare repo, is refused. A hook's warning no longer shows its command, and a refusal
always names the run.

Files: `scripts/gateway.py`, `tests/test_gateway.py`, `README.md`.

**Do:** nothing, unless you keep a `loop.json` of its own in a linked checkout: the
gateway doesn't read that one any more. With a bare repo, make your calls from an
ordinary clone. A caller that passes a job's own hooks reads
them under `gateway.MAIN`, the main folder.

## 2026-12-26 · The container starts when GitHub changes address

When GitHub refuses the container its address list, the firewall allows GitHub by
the addresses its names have at that moment. GitHub could answer the next look-up
with another address, which was refused, so the loop didn't start. The container
now keeps using the addresses it allowed, for every host it allows by name, such as
your package registries in `egress_allow`.

Files: `.devcontainer/init-firewall.sh`, `tests/test_container.py`,
`.github/workflows/ci.yml`.

**Do:** rebuild the container's image to take it. If a host you allow by name moves
to a new address while the container runs, restart the container.

## 2026-12-26 · A keep-days of 0 no longer lets a request run twice

With `SANVIO_KEEP_DAYS` at 0 or below, the gateway forgot each finished request at
once, so the same request could run again. It now uses the default, 90 days. A very
long period is kept to 100 years, where it used to stop the call with an error.

Files: `scripts/gateway.py`, `tests/test_gateway.py`.

**Do:** nothing. Sanvio Factory's copy of `scripts/gateway.py` takes this when it's
next updated.

## 2026-12-26 · The example workflows an extension installs can run

`./factory add workflows` left each example workflow's source branch blank, and
`workflows.py show` refuses a workflow with a blank one, so none of the installed
workflows would run. `add` now writes the branch the pack came from. For a pack you
name with `--pack`, that's its repo's default branch. Git also ignores
`local-data/` now, where the extension keeps each run's record. Before this, a
commit of everything, as the loop makes, took those records with it.

Files: `scripts/extensions.py`, `.gitignore`, `tests/test_extensions.py`.

**Do:** if you added `workflows` before this, set `"ref": "main"` in the `source` of
each `workflows/<name>/workflow.json` where it's `""`. Run `git ls-files local-data`,
and if it lists anything, take it out of git with `git rm -r --cached local-data`.

## 2026-12-26 · An extension can ask whether a loop is running

After a power cut, `voice` and `projects` could say a loop was running when it
wasn't: each read the process number in `.loop/lock`, which another program can have
by then. The core now answers. `loop.running(folder)` gives yes, no, or `None` when
it can't tell, as with a loop in a container. `.loop/lock.guard` holds the machine's
name beside the process number, which is how it knows. The file stays on your machine.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing here. For the fix itself, run `./factory update voice` and
`./factory update projects` once you have this version.

## 2026-12-25 · An edit a reviewer or a hook stages is thrown away too

The loop throws away what the reviewer, the tests or a hook change in the checkout.
One that ran `git add` kept its change, so the tests could pass on it, or the next
round commit it. Now staged changes go too. Ori Neidich found and fixed this.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing.

## 2026-12-25 · A power cut can't leave a loop unable to start

A power cut leaves `.loop/lock` behind with the loop's process number in it. After
the restart another program could have that number, so the loop took itself for
already running and quit. It now also checks `.loop/lock.guard`, which the
operating system lets go when a loop ends for any reason.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing. If a loop from before this quits at once after a power cut, make
sure no loop is running in that clone, then delete `.loop/lock`.

## 2026-12-25 · Run one loop for each repo

The README now says so. Two loops on one repo, on two machines, can build the same
issue: the second one's push is refused, and it labels the issue `loop-blocked`.
Nothing in the loop has changed.

Files: `README.md`.

**Do:** if two machines run a loop on the same repo, stop one of them.

## 2026-12-25 · A release no longer conflicts in the changelog

Your entries, such as the one each extension adds, and a release's both go at the
top of this file, so taking a version stopped on a conflict here. Git now keeps
both sides. It works from the merge after the one that brings it.

Files: `.gitattributes`, `README.md`, `tests/test_release.py`.

**Do:** nothing. If this merge stops on `CHANGELOG.md`, keep both sides once more.

## 2026-12-25 · Preview the queue without losing unfinished work

`./factory run --dry-run` now skips completed epics without changing labels
or posting comments. It leaves the last run's status, stop request, processes
and uncommitted edits alone. The next real run still handles recovery.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing. Use `--dry-run` to see which issue the loop would take.

## 2026-12-25 · A requeued issue starts with a fresh build prompt

The first build of each run now gets the new plan alone. The previous run's
review and test output stay on disk until validation replaces them. Each retry
gets feedback from the round that just failed.

## 2026-12-25 · Publish the exact commit that passed validation

The loop checks that a saved checkout belongs to this repo and the issue's
branch before using it. If the branch moves during validation or before
publication, the loop blocks the issue. A push names the validated commit
directly, so a last-second branch change cannot substitute a different one.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** If a checkout changed, save any local work, restore the issue's
checkout on `loop/issue-N` in this repo and requeue the issue.

## 2026-12-25 · Extension commands preserve existing branches

Extension previews and installs now work in a detached checkout. Local
branches stay in place. The factory reuses a branch on GitHub only if its
tip still matches the latest merged pull request when the push happens.

Files: `scripts/extensions.py`, `tests/test_extensions.py`.

**Do:** If a push is refused, check the branch on origin for newer work
before trying again.

## 2026-12-25 · Keep unpublished commits when a checkout disappears

The loop checks a local branch against its pull request even if the
checkout is gone. If it cannot verify or remove the branch, it logs
`KEPT` and checks again on the next pass.

**In short:** Work your factory hasn't published yet is kept if its folder goes missing.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** Check the `KEPT` line before removing a branch by hand.

## 2026-12-25 · Only one loop starts in the same state folder

The loop takes an operating system lock before checking or replacing
the PID in `.loop/lock`. A competing start exits with code 1,
even during the first process's startup or recovery of a stale PID.
When a process dies the operating system releases its lock.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** Leave `.loop/lock.guard` in place between runs. Its presence
alone does not indicate a running loop.

## 2026-12-25 · Skip a ready issue whose pull request is already open

If an issue keeps its ready label after the loop opens a pull request, the
loop now skips it and checks the next issue. If the code host cannot list
the branch's open pull requests, the loop waits for a later poll before
taking that issue. A closed pull request still allows a retry.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing.

## 2026-12-25 · Match GitHub labels regardless of case

The loop reads GitHub ready and blocked labels the way the setup check
does. For example, Loop-Blocked now holds an issue or the first open step
of an epic. Label edits keep the configured spelling. Other trackers
still use exact matches.

Files: `scripts/adapters/repo/__init__.py`, `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing.

## 2026-12-25 · Stop a late hook from starting an abandoned run

If another call takes over a job while a `pre:invoke` hook runs, the gateway
now tells the first caller its run has closed. The call log keeps just the
one `abandoned` entry for that request, even if the hook blocks it.

Files: `scripts/gateway.py`, `tests/test_gateway.py`.

**Do:** nothing.

## 2026-12-25 · Retry a failed sign-in lookup on the next poll

If the tracker cannot say who is signed in, the loop skips assigned work
for that poll, including assigned sub-issues. It tries again on the next
poll and remembers a successful answer for the rest of the run.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing.

## 2026-12-25 · Check dependencies before updating an extension

An update now names missing requirements or extensions in a dependency
cycle and stops before changing the manifest. This keeps an update from
leaving two extensions that each prevent the other from being removed.

Files: `scripts/extensions.py`, `tests/test_extensions.py`.

**Do:** If an update stops, install the missing extension first or resolve
the circular requirements in the source before retrying.

## 2026-12-25 · Extension folders include translated filenames

The installer now reads literal UTF-8 paths from Git. It includes files
such as `日本語.md` even when Git usually quotes their names. If the
source listing fails, the installer stops before proposing a partial change.
If two new names refer to one file on disk, installation stops before
the second file can overwrite the first.

Files: `scripts/extensions.py`, `tests/test_extensions.py`.

**Do:** If a folder install missed files, run `./factory update <name>`
and review the proposed files.

## 2026-12-25 · Skip an issue when its sub-issues can't be read

If the lookup fails or GitHub returns an unreadable sub-issue, the loop logs
the error and leaves the issue ready. It skips that issue for the rest of the
pass, even as another epic's first child, and checks the next eligible issue.
A dry run makes the same choice. On a GitHub Enterprise Server from before
sub-issues, every issue is worked as itself.

Files: `scripts/loop.py`, `scripts/adapters/repo/github.py`, `tests/test_loop.py`,
`tests/test_adapters.py`.

**Do:** If a run with `--issue` exited after this error, rerun it once the
tracker can list sub-issues again. A running loop retries on its next poll.

## 2026-12-25 · The loop checks that the issue is open before pushing

The loop tries the final tracker check three times over about half a minute. If it
still fails, or returns an unknown state, the loop blocks the issue and keeps the commit and worktree locally. If the tracker can't
confirm the label changes, the loop exits with code 1 before polling again.
It skips closed issues. Only a confirmed open issue gets a push and a pull request.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** If this check blocks an issue, restore tracker access and confirm the
issue is still open. Check that `loop-blocked` is off and `loop-ready` is on.
Restart the loop if it stopped.

## 2026-12-25 · Get me started, whether or not you write code

Say "get me started" and the new `orientation` skill asks what you'd like to hand
over. For code, it carries on from wherever setup stopped, to your first issue. For
other work, such as a proposal or a quote, it takes your rules down as you say them,
writes a check from them and drafts the first one. That route needs no GitHub
account: it keeps everything in `company/work/`, which git ignores. `INSTALL.md` has
a part for it, *Without GitHub*, and Start here says which AI plan to use with real
customers' details.

**In short:** Say "get me started" and your agent takes you from setup to your first piece of work, even if you don't write code.

Files: `skills/orientation/SKILL.md`, `skills/README.md`, `AGENTS.md`, `INSTALL.md`,
`docs/start-here.md`.

**Do:** nothing, or say "get me started".

## 2026-12-25 · The setup check finds more, and stop stops at the next step

`./factory check` used to pass on a factory that couldn't run. It now fails when
`gh` is signed out, when the command `agent` or `reader_agent` starts with isn't
installed, when `origin` can't be reached, has no base branch or is still Sanvio
Labs' public repo, and when `loop-ready` is missing. It warns when only
`loop-blocked` is missing, and tells a GitHub plan that doesn't offer branch
protection apart from having no access to it. An adapter for another tracker or
code host is asked nothing about GitHub, and can answer for itself with
`signed_in()` and `markers()`.

`./factory stop` was only noticed between rounds, so a stop during a build still
ended in a pull request. The step under way now finishes and nothing after it
starts. The issue keeps its label, and the next run goes on from what was
committed.

The tests no longer fail now and then with `Directory not empty: 'objects'`: git
was repacking in the background while a test removed its repo.

**In short:** The setup check catches more of what stops a factory running, and `./factory stop` works partway through an issue.

Files: `scripts/check_setup.py`, `scripts/loop.py`, `scripts/extensions.py`,
`scripts/adapters/__init__.py`, `scripts/adapters/repo/__init__.py`,
`scripts/adapters/repo/github.py`, `README.md`, `skills/loop-control/SKILL.md`,
`scripts/README.md`, `tests/README.md`, `tests/quiet_git.py` and the tests.

**Do:** run `./factory check` once after you take this. It may name something it
used to miss.

## 2026-12-25 · A session transcript can no longer approve a change

When an agent finished with a blank reply, the loop read its diagnostics as the
reply. Codex, for one, prints its whole session there, so a line reading only
`VERDICT: PASS` in the plan, the test output or the code could count as the
reviewer's approval, and the loop opened a pull request nobody had reviewed. Now
only the reply counts: a blank plan stops the build, and a blank review is a
`FIX`. The diagnostics still go to `.loop/issue-N/reader_agent.stderr.txt`. A
Claude reviewer wasn't affected. Found and fixed by Ori (`0ri` on GitHub).

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** take this version if your `reader_agent` isn't Claude, then stop the loop
and start it again. Look over any open pull request it made whose
`.loop/issue-N/review.md` isn't a review.

## 2026-12-25 · Set up as a private copy

The README's *Set up* now creates your factory's repo as private, and says why
it's a clone and not a fork: a fork of a public repo stays public, and your
company notes and settings end up in your factory. Both guides keep this repo as
the `upstream` remote, so later versions are easier to bring in, and point `gh`
at your own repo. Forking is still there as a second option, for a factory you're
happy to have public.

Files: `README.md`, `INSTALL.md`.

**Do:** check that your factory's repo is private. To add `upstream` to one you
already have: `git remote add upstream
https://github.com/SanvioLabs/sanvio-factory-skeleton.git`, then
`gh repo set-default <you>/<your-factory>`.

## 2026-12-25 · Start here, and a guide your agent can follow

A first page for someone new, with a route for people who write code and one for
people who don't. `INSTALL.md` is the whole setup as steps a coding agent
follows: it asks what to call the factory and which repo to start with, checks
the tools, sets a spending limit, turns on the `projects` extension so the loop
works your own code, and runs one issue. It asks before it creates anything. The
README's Set up points to both, and its two references to sections elsewhere are
links now.

Files: `INSTALL.md`, `docs/start-here.md`, `docs/README.md`, `README.md`,
`.github/release.py`, `.github/workflows/ci.yml`, `tests/test_release.py`.

**Do:** nothing if your factory already runs. To work issues in a code repo of
yours, start at step 6 of `INSTALL.md`.

## 2026-12-24 · README corrections

`./factory run` waits for more issues rather than stopping when none are
ready, CI runs on pull requests and on pushes to `main` and `staging`, and a
`during` hook without `every` has no time limit. The `loop.json` table now
lists `ready_label`, `blocked_label`, `poll_seconds` and `worktree_dir`, and
the hook event's `v` key is named. Cross-references are links, so they work
on the docs site too.

Files: `README.md`.

**Do:** nothing.

## 2026-12-24 · Try the next version before it's released

README.md, *Updates*, now has *Trying the next version early*: merge `staging`
into a branch in a second working copy to run what the next release holds,
without touching your factory's `main`. With no factory yet, start a throwaway
one from `staging` in a private repo of its own.

Files: `README.md`.

**Do:** nothing, or try it: the commands are in *Updates*.

## 2026-12-24 · One more extension by name: evals

`./factory add evals` brings a test for the loop's reviewer: it runs it on
changes whose right answer is known, so you can compare two models or check an
edit to your rules.

**In short:** Measure how well your factory's reviewer catches mistakes, so you can compare models or rules.

Files: `extensions/known.json`, `README.md`,
`docs/specs/011-evals/SPEC.md`.

**Do:** nothing.

## 2026-12-24 · One more extension by name: findings

`./factory add findings` brings a way to work down a scanner's report, for
technical debt or security. It drafts a few tickets for the loop, and can scan
again before a fix's pull request opens.

**In short:** Turn a security or code scanner's report into a few tickets your factory can work on.

Files: `extensions/known.json`, `README.md`.

**Do:** nothing.

## 2026-12-24 · Make an extension of your own: new and try

`./factory new hello` makes an extension's starter files, and `./factory try
hello` checks it and runs its tests in a throwaway copy of your factory, with
nothing pushed. `./factory try hello hello Pat` runs its command there.
[`extensions/README.md`](extensions/README.md) has the steps.

**In short:** Start an extension of your own and test it safely before you share it.

Files: `scripts/make_extension.py`, `scripts/cli.py`, `scripts/extensions.py`,
`tests/test_make_extension.py`, `extensions/README.md`, `README.md`.

**Do:** nothing.

## 2026-12-24 · One command: ./factory

`./factory run`, `./factory check` and `./factory add voice` replace typing
`python3 scripts/loop.py run` and the rest. `./factory` on its own lists what
you can run. An extension can bring a command of its own, named in its
`extension.json`, such as `./factory voice`. On Windows, type `factory` in
Command Prompt and `./factory` in PowerShell; README.md says which characters
PowerShell can't pass. The scripts keep their paths, so hooks, schedules and
permission rules that name them still work.

`update` also follows an extension that moved to another folder in its repo.
You no longer edit `factory.json` first.

**In short:** Run, check and extend your factory with one command, `./factory`, on Mac, Linux and Windows.

Files: `factory`, `factory.cmd`, `scripts/cli.py`, `scripts/extensions.py`,
`scripts/check_setup.py`, `scripts/sessions.py`, `extensions/known.json`,
`.gitattributes`, `tests/test_cli.py`, and the guides.

**Do:** if you added extensions before this, run `./factory update <name>` for
each one whose command you want.

## 2026-12-24 · Four more extensions to add by name

`./factory add` now finds `discovery`, `review-replies`,
`pqc` and `voice` by name. README.md, *Extensions*, says what each one does.

**In short:** Add discovery, review replies, a post-quantum check or voice to your factory by name.

Files: `extensions/known.json`, `README.md`, `tests/test_extensions.py`.

**Do:** nothing, or add one: `./factory add discovery`.

## 2026-12-24 · projects and azure-devops are found in their new folders

Both extensions moved into `extensions/` in their repo, and
`extensions/known.json` now points there, so `add` still finds them by name.

Files: `extensions/known.json`.

**Do:** nothing. `./factory update` finds the new folder (the entry above).

## 2026-12-24 · Ordinary sessions can be logged too

`python3 scripts/sessions.py on` logs the sessions you hold with the agent
yourself, at the loop's `log_level`, to `.loop/sessions.log`: when each starts
and ends, that you asked and it answered, the files it changed, and what
failed. `debug` adds every tool and how long it took. It never logs what was
said, a command or a file's contents. `show` sums up the last ten. Off by
default, Claude Code only, and the setup check says when `loop.json` asks for
it and a clone hasn't turned it on.

Files: `scripts/sessions.py`, `scripts/logs.py`, `scripts/loop.py`,
`scripts/check_setup.py`, `scripts/extensions.py`, `scripts/README.md`,
`README.md`, `.gitignore`, `tests/test_sessions.py`.

**Do:** nothing, or `python3 scripts/sessions.py on` in each clone to turn it on.

## 2026-12-24 · Log levels

Each line in `.loop/loop.log` now has a level, `DEBUG`, `INFO`, `WARN` or
`ERROR`, after the time, and `"log_level"` in `loop.json` sets the lowest one
written. `debug` adds each step as it starts and each command with its exit
code and time. The default, `info`, logs the same events as before. For one
run, use `run --log-level debug` or `SANVIO_LOG_LEVEL`. An error or a warning
no longer repeats that word as its step.

Files: `scripts/logs.py`, `scripts/loop.py`, `scripts/extensions.py`,
`scripts/README.md`, `README.md`, `docs/specs/001-skeleton/SPEC.md`,
`tests/test_logs.py`, `tests/test_loop.py`, `tests/test_extensions.py`.

**Do:** if a script of yours reads `loop.log` by position, move it along one:
the level is now the second word. A search for `ERROR` or `WARN` still works.

## 2026-12-23 · How to take a new version

The README's new *Updates* section: with the skeleton as your `upstream`
remote, take a version by merging its tag on a branch and opening a pull
request.
Git keeps your changes, and a line you both changed is a conflict you settle
in that pull request.

Files: `README.md`.

**Do:** nothing until the next version. Then follow *Updates*.

## 2026-12-23 · The setup check looks at which repo gh works on

The README's *Set up* has a second option, a fork (`gh repo fork`), for a
factory you're happy to have public. A private copy comes first, since a fork
of a public repo stays public. Both keep this repo as `upstream` for releases
and end with `gh repo set-default`, and the setup check
has a new `repo` line: it fails when `gh` works on a repo other than
`origin`'s, which is where `gh repo fork` and an `upstream` remote leave it and
would send the loop's issues and pull requests to this repo, or when the repo
has issues off, as a fork starts.

Files: `README.md`, `scripts/check_setup.py`, `scripts/README.md`,
`scripts/adapters/repo/github.py`, `tests/test_check_setup.py`, `CHANGELOG.md`.

**Do:** run `python3 scripts/check_setup.py`. If the `repo` line fails, run
the fix it prints.

## 2026-12-23 · Monthly releases

`main` now changes once a month, on the month's last Tuesday, with a version
such as `2027.01` and notes on the
[Releases page](https://github.com/SanvioLabs/sanvio-factory-skeleton/releases). An
urgent fix still ships at once, as `2027.01.1`. Until a release, work collects on
`staging`. The jobs that do this run in Sanvio Labs' own repo only, so a copy
skips them.

Files: `.github/release.py`, `.github/workflows/release.yml`,
`.github/workflows/staging-issues.yml`, `.github/workflows/ci.yml`, `README.md`,
`tests/test_release.py`.

**Do:** nothing. To hear about each release, choose **Watch > Custom >
Releases** on the repo.

## 2026-12-23 · A picture of the gateway's hook points

The README's *The gateway* now shows where each hook runs around one call:
`pre:handoff`, `pre:request`, the checks and `pre:invoke` at `invoke`,
`during:` and each step's `pre:` and `post:` while the job runs, and
`post:invoke` and `post:request` at `finish`, with where a refusal and each
call-log line come from.

Files: `docs/gateway-hooks.png`, `README.md`, `docs/README.md`.

**Do:** nothing.

## 2026-12-22 · A GitHub rate limit no longer stops the container

At start the container checks that GitHub answers. It took GitHub's 403, sent to
a network that has used up its hourly limit, as no answer, and the loop didn't
start. Any answer counts now, and the same goes for the host that must not be
reachable.

Files: `.devcontainer/init-firewall.sh`, `tests/test_container.py`,
`.github/workflows/ci.yml`.

**Do:** rebuild the image: `docker build -t my-factory .devcontainer`.

## 2026-12-22 · The container clears away ended processes

Nothing in the container cleared away processes that had ended, so the loop
counted them as running: five of the factory's own tests failed there, and with
the default `test_command` no issue could pass. The image now starts through
`tini`, and `docker stop` reaches the loop, which ends its agent first. It also
has `ps`, which the loop uses to find an agent a killed run left behind. CI runs
the tests inside the container.

Files: `.devcontainer/Dockerfile`, `.devcontainer/start.py`,
`.devcontainer/devcontainer.json`, `tests/test_container.py`,
`.github/workflows/ci.yml`.

**Do:** rebuild the image: `docker build -t my-factory .devcontainer`.

## 2026-12-22 · Extensions can be added to a factory on Azure Repos

`extensions.py` opened its pull request with `gh`, so with your factory's own
repo on Azure Repos it pushed the branch and then failed. It now pushes the
branch and prints the address where you open the pull request.

Files: `scripts/extensions.py`, `tests/test_extensions.py`, `README.md`.

**Do:** take `scripts/extensions.py`. Nothing changes on GitHub.

## 2026-12-22 · The loop runs in a Docker Sandbox, on Azure DevOps

`.devcontainer/sandbox-setup.sh` gets a Docker Sandbox (`sbx`) ready for the loop
on Azure DevOps, and the README has the steps, including the one host to allow
and what to do when antivirus or a network inspects traffic.

Files: `.devcontainer/sandbox-setup.sh`, `README.md`, `tests/test_container.py`,
`docs/specs/005-team-run/SPEC.md`.

**Do:** nothing, unless you want to use one: see *In a Docker Sandbox* in the
README.

## 2026-12-22 · The container runs on Azure DevOps, and a failed commit blocks

The container's image now holds the Azure CLI. With the `azure-devops` extension's
settings in `loop.json`, the container also allows Azure DevOps and Microsoft's
sign-in, signs `az` in as the service principal you name, and gives git its
credential for Azure Repos. A GitHub factory's allowlist is unchanged.

Two fixes. A fresh container had no git name or email, so git refused to commit
the loop's work; it now uses your clone's, or `factory loop`. And the loop ignored
a refused commit: the tests passed on edits that never reached the branch. It
now blocks the issue with git's reason and opens no pull request.

Files: `.devcontainer/Dockerfile`, `.devcontainer/init-firewall.sh`,
`.devcontainer/start.py`, `.devcontainer/git-credential-azure`,
`.devcontainer/devcontainer.json`, `scripts/loop.py`, `tests/test_container.py`,
`tests/test_loop.py`, `.github/workflows/ci.yml`, `README.md`,
`docs/specs/005-team-run/SPEC.md`.

**Do:** take `scripts/loop.py` and rebuild the image: `docker build -t my-factory
.devcontainer`. For Azure DevOps, see *In a container* in the README.

## 2026-12-21 · azure-devops is an extension you can add by name

The Azure DevOps tracker and code host are released in
[Sanvio Factory extensions](https://github.com/SanvioLabs/sanvio-factory-extensions), and
`extensions/known.json` now lists them. With the extension added, the loop
takes its work from Azure Boards and opens pull requests in Azure Repos.
Sign-in goes through `az login` with your organisation's own Microsoft Entra
ID, and no token is kept. Tags are the loop's labels, epics and features are
worked child by child in backlog order, and the custom fields you name go into
the ticket. The `loop-control` skill now says how to read and label a work item
on Azure Boards as well as an issue on GitHub. SPEC-006 is marked complete, and
SPEC-007 and SPEC-008 in progress: each has its live proof still to run.

Files: `extensions/known.json`, `tests/test_extensions.py`, `README.md`,
`skills/loop-control/SKILL.md`, `docs/specs/006-loop-hooks/SPEC.md`,
`docs/specs/007-workflow-hooks/SPEC.md`, `docs/specs/008-adapters/SPEC.md`.

**Do:** to use it, `python3 scripts/extensions.py add azure-devops`, then follow
the setup lines it prints. Nothing changes on GitHub.

## 2026-12-21 · The loop talks to a tracker and a code host, not to GitHub

The loop reaches its work and its pull requests only through
[`scripts/adapters/repo/`](scripts/adapters/repo/): `loop.json`'s `tracker` and `code_host`, both
`github` by default, so a GitHub factory works as before. An extension can
add another, such as Azure DevOps. `fields` names custom fields a tracker
holds to add to the ticket. `check_setup.py` checks the adapters, their tools
and the base branch's protection through them (SPEC-008 Phase 1).

Files: `scripts/adapters/__init__.py`, `scripts/adapters/repo/__init__.py`,
`scripts/adapters/repo/github.py`,
`scripts/loop.py`, `scripts/check_setup.py`, `scripts/extensions.py`,
`tests/test_adapters.py`, `tests/test_loop.py`, `tests/test_check_setup.py`,
`README.md`, `scripts/README.md`.

**Do:** take `scripts/adapters/` with `loop.py`; the loop doesn't start without
it. A test or extension that patched `loop.GH` patches `adapters.repo.github.GH`
now.

## 2026-12-21 · The container starts when GitHub won't give its address list

GitHub limits unsigned requests per address, so on a busy shared address,
such as a CI runner's, the firewall couldn't read GitHub's address list and
the container wouldn't start. It now asks twice more, and if GitHub still
refuses, allows GitHub's hosts by name, as it does the agent's. The check
that GitHub answers and other hosts don't still runs.

Files: `.devcontainer/init-firewall.sh`, `tests/test_container.py`.

**Do:** nothing. Rebuild the image to take it.

## 2026-12-21 · The blocked label is loop-blocked

The loop's blocked label is now `loop-blocked`, to match `loop-ready`.
`blocked_label` in `loop.json` still sets it to anything you like.

Files: `scripts/loop.py`, `README.md`, `skills/loop-control/SKILL.md`,
`tests/test_loop.py`.

**Do:** rename the label on each repo the loop works, which keeps it on every
issue that has it: `gh label edit loop:blocked --name loop-blocked`. Or keep
the old name by setting `"blocked_label": "loop:blocked"` in `loop.json`.

## 2026-12-21 · Hooks around every call through the gateway

`hooks` entries marked `"for": "<caller>"` (or `"<caller>/<job>"`) now run
around calls through [`scripts/gateway.py`](scripts/gateway.py): before a hand-off, before the
request and the run, before and after each of the caller's own steps, at the
end, and beside a process the caller starts. A `pre:` hook with
`"on_fail": "block"` stops the call, recorded as refused there. The loop skips
those entries, and names a bad one of its own by its place in `loop.json`
(SPEC-007 T002, T003).

Files: `scripts/gateway.py`, `scripts/loop.py`, `tests/test_gateway.py`,
`tests/test_loop.py`, `README.md`.

**Do:** nothing.

## 2026-12-21 · One way in and out for every job a caller runs

[`scripts/gateway.py`](scripts/gateway.py) opens and closes each call to run a named job, whichever
way it started: chat, the loop, a schedule or another job. `invoke` refuses a
request already open or finished, the caller's own refusals, and a second open
run of the same job, and closes one left open past its timeout as `abandoned`.
`finish` closes it. Every call leaves exactly one line in
`.loop/calls/<job>.jsonl`. It's core, knows no caller, and nothing uses it yet:
the workflows extension is its first caller, and hooks around a call come next
(SPEC-007).

Files: `scripts/gateway.py`, `tests/test_gateway.py`, `scripts/extensions.py`,
`scripts/README.md`, `README.md`.

**Do:** nothing.

## 2026-12-21 · Your own commands before, during and after the loop and each step

`hooks` in `loop.json` runs your commands at any point of the flywheel without
editing `scripts/loop.py`: `pre`, `during` or `post`, then `loop`, `discover`,
`issue`, `shape`, `build`, `validate` or `scale`, and `post:pr` once a pull
request is merged or closed. Each gets one JSON event on stdin. A failure is a
`WARN`, or, with `"on_fail": "block"`, stops the step, so a scan can hold back
a pull request (SPEC-006). The runner is a module of its own,
[`scripts/hooks.py`](scripts/hooks.py), which the loop imports.

Metrics are the first hook: [`scripts/export.py`](scripts/export.py) sends the event to a file or an
endpoint, and the `metrics` setting is gone from the loop.

Files: `scripts/loop.py`, `scripts/hooks.py`, `scripts/export.py`,
`scripts/extensions.py`, `scripts/README.md`, `tests/test_loop.py`,
`tests/test_hooks.py`, `tests/test_export.py`, `README.md`,
`docs/specs/005-team-run/SPEC.md`, `docs/specs/006-loop-hooks/SPEC.md`.

**Do:** if your `loop.json` has `metrics`, the loop won't start. The error
prints the two `hooks` entries that do the same: paste them in and take
`metrics` out.

## 2026-12-21 · Metrics say when a pull request is merged or closed

With `metrics` on, the loop sends a second record for an issue once its pull
request is merged or closed: the same numbers, with `outcome` `merged` or
`closed` and GitHub's time for it in `pr_closed_at`. Every record now has that
key, `null` until then. So the metrics show what was accepted, not only what
was opened. It's sent once, when the loop next looks, so a merge made while no
loop runs is recorded at the next run (SPEC-005).

Files: `scripts/loop.py`, `tests/test_loop.py`, `README.md`,
`docs/specs/005-team-run/SPEC.md`.

**Do:** if you add up records, leave out the `merged` and `closed` ones, or
each accepted issue counts twice.

## 2026-12-21 · The container, fixed for a real Windows folder

Three things found by running it on Docker Desktop for Windows:

- **Line endings.** Every text file now keeps LF in a Windows checkout. With
  CRLF on disk, git inside the container called every file modified, and a
  commit made there would have rewritten them all.
- **A checkout that went with its container.** `docker run --rm` takes the
  loop's checkouts with it, and git's record of them stayed in the shared
  clone, so the next run couldn't take an unfinished issue again, and a merged
  one's branch was never removed. The loop now drops that one record.
- **The README's `docker run` line** works in PowerShell as written.

Files: `.gitattributes`, `scripts/loop.py`, `tests/test_loop.py`,
`tests/test_container.py`, `README.md`.

**Do:** on Windows, clone again, so files already on disk as CRLF come back
as LF.

## 2026-12-21 · A container that runs on Windows, with an egress allowlist

[`.devcontainer/`](.devcontainer/) builds a Linux image with `docker build` alone: Python,
git, the GitHub CLI and Claude Code, as a user of its own. It runs on Docker
Desktop for Windows as well as macOS and Linux, as a dev container or
headless with `LOOP_MODE` (`run`, `once`, `issue:N`), exiting with the loop's
code. At start, `init-firewall.sh` lets outbound traffic reach only GitHub,
the agent's API and the hosts in `loop.json`'s `egress_allow`, checks that it
holds, and the loop doesn't start if it can't. Sign-ins come from
`GH_TOKEN` and `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN`, never the
image. `.gitattributes` keeps the container's scripts LF in a Windows
checkout. CI builds the image and checks the allowlist (SPEC-005).

Files: `.devcontainer/`, `.gitattributes`, `.github/workflows/ci.yml`,
`tests/test_container.py`, `README.md`.

**Do:** nothing, unless you want it: the README's *In a container* has the
two commands.

## 2026-12-21 · Epics in order, stop on a blocked issue, metrics, and the hook off by default

From SPEC-005:

- **Epics.** Label an issue with GitHub sub-issues `loop-ready`, and the loop
  works its sub-issues one at a time, in order, each to its own pull request,
  holding the epic while the next one is blocked, someone else's or waiting on
  its merge. When every sub-issue is closed, the epic's label comes off.
- **`stop_on_block`**, `false` by default: `true` takes no issue while any open
  issue is blocked.
- **`metrics`**: one JSON record per finished issue, appended to a file, POSTed
  to an endpoint with a bearer token from an environment variable, or both.
  Numbers and states only; a failed push is a `WARN`.
- **The pre-commit hook is off by default.** The setup check no longer fails
  without `core.hooksPath`; `"pre_commit": true` makes it require it. CI still
  runs the hook over every file.

Files: `scripts/loop.py`, `scripts/check_setup.py`, `tests/test_loop.py`,
`tests/test_check_setup.py`, `README.md`, `AGENTS.md`, `gates/README.md`,
`.githooks/pre-commit`.

**Do:** nothing. To keep the hook required, add `"pre_commit": true` to
`loop.json`.

## 2026-12-21 · The tests run in PowerShell on Windows too

CI's Windows job now runs the suite a second time in PowerShell, the shell a
Windows user types into, as well as in Git Bash. Its first run found one test
that called `os.kill(pid, 0)` for real: on Windows that is a Ctrl-C to the
whole console, which ended the PowerShell running the tests. The loop itself
never does this (`pid_alive` asks kernel32 on Windows); the test now answers
`os.kill` for it.

Files: `.github/workflows/ci.yml`, `tests/test_loop.py`.

**Do:** nothing.

## 2026-12-21 · Pull requests and comments say where the loop kept its state

A loop run from `projects.py` keeps its plan, test output and review in
`.loop/projects/<name>/issue-N/`, but its pull request and its blocked
comments said `.loop/issue-N/`. They now name the folder the loop used,
relative to the factory, and so does the message when the loop is already
running. A loop with its state in `.loop/` reads as before. Found by running
the `projects` extension on a real issue (SPEC-004 T012).

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing.

## 2026-12-21 · projects is an extension you can add by name

`python3 scripts/extensions.py add projects` turns on the `projects`
extension, from the new public repo
[`SanvioLabs/sanvio-factory-extensions`](https://github.com/SanvioLabs/sanvio-factory-extensions). It runs the loop on each code
repo cloned under `projects/`, with your factory's `AGENTS.md` first in every
prompt and each project's loop state kept in the factory. A project's own
`loop.json` sets how it's tested and may set only `test_timeout`, `base` and
the two labels besides. Needs the loop from the entry below.
[SPEC-004](docs/specs/004-projects/SPEC.md) has the design.

Files: `extensions/known.json`, `README.md`, `tests/test_extensions.py`.

**Do:** nothing, unless you want it: `add projects`, then its setup lines.

## 2026-12-21 · The loop can keep its state elsewhere and lead every prompt with given rules

`Loop` takes two optional arguments: `state`, the folder for its lock, log,
status and issue folders (`.loop/` in the repo unless given), and `preamble`,
text that starts every prompt it sends. Both default to what the loop did
before, so nothing changes unless something passes them. They are the seam
the `projects` extension (SPEC-004) uses to run the loop on a repo under
`projects/` with the factory's rules and its state kept in the factory.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing.

## 2026-12-21 · The README's pictures hold still

The README's four animations played on a loop that can't be paused, which is
hard going for anyone sensitive to motion or reading at their own pace. Each
now shows as a still of its last complete frame, with a link to the animated
version. The pictures' descriptions are unchanged.

Files: `README.md`, `docs/README.md`, `docs/one-issue-through-the-loop.png`,
`docs/where-it-goes.png`, `docs/main-loop.png`, `docs/mistake-to-rule.png`.

**Do:** nothing.

## 2026-12-21 · Support, security reporting and a fuller set-up

The README now says how to give the factory a repo of its own to push to, the
two labels to create, and that the loop needs an agent CLI (Claude Code or
Codex). It says where to run the loop safely, since the loop runs tests on
code an agent wrote, as your user. Support is best effort, fixes land on
`main` only, and `SECURITY.md` says how to report a problem privately. The
pre-commit hook is described as what it checks: credential files, AWS access
key IDs and private keys. Stale lines in the README and the specs are fixed.

Files: `README.md`, `SECURITY.md`, `AGENTS.md`,
`docs/specs/001-skeleton/SPEC.md`, `docs/specs/002-open-factory-spec/SPEC.md`,
`docs/specs/003-extensions/SPEC.md`.

**Do:** nothing. If you run the loop as your everyday user, read *Where to run
it* in the README.

## 2026-12-19 · The pre-commit hook is optional

Set `"pre_commit": false` in `loop.json` and the setup check warns, rather
than fails, while `core.hooksPath` is unset. CI now runs the same hook over
every tracked file on each pull request and push, with
`PRE_COMMIT_ALL=1 sh .githooks/pre-commit`, so a credential file or a failing
gate is still caught before a merge. The hook stays on by default.

Files: `scripts/check_setup.py`, `.githooks/pre-commit`,
`.github/workflows/ci.yml`, `tests/test_check_setup.py`, `README.md`,
`AGENTS.md`, `gates/README.md`, `docs/specs/001-skeleton/SPEC.md`.

**Do:** nothing to keep the hook. To turn it off, add `"pre_commit": false` to
`loop.json`.

## 2026-12-19 · An extension turns on, off and on again without a hand clean-up

Two things the first live `add workflows` and `remove workflows` found, in a
sandbox factory. `tests/test_extensions.py` required `factory.json` to be
empty, so a factory with an extension on failed its own CI; it now checks the
file is sound and canonical, whatever it lists. And each run left its
`extension/<op>-<name>` branch behind locally, so the next run of the same
name was refused until a person deleted it. The local branch now always goes,
and one left on origin is deleted when its pull request was merged; an open
or unmerged one still stops the run.

Files: `scripts/extensions.py`, `tests/test_extensions.py`.

**Do:** nothing.

## 2026-12-18 · Extensions: turn a capability on or off as a pull request

`scripts/extensions.py` adds an extension from another git repo, updates it,
or takes it out, and each opens a pull request: `add`, `update`, `remove` and
`list`, each with `--dry-run`. Sources are pinned to a full commit and fetched
with no checkout, so nothing in them runs. `factory.json` records every file
an extension placed and its hash; `remove` takes out exactly those, keeps any
you've changed, and gives back the factory it found. `check_setup.py` now
fails when a file an extension placed is missing. The loop is unchanged and
never reads `factory.json`. A pack can bring a file each item names, such as
a workflow's blueprint. `workflows`, the first extension, arrives with its
`extension.json` in Sanvio Factory.

Files: `scripts/extensions.py`, `factory.json`, `extensions/`,
`scripts/check_setup.py`, `tests/test_extensions.py`,
`tests/test_check_setup.py`, `README.md`, `AGENTS.md`, `docs/extensions.png`,
the folder READMEs.

**Do:** nothing until you want an extension. Then run
`python3 scripts/extensions.py add <name> --dry-run` to see what it writes.

## 2026-12-18 · An agent's reply is its stdout, so Codex works as the loop's agent

What an agent said is now what it printed on stdout. Its stderr is kept in
`.loop/issue-N/<agent>.stderr.txt`, and is added to the reply only when the
agent fails or prints nothing on stdout, so the reason it failed is still
seen. `codex exec` prints its whole session on stderr, the prompt included, so
before this the plan and review the next agent read carried Codex's full
transcript, and a `VERDICT` line in it could decide the round. The README
says how to set Codex as both agents.

Files: `scripts/loop.py`, `tests/test_loop.py`, `README.md`.

**Do:** nothing.

## 2026-12-18 · A merged or closed pull request's checkout is removed

Issue checkouts no longer pile up in `~/.sanvio-loop/`. Before each pick, the
loop removes the checkout and local `loop/issue-N` branch of every issue whose
pull request was merged or closed, marks its row `merged` or `closed` in
`status.json`, and logs a `CLEANUP` line. A checkout holding changes nobody
committed, or a branch with commits the pull request doesn't have, is kept,
with one `KEPT` line a run saying why. A dry run removes nothing.

Files: `scripts/loop.py`, `tests/test_loop.py`, `README.md`.

**Do:** nothing. The first run after updating removes the checkouts of pull
requests already merged or closed.

## 2026-12-18 · A blocked issue's comment says what to fix

The comment on a blocked issue now names the right thing to change before it's
tried again. A change that kept failing still says to fix the ticket. One that
went over `max_issue_cost_usd` says to raise the budget or split the issue.
One stopped by an agent that failed, a checkout, a push or GitHub says to fix
what stopped it on the machine, whose log is `.loop/loop.log`. Before, every
block said to fix the ticket's Done means.

Files: `scripts/loop.py`, `tests/test_loop.py`.

**Do:** nothing.

## 2026-12-18 · The changelog entry is part of every change, whatever the ticket says

[`AGENTS.md`](AGENTS.md) now says that a change's `CHANGELOG.md` entry, and a
folder README's row for a file it adds, are always in scope: a ticket's *Out
of scope* never excludes them. Before, a ticket that said "every other file is
out" and the rule that asks for a changelog entry disagreed, and the agent had
to pick one. The issue template says the same.

Files: `AGENTS.md`, `.github/ISSUE_TEMPLATE/loop-task.md`.

**Do:** nothing. A ticket no longer needs wording such as "plus whatever this
repo's rules require".

## 2026-12-18 · An agent no longer outlives the loop that started it

Each agent and test command now runs in a process group of its own. A
timeout, Ctrl-C, a closed terminal or a `kill` ends it and everything it
started, and the log says what stopped the loop. A loop killed outright
(`kill -9`, a power cut) used to leave its build agent editing the checkout
with nobody watching. Now the next run ends that agent before it takes the
issue again, once it's sure the pid is still the same process, and puts that
issue's checkout back to its branch's last commit, so a half-finished edit
never reaches the next build. A checkout an issue that ended cleanly left
keeps any change a person made in it.

Files: `scripts/loop.py`, `tests/test_loop.py`, `README.md`.

**Do:** nothing.

## 2026-12-18 · The README explains the harness, with pictures

The README now covers where things live and where something new goes, how one
`AGENTS.md` serves every tool, rules versus enforcement, gates, and the
flywheel with the mistake-to-rule loop. Five pictures from Sanvio Factory
come with it, each one showing only what this skeleton has.

Files: `README.md`, `docs/README.md`, `docs/*.gif`, `docs/where-things-live.png`.

**Do:** nothing.

## 2026-12-17 · The loop's tests can be skipped

`"test_command": ""` in `loop.json` skips the loop's test step, so a team can
start before its project has tests. A round then passes on the reviewer
alone, and the reviewer is told no tests ran. The log, `status.json`, the pull
request and the issue comment all say the change is untested, and
`scripts/check_setup.py` warns while it's empty. Tests stay on by default.

Files: `scripts/loop.py`, `scripts/check_setup.py`, `tests/`, `README.md`, `skills/loop-control/SKILL.md`.

**Do:** nothing.

## 2026-12-17 · Tested on Linux, macOS and Windows

CI runs the whole suite on Ubuntu (Python 3.9 and 3.13), macOS and Windows.
Four Windows fixes came with it. The lock no longer calls `os.kill`, which
on Windows ends the process it was only meant to check, so starting a second
loop could have killed the first. Commands in `loop.json` keep their
backslashes. Files and agent output are read and written as UTF-8. And
`status.json` is retried when Windows refuses to replace it while something
reads it.

Files: `scripts/loop.py`, `scripts/check_setup.py`, `tests/`, `.github/workflows/ci.yml`, `README.md`.

**Do:** on Windows, name a `.cmd` agent with its extension in `loop.json`.
Branch protection that required the old check names needs the four new ones.

## 2026-12-17 · No issue goes unseen, and no issue stays "working"

The loop asks GitHub only for open issues labelled `loop-ready`, up to 1,000,
instead of the 50 newest open issues of any label, so an old ready issue in a
busy repo is no longer missed. When the loop starts, any issue
`.loop/status.json` still shows as working (from a run that crashed or was
killed) is marked `interrupted`, with an ERROR line saying where it stopped.

Files: `scripts/loop.py`, `tests/test_loop.py`, `skills/loop-control/SKILL.md`.

**Do:** nothing.

## 2026-12-17 · The setup check reads branch protection

`scripts/check_setup.py` now fails when the base branch (`base` in
`loop.json`, else `main`) doesn't require a pull request and at least one
check, since CI can report a failure without blocking the merge. It warns
when it can't read the protection, and never passes then.

Files: `scripts/check_setup.py`, `tests/test_check_setup.py`.

**Do:** run `python3 scripts/check_setup.py` and fix any FAIL.

## 2026-12-17 · A dollar budget per issue

`max_issue_cost_usd` in `loop.json` blocks an issue once its agents have
reported spending more than that, checked before each agent starts. `0`, the
default, means no budget, and a value that isn't a number stops the loop
before it starts. A `claude` agent now runs with `--output-format json` so it
reports its cost, and each issue's spend shows as `cost_usd` in
`.loop/status.json`.

Files: `scripts/loop.py`, `tests/test_loop.py`, `README.md`.

**Do:** set `max_issue_cost_usd` in `loop.json`.

## 2026-12-17 · The first skeleton

The folders, a README in each, the loop, a setup check, two skills, a reviewer
agent, the pre-commit hook and CI. The loop is the one-file version Sanvio
Factory shipped on 2026-10-09, with checkouts in `~/.sanvio-loop/`.

Files: everything.

**Do:** `git config core.hooksPath .githooks`, then `python3 scripts/check_setup.py`.
