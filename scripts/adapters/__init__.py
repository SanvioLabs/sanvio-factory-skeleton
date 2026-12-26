"""Adapters: what the loop and its scripts talk to outside this repo, one kind of thing per folder (SPEC-008).

repo/ holds where the loop's work comes from and where its pull requests go: a tracker and a code host, which
loop.json's "tracker" and "code_host" name, "github" by default. Any other name is scripts/adapters/repo/<name>.py,
which an extension places, with a dash in the name an underscore in the file. cost/ holds what prices a session whose
agent gave no dollars (SPEC-018): loop.json's "cost" names one, and there's none unless it does. Another kind of adapter, such as one
that sends notifications, gets a folder of its own beside repo/ and a row in KINDS.

load() builds the one a setting names, and refuses one that's missing, fails to import, or leaves a method of its
kind's interface out. An adapter is given the caller's command runner, run(argv) -> (exit code, output), so
timeouts and logging stay the caller's, and loop.json's settings. A failure is an AdapterError naming the action,
never an item's text. Standard library only.
From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
"""
import importlib
import importlib.util
import re
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
NAME = re.compile(r"^[a-z][a-z0-9_-]{0,39}$")
# Each setting: the folder its adapters live in, and the interface class one of them has.
KINDS = {"tracker": ("repo", "Tracker"), "code_host": ("repo", "CodeHost"), "cost": ("cost", "Cost")}


class AdapterError(Exception):
    """One line: which adapter couldn't do what, and why, with no item text in it. fix says what to do about it,
    where the adapter knows better than its caller."""

    def __init__(self, action, adapter=None, why=None, fix=None):
        self.fix = fix
        self.why = " ".join(str(why).split()) if why else ""
        text = action if adapter is None else "{} could not {}".format(adapter, action)
        if self.why:
            text += ": " + self.why
        super().__init__(text)


class Adapter:
    TOOLS = ()  # the commands it needs on this machine, for scripts/check_setup.py
    SIGN_IN = ""  # the command that signs it in, said in the fix when a tool is missing

    def __init__(self, run, cfg):
        self.run, self.cfg = run, cfg

    def signed_in(self):
        """True, or one line saying why its sign-in doesn't work, for scripts/check_setup.py. None when this adapter
        has no way to say, and then nothing is said."""
        return None


def load(kind, name, run, cfg):
    """The adapter loop.json names for kind, such as tracker or code_host, built with run and cfg. AdapterError,
    naming the setting, for a name it can't use."""
    if kind not in KINDS:
        raise AdapterError("an adapter is a {}, not {!r}".format(" or ".join(KINDS), kind))
    folder, cls_name = KINDS[kind]
    base = getattr(importlib.import_module("adapters." + folder), cls_name)
    said = "{} in loop.json is {!r}".format(kind, name)
    if not isinstance(name, str) or not NAME.match(name):
        raise AdapterError(said + ", which isn't a name of lowercase letters, digits, - and _")
    module = name.replace("-", "_")
    path = FOLDER / folder / (module + ".py")
    where = "scripts/adapters/{}/{}.py".format(folder, module)
    if not path.is_file():
        raise AdapterError("{}, and there's no {}: add the extension that supplies it, or {}".format(
            said, where, "take it out" if kind == "cost" else "set github"))
    full = "adapters.{}.{}".format(folder, module)
    loaded = sys.modules.get(full)  # loaded once, so a test can stand in for what it calls
    try:
        if loaded is None or Path(getattr(loaded, "__file__", "")).resolve() != path.resolve():
            spec = importlib.util.spec_from_file_location(full, path)
            loaded = importlib.util.module_from_spec(spec)
            sys.modules[full] = loaded
            spec.loader.exec_module(loaded)
    except Exception as err:  # whatever the adapter's own import raised, said as the reason it can't be used
        sys.modules.pop(full, None)
        raise AdapterError("{}, and {} can't be loaded".format(said, where), why=err)
    cls = getattr(loaded, cls_name, None)
    if not (isinstance(cls, type) and issubclass(cls, base)):
        raise AdapterError("{}, and {} has no {}".format(said, where, cls_name))
    missing = [method for method in base.METHODS if getattr(cls, method) is getattr(base, method)]
    if missing:
        raise AdapterError("{}, and its {} has no {}".format(said, cls_name, ", ".join(missing)))
    try:
        return cls(run, cfg)
    except AdapterError:
        raise
    except Exception as err:
        raise AdapterError("{}, and {} can't be set up".format(said, where), why=err)
