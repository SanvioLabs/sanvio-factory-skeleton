"""scripts/adapters: the tracker and code host the loop talks to (SPEC-008)."""
import contextlib
import io
import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import adapters  # noqa: E402 (after the sys.path line above)
from adapters import repo  # noqa: E402 (the tracker and code host interfaces, SPEC-008)

WHOLE_TRACKER = """
    from adapters.repo import Tracker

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
    from adapters.repo import CodeHost

    class CodeHost(CodeHost):
        def open_pr(self, branch): return None
        def create_pr(self, base, branch, title, body, item): return "https://example.test/pull/1"
        def pr_state(self, link): return ("open", "abc", None)
        def protection(self, base): return (True, True)
"""


class Load(unittest.TestCase):
    """load() finds scripts/adapters/repo/<name>.py, here in a temporary folder, and refuses what it can't use."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "repo"
        self.folder.mkdir()
        patch = mock.patch.object(adapters, "FOLDER", self.folder.parent)
        patch.start()
        self.addCleanup(patch.stop)
        # What load() puts in sys.modules goes when the test does, so a stand-in never takes a real adapter's place.
        modules = mock.patch.dict(sys.modules)
        modules.start()
        self.addCleanup(modules.stop)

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
        with self.assertRaisesRegex(adapters.AdapterError, r"^tracker in loop\.json is 'jira'.*scripts/adapters/repo/jira\.py"):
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

    def test_a_cost_adapter_loads_from_its_own_folder_and_needs_an_estimate(self):
        folder = self.folder.parent / "cost"
        folder.mkdir()
        (folder / "table.py").write_text(textwrap.dedent("""
            from adapters.cost import Cost
            class Cost(Cost):
                def estimate(self, record): return record["output"] / 100
            """), encoding="utf-8")
        self.assertEqual(adapters.load("cost", "table", None, {}).estimate({"output": 50}), 0.5)
        (folder / "empty.py").write_text("from adapters.cost import Cost\nclass Cost(Cost): pass\n", encoding="utf-8")
        with self.assertRaisesRegex(adapters.AdapterError, r"^cost in loop\.json is 'empty'.*estimate$"):
            adapters.load("cost", "empty", None, {})

    def test_an_adapter_that_cant_be_set_up_is_refused_with_the_reason(self):
        self.adapter("board", WHOLE_TRACKER + "\n    def refuse(self, run, cfg): raise ValueError('no price for x')\n"
                     "    Tracker.__init__ = refuse\n")
        with self.assertRaisesRegex(adapters.AdapterError, r"^tracker in loop\.json is 'board'.*set up: no price for x"):
            adapters.load("tracker", "board", None, {})

    def test_only_these_settings_are_known(self):
        with self.assertRaisesRegex(adapters.AdapterError, "tracker or code_host or cost"):
            adapters.load("wiki", "github", None, {})


class GitHub(unittest.TestCase):
    """scripts/adapters/repo/github.py, through a runner that records each gh command and gives a set answer."""

    CFG = {"ready_label": "loop-ready", "blocked_label": "loop-blocked", "base": "main"}

    def setUp(self):
        self.asked, self.answers = [], {}

    def answer(self, argv):
        self.asked.append(argv)
        key = " ".join(argv[1:3])
        return self.answers.get(key, (0, ""))

    def tracker(self):
        return adapters.load("tracker", "github", self.answer, dict(self.CFG))

    def host(self):
        return adapters.load("code_host", "github", self.answer, dict(self.CFG))

    def test_both_load_by_the_default_name(self):
        self.assertIsInstance(self.tracker(), repo.Tracker)
        self.assertIsInstance(self.host(), repo.CodeHost)

    def test_me_is_the_signed_in_login(self):
        self.answers["api user"] = (0, "pat\n")
        self.assertEqual(self.tracker().me(), "pat")
        self.assertEqual(self.asked, [["gh", "api", "user", "-q", ".login"]])

    def test_ready_lists_open_ready_issues_in_the_one_shape(self):
        self.answers["issue list"] = (0, json.dumps([
            {"number": 7, "title": "B", "body": None, "labels": [{"name": "loop-ready"}],
             "assignees": [{"login": "sam"}]},
            {"number": 3, "title": "A", "body": "x", "labels": [], "assignees": []}]))
        found = self.tracker().ready()
        self.assertEqual(self.asked, [["gh", "issue", "list", "--state", "open", "--label", "loop-ready", "--limit",
                                       "1000", "--json", "number,title,body,labels,assignees"]])
        self.assertEqual(found[0], repo.item(3, "A", "x", [], [], "open"))
        self.assertEqual(found[1], repo.item(7, "B", "", ["loop-ready"], ["sam"], "open"))

    def test_blocked_lists_every_open_blocked_issue_with_its_title(self):
        self.answers["issue list"] = (0, json.dumps([{"number": 9, "title": "B"}, {"number": 4, "title": "A"}]))
        self.assertEqual([(i["number"], i["title"]) for i in self.tracker().blocked()], [(4, "A"), (9, "B")])
        self.assertEqual(self.asked, [["gh", "issue", "list", "--state", "open", "--label", "loop-blocked", "--limit",
                                       "1000", "--json", "number,title"]])

    ISSUE = {"number": 12, "title": "Add a retry", "body": "Try once more.", "labels": [{"name": "loop-blocked"}],
             "assignees": [{"login": "sam"}], "state": "OPEN", "url": "https://github.com/o/r/issues/12",
             "comments": [{"author": {"login": "kim"}, "createdAt": "2026-12-26T09:00:00Z", "body": "Only on a 502."},
                          {"author": None, "createdAt": "2026-12-26T10:00:00Z", "body": None}]}

    def test_item_is_one_issue_with_its_comments_and_link(self):
        self.answers["issue view"] = (0, json.dumps(self.ISSUE))
        found = self.tracker().item(12)
        self.assertEqual(self.asked, [["gh", "issue", "view", "12", "--json",
                                       "number,title,body,labels,assignees,state,url,comments"]])
        self.assertEqual(found, dict(
            repo.item(12, "Add a retry", "Try once more.", ["loop-blocked"], ["sam"], "open"),
            url="https://github.com/o/r/issues/12", comments=[
                {"author": "kim", "at": "2026-12-26T09:00:00Z", "body": "Only on a 502."},
                {"author": "", "at": "2026-12-26T10:00:00Z", "body": ""}]))

    def test_item_refuses_a_pull_requests_number_and_an_answer_for_another_issue(self):
        # gh issue view answers for a pull request too, and a label on one starts nothing.
        self.answers["issue view"] = (0, json.dumps(dict(self.ISSUE, url="https://github.com/o/pull/issues/12")))
        self.assertEqual(self.tracker().item(12)["number"], 12)  # a repo can be named pull
        for wrong, why in ((dict(self.ISSUE, url="https://github.com/o/r/pull/12"), "it's a pull request"),
                           (dict(self.ISSUE, number=13), "gh's answer wasn't the issue"),
                           (dict(self.ISSUE, comments=None), "gh's answer wasn't the issue"), ([], "gh's answer wasn't the issue")):
            self.answers["issue view"] = (0, json.dumps(wrong))
            with self.subTest(why), self.assertRaisesRegex(adapters.AdapterError, "could not read #12: " + why):
                self.tracker().item(12)

    def test_children_are_the_sub_issues_in_the_epics_order(self):
        self.answers["api repos/{owner}/{repo}/issues/12/sub_issues?per_page=100"] = (0, json.dumps([
            {"number": 21, "title": "Second", "body": "b", "labels": [{"name": "loop-blocked"}], "assignees": [],
             "state": "open"},
            {"number": 20, "title": "First", "body": "a", "labels": [], "assignees": [], "state": "closed"}]))
        found = self.tracker().children(12)
        self.assertEqual([(i["number"], i["state"], i["markers"]) for i in found],
                         [(21, "open", ["loop-blocked"]), (20, "closed", [])])

    def test_a_github_without_sub_issues_has_no_children_and_another_error_is_raised(self):
        key = "api repos/{owner}/{repo}/issues/12/sub_issues?per_page=100"
        gone = '{"message":"Not Found","documentation_url":"https://docs.example.test/' + "x" * 200 + '"}gh: Not Found (HTTP 404)'
        for said in (gone, "gh: Not Found (HTTP 404)"):
            self.answers[key] = (1, said)
            self.assertEqual(self.tracker().children(12), [])
        self.answers[key] = (1, '{"message":"Server Error"}gh: Server Error (HTTP 503)')
        with self.assertRaises(adapters.AdapterError):
            self.tracker().children(12)

    def test_blockers_are_the_open_ones_and_another_repos_is_named_in_full(self):
        key = "api repos/{owner}/{repo}/issues/12/dependencies/blocked_by?per_page=100"
        api = "https://api.github.com/repos/"
        here = {"number": 13, "state": "open", "title": "private", "repository_url": api + "acme/app"}
        self.answers["repo view"] = (0, "Acme/app\n")
        self.answers[key] = (0, json.dumps([here, dict(here, number=14, state="closed"),
                                            dict(here, number=7, repository_url=api + "acme/other.site")]))
        self.assertEqual(self.tracker().blockers(12), ["#13", "acme/other.site#7"])
        self.answers[key] = (0, json.dumps([dict(here, state="closed")]))
        del self.answers["repo view"]  # with none open, nothing more is asked
        self.assertEqual(self.tracker().blockers(12), [])
        self.answers[key] = (1, "gh: Not Found (HTTP 404)")
        self.assertEqual(self.tracker().blockers(12), [])

    def test_blockers_that_cant_be_read_are_an_error_not_none(self):
        key = "api repos/{owner}/{repo}/issues/12/dependencies/blocked_by?per_page=100"
        here = {"number": 13, "state": "open", "repository_url": "https://api.github.com/repos/acme/app"}
        for said in ((1, "gh: Forbidden (HTTP 403)"), (0, "{}"), (0, ""), (0, "[null]"), (0, json.dumps([dict(here, state="?")])),
                     (0, json.dumps([dict(here, number="13")])), (0, json.dumps([dict(here, repository_url="x\ny")])),
                     (0, json.dumps([dict(here, repository_url=None)]))):
            self.answers[key] = said
            with self.subTest(said), self.assertRaisesRegex(adapters.AdapterError, "could not read #12's blockers"):
                self.tracker().blockers(12)

    def test_a_tracker_that_cant_read_blockers_has_none(self):
        self.assertEqual(repo.Tracker.blockers(None, 12), [])
        self.assertNotIn("blockers", repo.Tracker.METHODS)

    def test_one_unreadable_child_fails_the_whole_lookup(self):
        key = "api repos/{owner}/{repo}/issues/12/sub_issues?per_page=100"
        valid = {"number": 20, "state": "open", "labels": [], "assignees": []}
        for bad in (None, {}, dict(valid, number=True), dict(valid, state="unknown"),
                    {"number": 21, "state": "open", "assignees": []}, {"number": 21, "state": "open", "labels": []},
                    dict(valid, labels=None), dict(valid, assignees={}),
                    dict(valid, labels=[{}]), dict(valid, assignees=[{"login": None}])):
            with self.subTest(child=bad):
                self.answers[key] = (0, json.dumps([valid, bad]))
                with self.assertRaisesRegex(adapters.AdapterError, "^github could not read #12's sub-issues"):
                    self.tracker().children(12)

    def test_closed_children_need_no_labels_or_assignees(self):
        key = "api repos/{owner}/{repo}/issues/12/sub_issues?per_page=100"
        self.answers[key] = (0, json.dumps([{"number": 20, "state": "closed"}]))
        self.assertEqual(self.tracker().children(12), [repo.item(20, "", "", [], [], "closed")])

    def test_state_is_open_or_closed(self):
        self.answers["issue view"] = (0, "CLOSED\n")
        self.assertEqual(self.tracker().state(12), "closed")
        self.assertEqual(self.asked, [["gh", "issue", "view", "12", "--json", "state", "-q", ".state"]])

    def test_mark_removes_then_adds_one_label_a_call_and_tries_every_one(self):
        self.answers["issue edit"] = (1, "HTTP 403")
        with self.assertRaisesRegex(adapters.AdapterError, "^github could not change the labels on #12: HTTP 403$"):
            self.tracker().mark(12, add=["loop-blocked"], remove=["loop-ready"])
        self.assertEqual(self.asked, [["gh", "issue", "edit", "12", "--remove-label", "loop-ready"],
                                      ["gh", "issue", "edit", "12", "--add-label", "loop-blocked"]])

    def test_comment(self):
        self.tracker().comment(12, "Blocked: the tests failed")
        self.assertEqual(self.asked, [["gh", "issue", "comment", "12", "--body", "Blocked: the tests failed"]])

    def test_github_issues_have_no_custom_fields(self):
        self.assertFalse(self.tracker().has_fields)
        self.assertEqual(self.tracker().fields(12), {})

    def test_a_failed_or_unreadable_answer_is_an_adapter_error_without_the_items_text(self):
        self.answers["issue list"] = (1, "HTTP 502\nbad gateway")
        with self.assertRaisesRegex(adapters.AdapterError, "^github could not list ready issues: HTTP 502 bad gateway$"):
            self.tracker().ready()
        self.answers["issue list"] = (0, "not json")
        with self.assertRaisesRegex(adapters.AdapterError, "^github could not list ready issues: gh's answer"):
            self.tracker().ready()

    def test_open_pr_is_the_branchs_open_pull_request_or_none(self):
        self.answers["pr list"] = (0, "https://example.test/pull/3\n")
        self.assertEqual(self.host().open_pr("loop/issue-21"), "https://example.test/pull/3")
        self.assertEqual(self.asked[0], ["gh", "pr", "list", "--state", "open", "--head", "loop/issue-21", "--json",
                                         "url", "-q", ".[0].url // empty"])
        self.answers["pr list"] = (0, "")
        self.assertIsNone(self.host().open_pr("loop/issue-21"))

    def test_create_pr_returns_the_link_gh_prints_last(self):
        self.answers["pr create"] = (0, "Creating pull request\nhttps://example.test/pull/1\n")
        link = self.host().create_pr("main", "loop/issue-12", "Add it (#12)", "Closes #12", None)
        self.assertEqual(link, "https://example.test/pull/1")
        self.assertEqual(self.asked, [["gh", "pr", "create", "--base", "main", "--head", "loop/issue-12", "--title",
                                       "Add it (#12)", "--body", "Closes #12"]])

    def test_pr_state_is_the_state_head_and_when_it_closed(self):
        self.answers["pr view"] = (0, "MERGED abc123 2026-12-21T10:00:00Z\n")
        self.assertEqual(self.host().pr_state("https://example.test/pull/1"),
                         ("merged", "abc123", "2026-12-21T10:00:00Z"))
        self.answers["pr view"] = (0, "OPEN abc123 \n")
        self.assertEqual(self.host().pr_state("https://example.test/pull/1"), ("open", "abc123", None))
        self.answers["pr view"] = (0, "garbled")
        with self.assertRaises(adapters.AdapterError):
            self.host().pr_state("https://example.test/pull/1")

    def test_home_is_the_repos_own_page_and_none_where_an_adapter_cant_say(self):
        self.answers["repo view"] = (0, "https://github.example.test/o/r\n")
        self.assertEqual(self.host().home(), "https://github.example.test/o/r")
        self.assertIsNone(adapters.repo.CodeHost(None, {}).home())

    def test_protection_reads_whether_base_needs_a_pull_request_and_a_check(self):
        protected = {"required_pull_request_reviews": {}, "required_status_checks": {
            "contexts": ["ci"], "checks": [{"context": "ci"}]}}
        for answer, expected in (((0, json.dumps(protected)), (True, True)),
                                 ((0, json.dumps({"required_status_checks": {"contexts": []}})), (False, False)),
                                 ((1, json.dumps({"message": "Branch not protected"})), (False, False))):
            with self.subTest(expected=expected):
                self.answers["api repos/{owner}/{repo}/branches/main/protection"] = answer
                self.assertEqual(self.host().protection("main"), expected)
        self.answers["api repos/{owner}/{repo}/branches/main/protection"] = (1, json.dumps({"message": "Not Found"}))
        with self.assertRaisesRegex(adapters.AdapterError, "^github could not read main's protection"):
            self.host().protection("main")


class TheLoop(unittest.TestCase):
    """SPEC-008 REQ-001, REQ-004, REQ-010: the loop reaches GitHub only through an adapter."""

    def test_loop_py_names_no_gh_and_no_host(self):
        source = (ROOT / "scripts" / "loop.py").read_text(encoding="utf-8")
        self.assertNotRegex(source, r"[\"'](gh)[\"']")
        self.assertNotIn("github.com", source)
        self.assertNotIn("def gh(", source)

    @mock.patch.dict("os.environ", SANVIO_LOG_LEVEL="info")
    def test_an_unknown_adapter_stops_the_loop_before_it_starts_naming_the_setting(self):
        import loop
        with tempfile.TemporaryDirectory() as tmp:
            for kind in ("tracker", "code_host"):
                with self.subTest(kind=kind):
                    cfg = dict(loop.DEFAULTS, **{kind: "nowhere"})
                    runner = loop.Loop(Path(tmp), cfg)
                    console = io.StringIO()
                    try:
                        with contextlib.redirect_stdout(console):
                            self.assertEqual(runner.run(once=True), 1)
                        said = (Path(tmp) / ".loop" / "loop.log").read_text(encoding="utf-8").splitlines()[-1]
                        self.assertEqual(console.getvalue().splitlines(), [said])
                        self.assertIn("{} in loop.json is 'nowhere'".format(kind), said)
                    except BaseException:
                        print(console.getvalue(), end="", file=sys.stderr)
                        raise

    def test_an_adapter_error_keeps_its_reason_apart(self):
        err = adapters.AdapterError("comment on #12", "github", "HTTP 403: comments are locked")
        self.assertEqual(err.why, "HTTP 403: comments are locked")


class Shapes(unittest.TestCase):

    def test_an_item_carries_the_one_shape_the_loop_reads(self):
        found = repo.item(12, "Add the thing", None, ["loop-ready"], ["pat"], "OPEN")
        self.assertEqual(found, {"number": 12, "title": "Add the thing", "body": "", "markers": ["loop-ready"],
                                 "assignees": ["pat"], "state": "open"})

    def test_the_repo_adapters_live_in_their_own_folder_beside_the_loader(self):
        """Pat, 2026-12-21: other kinds of adapter may follow, each in a folder of its own."""
        folder = ROOT / "scripts" / "adapters"
        self.assertTrue((folder / "repo" / "github.py").is_file())
        self.assertFalse((folder / "github.py").exists())
        self.assertEqual(adapters.KINDS, {"tracker": ("repo", "Tracker"), "code_host": ("repo", "CodeHost"),
                                          "cost": ("cost", "Cost")})

    def test_the_interfaces_name_every_method_the_spec_does(self):
        self.assertEqual(repo.METHODS["tracker"],
                         ("me", "ready", "blocked", "children", "state", "mark", "comment", "fields"))
        self.assertEqual(repo.METHODS["code_host"], ("open_pr", "create_pr", "pr_state", "protection"))
        for kind, base in (("tracker", repo.Tracker), ("code_host", repo.CodeHost)):
            for name in repo.METHODS[kind]:
                with self.subTest(method=name), self.assertRaises(NotImplementedError):
                    getattr(base(None, {}), name)(*[None] * (getattr(base, name).__code__.co_argcount - 1))

    def test_a_tracker_that_cant_read_one_item_still_loads_and_says_so_with_none(self):
        """One an extension supplied before 2027.01 has no item(), and the loop never asks for it."""
        self.assertNotIn("item", repo.METHODS["tracker"])
        self.assertIsNone(repo.Tracker(None, {}).item(12))

    def test_an_adapter_error_is_one_line(self):
        self.assertEqual(str(adapters.AdapterError("list ready items", "github", "HTTP 502\nbad gateway")),
                         "github could not list ready items: HTTP 502 bad gateway")

    def test_the_package_uses_the_standard_library_only(self):
        source = "".join((ROOT / "scripts" / "adapters" / path).read_text(encoding="utf-8")
                         for path in ("__init__.py", "repo/__init__.py", "repo/github.py"))
        imported = {line.split()[1].split(".")[0] for line in source.splitlines()
                    if line.startswith(("import ", "from "))} - {"adapters"}  # the package itself
        self.assertLessEqual(imported, set(sys.stdlib_module_names) if hasattr(sys, "stdlib_module_names")
                             else imported)


if __name__ == "__main__":
    unittest.main()
