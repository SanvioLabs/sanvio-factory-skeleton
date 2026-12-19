import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_setup  # noqa: E402 (imported after the sys.path line above puts scripts/ on it)


class CheckSetupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        (self.root / "AGENTS.md").write_text("# Rules\n")
        (self.root / "CLAUDE.md").write_text("@AGENTS.md\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self, which=lambda tool: "/usr/bin/" + tool):
        out = io.StringIO()
        with redirect_stdout(out):
            code = check_setup.run(self.root, which, protection=lambda base: ("PASS", "protection: stand-in", None))
        return code, out.getvalue()

    def test_an_unset_hooks_path_fails_and_names_the_fix(self):
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("FAIL  hooks: core.hooksPath is not set", out)
        self.assertIn("git config core.hooksPath .githooks", out)

    def test_a_wired_clone_passes(self):
        subprocess.run(["git", "-C", str(self.root), "config", "core.hooksPath", ".githooks"], check=True)
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertNotIn("FAIL", out)

    def test_a_claude_md_without_the_import_fails(self):
        subprocess.run(["git", "-C", str(self.root), "config", "core.hooksPath", ".githooks"], check=True)
        (self.root / "CLAUDE.md").write_text("Rules are elsewhere.\n")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("FAIL  entry:", out)

    def test_missing_gh_fails(self):
        subprocess.run(["git", "-C", str(self.root), "config", "core.hooksPath", ".githooks"], check=True)
        code, out = self.run_check(which=lambda tool: None if tool == "gh" else "/usr/bin/" + tool)
        self.assertEqual(code, 1)
        self.assertIn("FAIL  tools: gh not found", out)


    def test_an_empty_test_command_warns_that_rounds_pass_on_the_review_alone(self):
        subprocess.run(["git", "-C", str(self.root), "config", "core.hooksPath", ".githooks"], check=True)
        (self.root / "loop.json").write_text(json.dumps({"test_command": ""}))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("WARN  tests: test_command is empty", out)

    def test_a_set_test_command_passes(self):
        self.assertEqual(check_setup.check_tests(self.root)[0], "PASS")

class ExtensionsTest(unittest.TestCase):
    """REQ-016: every file factory.json lists is there; a changed one is a note, a missing one a FAIL."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "scripts").mkdir()
        (self.root / "scripts" / "notes.py").write_bytes(b"notes\n")
        entry = {"source": {"repo": "https://github.com/example/tools", "path": "x", "ref": "main",
                            "commit": "a" * 40},
                 "files": {"scripts/notes.py": check_setup.extensions.digest(b"notes\n")},
                 "rows": {}, "requires": [], "packs": []}
        (self.root / "factory.json").write_text(json.dumps({"extensions": {"notes": entry}}), encoding="utf-8")

    def test_no_manifest_or_every_file_there_passes(self):
        self.assertEqual(check_setup.check_extensions(self.root)[0], "PASS")
        (self.root / "factory.json").unlink()
        self.assertEqual(check_setup.check_extensions(self.root)[0], "PASS")

    def test_a_file_changed_here_is_a_note(self):
        (self.root / "scripts" / "notes.py").write_bytes(b"mine\n")
        status, line, fix = check_setup.check_extensions(self.root)
        self.assertEqual(status, "WARN")
        self.assertIn("scripts/notes.py", line)

    def test_a_missing_file_or_a_manifest_that_isnt_sound_fails(self):
        (self.root / "scripts" / "notes.py").unlink()
        status, line, fix = check_setup.check_extensions(self.root)
        self.assertEqual(status, "FAIL")
        self.assertIn("scripts/notes.py", line)
        (self.root / "factory.json").write_text('{"extensions": {"notes": {"source": {"commit": "main"}}}}',
                                                encoding="utf-8")
        self.assertEqual(check_setup.check_extensions(self.root)[0], "FAIL")


class ProtectionTest(unittest.TestCase):
    """check_protection() asks gh what the base branch requires, through a stand-in runner."""

    def runner(self, code, out):
        calls = []

        def run(cmd):
            calls.append(cmd)
            return code, out
        run.calls = calls
        return run

    def test_a_branch_that_requires_a_pull_request_and_a_check_passes(self):
        body = json.dumps({"required_pull_request_reviews": {"required_approving_review_count": 0},
                           "required_status_checks": {"contexts": ["tests (3.9)"],
                                                      "checks": [{"context": "tests (3.9)", "app_id": 15368}]}})
        status, line, _ = check_setup.check_protection("main", self.runner(0, body))
        self.assertEqual(status, "PASS")
        self.assertIn("main requires a pull request and 1 check", line)

    def test_no_required_check_fails_because_ci_cant_block_a_merge(self):
        body = json.dumps({"required_pull_request_reviews": {"required_approving_review_count": 0},
                           "required_status_checks": None})
        status, line, fix = check_setup.check_protection("main", self.runner(0, body))
        self.assertEqual(status, "FAIL")
        self.assertIn("no required check", line)
        self.assertIn("Require status checks", fix)

    def test_no_pull_request_requirement_fails_because_a_push_skips_ci(self):
        body = json.dumps({"required_status_checks": {"contexts": [], "checks": [{"context": "tests"}]}})
        status, line, _ = check_setup.check_protection("main", self.runner(0, body))
        self.assertEqual(status, "FAIL")
        self.assertIn("doesn't require a pull request", line)

    def test_an_unprotected_branch_fails(self):
        out = json.dumps({"message": "Branch not protected", "status": "404"})
        status, line, _ = check_setup.check_protection("main", self.runner(1, out))
        self.assertEqual(status, "FAIL")
        self.assertIn("main isn't protected", line)

    def test_a_protection_that_cant_be_read_warns_and_never_passes(self):
        out = json.dumps({"message": "Not Found", "status": "404"})
        status, line, _ = check_setup.check_protection("main", self.runner(1, out))
        self.assertEqual(status, "WARN")
        self.assertIn("couldn't read", line)
        status, _, _ = check_setup.check_protection("main", self.runner(0, "not json"))
        self.assertEqual(status, "WARN")

    def test_it_asks_about_the_base_branch_of_this_repo(self):
        run = self.runner(1, "")
        check_setup.check_protection("staging", run)
        self.assertEqual(run.calls[0][:2], ["gh", "api"])
        self.assertIn("branches/staging/protection", run.calls[0][2])
        self.assertIn("{owner}/{repo}", run.calls[0][2])

if __name__ == "__main__":
    unittest.main()
