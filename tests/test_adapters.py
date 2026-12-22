"""scripts/adapters: the tracker and code host the loop talks to (SPEC-008)."""
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import adapters  # noqa: E402 (after the sys.path line above)

WHOLE_TRACKER = """
    from adapters import Tracker

    class Tracker(Tracker):
        def me(self): return "pat"
        def ready(self): return []
        def blocked(self): return []
        def children(self, number): return []
        def state(self, number): return "open"
        def mark(self, number, add=(), remove=()): pass
        def comment(self, number, text): pass
        def fields(self, number): return {}
"""

WHOLE_CODE_HOST = """
    from adapters import CodeHost

    class CodeHost(CodeHost):
        def open_pr(self, branch): return None
        def create_pr(self, base, branch, title, body, item): return "https://example.test/pull/1"
        def pr_state(self, link): return ("open", "abc", None)
        def protection(self, base): return (True, True)
"""


class Load(unittest.TestCase):
    """load() finds scripts/adapters/<name>.py, here a temporary folder, and refuses what it can't use."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        patch = mock.patch.object(adapters, "FOLDER", self.folder)
        patch.start()
        self.addCleanup(patch.stop)

    def adapter(self, name, text):
        (self.folder / (name.replace("-", "_") + ".py")).write_text(textwrap.dedent(text), encoding="utf-8")

    def test_a_whole_adapter_loads_with_the_runner_and_settings_it_is_given(self):
        self.adapter("board", WHOLE_TRACKER)
        self.adapter("host", WHOLE_CODE_HOST)
        run, cfg = (lambda argv: (0, "")), {"base": "main"}
        tracker = adapters.load("tracker", "board", run, cfg)
        host = adapters.load("code_host", "host", run, cfg)
        self.assertEqual((tracker.me(), host.open_pr("loop/issue-1")), ("pat", None))
        self.assertIs(tracker.run, run)
        self.assertIs(host.cfg, cfg)

    def test_a_dash_in_the_name_is_an_underscore_in_the_file(self):
        self.adapter("azure-devops", WHOLE_TRACKER)
        self.assertEqual(adapters.load("tracker", "azure-devops", None, {}).me(), "pat")

    def test_a_name_with_no_file_is_refused_naming_the_setting(self):
        with self.assertRaisesRegex(adapters.AdapterError, r"^tracker in loop\.json is 'jira'.*adapters/jira\.py"):
            adapters.load("tracker", "jira", None, {})

    def test_a_name_that_could_leave_the_folder_is_refused_before_any_file_is_read(self):
        for name in ("../loop", "Board", "", "a/b", "x.py", None, 3):
            with self.subTest(name=name), self.assertRaisesRegex(adapters.AdapterError, "^code_host in loop.json"):
                adapters.load("code_host", name, None, {})

    def test_a_file_without_the_class_for_the_setting_is_refused(self):
        self.adapter("board", WHOLE_CODE_HOST)
        with self.assertRaisesRegex(adapters.AdapterError, r"^tracker in loop\.json is 'board'.* no Tracker"):
            adapters.load("tracker", "board", None, {})

    def test_an_adapter_missing_a_method_is_refused_naming_each(self):
        self.adapter("board", WHOLE_TRACKER.replace("        def children(self, number): return []\n", "")
                     .replace("        def fields(self, number): return {}\n", ""))
        with self.assertRaisesRegex(adapters.AdapterError, r"^tracker in loop\.json is 'board'.*children, fields$"):
            adapters.load("tracker", "board", None, {})

    def test_a_file_that_fails_to_import_is_refused_with_the_reason(self):
        self.adapter("board", "raise RuntimeError('no az here')\n")
        with self.assertRaisesRegex(adapters.AdapterError, r"^tracker in loop\.json is 'board'.*no az here"):
            adapters.load("tracker", "board", None, {})

    def test_only_the_two_settings_are_known(self):
        with self.assertRaisesRegex(adapters.AdapterError, "tracker or code_host"):
            adapters.load("wiki", "github", None, {})


class Shapes(unittest.TestCase):

    def test_an_item_carries_the_one_shape_the_loop_reads(self):
        found = adapters.item(12, "Add the thing", None, ["loop-ready"], ["pat"], "OPEN")
        self.assertEqual(found, {"number": 12, "title": "Add the thing", "body": "", "markers": ["loop-ready"],
                                 "assignees": ["pat"], "state": "open"})

    def test_the_interfaces_name_every_method_the_spec_does(self):
        self.assertEqual(adapters.METHODS["tracker"],
                         ("me", "ready", "blocked", "children", "state", "mark", "comment", "fields"))
        self.assertEqual(adapters.METHODS["code_host"], ("open_pr", "create_pr", "pr_state", "protection"))
        for kind, base in (("tracker", adapters.Tracker), ("code_host", adapters.CodeHost)):
            for name in adapters.METHODS[kind]:
                with self.subTest(method=name), self.assertRaises(NotImplementedError):
                    getattr(base(None, {}), name)(*[None] * (getattr(base, name).__code__.co_argcount - 1))

    def test_an_adapter_error_is_one_line(self):
        self.assertEqual(str(adapters.AdapterError("list ready items", "github", "HTTP 502\nbad gateway")),
                         "github could not list ready items: HTTP 502 bad gateway")

    def test_the_package_uses_the_standard_library_only(self):
        source = (ROOT / "scripts" / "adapters" / "__init__.py").read_text(encoding="utf-8")
        imported = {line.split()[1].split(".")[0] for line in source.splitlines()
                    if line.startswith(("import ", "from "))}
        self.assertLessEqual(imported, set(sys.stdlib_module_names) if hasattr(sys, "stdlib_module_names")
                             else imported)


if __name__ == "__main__":
    unittest.main()
