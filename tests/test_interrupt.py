"""Ctrl-C while the loop waits for an agent, a hook or a test ends it at once, on Windows too."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import hooks  # noqa: E402

# Presses Ctrl-C on itself while it waits for a command that takes 12 seconds, and says how long the answer took.
PRESSED = '''
import os, signal, sys, threading, time
from pathlib import Path
sys.path.insert(0, {scripts!r})
import hooks, loop

def press():
    global pressed
    time.sleep(1.5)
    pressed = time.monotonic()
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.GenerateConsoleCtrlEvent(0, 0)  # to everything in this console, which is its own
    else:
        os.kill(os.getpid(), signal.SIGINT)

if os.name == "nt":
    import ctypes
    ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)  # a parent can leave Ctrl-C turned off
signal.signal(signal.SIGINT, signal.default_int_handler)
threading.Thread(target=press, daemon=True).start()
slow = [sys.executable, "-c", "import sys, time; sys.stdin.read(); time.sleep(12)"]
root = Path({root!r})
try:
    if {what!r} == "hook":
        run = '"{{}}" -c "import time; time.sleep(12)"'.format(sys.executable)
        hooks.Runner([{{"at": "pre:x", "run": run}}], root, lambda at, subject, **told: "{{}}",
                     lambda subject: root / "hooks.txt", lambda text, subject: None).run("pre:x")
    else:
        loop.Loop(root).sh(slow, stdin="the prompt", timeout=60, which="agent")
    print("it finished instead")
except KeyboardInterrupt:
    print("{{:.1f}}".format(time.monotonic() - pressed))
'''


class CtrlC(unittest.TestCase):
    def answered(self, what):
        with tempfile.TemporaryDirectory() as tmp:
            script = PRESSED.format(scripts=str(ROOT / "scripts"), root=str(Path(tmp).resolve()), what=what)
            flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if hooks.on_windows() else {}
            done = subprocess.run([sys.executable, "-c", script], cwd=tmp, capture_output=True, text=True, timeout=60, **flags)
        self.assertRegex(done.stdout.strip(), r"^\d+\.\d$", done.stderr)
        return float(done.stdout)

    def test_it_ends_a_working_agent_at_once(self):
        self.assertLess(self.answered("agent"), 6)

    def test_it_ends_a_hook_at_once(self):
        self.assertLess(self.answered("hook"), 6)


class Finish(unittest.TestCase):
    """finish() is communicate(), so it has to pass on the input, the output and the timeout as that does."""

    def start(self, code):
        return subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)

    def test_a_slow_command_gets_all_its_input_and_gives_all_its_output(self):
        said = "a line\n" * 40_000  # more than a pipe holds
        proc = self.start("import sys, time; text = sys.stdin.read(); print('early', flush=True); time.sleep(1.5); "
                          "sys.stdout.write(text); sys.stderr.write('late')")
        self.assertEqual(hooks.finish(proc, said, timeout=30), ("early\n" + said, "late"))
        self.assertEqual(proc.returncode, 0)

    def test_a_timeout_is_the_one_asked_for(self):
        proc = self.start("import time; time.sleep(30)")
        with self.assertRaises(subprocess.TimeoutExpired) as raised:
            hooks.finish(proc, None, timeout=1.2)
        self.assertEqual(raised.exception.timeout, 1.2)
        proc.kill()
        proc.communicate()


if __name__ == "__main__":
    unittest.main()
