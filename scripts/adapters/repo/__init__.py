"""Where the loop's work comes from and where its pull requests go: the tracker and code host interfaces
(SPEC-008). github.py is the built-in one; an extension can add another here, such as azure_devops.py.

A file here has a class Tracker, a class CodeHost, or both, built on the ones below. Every item comes back in one
shape, item() below.
From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
"""
from adapters import Adapter


def item(number, title, body, markers, assignees, state):
    """One work item as the loop reads it, whatever the tracker calls its parts. state is open or closed."""
    return {"number": int(number), "title": title or "", "body": body or "", "markers": list(markers),
            "assignees": list(assignees), "state": str(state).lower()}


def has_marker(issue, cfg, key):
    """Compare GitHub labels as the setup check does, keeping their spelling for edits."""
    label = cfg[key]
    if cfg.get("tracker", "github") == "github":
        wanted = label.lower()
        return any(name.lower() == wanted for name in issue["markers"])
    return label in issue["markers"]


class Tracker(Adapter):
    """Where the work items live. Markers are named by loop.json's ready_label and blocked_label."""

    METHODS = ("me", "ready", "blocked", "children", "state", "mark", "comment", "fields")
    has_fields = True  # False for a tracker with no custom fields, where loop.json's "fields" is refused
    NEW_MARKER = ""  # the command that makes a marker, with {} for its name, for a tracker where each has to exist first

    def markers(self):
        """Every marker the tracker has, by name, for scripts/check_setup.py. None where one needs no making, as a
        tag doesn't, or the adapter can't say."""
        return None

    def me(self):
        """Who the loop acts as."""
        raise NotImplementedError

    def ready(self):
        """Open items carrying the ready marker, as item()s, oldest first."""
        raise NotImplementedError

    def item(self, number):
        """One item as item() has it, with two keys more: url, its link, and comments, each with author, at and body,
        oldest first. A third, refused, says why the loop won't take it, where its text alone decides that. For a page
        or a person: the loop never asks. None where the adapter can't, as one from before
        2027.01."""
        return None

    def blocked(self):
        """Every open item carrying the blocked marker, as item()s with at least a number and a title."""
        raise NotImplementedError

    def children(self, number):
        """An epic's or feature's child items, as item()s, in the tracker's own order. [] when it has none."""
        raise NotImplementedError

    def blockers(self, number):
        """The open items the tracker says block this one, each as a person names it: #13, or owner/repo#13 for one
        elsewhere. The loop leaves the item until there are none. Never a title: these go in the log. [] where the
        adapter can't read them, as one from before 2027.01."""
        return []

    def state(self, number):
        """open or closed."""
        raise NotImplementedError

    def mark(self, number, add=(), remove=()):
        """Add and remove markers."""
        raise NotImplementedError

    def comment(self, number, text):
        """One comment on the item."""
        raise NotImplementedError

    def fields(self, number):
        """The fields loop.json's "fields" names, read-only, as {name: text}."""
        raise NotImplementedError


class CodeHost(Adapter):
    """Where the loop's branches go and its pull requests open."""

    METHODS = ("open_pr", "create_pr", "pr_state", "protection")
    PROTECT = "In the repo's settings, protect {} so a change needs a pull request and a passing check."

    def open_pr(self, branch):
        """The open pull request for branch, as its link, or None."""
        raise NotImplementedError

    def create_pr(self, base, branch, title, body, item):
        """Open one pull request into base, linked to the item, and return its link."""
        raise NotImplementedError

    def pr_state(self, link):
        """(open, merged or closed; the head commit; when it closed, or None)."""
        raise NotImplementedError

    def home(self):
        """The repo's own page, as a link, for a page that shows a pull request only where it's on the same host. The
        loop never asks. None where the adapter can't say, as one from before 2027.01 can't."""
        return None

    def protection(self, base):
        """(whether base needs a pull request, how many checks it needs to pass), or (False, 0) when it isn't
        protected. AdapterError when it can't be read, which isn't the same as unprotected."""
        raise NotImplementedError


METHODS = {"tracker": Tracker.METHODS, "code_host": CodeHost.METHODS}
