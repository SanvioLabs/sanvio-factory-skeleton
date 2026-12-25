"""Log levels: which lines are written, where the level comes from, and what a line never holds."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import quiet_git  # noqa: E402,F401 (git does no upkeep behind a test that removes its repo)
import logs  # noqa: E402
import loop  # noqa: E402


class Choosing(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop(logs.VARIABLE, None)

    def test_the_flag_then_the_environment_then_loop_json_then_info(self):
        self.assertEqual(logs.chosen({}), ("info", None))
        cfg = {"log_level": "error"}
        self.assertEqual(logs.chosen(cfg), ("error", None))
        os.environ[logs.VARIABLE] = "warn"
        self.assertEqual(logs.chosen(cfg), ("warn", None))
        self.assertEqual(logs.chosen(cfg, "debug"), ("debug", None))
        os.environ[logs.VARIABLE] = ""
        self.assertEqual(logs.chosen(cfg), ("error", None))

    def test_other_tools_names_and_capitals(self):
        self.assertEqual([logs.named(n) for n in ("WARNING", " Debug ", "ERROR", "err")], ["warn", "debug", "error", "error"])

    def test_anything_else_is_named_and_falls_back_to_info(self):
        for bad in ("loud", "", 10, True, ["debug"]):
            with self.subTest(bad):
                level, why = logs.chosen({"log_level": bad})
                self.assertEqual(level, "info")
                self.assertIn("log_level in loop.json", why)

    def test_the_loops_default_is_a_level(self):
        self.assertEqual(logs.chosen(loop.DEFAULTS), ("info", None))


class Lines(unittest.TestCase):
    def test_a_line_is_time_level_issue_step_detail(self):
        self.assertRegex(logs.line("info", "BUILD", "round 1", 12), r"^\d{4}-\d\d-\d\dT[\d:]{8} INFO #12 BUILD round 1$")
        self.assertRegex(logs.line("warn", "BLOCKED", "why"), r" WARN - BLOCKED why$")
        self.assertRegex(logs.line("error", "ERROR", "why", 3), r" ERROR #3 why$")

    def test_a_detail_with_newlines_stays_one_line(self):
        self.assertTrue(logs.line("info", "BUILD", "a\nb\r\nc").endswith("BUILD a b c"))


class InTheLoop(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop(logs.VARIABLE, None)

    def said(self, level, work):
        """What work(loop) logs at a level: (the file, what was printed)."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            work(loop.Loop(self.root, dict(loop.DEFAULTS, log_level=level)))
        path = self.root / ".loop" / "loop.log"
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        path.unlink(missing_ok=True)
        return text, out.getvalue()

    def test_only_the_level_chosen_and_above_is_written(self):
        def each(one):
            one.debug("a detail")
            one.log("BUILD", "round 1")
            one.log("BLOCKED", "stuck", 4)
            one.log("ERROR", "broken")
        for level, count in (("debug", 4), ("info", 3), ("warn", 2), ("error", 1)):
            with self.subTest(level):
                text, printed = self.said(level, each)
                self.assertEqual(len(text.splitlines()), count)
                self.assertEqual(text, printed)

    def test_debug_times_commands_and_leaves_out_their_arguments(self):
        text, _ = self.said("debug", lambda one: one.sh(
            [sys.executable, "-c", "print('its output'); raise SystemExit(3)", "s3cret-token"], stdin="the prompt"))
        self.assertRegex(text, r" DEBUG - ran python\S*: exit 3 in \d+\.\d+s\n")
        for private in ("s3cret-token", "its output", "the prompt"):
            self.assertNotIn(private, text)

    def test_what_a_command_is_called(self):
        for cmd, want in ((["git", "worktree", "add", "-q", "/home/me/x"], "git worktree add"),
                          (["gh", "issue", "comment", "12", "--body", "hello there"], "gh issue comment"),
                          (["gh", "api", "repos/{owner}/{repo}/issues"], "gh api"),
                          (["az", "boards", "work-item", "show", "--id", "4"], "az boards work-item"),
                          (["claude", "-p", "--model", "x"], "claude")):
            with self.subTest(cmd):
                self.assertEqual(loop.command_name(cmd), want)
        self.assertEqual(loop.command_name("echo s3cret", shell=True), "a shell command")

    def test_a_level_that_is_not_one_stops_the_run(self):
        codes = []
        text, _ = self.said("loud", lambda one: codes.append(one.run(once=True)))
        self.assertEqual(codes, [1])
        self.assertIn("ERROR - log_level in loop.json is 'loud'", text)

    def test_a_dry_run_says_its_answer_at_any_level(self):
        def dry(one):
            with mock.patch.object(one, "discover", return_value={"number": 5, "title": "Add it"}):
                one.run(dry_run=True)
        self.assertIn('INFO #5 DISCOVER would pick "Add it"', self.said("error", dry)[0])

    def test_the_flag_reaches_the_loop(self):
        (self.root / "loop.json").write_text(json.dumps({"log_level": "error"}), encoding="utf-8")
        seen = []
        with mock.patch.object(loop.Loop.__init__, "__defaults__", (self.root, None, None, "")), \
                mock.patch.object(loop.Loop, "run", lambda self, **k: seen.append(self.level) or 0):
            loop.main(["run"])
            loop.main(["run", "--log-level", "debug"])
        self.assertEqual(seen, ["error", "debug"])


if __name__ == "__main__":
    unittest.main()
