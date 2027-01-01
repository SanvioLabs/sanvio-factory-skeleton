"""Run with: python3 -m unittest discover -s tests"""
import contextlib
import errno
import io
import json
import os
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import quiet_git  # noqa: E402,F401 (git does no upkeep behind a test that removes its repo)
import loop  # noqa: E402
import processes  # noqa: E402 (where the lock and a PID are asked about)
from adapters.repo import github  # noqa: E402 (the default tracker and code host, where the stand-in gh is patched in)

CFG = dict(loop.DEFAULTS)
EM_DASH = chr(0x2014)  # a code point, so this file passes its own check


def issue(number, labels=("loop-ready",), assignees=(), title="Add the thing"):
    return {"number": number, "title": title, "body": "body",
            "labels": [{"name": n} for n in labels],
            "assignees": [{"login": a} for a in assignees]}


class TestPureParts(unittest.TestCase):
    def test_verdict_is_the_last_line_and_defaults_to_fix(self):
        self.assertEqual(loop.parse_verdict("ok\nVERDICT: PASS"), "PASS")
        self.assertEqual(loop.parse_verdict("VERDICT: PASS\nbut wait\nVERDICT: FIX"), "FIX")
        self.assertEqual(loop.parse_verdict("looks fine to me"), "FIX")
        self.assertEqual(loop.parse_verdict(""), "FIX")

    def test_findings_skip_the_verdict(self):
        text = "Missing a test.\n\nHeader is wrong.\nVERDICT: FIX"
        self.assertEqual(loop.findings(text), "Missing a test. / Header is wrong.")

    def test_the_loop_file_stays_under_its_line_limit(self):
        lines = len(Path(loop.__file__).read_text(encoding="utf-8").splitlines())
        self.assertLess(lines, 1500, "scripts/loop.py has {} lines. SPEC-001 (Q3) keeps it under 1,500, so one person "
                                     "can read it in a sitting: cut something, or make the addition a hook or an "
                                     "extension. Don't move part of the loop to another file.".format(lines))

    def test_ready_lists_every_issue_the_loop_may_take_in_order(self):
        issues = [github.as_item(i) for i in (issue(9), issue(3, assignees=("sam",)),
                                              issue(5, labels=("loop-ready", "loop-blocked")),
                                              issue(4, labels=("bug",)), issue(7))]
        self.assertEqual([i["number"] for i in loop.ready(issues, "pat", CFG)], [7, 9])
        self.assertEqual([i["number"] for i in loop.ready(issues, "sam", CFG)], [3, 7, 9])
        self.assertEqual(loop.ready([], "pat", CFG), [])
        self.assertEqual([i["number"] for i in loop.ready(issues, "sam", CFG)], [3, 7, 9])

    def order(self, *issues, me="pat", cfg=CFG):
        return [i["number"] for i in loop.ready([github.as_item(i) for i in issues], me, cfg)]

    def test_the_next_label_puts_a_ready_issue_first(self):
        self.assertEqual(self.order(issue(9), issue(12, labels=("loop-ready", "loop-next")), issue(5)), [12, 5, 9])

    def test_several_issues_labelled_next_go_lowest_number_first(self):
        nexts = [issue(n, labels=("loop-ready", "loop-next")) for n in (14, 11, 13)]
        self.assertEqual(self.order(issue(5), *nexts), [11, 13, 14, 5])

    def test_the_next_label_without_the_ready_label_is_never_taken(self):
        self.assertEqual(self.order(issue(5), issue(3, labels=("loop-next",))), [5])

    def test_an_issue_labelled_next_that_is_blocked_or_someone_elses_is_skipped(self):
        found = self.order(issue(9), issue(3, labels=("loop-ready", "loop-next", "loop-blocked")),
                           issue(4, labels=("loop-ready", "loop-next"), assignees=("sam",)),
                           issue(6, labels=("loop-ready", "loop-next")))
        self.assertEqual(found, [6, 9])

    def test_with_no_next_label_anywhere_the_order_is_unchanged(self):
        self.assertEqual(self.order(issue(9), issue(5), issue(12)), [5, 9, 12])

    def test_the_next_label_is_loop_jsons_own(self):
        cfg = dict(CFG, next_label="urgent")
        self.assertEqual(self.order(issue(5), issue(9, labels=("loop-ready", "urgent")), cfg=cfg), [9, 5])

    def test_github_label_case_does_not_change_the_names_used_for_writes(self):
        cfg = dict(CFG, ready_label="Loop-Ready", blocked_label="Loop-Blocked")
        item = github.as_item(issue(12, labels=("LOOP-READY",)))
        self.assertEqual(loop.ready([item], "pat", cfg), [item])
        self.assertEqual(item["markers"], ["LOOP-READY"])
        self.assertEqual(cfg["ready_label"], "Loop-Ready")

    def test_other_trackers_keep_exact_marker_matching(self):
        items = [github.as_item(issue(12, labels=("Loop-Ready",))),
                 github.as_item(issue(13, labels=("loop-ready", "Loop-Blocked")))]
        self.assertEqual(loop.ready(items, "pat", dict(CFG, tracker="board")), [items[1]])

    def test_config_overlays_defaults_from_loop_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(loop.load_config(tmp), loop.DEFAULTS)
            Path(tmp, "loop.json").write_text(json.dumps({"max_rounds": 2}))
            cfg = loop.load_config(tmp)
            self.assertEqual(cfg["max_rounds"], 2)
            self.assertEqual(cfg["base"], "main")

    def test_prompts_carry_their_inputs_so_the_agent_needs_no_file_access(self):
        build = loop.build_prompt(4, "Plan: add feature.txt.")
        self.assertIn("Plan: add feature.txt.", build)
        self.assertIn("Don't run the test suite", build)
        self.assertNotIn("earlier round failed", build)
        again = loop.build_prompt(4, "Plan.", "feature.txt is wrong.", "FAILED test_x")
        self.assertIn("feature.txt is wrong.", again)
        self.assertIn("FAILED test_x", again)
        review = loop.review_prompt("Plan.", "+++ feature.txt", "ok", 0)
        for part in ("Plan.", "+++ feature.txt", "the tests exited 0", "VERDICT: PASS or VERDICT: FIX"):
            self.assertIn(part, review)
        self.assertIn("Do not edit", loop.shape_prompt(issue(4)))
        for text in (build, again, review, loop.shape_prompt(issue(4))):
            self.assertNotIn(EM_DASH, text)

    def test_cost_budget_is_off_at_zero_and_refuses_a_typo(self):
        self.assertEqual(loop.cost_budget({}), (None, None))
        self.assertEqual(loop.cost_budget({"max_issue_cost_usd": 0}), (None, None))
        self.assertEqual(loop.cost_budget({"max_issue_cost_usd": 0.0}), (None, None))
        self.assertEqual(loop.cost_budget({"max_issue_cost_usd": 15}), (15, None))
        self.assertEqual(loop.cost_budget({"max_issue_cost_usd": 2.5}), (2.5, None))
        for bad in ("15", True, -1, float("nan"), float("inf")):
            limit, why = loop.cost_budget({"max_issue_cost_usd": bad})
            self.assertIsNone(limit, bad)
            self.assertIn("isn't a number of dollars above 0", why)

    def test_a_claude_command_is_asked_for_json_and_others_are_left_alone(self):
        self.assertEqual(loop.with_json(["claude", "-p"]), ["claude", "-p", "--output-format", "json"])
        self.assertEqual(loop.with_json(["/usr/local/bin/claude", "-p"])[-2:], ["--output-format", "json"])
        kept = ["claude", "-p", "--output-format", "text"]
        self.assertEqual(loop.with_json(kept), kept)
        self.assertEqual(loop.with_json(["claude", "-p", "--output-format=text"]), ["claude", "-p", "--output-format=text"])
        self.assertEqual(loop.with_json(["codex", "exec"]), ["codex", "exec"])

    def test_a_json_result_gives_its_reply_and_cost_and_plain_text_gives_no_cost(self):
        line = json.dumps({"type": "result", "result": "Plan: do it.", "total_cost_usd": 0.42})
        self.assertEqual(loop.reply_and_cost("noise\n" + line + "\n"), ("Plan: do it.", 0.42))
        self.assertEqual(loop.reply_and_cost("Plan: do it.\n"), ("Plan: do it.\n", None))
        no_cost = json.dumps({"type": "result", "result": "ok"})
        self.assertEqual(loop.reply_and_cost(no_cost), ("ok", None))
        self.assertEqual(loop.reply_and_cost(json.dumps({"type": "result", "result": "ok", "total_cost_usd": True})),
                         ("ok", None))

    def test_a_review_with_no_tests_says_none_ran_and_judges_the_diff_alone(self):
        review = loop.review_prompt("Plan.", "+++ feature.txt", "", None)
        self.assertIn("No tests ran", review)
        self.assertNotIn("the tests exited", review)
        self.assertIn("VERDICT: PASS or VERDICT: FIX", review)
        self.assertIn("Untested", loop.pr_body(4, tested=False))
        self.assertNotIn("Untested", loop.pr_body(4))

    def test_a_long_test_output_keeps_its_end(self):
        long = "a" * 50_000 + "THE FAILURE"
        cut = loop.tail(long, 1000)
        self.assertTrue(cut.endswith("THE FAILURE"))
        self.assertLess(len(cut), 1100)
        self.assertEqual(loop.tail("short"), "short")


# A stand-in agent and a stand-in gh, so a whole pass runs with no network and no model.
AGENT = """#!/usr/bin/env python3
import json, os, sys
prompt = sys.stdin.read()
state = os.environ["LOOP_TEST_STATE"]
if os.path.exists(os.path.join(state, "record-prompts")):
    with open(os.path.join(state, "prompts"), "a") as seen:
        seen.write(prompt + "\\n=====\\n")
out = []
if "You are planning" in prompt:
    if os.path.exists(os.path.join(state, "fail-plan")):
        sys.exit(3)
    if os.path.exists(os.path.join(state, "blank-plan")):
        sys.stderr.write("session transcript\\nVERDICT: PASS\\n")
        sys.exit(0)
    out.append("Plan: add feature.txt.")
elif "You are the reviewer" in prompt:
    if os.path.exists(os.path.join(state, "blank-review")):
        print("   ")
        sys.stderr.write("session transcript\\nVERDICT: PASS\\n")
        sys.exit(0)
    if os.path.exists(os.path.join(state, "reviewer-edits")):
        open("sneaky.txt", "w").write("x")
    if os.path.exists(os.path.join(state, "reviewer-stages")):
        import subprocess
        open("sneaky.txt", "w").write("x")
        subprocess.run(["git", "add", "sneaky.txt"], check=True)
    verdict = open(os.path.join(state, "verdict")).read().strip()
    out.append("Looks right." if verdict == "PASS" else "feature.txt is wrong.")
    out.append("VERDICT: " + verdict)
else:
    open("feature.txt", "w").write("done")
    out.append("Added feature.txt.")
if os.path.exists(os.path.join(state, "stderr-transcript")):
    # As codex exec does: the reply on stdout, its whole session, the prompt and the reply again, on stderr.
    sys.stderr.write("session transcript\\n" + prompt + "\\nVERDICT: FIX\\ntokens used\\n")
cost = os.path.join(state, "cost")
if os.path.exists(cost):
    print(json.dumps({"type": "result", "result": "\\n".join(out),
                      "total_cost_usd": float(open(cost).read())}))
else:
    print("\\n".join(out))
if "You are the reviewer" in prompt and os.path.exists(os.path.join(state, "fail-review")):
    print("reviewer unavailable", file=sys.stderr)
    sys.exit(3)
"""

GH = """#!/usr/bin/env python3
import os, sys
state = os.environ["LOOP_TEST_STATE"]
args = sys.argv[1:]
with open(os.path.join(state, "gh-calls"), "a") as f:
    f.write(" ".join(args) + "\\n")
if args[:2] == ["api", "user"]:
    print("pat")
elif args[:2] == ["issue", "list"]:
    import json
    found = json.load(open(os.path.join(state, "issues.json")))
    if "--label" in args:
        label = args[args.index("--label") + 1]
        found = [i for i in found if label in [l["name"] for l in i.get("labels", [])]]
    print(json.dumps(found))
elif args[:1] == ["api"] and "/sub_issues" in args[1]:
    number = args[1].split("/sub_issues")[0].split("/")[-1]
    path = os.path.join(state, "sub-{}.json".format(number))
    print(open(path).read() if os.path.exists(path) else "[]")
elif args[:1] == ["api"] and "/dependencies/blocked_by" in args[1]:
    number = args[1].split("/dependencies")[0].split("/")[-1]
    path = os.path.join(state, "blockers-{}.json".format(number))
    print(open(path).read() if os.path.exists(path) else "[]")
elif args[:2] == ["repo", "view"]:
    print("acme/app")
elif args[:2] == ["pr", "list"]:
    path = os.path.join(state, "open-prs")
    head = args[args.index("--head") + 1] if "--head" in args else ""
    heads = open(path).read().split() if os.path.exists(path) else []
    print("https://example.test/pull/2" if head in heads else "")
elif args[:2] == ["issue", "view"]:
    if os.path.exists(os.path.join(state, "issue-view-fails")):
        print("HTTP 503: tracker unavailable", file=sys.stderr)
        sys.exit(1)
    path = os.path.join(state, "issue-state")
    print(open(path).read().strip() if os.path.exists(path) else "OPEN")
elif args[:2] == ["pr", "create"]:
    print("https://example.test/pull/1")
elif args[:2] == ["pr", "view"]:
    path = os.path.join(state, "pr-state")
    print(open(path).read().strip() if os.path.exists(path) else "OPEN 0")
elif args[:2] == ["issue", "comment"] and os.path.exists(os.path.join(state, "comment-fails")):
    print("HTTP 403: comments are locked", file=sys.stderr)
    sys.exit(1)
"""


def step_of(line):
    """A log line's step. An error's is its level: scripts/logs.py writes that word once."""
    words = line.split()
    return "ERROR" if words[1] == "ERROR" else words[3]


@contextlib.contextmanager
def logged(case, runner, *events):
    """Check exactly what the operator saw against the events this call logged."""
    path = runner.dir / "loop.log"
    before = path.read_text(encoding="utf-8") if path.exists() else ""
    with mock.patch.object(runner, "level", "info"), contextlib.redirect_stdout(io.StringIO()) as console:
        try:
            yield
        except BaseException:
            print(console.getvalue(), end="", file=sys.stderr)
            raise
    lines = console.getvalue().splitlines()
    case.assertEqual(path.read_text(encoding="utf-8") if path.exists() else "", before + console.getvalue(), lines)
    case.assertEqual([step_of(line) for line in lines], list(events), lines)


def exists_command(name):
    """A test_command that exits 0 when name exists, in cmd.exe and a POSIX shell alike."""
    return '"{}" -c "import os, sys; sys.exit(0 if os.path.exists(\'{}\') else 1)"'.format(sys.executable, name)


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd)] + list(args), capture_output=True, text=True, check=True)


class LoopCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        tmp = Path(self.tmp.name)
        self.state = tmp / "state"
        self.state.mkdir()
        bin_dir = tmp / "bin"
        bin_dir.mkdir()
        for name, body in (("gh", GH), ("agent", AGENT)):
            path = bin_dir / name
            path.write_text(body)
            path.chmod(path.stat().st_mode | stat.S_IEXEC)
        self.work = tmp / "work"
        self.make_workspace(tmp)
        agent = '"{}" "{}"'.format(sys.executable, bin_dir / "agent")
        self.cfg = dict(loop.DEFAULTS, agent=agent, reader_agent=agent, test_command=exists_command("feature.txt"),
                        max_rounds=2, poll_seconds=0, worktree_dir=str(tmp / "trees"))
        waits = mock.patch.object(loop, "STATE_WAITS", (0, 0))
        waits.start()
        self.addCleanup(waits.stop)
        (self.state / "issues.json").write_text(json.dumps([issue(12)]))
        (self.state / "verdict").write_text("PASS")
        os.environ["LOOP_TEST_STATE"] = str(self.state)
        self.gh = mock.patch.object(github, "GH", [sys.executable, str(bin_dir / "gh")])
        self.gh.start()
        # The stand-ins read and print UTF-8, as gh and claude do, whatever this machine's locale is.
        self.utf8 = mock.patch.dict(os.environ, {"PYTHONUTF8": "1"})
        self.utf8.start()

    def tearDown(self):
        self.gh.stop()
        self.utf8.stop()
        os.environ.pop("LOOP_TEST_STATE", None)
        self.tmp.cleanup()

    def lines(self):
        return (self.work / ".loop" / "loop.log").read_text(encoding="utf-8").splitlines()

    def status(self):
        return json.loads((self.work / ".loop" / "status.json").read_text())

    def calls(self):
        return (self.state / "gh-calls").read_text().splitlines()

    def comments(self):
        """The text of each issue comment the loop posted (a body can run over several lines)."""
        text = (self.state / "gh-calls").read_text()
        return [chunk.split("--body ", 1)[1] for chunk in text.split("issue comment ")[1:]]

    def go(self, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return loop.Loop(self.work, self.cfg).run(once=True, **kwargs)

    def prompts(self):
        return [p for p in (self.state / "prompts").read_text().split("\n=====\n") if p.strip()]

    def blocked_by(self, number, *blockers):
        """GitHub's answer about an issue: each blocker as (number, state) or (number, state, repo)."""
        (self.state / "blockers-{}.json".format(number)).write_text(json.dumps([
            {"number": one[0], "state": one[1], "title": "A secret title",
             "repository_url": "https://api.github.com/repos/" + (one[2] if len(one) > 2 else "acme/app")} for one in blockers]))

    def sub(self, number, state="open", labels=(), assignees=()):
        found = issue(number, labels=labels, assignees=assignees, title="Step {}".format(number))
        found["state"] = state
        return found

    def hook(self, at, body="", **settings):
        """Add a hook that saves its event in a file of its own, then runs body. Two hooks can run at once, and on
        Windows their appends to one file can land on top of each other."""
        script = Path(self.tmp.name) / "hook{}.py".format(len(self.cfg["hooks"]))
        script.write_text("import json, os, subprocess, sys, time\n"
                          "event = json.load(sys.stdin)\n"
                          "name = os.path.join({!r}, 'event-{{:020d}}-{{}}'.format(time.time_ns(), os.getpid()))\n"
                          "with open(name + '.part', 'w') as out:\n    out.write(json.dumps(event))\n"
                          "os.replace(name + '.part', name + '.json')\n{}\n".format(str(self.state), body))
        self.cfg["hooks"] = self.cfg["hooks"] + [
            dict({"at": at, "run": '"{}" "{}"'.format(sys.executable, script)}, **settings)]

    def events(self, at=None):
        found = [json.loads(path.read_text()) for path in sorted(self.state.glob("event-*.json"))]
        return [e for e in found if at in (None, e["at"])]

    def with_fields(self, found=None, fails=False):
        """The GitHub tracker, standing in for one with custom fields."""
        class FieldTracker(github.Tracker):
            has_fields = True

            def fields(self, number):
                if fails:
                    raise loop.adapters.AdapterError("read #{}'s fields".format(number), "board", "HTTP 500")
                return dict(found or {})
        patch = mock.patch.object(github, "Tracker", FieldTracker)
        patch.start()
        self.addCleanup(patch.stop)


class TestWithoutGit(LoopCase):
    """Discovery, configuration, locks and other checks that never need a Git repository."""

    def make_workspace(self, tmp):
        self.work.mkdir()
        (self.work / "README.md").write_text("hi")

    def test_a_failed_login_lookup_retries_next_poll_and_keeps_a_success(self):
        issues = [issue(11, assignees=("sam",)), issue(12, assignees=("pat",))]
        (self.state / "issues.json").write_text(json.dumps(issues))
        runner = loop.Loop(self.work, self.cfg)
        replies = [loop.adapters.AdapterError("offline"), "pat"]
        with mock.patch.object(runner.tracker, "me", side_effect=replies) as me, logged(self, runner, "ERROR"):
            self.assertIsNone(runner.discover())
            self.assertEqual(runner.discover()["number"], 12)
            self.assertEqual(runner.discover()["number"], 12)
            self.assertEqual(me.call_count, 2)

    def test_an_epic_reuses_a_failed_login_lookup_in_the_same_poll(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12), issue(13)]))
        (self.state / "sub-12.json").write_text(json.dumps([self.sub(21, assignees=("pat",))]))
        runner = loop.Loop(self.work, self.cfg)
        replies = [loop.adapters.AdapterError("offline"), "pat"]
        with mock.patch.object(runner.tracker, "me", side_effect=replies) as me, logged(self, runner, "ERROR", "WAIT"):
            self.assertEqual(runner.discover()["number"], 13)
            self.assertEqual(me.call_count, 1)
            self.assertEqual(runner.discover()["number"], 21)
            self.assertEqual(me.call_count, 2)

    def test_with_stop_on_block_a_blocked_issue_stops_the_loop_taking_another(self):
        self.cfg["stop_on_block"] = True
        (self.state / "issues.json").write_text(json.dumps([  # newest first, as gh gives them, and the oldest is named
            issue(14, labels=("loop-blocked",)), issue(12), issue(11, labels=("loop-blocked",))]))
        self.assertEqual(self.go(), 0)
        steps = [step_of(l) for l in self.lines()]
        self.assertNotIn("SHAPE", steps)
        self.assertTrue(any("#11 is blocked" in l and "stop_on_block" in l for l in self.lines()), self.lines())

    def test_stop_on_block_must_be_true_or_false(self):
        self.cfg["stop_on_block"] = "yes"
        self.assertEqual(self.go(), 1)
        self.assertIn("stop_on_block", self.lines()[-1])

    def test_an_epic_waits_on_a_blocked_sub_issue_and_takes_nothing_after_it(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12, title="The epic")]))
        (self.state / "sub-12.json").write_text(json.dumps([self.sub(21, labels=("loop-blocked",)), self.sub(22)]))
        self.go()
        self.assertFalse(any(c.startswith("pr create") for c in self.calls()))
        self.assertTrue(any("epic #12 waits" in l and "#21 is blocked" in l for l in self.lines()), self.lines())

    def test_mixed_case_blocked_label_skips_a_github_issue(self):
        issues = [issue(12, labels=("loop-ready", "Loop-Blocked")), issue(13)]
        (self.state / "issues.json").write_text(json.dumps(issues))
        self.assertEqual(loop.Loop(self.work, self.cfg).discover()["number"], 13)

    def test_mixed_case_blocked_label_holds_a_github_epic(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12), issue(13)]))
        children = [self.sub(21, labels=("Loop-Blocked",)), self.sub(22)]
        (self.state / "sub-12.json").write_text(json.dumps(children))
        runner = loop.Loop(self.work, self.cfg)
        with logged(self, runner, "WAIT"):
            self.assertEqual(runner.discover()["number"], 13)

    def test_an_epic_waits_while_its_sub_issue_has_an_open_pull_request(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12, title="The epic")]))
        (self.state / "sub-12.json").write_text(json.dumps([self.sub(21), self.sub(22)]))
        (self.state / "open-prs").write_text("loop/issue-21\n")
        self.go()
        self.assertFalse(any(c.startswith("pr create") for c in self.calls()))
        self.assertTrue(any("epic #12 waits" in l and "#21" in l and "pull request" in l for l in self.lines()))

    def test_an_issue_with_an_open_blocker_waits_and_the_next_one_goes(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12), issue(14)]))
        self.blocked_by(12, (11, "closed"), (13, "open"), (7, "open", "acme/other"))
        runner = loop.Loop(self.work, self.cfg)
        with logged(self, runner, "WAIT"):  # once a run, though it's asked at every look
            self.assertEqual([runner.discover()["number"] for _ in range(2)], [14, 14])
        self.assertTrue(self.lines()[0].endswith("waits: blocked by #13, acme/other#7"), self.lines())
        self.blocked_by(12, (11, "closed"), (13, "closed"), (7, "closed", "acme/other"))
        self.assertEqual(runner.discover()["number"], 12)

    def test_an_issue_asked_for_by_number_still_waits_for_its_blocker(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12), issue(14)]))
        self.blocked_by(12, (13, "open"))
        self.assertEqual(self.go(only=12), 0)
        self.assertEqual([step_of(l) for l in self.lines()], ["WAIT", "IDLE"])
        self.assertEqual(self.go(dry_run=True), 0)
        self.assertIn("blocked by #13", self.lines()[-2])
        self.assertIn("#14 DISCOVER would pick", self.lines()[-1])

    def test_a_blocker_holds_an_epic_whether_its_the_epics_or_its_next_sub_issues(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12, title="The epic"), issue(14)]))
        (self.state / "sub-12.json").write_text(json.dumps([self.sub(21), self.sub(22)]))
        for held, why in ((12, "epic #12 waits: blocked by #13"), (21, "epic #12 waits: #21 is blocked by #13")):
            with self.subTest(held=held):
                self.blocked_by(held, (13, "open"))
                runner = loop.Loop(self.work, self.cfg)
                with logged(self, runner, "WAIT"):
                    self.assertEqual(runner.discover()["number"], 14)
                self.assertTrue(self.lines()[-1].endswith(why), self.lines())
                self.blocked_by(held)
        self.assertEqual(loop.Loop(self.work, self.cfg).discover()["number"], 21)

    def test_blockers_that_cant_be_read_hold_the_issue_with_one_error(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12), issue(14)]))
        (self.state / "blockers-12.json").write_text("{}")
        runner = loop.Loop(self.work, self.cfg)
        with logged(self, runner, "ERROR"):
            self.assertEqual([runner.discover()["number"] for _ in range(2)], [14, 14])
        self.assertIn("could not read #12's blockers", self.lines()[0])

    def test_an_issue_labelled_next_with_an_open_blocker_waits_and_the_next_one_goes(self):
        (self.state / "issues.json").write_text(json.dumps([
            issue(5), issue(12, labels=("loop-ready", "loop-next")), issue(14, labels=("loop-ready", "loop-next"))]))
        self.blocked_by(12, (13, "open"))
        runner = loop.Loop(self.work, self.cfg)
        with logged(self, runner, "WAIT"):
            self.assertEqual(runner.discover()["number"], 14)

    def test_the_status_queue_and_a_dry_run_show_the_same_order(self):
        (self.state / "issues.json").write_text(json.dumps([
            issue(9), issue(12, labels=("loop-ready", "loop-next")), issue(5)]))
        self.assertEqual(loop.Loop(self.work, self.cfg).discover()["number"], 12)
        self.assertEqual([row["number"] for row in self.status()["queue"]], [12, 5, 9])
        self.assertEqual(self.go(dry_run=True), 0)
        self.assertIn("#12 DISCOVER would pick", self.lines()[-1])

    def test_a_dry_run_leaves_the_next_label_on(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12, labels=("loop-ready", "loop-next"))]))
        self.assertEqual(self.go(dry_run=True), 0)
        self.assertIn("#12 DISCOVER would pick", self.lines()[-1])
        self.assertFalse(any("loop-next" in c for c in self.calls()), self.calls())

    def test_blockers_are_asked_only_up_to_the_issue_it_takes(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12), issue(14)]))
        self.assertEqual(loop.Loop(self.work, self.cfg).discover()["number"], 12)
        self.assertEqual(len([c for c in self.calls() if "blocked_by" in c]), 1)

    def test_an_epic_labelled_next_loses_that_label_too_once_its_done(self):
        """Or it would go to the front again the day someone puts it back on the loop."""
        for labels in (("loop-ready",), ("loop-ready", "loop-next")):
            with self.subTest(labels):
                runner = loop.Loop(self.work, self.cfg)
                with mock.patch.object(runner.tracker, "children", return_value=[dict(issue(13), state="closed")]), \
                        mock.patch.object(runner.tracker, "mark", return_value=None) as mark:
                    self.assertIsNone(runner.epic_step(github.as_item(issue(12, labels=labels))))
                mark.assert_called_once_with(12, add=(), remove=list(labels))

    def test_an_epic_with_every_sub_issue_closed_loses_its_label_and_says_so(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12, title="The epic")]))
        (self.state / "sub-12.json").write_text(json.dumps([self.sub(20, "closed"), self.sub(21, "closed")]))
        self.go()
        calls = self.calls()
        self.assertTrue(any(c.startswith("issue edit 12") and "--remove-label loop-ready" in c for c in calls), calls)
        self.assertTrue(any("Every sub-issue is closed" in c for c in self.comments()), self.comments())
        self.assertFalse(any(c.startswith("pr create") for c in calls))

    def test_a_malformed_hook_stops_the_loop_before_it_starts_and_is_named(self):
        good = {"at": "pre:build", "run": "true"}
        for bad in ("true", {"at": "pre:build"}, {"run": "true"}, dict(good, at="pre:pr"), dict(good, at="around:build"),
                    dict(good, at="pre:lunch"), dict(good, run=" "), dict(good, command="true"), dict(good, timeout=0),
                    dict(good, timeout=True), dict(good, every=5), dict(good, on_fail="stop"), dict(good, on_fail="fix"),
                    dict(good, at="post:build", on_fail="block"), dict(good, at="during:build", on_fail="block")):
            with self.subTest(hook=bad):
                self.cfg["hooks"] = [good, bad]
                self.assertEqual(self.go(), 1)
                self.assertIn("hooks entry 2", self.lines()[-1])
        self.cfg["hooks"] = good
        self.assertEqual(self.go(), 1)
        self.assertIn("hooks isn't a list", self.lines()[-1])

    def test_the_old_metrics_setting_is_refused_with_the_hooks_that_replace_it(self):
        self.cfg["metrics"] = {"url": "https://example.test/runs", "token_env": "METRICS_TOKEN"}
        self.assertEqual(self.go(), 1)
        said = self.lines()[-1]
        entries = json.loads(said[said.index("["):said.rindex("]") + 1])
        self.assertEqual([e["at"] for e in entries], ["post:issue", "post:pr"])
        self.assertEqual(entries[0]["run"],
                         "python3 scripts/export.py --url https://example.test/runs --token-env METRICS_TOKEN")
        self.assertIsNone(loop.hooks_problem({"hooks": entries}))

    def test_a_malformed_hook_after_a_gateway_entry_is_named_by_its_place_in_loop_json(self):
        self.cfg["hooks"] = [{"at": "pre:draft", "run": "true", "for": "workflows"}, {"at": "pre:lunch", "run": "true"}]
        self.assertEqual(self.go(), 1)
        self.assertIn("hooks entry 2", self.lines()[-1])

    def test_a_dry_run_lists_only_the_loops_own_hooks(self):
        self.hook("pre:loop")
        self.cfg["hooks"].append({"at": "pre:draft", "run": "true", "for": "workflows"})
        self.go(dry_run=True)
        self.assertEqual(len([l for l in self.lines() if " HOOK would run at " in l]), 1)

    def test_fields_that_cant_be_read_block_the_issue_without_quoting_them(self):
        self.with_fields(fails=True)
        self.cfg["fields"] = ["Custom.AcceptanceNotes"]
        self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "blocked")
        self.assertIn("could not read the ticket's fields: HTTP 500", "\n".join(self.lines()))

    def test_fields_with_a_tracker_that_has_none_stop_the_loop_before_it_starts(self):
        self.cfg["fields"] = ["Custom.AcceptanceNotes"]
        self.assertEqual(self.go(), 1)
        self.assertIn("the github tracker has none", self.lines()[-1])
        self.assertFalse((self.work / ".loop" / "issue-12").exists())

    def test_fields_that_arent_a_list_of_names_stop_the_loop(self):
        self.with_fields()
        for bad in ("Custom.AcceptanceNotes", [""], [3], {"a": 1}):
            with self.subTest(fields=bad):
                self.cfg["fields"] = bad
                self.assertEqual(self.go(), 1)
                self.assertIn("fields in loop.json must be a list of field names", self.lines()[-1])

    def test_a_dry_run_lists_the_hooks_and_runs_none(self):
        self.hook("pre:loop")
        self.hook("post:issue")
        self.go(dry_run=True)
        self.assertEqual(self.events(), [])
        self.assertEqual(len([l for l in self.lines() if " HOOK would run at " in l]), 2)

    def test_a_during_hook_a_killed_run_left_running_is_ended_by_the_next(self):
        runner = loop.Loop(self.work, self.cfg)
        left = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"], **loop.own_group())
        self.addCleanup(left.wait)
        runner.record_child(runner.dir / "child-build-0", left.pid, "hook", "x", self.work, True, 12)
        with contextlib.redirect_stdout(io.StringIO()):
            runner.recover()
        self.assertIsNotNone(left.wait(timeout=10))
        self.assertFalse((runner.dir / "child-build-0").exists())

    def test_a_loop_with_its_state_in_its_own_repo_says_dot_loop(self):
        """With no state folder given, messages say .loop whatever folder the repo is in."""
        with mock.patch.object(loop, "ROOT", self.work.parent):
            self.assertEqual(loop.Loop(self.work, self.cfg).where(), ".loop")

    def test_status_keeps_the_newest_issues_first_and_survives_a_bad_file(self):
        (self.work / ".loop").mkdir(exist_ok=True)
        (self.work / ".loop" / "status.json").write_text("{not json")
        runner = loop.Loop(self.work, self.cfg)
        for number in range(1, loop.STATUS_KEEP + 6):
            runner.mark(number, title="t", state="pr")
        runner.mark(3, state="blocked")
        numbers = [r["number"] for r in self.status()["issues"]]
        self.assertEqual(len(numbers), loop.STATUS_KEEP)
        self.assertEqual(numbers[:2], [3, loop.STATUS_KEEP + 5])

    def test_status_keeps_an_open_pull_request_until_the_loop_has_seen_it_close(self):
        link = "https://example.test/pull/{}".format
        runner = loop.Loop(self.work, self.cfg)
        runner.mark(1, state="pr", pr=link(1))
        runner.mark(2, state="pr", pr=link(2), recorded=[link(2), "merged"])  # its checkout was kept
        runner.mark(3, state="pr", pr=link(3), recorded=[link(9), "closed"])  # that was an earlier one of its
        for number in range(10, 10 + loop.STATUS_KEEP):
            runner.mark(number, state="blocked")
        numbers = [r["number"] for r in self.status()["issues"]]
        self.assertEqual(numbers, list(range(9 + loop.STATUS_KEEP, 9, -1)) + [3, 1])
        for number in range(1000, 1000 + loop.OPEN_KEEP):
            runner.mark(number, state="pr", pr=link(number))
        self.assertEqual(len(self.status()["issues"]), loop.OPEN_KEEP)

    def test_a_stop_and_a_crash_say_how_long_the_run_took(self):
        def back(minutes):
            return (datetime.now() - timedelta(minutes=minutes)).isoformat(timespec="seconds")
        runner = loop.Loop(self.work, self.cfg)
        runner.mark(1, state="working", started=back(30))
        runner.mark(1, state="stopped")
        self.assertLess(abs(runner.row(1)["minutes"] - 30), 1)
        runner.mark(2, state="working", started=back(30))
        runner.row(2)["updated"] = back(25)
        with logged(self, runner, "ERROR"):
            runner.recover()  # the machine was off since then
        self.assertEqual(runner.row(2)["state"], "interrupted")
        self.assertLess(abs(runner.row(2)["minutes"] - 5), 1)

    def test_the_repos_name_never_holds_who_signs_in(self):
        runner = loop.Loop(self.work, self.cfg)
        for url, name in (("https://github.com/o/r.git", "o/r"), ("git@github.com:o/r.git", "o/r"),
                          ("https://who@h.example/r", "h.example/r"), ("https://who@h.example/o/r", "o/r")):
            with mock.patch.object(runner, "git", return_value=(0, url + "\n")):
                self.assertEqual(runner.repo_name(), name)

    def test_a_failed_open_pr_lookup_holds_the_issue_until_a_later_pass(self):
        runner = loop.Loop(self.work, self.cfg)
        with mock.patch.object(runner.code_host, "open_pr", side_effect=loop.adapters.AdapterError("unreachable")):
            with logged(self, runner, "ERROR"):
                self.assertIsNone(runner.discover())
        self.assertEqual(runner.discover()["number"], 12)

    def test_an_agent_that_fails_says_why_from_its_stderr(self):
        code, said = self.failing_agent()
        self.assertEqual(code, 3)
        self.assertIn("no such model", said)

    def failing_agent(self):
        script = self.state / "fails.py"
        script.write_text("import sys\nsys.stdin.read()\nsys.stderr.write('no such model\\n')\nsys.exit(3)\n")
        self.cfg["reader_agent"] = '"{}" "{}"'.format(sys.executable, script)
        return loop.Loop(self.work, self.cfg).agent("reader_agent", "prompt", self.work)

    def test_a_lock_held_by_another_users_process_is_respected(self):
        (self.work / ".loop").mkdir(exist_ok=True)
        (self.work / ".loop" / "lock").write_text("1")
        with mock.patch.object(loop, "pid_alive", return_value=True):
            self.assertEqual(self.go(), 1)

    def test_dry_run_names_the_issue_and_starts_no_agent(self):
        self.go(dry_run=True)
        self.assertEqual(len(self.lines()), 1)
        self.assertIn("would pick", self.lines()[0])
        self.assertFalse((self.work / ".loop" / "issue-12").exists())

    def test_a_dry_run_skips_a_finished_epic_without_changing_it(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12), issue(13)]))
        (self.state / "sub-12.json").write_text(json.dumps([self.sub(20, "closed")]))
        self.assertEqual(self.go(dry_run=True), 0)
        self.assertIn("#13 DISCOVER would pick", self.lines()[-1])
        self.assertEqual(self.go(dry_run=True, only=12), 0)
        self.assertIn("IDLE nothing ready", self.lines()[-1])
        self.assertFalse(any(c.startswith(("issue edit", "issue comment")) for c in self.calls()), self.calls())
        self.assertFalse((self.work / ".loop" / "status.json").exists())

    def test_nothing_ready_logs_idle_once(self):
        (self.state / "issues.json").write_text("[]")
        self.go()
        self.assertEqual([step_of(l) for l in self.lines()], ["IDLE"])

    def test_a_second_loop_is_refused_while_one_holds_the_lock(self):
        (self.work / ".loop").mkdir(exist_ok=True)
        (self.work / ".loop" / "lock").write_text(str(os.getpid()))
        self.assertEqual(self.go(), 1)
        self.assertFalse((self.work / ".loop" / "loop.log").exists())

    def try_lock_in_child(self):
        # A winning child exits without cleanup, as a killed loop would.
        code = "import loop, sys; runner = loop.Loop(sys.argv[1]); print(runner.take_lock())"
        return subprocess.run([sys.executable, "-c", code, str(self.work)], cwd=loop.ROOT / "scripts",
                              capture_output=True, text=True, check=True, timeout=30).stdout.strip()

    def test_simultaneous_starts_and_stale_recovery_choose_one_owner(self):
        lock = self.work / ".loop" / "lock"
        write = Path.write_text

        def while_claiming(path, *args, **kwargs):
            if path == lock:
                # Stop just before the PID write, where the other process used to see a free lock.
                attempts.append(self.try_lock_in_child())
            return write(path, *args, **kwargs)

        for stale in (False, True):
            with self.subTest(stale=stale):
                lock.unlink(missing_ok=True)
                if stale:
                    self.assertEqual(self.try_lock_in_child(), "True")
                attempts = []
                runner = loop.Loop(self.work, self.cfg)
                with mock.patch.object(Path, "write_text", while_claiming):
                    self.assertTrue(runner.take_lock())
                self.assertEqual(attempts, ["False"])
                self.assertEqual(self.try_lock_in_child(), "False")
                self.assertEqual(lock.read_text(), str(os.getpid()))
                runner.release_lock()
                self.assertFalse(lock.exists())

    def test_release_keeps_another_owners_pid(self):
        runner = loop.Loop(self.work, self.cfg)
        lock = runner.dir / "lock"
        self.assertTrue(runner.take_lock())
        lock.write_text("234567")
        runner.release_lock()
        self.assertEqual(lock.read_text(), "234567")

    def test_a_killed_loops_pid_that_another_process_has_now_doesnt_keep_the_lock(self):
        code = "import loop, sys, time; print(loop.Loop(sys.argv[1]).take_lock(), flush=True); time.sleep(60)"
        env = dict(os.environ, PYTHONPATH=str(loop.ROOT / "scripts"))
        proc = subprocess.Popen([sys.executable, "-c", code, str(self.work)], stdout=subprocess.PIPE, text=True, env=env)
        try:
            self.assertEqual(proc.stdout.readline().strip(), "True")
            self.assertFalse(loop.Loop(self.work, self.cfg).take_lock())  # it's running
        finally:
            proc.kill()  # as in a power cut
            proc.communicate()
        lock = self.work / ".loop" / "lock"
        self.assertEqual(lock.read_text(), str(proc.pid))
        runner = loop.Loop(self.work, self.cfg)
        with mock.patch.object(loop, "pid_alive", return_value=True):
            lock.write_text("4242")  # one from before the guard, which is all there is to go on
            self.assertFalse(runner.take_lock())
            lock.write_text(str(proc.pid))
            self.assertTrue(runner.take_lock())
        self.assertEqual(lock.read_text(), str(os.getpid()))
        runner.release_lock()
        self.assertFalse(lock.exists())

    def test_running_says_yes_no_or_cant_tell_and_never_writes(self):
        folder = self.work / ".loop"
        lock, guard = folder / "lock", folder / "lock.guard"
        self.assertIs(loop.running(folder), False)  # no folder yet, and looking makes none
        self.assertFalse(folder.exists())
        runner = loop.Loop(self.work, self.cfg)
        self.assertIs(loop.running(folder), False)
        self.assertTrue(runner.take_lock())
        self.assertIs(loop.running(folder), True)
        self.assertIs(loop.running(str(folder)), True)
        runner.release_lock()
        self.assertIs(loop.running(folder), False)

        self.assertEqual(self.try_lock_in_child(), "True")  # it ended with no cleanup, as in a power cut
        left = (lock.read_bytes(), guard.read_bytes())
        with mock.patch.object(processes, "pid_alive", return_value=True):  # its PID is another program's now
            self.assertIs(loop.running(folder), False)
            with mock.patch.object(processes.platform, "node", return_value="another-machine"):
                self.assertIs(loop.running(folder), None)  # in a container, say, whose lock can't be seen here
        self.assertEqual((lock.read_bytes(), guard.read_bytes()), left)

        for kept in (b"", b"4242", b"17 " + loop.guard_text(17).split(b" ", 1)[1]):
            with self.subTest(guard=kept):  # an older loop's, or one that isn't this lock's
                lock.write_text("4242")
                guard.write_bytes(kept)
                self.assertIs(loop.running(folder), None)
        guard.write_bytes(loop.guard_text(4242))
        for held in ("", "not a pid"):
            with self.subTest(lock=held):
                lock.write_text(held)
                self.assertIs(loop.running(folder), None)
        guard.unlink()
        self.assertIs(loop.running(folder), None)
        self.assertFalse(guard.exists())

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no pipes on disk here")
    def test_running_cant_tell_from_a_pipe_and_doesnt_wait_on_it(self):
        """An agent in a container shares .loop with this machine, and opening a pipe waits for whoever writes to it."""
        folder = self.work / ".loop"
        for name in ("lock.guard", "lock"):
            with self.subTest(name):
                self.assertEqual(self.try_lock_in_child(), "True")
                (folder / name).unlink()
                os.mkfifo(folder / name)
                said = []
                look = threading.Thread(target=lambda: said.append(loop.running(folder)), daemon=True)
                look.start()
                look.join(10)
                self.assertEqual(said, [None])
                (folder / name).unlink()

    def test_running_cant_tell_where_the_lock_cant_be_asked_for(self):
        self.assertEqual(self.try_lock_in_child(), "True")
        for why in (OSError(errno.ENOLCK, "no locks here"), ImportError("fcntl")):
            with self.subTest(why=why), mock.patch.object(processes, "try_lock", side_effect=why):
                self.assertIs(loop.running(self.work / ".loop"), None)

    def test_a_look_doesnt_stop_a_loop_from_starting_and_two_looks_dont_say_running(self):
        self.assertEqual(self.try_lock_in_child(), "True")
        folder = self.work / ".loop"
        for start in (False, True):
            with self.subTest(start=start), (folder / "lock.guard").open("rb") as look:
                self.assertTrue(loop.try_lock(look))
                threading.Timer(0.05, look.close).start()
                if start:
                    runner = loop.Loop(self.work, self.cfg)
                    self.assertTrue(runner.take_lock())
                    runner.release_lock()
                else:
                    self.assertIs(loop.running(folder), False)

    def test_a_status_write_error_still_releases_the_lock(self):
        runner = loop.Loop(self.work, self.cfg)
        with mock.patch.object(runner, "loop_until_done", return_value=0), \
                mock.patch.object(runner, "save_status", side_effect=OSError("full")):
            with self.assertRaisesRegex(OSError, "full"):
                runner.run(once=True)
        self.assertFalse((runner.dir / "lock").exists())
        self.assertEqual(self.try_lock_in_child(), "True")

    def test_a_stale_lock_is_replaced(self):
        (self.work / ".loop").mkdir(exist_ok=True)
        (self.work / ".loop" / "lock").write_text("999999")
        self.assertEqual(self.go(dry_run=True), 0)

    def test_a_stop_while_it_waits_for_an_issue_ends_it_soon(self):
        (self.state / "issues.json").write_text("[]")
        self.cfg["poll_seconds"] = 60
        runs, waits = loop.Loop(self.work, self.cfg), []

        def asked(seconds):
            waits.append(seconds)
            if len(waits) == 3:
                (runs.dir / "STOP").write_text("")
        with mock.patch.object(loop.time, "sleep", asked), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runs.run(), 0)
        self.assertEqual((len(waits), max(waits) <= 1), (3, True))
        self.assertIn("STOPPED", self.lines()[-1])

    def test_a_stop_while_it_looks_for_an_issue_starts_none(self):
        runner = loop.Loop(self.work, self.cfg)
        original = runner.discover

        def discover(only=None):
            (runner.dir / "STOP").write_text("")
            return original(only)

        runner.discover = discover
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.run(once=True), 0)
        self.assertEqual([step_of(l) for l in self.lines()], ["STOPPED"])
        self.assertEqual(self.status()["issues"], [])

    def test_each_kind_of_block_says_what_to_fix_before_trying_again(self):
        ticket = loop.block_comment(4, "still failing after 5 rounds", 5, CFG)
        self.assertIn("To try again, fix the ticket (usually the Done means), then take loop-blocked off", ticket)
        machine = loop.block_comment(4, "build failed (agent exit 1)", None, CFG, fix=loop.FIX_MACHINE)
        self.assertIn("To try again, fix what stopped it on the machine that ran it (its log is "
                      ".loop/loop.log), then take loop-blocked off", machine)
        self.assertNotIn("Done means", machine)

    def test_a_budget_that_isnt_a_number_stops_the_loop_before_any_agent(self):
        self.cfg["max_issue_cost_usd"] = "15"
        self.assertEqual(self.go(), 1)
        self.assertIn("max_issue_cost_usd isn't a number of dollars above 0", "\n".join(self.lines()))
        self.assertFalse((self.work / ".loop" / "issue-12").exists())

    def test_a_warm_idle_poll_needs_just_one_tracker_call(self):
        (self.state / "issues.json").write_text("[]")
        runner = loop.Loop(self.work, self.cfg)
        runner.discover()  # the first poll also looks up the login
        before = len(self.calls())
        runner.tidy()
        self.assertIsNone(runner.discover())
        self.assertEqual([call.split()[:2] for call in self.calls()[before:]], [["issue", "list"]])

    def test_discover_asks_github_for_ready_issues_alone_with_no_low_cap(self):
        self.go(dry_run=True)
        listing = next(c for c in self.calls() if c.startswith("issue list"))
        self.assertIn("--label loop-ready", listing)
        limit = int(listing.split("--limit ")[1].split()[0])
        self.assertGreaterEqual(limit, 1000)

    def test_an_issue_left_working_by_a_run_that_died_is_marked_interrupted(self):
        runner = loop.Loop(self.work, self.cfg)
        runner.mark(7, title="Half done", step="BUILD", state="working", round=2)
        runner.mark(8, title="Finished", state="pr")
        (self.state / "issues.json").write_text("[]")
        self.go()
        rows = {r["number"]: r for r in self.status()["issues"]}
        self.assertEqual(rows[7]["state"], "interrupted")
        self.assertIn("ended without finishing", rows[7]["note"])
        self.assertEqual(rows[8]["state"], "pr")
        self.assertIn("#7", "\n".join(l for l in self.lines() if step_of(l) == "ERROR"))


