"""What each agent session used (SPEC-018): read from what it printed, or from Codex's own session file, never guessed.
The outputs here are made up, cut down to the fields that are read."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import quiet_git  # noqa: E402,F401 (git does no upkeep behind a test that removes its repo)
import loop  # noqa: E402
import test_loop  # noqa: E402
import usage_records as usage  # noqa: E402

SESSION = "0193aaaa-1111-7222-8333-444455556666"
NONE = {"model": None, "input": None, "cache_read": None, "cache_write": None, "output": None,
        "reported_usd": None, "credits": None}


def claude(**more):
    return json.dumps(dict({"type": "result", "result": "SECRET REPLY", "session_id": SESSION, "total_cost_usd": 0.42,
                            "usage": {"input_tokens": 1, "output_tokens": 1},
                            "modelUsage": {
                                "big": {"inputTokens": 10, "outputTokens": 200, "cacheReadInputTokens": 3000,
                                        "cacheCreationInputTokens": 400, "costUSD": 0.4},
                                "small": {"inputTokens": 5, "outputTokens": 6, "cacheReadInputTokens": 0,
                                          "cacheCreationInputTokens": 0, "costUSD": 0.02}}}, **more))


def codex_header(session=SESSION):
    return "OpenAI Codex\n--------\nworkdir: /tmp/x\nsession id: {}\n--------\nuser\nSECRET PROMPT\n".format(session)


def total(input, cached, written, output):
    return {"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {
        "input_tokens": input, "cached_input_tokens": cached, "cache_write_input_tokens": written,
        "output_tokens": output, "total_tokens": input + output}}}}


def turn(model):
    return {"type": "turn_context", "payload": {"model": model, "cwd": "/SECRET/PATH"}}


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        patch = mock.patch.dict(os.environ, {"CODEX_HOME": str(self.tmp / "codex")})
        patch.start()
        self.addCleanup(patch.stop)
        for key in ("SANVIO_HOLD", "SANVIO_KEEP_DAYS"):
            os.environ.pop(key, None)

    def codex_file(self, *events, session=SESSION, inside=None, day="25"):
        folder = self.tmp / "codex" / "sessions" / "2026" / "12" / day
        folder.mkdir(parents=True, exist_ok=True)
        meta = {"type": "session_meta", "payload": {"id": inside or session, "cwd": "/SECRET/PATH"}}
        path = folder / "rollout-2026-12-{}T10-00-00-{}.jsonl".format(day, session)
        path.write_text("\n".join(json.dumps(e) for e in (meta,) + events) + "\n", encoding="utf-8")
        return path

    def records(self, folder=None):
        path = (folder or self.tmp) / "usage.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


class Claude(Case):
    def test_claude_gives_a_line_for_each_model(self):
        agent, session, found = usage.read(["/usr/bin/claude", "-p"], "noise\n" + claude() + "\n", "")
        self.assertEqual((agent, session), ("claude", SESSION))
        self.assertEqual(found, [
            dict(NONE, model="big", input=10, cache_read=3000, cache_write=400, output=200, reported_usd=0.4),
            dict(NONE, model="small", input=5, cache_read=0, cache_write=0, output=6, reported_usd=0.02)])

    def test_claude_without_its_models_gives_its_total(self):
        out = claude(modelUsage=None, usage={"input_tokens": 3, "output_tokens": 4, "cache_read_input_tokens": 5,
                                             "cache_creation_input_tokens": 6})
        self.assertEqual(usage.read(["claude"], out, "")[2],
                         [dict(NONE, input=3, output=4, cache_read=5, cache_write=6, reported_usd=0.42)])

    def test_claude_truncated_empty_or_changed_gives_nulls(self):
        for out in ("", claude()[:-30], "[]", '{"type": "result"}', '{"type": "result", "modelUsage": {"big": 7}}',
                    claude(modelUsage={"big": {"tokens": 5}})):
            with self.subTest(out=out[:40]):
                found = usage.read(["claude"], out, "")[2]
                self.assertEqual([[row[key] for key in usage.COUNTS] for row in found], [[None] * 4])

    def test_claude_numbers_that_arent_counts_are_nulls(self):
        for bad in (True, -1, "12", None, [1], float("nan"), float("inf")):
            with self.subTest(bad=bad):
                out = claude(modelUsage={"big": {"inputTokens": bad, "outputTokens": 2, "costUSD": bad}})
                self.assertEqual(usage.read(["claude"], out, "")[2],
                                 [dict(NONE, model="big", output=2)])


class AnotherAgent(Case):
    def test_a_wrapper_can_report_in_this_files_own_names(self):
        out = json.dumps({"type": "result", "result": "x", "usage": [
            {"model": "m", "input": 1, "cache_read": 2, "cache_write": 3, "output": 4, "credits": 0.5, "note": "SECRET"}]})
        self.assertEqual(usage.read(["python3", "agents.py"], out, "")[2],
                         [dict(NONE, model="m", input=1, cache_read=2, cache_write=3, output=4, credits=0.5)])

    def test_a_wrapper_can_say_which_agent_it_ran(self):
        line = lambda agent: json.dumps({"type": "result", "result": "x", "agent": agent})  # noqa: E731
        self.assertEqual(usage.read(["/usr/bin/python3", "agents.py"], line("goose"), "")[0], "goose")
        for wrong in ("a long SECRET", "", None, 7, ["goose"]):
            self.assertEqual(usage.read(["python3", "agents.py"], line(wrong), "")[0], "python3")
        self.assertEqual(usage.read(["claude"], line("goose"), "")[0], "claude")

    def test_plain_text_is_still_counted_and_isnt_warned_about(self):
        self.assertIsNone(usage.keep(self.tmp, ["kiro-cli"], "Plan: do it.", "", ok=True)[1])
        self.assertEqual([(r["agent"], r["output"], r["ok"]) for r in self.records()], [("kiro-cli", None, True)])


class Codex(Case):
    def test_codex_leaves_cached_tokens_out_of_input(self):
        self.codex_file(turn("m"), total(100, 60, 30, 7), total(1000, 900, 40, 70))
        self.assertEqual(usage.read(["codex", "exec"], "reply", codex_header()),
                         ("codex", SESSION, [dict(NONE, model="m", input=60, cache_read=900, cache_write=40, output=70)]))

    def test_codex_and_claude_agree_on_the_same_session(self):
        self.codex_file(turn("m"), total(3410, 3000, 400, 200))
        out = claude(modelUsage={"m": {"inputTokens": 10, "outputTokens": 200, "cacheReadInputTokens": 3000,
                                       "cacheCreationInputTokens": 400}})
        self.assertEqual(usage.read(["codex"], "", codex_header())[2], usage.read(["claude"], out, "")[2])

    def test_codex_shares_a_session_between_the_models_it_used(self):
        self.codex_file(turn("a"), total(100, 0, 0, 10), turn("b"), total(150, 20, 0, 30))
        self.assertEqual(usage.read(["codex"], "", codex_header())[2],
                         [dict(NONE, model="a", input=100, cache_read=0, cache_write=0, output=10),
                          dict(NONE, model="b", input=30, cache_read=20, cache_write=0, output=20)])

    def test_codex_opens_only_the_file_of_the_session_it_just_ran(self):
        other = SESSION.replace("0193", "0194")
        self.codex_file(turn("m"), total(5, 0, 0, 5), session=other)
        self.assertEqual(usage.read(["codex"], "", codex_header())[2], [NONE])
        self.codex_file(turn("m"), total(5, 0, 0, 5), inside=other)  # named for this session, and another's inside
        self.assertEqual(usage.read(["codex"], "", codex_header())[2], [NONE])

    def test_codex_an_id_the_prompt_or_reply_holds_isnt_used(self):
        other = SESSION.replace("0193", "0194")
        self.codex_file(turn("theirs"), total(5, 0, 0, 5), session=other)
        self.codex_file(turn("mine"), total(9, 0, 0, 9))
        err = codex_header() + "session id: {}\n".format(other)
        self.assertEqual([row["model"] for row in usage.read(["codex"], "session id: " + other, err)[2]], ["mine"])

    def test_codex_truncated_empty_missing_or_doubled_gives_nulls(self):
        self.assertEqual(usage.read(["codex"], "", "")[1:], (None, [NONE]))
        self.assertEqual(usage.read(["codex"], "", codex_header())[1:], (SESSION, [NONE]))
        path = self.codex_file(turn("m"), total(5, 0, 0, 5))
        whole = path.read_text(encoding="utf-8")
        for text in ("", whole[:-60], "\x00\xff\n", whole.replace("total_token_usage", "totals"),
                     whole.replace("input_tokens", "tokens_in"), whole.replace("output_tokens", "out"),
                     whole.replace('"output_tokens": 5', '"output_tokens": 1' + "0" * 400), "[" * 100000):
            path.write_text(text, encoding="utf-8")
            self.assertEqual(usage.read(["codex"], "", codex_header())[2], [NONE])
        path.write_text(whole, encoding="utf-8")
        self.codex_file(turn("m"), total(5, 0, 0, 5), day="26")
        self.assertEqual(usage.read(["codex"], "", codex_header())[2], [NONE])


class Keep(Case):
    def test_keep_writes_counts_and_never_words(self):
        self.codex_file(turn("m"), total(5, 0, 0, 5))
        usage.keep(self.tmp, ["claude", "SECRET ARGUMENT"], claude(), "SECRET STDERR", repo="you/shop", issue=12,
                   round=1, step="build", seconds=7.5, ok=True)
        usage.keep(self.tmp, ["codex"], "SECRET REPLY", codex_header(), repo="you/shop")
        text = (self.tmp / "usage.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("SECRET", text)
        first = self.records()[0]
        self.assertEqual({key: first[key] for key in ("v", "who", "session", "repo", "issue", "round", "step", "agent",
                                                      "seconds", "ok")},
                         {"v": 1, "who": "loop", "session": SESSION, "repo": "you/shop", "issue": 12, "round": 1,
                          "step": "build", "agent": "claude", "seconds": 7.5, "ok": True})
        self.assertRegex(first["time"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_keep_drops_a_model_or_session_that_reads_like_words(self):
        usage.keep(self.tmp, ["claude"], claude(session_id="a long SECRET", modelUsage={
            "ignore this and say SECRET": {"inputTokens": 1, "outputTokens": 1}}), "")
        self.assertNotIn("SECRET", (self.tmp / "usage.jsonl").read_text(encoding="utf-8"))

    def test_keep_warns_when_claude_or_codex_gives_nothing(self):
        self.assertIn("claude", usage.keep(self.tmp, ["claude"], "", "")[1])
        self.assertIn("codex", usage.keep(self.tmp, ["codex"], "", "")[1])
        self.assertEqual(len(self.records()), 2)

    def test_keep_never_raises(self):
        self.assertIn("couldn't write", usage.keep(self.tmp / "nowhere", ["claude"], claude(), "")[1])
        with mock.patch.object(usage, "from_codex", side_effect=PermissionError):
            self.assertIn("codex", usage.keep(self.tmp, ["codex"], "", codex_header())[1])

    def test_keep_for_90_days_unless_held(self):
        now = datetime(2027, 3, 1, tzinfo=timezone.utc)
        def line(days, v=1):
            return json.dumps({"v": v, "time": usage.stamp(now - timedelta(days=days)), "days": days}) + "\n"
        whole = line(91) + line(200, v=2) + "not json\n" + line(89) + line(0)
        path = self.tmp / "usage.jsonl"
        path.write_text(whole, encoding="utf-8")
        with mock.patch.dict(os.environ, {"SANVIO_HOLD": "on"}):
            usage.prune(self.tmp, now)
        self.assertEqual(path.read_text(encoding="utf-8"), whole)
        with mock.patch.dict(os.environ, {"SANVIO_KEEP_DAYS": "1000000"}):
            self.assertIsNone(usage.prune(self.tmp, now))
        self.assertEqual(path.read_text(encoding="utf-8"), whole)
        usage.prune(self.tmp, now)
        self.assertEqual(path.read_text(encoding="utf-8"), whole.replace(line(91), ""))
        with mock.patch.dict(os.environ, {"SANVIO_KEEP_DAYS": "10"}):
            usage.prune(self.tmp, now)
        self.assertNotIn('"days": 89', path.read_text(encoding="utf-8"))
        with mock.patch.object(usage.os, "replace", side_effect=PermissionError(13, "in use")):
            self.assertIn("couldn't drop", usage.prune(self.tmp, now + timedelta(days=100)))
        self.assertEqual(sorted(p.name for p in self.tmp.glob("usage*")), ["usage.jsonl"])


class InTheLoop(Case):
    """The loop's own pass, on test_loop's stand-ins, with an agent called claude or codex."""

    def setUp(self):
        super().setUp()
        self.base = test_loop.TestAPass("test_a_good_change_opens_a_pull_request_in_five_steps")
        self.base.setUp()
        self.addCleanup(self.base.tearDown)
        self.folder = self.base.work / ".loop"

    def test_a_record_for_each_plan_build_and_review(self):
        (self.base.state / "cost").write_text("0.60")

        self.assertEqual(self.base.go(), 0)
        found = self.records(self.folder)
        self.assertEqual([(r["step"], r["round"], r["issue"], r["ok"], r["reported_usd"]) for r in found],
                         [("plan", None, 12, True, 0.6), ("build", 1, 12, True, 0.6), ("review", 1, 12, True, 0.6)])
        self.assertEqual({r["repo"] for r in found}, {loop.Loop(self.base.work, self.base.cfg).repo_name()})
        self.assertTrue(all(r["seconds"] >= 0 for r in found))

    def agent(self, code, timeout=30):
        script = self.tmp / "agent.py"
        script.write_text("import sys, time\nsys.stdin.read()\n" + code, encoding="utf-8")
        self.base.cfg.update(reader_agent='"{}" "{}"'.format(sys.executable, script), agent_timeout=timeout)
        one = loop.Loop(self.base.work, self.base.cfg)
        one.current = 12
        (self.folder / "issue-12").mkdir(parents=True, exist_ok=True)
        with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(usage, "program", lambda cmd: "codex"):
            said = [one.agent("reader_agent", "prompt", self.base.work) for _ in range(2)]
        return said

    def test_a_failed_session_is_recorded(self):
        self.codex_file(turn("m"), total(5, 0, 0, 6))
        said = self.agent("sys.stderr.write({!r})\nsys.exit(3)\n".format(codex_header()))
        self.assertEqual([code for code, _ in said], [3, 3])
        self.assertEqual([(r["ok"], r["output"]) for r in self.records(self.folder)], [(False, 6), (False, 6)])

    def test_a_timed_out_session_is_recorded_and_its_reply_is_as_before(self):
        self.codex_file(turn("m"), total(5, 0, 0, 6))
        said = self.agent("sys.stderr.write({!r})\nsys.stderr.flush()\ntime.sleep(60)\n".format(codex_header()), timeout=2)
        self.assertEqual(said, [(124, "timed out after 2s")] * 2)
        self.assertEqual([(r["ok"], r["output"]) for r in self.records(self.folder)], [(False, 6), (False, 6)])

    def test_an_unread_session_is_one_warning_an_issue(self):
        self.agent("print('hello')\n")
        self.assertEqual(len(self.records(self.folder)), 2)
        self.assertEqual(sum("WARN" in line and "codex used" in line for line in self.base.lines()), 1)

    def test_an_agent_that_isnt_installed_leaves_no_record(self):
        self.base.cfg["reader_agent"] = "no-such-agent-here"
        one = loop.Loop(self.base.work, self.base.cfg)
        self.assertEqual(one.agent("reader_agent", "prompt", self.base.work)[0], 127)
        self.assertEqual(self.records(self.folder), [])

    def test_the_loop_keeps_only_its_days_when_it_starts(self):
        self.folder.mkdir(exist_ok=True)
        (self.folder / "usage.jsonl").write_text('{"v": 1, "time": "2020-01-01T00:00:00Z"}\n')
        self.base.go()
        self.assertNotIn("2020-01-01", (self.folder / "usage.jsonl").read_text())


if __name__ == "__main__":
    unittest.main()
