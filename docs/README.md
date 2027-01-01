# Docs

Longer write-ups that don't belong in a rule or a skill.

| Folder | Holds |
|---|---|
| [`start-here.md`](start-here.md) | The first page for someone new: a route for people who write code, with the line to give an agent, and one for people who don't |
| [`first-run-in-a-container.md`](first-run-in-a-container.md) | One issue worked in Docker, step by step, on Windows, macOS or Linux, and what each message means |
| [`release-2026.12.4.md`](release-2026.12.4.md) | Replacement release note with the complete reviewer security update and audit steps |
| [`gateway.md`](gateway.md) | How something that runs named jobs opens and closes each run through [`scripts/gateway.py`](../scripts/gateway.py), and how to put hooks around one |
| [`specs/`](specs/) | One folder per feature, `specs/<NNN>-<name>/SPEC.md`: what it must do, how to check it, and the questions still open |
| `*.png` | The pictures in the [README](../README.md), from Sanvio Factory. Each one shows only what this skeleton has. Four are stills of an animation, its last complete frame, since an animation that loops can't be paused. The animations are on the docs site, under `docs.sanviolabs.com/media/skeleton/`, so every checkout is smaller |
| `gateway-hooks.png` | Where hooks run around one call through `scripts/gateway.py`, for [`gateway.md`](gateway.md), drawn for [SPEC-007](specs/007-workflow-hooks/SPEC.md) |
| `extensions.png` | How `add`, `update` and `remove` reach your factory, drawn for [SPEC-003](specs/003-extensions/SPEC.md) |
| [`release-2026.12.2.md`](release-2026.12.2.md) | Corrected GitHub release text for the maintainer to publish, with the Codex budget exception |
