"""scripts/export.py, the hook that sends the loop's events (SPEC-006 REQ-008; SPEC-005 REQ-008, REQ-009)."""
import contextlib
import http.server
import importlib.util
import io
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("export", ROOT / "scripts" / "export.py")
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)

EVENT = {"v": 1, "at": "post:issue", "time": "2026-12-21T18:04:11", "repo": "acme/app", "issue": 12, "round": 2,
         "outcome": "pr", "tests": "passed", "review": "PASS", "cost_usd": 1.06, "minutes": 14.2,
         "pr": "https://example.test/pull/1", "pr_closed_at": None, "folder": "/home/me/.loop/issue-12",
         "checkout": "/home/me/checkout"}


class Export(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "logs" / "metrics.jsonl"
        self.got = []

    def run_it(self, *args, text=None):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            try:
                code = export.main(list(args), io.StringIO(json.dumps(EVENT) if text is None else text))
            except SystemExit as stop:
                code = stop.code
        return code, err.getvalue()

    def serve(self, status=204, headers=()):
        got = self.got

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                got.append((self.path, self.headers.get("Authorization"),
                            json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(status)
                for name, value in headers:
                    self.send_header(name, value)
                self.end_headers()

            def do_GET(self):
                got.append((self.path, self.headers.get("Authorization"), None))
                self.send_response(200)
                self.end_headers()

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return "http://127.0.0.1:{}".format(server.server_port)

    def test_a_file_gets_one_json_line_for_each_event(self):
        self.assertEqual(self.run_it("--file", str(self.out)), (0, ""))
        self.run_it("--file", str(self.out))
        lines = self.out.read_text().splitlines()
        self.assertEqual(len(lines), 2)
        record = json.loads(lines[0])
        self.assertEqual((record["issue"], record["outcome"], record["rounds"], record["pr"]),
                         (12, "pr", 2, "https://example.test/pull/1"))
        self.assertEqual(set(record), {"at", "time", "repo", "issue", "outcome", "rounds", "cost_usd", "cost_estimated", "minutes",
                                       "tests", "review", "pr", "pr_closed_at"})
        self.assertNotIn("/home/me", lines[0])  # no path from this machine

    def test_an_endpoint_gets_the_record_with_the_token_from_the_environment(self):
        url = self.serve()
        with mock.patch.dict(os.environ, {"EXPORT_TEST_TOKEN": "t0k"}):
            code, err = self.run_it("--url", url + "/runs", "--token-env", "EXPORT_TEST_TOKEN")
        self.assertEqual((code, err), (0, ""))
        path, token, record = self.got[0]
        self.assertEqual((path, token, record["outcome"]), ("/runs", "Bearer t0k", "pr"))

    def test_a_redirect_is_refused_so_the_token_goes_nowhere_else(self):
        url = self.serve(302, [("Location", "/elsewhere")])
        with mock.patch.dict(os.environ, {"EXPORT_TEST_TOKEN": "t0k"}):
            code, err = self.run_it("--url", url + "/runs", "--token-env", "EXPORT_TEST_TOKEN")
        self.assertEqual(code, 1)
        self.assertIn("302", err)
        self.assertEqual([path for path, _, _ in self.got], ["/runs"])

    def test_a_dead_endpoint_fails_without_naming_the_url_or_token_and_the_file_is_still_written(self):
        with mock.patch.dict(os.environ, {"EXPORT_TEST_TOKEN": "t0k"}):
            code, err = self.run_it("--file", str(self.out), "--url", "http://127.0.0.1:9/key-in-path",
                                    "--token-env", "EXPORT_TEST_TOKEN")
        self.assertEqual(code, 1)
        self.assertNotIn("key-in-path", err)
        self.assertNotIn("t0k", err)
        self.assertEqual(len(self.out.read_text().splitlines()), 1)

    def test_a_token_variable_that_isnt_set_sends_nothing(self):
        url = self.serve()
        code, err = self.run_it("--url", url, "--token-env", "EXPORT_TEST_NOT_SET")
        self.assertEqual(code, 1)
        self.assertIn("EXPORT_TEST_NOT_SET", err)
        self.assertEqual(self.got, [])

    def test_a_url_that_isnt_https_or_this_machine_is_refused(self):
        for url in ("http://example.test/runs", "ftp://example.test", "http://localhost.example.test/", "file:///x"):
            self.assertEqual(self.run_it("--url", url)[0], 2, url)
        self.assertEqual(self.run_it()[0], 2)

    def test_stdin_that_isnt_an_event_is_refused(self):
        for text in ("", "not json", "[1]"):
            self.assertEqual(self.run_it("--file", str(self.out), text=text)[0], 1, text)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
