"""scripts/gateway.py: one way in and one way out for a caller's jobs (SPEC-007)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import gateway  # noqa: E402 (after the sys.path line above)

T0 = datetime(2026, 12, 21, 9, 0, 0)


class Gate(unittest.TestCase):
    """A gateway whose state folder is a temporary one, with a clock the test moves."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.calls = Path(tmp.name) / ".loop" / "calls"
        self.now = T0
        for patch in (mock.patch.object(gateway, "CALLS", self.calls),
                      mock.patch.object(gateway, "clock", lambda: self.now),
                      mock.patch.dict(os.environ, {}, clear=False)):
            patch.start()
            self.addCleanup(patch.stop)
        os.environ.pop("SANVIO_HOLD", None)
        os.environ.pop("SANVIO_KEEP_DAYS", None)

    def later(self, **kw):
        self.now += timedelta(**kw)

    def log(self, job="report"):
        path = self.calls / (job + ".jsonl")
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def state(self, job="report"):
        return json.loads((self.calls / (job + ".json")).read_text())

    def invoke(self, door="chat", job="report", **kw):
        return gateway.invoke("workflows", job, door, **kw)


class InvokeAndFinish(Gate):
    def test_invoke_opens_one_request_and_finish_closes_it_with_one_line(self):
        for door, request in (("chat", None), ("loop", "acme/app#12:1"), ("schedule", "report:mon 08:00:t")):
            with self.subTest(door=door):
                run = self.invoke(door, request=request)
                self.assertEqual(list(self.state()["open"]), [run])
                self.later(minutes=3)
                gateway.finish(run)
                self.assertEqual(self.state()["open"], {})
                line = self.log()[-1]
                self.assertEqual((line["run"], line["door"], line["outcome"], line["caller"]),
                                 (run, door, "done", "workflows"))
                self.assertEqual(line["minutes"], 3.0)
        self.assertEqual(len(self.log()), 3)

    def test_the_run_id_is_the_job_and_the_time(self):
        self.assertEqual(self.invoke(), "report-20261221T090000000000")

    def test_who_asked_is_kept_for_each_door(self):
        with mock.patch.object(gateway.getpass, "getuser", return_value="pat"):
            run = self.invoke()
        self.assertEqual(self.state()["open"][run]["asked_by"], "pat")
        gateway.finish(run)
        run = self.invoke("loop", request="acme/app#12:1")
        self.assertEqual(self.state()["open"][run]["asked_by"], "acme/app#12:1")
        gateway.finish(run)
        run = self.invoke("chat", parent="intake-20261221T080000000000", request="intake-x:report")
        self.assertEqual(self.state()["open"][run]["asked_by"], "intake-20261221T080000000000")

    def test_a_failed_outcome_and_fields_are_recorded(self):
        run = self.invoke()
        gateway.finish(run, "failed", {"gate": "fail"})
        self.assertEqual((self.log()[-1]["outcome"], self.log()[-1]["fields"]), ("failed", {"gate": "fail"}))

    def test_finish_refuses_an_unknown_run_and_writes_nothing(self):
        with self.assertRaisesRegex(gateway.Refused, "no open run report-1"):
            gateway.finish("report-1")
        self.assertEqual(self.log(), [])

    def test_finish_refuses_a_run_closed_twice(self):
        run = self.invoke()
        gateway.finish(run)
        with self.assertRaisesRegex(gateway.Refused, "already closed"):
            gateway.finish(run)
        self.assertEqual(len(self.log()), 1)

    def test_a_bad_job_name_or_door_is_refused_with_no_line(self):
        for job, door in (("../x", "chat"), ("Report", "chat"), ("report", "email")):
            with self.subTest(job=job, door=door), self.assertRaises(gateway.Refused):
                gateway.invoke("workflows", job, door)
        self.assertFalse(self.calls.exists() and any(self.calls.glob("*.jsonl")))


class RequestIds(Gate):
    def test_loop_and_schedule_need_a_request_id_and_write_no_line_without_one(self):
        for door in ("loop", "schedule"):
            with self.subTest(door=door), self.assertRaisesRegex(gateway.Refused, "needs a request id"):
                self.invoke(door)
        self.assertEqual(self.log(), [])

    def test_a_chat_call_gets_a_new_request_id_each_time(self):
        first = self.invoke()
        gateway.finish(first)
        self.later(seconds=1)
        second = self.invoke()
        self.assertNotEqual(self.log()[0]["request"], self.state()["open"][second]["request"])

    def test_a_duplicate_request_is_refused_naming_the_run_that_has_it(self):
        run = self.invoke("loop", request="acme/app#12:1")
        gateway.finish(run)
        self.later(minutes=1)
        with self.assertRaisesRegex(gateway.Refused, "duplicate.*" + run):
            self.invoke("loop", request="acme/app#12:1")
        line = self.log()[-1]
        self.assertEqual((line["outcome"], line["step"]), ("refused", "dedupe"))

    def test_an_open_request_is_a_duplicate_too(self):
        run = self.invoke("schedule", request="t1")
        with self.assertRaisesRegex(gateway.Refused, run):
            gateway.invoke("workflows", "report", "schedule", request="t1")

    def test_a_refused_request_can_be_retried(self):
        run = self.invoke()
        with self.assertRaises(gateway.Refused):
            self.invoke("loop", request="acme/app#12:1")
        gateway.finish(run)
        retry = self.invoke("loop", request="acme/app#12:1")
        self.assertIn(retry, self.state()["open"])


