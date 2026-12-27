# Docs

Longer write-ups that don't belong in a rule or a skill.

While the 2026.12.4 advisory is active, the external docs build can run
`python3 .github/release_notice.py dist/skeleton/releases/index.html`
after rendering and before deployment. Adjust both paths to the build.
This inserts a notice before the staging preview. A stable page with no
preview stays unchanged. Stop on a layout error and inspect the generated
page. Retire the step when the site carries its own notice or the advisory
ends, then rebuild from source. This repo does not deploy the docs site.

| Folder | Holds |
|---|---|
| [`start-here.md`](start-here.md) | The first page for someone new: a route for people who write code, with the line to give an agent, and one for people who don't |
| [`release-2026.12.4.md`](release-2026.12.4.md) | Replacement release note with the complete reviewer security update and audit steps |
| [`specs/`](specs/) | One folder per feature, `specs/<NNN>-<name>/SPEC.md`: what it must do, how to check it, and the questions still open |
| `*.gif`, `*.png` | The pictures in the [README](../README.md), from Sanvio Factory. Each one shows only what this skeleton has. The README shows a still `.png` of each animation, its last complete frame, and links the `.gif`, since an animation that loops can't be paused |
| [Release dates](../.github/release_dates.py) | After rendering both docs sites, run `python3 .github/release_dates.py dist/skeleton/releases/index.html releases.json` for each build before deploying. Supply a GitHub releases array with tag_name and published_at for every displayed release. Stop on missing data or a layout error. |
| `gateway-hooks.png` | Where hooks run around one call through `scripts/gateway.py`, for the README's *The gateway*, drawn for [SPEC-007](specs/007-workflow-hooks/SPEC.md) |
| `extensions.png` | How `add`, `update` and `remove` reach your factory, drawn for [SPEC-003](specs/003-extensions/SPEC.md) |
| [`release-2026.12.2.md`](release-2026.12.2.md) | Corrected GitHub release text for the maintainer to publish, with the Codex budget exception |
