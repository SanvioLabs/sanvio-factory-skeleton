"""Run with: python3 -m unittest discover -s tests

./factory new and ./factory try (SPEC-009): the starter files for an extension, and running one before it's pushed.
Real git and the real launcher, in a temporary factory. No network.
"""
import json
import os
import shutil
import signal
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
import extensions as ext  # noqa: E402
import make_extension as make  # noqa: E402

ECHO = '''import json, os, sys, time
from pathlib import Path
if sys.argv[1:] == ["wait"]:
    print(Path(__file__).resolve().parent.parent, flush=True)
    time.sleep(30)
(Path(__file__).resolve().parent.parent / "left-behind").write_text("x")
print(json.dumps({"args": sys.argv[1:], "cwd": os.path.realpath(os.getcwd()), "in": sys.stdin.read()}))
sys.exit(7)
'''


def git(where, *args):
    subprocess.run(["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(args),
                   check=True, capture_output=True)


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = Path(tmp.name).resolve()
        self.root = self.top / "factory"
        (self.root / "extensions").mkdir(parents=True)
        shutil.copytree(str(ROOT / "scripts"), str(self.root / "scripts"), ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("factory", "factory.cmd", ".gitignore", "AGENTS.md", "CHANGELOG.md", "extensions/known.json"):
            shutil.copy(str(ROOT / name), str(self.root / name))
        (self.root / "factory.json").write_text('{\n  "extensions": {}\n}\n', encoding="utf-8")
        (self.root / "projects").mkdir()
        git(self.root, "init", "-q")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "factory")
        (self.root / "loop.json").write_text('{"base": "main"}', encoding="utf-8")
        self.said = []
        # Where try's copies go, so a test can see that none is left.
        self.copies = self.top / "copies"
        self.copies.mkdir()
        patch = mock.patch.object(tempfile, "tempdir", str(self.copies))
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(lambda: self.assertEqual(list(self.copies.iterdir()), []))

    def new(self, typed, about=None):
        return make.new(typed, about, self.root, self.said.append)

    def attempt(self, typed, *rest):
        return make.attempt(str(typed), list(rest), self.root, self.said.append)

    def launch(self, *args, **kw):
        env = dict(os.environ, TMPDIR=str(self.copies), TEMP=str(self.copies), TMP=str(self.copies))
        return subprocess.run([sys.executable, str(self.root / "scripts" / "cli.py")] + list(args), cwd=str(self.root),
                              capture_output=True, text=True, env=env, **kw)

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*")
                if p.is_file() and not {".git", "__pycache__"} & set(p.relative_to(self.root).parts)}

    def edit(self, folder, **changes):
        path = folder / "extension.json"
        found = dict(json.loads(path.read_text(encoding="utf-8")), **changes)
        path.write_text(json.dumps(found), encoding="utf-8")


class New(Case):
    def test_a_name_gets_starter_files_that_pass_as_they_are(self):
        folder = self.new("say-hello", "Say hello to someone.")
        self.assertEqual(folder, self.root / "projects" / "my-extensions" / "say-hello")
        self.assertTrue((folder.parent / ".git").exists())
        found = ext.read_extension((folder / "extension.json").read_text(encoding="utf-8"))
        self.assertEqual(found["description"], "Say hello to someone")
        self.assertEqual(found["commands"], {"say-hello": {"script": "scripts/say_hello.py", "help": "Say hello to someone"}})
        self.assertEqual(found["files"][0]["from"], "say-hello/scripts/say_hello.py")
        self.assertEqual(self.attempt("say-hello"), 0, self.said)
        self.assertNotIn("Still to write", "\n".join(self.said))
        self.assertEqual(subprocess.run(["git", "status", "--porcelain"], cwd=str(self.root), capture_output=True,
                                        text=True).stdout, "?? loop.json\n")  # and nothing of it is in the factory's repo

    def test_a_second_one_shares_the_repo_and_an_unwritten_description_is_said(self):
        self.new("one")
        self.new("two")
        self.assertFalse((self.root / "projects/my-extensions/two/.git").exists())
        self.assertEqual(self.attempt("two"), 0)
        self.assertIn("Still to write", "\n".join(self.said))

    def test_a_folder_elsewhere_in_a_repo_or_not(self):
        ours = self.top / "ours"
        ours.mkdir()
        git(ours, "init", "-q")
        found = json.loads((self.new(str(ours / "extensions" / "one")) / "extension.json").read_text(encoding="utf-8"))
        self.assertEqual(found["files"][0]["from"], "extensions/one/scripts/one.py")
        self.assertEqual(self.attempt(ours / "extensions" / "one"), 0)
        loose = self.new(str(self.top / "loose" / "two"))
        self.assertEqual(self.attempt(loose), 0)

    def test_what_it_refuses_changes_nothing(self):
        self.new("taken")
        before = self.snapshot()
        for typed, about in (("taken", None), ("run", None), ("try", None), ("skill", None), ("Not-A-Name", None),
                             ("loop", None), ("x", "two\nlines"), ("x", 'a "quote"'), ("x", "a | b"), ("x", " "),
                             (str(self.root / "docs" / "x"), None), (str(self.root / "x"), None)):
            with self.subTest(typed=typed, about=about), self.assertRaises(ext.Refused):
                self.new(typed, about)
        self.assertEqual(self.snapshot(), before)


