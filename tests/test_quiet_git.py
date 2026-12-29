"""Run with: python3 -m unittest discover -s tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quiet_git  # noqa: E402 (what's tested: git's own upkeep is off for every test)


class QuietGitTest(unittest.TestCase):
    def test_a_commit_a_push_and_a_fetch_leave_nothing_of_gits_running(self):
        """With 130 new files git would repack behind the test's back. Its own trace says what it started."""
        with tempfile.TemporaryDirectory() as tmp:
            work, origin, trace = Path(tmp) / "work", Path(tmp) / "origin.git", Path(tmp) / "trace"
            trace.mkdir()

            def git(*args):
                subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(args),
                               cwd=str(work), check=True, capture_output=True,
                               env=dict(os.environ, GIT_TRACE2_EVENT=str(trace)))
            work.mkdir()
            git("init", "-q", "-b", "main")
            git("init", "-q", "--bare", "-b", "main", str(origin))
            for number in range(130):
                (work / str(number)).write_text(str(number))
            git("add", "-A")
            git("commit", "-qm", "many")
            git("push", "-q", str(origin), "main")
            git("fetch", "-q", str(origin), "main")
            started = [json.loads(line)["argv"] for path in trace.iterdir()
                       for line in path.read_text(encoding="utf-8").splitlines() if '"event":"start"' in line]
            self.assertTrue(any("receive-pack" in " ".join(argv) for argv in started), started)  # the trace works
            upkeep = [argv for argv in started if {"maintenance", "gc", "repack"} & set(argv[1:3])]
            self.assertEqual(upkeep, [])

    def test_your_own_config_is_still_read(self):
        self.assertIn("[include]", quiet_git.config.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            own = Path(tmp) / "own"
            own.write_text("[user]\n\tname = Someone\n", encoding="utf-8")
            env = dict(os.environ, GIT_CONFIG_GLOBAL=str(own))
            here = str(Path(__file__).resolve().parent)
            said = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import quiet_git, "
                                   "subprocess; subprocess.run(['git', 'config', '--global', '--includes', 'user.name'])",
                                   here], env=env, cwd=tmp, capture_output=True, text=True).stdout
            self.assertEqual(said.strip(), "Someone")


if __name__ == "__main__":
    unittest.main()
