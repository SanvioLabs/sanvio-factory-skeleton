import io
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
            code = check_setup.run(self.root, which)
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


if __name__ == "__main__":
    unittest.main()
