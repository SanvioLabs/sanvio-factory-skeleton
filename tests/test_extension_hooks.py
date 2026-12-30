"""Run with: python3 -m unittest discover -s tests

The hooks an extension offers, and ./factory hooks (SPEC-012). A factory's files in a temporary folder; the round trip
through add, update and remove uses test_extensions.py's local repos. No network.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import check_setup  # noqa: E402
import extension_hooks as eh  # noqa: E402
import extensions as ext  # noqa: E402
import hooks  # noqa: E402
import test_extensions as te  # noqa: E402

ANSWER = {"at": "pre:discover", "script": "scripts/notes.py", "args": ["run", "--send"], "timeout": 3600,
          "help": "Answer new comments. Posts to GitHub"}
CHECK = {"at": "pre:scale", "script": "scripts/notes.py", "args": ["check"], "on_fail": "block", "help": "Check it"}
ON = {"at": "pre:discover", "run": "{python} scripts/notes.py run --send", "timeout": 3600}
MINE = {"at": "post:issue", "run": "python3 scripts/export.py --file metrics.jsonl"}


class Offering(unittest.TestCase):
    def test_a_sound_hook_is_recorded_and_listed_as_off(self):
        plan = ext.plan_add(te.empty(), te.extension(hooks={"answer": ANSWER}), te.SOURCE, te.FILES, dict(te.CORE))
        self.assertEqual(plan.manifest["extensions"]["notes"]["hooks"], {"answer": ANSWER})
        body = ext.pr_body("add", "notes", plan, te.SOURCE)
        for words in ("off until you turn it on", "`./factory hooks on notes`", "before each look for an issue",
                      "`scripts/notes.py run --send`", "60 minutes"):
            self.assertIn(words, body)
        self.assertNotIn("loop.json", plan.writes)
        ext.read_manifest(ext.write_manifest(plan.manifest))
        self.assertNotIn("hooks", te.added()[0]["extensions"]["notes"])

    def test_each_bad_one_is_refused_by_add_update_and_the_manifest(self):
        manifest, tree = te.added()
        for change in ({"at": "pre:lunch"}, {"at": None}, {"timeout": 0}, {"timeout": "60"}, {"every": 5}, {"on_fail": "stop"},
                       {"at": "post:issue", "on_fail": "block"}, {"on_fail": "fix"}, {"script": "scripts/loop.py"}, {"script": "scripts/other.py"},
                       {"script": "scripts/../notes.py"}, {"script": "skills/notes/SKILL.md"}, {"script": 3}, {"help": ""},
                       {"help": "a\nb"}, {"args": "run"}, {"args": ["a b"]}, {"args": ["$(id)"]}, {"args": ["a;b"]},
                       {"args": ["%PATH%"]}, {"args": ["a\n"]}, {"args": [3]}, {"run": "rm x"}, {"for": "job"},
                       {"needs": ["x"]}, {"needs": {"a b": "x"}}, {"needs": {"a.b": ""}}):
            bad = te.extension(hooks={"answer": dict(ANSWER, **change)})
            with self.subTest(change):
                with self.assertRaisesRegex(ext.Refused, "hook answer"):
                    ext.plan_add(te.empty(), bad, te.SOURCE, te.FILES, dict(te.CORE))
                with self.assertRaises(ext.Refused):
                    ext.plan_update(manifest, bad, te.SOURCE, te.FILES, tree)
                edited = json.loads(json.dumps(manifest))
                edited["extensions"]["notes"]["hooks"] = bad["hooks"]
                with self.assertRaises(ext.Refused):
                    ext.read_manifest(json.dumps(edited))
        for offered in (["answer"], {"Answer it": ANSWER}, {"answer": "run"}, []):
            with self.subTest(offered), self.assertRaises(ext.Refused):
                ext.plan_add(te.empty(), te.extension(hooks=offered), te.SOURCE, te.FILES, dict(te.CORE))

    def test_an_update_shows_what_changed_and_what_went(self):
        plan = ext.plan_add(te.empty(), te.extension(hooks={"answer": ANSWER, "check": CHECK}), te.SOURCE, te.FILES,
                            dict(te.CORE))
        tree, was = te.applied(dict(te.CORE), plan), plan.manifest["extensions"]["notes"]["hooks"]
        now = ext.plan_update(plan.manifest, te.extension(hooks={"answer": dict(ANSWER, timeout=60)}), te.SOURCE,
                              te.FILES, tree)
        body = ext.pr_body("update", "notes", now, te.SOURCE, before={"hooks": was})
        self.assertIn("It was: `{}`".format(json.dumps(ON)), body)
        self.assertIn("`check` is no longer offered", body)
        self.assertIn("until you say yes to the change", body)
        gone = ext.plan_update(plan.manifest, te.extension(), te.SOURCE, te.FILES, tree)
        self.assertNotIn("hooks", gone.manifest["extensions"]["notes"])


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.said = []
        (self.root / "scripts").mkdir()
        for name in ("notes.py", "export.py"):
            (self.root / "scripts" / name).write_text("", encoding="utf-8")
        self.offer(answer=ANSWER, check=CHECK)

    def offer(self, **offered):
        plan = ext.plan_add(te.empty(), te.extension(hooks=offered), te.SOURCE, te.FILES, dict(te.CORE))
        (self.root / "factory.json").write_text(ext.write_manifest(plan.manifest), encoding="utf-8")

    def settings(self, value=None):
        path = self.root / "loop.json"
        if value is not None:
            path.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")
            return None
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def on(self, *hook, yes=True):
        self.said.clear()
        return eh.turn_on(self.root, "notes", *hook, yes=yes, out=self.said.append)

    def off(self, *hook):
        self.said.clear()
        return eh.turn_off(self.root, "notes", *hook, out=self.said.append)

    def text(self):
        return "\n".join(self.said)


class Turning(Case):
    def test_on_shows_what_would_run_and_what_a_failure_does(self):
        self.assertEqual(self.on(), 0)
        for words in ("answer: Answer new comments. Posts to GitHub",
                      "Runs before each look for an issue (pre:discover), for up to 60 minutes", "scripts/notes.py run --send",
                      "If it fails: the loop says so and goes on", "before each pull request opens (pre:scale), for up to 60 seconds",
                      "If it fails: the issue is blocked", "every repo this factory's loop works"):
            self.assertIn(words, self.text())
        self.assertNotIn("{python}", self.text())

    def test_a_project_with_hooks_of_its_own_is_named_since_they_replace_the_factorys(self):
        self.settings({"projects": {"app": {"hooks": [MINE]}, "quiet": {"hooks": []}, "site": {"base": "dev"}}})
        self.on("answer")
        self.assertIn("Not app, quiet: ", self.text())
        self.assertNotIn("site", self.text())
        self.said.clear()
        eh.show(self.root, out=self.said.append)
        self.assertIn("Not for app, quiet: ", self.text())
        for projects in ({"site": {}}, {}, [], {"app": "x"}):
            with self.subTest(projects):
                self.settings({"projects": projects})
                self.on("answer")
                eh.show(self.root, out=self.said.append)
                self.assertNotIn("Not ", self.text())

    def test_nothing_changes_without_a_yes(self):
        self.settings({"base": "main"})
        for tty, typed in ((False, "y\n"), (True, "\n"), (True, "no\n"), (True, "")):
            stdin = io.StringIO(typed)
            stdin.isatty = lambda tty=tty: tty
            with self.subTest(tty=tty, typed=typed), mock.patch.object(sys, "stdin", stdin), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(self.on(yes=False), 2)
                self.assertEqual(self.settings(), {"base": "main"})
                self.assertEqual("add --yes" in self.text(), not tty)
        stdin = io.StringIO("y\n")
        stdin.isatty = lambda: True
        with mock.patch.object(sys, "stdin", stdin), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.on(yes=False), 0)

    def test_on_then_off_leaves_everything_else_as_it_was(self):
        gateway = {"at": "pre:invoke", "for": "weekly", "run": "x"}
        for before in ({"base": "dev", "hooks": [MINE, gateway], "note": "é"}, {"max_rounds": 2}, None):
            with self.subTest(before):
                if before:
                    self.settings(before)
                self.on("answer")
                self.assertEqual(self.settings()["hooks"], (before or {}).get("hooks", []) + [ON])
                self.on("answer")
                self.assertEqual(self.said, ["Already on: answer"])
                self.on()
                self.assertEqual(len(self.settings()["hooks"]), len((before or {}).get("hooks", [])) + 2)
                self.assertEqual(len(self.off("check")), 1)
                self.assertEqual(self.off(), [ON])
                self.assertEqual(self.off(), [])
                self.assertEqual(self.settings(), before)
                (self.root / "loop.json").unlink(missing_ok=True)

    def test_what_it_refuses_changes_nothing(self):
        for text in ("{", "[]", '{"hooks": {}}', '{"hooks": [{"at": "pre:lunch", "run": "x"}]}', '{"metrics": "x"}'):
            self.settings(text)
            with self.subTest(text), self.assertRaises(ext.Refused):
                self.on()
            self.assertEqual((self.root / "loop.json").read_text(encoding="utf-8"), text)
        (self.root / "loop.json").unlink()
        with self.assertRaisesRegex(ext.Refused, "no hook called nope"):
            self.on("nope")
        with self.assertRaisesRegex(ext.Refused, "isn't on"):
            eh.turn_on(self.root, "voice", yes=True, out=self.said.append)
        self.offer()
        with self.assertRaisesRegex(ext.Refused, "./factory update notes"):
            self.on()
        self.assertIsNone(self.settings())

    def test_a_setting_it_needs_comes_first(self):
        self.offer(check=dict(CHECK, needs={"findings.scans": "Name each repo's scan: docs/findings.md shows how"}))
        for held in ({}, {"findings": {}}, {"findings": {"scans": {}}}, {"findings": "x"}):
            self.settings(held)
            with self.subTest(held), self.assertRaisesRegex(ext.Refused, "findings.scans first. Name each repo's scan"):
                self.on()
            self.assertEqual(self.settings(), held)
        self.settings({"findings": {"scans": {"a/b": {"ruff": "x"}}}})
        self.assertEqual(self.on(), 0)
        self.assertNotIn("needs", self.settings()["hooks"][0])

    def test_a_persons_own_entry_is_named_and_left(self):
        own = {"at": "pre:discover", "run": "python3 scripts/notes.py run", "timeout": 5}
        self.settings({"hooks": [own]})
        self.on("answer")
        self.assertIn("both would run: " + json.dumps(own), self.text())
        self.off()
        self.assertIn("Left as it is, because you wrote it: " + json.dumps(own), self.text())
        self.assertEqual(self.settings(), {"hooks": [own]})

    def test_one_edited_since_still_counts_as_the_extensions_and_is_printed(self):
        self.on("answer")
        edited = dict(ON, timeout=120)
        self.settings({"hooks": [MINE, edited]})
        self.on("answer")
        self.assertIn("It replaces: " + json.dumps(edited), self.text())
        self.settings({"hooks": [MINE, edited]})
        self.assertEqual(self.off(), [edited])
        self.assertIn(json.dumps(edited), self.text())
        self.assertEqual(self.settings(), {"hooks": [MINE]})

    def test_a_running_loop_has_to_be_started_again(self):
        state = self.root / ".loop" / "projects" / "app"
        state.mkdir(parents=True)
        for pid, running, want in ((os.getpid(), True, True), (os.getpid(), False, False), (None, True, False)):
            (state / "status.json").write_text(json.dumps({"running": running, "pid": pid}), encoding="utf-8")
            with self.subTest(pid=pid, running=running):
                self.on("answer")
                self.assertEqual("Stop it and start it again" in self.text(), want)
                self.off()
                self.assertEqual("Stop it and start it again" in self.text(), want)


class Changing(Case):
    def test_what_was_approved_stays_until_the_change_is(self):
        self.settings({"hooks": [MINE]})
        self.on()
        self.offer(answer=dict(ANSWER, args=["run"]), check=CHECK)
        self.assertEqual(self.settings()["hooks"][1], ON)
        self.assertEqual(eh.problems(self.root)[0], [])
        self.assertIn("./factory hooks on notes", eh.problems(self.root)[1][0])
        with mock.patch.object(sys, "stdin", io.StringIO("")):
            self.assertEqual(self.on(yes=False), 2)
        self.assertIn("It replaces: " + json.dumps(ON), self.text())
        self.on()
        self.assertEqual([h["run"] for h in self.settings()["hooks"]],
                         [MINE["run"], "{python} scripts/notes.py run", "{python} scripts/notes.py check"])
        self.assertEqual(eh.problems(self.root), ([], []))

    def test_off_takes_out_an_older_version_and_one_no_longer_offered(self):
        self.on()
        self.offer(answer=dict(ANSWER, timeout=60))
        self.assertEqual(len(self.off()), 2)
        self.assertIsNone(self.settings())

    def test_which_hook_an_older_entry_was(self):
        self.on()
        self.offer(answer=dict(ANSWER, args=["run"]), check=dict(CHECK, args=["check", "--all"]))
        self.assertEqual(len(self.off("check")), 1)
        self.assertEqual(self.settings()["hooks"], [ON])


class Showing(Case):
    def test_everything_on_and_whose_it_is(self):
        self.settings({"hooks": [MINE, {"at": "pre:invoke", "for": "weekly", "run": "x"},
                                 {"at": "pre:build", "run": "./scripts/notes.py x"}]})
        self.on("answer")
        self.said.clear()
        eh.show(self.root, self.said.append)
        for words in ("(yours)", "(the gateway's, for weekly)", "(yours, running notes's script)", "(answer, from notes)",
                      "./factory hooks on notes check"):
            self.assertIn(words, self.text())
        (self.root / "loop.json").unlink()
        (self.root / "factory.json").unlink()
        self.said.clear()
        eh.show(self.root, self.said.append)
        self.assertEqual(self.said, ["No hooks are on."])

    def test_the_setup_check(self):
        self.assertEqual(check_setup.check_loop_hooks(self.root)[0], "PASS")
        self.on()
        self.assertEqual(check_setup.check_loop_hooks(self.root)[0], "PASS")
        self.offer(answer=dict(ANSWER, timeout=5), check=CHECK)
        self.assertEqual(check_setup.check_loop_hooks(self.root)[0], "WARN")
        (self.root / "scripts" / "notes.py").unlink()
        status, line, fix = check_setup.check_loop_hooks(self.root)
        self.assertEqual(status, "FAIL")
        self.assertIn("pre:scale runs scripts/notes.py, which isn't there", line)
        self.settings({"hooks": [{"at": "post:issue", "run": "./run.sh && python3 scripts/gone.py"}]})
        self.assertIn("scripts/gone.py", check_setup.check_loop_hooks(self.root)[1])
        self.settings("{")
        self.assertEqual(check_setup.check_loop_hooks(self.root)[0], "FAIL")


class ThePython(unittest.TestCase):
    def test_a_hook_runs_with_the_python_that_runs_its_caller_even_with_a_space_in_its_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "say.py").write_text("import sys\nprint('ran', sys.argv[1:])\n", encoding="utf-8")
            python = root / "a folder" / Path(sys.executable).name
            python.parent.mkdir()
            if hooks.on_windows():
                python = python.with_suffix(".cmd")
                python.write_text('@"{}" %*\n'.format(sys.executable), encoding="utf-8")
            else:
                python.write_text('#!/bin/sh\nexec "{}" "$@"\n'.format(sys.executable), encoding="utf-8")
                python.chmod(0o755)
            for run, at in (("{python} say.py one --two", "pre:draft"), ("{python} say.py three", "during:draft")):
                runner = hooks.Runner([{"at": at, "run": run}], root, lambda *a, **k: "{}", lambda s: root / "out.txt",
                                      lambda text, s: self.fail(text))
                with mock.patch.object(sys, "executable", str(python)):
                    self.assertIsNone(runner.run("pre:draft"))
                    with runner.during("draft"):
                        for _ in range(200):
                            if at.startswith("pre") or "three" in (root / "out.txt").read_text(encoding="utf-8"):
                                break
                            eh.loop.time.sleep(0.05)
            said = (root / "out.txt").read_text(encoding="utf-8")
            self.assertIn("ran ['one', '--two']", said)
            self.assertIn("ran ['three']", said)

    def test_any_other_command_is_left_alone(self):
        for run in ("python3 scripts/x.py", "echo {python} x", "{python}x", "{python}"):
            self.assertEqual(hooks.command(run), run)


class RoundTrip(te.Repos):
    def offered(self, **found):
        path = self.source / "extensions" / "notes" / "extension.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["hooks"] = found
        path.write_text(json.dumps(manifest), encoding="utf-8")
        te.commit_all(self.source, "hooks")

    def loop_json(self):
        path = self.work / "loop.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def test_add_leaves_it_off_and_remove_takes_it_out_first(self):
        self.offered(answer=ANSWER)
        self.add()
        self.merge("extension/add-notes")
        self.assertIsNone(self.loop_json())
        eh.turn_on(self.work, "notes", yes=True, out=self.said.append)
        self.said.clear()
        ext.remove(self.work, "notes", dry_run=True, out=self.said.append)
        self.assertIn("Would turn off", self.said[0])
        self.assertEqual(self.loop_json(), {"hooks": [ON]})
        ext.remove(self.work, "notes", out=self.said.append)
        self.assertIsNone(self.loop_json())
        self.assertIn("put it back with ./factory hooks on notes", self.said[-1])

    def test_an_update_that_drops_a_script_a_hook_runs_is_refused(self):
        self.offered(answer=ANSWER)
        self.add()
        self.merge("extension/add-notes")
        path = self.source / "extensions" / "notes" / "extension.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["files"][0]["to"] = "scripts/jots.py"
        manifest["hooks"]["answer"]["script"] = "scripts/jots.py"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        te.commit_all(self.source, "renamed")
        settings = self.work / "loop.json"
        for hook, words in ((ON, "./factory hooks off notes"),
                            ({"at": "post:loop", "run": "python3 scripts/notes.py bye"}, "You wrote that one")):
            settings.write_text(json.dumps({"hooks": [hook]}), encoding="utf-8")
            with self.subTest(hook), self.assertRaisesRegex(ext.Refused, words):
                ext.update(self.work, "notes", allow_file=True, out=self.said.append)
            self.assertEqual(self.loop_json(), {"hooks": [hook]})
        settings.write_text(json.dumps({"hooks": [MINE]}), encoding="utf-8")
        ext.update(self.work, "notes", allow_file=True, out=self.said.append)
        self.merge("extension/update-notes")
        self.assertTrue((self.work / "scripts" / "jots.py").is_file())

    def test_a_removal_that_stops_part_way_says_the_hooks_are_off(self):
        self.offered(answer=ANSWER)
        self.add()
        self.merge("extension/add-notes")
        eh.turn_on(self.work, "notes", yes=True, out=self.said.append)
        err = io.StringIO()
        with mock.patch.object(ext, "land", side_effect=ext.Refused("the network is down")), contextlib.redirect_stderr(err), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ext.main(["remove", "notes"], self.work), 1)
        self.assertIn("STOPPED: the network is down. Its hooks are off. To have that back: ./factory hooks on notes", err.getvalue())
        self.assertNotIn("Nothing was changed", err.getvalue())

    def test_a_removal_that_would_break_your_own_hook_or_is_refused_changes_nothing(self):
        self.offered(answer=ANSWER)
        self.add()
        self.merge("extension/add-notes")
        both = {"hooks": [ON, {"at": "post:loop", "run": "python3 scripts/notes.py bye"}]}
        (self.work / "loop.json").write_text(json.dumps(both), encoding="utf-8")
        with self.assertRaisesRegex(ext.Refused, "a hook you wrote"):
            ext.remove(self.work, "notes", out=self.said.append)
        self.assertEqual(self.loop_json(), both)
        (self.work / "loop.json").write_text(json.dumps({"hooks": [ON]}), encoding="utf-8")
        with mock.patch.object(ext, "requirers", return_value=["jots"]), self.assertRaisesRegex(ext.Refused, "jots needs"):
            ext.remove(self.work, "notes", out=self.said.append)
        self.assertEqual(self.loop_json(), {"hooks": [ON]})

    def test_through_the_launcher(self):
        """extensions.py and extension_hooks.py each import the other, so a refusal has to survive either being run."""
        self.offered(answer=ANSWER)
        self.add()
        self.merge("extension/add-notes")
        shutil.copytree(str(ROOT / "scripts"), str(self.work / "scripts"), dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__"))
        own = {"hooks": [{"at": "post:loop", "run": "python3 scripts/notes.py bye"}]}

        def launch(*args):
            done = subprocess.run([sys.executable, str(self.work / "scripts" / "cli.py")] + list(args), cwd=str(self.work),
                                  capture_output=True, text=True, stdin=subprocess.DEVNULL)
            self.assertNotIn("Traceback", done.stderr)
            return done.returncode, done.stdout + done.stderr
        # The manifest names a file:// source, which only a test allows, so stand an https one in.
        path = self.work / "factory.json"
        path.write_text(path.read_text(encoding="utf-8").replace(self.source.as_uri(), "https://github.com/example/tools"),
                        encoding="utf-8")
        self.assertEqual(launch("hooks", "on", "notes")[0], 2)
        self.assertEqual(launch("hooks", "on", "notes", "--yes")[0], 0)
        self.assertIn("answer, from notes", launch("hooks")[1])
        self.assertIn("On, in loop.json", launch("hooks", "show")[1])
        self.assertEqual(launch("hooks", "off", "notes")[0], 0)
        (self.work / "loop.json").write_text(json.dumps(own), encoding="utf-8")
        for args, words in ((("remove", "notes"), "a hook you wrote"), (("hooks", "on", "nope"), "isn't on")):
            code, said = launch(*args)
            self.assertEqual(code, 1, said)
            self.assertIn("REFUSED", said)
            self.assertIn(words, said)


if __name__ == "__main__":
    unittest.main()
