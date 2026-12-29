# The gateway

[`scripts/gateway.py`](../scripts/gateway.py) is one way in and one way out for anything that runs
named jobs, such as an extension's workflows, whichever way a run starts: from
chat, the loop, a schedule or another job
([SPEC-007](specs/007-workflow-hooks/SPEC.md)). You need this page only if you're
writing something that calls it, or adding a hook around such a job. The loop
doesn't use it for its own issues.

## Opening and closing a run

| Command | Does |
|---|---|
| `gateway.py invoke <job> --caller <name> --as chat\|loop\|schedule` | Opens a run and prints `run <id>`, or refuses |
| `gateway.py at <run> pre:draft` | Runs the hooks before or after a step the caller names |
| `gateway.py finish <id>` | Closes the run |

`invoke` checks, in this order:

- **The request id.** A loop or scheduled call must give one, and no request runs
  twice.
- **The caller's own refusals**, if it has any.
- **One open run of a job at a time in each checkout.** A run left open past its
  timeout (30 minutes unless the caller says) is closed as `abandoned` by the
  next call.

## The call log

Every call leaves one line in `.loop/calls/<job>.jsonl`: `done`, `failed`,
`refused` with the step, or `abandoned`. Lines are kept 90 days, or
`SANVIO_KEEP_DAYS`, and none are dropped while `SANVIO_HOLD` is on. A line that
can't be read, as a power cut can leave, is moved to `<job>.jsonl.bad` with a
`WARN` line, and the job carries on.

## Hooks around a call

They go in the same `hooks` list in `loop.json` as the loop's own
([README](../README.md#hooks)). An entry with `"for": "<caller>"`, or
`"<caller>/<job>"` for one job, is the gateway's, and the loop neither checks nor
runs it.

| Point | When |
|---|---|
| `pre:handoff` | Before anything else, for a call with a parent |
| `pre:request` | Before the checks, for every call |
| `pre:invoke` | Once the run is open |
| `pre:` and `post:` each step the caller names | At `gateway.py at` |
| `post:invoke`, then `post:request` | At `finish` |
| `during:request`, `during:invoke` | Beside a process the caller starts |

- **Stopping a call:** `"on_fail": "block"` works at the `pre:` points. It stops
  the call there, recorded as refused at that point.
- **A job's own hooks**, passed by its caller, run after the factory's and can't
  change one.
- **What a hook is told:** the call's keys, never the caller's input.
- **Where they come from:** they're read once, when the call opens. In a checkout
  linked with `git worktree`, as the loop's are, they come from the main folder's
  `loop.json` and run from the main folder. If the main folder can't be found, as
  with a bare repo, the call is refused.

![One call through the gateway. A caller (chat, the loop, a schedule or another job) runs invoke. pre:handoff runs for a call with a parent, then pre:request for every call, then the checks (dedupe, policy, lock), then pre:invoke once the run is open, and the caller gets its run id. A block at pre:handoff, pre:request or pre:invoke, or a no from the checks, ends the call as refused, and the refusal is a line in the call log. While the job runs, during: hooks run beside it, and gateway.py at runs pre: and post: each step it names. finish runs post:invoke, writes the done or failed line to the call log, then runs post:request.](gateway-hooks.png)
