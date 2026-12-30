"""Run with: python3 -m unittest discover -s tests

./factory and factory.cmd, the one command a person types (SPEC-009). The launchers run for real, in a temporary
factory whose scripts say what reached them, and on Windows in each shell a person might have.
"""
import contextlib
import io
import json
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import cli  # noqa: E402
import extensions as ext  # noqa: E402
import hooks  # noqa: E402

WINDOWS = os.name == "nt"
SHA = "a" * 40
# Says what reached it. "in" reads standard input, "wait" waits to be interrupted, and it exits with 7.
ECHO = '''import argparse, json, os, sys, time
if "wait" in sys.argv:
    print("waiting", flush=True)
    time.sleep(30)
if "-h" in sys.argv:
    argparse.ArgumentParser().parse_args()
print(json.dumps({"args": sys.argv[1:], "cwd": os.path.realpath(os.getcwd()), "main": __name__, "file": __file__,
                  "in": sys.stdin.read() if "in" in sys.argv else None}))
sys.exit(7)
'''
NOTES = {"script": "scripts/notes.py", "help": "Take notes"}


def entry(commands=None, files=("scripts/notes.py",)):
    found = {"source": {"repo": "https://github.com/example/tools", "path": "notes", "ref": "main", "commit": SHA},
             "files": dict.fromkeys(files, "0" * 64), "rows": {}, "requires": [], "packs": []}
    if commands is not None:
        found["commands"] = commands
    return found


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "my factory"  # a space, as a person's own folder may have
        (self.root / "scripts").mkdir(parents=True)
        (self.root / "extensions").mkdir()
        for name in ("factory", "factory.cmd", "scripts/cli.py", "scripts/extensions.py"):
            shutil.copy(str(ROOT / name), str(self.root / name))
        for name in ("loop.py", "check_setup.py", "sessions.py", "notes.py"):
            (self.root / "scripts" / name).write_text(ECHO, encoding="utf-8")
        self.known({"voice": ["talk"], "azure-devops": []})
        self.manifest({"notes": entry({"notes": NOTES})})

    def known(self, commands):
        self.write("extensions/known.json", {name: {"repo": "x", "path": name, "commands": found}
                                             for name, found in commands.items()})

    def manifest(self, extensions):
        self.write("factory.json", {"extensions": extensions})

    def write(self, name, what):
        (self.root / name).write_text(json.dumps(what), encoding="utf-8")

    def launch(self, *args, cwd=None, given="", env=None, path=None):
        """The launcher this system uses, run for real."""
        path = path or self.root / ("factory.cmd" if WINDOWS else "factory")
        return subprocess.run([str(path)] + list(args), cwd=str(cwd or self.root), input=given, env=env,
                              capture_output=True, text=True, encoding="utf-8", timeout=60)

    def ask(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = cli.main(list(args), self.root)
        return code, out.getvalue()


class Running(Case):
    def test_what_is_typed_reaches_the_script_and_its_answer_comes_back(self):
        args = ["two words", "in", "100%", "a)b", "--flag=x"] + ([] if WINDOWS else ["", 'say "hi"', "a&b", "a|b", "$HOME", "*"])
        below = self.root / "scripts"
        for command, takes_it in (("run", True), ("stop", True), ("check", False), ("sessions", False), ("notes", False)):
            with self.subTest(command):
                done = self.launch(command, *args, cwd=below, given="hello\n")
                self.assertEqual(done.returncode, 7, done.stderr)
                found = json.loads(done.stdout)
                self.assertEqual(found["args"], ([command] if takes_it else []) + args)
                self.assertEqual(found["cwd"], os.path.realpath(str(below)))
                self.assertEqual((found["in"], found["main"]), ("hello\n", "__main__"))
                self.assertTrue(Path(found["file"]).is_file())

    def test_the_four_extension_commands_run_extensions_py(self):
        for command in ("add", "update", "remove", "list"):
            self.assertEqual(cli.CORE[command][:2], ("extensions.py", True))
        done = self.launch("list")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("notes\thttps://github.com/example/tools", done.stdout)

    def test_usage_names_what_was_typed(self):
        self.assertIn("usage: factory notes", self.launch("notes", "-h").stdout)
        by_path = subprocess.run([sys.executable, str(self.root / "scripts" / "notes.py"), "-h"], capture_output=True, text=True)
        self.assertIn("usage: notes.py", by_path.stdout)
        for command, (script, takes_it, _) in cli.CORE.items():
            with self.subTest(command):
                here = [sys.executable, str(ROOT / "scripts" / "cli.py"), command, "--help"]
                self.assertIn("usage: factory " + command, subprocess.run(here, capture_output=True, text=True).stdout)
                there = [sys.executable, str(ROOT / "scripts" / script)] + ([command] if takes_it else []) + ["--help"]
                said = subprocess.run(there, capture_output=True, text=True).stdout
                self.assertIn("usage: " + script, said)
                self.assertNotIn("PASS", said)  # check --help checks nothing

    @unittest.skipIf(WINDOWS, "Ctrl-C can't be sent to one process there")
    def test_ctrl_c_reaches_the_script_and_leaves_no_traceback(self):
        running = subprocess.Popen([str(self.root / "factory"), "notes", "wait"], stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True,
                                   # A shell starts a job in the background with Ctrl-C ignored, these tests too.
                                   preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
        self.addCleanup(running.stdout.close)
        self.addCleanup(running.stderr.close)
        self.assertEqual(running.stdout.readline(), "waiting\n")
        running.send_signal(signal.SIGINT)
        self.assertEqual(running.communicate(timeout=20)[1], "")
        self.assertEqual(running.returncode, 130)

    @unittest.skipIf(WINDOWS, "a link needs a right most Windows users don't have")
    def test_it_works_through_a_link(self):
        first, second = self.root.parent / "bin" / "factory", self.root.parent / "bin" / "f"
        first.parent.mkdir()
        first.symlink_to(self.root / "factory")
        second.symlink_to("factory")  # a link to a link, by a relative path
        self.assertEqual(self.launch("notes", path=second, cwd=first.parent).returncode, 7)

    @unittest.skipIf(WINDOWS, "its stand-in Pythons are shell scripts")
    def test_an_old_python_is_passed_over_and_none_at_all_is_said(self):
        tools = self.root.parent / "tools"
        tools.mkdir()
        for name in ("dirname", "readlink"):
            (tools / name).symlink_to(shutil.which(name))
        for name in ("python3", "py"):
            (tools / name).write_text("#!/bin/sh\nexit 1\n")  # what the version question gets from an old one
            (tools / name).chmod(0o755)
        done = self.launch("notes", env={"PATH": str(tools)})
        self.assertEqual((done.returncode, done.stderr),
                         (2, "factory: needs Python 3.9 or newer, and found none on PATH\n"))
        (tools / "python").write_text('#!/bin/sh\nexec "{}" "$@"\n'.format(sys.executable))
        (tools / "python").chmod(0o755)
        self.assertEqual(self.launch("notes", env={"PATH": str(tools)}).returncode, 7)

    def test_it_adds_little(self):
        def middle(command):
            times = []
            for _ in range(10):
                began = time.perf_counter()
                subprocess.run(command, capture_output=True, cwd=str(self.root))
                times.append(time.perf_counter() - began)
            return statistics.median(times)
        launcher = str(self.root / ("factory.cmd" if WINDOWS else "factory"))
        added = middle([launcher, "run"]) - middle([sys.executable, "scripts/loop.py", "run"])
        print("the launcher adds {:.0f} ms".format(added * 1000), file=sys.stderr)
        self.assertLess(added, 0.5)  # a slow runner's room; SPEC-009 NFR-002 is read from the line above

    def test_the_files_are_kept_as_each_system_needs_them(self):
        listed = subprocess.run(["git", "ls-files", "-s", "factory"], cwd=str(ROOT), capture_output=True, text=True).stdout
        if listed:  # a copy of the files with no git history has nothing to read
            self.assertTrue(listed.startswith("100755"), listed)
        self.assertNotIn(b"\r", (ROOT / "factory").read_bytes())
        batch = (ROOT / "factory.cmd").read_bytes()
        self.assertEqual(batch.count(b"\n"), batch.count(b"\r\n"))


@unittest.skipUnless(WINDOWS, "each shell a person might have on Windows")
class WindowsShells(Case):
    def typed(self, shell, line):
        """What the script got from a line typed in shell, and everything shown."""
        run = {"cmd": ["cmd", "/d", "/q"], "bash": None}.get(shell, [shell, "-NoProfile", "-NonInteractive", "-Command", "-"])
        if shell == "bash":
            git = shutil.which("git")
            found = [p / "bin" / "bash.exe" for p in Path(git).resolve().parents if (p / "bin" / "bash.exe").is_file()] if git else []
            run = [str(found[0])] if found else None
        if run is None or not shutil.which(run[0]):
            self.skipTest("no " + shell)
        done = subprocess.run(run, input=line + "\n", cwd=str(self.root), capture_output=True, text=True, timeout=90,
                              encoding="utf-8", errors="replace",
                              env=hooks.shell_env())  # a person's shell doesn't have what importing hooks sets here
        got = re.search(r'\{"args".*\}', done.stdout)
        return json.loads(got.group(0))["args"] if got else None, done.stdout + done.stderr

    def test_every_shell_runs_it(self):
        for shell, command, code in (("pwsh", "./factory", "$LASTEXITCODE"), ("powershell", "./factory", "$LASTEXITCODE"),
                                     ("cmd", "factory", "%errorlevel%"), ("cmd", ".\\factory", "%errorlevel%"),
                                     ("bash", "./factory", "$?")):
            with self.subTest(shell=shell, command=command):
                got, said = self.typed(shell, '{} notes "two words" "100%" "a)b"\necho "code {}"'.format(command, code))
                self.assertEqual(got, ["two words", "100%", "a)b"], said)
                self.assertIn("code 7", said)

    def test_what_powershell_cannot_pass_through_a_cmd_file(self):
        """The limits SPEC-009 lists. One of these failing means Windows changed, and the guides can say less."""
        for shell in ("pwsh", "powershell"):
            for typed, got in (("a b & c", ["a b & c"]), ("a=1&b=2", ["a=1"]), ("a|b", None), ("a^b", ["ab"])):
                with self.subTest(shell=shell, typed=typed):
                    self.assertEqual(self.typed(shell, "./factory notes '{}'".format(typed))[0], got)

    def test_the_python_script_takes_them_all(self):
        for shell in ("pwsh", "powershell"):
            with self.subTest(shell):
                got, said = self.typed(shell, "python scripts\\notes.py 'https://x.example/r?a=1&b=2' 'a|b' 'a^b'")
                self.assertEqual(got, ["https://x.example/r?a=1&b=2", "a|b", "a^b"], said)


class Finding(Case):
    def test_it_lists_what_can_be_run(self):
        for asked in ([], ["help"], ["--help"], ["-h"]):
            with self.subTest(asked):
                code, said = self.ask(*asked)
                self.assertEqual(code, 0)
                for name in list(cli.CORE) + ["notes"]:
                    self.assertRegex(said, r"(?m)^  {} +\S".format(name))
                self.assertIn("Extensions you can add: azure-devops, voice\n", said)

    def test_with_no_extension_on_or_no_manifest_the_core_is_listed(self):
        self.manifest({})
        self.assertNotIn("From your extensions", self.ask()[1])
        (self.root / "factory.json").unlink()
        self.assertIn("  run ", self.ask()[1])

    def test_a_command_whose_extension_is_off_says_how_to_turn_it_on(self):
        for typed in ("talk", "voice"):
            code, said = self.ask(typed)
            self.assertEqual(code, 2)
            self.assertIn("./factory add voice", said)

    def test_one_added_before_it_had_a_command_says_how_to_update_it(self):
        self.manifest({"voice": entry()})
        self.assertIn("./factory update voice", self.ask("talk")[1])
        self.assertIn("./factory talk", self.ask("voice")[1])
        self.manifest({"azure-devops": entry()})
        self.assertIn("no command to run", self.ask("azure-devops")[1])

    def test_a_name_nothing_has(self):
        code, said = self.ask("nots")
        self.assertEqual(code, 2)
        self.assertIn("Did you mean notes?", said)
        self.assertNotIn("Did you mean", self.ask("zzzzzz")[1])
        self.assertEqual(self.ask("loop.py")[0], 2)  # a file in scripts/ is never run for its name

    def test_a_manifest_pointed_elsewhere_runs_nothing_and_leaves_the_core_working(self):
        for script in ("../../x.py", "/tmp/x.py", "scripts/loop.py", "scripts/other.py", "C:\\x.py"):
            with self.subTest(script):
                self.manifest({"notes": entry({"notes": dict(NOTES, script=script)})})
                code, said = self.ask("notes")
                self.assertEqual(code, 2)
                self.assertIn("notes", said)
                self.assertEqual(self.launch("run").returncode, 7)
                self.assertIn("aren't shown", self.ask()[1])

    def test_a_script_that_has_gone_is_said_plainly(self):
        (self.root / "scripts" / "notes.py").unlink()
        self.assertIn("scripts/notes.py is missing", self.ask("notes")[1])


# Where a guide or a message may still name a script that has a command (SPEC-009 AC-011).
MACHINE = {
    "README.md": [r"^sbx exec "],  # run by the container, not typed at the factory
    "skills/": [r"."],  # steps the agent runs itself: permission rules already name these paths
    ".devcontainer/": [r"."],
}


class Guides(unittest.TestCase):
    def test_install_uses_the_selected_source_before_creating_a_factory(self):
        guide = (ROOT / "INSTALL.md").read_text(encoding="utf-8")
        create = guide.split("## 3. ", 1)[1].split("## 4. ", 1)[0]
        repo = "https://github.com/SanvioLabs/sanvio-factory-skeleton.git"
        self.assertIn("git clone -b main " + repo, create)
        self.assertIn("git clone -b staging " + repo + " <path>\ncd <path>\ngit switch -c main", create)
        before_create = create.split("gh repo create", 1)[0]
        self.assertIn("`INSTALL.md`", before_create)
        self.assertIn("`factory`", before_create)
        projects = guide.split("## 6. ", 1)[1].split("## 7. ", 1)[0]
        commands = [line for line in projects.splitlines() if line.startswith("./factory add projects")]
        self.assertCountEqual(commands, ["./factory add projects" + ref + dry
                                         for ref in ("", " --ref staging") for dry in (" --dry-run", "")])

    def test_install_and_start_here_offer_matching_archives_and_guides(self):
        guide = (ROOT / "INSTALL.md").read_text(encoding="utf-8")
        start = (ROOT / "docs/start-here.md").read_text(encoding="utf-8")
        offline = guide.split("## Without GitHub", 1)[1]
        for ref in ("main", "staging"):
            self.assertIn("/refs/heads/" + ref + ".zip", offline)
            self.assertIn("/" + ref + "/INSTALL.md", start)
        self.assertIn("skills/orientation/SKILL.md", offline)

    def test_a_person_is_told_the_command_and_not_the_file(self):
        scripts = {script for script, _, _ in cli.CORE.values()}
        named = re.compile(r"(?:python3?|py -3) scripts[/\\]({})|`scripts/({}) [a-z]".format(
            *["|".join(re.escape(s) for s in sorted(scripts))] * 2))
        tracked = subprocess.run(["git", "ls-files"], cwd=str(ROOT), capture_output=True, text=True).stdout.split("\n")
        on = json.loads((ROOT / "factory.json").read_text(encoding="utf-8"))["extensions"].values()
        theirs = {path for entry in on for path in entry["files"]}  # an extension's guide may name the script an older factory has
        for name in tracked:
            if name in theirs or not name.endswith((".md", ".py")) or name.startswith(("docs/specs/", "tests/")) or name in (
                    "CHANGELOG.md", "scripts/loop.py"):  # its own usage line, which names it
                continue
            excused = [p for where, found in MACHINE.items() if name.startswith(where) for p in found]
            for number, line in enumerate((ROOT / name).read_text(encoding="utf-8").splitlines(), 1):
                if named.search(line) and not any(re.search(p, line) for p in excused):
                    self.fail("{}:{} names a script that has a command: {}".format(name, number, line.strip()))


if __name__ == "__main__":
    unittest.main()