class TestAPass(LoopCase):
    """Every test of Git behavior gets a fresh local clone and a private bare origin."""

    def make_workspace(self, tmp):
        origin = tmp / "origin.git"
        git(tmp, "init", "-q", "--bare", "-b", "main", str(origin))
        git(tmp, "clone", "-q", "-c", "user.email=t@example.test", "-c", "user.name=Test", str(origin), str(self.work))
        (self.work / "README.md").write_text("hi")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-q", "-m", "init")
        git(self.work, "push", "-q", "-u", "origin", "main")

    # -- stop_on_block (SPEC-005 REQ-006) --------------------------------

    def test_by_default_a_blocked_issue_doesnt_stop_the_next(self):
        (self.state / "issues.json").write_text(json.dumps([issue(11, labels=("loop-blocked",)), issue(12)]))
        self.assertEqual(self.go(), 0)
        self.assertIn("SCALE", [step_of(l) for l in self.lines()])

    # -- epics (SPEC-005 REQ-010 to REQ-012) -------------------------------

    def test_an_epic_works_its_first_open_sub_issue(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12, title="The epic")]))
        (self.state / "sub-12.json").write_text(json.dumps([self.sub(20, "closed"), self.sub(21), self.sub(22)]))
        self.assertEqual(self.go(), 0)
        self.assertIn("pr create", "\n".join(self.calls()))
        self.assertTrue(any(l.startswith("pr create") and "loop/issue-21" in l for l in self.calls()), self.calls())
        self.assertEqual(self.status()["issues"][0]["number"], 21)

    def test_a_waiting_epic_lets_the_next_ready_issue_go(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12, title="The epic"), issue(13)]))
        (self.state / "sub-12.json").write_text(json.dumps([self.sub(21, labels=("loop-blocked",))]))
        self.go()
        self.assertTrue(any(l.startswith("pr create") and "loop/issue-13" in l for l in self.calls()), self.calls())

    def go_with_failed_sub_issue_lookup(self, **kwargs):
        (self.state / "issues.json").write_text(json.dumps([issue(12), issue(13)]))
        (self.state / "sub-12.json").write_text("{}")
        self.assertEqual(self.go(**kwargs), 0)
        self.assertTrue(any("ERROR #12" in l and "gh's answer wasn't a list" in l for l in self.lines()), self.lines())
        self.assertFalse(self.branches())
        self.assertFalse(any(c.startswith(("issue edit 12", "issue comment 12")) for c in self.calls()))

    def test_preview_skips_an_issue_when_its_sub_issue_lookup_fails(self):
        self.go_with_failed_sub_issue_lookup(dry_run=True)
        picks = [l for l in self.lines() if "would pick" in l]
        self.assertEqual(len(picks), 1)
        self.assertIn("#13 DISCOVER", picks[0])

    def test_failed_sub_issue_lookup_lets_the_next_ready_issue_go(self):
        self.go_with_failed_sub_issue_lookup()
        self.assertTrue(any(c.startswith("pr create") and "loop/issue-13" in c for c in self.calls()), self.calls())

    def test_a_failed_lookup_also_holds_the_issue_as_an_epics_first_child(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12), issue(13), issue(14)]))
        (self.state / "sub-12.json").write_text("{}")
        (self.state / "sub-13.json").write_text(json.dumps([self.sub(12, labels=("loop-ready",)), self.sub(15)]))
        with self.subTest(run="preview"):
            self.assertEqual(self.go(dry_run=True), 0)
            self.assertIn("#14 DISCOVER would pick", self.lines()[-1])
        with self.subTest(run="normal"):
            self.assertEqual(self.go(), 0)
            self.assertEqual(self.status()["issues"][0]["number"], 14)
            self.assertFalse(self.branches())
            self.assertFalse(any(c.startswith(("issue edit 12", "issue comment 12")) for c in self.calls()))

    def test_targeted_issue_waits_until_its_sub_issue_lookup_succeeds(self):
        (self.state / "record-prompts").touch()
        self.go_with_failed_sub_issue_lookup(only=12)
        self.assertFalse(any(c.startswith(("issue edit", "issue comment", "pr create")) for c in self.calls()))
        self.assertFalse(git(self.work, "branch", "--list", "loop/*").stdout)
        self.assertFalse((self.state / "prompts").exists())

        (self.state / "sub-12.json").write_text("[]")
        self.assertEqual(self.go(only=12), 0)
        self.assertTrue(any(c.startswith("pr create") and "loop/issue-12" in c for c in self.calls()), self.calls())

    # -- hooks (SPEC-006) --------------------------------------------------

    def test_hooks_run_before_and_after_the_loop_and_every_step_in_order(self):
        points = ["loop", "discover", "issue", "shape", "build", "validate", "scale"]
        for point in points:
            self.hook("pre:" + point)
            self.hook("post:" + point)
        self.assertEqual(self.go(), 0)
        self.assertEqual([e["at"] for e in self.events()], [
            "pre:loop", "pre:discover", "post:discover", "pre:issue", "pre:shape", "post:shape", "pre:build",
            "post:build", "pre:validate", "post:validate", "pre:scale", "post:scale", "post:issue", "post:loop"])
        keys = {"v", "at", "time", "repo", "issue", "round", "outcome", "tests", "review", "cost_usd", "cost_estimated", "minutes", "pr",
                "pr_closed_at", "folder", "checkout"}
        for event in self.events():
            self.assertEqual(set(event), keys, event["at"])
            self.assertNotIn("Add the thing", json.dumps(event))  # no title
            self.assertEqual(event["issue"], None if event["at"] in ("pre:loop", "pre:discover", "post:loop") else 12)
        ended = self.events("post:issue")[0]
        self.assertEqual((ended["outcome"], ended["round"], ended["tests"], ended["review"], ended["pr"]),
                         ("pr", 1, "passed", "PASS", "https://example.test/pull/1"))
        self.assertTrue(Path(ended["checkout"]).is_dir() and Path(ended["folder"]).is_dir())
        self.assertIsNone(self.events("post:validate")[0]["outcome"])
        self.assertEqual(self.events("post:loop")[0]["outcome"], "ended")

    def test_a_failing_hook_warns_once_and_the_loop_goes_on(self):
        self.hook("pre:build", "print('why it failed'); sys.exit(3)")
        self.assertEqual(self.go(), 0)
        warned = [l for l in self.lines() if " WARN " in l]
        self.assertEqual(len(warned), 1, warned)
        self.assertIn("pre:build hook failed (exit 3)", warned[0])
        self.assertIn("why it failed", (self.work / ".loop" / "issue-12" / "hooks.txt").read_text())
        self.assertIn("SCALE", [step_of(l) for l in self.lines()])

    def test_a_hook_past_its_timeout_is_ended_and_warned_about(self):
        self.hook("post:shape", "time.sleep(60)", timeout=1)
        began = time.time()
        self.assertEqual(self.go(), 0)
        self.assertLess(time.time() - began, 30)
        self.assertTrue(any("post:shape hook failed (timed out)" in l for l in self.lines()))

    def test_a_hook_that_may_block_stops_the_step_and_the_issue(self):
        for at, never in (("pre:issue", "SHAPE"), ("pre:shape", "SHAPE"), ("pre:build", "BUILD"),
                          ("pre:validate", "VALIDATE"), ("post:validate", "SCALE"), ("pre:scale", "SCALE")):
            with self.subTest(at=at):
                self.tearDown()
                self.setUp()
                self.hook(at, "sys.exit(1)", on_fail="block")
                self.hook("post:issue")
                self.go()
                self.assertFalse(any(c.startswith("pr create") for c in self.calls()))
                self.assertNotIn(never, [step_of(l) for l in self.lines()])
                self.assertIn("the {} hook failed (exit 1)".format(at), self.comments()[-1])
                self.assertNotIn("hook0.py", self.comments()[-1])  # the command stays on this machine
                self.assertEqual(self.events("post:issue")[0]["outcome"], "blocked")

    def test_a_hook_that_finds_something_sends_the_round_back_to_the_builder(self):
        (self.state / "record-prompts").write_text("")
        seen = self.state / "looked"
        self.hook("post:validate", "seen = {!r}\nif not os.path.exists(seen):\n    open(seen, 'w').close()\n"
                                   "    print('anyone can delete it')\n    sys.exit(3)".format(str(seen)), on_fail="fix")
        self.assertEqual(self.go(), 0)
        builds = [p for p in self.prompts() if "Make the change for issue" in p]
        self.assertEqual(len(builds), 2)
        self.assertNotIn("WHAT THE CHECK FOUND", builds[0])
        self.assertIn("WHAT THE CHECK FOUND:\nanyone can delete it", builds[1])
        self.assertTrue(any(c.startswith("pr create") for c in self.calls()))
        self.assertFalse((self.work / ".loop" / "issue-12" / "findings.txt").exists())  # fixed, so not told again
        # What was found stays in the issue's folder: not the log, a lesson, or anything posted.
        for told in ("\n".join(self.lines()), (self.work / ".loop" / "lessons.md").read_text(), "\n".join(self.calls())):
            self.assertNotIn("anyone can delete it", told)
        self.assertIn("found something to fix", (self.work / ".loop" / "lessons.md").read_text())

    def test_what_a_hook_found_is_told_again_until_it_looks_again(self):
        (self.state / "record-prompts").write_text("")
        # Round 1 is sent back; round 2 fails its review, so the hook doesn't look; round 3 still needs to know.
        self.hook("post:validate", "if event['round'] == 1:\n    open({!r}, 'w').write('FIX')\n    print('a hole')\n"
                                   "    sys.exit(3)".format(str(self.state / "verdict")), on_fail="fix")
        self.cfg["max_rounds"] = 3
        self.go()
        builds = [p for p in self.prompts() if "Make the change for issue" in p]
        self.assertEqual(["a hole" in p for p in builds], [False, True, True])
        self.assertIn("stopped on this issue after 3 rounds", self.comments()[-1])
        self.assertNotIn("a hole", self.comments()[-1])

    def test_a_hook_that_was_to_find_things_and_couldnt_look_blocks(self):
        self.hook("post:validate", "print('no'); sys.exit(1)", on_fail="fix")
        self.go()
        self.assertFalse(any(c.startswith("pr create") for c in self.calls()))
        self.assertIn("the post:validate hook failed (exit 1)", self.comments()[-1])

    def test_a_blocking_hook_before_discover_or_the_loop_takes_no_issue(self):
        for at, code in (("pre:discover", 0), ("pre:loop", 1)):
            with self.subTest(at=at):
                self.tearDown()
                self.setUp()
                self.hook(at, "sys.exit(1)", on_fail="block")
                self.assertEqual(self.go(), code)
                self.assertNotIn("DISCOVER", [step_of(l) for l in self.lines()])
                self.assertTrue(any("the {} hook failed".format(at) in l for l in self.lines()))
                self.assertFalse((self.work / ".loop" / "lock").exists())

    def test_a_during_hook_ends_with_its_step_and_so_does_what_it_started(self):
        pids = self.state / "pids"
        self.hook("during:validate",
                  "kid = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
                  "open({!r}, 'w').write('{{}} {{}}'.format(os.getpid(), kid.pid))\ntime.sleep(120)".format(str(pids)))
        wait = "import os, sys, time\nfor _ in range(200):\n    if os.path.exists({0!r}) and open({0!r}).read(): break\n" \
               "    time.sleep(0.1)\nsys.exit(0 if os.path.exists('feature.txt') else 1)\n".format(str(pids))
        (self.state / "wait.py").write_text(wait)
        self.cfg["test_command"] = '"{}" "{}"'.format(sys.executable, self.state / "wait.py")
        began = time.time()
        self.assertEqual(self.go(), 0)
        self.assertLess(time.time() - began, 60)
        for pid in map(int, pids.read_text().split()):
            for _ in range(50):
                if not loop.pid_alive(pid):
                    break
                time.sleep(0.1)
            self.assertFalse(loop.pid_alive(pid), pid)
        self.assertEqual(list((self.work / ".loop").glob("child*")), [])
        self.assertFalse(any(" WARN " in l for l in self.lines()), self.lines())

    def test_every_starts_a_during_hook_again_with_the_loop_as_it_is_now(self):
        self.hook("during:loop", every=0.2)
        self.hook("during:issue", "sys.exit(1)", every=0.2)
        self.cfg["test_command"] = '"{}" -c "import time; time.sleep(3)"'.format(sys.executable)
        self.assertEqual(self.go(), 0)
        self.assertGreater(len(self.events("during:loop")), 2)
        self.assertGreater(len(self.events("during:issue")), 2)
        self.assertEqual(self.events("during:issue")[-1]["round"], 1)
        warned = [l for l in self.lines() if " WARN " in l]
        self.assertEqual(len(warned), 1, warned)  # said once, not on every repeat

    def test_post_issue_doesnt_run_for_an_issue_that_was_stopped(self):
        self.hook("post:issue")
        self.hook("post:shape", "open({!r}, 'w').close()".format(str(self.work / ".loop" / "STOP")))
        self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "stopped")
        self.assertEqual(self.events("post:issue"), [])

    def test_a_round_git_wont_commit_blocks_and_opens_no_pull_request(self):
        """As with no user.name, or a pre-commit hook that refuses: the pull request would lack the change."""
        hook = self.work / ".git" / "hooks" / "pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho refused by the gate >&2\nexit 1\n")
        hook.chmod(0o755)
        self.go()
        self.assertTrue(any("commit failed: refused by the gate" in l for l in self.lines()), self.lines())
        self.assertFalse(any("PR opened" in l for l in self.lines()))

    def test_an_edit_a_hook_makes_to_the_checkout_is_never_tested_or_pushed(self):
        self.hook("pre:validate", "open(os.path.join(event['checkout'], 'extra.txt'), 'w').close()")
        self.cfg["test_command"] = '"{}" -c "import os, sys; sys.exit(os.path.exists(\'extra.txt\'))"'.format(sys.executable)
        self.assertEqual(self.go(), 0)
        self.assertTrue(any("a hook edited files; discarded" in l for l in self.lines()), self.lines())
        self.assertEqual(self.status()["issues"][0]["tests"], "passed")

    def test_an_edit_a_hook_stages_is_never_tested_either(self):
        self.hook("pre:validate", "import subprocess; open(os.path.join(event['checkout'], 'extra.txt'), 'w').close(); "
                                  "subprocess.run(['git', 'add', 'extra.txt'], cwd=event['checkout'], check=True)")
        self.cfg["test_command"] = '"{}" -c "import os, sys; sys.exit(os.path.exists(\'extra.txt\'))"'.format(sys.executable)
        self.assertEqual(self.go(), 0)
        self.assertTrue(any("a hook edited files; discarded" in l for l in self.lines()), self.lines())
        self.assertEqual(self.status()["issues"][0]["tests"], "passed")

    def pr_events(self, pr_state, ticks=1, before=None):
        """What post:issue and post:pr saw: issue 12's pull request opens, then tidy() runs, ticks times."""
        self.hook("post:issue")
        self.hook("post:pr")
        _, tree, tip = self.opened()
        if before:
            before(tree)
        (self.state / "pr-state").write_text(pr_state.format(tip))
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(ticks):
                loop.Loop(self.work, self.cfg).tidy()
        return self.events()

    def test_a_merged_or_closed_pull_request_runs_post_pr_once(self):
        for state in ("MERGED", "CLOSED"):
            with self.subTest(state=state):
                self.tearDown()
                self.setUp()
                opened, ended = self.pr_events(state + " {} 2026-12-22T09:00:00Z", ticks=2)
                self.assertEqual((opened["outcome"], opened["pr_closed_at"]), ("pr", None))
                self.assertEqual((ended["outcome"], ended["pr_closed_at"]), (state.lower(), "2026-12-22T09:00:00Z"))
                for key in ("repo", "issue", "round", "cost_usd", "minutes", "tests", "review", "pr"):
                    self.assertEqual(ended[key], opened[key], key)  # minutes too: the time it took, not the wait

    def test_post_pr_runs_once_while_a_merged_ones_checkout_is_kept(self):
        events = self.pr_events("MERGED {} 2026-12-22T09:00:00Z", ticks=3,
                                before=lambda tree: (tree / "mine.txt").write_text("a person's edit"))
        self.assertEqual([e["outcome"] for e in events], ["pr", "merged"])

    def test_post_pr_tells_of_a_merge_after_many_later_issues(self):
        def many_more(_tree):
            runner = loop.Loop(self.work, self.cfg)
            for number in range(100, 100 + loop.STATUS_KEEP + 5):
                runner.mark(number, state="blocked")
        opened, ended = self.pr_events("MERGED {} 2026-12-22T09:00:00Z", ticks=2, before=many_more)
        self.assertEqual((ended["issue"], ended["outcome"], ended["pr"]), (12, "merged", opened["pr"]))
        self.assertFalse((loop.Loop(self.work, self.cfg).worktrees() / "issue-12").exists())  # and its checkout is gone
        self.assertEqual((self.status()["issues"][0]["number"], self.status()["issues"][0]["state"]), (12, "merged"))

    def test_an_open_pull_request_doesnt_run_post_pr(self):
        self.assertEqual([e["outcome"] for e in self.pr_events("OPEN {} null")], ["pr"])

    def test_the_gateways_entries_dont_stop_the_loop_and_never_run_in_it(self):
        """SPEC-007 REQ-018: an entry with "for" is the gateway's, whatever its at, and the loop leaves it alone."""
        self.hook("pre:build")
        self.hook("pre:draft", for_="workflows")
        self.cfg["hooks"][-1]["for"] = self.cfg["hooks"][-1].pop("for_")
        self.assertEqual(self.go(), 0)
        self.assertEqual([e["at"] for e in self.events()], ["pre:build"])

    # -- another tracker and code host (SPEC-008 AC-004) ---------------------

    BOARD = """
import json, os
from adapters.repo import Tracker, CodeHost, item

STATE = os.environ["LOOP_TEST_STATE"]


def note(*args):
    with open(os.path.join(STATE, "board-calls.jsonl"), "a") as out:
        out.write(json.dumps(args) + chr(10))


def items():
    return {d["id"]: d for d in json.load(open(os.path.join(STATE, "board.json")))}


def as_item(d):
    return item(d["id"], d["title"], d["body"], d["tags"], d["who"], d["state"])


class Tracker(Tracker):
    has_fields = True

    def me(self): return "pat"
    def ready(self): return [as_item(d) for d in items().values() if self.cfg["ready_label"] in d["tags"]]
    def blocked(self): return [as_item(d) for d in items().values() if self.cfg["blocked_label"] in d["tags"]]
    def children(self, number): return [as_item(items()[c]) for c in items()[number].get("children", [])]
    def state(self, number): return items()[number]["state"]
    def mark(self, number, add=(), remove=()): note("mark", number, list(add), list(remove))
    def comment(self, number, text): note("comment", number, text)
    def fields(self, number): return {"Custom.AcceptanceNotes": "Opens on the board for " + str(number)}


class CodeHost(CodeHost):
    def open_pr(self, branch): return None
    def pr_state(self, link): return ("open", "abc", None)
    def protection(self, base): return (True, 1)

    def create_pr(self, base, branch, title, body, item):
        note("create_pr", base, branch, title, item["number"])
        return "https://boards.example.test/pr/7"
"""

    def test_another_tracker_and_code_host_drive_the_loop_with_no_gh_at_all(self):
        folder = Path(self.tmp.name) / "adapters"
        (folder / "repo").mkdir(parents=True)
        (folder / "repo" / "board.py").write_text(self.BOARD, encoding="utf-8")
        patch = mock.patch.object(loop.adapters, "FOLDER", folder)
        patch.start()
        self.addCleanup(patch.stop)
        card = {"body": "Do it", "tags": [], "who": [], "state": "open"}
        (self.state / "board.json").write_text(json.dumps([
            dict(card, id=30, title="The feature", tags=["loop-ready"], children=[31, 33, 32]),
            dict(card, id=31, title="First", state="closed"), dict(card, id=33, title="Second"),
            dict(card, id=32, title="Third")]))
        self.cfg.update(tracker="board", code_host="board", fields=["Custom.AcceptanceNotes"])
        self.assertEqual(self.go(), 0)
        said = [json.loads(line) for line in (self.state / "board-calls.jsonl").read_text().splitlines()]
        self.assertIn(["create_pr", "main", "loop/issue-33", "Second (#33)", 33], said)
        self.assertIn(["mark", 33, [], ["loop-ready"]], said)
        self.assertTrue(any(c[0] == "comment" and c[1] == 33 and "boards.example.test/pr/7" in c[2] for c in said))
        ticket = (self.work / ".loop" / "issue-33" / "ticket.md").read_text()
        self.assertIn("Opens on the board for 33", ticket)
        self.assertFalse((self.state / "gh-calls").exists())

    # -- fields (SPEC-008 REQ-007) ------------------------------------------

    def test_chosen_fields_join_the_ticket_under_the_trackers_heading_and_never_a_command_line(self):
        self.with_fields({"Custom.AcceptanceNotes": "Signs in with SSO\nand lands on the board",
                          "Custom.Secret": "not chosen", "Custom.Empty": " "})
        self.cfg["fields"] = ["Custom.AcceptanceNotes", "Custom.Empty", "Custom.Missing"]
        (self.state / "record-prompts").write_text("")
        self.assertEqual(self.go(), 0)
        ticket = (self.work / ".loop" / "issue-12" / "ticket.md").read_text()
        self.assertIn("## Fields from the tracker", ticket)
        self.assertIn("### Custom.AcceptanceNotes\n\nSigns in with SSO\nand lands on the board", ticket)
        self.assertNotIn("not chosen", ticket)
        self.assertNotIn("Custom.Empty", ticket)
        self.assertNotIn("Custom.Missing", ticket)
        self.assertIn("Signs in with SSO", self.prompts()[0])
        self.assertNotIn("Signs in with SSO", (self.state / "gh-calls").read_text())

    def test_a_state_folder_of_its_own_holds_the_log_status_lock_and_issue_folders(self):
        """SPEC-004 REQ-001: a loop given a state folder keeps everything there and writes no .loop/ in the repo."""
        elsewhere = Path(self.tmp.name) / "factory" / ".loop" / "projects" / "work"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(loop.Loop(self.work, self.cfg, state=elsewhere).run(once=True), 0)
        steps = [step_of(l) for l in (elsewhere / "loop.log").read_text().splitlines()]
        self.assertEqual(steps, ["DISCOVER", "SHAPE", "BUILD", "VALIDATE", "SCALE"])
        self.assertTrue((elsewhere / "status.json").is_file())
        self.assertTrue((elsewhere / "issue-12" / "plan.md").is_file())
        self.assertFalse((self.work / ".loop").exists())

    def test_pull_requests_and_comments_name_the_state_folder_it_used(self):
        """A loop whose state is in the factory says where, so a person finds the plan and review."""
        factory = Path(self.tmp.name) / "factory"
        elsewhere = factory / ".loop" / "projects" / "work"
        with mock.patch.object(loop, "ROOT", factory), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            loop.Loop(self.work, self.cfg, state=elsewhere).run(once=True)
        self.assertIn(".loop/projects/work/issue-12/ on the machine", (self.state / "gh-calls").read_text())
        (self.state / "issues.json").write_text(json.dumps([issue(13)]))
        (self.state / "verdict").write_text("FIX")
        with mock.patch.object(loop, "ROOT", factory), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            loop.Loop(self.work, self.cfg, state=elsewhere).run(once=True)
        self.assertIn(".loop/projects/work/issue-13/ on the machine", self.comments()[-1])

    def test_a_preamble_starts_every_prompt(self):
        """SPEC-004 REQ-002: shape, build and review each begin with it."""
        (self.state / "record-prompts").write_text("")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            loop.Loop(self.work, self.cfg, preamble="FACTORY RULES\n\n").run(once=True)
        seen = self.prompts()
        self.assertGreaterEqual(len(seen), 3)
        for prompt in seen:
            self.assertTrue(prompt.startswith("FACTORY RULES\n\n"), prompt[:80])

    def test_without_a_preamble_the_prompts_are_as_they_were(self):
        (self.state / "record-prompts").write_text("")
        self.go()
        self.assertTrue(self.prompts()[0].startswith("You are planning"))

    def test_a_requeued_issue_only_retries_with_feedback_from_this_run(self):
        (self.state / "record-prompts").write_text("")
        (self.state / "verdict").write_text("FIX")
        self.cfg.update(max_rounds=1, test_command="echo old output")
        self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "blocked")

        # The stand-in tracker still lists the issue as ready. Save what a person
        # can read just before the new run replaces the previous run's evidence.
        self.hook("pre:validate", """
from pathlib import Path
if event["round"] == 1:
    for name in ("review.md", "test-output.txt"):
        Path(os.environ["LOOP_TEST_STATE"], name).write_bytes(Path(event["folder"], name).read_bytes())
""")
        (self.state / "verdict").write_text("PASS")
        self.cfg.update(max_rounds=2, test_command="echo new output && " + exists_command("missing.txt"))
        self.go()
        self.assertIn("feature.txt is wrong.", (self.state / "review.md").read_text())
        self.assertIn("old output", (self.state / "test-output.txt").read_text())

        first, requeued, retry = [p for p in self.prompts() if p.startswith("Make the change")]
        for prompt in (first, requeued, retry):
            self.assertNotIn("feature.txt is wrong.", prompt)
            self.assertNotIn("old output", prompt)
        for prompt in (first, requeued):
            self.assertNotIn("An earlier round failed", prompt)
            self.assertNotIn("Looks right.", prompt)
            self.assertNotIn("new output", prompt)
        for part in ("An earlier round failed", "Looks right.", "new output"):
            self.assertIn(part, retry)

    def test_a_requeued_issue_isnt_told_what_a_hook_found_in_an_earlier_run(self):
        (self.state / "record-prompts").write_text("")
        self.hook("post:validate", "print('anyone can delete it')\nsys.exit(3)", on_fail="fix")
        self.cfg.update(max_rounds=1)
        self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "blocked")
        self.assertIn("anyone can delete it", (self.work / ".loop" / "issue-12" / "findings.txt").read_text())
        self.go()
        builds = [p for p in self.prompts() if p.startswith("Make the change")]
        self.assertEqual([("anyone can delete it" in p) for p in builds], [False, False])

    def test_the_next_label_comes_off_the_issue_it_picks(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12, labels=("loop-ready", "loop-next"))]))
        self.assertEqual(self.go(), 0)
        self.assertIn("issue edit 12 --remove-label loop-next", self.calls())

    def test_a_good_change_opens_a_pull_request_in_five_steps(self):
        self.assertEqual(self.go(), 0)
        steps = [step_of(l) for l in self.lines()]
        self.assertEqual(steps, ["DISCOVER", "SHAPE", "BUILD", "VALIDATE", "SCALE"])
        self.assertIn("#12", self.lines()[0])
        self.assertTrue(any(c.startswith("pr create --base main --head loop/issue-12") for c in self.calls()))
        self.assertIn("issue edit 12 --remove-label loop-ready", self.calls())
        self.assertFalse(any("loop-next" in c for c in self.calls()), self.calls())
        folder = self.work / ".loop" / "issue-12"
        for name in ("ticket.md", "plan.md", "test-output.txt", "diff.patch", "review.md"):
            self.assertTrue((folder / name).exists(), name)
        self.assertIn("feature.txt", (folder / "diff.patch").read_text())
        self.assertFalse((self.work / ".loop" / "lessons.md").exists())
        self.assertFalse((self.work / ".loop" / "lock").exists())
        remote = git(self.work, "ls-remote", "origin", "loop/issue-12").stdout
        tested = git(self.work, "rev-parse", "loop/issue-12").stdout.strip()
        self.assertEqual(remote.split(), [tested, "refs/heads/loop/issue-12"])

    def test_switched_issue_checkout_is_left_alone_even_after_an_interruption(self):
        runner = loop.Loop(self.work, self.cfg)
        tree, branch = runner.worktree(12)
        git(tree, "switch", "-qc", "my-followup")
        before = git(tree, "rev-parse", "HEAD").stdout
        (tree / "draft.txt").write_text("mine")
        runner.mark(12, state="working", step="BUILD", round=1)
        self.go()
        self.assertEqual((tree / "draft.txt").read_text(), "mine")
        for name in (branch, "my-followup"):
            self.assertEqual(git(self.work, "rev-parse", name).stdout, before)
        self.assertEqual(self.status()["issues"][0]["state"], "blocked")
        self.assertIn(branch, self.comments()[-1])
        self.assertFalse(git(self.work, "ls-remote", "origin", branch).stdout)

    def test_same_branch_name_in_another_clone_is_not_our_checkout(self):
        tree = Path(self.cfg["worktree_dir"]) / "issue-12"
        git(self.work, "clone", "-q", str(self.work), str(tree))
        git(tree, "switch", "-qc", "loop/issue-12")
        self.go()
        self.assertFalse((tree / "feature.txt").exists())
        self.assertEqual(self.status()["issues"][0]["state"], "blocked")
        self.assertFalse(any(c.startswith("pr create") for c in self.calls()))

    def test_a_commit_after_validation_blocks_the_push(self):
        self.hook("pre:scale", "subprocess.run(['git', 'commit', '-qm', 'newer', '--allow-empty'], "
                  "cwd=event['checkout'], check=True)")
        self.go()
        self.assertEqual(git(self.work, "log", "-1", "--format=%s", "loop/issue-12").stdout.strip(), "newer")
        self.assertFalse(git(self.work, "ls-remote", "origin", "loop/issue-12").stdout)
        self.assertFalse(any(c.startswith("pr create") for c in self.calls()))
        self.assertEqual(self.status()["issues"][0]["state"], "blocked")

    def test_the_push_names_the_validated_commit(self):
        self.hook("pre:validate", "with open(os.path.join(event['folder'], 'tested'), 'w') as f:\n"
                  "    subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=event['checkout'], stdout=f, check=True)")
        with mock.patch.object(loop.Loop, "git", autospec=True, side_effect=loop.Loop.git) as commands:
            self.go()
        tested = (self.work / ".loop" / "issue-12" / "tested").read_text().strip()
        self.assertEqual(git(self.work, "ls-remote", "origin", "loop/issue-12").stdout.split()[0], tested)
        push = next(c.args for c in commands.call_args_list if c.args[1] == "push")
        self.assertIn(tested + ":refs/heads/loop/issue-12", push)

    def test_status_says_what_waited_and_where_the_issue_ended(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12), issue(15, title="Next one")]))
        self.go()
        status = self.status()
        self.assertFalse(status["running"])
        self.assertEqual(status["queue"], [{"number": 15, "title": "Next one"}])
        row = status["issues"][0]
        self.assertEqual((row["number"], row["state"], row["step"], row["round"]), (12, "pr", "SCALE", 1))
        self.assertEqual((row["tests"], row["review"], row["pr"]), ("passed", "PASS", "https://example.test/pull/1"))
        self.assertFalse((self.work / ".loop" / "status.json.part").exists())

    def test_status_of_a_blocked_issue_keeps_its_last_round(self):
        (self.state / "verdict").write_text("FIX")
        self.go()
        status = self.status()
        row = status["issues"][0]
        self.assertEqual((row["state"], row["round"], row["review"]), ("blocked", 2, "FIX"))
        self.assertEqual(status["queue"], [])
        self.assertIn("still failing after 2 rounds", row["note"])

    def test_a_run_that_ended_part_way_counts_in_what_the_issue_took(self):
        """Its cost and time, for a hook. The budget and the status stay about the run that's on."""
        self.hook("post:issue")
        began = datetime.now() - timedelta(hours=3)
        for state, minutes in (("stopped", 4.0), ("interrupted", 4.0), ("working", None), ("blocked", 4.0)):
            with self.subTest(state=state):
                (self.state / "issues.json").write_text(json.dumps([issue(12)]))
                (self.work / ".loop").mkdir(exist_ok=True)
                (self.work / ".loop" / "status.json").write_text(json.dumps({"issues": [{
                    "number": 12, "title": "t", "step": "BUILD", "state": state, "round": 1, "cost_usd": 3.0, "minutes": minutes,
                    "started": began.isoformat(timespec="seconds"), "before": {"cost_usd": 2.0, "minutes": 6.0, "cost_estimated": True},
                    "updated": (began + timedelta(minutes=4)).isoformat(timespec="seconds")}]}))
                self.go()
                event = self.events("post:issue")[-1]
                self.assertEqual(event["cost_usd"], None if state == "blocked" else 5.0)
                self.assertIs(event["cost_estimated"], state != "blocked")  # an earlier run's estimate is still in it
                self.assertLess(abs(event["minutes"] - (0 if state == "blocked" else 10)), 1)
                self.assertIsNone(self.status()["issues"][0]["cost_usd"])

    def test_a_github_pull_request_for_an_external_item_doesnt_close_a_local_issue(self):
        load = loop.adapters.load

        def adapter(kind, name, run, cfg):
            # Use the fixture's issues as the board, keeping the real GitHub code host.
            return load(kind, "github" if kind == "tracker" else name, run, cfg)

        self.cfg.update(tracker="azure-devops", test_command="")
        with mock.patch.object(loop.adapters, "load", side_effect=adapter):
            self.assertEqual(self.go(), 0)
        text = (self.state / "gh-calls").read_text()
        self.assertIn("--title Add the thing (azure-devops item 12) --body azure-devops item 12.", text)
        self.assertNotIn("Closes #12", text)
        self.assertIn(loop.UNTESTED, text)
        self.assertIn(".loop/issue-12/", text)

    def test_a_pull_request_closes_the_issue_and_the_issue_hears_about_it(self):
        self.go()
        text = (self.state / "gh-calls").read_text()
        self.assertIn("--title Add the thing (#12) --body Closes #12.", text)
        self.assertNotIn("Refs #12", text)
        comments = self.comments()
        self.assertEqual(len(comments), 1)
        self.assertIn("The loop opened https://example.test/pull/1 after 1 round:", comments[0])
        self.assertIn("doesn't merge", comments[0])

    def test_a_blocked_issue_says_why_and_how_to_retry(self):
        (self.state / "verdict").write_text("FIX")
        self.go()
        comments = self.comments()
        self.assertEqual(len(comments), 1)
        self.assertIn("after 2 rounds: still failing after 2 rounds", comments[0])
        self.assertIn("take loop-blocked off and put loop-ready back", comments[0])
        calls = self.calls()
        self.assertLess(calls.index("issue edit 12 --add-label loop-blocked"),
                        next(i for i, c in enumerate(calls) if c.startswith("issue comment 12")))

    def test_an_open_pr_prevents_rebuilding_after_a_failed_label_change(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12), issue(13)]))
        with mock.patch.object(github.Tracker, "mark", side_effect=loop.adapters.AdapterError("label unavailable")):
            self.assertEqual(self.go(), 0)
        published = self.status()["issues"][0]
        self.assertEqual(published["state"], "pr")
        (self.state / "open-prs").write_text("loop/issue-12")
        self.assertEqual(self.go(), 0)
        rows = self.status()["issues"]
        self.assertEqual(rows[0]["number"], 13)
        self.assertEqual(rows[1], published)
        self.assertEqual(sum("loop/issue-12" in c for c in self.calls() if c.startswith("pr create")), 1)
        self.assertEqual(sum("#12 BUILD" in line for line in self.lines()), 1)

    def test_a_closed_pr_can_be_requeued(self):
        runner, tree, tip = self.opened()
        (self.state / "pr-state").write_text("CLOSED " + tip)
        self.check_tidy(runner, "CLEANUP")
        self.assertEqual(runner.discover()["number"], 12)

    def test_a_retained_remote_branch_blocks_a_fresh_retry_before_any_agent(self):
        runner, tree, tip = self.opened()
        (self.state / "pr-state").write_text("CLOSED " + tip)
        self.check_tidy(runner, "CLEANUP")
        self.assertFalse(tree.exists())
        branch = "loop/issue-12"
        origin = self.work.parent / "origin.git"
        with mock.patch.object(loop.Loop, "agent") as agent:
            self.go()
            self.assertIn("still points to the closed pull request", self.status()["issues"][0]["note"])
            self.assertEqual(git(origin, "rev-parse", branch).stdout.strip(), tip)
            git(self.work, "checkout", "-qb", "other", tip)
            git(self.work, "commit", "--allow-empty", "-qm", "new work")
            newer = git(self.work, "rev-parse", "HEAD").stdout.strip()
            git(self.work, "push", "origin", "HEAD:refs/heads/" + branch)
            git(self.work, "checkout", "-q", "main")
            self.go()
            self.assertIn("changed since", self.status()["issues"][0]["note"])
            self.assertEqual(git(origin, "rev-parse", branch).stdout.strip(), newer)
            agent.assert_not_called()
        git(origin, "branch", "-D", branch)
        self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "pr")

    def test_an_unreadable_remote_branch_stops_before_the_plan(self):
        runner = loop.Loop(self.work, self.cfg)
        git_call = runner.git

        def lookup(*args, **kwargs):
            return (128, "offline") if args[0] == "ls-remote" else git_call(*args, **kwargs)

        with mock.patch.object(runner, "git", side_effect=lookup), mock.patch.object(runner, "agent") as agent:
            with logged(self, runner, "DISCOVER", "BLOCKED"):
                runner.process(runner.discover())
            agent.assert_not_called()
        self.assertIn("could not verify origin/loop/issue-12", runner.row(12)["note"])

    def test_a_comment_that_fails_is_logged_and_the_pull_request_stands(self):
        (self.state / "comment-fails").write_text("")
        self.assertEqual(self.go(), 0)
        log = "\n".join(self.lines())
        self.assertIn("SCALE PR opened", log)
        self.assertIn("could not comment on the issue: HTTP 403", log)
        self.assertEqual(self.status()["issues"][0]["state"], "pr")

    def test_a_change_that_keeps_failing_is_blocked_with_the_label_taken_off_first(self):
        (self.state / "verdict").write_text("FIX")
        self.go()
        steps = [step_of(l) for l in self.lines()]
        self.assertEqual(steps.count("BUILD"), 2)
        self.assertEqual(steps[-1], "BLOCKED")
        calls = self.calls()
        remove = calls.index("issue edit 12 --remove-label loop-ready")
        add = calls.index("issue edit 12 --add-label loop-blocked")
        self.assertLess(remove, add)
        self.assertFalse(any(c.startswith("pr create") for c in calls))
        lesson = (self.work / ".loop" / "lessons.md").read_text()
        self.assertIn("**What went wrong:**", lesson)
        self.assertIn("feature.txt is wrong.", lesson)
        self.assertIn("**What should have happened:** unknown", lesson)

    def check_unconfirmed_block(self, advice):
        runner = loop.Loop(self.work, self.cfg)
        polls = [[github.as_item(issue(12))], AssertionError("polled again after failing to block")]
        with mock.patch.object(runner.tracker, "ready", side_effect=polls), \
                mock.patch.object(runner.tracker, "mark", side_effect=loop.adapters.AdapterError("labels unavailable")), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.run(), 1)
        self.assertFalse(self.status()["running"])
        row, = self.status()["issues"]
        self.assertEqual(row["state"], "blocked")
        comment, = self.comments()
        for text in (row["note"], comment, "\n".join(self.lines())):
            self.assertIn("could not confirm the label changes", text)
            self.assertIn(advice, text)
            self.assertIn("restart the loop", text)

    def test_an_unconfirmed_budget_block_stops_before_spending_again(self):
        (self.state / "record-prompts").touch()
        (self.state / "cost").write_text("1.20")
        self.cfg["max_issue_cost_usd"] = 1
        self.check_unconfirmed_block("raise max_issue_cost_usd")
        self.assertEqual(len(self.prompts()), 1)

    def test_an_unconfirmed_block_after_the_last_round_stops_polling(self):
        (self.state / "verdict").write_text("FIX")
        self.check_unconfirmed_block("fix the ticket")
        self.assertEqual(self.status()["issues"][0]["round"], self.cfg["max_rounds"])

    def test_an_unconfirmed_block_after_an_agent_failure_names_the_log(self):
        (self.state / "fail-plan").touch()
        self.check_unconfirmed_block("its log is .loop/loop.log")

    def test_a_failed_final_issue_check_keeps_the_tested_change_local(self):
        (self.state / "issue-view-fails").touch()
        self.assertEqual(self.go(), 0)
        row = self.status()["issues"][0]
        self.assertEqual((row["state"], row["step"], row["tests"], row["review"]), ("blocked", "SCALE", "passed", "PASS"))
        self.assertIn("final check could not confirm the issue was open", row["note"])
        log = "\n".join(self.lines())
        self.assertIn("HTTP 503", log)
        self.assertIn("BLOCKED " + row["note"], log)
        self.assertEqual(git(self.work, "show", "loop/issue-12:feature.txt").stdout, "done")
        tree = Path(self.cfg["worktree_dir"]) / "issue-12"
        self.assertEqual((tree / "feature.txt").read_text(), "done")
        self.assertEqual(git(self.work, "ls-remote", "origin", "loop/issue-12").stdout, "")
        self.assertFalse(any(c.startswith("pr create") for c in self.calls()))
        comment = self.comments()[0]
        self.assertIn("restore tracker access and confirm the issue is still open", comment)
        self.assertIn("take loop-blocked off and put loop-ready back", comment)

    def test_a_brief_failure_of_the_final_check_doesnt_lose_the_work(self):
        errors = [loop.adapters.AdapterError("HTTP 503"), loop.adapters.AdapterError("HTTP 503"), "open"]
        with mock.patch.object(github.Tracker, "state", side_effect=errors) as state:
            self.go()
        self.assertEqual(state.call_count, 3)
        self.assertEqual(self.status()["issues"][0]["state"], "pr")

    def test_a_failed_final_check_stops_polling_if_the_tracker_cant_block_the_issue(self):
        (self.state / "issue-view-fails").touch()
        (self.state / "comment-fails").touch()
        runner = loop.Loop(self.work, self.cfg)
        # The tracker can still list the issue as ready. Fail fast if the loop polls it again.
        polls = [[github.as_item(issue(12))], AssertionError("polled again after failing to block")]
        with mock.patch.object(runner.tracker, "ready", side_effect=polls), \
                mock.patch.object(runner.tracker, "mark", side_effect=loop.adapters.AdapterError("labels unavailable")), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.run(), 1)
        row = self.status()["issues"][0]
        self.assertEqual((row["state"], row["step"]), ("blocked", "SCALE"))
        self.assertFalse(self.status()["running"])
        self.assertEqual([step_of(line) for line in self.lines()].count("BUILD"), 1)
        for text in ("final check", "could not confirm the label changes", "restore tracker access",
                     "loop-blocked", "loop-ready", "restart the loop"):
            self.assertIn(text, row["note"])
            self.assertIn(text, "\n".join(self.lines()))
        self.assertFalse((runner.dir / "STOP").exists())
        self.assertEqual(git(self.work, "ls-remote", "origin", "loop/issue-12").stdout, "")
        self.assertFalse(any(c.startswith("pr create") for c in self.calls()))

        (self.state / "issue-view-fails").unlink()
        (self.state / "comment-fails").unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.run(once=True), 0)
        self.assertEqual(self.status()["issues"][0]["state"], "pr")

    def test_a_failed_final_check_reports_how_to_restart_when_only_comments_work(self):
        (self.state / "issue-view-fails").touch()
        with mock.patch.object(github.Tracker, "mark", side_effect=loop.adapters.AdapterError("labels unavailable")):
            self.assertEqual(self.go(), 1)
        comment, = self.comments()
        advice = ("The tracker could not confirm the label changes, so polling stopped. To retry, "
                  "restore tracker access and confirm the issue is still open, check that loop-blocked is off "
                  "and loop-ready is on, then restart the loop")
        self.assertIn(advice, comment)
        self.assertIn(advice, self.status()["issues"][0]["note"])
        self.assertIn(advice, "\n".join(self.lines()))
        self.assertEqual(comment.count("restore tracker access"), 1)
        self.assertNotIn("take loop-blocked off and put loop-ready back", comment)

    def test_an_unrecognized_issue_state_blocks_publication(self):
        (self.state / "issue-state").write_text("UNKNOWN")
        self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "blocked")
        self.assertEqual(git(self.work, "ls-remote", "origin", "loop/issue-12").stdout, "")
        self.assertFalse(any(c.startswith("pr create") for c in self.calls()))

    def test_a_change_for_an_issue_closed_meanwhile_opens_no_pull_request(self):
        (self.state / "issue-state").write_text("CLOSED")
        self.go()
        self.assertEqual(step_of(self.lines()[-1]), "SCALE")
        self.assertIn("skipped: issue is closed", self.lines()[-1])
        self.assertEqual(self.status()["issues"][0]["state"], "skipped")
        calls = self.calls()
        self.assertFalse(any(c.startswith("pr create") for c in calls))
        self.assertNotIn("issue edit 12 --remove-label loop-ready", calls)
        self.assertFalse(any(c.startswith("issue comment") for c in calls))
        remote = git(self.work, "ls-remote", "origin", "loop/issue-12").stdout
        self.assertEqual(remote, "")

    def test_failing_tests_block_even_when_the_reviewer_says_pass(self):
        self.cfg["test_command"] = exists_command("never-exists.txt")
        self.go()
        self.assertEqual(step_of(self.lines()[-1]), "BLOCKED")
        self.assertIn("tests failed", "\n".join(self.lines()))

    def test_a_reviewer_exiting_nonzero_after_pass_blocks_without_another_build(self):
        (self.state / "fail-review").touch()
        (self.state / "reviewer-stages").touch()
        self.hook("post:validate")
        self.hook("post:issue")
        self.assertEqual(self.go(), 0)
        row = self.status()["issues"][0]
        self.assertEqual((row["state"], row["round"], row["tests"], row["review"]), ("blocked", 1, "passed", None))
        self.assertEqual([step_of(line) for line in self.lines()].count("BUILD"), 1)
        self.assertEqual(self.events("post:validate"), [])
        self.assertEqual([(e["outcome"], e["review"]) for e in self.events("post:issue")], [("blocked", None)])
        self.assertIn("issue edit 12 --add-label loop-blocked", self.calls())
        self.assertIn("issue edit 12 --remove-label loop-ready", self.calls())
        self.assertFalse(any(c.startswith("pr create") for c in self.calls()))
        self.assertEqual(git(self.work, "ls-remote", "origin", "loop/issue-12").stdout, "")
        self.assertFalse((Path(self.cfg["worktree_dir"]) / "issue-12" / "sneaky.txt").exists())
        folder = self.work / ".loop" / "issue-12"
        self.assertIn("VERDICT: PASS", (folder / "review-error.txt").read_text())
        self.assertIn("reviewer unavailable", (folder / "reader_agent.stderr.txt").read_text())
        self.assertFalse((folder / "review.md").exists())
        self.assertIn("fix what stopped it on the machine", self.comments()[-1])
        lesson = (folder.parent / "lessons.md").read_text()
        for text in (row["note"], self.comments()[-1], "\n".join(self.lines()), lesson):
            self.assertIn("reviewer failed (agent exit 3)", text)
            self.assertNotIn("reviewer unavailable", text)

    def test_a_failed_review_replaces_a_previous_fix_and_a_requeue_clears_the_error(self):
        (self.state / "verdict").write_text("FIX")
        self.hook("post:validate", "open(os.path.join(os.environ['LOOP_TEST_STATE'], 'fail-review'), 'w').close()")
        self.go()
        folder = self.work / ".loop" / "issue-12"
        self.assertFalse((folder / "review.md").exists())
        self.assertIsNone(self.status()["issues"][0]["review"])
        lesson = (folder.parent / "lessons.md").read_text()
        self.assertEqual(lesson.count("## "), 1)
        self.assertIn("round 1: feature.txt is wrong.", lesson)
        self.assertIn("round 2: reviewer failed", lesson)
        (self.state / "fail-review").unlink()
        (self.state / "verdict").write_text("PASS")
        self.cfg["hooks"] = []
        self.go()
        self.assertIn("VERDICT: PASS", (folder / "review.md").read_text())
        self.assertFalse((folder / "review-error.txt").exists())

    def test_a_stop_during_a_failed_review_leaves_the_issue_ready(self):
        (self.state / "fail-review").touch()
        self.stop_during("review")
        row = self.status()["issues"][0]
        self.assertEqual((row["state"], row["review"]), ("stopped", None))
        self.assertFalse(any(c.startswith(("issue edit", "issue comment", "pr create")) for c in self.calls()))

    def test_a_reviewer_timeout_blocks_even_when_tests_are_skipped(self):
        agent = loop.Loop.agent

        def timeout(runner, which, prompt, cwd):
            if prompt.startswith("You are the reviewer"):
                return 124, "timed out after 60s"
            return agent(runner, which, prompt, cwd)

        self.cfg["test_command"] = ""
        with mock.patch.object(loop.Loop, "agent", timeout):
            self.assertEqual(self.go(), 0)
        row = self.status()["issues"][0]
        self.assertEqual((row["state"], row["round"], row["tests"], row["review"]), ("blocked", 1, "skipped", None))
        self.assertIn("timed out after 60s", (self.work / ".loop/issue-12/review-error.txt").read_text())

    def building(self, files):
        """The loop's agent, with a builder that writes these files. record-prompts has what each agent was given."""
        (self.state / "record-prompts").touch()
        agent = loop.Loop.agent

        def build(runner, which, prompt, cwd):
            if which == "agent":
                for name, body in files.items():
                    (Path(cwd) / name).write_bytes(body)
            return agent(runner, which, prompt, cwd)
        return mock.patch.object(loop.Loop, "agent", build)

    def test_the_reviewer_reads_the_whole_of_a_long_change(self):
        lines = "".join("line {}\n".format(n) for n in range(7000))
        with self.building({"a-first.txt": b"THE FIRST FILE\n", "b-long.txt": lines.encode(), "c-last.txt": b"THE LAST FILE\n"}):
            self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "pr")
        diff = (self.work / ".loop/issue-12/diff.patch").read_text()
        self.assertGreater(len(diff), 60_000)  # where the start used to be dropped, without a word to the reviewer
        self.assertIn("THE FIRST FILE", diff)
        self.assertIn(diff, self.prompts()[-1])

    def test_a_change_too_long_to_review_is_blocked_before_the_reviewer(self):
        with self.building({"long.txt": b"a line of text\n" * 8000}):
            self.go()
        row, = self.status()["issues"]
        self.assertEqual((row["state"], row["round"]), ("blocked", 1))
        self.assertIn("over the 100,000 a review can hold", row["note"])
        self.assertIn("split the issue", self.comments()[-1])
        self.assertFalse(any("You are the reviewer" in p for p in self.prompts()))
        self.assertFalse(any(c.startswith("pr create") for c in self.calls()))

    def test_a_change_git_cannot_show_is_blocked_and_its_error_stays_in_the_log(self):
        sh = loop.Loop.sh

        def fail(runner, cmd, **options):
            if cmd[:2] == ["git", "diff"] and options.get("apart"):
                return 128, "", "fatal: bad object in /home/someone/private"
            return sh(runner, cmd, **options)

        with mock.patch.object(loop.Loop, "sh", fail), self.building({}):
            self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "blocked")
        self.assertIn("could not read the change to review", self.comments()[-1])
        self.assertNotIn("/home/someone", self.comments()[-1])
        self.assertIn("/home/someone", "\n".join(self.lines()))
        self.assertFalse(any("You are the reviewer" in p for p in self.prompts()))

    def test_a_file_that_isnt_utf8_is_still_reviewed(self):
        with self.building({"latin.txt": "caf\xe9 au lait\n".encode("latin-1")}):
            self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "pr")
        self.assertIn("au lait", self.prompts()[-1])

    def test_a_machines_own_diff_settings_dont_change_what_the_reviewer_reads(self):
        git(self.work, "config", "color.ui", "always")
        git(self.work, "config", "diff.external", "echo replaced")
        with self.building({"plain.txt": b"the new text\n"}):
            self.go()
        self.assertIn("\n+the new text\n", self.prompts()[-1])

    def test_a_hung_test_is_a_failed_round_and_the_next_build_sees_what_it_printed(self):
        script = self.state / "slow.py"
        script.write_text("import time\nprint('stuck in test_login', flush=True)\ntime.sleep(60)\n")
        self.cfg.update(test_command='"{}" "{}"'.format(sys.executable, script), test_timeout=3)
        (self.state / "verdict").write_text("FIX")
        with self.building({}):
            self.go()
        self.assertEqual(self.status()["issues"][0]["round"], 2)
        output = (self.work / ".loop/issue-12/test-output.txt").read_text()
        self.assertIn("stuck in test_login", output)
        self.assertIn("timed out after 3s", output)
        builds = [p for p in self.prompts() if "An earlier round failed" in p]
        self.assertIn("stuck in test_login", builds[0])

    def test_a_file_the_reviewer_stages_isnt_in_the_next_rounds_commit(self):
        (self.state / "reviewer-stages").write_text("")
        (self.state / "verdict").write_text("FIX")
        self.cfg["max_rounds"] = 2
        self.go()
        self.assertIn("reviewer edited files; discarded", "\n".join(self.lines()))
        tree = Path(self.cfg["worktree_dir"]) / "issue-12"
        self.assertNotIn("sneaky.txt", git(tree, "ls-files").stdout)
        self.assertFalse((tree / "sneaky.txt").exists())

    def test_a_reviewer_that_edits_files_has_them_thrown_away(self):
        (self.state / "reviewer-edits").write_text("")
        self.go()
        self.assertIn("reviewer edited files; discarded", "\n".join(self.lines()))
        tree = Path(self.cfg["worktree_dir"]) / "issue-12"
        self.assertFalse((tree / "sneaky.txt").exists())
        self.assertNotIn("sneaky.txt", (self.work / ".loop" / "issue-12" / "diff.patch").read_text())

    def test_an_agents_reply_is_its_stdout_and_its_stderr_is_kept_beside_it(self):
        # codex exec prints its reply on stdout and its session on stderr: the reply alone is what the next agent
        # reads, and the verdict comes from it, not from a VERDICT line in the session.
        (self.state / "stderr-transcript").write_text("")
        self.assertEqual(self.go(), 0)
        folder = self.work / ".loop" / "issue-12"
        review = (folder / "review.md").read_text()
        self.assertNotIn("session transcript", review)
        self.assertNotIn("session transcript", (folder / "plan.md").read_text())
        self.assertEqual(self.status()["issues"][0]["state"], "pr")
        self.assertIn("session transcript", (folder / "reader_agent.stderr.txt").read_text())
        self.assertIn("session transcript", (folder / "agent.stderr.txt").read_text())

    def base_moves(self, name, text="x"):
        """Someone else merges a file. This clone doesn't have it yet."""
        other = self.work.parent / "other"
        if not other.exists():
            git(self.work.parent, "clone", "-q", str(self.work.parent / "origin.git"), str(other))
            git(other, "config", "user.name", "other")
            git(other, "config", "user.email", "other@example.invalid")
        (other / name).parent.mkdir(parents=True, exist_ok=True)
        (other / name).write_text(text)
        git(other, "add", "-A")
        git(other, "commit", "-qm", name)
        git(other, "push", "-q", "origin", "HEAD:main")

    def agents(self, plan=lambda tree: None, build=lambda tree: None, verdict="PASS"):
        """Stand in for the agents. Returns the folders the planner and the builder were given, and how many reviews ran."""
        given = {"plan": [], "build": [], "review": 0}

        def agent(runner, which, prompt, cwd):
            step = "plan" if "You are planning" in prompt else "review" if "You are the reviewer" in prompt else "build"
            if step == "review":
                given["review"] += 1
                return 0, "Read it.\nVERDICT: " + verdict
            given[step].append(Path(cwd))
            (plan if step == "plan" else build)(Path(cwd))
            return 0, "Plan: add feature.txt." if step == "plan" else "The plan says to restart, so I stopped."
        patch = mock.patch.object(loop.Loop, "agent", agent)
        patch.start()
        self.addCleanup(patch.stop)
        return given

    def test_the_plan_is_made_in_the_checkout_from_the_newest_base(self):
        """This clone can be behind, and a project's is inside the factory, whose rules stop an agent started there."""
        self.base_moves("merged.txt")
        seen = []
        given = self.agents(plan=lambda tree: seen.append((tree / "merged.txt").exists()),
                            build=lambda tree: (tree / "feature.txt").write_text("done"))
        self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "pr")
        self.assertFalse((self.work / "merged.txt").exists())
        self.assertEqual((seen, given["plan"]), ([True], given["build"]))
        self.assertNotIn(self.work, given["plan"])

    def built_while_the_base_moves(self, *files, build=None):
        """One issue, with files merged by someone else while its builder works. Returns what its branch then holds."""
        def work(tree):
            (tree / "feature.txt").write_text("done")
            if build:
                build(tree)
            for name in files:
                self.base_moves(name)
        self.agents(build=work)
        self.go()
        return git(self.work, "ls-tree", "-r", "--name-only", "loop/issue-12").stdout.split()

    def test_a_workflow_file_merged_during_a_build_is_taken_in_before_the_tests(self):
        """GitHub refuses an App's push of a branch whose workflow files the base has moved past."""
        self.cfg["test_command"] = "test -f .github/workflows/ci.yml"
        self.assertIn("feature.txt", self.built_while_the_base_moves(".github/workflows/ci.yml"))
        self.assertEqual(self.status()["issues"][0]["state"], "pr")
        tip = git(self.work, "rev-parse", "loop/issue-12").stdout.strip()
        self.assertEqual(git(self.work, "ls-remote", "origin", "loop/issue-12").stdout.split()[0], tip)
        diff = (self.work / ".loop" / "issue-12" / "diff.patch").read_text()
        self.assertIn("feature.txt", diff)
        self.assertIn("took in origin/main: a workflow file changed there", "\n".join(self.lines()))
        self.assertNotIn("ci.yml", diff)  # the reviewer still judges this issue's change alone

    def test_finished_work_whose_push_was_refused_gets_through_on_its_next_run(self):
        tree, _ = loop.Loop(self.work, self.cfg).worktree(12)
        (tree / "feature.txt").write_text("done")
        git(tree, "add", "-A")
        git(tree, "commit", "-qm", "loop: issue 12 round 1")
        self.base_moves(".github/workflows/ci.yml")
        self.agents()  # with nothing left to change
        self.go()
        row = self.status()["issues"][0]
        self.assertEqual((row["state"], row["round"]), ("pr", 1))
        self.assertIn(".github/workflows/ci.yml", git(self.work, "ls-tree", "-r", "--name-only", "loop/issue-12").stdout)

    def test_any_other_merge_during_a_build_is_left_to_the_pull_request(self):
        self.assertNotIn("merged.txt", self.built_while_the_base_moves("merged.txt"))
        self.assertEqual(self.status()["issues"][0]["state"], "pr")

    def test_a_workflow_file_that_conflicts_leaves_the_branch_as_the_builder_left_it(self):
        def build(tree):
            (tree / ".github" / "workflows").mkdir(parents=True)
            (tree / ".github" / "workflows" / "ci.yml").write_text("mine")
        self.built_while_the_base_moves(".github/workflows/ci.yml", build=build)
        self.assertEqual(git(self.work, "show", "loop/issue-12:.github/workflows/ci.yml").stdout, "mine")
        tree = Path(self.cfg["worktree_dir"]) / "issue-12"
        self.assertEqual(git(tree, "status", "--porcelain").stdout, "")

    def test_an_old_checkout_moves_to_the_newest_base_only_with_no_commits_of_its_own(self):
        runner = loop.Loop(self.work, self.cfg)
        tree, _ = runner.worktree(12)
        self.base_moves("one.txt")
        self.assertEqual(runner.worktree(12)[0], tree)
        self.assertTrue((tree / "one.txt").exists())
        git(self.work, "worktree", "remove", "--force", str(tree))  # its branch is still here
        self.base_moves("two.txt")
        runner.worktree(12)
        self.assertTrue((tree / "two.txt").exists())
        git(tree, "commit", "-q", "--allow-empty", "-m", "a round's work")
        tip = git(tree, "rev-parse", "HEAD").stdout
        self.base_moves("three.txt")
        runner.worktree(12)
        self.assertEqual(git(tree, "rev-parse", "HEAD").stdout, tip)

    def test_what_the_planner_writes_goes_and_what_a_cut_short_build_left_stays(self):
        self.agents(plan=lambda tree: (tree / "sneaky.txt").write_text("x"),
                    build=lambda tree: (tree / "feature.txt").write_text("done"))
        tree, _ = loop.Loop(self.work, self.cfg).worktree(12)
        self.go()
        self.assertEqual(git(tree, "diff", "--name-only", "origin/main...HEAD").stdout.split(), ["feature.txt"])
        (self.state / "issues.json").write_text(json.dumps([issue(13)]))
        tree, _ = loop.Loop(self.work, self.cfg).worktree(13)
        (tree / "half.txt").write_text("half")
        self.go()
        self.assertIn("half.txt", git(tree, "diff", "--name-only", "origin/main...HEAD").stdout.split())

    def test_two_rounds_in_a_row_with_nothing_changed_end_the_issue(self):
        self.cfg["max_rounds"] = 5
        given = self.agents(verdict="FIX")
        self.go()
        row = self.status()["issues"][0]
        self.assertEqual((row["state"], row["round"], len(given["build"])), ("blocked", 2, 2))
        self.assertIn("changed nothing, two rounds in a row", row["note"])
        self.assertIn(".loop/issue-12/build.md", row["note"])
        said = (self.work / ".loop" / "issue-12" / "build.md").read_text(encoding="utf-8")
        self.assertEqual(said, "The plan says to restart, so I stopped.")
        self.assertNotIn("so I stopped", "".join(self.comments()))  # on this machine only

    def test_one_round_with_nothing_changed_goes_on(self):
        rounds = []

        def build(tree):
            rounds.append(tree)
            if len(rounds) == 2:
                (tree / "feature.txt").write_text("done")
        self.cfg["max_rounds"] = 4
        self.agents(build=build)
        self.go()  # round 1's tests fail, with nothing built
        self.assertEqual((self.status()["issues"][0]["state"], len(rounds)), ("pr", 2))

    def test_a_change_already_there_gets_one_more_review_and_then_stops(self):
        """The change can be right and the review wrong. After two rounds of the same, a person has to look."""
        self.cfg["max_rounds"] = 5
        given = self.agents(build=lambda tree: (tree / "feature.txt").write_text("done"), verdict="FIX")
        self.go()
        row = self.status()["issues"][0]
        self.assertEqual((row["state"], row["round"], len(given["build"]), given["review"]), ("blocked", 3, 3, 2))
        self.assertIn("changed nothing, two rounds in a row", row["note"])

    def test_rounds_with_nothing_changed_that_arent_in_a_row_all_run(self):
        rounds = []

        def build(tree):
            rounds.append(tree)
            if len(rounds) % 2:
                (tree / "feature.txt").write_text(str(len(rounds)))
        self.cfg["max_rounds"] = 5
        self.agents(build=build, verdict="FIX")
        self.go()
        self.assertEqual(len(rounds), 5)
        self.assertIn("still failing after 5 rounds", self.status()["issues"][0]["note"])

    def test_a_transcript_without_a_plan_blocks_before_build(self):
        (self.state / "blank-plan").touch()
        (self.state / "record-prompts").touch()
        self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "blocked")
        self.assertEqual(len(self.prompts()), 1)
        folder = self.work / ".loop" / "issue-12"
        self.assertFalse((folder / "plan.md").exists())
        self.assertIn("session transcript", (folder / "reader_agent.stderr.txt").read_text())

    def test_a_pass_on_stderr_cannot_approve_a_blank_review(self):
        (self.state / "blank-review").touch()
        self.go()
        row = self.status()["issues"][0]
        self.assertEqual(row["round"], self.cfg["max_rounds"])
        self.assertEqual((row["tests"], row["review"], row["state"]), ("passed", "FIX", "blocked"))
        self.assertFalse(any(c.startswith("pr create") for c in self.calls()))
        folder = self.work / ".loop" / "issue-12"
        self.assertEqual((folder / "review.md").read_text().strip(), "")
        self.assertIn("VERDICT: PASS", (folder / "reader_agent.stderr.txt").read_text())

    def test_checkouts_live_outside_the_clone(self):
        self.go()
        self.assertTrue((Path(self.cfg["worktree_dir"]) / "issue-12" / "feature.txt").exists())
        self.assertFalse((self.work / ".loop" / "worktrees").exists())
        default = loop.Loop(self.work, dict(loop.DEFAULTS)).worktrees()
        self.assertEqual(default, Path.home() / ".sanvio-loop" / "work")

    def test_a_dry_run_looks_beside_a_running_loop_and_never_passes_for_one(self):
        running, one, two = [], loop.Loop(self.work, self.cfg), loop.Loop(self.work, self.cfg)
        listed = one.tracker.ready
        one.tracker.ready = lambda: running.append(loop.running(self.work / ".loop")) or listed()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(one.run(dry_run=True), 0)
            self.assertEqual(running, [False])
            self.assertTrue(two.take_lock())
            try:
                self.assertEqual(one.run(dry_run=True), 0)
                self.assertTrue(loop.running(self.work / ".loop"))
            finally:
                two.release_lock()  # here, not in a cleanup: Windows won't delete an open file in tearDown
        self.assertEqual(running, [False, True])

    def test_the_status_says_when_the_queue_was_read_and_which_epic_a_step_is_of(self):
        (self.state / "issues.json").write_text(json.dumps([issue(12)]))
        (self.state / "sub-12.json").write_text(json.dumps([self.sub(20, "open")]))
        self.go()
        found = json.loads((self.work / ".loop" / "status.json").read_text())
        self.assertEqual([(r["number"], r["epic"]) for r in found["issues"]], [(20, 12)])
        self.assertRegex(found["queued"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$")

    def test_a_dry_run_changes_nothing_through_a_tracker_that_changes_items_as_it_lists_them(self):
        """Azure Boards' blocks an item that hides text while listing, and carries on when it can't."""
        runner, changed = loop.Loop(self.work, self.cfg), []
        listed = runner.tracker.ready

        def ready():
            for change in (lambda: runner.tracker.mark(12, add=["loop-blocked"]), lambda: runner.tracker.comment(12, "why")):
                with contextlib.suppress(loop.adapters.AdapterError):
                    change()
            return listed()
        was = lambda *args, **kwargs: changed.append(args)  # noqa: E731
        runner.tracker.ready, runner.tracker.mark, runner.tracker.comment = ready, was, was
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.run(dry_run=True), 0)
        self.assertIn("would pick", self.lines()[-1])
        self.assertEqual((changed, runner.tracker.mark), ([], was))

    def test_a_stop_asked_for_while_the_loops_hooks_run_still_counts(self):
        self.hook("pre:loop", "open({!r}, 'w').close()".format(str(self.work / ".loop" / "STOP")))
        self.assertEqual(self.go(), 0)
        self.assertIn("STOPPED stop file found", self.lines()[-1])
        self.assertFalse(any("DISCOVER" in line for line in self.lines()))
        self.assertFalse((self.work / ".loop" / "STOP").exists())

    def dirty_checkout(self):
        self.go()
        runner = loop.Loop(self.work, self.cfg)
        tree, _ = runner.worktree(12)
        committed = git(tree, "rev-parse", "HEAD").stdout
        (tree / "feature.txt").write_text("half written")
        (tree / "stray.txt").write_text("left over")
        return runner, tree, committed

    def test_an_interrupted_issues_checkout_goes_back_to_its_last_commit(self):
        # A run that died mid-build left half-finished edits: nobody saw them finish, so none of them stay.
        runner, tree, committed = self.dirty_checkout()
        runner.mark(12, state="working", step="BUILD", round=1)
        with logged(self, runner, "ERROR", "ERROR"):
            runner.recover()
        self.assertEqual(git(tree, "status", "--porcelain").stdout, "")
        self.assertEqual(git(tree, "rev-parse", "HEAD").stdout, committed)
        self.assertIn("ERROR #12 discarded the edits nobody committed in issue-12's checkout",
                      (self.work / ".loop" / "loop.log").read_text())

    def test_a_dry_run_leaves_recovery_for_the_next_real_run(self):
        runner, tree, _ = self.dirty_checkout()
        runner.mark(12, state="working", step="BUILD", round=1)
        before = self.status()
        child, stop = runner.dir / "child", runner.dir / "STOP"
        child.write_text('{"pid": 999999, "started": 0}')
        stop.touch()
        (self.state / "issues.json").write_text(json.dumps([issue(12), issue(13)]))
        self.assertEqual(self.go(dry_run=True, only=13), 0)
        self.assertIn("#13 DISCOVER would pick", self.lines()[-1])
        self.assertEqual(self.status(), before)
        self.assertTrue(child.exists() and stop.exists())
        self.assertEqual((tree / "feature.txt").read_text(), "half written")
        self.assertEqual((tree / "stray.txt").read_text(), "left over")

        self.assertEqual(self.go(only=13), 0)
        self.assertFalse(child.exists() or stop.exists())
        self.assertEqual(git(tree, "status", "--porcelain").stdout, "")
        self.assertEqual(loop.Loop(self.work, self.cfg).row(12)["state"], "interrupted")

    def test_a_checkout_an_issue_that_ended_cleanly_left_keeps_a_persons_edits(self):
        runner, tree, _ = self.dirty_checkout()
        runner.recover()
        self.assertIn("stray.txt", git(tree, "status", "--porcelain").stdout)
        self.assertEqual((tree / "feature.txt").read_text(), "half written")

    # -- stop: the loop ends at its next step, and the next run goes on from what was committed --

    def stop_during(self, during):
        """One run of issue 12 with a stop asked for while a step is under way: plan, build, tests, review, or
        a hook before shape or scale. The step itself finishes, as `stop` promises. Returns the steps the log has."""
        stop, cfg = self.work / ".loop" / "STOP", dict(self.cfg)
        script = Path(self.tmp.name) / "stops.py"
        text = "import pathlib\npathlib.Path({!r}).write_text('')\n".format(str(stop))
        command = '"{}" "{}"'.format(sys.executable, script)
        if during == "tests":
            text += "pathlib.Path('leftover.txt').write_text('x')\n"  # as a test run may leave in the checkout
            cfg["test_command"] = command
        elif during.startswith("pre:"):
            cfg["hooks"] = [{"at": during, "run": command}]
        script.write_text(text, encoding="utf-8")
        runner = loop.Loop(self.work, cfg)
        original = runner.agent

        def agent(which, prompt, cwd):
            said = original(which, prompt, cwd)
            now = ("build" if which == "agent" else "plan" if "You are planning" in prompt else "review")
            if now == during:
                stop.write_text("")
            return said

        runner.agent = agent
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.run(once=True), 0)
        self.assertFalse(stop.exists())
        return [step_of(l) for l in self.lines()]

    def test_a_stop_ends_the_loop_at_the_next_step_and_opens_no_pull_request(self):
        reached = {"pre:shape": ([], "SHAPE"), "plan": (["SHAPE"], "SHAPE"), "build": (["SHAPE", "BUILD"], "BUILD"),
                   "tests": (["SHAPE", "BUILD", "CLEANUP"], "VALIDATE"),
                   "review": (["SHAPE", "BUILD", "VALIDATE"], "VALIDATE"),
                   "pre:scale": (["SHAPE", "BUILD", "VALIDATE"], "SCALE")}
        for during, (steps, last) in reached.items():
            with self.subTest(during=during):
                self.tearDown()
                self.setUp()
                self.assertEqual(self.stop_during(during), ["DISCOVER"] + steps + ["STOPPED", "STOPPED"])
                calls = "\n".join(self.calls())
                self.assertNotIn("pr create", calls)
                self.assertNotIn("issue edit", calls)  # it keeps its label, so the next run takes it again
                self.assertNotIn("issue comment", calls)
                self.assertEqual(git(self.work, "ls-remote", "origin", "loop/issue-12").stdout, "")
                row = self.status()["issues"][0]
                self.assertEqual((row["state"], row["step"]), ("stopped", last))
        self.tearDown()
        self.setUp()

    def test_a_stop_before_the_review_starts_no_reviewer(self):
        (self.state / "record-prompts").write_text("")
        self.stop_during("tests")
        self.assertFalse(any("You are the reviewer" in p for p in self.prompts()))

    def test_the_run_after_a_stop_keeps_what_was_committed_and_opens_the_pull_request(self):
        for during in ("build", "tests", "review", "pre:scale"):
            with self.subTest(during=during):
                self.tearDown()
                self.setUp()
                self.stop_during(during)
                kept = git(self.work, "rev-parse", "loop/issue-12").stdout.strip()
                self.assertNotEqual(kept, git(self.work, "rev-parse", "main").stdout.strip())
                self.assertEqual(self.go(), 0)
                git(self.work, "merge-base", "--is-ancestor", kept, "loop/issue-12")  # raises if it was dropped
                self.assertTrue(any(c.startswith("pr create") for c in self.calls()))
                self.assertEqual(self.status()["issues"][0]["state"], "pr")
                files = git(self.work, "ls-tree", "-r", "--name-only", "loop/issue-12").stdout.split()
                self.assertEqual(files, ["README.md", "feature.txt"])  # and nothing the stopped test run left
        self.tearDown()
        self.setUp()

    def test_an_issue_over_its_cost_budget_is_blocked_before_the_next_agent(self):
        (self.state / "cost").write_text("0.60")
        self.cfg["max_issue_cost_usd"] = 1
        self.go()
        steps = [step_of(l) for l in self.lines()]
        self.assertEqual(steps, ["DISCOVER", "SHAPE", "BUILD", "BLOCKED"])
        self.assertIn("spent $1.20 this run, over max_issue_cost_usd $1.00", self.lines()[-1])
        calls = self.calls()
        self.assertFalse(any(c.startswith("pr create") for c in calls))
        self.assertLess(calls.index("issue edit 12 --remove-label loop-ready"),
                        calls.index("issue edit 12 --add-label loop-blocked"))
        row = self.status()["issues"][0]
        self.assertEqual((row["state"], row["cost_usd"]), ("blocked", 1.2))
        self.assertFalse((self.work / ".loop" / "issue-12" / "review.md").exists())
        comment = self.comments()[-1]
        self.assertIn("To try again, raise max_issue_cost_usd in loop.json, or split the issue so one run "
                      "spends less, then take loop-blocked off and put loop-ready back.", comment)
        self.assertNotIn("Done means", comment)

    def run_over_budget(self, code):
        (self.state / "cost").write_text("0.60")
        script = self.state / "report.py"
        script.write_text("from pathlib import Path\nimport subprocess\n" + code)
        self.cfg.update(max_issue_cost_usd=1, test_command='"{}" "{}"'.format(sys.executable, script))
        self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "blocked")
        return Path(self.cfg["worktree_dir"]) / "issue-12"

    def test_a_budget_block_never_sends_test_output_to_the_next_build(self):
        tree = self.run_over_budget("Path('README.md').write_text('changed')\n"
                                    "Path('staged.txt').touch()\n"
                                    "subprocess.run(['git', 'add', 'staged.txt'], check=True)\n"
                                    "Path('report.txt').touch()\n")
        self.assertIn("spent $1.20", self.status()["issues"][0]["note"])
        self.assertTrue(any("the tests edited files" in line for line in self.lines()))
        self.assertFalse(git(tree, "status", "--porcelain").stdout.strip())
        self.cfg.update(max_issue_cost_usd=5, test_command=exists_command("feature.txt"))
        self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "pr")
        origin = self.work.parent / "origin.git"
        branch = "loop/issue-12"
        self.assertEqual(git(origin, "ls-tree", "--name-only", branch).stdout.splitlines(),
                         ["README.md", "feature.txt"])
        self.assertEqual(git(origin, "show", branch + ":README.md").stdout, "hi")

    def test_a_budget_block_leaves_a_changed_revision_for_inspection(self):
        tree = self.run_over_budget("subprocess.run(['git', 'commit', '--allow-empty', '-m', 'newer'], check=True)\n"
                                    "Path('report.txt').touch()\n")
        self.assertIn("checkout changed", self.status()["issues"][0]["note"])
        self.assertEqual(git(tree, "log", "-1", "--format=%s").stdout.strip(), "newer")
        self.assertTrue((tree / "report.txt").exists())

    def test_an_agent_that_fails_blocks_with_the_machine_to_fix_not_the_ticket(self):
        (self.state / "fail-plan").write_text("")
        self.go()
        self.assertIn("fix what stopped it on the machine that ran it", self.comments()[-1])

    # -- tidy: a merged or closed pull request's checkout goes --

    @mock.patch.dict("os.environ", SANVIO_LOG_LEVEL="info")
    def opened(self):
        """Run issue 12 to its pull request. Returns (the Loop, its checkout, the branch's tip)."""
        self.assertEqual(self.go(), 0)
        runner = loop.Loop(self.work, self.cfg)
        tree = runner.worktrees() / "issue-12"
        return runner, tree, git(self.work, "rev-parse", "loop/issue-12").stdout.strip()

    def branches(self):
        return git(self.work, "branch", "--list", "loop/issue-12").stdout.strip()

    def check_tidy(self, runner, *events):
        with logged(self, runner, *events):
            runner.tidy()

    def test_a_merged_or_closed_pull_requests_checkout_and_branch_are_removed(self):
        for state in ("MERGED", "CLOSED"):
            with self.subTest(state=state):
                self.tearDown()
                self.setUp()
                runner, tree, tip = self.opened()
                (self.state / "pr-state").write_text("{} {}".format(state, tip))
                self.check_tidy(runner, "CLEANUP")
                self.assertFalse(tree.exists())
                self.assertEqual(self.branches(), "")
                self.assertEqual(self.status()["issues"][0]["state"], state.lower())
                self.assertIn("#12 CLEANUP pull request {}, removed its checkout and loop/issue-12".format(
                    state.lower()), self.lines()[-1])
        self.tearDown()
        self.setUp()

    def test_a_checkout_that_vanished_with_its_container_is_made_again(self):
        """A `docker run --rm` takes the checkout with it and leaves git's record of it in the shared clone."""
        runner, tree, _ = self.opened()
        os.replace(tree, tree.with_name("gone"))
        path, branch = runner.worktree(12)
        self.assertEqual((path, branch), (tree, "loop/issue-12"))
        self.assertTrue((tree / "feature.txt").exists())

    def test_a_vanished_checkouts_branch_goes_once_its_pull_request_merges(self):
        runner, tree, tip = self.opened()
        os.replace(tree, tree.with_name("gone"))
        (self.state / "pr-state").write_text("MERGED " + tip)
        self.check_tidy(runner, "CLEANUP")
        self.assertEqual(self.branches(), "")

    def test_an_unpushed_commit_stays_even_when_its_checkout_is_gone(self):
        runner, tree, tip = self.opened()
        (tree / "more.txt").write_text("new work")
        git(tree, "add", "more.txt")
        git(tree, "commit", "-qm", "after the pull request")
        newer = git(tree, "rev-parse", "HEAD").stdout.strip()
        git(self.work, "worktree", "remove", str(tree))
        (self.state / "pr-state").write_text("MERGED " + tip)
        self.check_tidy(runner, "KEPT")
        self.assertEqual(git(self.work, "rev-parse", "loop/issue-12").stdout.strip(), newer)
        self.assertIn("KEPT loop/issue-12 has commits its pull request doesn't", self.lines()[-1])

    def test_a_pull_request_someone_added_to_elsewhere_is_still_tidied(self):
        """Its last commit was never in this clone, so whether the branch holds more can't be told until it's fetched."""
        runner, tree, tip = self.opened()
        other = Path(self.tmp.name) / "other"
        origin = git(self.work, "remote", "get-url", "origin").stdout.strip()
        git(self.work, "clone", "-q", "--branch", "loop/issue-12", origin, str(other))
        (other / "fix.txt").write_text("a person's fix")
        git(other, "add", "-A")
        git(other, "commit", "-qm", "a person's fix")
        git(other, "push", "-q", "origin", "loop/issue-12")
        head = git(other, "rev-parse", "HEAD").stdout.strip()
        with self.assertRaises(subprocess.CalledProcessError):
            git(self.work, "cat-file", "-e", head)
        (self.state / "pr-state").write_text("MERGED " + head)
        self.check_tidy(runner, "CLEANUP")
        self.assertFalse(tree.exists())
        self.assertEqual(self.branches(), "")

    def test_a_pull_request_whose_last_commit_cant_be_had_is_asked_for_once(self):
        runner, tree, _ = self.opened()
        (self.state / "pr-state").write_text("MERGED " + "f" * 40)
        with mock.patch.object(runner, "git", wraps=runner.git) as ran:
            self.check_tidy(runner, "KEPT")
            self.check_tidy(runner)
        self.assertEqual(len([c for c in ran.call_args_list if c[0][0] == "fetch"]), 1)
        self.assertIn("KEPT couldn't get its pull request's last commit, so loop/issue-12 may hold work it doesn't", self.lines()[-1])
        self.assertTrue(tree.exists())

    def test_a_missing_checkout_is_no_reason_to_guess_ancestry(self):
        runner, tree, tip = self.opened()
        git(self.work, "worktree", "remove", str(tree))
        (self.state / "pr-state").write_text("CLOSED " + "f" * 40)
        self.check_tidy(runner, "KEPT")
        self.assertEqual(self.branches(), "loop/issue-12")
        self.assertIn("KEPT", self.lines()[-1])

    def test_a_branch_in_another_checkout_is_kept_until_removable(self):
        runner, tree, tip = self.opened()
        other = tree.with_name("other")
        git(self.work, "worktree", "move", str(tree), str(other))
        (self.state / "pr-state").write_text("MERGED " + tip)
        self.check_tidy(runner, "KEPT")
        self.assertEqual(self.status()["issues"][0]["state"], "pr")
        self.assertTrue(other.exists())
        self.assertIn("KEPT", self.lines()[-1])
        git(self.work, "worktree", "remove", str(other))
        self.assertEqual(self.branches(), "loop/issue-12")
        self.check_tidy(runner, "CLEANUP")
        self.assertEqual(self.branches(), "")
        self.assertEqual(self.status()["issues"][0]["state"], "merged")

    def test_an_open_pull_requests_checkout_stays(self):
        runner, tree, tip = self.opened()
        (self.state / "pr-state").write_text("OPEN {}".format(tip))
        self.check_tidy(runner)
        self.assertTrue(tree.exists())
        self.assertEqual(self.status()["issues"][0]["state"], "pr")

    def test_a_checkout_with_changes_nobody_committed_stays_and_says_why(self):
        runner, tree, tip = self.opened()
        (tree / "notes.txt").write_text("a person's notes")
        (self.state / "pr-state").write_text("MERGED {}".format(tip))
        self.check_tidy(runner, "KEPT")
        self.check_tidy(runner)
        self.assertTrue((tree / "notes.txt").exists())
        kept = [l for l in self.lines() if step_of(l) == "KEPT"]
        self.assertEqual(len(kept), 1)
        self.assertIn("#12 KEPT its checkout has changes nobody committed", kept[0])

    def test_a_branch_with_commits_its_pull_request_doesnt_have_stays(self):
        runner, tree, tip = self.opened()
        (tree / "more.txt").write_text("more")
        git(tree, "add", "-A")
        git(tree, "commit", "-q", "-m", "after the pull request")
        (self.state / "pr-state").write_text("MERGED {}".format(tip))
        self.check_tidy(runner, "KEPT")
        self.assertTrue(tree.exists())
        self.assertIn("#12 KEPT loop/issue-12 has commits its pull request doesn't", self.lines()[-1])

    def test_a_sign_in_that_cant_be_read_is_said_once_and_asked_for_again(self):
        """A GitHub App has no user to read, so on a machine signed in as one this fails on every poll."""
        runner = loop.Loop(self.work, self.cfg)
        failed = loop.adapters.AdapterError("read who is signed in", "github", "HTTP 403")
        with mock.patch.object(runner.tracker, "me", side_effect=[failed, failed, "someone"]) as me, \
                logged(self, runner, "ERROR"):
            self.assertEqual([runner.whoami() or "", runner.whoami() or "", runner.whoami(), runner.whoami()],
                             ["", "", "someone", "someone"])
        self.assertEqual(me.call_count, 3)

    def test_a_run_tidies_before_it_takes_an_issue(self):
        with mock.patch.object(loop.Loop, "tidy") as tidy:
            self.go()
        self.assertGreaterEqual(tidy.call_count, 1)

    def test_with_no_budget_the_cost_is_recorded_and_nothing_stops(self):
        (self.state / "cost").write_text("0.60")
        self.assertEqual(self.go(), 0)
        row = self.status()["issues"][0]
        self.assertEqual((row["state"], row["cost_usd"]), ("pr", 1.8))
        self.assertEqual((self.work / ".loop" / "issue-12" / "plan.md").read_text(), "Plan: add feature.txt.")

    def test_a_budget_says_once_when_an_agent_reports_no_cost(self):
        self.cfg["max_issue_cost_usd"] = 1
        self.assertEqual(self.go(), 0)
        budget = [l for l in self.lines() if step_of(l) == "BUDGET"]
        self.assertEqual(len(budget), 1)
        self.assertIn("reported no cost, so max_issue_cost_usd can't see its spend", budget[0])
        self.assertEqual(self.status()["issues"][0]["state"], "pr")  # said, and the issue goes on

    def price(self, estimate):
        """Set loop.json's cost to an adapter with this estimate(record). test_adapters.py loads one from its file."""
        load = loop.adapters.load
        patch = mock.patch.object(loop.adapters, "load", lambda kind, *rest: mock.Mock(estimate=estimate, checked="2026-12-25")
                                  if kind == "cost" else load(kind, *rest))
        patch.start()
        self.addCleanup(patch.stop)
        self.cfg.update(cost="table", max_issue_cost_usd=1)

    def test_a_budget_counts_an_estimate_where_no_cost_was_reported(self):
        self.price(lambda record: 0.6 if record["issue"] == 12 else None)
        self.go()
        self.assertEqual([step_of(l) for l in self.lines()], ["DISCOVER", "SHAPE", "BUILD", "BLOCKED"])
        self.assertIn("spent about $1.20 this run, over max_issue_cost_usd $1.00 (estimated, at prices checked "
                      "2026-12-25)", self.lines()[-1])
        row = self.status()["issues"][0]
        self.assertEqual((row["cost_usd"], row["cost_estimated"]), (1.2, True))
        self.assertIn("raise max_issue_cost_usd", self.comments()[-1])

    def test_a_budget_takes_what_was_reported_over_an_estimate(self):
        (self.state / "cost").write_text("0.10")
        self.price(lambda record: 5)
        self.go()
        row = self.status()["issues"][0]
        self.assertEqual((row["state"], row["cost_usd"], row["cost_estimated"]), ("pr", 0.3, False))

    def test_a_budget_goes_on_when_an_estimate_isnt_a_price(self):
        def broken(record):
            raise ValueError("x")

        for value in (None, -1, "free", float("nan"), float("inf"), 10 ** 400, True, broken):
            with self.subTest(value=value):
                self.price(broken if value is broken else lambda record, value=value: value)
                runner = loop.Loop(self.work, self.cfg)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(runner.estimate(12, [{}]), (None, False))

    def test_a_budget_counts_the_part_of_a_session_it_can_price(self):
        self.price(lambda record: {"big": 50}.get(record["model"]))
        runner = loop.Loop(self.work, self.cfg)
        with contextlib.redirect_stdout(io.StringIO()):
            runner.charge(12, "agent", [{"model": "big"}, {"model": "new"}], None)
        self.assertIn("spent about $50.00", runner.over_budget(12))
        self.assertIn("only part of it can be estimated, so max_issue_cost_usd can't see all its spend", self.lines()[-1])

    def test_a_cost_said_before_the_time_ran_out_counts(self):
        self.cfg["max_issue_cost_usd"] = 1
        runner = loop.Loop(self.work, self.cfg)
        runner.current = 12
        (runner.dir / "issue-12").mkdir(parents=True)

        def late(*args, **kwargs):
            runner.cut_short = (json.dumps({"type": "result", "result": "ok", "total_cost_usd": 3}), "")
            return 124, "timed out after 1s", ""

        with mock.patch.object(runner, "sh", late), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.agent("agent", "x", self.work), (124, "timed out after 1s"))
        self.assertIn("spent $3.00", runner.over_budget(12))

    def test_an_unknown_cost_stops_the_issue_only_when_asked(self):
        self.cfg.update(max_issue_cost_usd=1, stop_on_unknown_cost=True)
        self.go()
        self.assertEqual([step_of(l) for l in self.lines()], ["DISCOVER", "BUDGET", "SHAPE", "BLOCKED"])
        self.assertIn("what reader_agent cost can't be known, and stop_on_unknown_cost is on", self.lines()[-1])
        self.assertIn("set stop_on_unknown_cost to false", self.comments()[-1])
        self.assertNotIn("raise max_issue_cost_usd", self.comments()[-1])

    def test_an_unknown_cost_with_no_budget_stops_nothing(self):
        self.cfg["stop_on_unknown_cost"] = True
        self.go()
        self.assertEqual(self.status()["issues"][0]["state"], "pr")

    def test_a_cost_setting_with_no_extension_stops_the_loop_and_says_what_to_do(self):
        self.cfg["cost"] = "nobodys-prices"  # a name no extension supplies, so it holds with any of them on
        self.assertEqual(self.go(), 1)
        self.assertIn("scripts/adapters/cost/nobodys_prices.py: add the extension that supplies it, or take it out", self.lines()[-1])

    def test_agent_output_that_isnt_ascii_is_kept_whole(self):
        # As gh prints it: UTF-8, not escaped.
        title = "Caf\u00e9 \u2019quotes\u2019 \U0001F680"
        (self.state / "issues.json").write_text(json.dumps([issue(12, title=title)], ensure_ascii=False),
                                                encoding="utf-8")
        self.assertEqual(self.go(), 0)
        ticket = (self.work / ".loop" / "issue-12" / "ticket.md").read_text(encoding="utf-8")
        self.assertIn("Caf\u00e9 \u2019quotes\u2019 \U0001F680", ticket)
        self.assertIn("Caf\u00e9", (self.work / ".loop" / "loop.log").read_text(encoding="utf-8"))


    def test_an_empty_test_command_skips_the_tests_and_says_the_change_is_untested(self):
        self.cfg["test_command"] = ""
        self.assertEqual(self.go(), 0)
        validate = next(l for l in self.lines() if step_of(l) == "VALIDATE")
        self.assertIn("tests skipped review PASS", validate)
        row = self.status()["issues"][0]
        self.assertEqual((row["state"], row["tests"]), ("pr", "skipped"))
        text = (self.state / "gh-calls").read_text()
        self.assertIn("Untested: test_command is empty", text)
        self.assertIn("only the review passed", self.comments()[0])
        self.assertIn("No tests ran", (self.work / ".loop" / "issue-12" / "test-output.txt").read_text())

    def test_with_the_tests_skipped_a_fix_from_the_reviewer_still_blocks(self):
        self.cfg["test_command"] = "   "
        (self.state / "verdict").write_text("FIX")
        self.go()
        self.assertEqual(step_of(self.lines()[-1]), "BLOCKED")
        self.assertFalse(any(c.startswith("pr create") for c in self.calls()))


