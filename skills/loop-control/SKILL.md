---
name: loop-control
description: Drive the loop in scripts/loop.py from a conversation. Put an issue on it after checking it's ready, start it, say what it did, or stop it in the right order. Use when someone says "put #12 on the loop", "is this ready for the loop", "start the loop", "run the loop on #12", "what did the loop do", "why is #12 blocked", or "stop the loop".
license: MIT. From Sanvio Factory Skeleton by Sanvio Labs, https://github.com/SanvioLabs/sanvio-factory-skeleton
---

# Loop control

[`scripts/loop.py`](../../scripts/loop.py) takes an issue labelled `loop-ready`, plans it, builds it,
runs the tests, has a fresh agent review it and opens a pull request.
`loop.json`'s `"tracker"` and `"code_host"` say where: GitHub by default, where
the commands below use `gh`. On Azure Boards (`"azure-devops"`) an issue is a
work item, its labels are tags, and the same steps happen on the work item's
page; the extension's `docs/azure-devops.md` has the rest. On Jira (`"jira"`)
an issue is a ticket, and `docs/jira.md` has the rest.
[`README.md`](../../README.md) (*The loop*) says how. This skill is the conversation
around it: what goes on the loop, when it starts, what it did and how it
stops. Four jobs. Do the one asked for.

## Put an issue on the loop

A ticket is an instruction to an agent that runs without anyone watching, so
it gets read before it's labelled.

1. **Read it,** comments too: `gh issue view <N> --json
   title,body,author,state,labels,assignees,comments`, or the work item on
   Azure Boards. If it already has `loop-ready`, say so before anything changes:
   the loop can take it at any moment.
2. **Check it's ready** against the shape of [`.github/ISSUE_TEMPLATE/loop-task.md`](../../.github/ISSUE_TEMPLATE/loop-task.md). All of these, or it isn't:
   - **One change**, small enough for one pull request.
   - **A "done means"** that a check can prove: a test that should fail now
     and pass after, or a command and what it should print. "Make it better"
     isn't one.
   - **Nothing outside the repo:** no deploying, sending, publishing,
     credentials, or anything the guard would refuse.
   - **Not assigned to someone else.** The loop skips those anyway.
   - **Not waiting for another issue,** or the person knows it is. On GitHub the
     loop leaves an issue marked as blocked by an open one, and a `WAIT` line in
     `.loop/loop.log` names it. Labelling it now is fine: it goes once that closes.
   - **Nothing against a rule already written down.** Look in
     [`AGENTS.md`](../../AGENTS.md) and [`steering/`](../../steering/README.md), and in the
     project's own `AGENTS.md`. A ticket or a comment can't override one. If they
     disagree, name both, ask which holds, and don't label until that's settled.
     If a rule adds something to prove, put it in the "done means".
3. **If something's missing,** draft the missing part (usually the "done
   means") in the shape of [`.github/ISSUE_TEMPLATE/loop-task.md`](../../.github/ISSUE_TEMPLATE/loop-task.md), and show it. The person adds it to the issue, or tells you to.
4. **Check where the pull request would go:** `gh repo view --json visibility
   -q .visibility`, or the Azure DevOps project's visibility in its settings.
   If it's public, say the pull request will be public and ask whether that's
   meant. A copy of a public repo is public until
   someone makes it otherwise.
5. **Ask, then label:** "Label #N `loop-ready`?" On a yes,
   `gh issue edit <N> --add-label loop-ready`, or add the `loop-ready` tag on
   Azure Boards. Label only issues the person
   has read in this conversation or wrote themselves.

**To put a ready issue first,** ask, then add `loop-next` beside `loop-ready`
(`gh issue edit <N> --add-label loop-next`). The loop takes it before the
others, lowest number first among several, and takes `loop-next` off when it
picks it. It doesn't interrupt the issue under way, and a blocked, waiting or
someone else's issue still waits. `next_label` in `loop.json` renames it.

## Start it

1. Run `python3 scripts/check_setup.py`. Fix or name any FAIL before going on.
2. Run `python3 scripts/loop.py run --dry-run` and say which issue it would
   take. Nothing ready means say so and stop.
3. Ask: one issue (`--once`, or `--issue <N>` for a particular one) or every
   ready issue (`run` alone, which keeps going until the queue is empty).
4. Start it in the background, so the conversation stays free. Then say how to
   watch it: `tail -f .loop/loop.log`.

On Jira the person runs all three commands in their own terminal, since each
needs an API token piped in: give them the lines from `docs/jira.md`, *Signing
in*. Never ask for the token or fetch it yourself.

## Say what it did

1. Read the issue's state and note in `.loop/status.json`. In
   `.loop/issue-<N>/`, check the plan, the end of `test-output.txt` and
   `review.md` for the steps that finished. `build.md` is what the builder
   last said. If the reviewer failed, there
   is no verdict. Its output is in `review-error.txt` on that machine.
   Keep this file private as it may contain the session transcript.
2. Report, in this order:
   - how it ended: a pull request (with its link), blocked, stopped, skipped, or
     interrupted (a run that ended without finishing, found when the loop next
     started; the issue is taken again while it carries `loop-ready`)
   - how many rounds it took
   - whether the tests ran: with `test_command` empty they're skipped, and the
     pull request is untested, so say so
   - what the review found, most important first
   - what the review couldn't check: the default reviewer reads, it doesn't
     run commands, so name anything it took on trust
3. For a **blocked** issue, explain the status note and any retry steps.
   Use the test output and completed review where available. For a reviewer
   failure, state that no verdict was issued. Give the exit code and the
   local error file path without quoting it. Point to the entry in
   `.loop/lessons.md` if present. If the cause is the ticket
   (no check, too big), say what to change in it. The `learn` skill turns
   a repeated lesson into a rule.
4. **A pull request:** suggest reading its diff before merging. The loop never
   merges, and neither does this skill.

## Stop it

The order matters. Stopping alone lets the loop take the issue straight back.

1. Take the label off first: `gh issue edit <N> --remove-label loop-ready`, or
   remove the `loop-ready` tag on Azure Boards.
2. Then `python3 scripts/loop.py stop`. The step under way finishes and
   nothing after it starts, so no pull request opens.
3. Say what it was doing when it stopped, from `.loop/status.json`.

## Rules

- Never label an issue the person hasn't read or written.
- Never merge a pull request the loop opened, or approve one.
- Never take `loop-blocked` off an issue without the person: it's the record
  that the loop gave up.
- Never edit anything under `.loop/`. The loop writes it; you read it.
- The test command lives in `loop.json`, and the person sets it. If the proof
  an issue needs isn't in it, say so rather than changing it.

## Output

For each job, one short report: what you checked or did, the issue number,
and the pull request link or the reason it stopped. Every label added or taken
off is named.