class Try(Case):
    def setUp(self):
        super().setUp()
        self.folder = self.new("hello", "Say hello")
        (self.folder / "scripts" / "hello.py").write_text(ECHO, encoding="utf-8")
        self.said.clear()

    def test_its_command_runs_as_it_will_once_added_and_the_factory_is_untouched(self):
        before = self.snapshot()
        done = self.launch("try", "hello", "hello", "two words", "--flag", "--help", input="hi")
        self.assertEqual(done.returncode, 7, done.stderr)
        found = json.loads(done.stdout)
        self.assertEqual((found["args"], found["in"]), (["two words", "--flag", "--help"], "hi"))
        self.assertEqual(found["cwd"], os.path.realpath(str(self.root)))
        self.assertEqual(self.snapshot(), before)

    def test_the_copy_has_the_factory_and_not_its_history_state_or_projects(self):
        (self.root / ".loop").mkdir()
        (self.root / ".loop" / "status.json").write_text("{}", encoding="utf-8")
        seen = {}

        def look(command, cwd=None):
            copy = Path(cwd or Path(command[1]).parent.parent)
            seen.update({p.name: p.is_dir() for p in copy.iterdir()})
            seen["manifest"] = json.loads((copy / "factory.json").read_text(encoding="utf-8"))
            return 0
        with mock.patch.object(make, "wait_for", look):
            self.attempt("hello", "hello")
        self.assertLessEqual({"scripts", "loop.json", "AGENTS.md", "factory"}, set(seen))
        self.assertFalse({".git", ".loop", "projects"} & set(seen))
        self.assertIn("hello", seen["manifest"]["extensions"])

    def test_a_failing_test_fails_it(self):
        test = self.folder / "tests" / "test_hello.py"
        test.write_text("import unittest\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.fail('no')\n")
        done = self.launch("try", "hello")
        self.assertEqual(done.returncode, 1)
        self.assertIn("Its tests failed", done.stdout)

    def test_it_refuses_what_add_would_and_changes_nothing(self):
        before = (self.folder / "extension.json").read_bytes()
        whole = self.snapshot()
        for changes in ({"files": [{"from": "hello/scripts/hello.py", "to": "scripts/loop.py"}]},
                        {"files": [{"from": "hello/gone.py", "to": "scripts/hello.py"}]},
                        {"commands": {"run": {"script": "scripts/hello.py", "help": "x"}}}, {"requires": ["tickets"]},
                        {"rows": {"nowhere/README.md": ["| x |"]}}, {"name": "other"}):
            with self.subTest(changes=changes):
                self.edit(self.folder, **changes)
                with self.assertRaises(ext.Refused):
                    self.attempt("hello")
                (self.folder / "extension.json").write_bytes(before)
        for rest in (["nope"], ["run"]):
            with self.assertRaises(ext.Refused):
                self.attempt("hello", *rest)
        with self.assertRaises(ext.Refused):
            self.attempt("nothing-here")
        self.assertEqual(self.snapshot(), whole)

    def test_a_file_git_ignores_is_refused_since_it_would_never_be_pushed(self):
        (self.folder.parent / ".gitignore").write_text("hello.py\n", encoding="utf-8")
        with self.assertRaises(ext.Refused) as caught:
            self.attempt("hello")
        self.assertIn("git ignores it", str(caught.exception))

    def test_one_thats_already_on_is_tried_as_an_update(self):
        source = {"repo": "https://github.com/example/ours", "path": "hello", "ref": "main", "commit": "a" * 40}
        found = ext.read_extension((self.folder / "extension.json").read_text(encoding="utf-8"))
        files = {i["from"]: b"print('the old one')\n" for i in found["files"]}
        plan = ext.plan_add({"extensions": {}}, found, source, files, ext.Disk(self.root))
        ext.apply(self.root, plan, "")
        self.assertEqual(self.launch("try", "hello", "hello", input="").returncode, 7)
        self.assertEqual((self.root / "scripts" / "hello.py").read_bytes(), b"print('the old one')\n")

    def test_it_prints_the_line_that_adds_it(self):
        self.new("fine", "Works")
        self.attempt("fine")
        self.assertIn("--from https://<its repo> --path fine", self.said[-1])
        for url in ("git@github.com:you/ours.git", "https://github.com/you/ours.git"):
            git(self.folder.parent, "remote", "remove", "origin") if "origin" in subprocess.run(
                ["git", "remote"], cwd=str(self.folder.parent), capture_output=True, text=True).stdout else None
            git(self.folder.parent, "remote", "add", "origin", url)
            self.attempt("fine")
            self.assertIn("./factory add fine --from https://github.com/you/ours.git --path fine", self.said[-1])

    @unittest.skipIf(os.name == "nt", "Ctrl-C can't be sent to one group there")
    def test_ctrl_c_ends_it_and_clears_the_copy(self):
        running = subprocess.Popen([sys.executable, str(self.root / "scripts" / "cli.py"), "try", "hello", "hello", "wait"],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True,
                                   env=dict(os.environ, TMPDIR=str(self.copies)),
                                   preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
        self.addCleanup(running.stdout.close)
        self.addCleanup(running.stderr.close)
        copy = Path(running.stdout.readline().strip())
        self.assertTrue(copy.is_dir())
        os.killpg(running.pid, signal.SIGINT)
        self.assertEqual((running.wait(timeout=20), copy.exists()), (130, False))
        self.assertNotIn("Traceback", running.stderr.read())


if __name__ == "__main__":
    unittest.main()
