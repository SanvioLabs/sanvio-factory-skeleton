"""The tracker and the code host the loop talks to (SPEC-008).

The loop never calls GitHub, or anything else, itself. It asks a tracker for the work (ready items, blocked ones,
an epic's children, markers, comments, chosen fields) and a code host for pull requests. loop.json's "tracker" and
"code_host" name them, "github" by default; any other name is scripts/adapters/<name>.py, which an extension places,
with a dash in the name an underscore in the file. That file has a class Tracker, a class CodeHost, or both, built on
the ones below, and load() refuses one that's missing, fails to import, or leaves a method out.

An adapter is given the loop's command runner, run(argv) -> (exit code, output), so timeouts and logging stay the
loop's, and loop.json's settings. Every item comes back in one shape, item() below, and a failure is an
AdapterError naming the action, never an item's text. Standard library only.
From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
"""
import importlib.util
import re
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
NAME = re.compile(r"^[a-z][a-z0-9_-]{0,39}$")
METHODS = {
    "tracker": ("me", "ready", "blocked", "children", "state", "mark", "comment", "fields"),
    "code_host": ("open_pr", "create_pr", "pr_state", "protection"),
}
CLASSES = {"tracker": "Tracker", "code_host": "CodeHost"}


class AdapterError(Exception):
    """One line: which adapter couldn't do what, and why, with no item text in it."""

    def __init__(self, action, adapter=None, why=None):
        self.why = " ".join(str(why).split()) if why else ""
        text = action if adapter is None else "{} could not {}".format(adapter, action)
        if self.why:
            text += ": " + self.why
        super().__init__(text)


def item(number, title, body, markers, assignees, state):
    """One work item as the loop reads it, whatever the tracker calls its parts. state is open or closed."""
    return {"number": int(number), "title": title or "", "body": body or "", "markers": list(markers),
            "assignees": list(assignees), "state": str(state).lower()}


class Adapter:
    TOOLS = ()  # the commands it needs on this machine, for scripts/check_setup.py
    SIGN_IN = ""  # the command that signs it in, said in the fix when a tool is missing

    def __init__(self, run, cfg):
        self.run, self.cfg = run, cfg


class Tracker(Adapter):
    """Where the work items live. Markers are named by loop.json's ready_label and blocked_label."""

    has_fields = True  # False for a tracker with no custom fields, where loop.json's "fields" is refused

    def me(self):
        """Who the loop acts as."""
        raise NotImplementedError

    def ready(self):
        """Open items carrying the ready marker, as item()s, oldest first."""
        raise NotImplementedError

    def blocked(self):
        """Open items carrying the blocked marker, as item()s."""
        raise NotImplementedError

    def children(self, number):
        """An epic's or feature's child items, as item()s, in the tracker's own order. [] when it has none."""
        raise NotImplementedError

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

    def protection(self, base):
        """(whether base needs a pull request, how many checks it needs to pass), or (False, 0) when it isn't
        protected. AdapterError when it can't be read, which isn't the same as unprotected."""
        raise NotImplementedError


def load(kind, name, run, cfg):
    """The adapter loop.json names for kind, tracker or code_host, built with run and cfg. AdapterError, naming the
    setting, for a name it can't use."""
    if kind not in METHODS:
        raise AdapterError("an adapter is a tracker or code_host, not {!r}".format(kind))
    said = "{} in loop.json is {!r}".format(kind, name)
    if not isinstance(name, str) or not NAME.match(name):
        raise AdapterError(said + ", which isn't a name of lowercase letters, digits, - and _")
    module = name.replace("-", "_")
    path = FOLDER / (module + ".py")
    if not path.is_file():
        raise AdapterError("{}, and there's no scripts/adapters/{}.py: add the extension that supplies it, or "
                           "set github".format(said, module))
    loaded = sys.modules.get("adapters." + module)  # loaded once, so a test can stand in for what it calls
    try:
        if loaded is None or Path(getattr(loaded, "__file__", "")).resolve() != path.resolve():
            spec = importlib.util.spec_from_file_location("adapters." + module, path)
            loaded = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = loaded
            spec.loader.exec_module(loaded)
    except Exception as err:  # whatever the adapter's own import raised, said as the reason it can't be used
        sys.modules.pop("adapters." + module, None)
        raise AdapterError("{}, and scripts/adapters/{}.py can't be loaded".format(said, module), why=err)
    cls = getattr(loaded, CLASSES[kind], None)
    base = Tracker if kind == "tracker" else CodeHost
    if not (isinstance(cls, type) and issubclass(cls, base)):
        raise AdapterError("{}, and scripts/adapters/{}.py has no {}".format(said, module, CLASSES[kind]))
    missing = [method for method in METHODS[kind] if getattr(cls, method) is getattr(base, method)]
    if missing:
        raise AdapterError("{}, and its {} has no {}".format(said, CLASSES[kind], ", ".join(missing)))
    return cls(run, cfg)
