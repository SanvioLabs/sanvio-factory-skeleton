# Sanvio Factory Skeleton

Built and maintained by [Sanvio Labs](https://sanviolabs.com).

The smallest Sanvio Factory that still does the job: an issue goes in, an agent
plans it and builds it in a checkout of its own, the tests run, a second agent
that never edits reviews it, and a pull request comes out for a person to
decide on.

Everything else Sanvio Factory does (more projects at once, dashboards, evals,
other trackers, workflows) is an extension you switch on, at a version you pin.
Your factory's files stay in your repo, and an update arrives as a pull request
you read before it changes anything.

**Status: in design.** Nothing here runs yet. The design is
[`docs/specs/001-skeleton/SPEC.md`](docs/specs/001-skeleton/SPEC.md).

## Licence

MIT ([`LICENSE`](LICENSE)). Parts that came from elsewhere keep their own
licence, and their folder says which.
