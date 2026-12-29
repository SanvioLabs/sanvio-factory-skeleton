"""Run the real command against small independent fixtures."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class Workers(unittest.TestCase):
    def run_cases(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "tests"
            folder.mkdir()
            (folder / "test_sample.py").write_text("import os, unittest\nclass Example(unittest.TestCase):\n"
                                                  "    def test_one(self): pass\n" + body)
            return subprocess.run([sys.executable, str(Path(__file__).with_name("parallel.py")), "2"],
                                  cwd=tmp, capture_output=True, text=True, timeout=30)

    def test_preserves_skips_and_reports_total(self):
        done = self.run_cases("    def test_two(self): self.skipTest('platform')\n")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("test_two: platform", done.stderr)
        self.assertIn("Ran 2 tests", done.stderr)
        self.assertIn("OK (skipped=1)", done.stderr)

    def test_failures_and_missing_results_cannot_pass(self):
        for case, message in [("self.fail('regression')", "AssertionError: regression"),
                              ("os._exit(0)", "incomplete results"), ("os._exit(7)", "exit 7")]:
            with self.subTest(case):
                done = self.run_cases(f"    def test_two(self): {case}\n")
                self.assertNotEqual(done.returncode, 0)
                self.assertIn(message, done.stderr)

    def test_duplicate_inventory_is_rejected(self):
        done = self.run_cases("def load_tests(loader, tests, pattern): return unittest.TestSuite([tests, tests])\n")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("duplicate test inventory", done.stderr)
