"""scripts/hooks.py, the one hook runner, used by a caller that isn't the loop. tests/test_loop.py has the loop's."""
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
import hooks  # noqa: E402

POINTS = ["pre:draft", "during:draft", "post:draft", "pre:gate", "post:gate"]
MAY_BLOCK = ["pre:draft", "post:gate"]


class ARunnerOfItsOwn(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.warned, self.running = [], []

    def runner(self, *entries):
        self.assertIsNone(hooks.problem(list(entries), POINTS, MAY_BLOCK))
        return hooks.Runner(
            list(entries), self.root, lambda at, subject, **told: json.dumps(dict(told, at=at, about=subject)),
            lambda subject: self.root / "hooks.txt", lambda text, subject: self.warned.append((text, subject)),
            started=lambda name, pid, subject: self.running.append(name),
            ended=lambda name: self.running.remove(name))

    def hook(self, at, body="", **settings):
        script = self.root / "hook-{}.py".format(len(list(self.root.glob("hook-*"))))
        script.write_text("import json, os, sys, time\nevent = json.load(sys.stdin)\n"
                          "open('seen.txt', 'a').write(json.dumps([event, os.getcwd()]) + chr(10))\n" + body)
        return dict({"at": at, "run": '"{}" "{}"'.format(sys.executable, script)}, **settings)

    def seen(self):
        return [json.loads(line) for line in (self.root / "seen.txt").read_text().splitlines()]

    def test_a_points_hooks_run_in_order_from_the_root_with_what_the_caller_tells_them(self):
        runner = self.runner(self.hook("pre:gate"), self.hook("post:gate"), self.hook("pre:gate"))
        self.assertIsNone(runner.run("pre:gate", "weekly", door="chat"))
        self.assertEqual([event for event, _ in self.seen()], [{"at": "pre:gate", "about": "weekly", "door": "chat"}] * 2)
        self.assertEqual(Path(self.seen()[0][1]).resolve(), self.root)
        self.assertEqual((self.warned, self.running), ([], []))

    def test_a_block_stops_the_hooks_after_it_and_its_reason_never_names_the_command(self):
        runner = self.runner(self.hook("pre:draft", "sys.exit(4)", on_fail="block"), self.hook("pre:draft"))
        self.assertEqual(runner.run("pre:draft", "weekly"), "the pre:draft hook failed (exit 4)")
        self.assertEqual(len(self.seen()), 1)
        self.assertIn("hook-0.py", self.warned[0][0])  # the warning, which stays on this machine, does

    def test_a_hook_that_finds_something_to_fix_says_so_and_one_that_couldnt_look_blocks(self):
        def run(body, **settings):
            entry, found = self.hook("post:gate", body, on_fail="fix", **settings), []
            self.assertIn("fix is only for", hooks.problem([entry], POINTS, MAY_BLOCK))
            self.assertIsNone(hooks.problem([entry], POINTS, MAY_BLOCK, ["post:gate"]))
            runner = self.runner()
            runner.all = [entry]
            return runner.run("post:gate", found=found), found
        self.assertEqual(run("pass"), (None, []))
        self.assertEqual(run("print('line 4 is open'); sys.exit(3)"), (None, ["line 4 is open"]))
        self.assertIn("didn't say what", run("sys.exit(3)")[1][0])
        self.assertEqual(self.warned, [])
        self.assertEqual(run("print('half a thought'); sys.exit(1)"), ("the post:gate hook failed (exit 1)", []))
        self.assertEqual(run("time.sleep(60)", timeout=1), ("the post:gate hook failed (timed out)", []))

    def test_a_timeout_is_a_failure_and_a_warning_isnt_a_block(self):
        runner = self.runner(self.hook("post:gate", "time.sleep(60)", timeout=1), self.hook("post:gate"))
        self.assertIsNone(runner.run("post:gate"))
        self.assertIn("timed out", self.warned[0][0])
        self.assertEqual(len(self.seen()), 2)

    def test_a_during_hook_ends_with_its_step(self):
        runner = self.runner(self.hook("during:draft", every=0.2))
        with runner.during("draft", "weekly"):
            for _ in range(100):
                if (self.root / "seen.txt").exists() and len(self.seen()) > 1:
                    break
                hooks.time.sleep(0.1)
        self.assertGreater(len(self.seen()), 1)
        self.assertEqual(self.running, [])

    def test_only_the_callers_points_and_blocks_are_allowed(self):
        self.assertIn("entry 1", hooks.problem([{"at": "pre:build", "run": "x"}], POINTS, MAY_BLOCK))
        self.assertIn("entry 1", hooks.problem([{"at": "pre:gate", "run": "x", "on_fail": "block"}], POINTS, MAY_BLOCK))
        self.assertIsNone(hooks.problem([{"at": "post:gate", "run": "x", "on_fail": "block"}], POINTS, MAY_BLOCK))
        self.assertIsNone(hooks.problem(None, POINTS, MAY_BLOCK))


class OneRunner(unittest.TestCase):
    def test_the_loop_has_no_runner_of_its_own(self):
        """SPEC-006 and SPEC-007 REQ-017: one runner, imported."""
        text = (ROOT / "scripts" / "loop.py").read_text(encoding="utf-8")
        self.assertIn("hook_runner.Runner(", text)
        self.assertEqual(text.count("subprocess.Popen("), 1)  # sh(), for agents, tests, git and gh
        self.assertNotIn("import threading", text)

    def test_the_loop_finds_it_however_the_loop_is_loaded(self):
        code = ("import importlib.util, sys\n"
                "spec = importlib.util.spec_from_file_location('elsewhere', {!r})\n"
                "module = importlib.util.module_from_spec(spec)\nspec.loader.exec_module(module)\n"
                "print(module.hook_runner.__file__)").format(str(ROOT / "scripts" / "loop.py"))
        with tempfile.TemporaryDirectory() as tmp:
            done = subprocess.run([sys.executable, "-c", code], cwd=tmp, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(Path(done.stdout.strip()).resolve(), (ROOT / "scripts" / "hooks.py").resolve())


class ProgramsComeFromPath(unittest.TestCase):
    def test_a_command_the_owner_wrote_loses_only_the_setting_this_file_made(self):
        for name in (hooks.PATH_ONLY, hooks.PATH_ONLY.upper()):
            self.assertEqual(hooks.shell_env({"PATH": "p", name: hooks.OURS}), {"PATH": "p"})
            self.assertEqual(hooks.shell_env({"PATH": "p", name: "1"}), {"PATH": "p", name: "1"})  # the person's own
        with mock.patch.dict(os.environ, {"SOME": "thing"}):
            self.assertEqual(hooks.shell_env()["SOME"], "thing")
            hooks.shell_env().pop("SOME")
            self.assertIn("SOME", os.environ)

    @unittest.skipUnless(os.name == "nt", "only Windows looks in the current folder")
    def test_on_windows_a_program_in_the_folder_being_worked_on_is_never_the_one_that_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            for folder in ("path", "work"):
                (Path(tmp) / folder).mkdir()
                (Path(tmp) / folder / "zzagent.cmd").write_text("@echo {}\n".format(folder))
            (Path(tmp) / "work" / "only-here.cmd").write_text("@echo only-here\n")
            script = Path(tmp) / "try.py"
            script.write_text(
                "import subprocess, sys\nsys.path.insert(0, {!r})\nimport hooks\n"
                "say = lambda cmd, **more: print(subprocess.run(cmd, capture_output=True, text=True, **more).stdout.strip())\n"
                "say(['zzagent.cmd'], cwd=sys.argv[1])\n"
                "say('only-here', shell=True, env=hooks.shell_env(), cwd=sys.argv[1])\n".format(str(ROOT / "scripts")))
            env = {k: v for k, v in os.environ.items() if k.upper() != hooks.PATH_ONLY.upper()}
            env["PATH"] = str(Path(tmp) / "path") + os.pathsep + env["PATH"]
            for start in ("work", "path"):  # Windows looks in the caller's folder, and cmd.exe in the program's
                said = subprocess.run([sys.executable, str(script), str(Path(tmp) / "work")], cwd=str(Path(tmp) / start),
                                      env=env, capture_output=True, text=True)
                self.assertEqual(said.stdout.split(), ["path", "only-here"], said.stderr)


if __name__ == "__main__":
    unittest.main()