FAMILY = """import os, signal, subprocess, sys, time
grandchild = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
with open(sys.argv[1], "w") as handle:
    handle.write(str(grandchild.pid))
if len(sys.argv) > 2:
    sys.stdin.buffer.read(1)  # signal only once the loop is communicating with this child
    os.kill(os.getppid(), signal.SIGTERM)
time.sleep(60)
"""


class TestChildren(unittest.TestCase):
    """An agent or a test command, and what it starts, never outlives the loop that started it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.family = self.root / "family.py"
        self.family.write_text(FAMILY)
        self.pids = self.root / "grandchild.pid"
        self.runner = loop.Loop(self.root, dict(loop.DEFAULTS))
        self.addCleanup(self.tmp.cleanup)

    def grandchild(self):
        for _ in range(100):
            if self.pids.exists() and self.pids.read_text().strip():
                return int(self.pids.read_text())
            time.sleep(0.05)
        self.fail("the child never started its own child")

    def gone(self, pid):
        for _ in range(100):
            if not loop.pid_alive(pid):
                return True
            time.sleep(0.05)
        return False

    def log(self):
        path = self.root / ".loop" / "loop.log"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def test_a_timeout_ends_the_command_and_everything_it_started(self):
        code, out = self.runner.sh([sys.executable, str(self.family), str(self.pids)], timeout=3)
        self.assertEqual(code, 124, out)
        self.assertTrue(self.gone(self.grandchild()), "the grandchild outlived the timeout")

    @unittest.skipIf(loop.on_windows(), "process groups are POSIX")
    def test_each_command_runs_in_a_process_group_of_its_own(self):
        code, out = self.runner.sh([sys.executable, "-c", "import os; print(os.getpgrp(), os.getpid())"])
        group, pid = out.split()
        self.assertEqual(group, pid)
        self.assertNotEqual(int(group), os.getpgrp())

    def test_a_running_agent_is_recorded_until_it_ends(self):
        code, out = self.runner.sh([sys.executable, "-c", "print(open('.loop/child', encoding='utf-8').read())"],
                                   which="agent")
        self.assertEqual(code, 0, out)
        left = json.loads(out)
        self.assertEqual((left["which"], left["name"]), ("agent", loop.program_name([sys.executable])))
        self.assertIsInstance(left["pid"], int)
        self.assertFalse((self.root / ".loop" / "child").exists())

    def left_running(self, started=None):
        """A command started as sh() starts one, and recorded as a killed run leaves it. started, when given, is
        the time recorded, in place of now."""
        proc = subprocess.Popen([sys.executable, str(self.family), str(self.pids)], **loop.own_group())
        self.addCleanup(proc.wait, timeout=10)  # cleanups run last in, first out
        self.addCleanup(lambda: proc.poll() is None and loop.end_group(proc.pid))
        grandchild = self.grandchild()
        (self.root / ".loop" / "child").write_text(json.dumps(
            {"pid": proc.pid, "which": "agent", "issue": 4, "cwd": "/trees/issue-4", "name": "python",
             "started": time.time() if started is None else started}))
        return proc, grandchild

    def test_recovery_leaves_the_new_loop_hook_alone(self):
        @contextlib.contextmanager
        def during(point):
            # Let the hook write its record immediately, without depending on which thread runs first.
            record = self.runner.dir / "child-{}-0".format(point)
            record.write_text("{}")
            yield
            self.assertTrue(record.exists(), "Recovery removed the current hook's process record")
            record.unlink()

        with mock.patch.object(self.runner, "during", side_effect=during) as hooks, \
                mock.patch.object(self.runner, "find", return_value=None):
            with logged(self, self.runner, "IDLE"):
                self.assertEqual(self.runner.run(once=True), 0)
        hooks.assert_called_once_with("loop")

    def test_recover_ends_an_agent_a_killed_run_left_running(self):
        proc, grandchild = self.left_running()
        with logged(self, self.runner, "ERROR"):
            self.runner.recover()
        proc.wait(timeout=10)
        self.assertTrue(self.gone(grandchild), "the agent's own child was left running")
        self.assertFalse((self.root / ".loop" / "child").exists())
        self.assertIn("ERROR #4 a run that ended without finishing left agent running in /trees/issue-4 "
                      "(pid {}); stopped it".format(proc.pid), self.log())

    def test_recover_leaves_a_pid_alone_that_started_after_the_record(self):
        # The pid went to another process after the run died: it started later than the record says.
        proc, grandchild = self.left_running(started=time.time() - 3600)
        with logged(self, self.runner, "pid"):  # a bare WARN puts its first word in the step slot
            self.runner.recover()
        self.assertIsNone(proc.poll(), "a process that started after the record was ended")
        self.assertIn("WARN #4 pid {} isn't the agent a run that ended without finishing left, so it was left "
                      "alone".format(proc.pid), self.log())
        self.assertFalse((self.root / ".loop" / "child").exists())

    def test_recover_with_nothing_recorded_or_a_record_it_cant_read_does_nothing(self):
        self.runner.recover()
        (self.root / ".loop" / "child").write_text("{not json")
        self.runner.recover()
        self.assertFalse((self.root / ".loop" / "child").exists())
        self.assertNotIn("left", self.log())

    @unittest.skipIf(loop.on_windows(), "SIGTERM is POSIX")
    def test_a_terminated_loop_ends_its_agent_first(self):
        before = signal.getsignal(signal.SIGTERM)
        with mock.patch.object(loop, "finish", wraps=loop.finish) as finish, loop.stop_on_signals():
            with self.assertRaises(SystemExit) as stopped:
                self.runner.sh([sys.executable, str(self.family), str(self.pids), "signal"],
                               stdin="x" * 1_000_000, which="agent")  # more than a pipe holds
        proc = finish.call_args.args[0]
        self.assertEqual(stopped.exception.code, 128 + signal.SIGTERM)
        self.assertIsNotNone(proc.returncode)
        for pipe in (proc.stdin, proc.stdout, proc.stderr):
            self.assertTrue(pipe.closed, pipe)
        self.assertTrue(self.gone(self.grandchild()), "the agent's child outlived the loop")
        self.assertFalse((self.root / ".loop" / "child").exists())
        self.assertIs(signal.getsignal(signal.SIGTERM), before)

    def test_a_loop_stopped_by_ctrl_c_says_so_and_lets_go_of_its_lock(self):
        with mock.patch.object(loop.Loop, "loop_until_done", side_effect=KeyboardInterrupt):
            with logged(self, self.runner, "STOPPED"), self.assertRaises(KeyboardInterrupt):
                self.runner.run()
        self.assertIn("STOPPED by Ctrl-C, part way through; the next run takes it again", self.log())
        self.assertFalse((self.root / ".loop" / "lock").exists())

    def test_a_loop_stopped_by_a_signal_says_which(self):
        with mock.patch.object(loop.Loop, "loop_until_done", side_effect=SystemExit(128 + 15)):
            with logged(self, self.runner, "STOPPED"), self.assertRaises(SystemExit):
                self.runner.run()
        self.assertIn("STOPPED by signal 15, part way through; the next run takes it again", self.log())

class TestPlatform(unittest.TestCase):
    """The parts that differ on Windows, tested on every platform with the platform answered for them."""

    def test_on_windows_a_command_keeps_its_backslashes_and_loses_its_quotes(self):
        with mock.patch.object(loop, "on_windows", return_value=True):
            self.assertEqual(loop.split_command('"C:\\Program Files\\Claude\\claude.exe" -p --model x'),
                             ["C:\\Program Files\\Claude\\claude.exe", "-p", "--model", "x"])
            self.assertEqual(loop.split_command("C:\\tools\\agent.exe -p"), ["C:\\tools\\agent.exe", "-p"])
            self.assertEqual(loop.split_command("{python} scripts/x.py a"), [sys.executable, str(loop.ROOT / "scripts/x.py"), "a"])

    def test_on_posix_a_command_splits_as_a_shell_would(self):
        with mock.patch.object(loop, "on_windows", return_value=False):
            self.assertEqual(loop.split_command("{python} scripts/x.py a"), [sys.executable, str(loop.ROOT / "scripts/x.py"), "a"])
            self.assertEqual(loop.split_command("claude -p --allowedTools 'Bash(git diff:*)'"),
                             ["claude", "-p", "--allowedTools", "Bash(git diff:*)"])

    def test_claude_is_asked_for_json_whatever_its_extension(self):
        self.assertEqual(loop.with_json(["claude.exe", "-p"])[-2:], ["--output-format", "json"])
        self.assertEqual(loop.with_json(["C:\\bin\\Claude.EXE", "-p"])[-2:], ["--output-format", "json"])

    def test_on_windows_pid_alive_asks_kernel32_and_never_calls_os_kill(self):
        class Kernel32:
            def __init__(self, handle, code, error=0):
                self.handle, self.code, self.error, self.closed = handle, code, error, False

            def OpenProcess(self, access, inherit, pid):
                return self.handle

            def GetExitCodeProcess(self, handle, ref):
                ref._obj.value = self.code

            def GetLastError(self):
                return self.error

            def CloseHandle(self, handle):
                self.closed = True

        def no_kill(*args):
            raise AssertionError("os.kill ends the process on Windows")

        with mock.patch.object(processes, "on_windows", return_value=True), mock.patch.object(processes.os, "kill", no_kill):
            running = Kernel32(handle=7, code=259)
            with mock.patch.object(processes, "kernel32", return_value=running):
                self.assertTrue(processes.pid_alive(42))
            self.assertTrue(running.closed)
            exited = Kernel32(handle=7, code=0)
            with mock.patch.object(processes, "kernel32", return_value=exited):
                self.assertFalse(processes.pid_alive(42))
            self.assertTrue(exited.closed)
            with mock.patch.object(processes, "kernel32", return_value=Kernel32(handle=0, code=0, error=87)):
                self.assertFalse(processes.pid_alive(42))
            with mock.patch.object(processes, "kernel32", return_value=Kernel32(handle=0, code=0, error=5)):
                self.assertTrue(processes.pid_alive(42))

    def test_on_posix_pid_alive_asks_os_kill(self):
        with mock.patch.object(processes, "on_windows", return_value=False):
            # os.kill is answered for it: on Windows a real os.kill(pid, 0) is a Ctrl-C to the whole console,
            # which ends the PowerShell the tests run in.
            with mock.patch.object(processes.os, "kill", return_value=None):
                self.assertTrue(processes.pid_alive(42))
            with mock.patch.object(processes.os, "kill", side_effect=ProcessLookupError):
                self.assertFalse(processes.pid_alive(42))
            with mock.patch.object(processes.os, "kill", side_effect=PermissionError):
                self.assertTrue(processes.pid_alive(42))

    def test_a_status_file_held_open_by_a_reader_is_written_once_it_lets_go(self):
        with tempfile.TemporaryDirectory() as tmp:
            runner = loop.Loop(tmp, dict(loop.DEFAULTS))
            real = os.replace
            tries = []

            def busy_once(src, dst):
                tries.append(dst)
                if len(tries) == 1:
                    raise PermissionError("in use")
                return real(src, dst)

            with mock.patch.object(loop.os, "replace", busy_once), mock.patch.object(loop.time, "sleep"):
                runner.save_status(queue=[])
            self.assertEqual(len(tries), 2)
            self.assertEqual(json.loads(Path(tmp, ".loop", "status.json").read_text())["queue"], [])

if __name__ == "__main__":
    unittest.main()
