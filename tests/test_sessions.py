"""Session logging: what each event becomes, what's never written, and turning it on and off."""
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
import check_setup  # noqa: E402
import logs  # noqa: E402
import loop  # noqa: E402
import sessions  # noqa: E402


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        for name in (logs.VARIABLE, sessions.IN_LOOP):
            os.environ.pop(name, None)

    def configure(self, **cfg):
        (self.root / "loop.json").write_text(json.dumps(cfg), encoding="utf-8")

    def log(self):
        path = self.root / ".loop" / "sessions.log"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def event(self, name, **more):
        sessions.record(json.dumps(dict({"hook_event_name": name, "session_id": "3f9c21ab-1111-2222",
                                         "cwd": str(self.root)}, **more)), self.root)


class Recording(Case):
    def test_each_event(self):
        self.configure(log_sessions=True, log_level="debug")
        inside = str(self.root / "docs" / "a.md")
        for name, more, want in (
            ("SessionStart", {"source": "startup", "model": "claude-x"}, "INFO 3f9c21ab START startup, claude-x"),
            ("UserPromptSubmit", {"prompt": "hello"}, "INFO 3f9c21ab ASKED a message of 5 characters"),
            ("PostToolUse", {"tool_name": "Read", "duration_ms": 1234}, "DEBUG 3f9c21ab RAN Read after 1.2s"),
            ("PostToolUse", {"tool_name": "Edit", "tool_input": {"file_path": inside}}, "INFO 3f9c21ab CHANGED docs/a.md"),
            ("PostToolUse", {"tool_name": "Write", "tool_input": {"file_path": str(self.root.parent / "x")}},
             "INFO 3f9c21ab CHANGED a file outside the factory"),
            ("PostToolUseFailure", {"tool_name": "Bash", "duration_ms": 90}, "WARN 3f9c21ab FAILED Bash after 0.1s"),
            ("PostToolUseFailure", {"tool_name": "Bash", "is_interrupt": True}, "INFO 3f9c21ab INTERRUPTED Bash"),
            ("PermissionDenied", {"tool_name": "Bash"}, "WARN 3f9c21ab REFUSED Bash"),
            ("SubagentStop", {"agent_type": "Explore"}, "DEBUG 3f9c21ab SUBAGENT Explore ended"),
            ("PreCompact", {"trigger": "auto"}, "INFO 3f9c21ab COMPACTED auto"),
            ("Stop", {"last_assistant_message": "hi"}, "INFO 3f9c21ab ANSWERED a reply of 2 characters"),
            ("StopFailure", {"error": "rate_limit"}, "ERROR 3f9c21ab NO ANSWER rate_limit"),
            ("SessionEnd", {"reason": "clear"}, "INFO 3f9c21ab END clear"),
        ):
            with self.subTest(name, **more):
                self.event(name, **more)
                self.assertEqual(self.log().splitlines()[-1].split(" ", 1)[1], want)
        self.assertEqual({e for e in sessions.EVENTS} - {"SubagentStart"},
                         {"SessionStart", "UserPromptSubmit", "PostToolUse", "PostToolUseFailure", "PermissionDenied",
                          "SubagentStop", "PreCompact", "Stop", "StopFailure", "SessionEnd"})

    def test_nobodys_words_are_written(self):
        self.configure(log_sessions=True, log_level="debug")
        secret = "hunter2 is the password"
        for name in sessions.EVENTS + ("Notification",):
            self.event(name, prompt=secret, last_assistant_message=secret, error=secret, reason=secret, source=secret,
                       model=secret, trigger=secret, agent_type=secret, tool_name=secret, tool_response=secret,
                       tool_input={"command": secret, "content": secret}, message=secret)
        self.event("PostToolUse", tool_name="Bash", tool_input={"command": secret}, tool_response=secret)
        self.event("PostToolUseFailure", tool_name="Bash", tool_input={"command": secret}, error=secret)
        self.assertNotIn("hunter2", self.log())
        self.assertNotIn("password", self.log())
        self.assertGreater(len(self.log().splitlines()), 10)

    def test_the_level_is_the_loops(self):
        self.configure(log_sessions=True, log_level="warn")
        self.event("UserPromptSubmit", prompt="x")
        self.assertEqual(self.log(), "")
        os.environ[logs.VARIABLE] = "info"
        self.event("UserPromptSubmit", prompt="x")
        self.assertIn("ASKED", self.log())

    def test_nothing_is_written_while_it_is_off_or_for_the_loops_agents(self):
        for cfg in ({}, {"log_sessions": False}, {"log_sessions": "yes"}):
            self.configure(**cfg)
            self.event("Stop")
        self.configure(log_sessions=True)
        os.environ[sessions.IN_LOOP] = "1"
        self.event("Stop")
        self.assertFalse((self.root / ".loop").exists())

    def test_the_loop_marks_its_agents_and_nothing_else(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        with contextlib.redirect_stdout(io.StringIO()):
            one = loop.Loop(self.root, dict(loop.DEFAULTS))
            ask = [sys.executable, "-c", "import os; print(os.environ.get('SANVIO_LOOP'))"]
            self.assertEqual(one.sh(ask, which="agent")[1].strip(), "1")
            self.assertEqual(one.sh(ask)[1].strip(), "None")

    def test_as_a_hook_it_is_silent_and_never_fails(self):
        for given in (b"", b"{", b"[]", b"\xff\xfe", b'{"hook_event_name": 4}'):
            with self.subTest(given):
                done = subprocess.run([sys.executable, str(ROOT / "scripts" / "sessions.py"), "hook"], input=given,
                                      capture_output=True)
                self.assertEqual((done.returncode, done.stdout, done.stderr), (0, b"", b""))


class Switching(Case):
    def settings(self):
        path = sessions.settings_file(self.root)
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def test_on_then_off_leaves_things_as_they_were(self):
        sessions.turn_on(self.root)
        self.assertEqual(sessions.is_on(self.root), (True, True))
        self.assertEqual(set(self.settings()["hooks"]), set(sessions.EVENTS))
        sessions.turn_off(self.root)
        self.assertIsNone(self.settings())
        self.assertFalse((self.root / "loop.json").exists())

    def test_what_a_person_set_is_kept(self):
        mine = {"permissions": {"allow": ["Read"]}, "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "beep"}]}]}}
        sessions.write_json(sessions.settings_file(self.root), mine)
        self.configure(base="trunk")
        sessions.turn_on(self.root)
        sessions.turn_on(self.root)  # twice adds nothing twice
        self.assertEqual(len(self.settings()["hooks"]["Stop"]), 2)
        self.assertEqual(self.settings()["permissions"], mine["permissions"])
        self.assertEqual(json.loads((self.root / "loop.json").read_text()), {"base": "trunk", "log_sessions": True})
        sessions.turn_off(self.root)
        self.assertEqual(self.settings(), mine)
        self.assertEqual(json.loads((self.root / "loop.json").read_text()), {"base": "trunk"})

    def test_session_switches_keep_other_commands_even_in_the_same_group(self):
        path = sessions.settings_file(self.root)
        script = "${CLAUDE_PROJECT_DIR}/scripts/sessions.py"
        command = {"type": "command", "command": sys.executable}
        mine = [dict(command, args=["${CLAUDE_PROJECT_DIR}/projects/web/scripts/sessions.py", "hook"]),
                dict(command, args=[script, "show"]), dict(command, args=[script, "hook", "extra"])]
        group = {"matcher": "custom", "hooks": mine}
        expected = {"permissions": {"allow": ["Read"]}, "hooks": {"Stop": [group]}}
        old = dict(command, command="old-python", args=[script, "hook"])
        sessions.write_json(path, dict(expected, hooks={"Stop": [dict(group, hooks=mine + [old])]}))
        sessions.turn_off(self.root)
        self.assertEqual(self.settings(), expected)
        sessions.turn_on(self.root)
        sessions.turn_on(self.root)
        self.assertEqual(self.settings()["hooks"]["Stop"][0], group)
        self.assertEqual(len(self.settings()["hooks"]["Stop"]), 2)
        sessions.turn_off(self.root)
        self.assertEqual(self.settings(), expected)

    def test_setup_needs_the_recorder_even_if_a_report_hook_uses_the_same_script(self):
        sessions.turn_on(self.root)
        settings = self.settings()
        settings["hooks"]["Stop"][0]["hooks"][0]["args"][-1] = "show"
        sessions.write_json(sessions.settings_file(self.root), settings)
        self.assertEqual(check_setup.check_sessions(self.root)[0], "FAIL")

    def test_a_file_it_cannot_read_is_left_alone(self):
        path = sessions.settings_file(self.root)
        path.parent.mkdir()
        for text in ("{", "[]", '{"hooks": []}'):
            path.write_text(text, encoding="utf-8")
            with self.subTest(text), self.assertRaises(sessions.Refused):
                sessions.turn_on(self.root)
            self.assertEqual(path.read_text(encoding="utf-8"), text)
            self.assertFalse((self.root / "loop.json").exists())

    def test_the_hooks_use_this_python_and_only_the_ends_are_waited_for(self):
        sessions.turn_on(self.root)
        for event, groups in self.settings()["hooks"].items():
            hook, = groups[0]["hooks"]
            self.assertEqual((hook["command"], hook["args"]),
                             (sys.executable, ["${CLAUDE_PROJECT_DIR}/scripts/sessions.py", "hook"]))
            self.assertEqual(hook.get("async", False), event not in ("SessionStart", "SessionEnd"))

    def test_the_setup_check(self):
        self.assertEqual(check_setup.check_sessions(self.root)[0], "PASS")
        self.assertIn("aren't logged", check_setup.check_sessions(self.root)[1])
        self.configure(log_sessions=True)  # a teammate turned it on, and this clone has no hooks
        found = check_setup.check_sessions(self.root)
        self.assertEqual((found[0], found[2]), ("FAIL", "./factory sessions on"))
        sessions.turn_on(self.root)
        self.assertEqual(check_setup.check_sessions(self.root)[0], "PASS")


class Reading(unittest.TestCase):
    def test_resuming_counts_each_interval_once_and_keeps_the_event_totals(self):
        text = "\n".join((
            "2026-12-24T10:00:00 INFO a START startup",
            "2026-12-24T10:01:00 INFO a ASKED",
            "2026-12-24T10:02:00 INFO b START startup",
            "2026-12-24T10:03:00 INFO a CHANGED notes.md",
            "2026-12-24T10:05:00 INFO a END exit",
            "2026-12-24T10:07:00 INFO b END exit",
            "2026-12-25T10:00:00 INFO a START resume",
            "2026-12-25T10:01:00 INFO a ASKED",
            "2026-12-25T10:02:00 INFO a CHANGED notes.md",
            "2026-12-25T10:05:00 INFO a END exit"))
        self.assertEqual(sessions.summary(text).splitlines(), [
            "2026-12-24 10:00 a  10 min, messages 2, files changed 1, warnings 0, errors 0",
            "2026-12-24 10:02 b  5 min, messages 0, files changed 0, warnings 0, errors 0"])

    def test_a_filtered_log_without_starts_cannot_supply_a_duration(self):
        text = "2026-12-24T10:00:00 WARN a FAILED\n2026-12-25T10:00:00 ERROR a NO ANSWER"
        self.assertIn("duration unknown (incomplete), messages 0, files changed 0, warnings 1, errors 1",
                      sessions.summary(text))

    def test_a_missing_end_counts_only_to_the_last_event_before_resume(self):
        text = "\n".join(("2026-12-24T10:00:00 INFO a START startup", "2026-12-24T10:02:00 INFO a ASKED",
                          "2026-12-25T10:00:00 INFO a START resume", "2026-12-25T10:05:00 INFO a END exit"))
        self.assertIn("7 min (incomplete)", sessions.summary(text))

    def test_a_line_for_each_session_newest_first(self):
        text = "\n".join((
            "2026-12-24T10:00:00 INFO aaaaaaaa START startup, x", "2026-12-24T10:01:00 INFO aaaaaaaa ASKED a message of 5 characters",
            "2026-12-24T11:00:00 INFO bbbbbbbb START startup, x", "2026-12-24T11:02:00 WARN bbbbbbbb FAILED Bash after 1.0s",
            "2026-12-24T11:03:00 INFO bbbbbbbb CHANGED a.md", "2026-12-24T11:04:00 INFO bbbbbbbb CHANGED a.md", "junk"))
        self.assertEqual(sessions.summary(text).splitlines(), [
            "2026-12-24 11:00 bbbbbbbb  4 min (incomplete), messages 0, files changed 1, warnings 1, errors 0",
            "2026-12-24 10:00 aaaaaaaa  1 min (incomplete), messages 1, files changed 0, warnings 0, errors 0"])


if __name__ == "__main__":
    unittest.main()