class OneRunAtATime(Gate):
    def test_a_second_run_of_the_same_job_is_refused_from_every_door(self):
        run = self.invoke("schedule", request="t1")
        for door, request in (("chat", None), ("loop", "acme/app#1:1")):
            with self.subTest(door=door), self.assertRaisesRegex(gateway.Refused, "already open.*" + run):
                self.invoke(door, request=request)
        self.assertEqual([line["step"] for line in self.log()], ["lock", "lock"])

    def test_another_job_runs_beside_it(self):
        self.invoke()
        self.assertTrue(gateway.invoke("workflows", "intake", "chat"))

    def test_a_run_past_the_timeout_is_closed_as_abandoned_and_the_new_one_starts(self):
        old = self.invoke()
        self.later(seconds=gateway.TIMEOUT + 1)
        new = self.invoke()
        self.assertEqual(list(self.state()["open"]), [new])
        line = self.log()[0]
        self.assertEqual((line["run"], line["outcome"]), (old, "abandoned"))
        with self.assertRaisesRegex(gateway.Refused, "closed as abandoned"):
            gateway.finish(old)

    def test_a_callers_timeout_is_used(self):
        self.invoke(timeout=60)
        self.later(seconds=61)
        self.invoke()
        self.assertEqual(self.log()[0]["outcome"], "abandoned")


class Policy(Gate):
    def test_the_callers_refusal_is_refused_and_recorded(self):
        def policy(job, door):
            return "it's retired" if job == "report" else None
        with self.assertRaisesRegex(gateway.Refused, "it's retired"):
            self.invoke(policy=policy)
        line = self.log()[-1]
        self.assertEqual((line["outcome"], line["step"]), ("refused", "policy"))
        self.assertEqual(self.state()["open"], {})

    def test_policy_comes_after_dedupe_and_before_the_lock(self):
        order = []
        run = self.invoke("loop", request="r1", policy=lambda j, d: order.append("policy"))
        gateway.finish(run)
        with self.assertRaises(gateway.Refused):
            self.invoke("loop", request="r1", policy=lambda j, d: order.append("policy"))
        self.assertEqual(order, ["policy"])


class Errors(Gate):
    def test_an_unexpected_error_names_the_step_and_still_records(self):
        def policy(job, door):
            raise ValueError("the secret input text")
        with self.assertRaises(gateway.Failed) as caught:
            self.invoke(policy=policy)
        self.assertIn("policy", str(caught.exception))
        self.assertNotIn("secret input", str(caught.exception))
        line = self.log()[-1]
        self.assertEqual((line["outcome"], line["step"]), ("failed", "policy"))


class Keeping(Gate):
    def finished_long_ago(self):
        run = self.invoke("loop", request="old")
        gateway.finish(run)
        self.later(days=91)
        gateway.finish(self.invoke())
        return run

    def test_finished_requests_and_lines_past_the_keep_days_are_pruned(self):
        self.finished_long_ago()
        self.assertNotIn("old", self.state()["done"])
        self.assertEqual(len(self.log()), 1)

    def test_keep_days_is_read_from_the_environment(self):
        os.environ["SANVIO_KEEP_DAYS"] = "200"
        self.finished_long_ago()
        self.assertIn("old", self.state()["done"])

    def test_nothing_is_pruned_under_a_hold(self):
        os.environ["SANVIO_HOLD"] = "on"
        self.finished_long_ago()
        self.assertIn("old", self.state()["done"])
        self.assertEqual(len(self.log()), 2)


class Command(unittest.TestCase):
    def run_gateway(self, folder, *args):
        env = dict(os.environ, SANVIO_GATEWAY_CALLS=str(folder))
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "gateway.py")] + list(args),
                              capture_output=True, text=True, env=env)

    def test_invoke_prints_the_run_and_finish_closes_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            opened = self.run_gateway(tmp, "invoke", "report", "--caller", "workflows", "--as", "chat")
            self.assertEqual(opened.returncode, 0, opened.stderr)
            run = opened.stdout.split()[1]
            self.assertTrue(opened.stdout.startswith("run report-"))
            closed = self.run_gateway(tmp, "finish", run, "--field", "gate=pass")
            self.assertEqual(closed.returncode, 0, closed.stderr)
            line = json.loads((Path(tmp) / "report.jsonl").read_text())
            self.assertEqual(line["fields"], {"gate": "pass"})

    def test_a_refusal_is_one_line_and_exit_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            done = self.run_gateway(tmp, "invoke", "report", "--caller", "workflows", "--as", "loop")
            self.assertEqual(done.returncode, 1)
            self.assertEqual(len(done.stderr.strip().splitlines()), 1)


class Core(unittest.TestCase):
    def test_the_gateway_knows_no_caller(self):
        self.assertNotIn("workflow", (ROOT / "scripts" / "gateway.py").read_text().lower())


if __name__ == "__main__":
    unittest.main()
