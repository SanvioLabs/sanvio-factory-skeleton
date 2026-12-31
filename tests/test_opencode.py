"""Run with: python3 -m unittest discover -s tests"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from own_repo import ours  # noqa: E402 (beside this file, however it was started)


@unittest.skipUnless(ours(), "only the skeleton's own repo is held to this")
class OpenCode(unittest.TestCase):
    def test_it_loads_every_file_claude_code_imports(self):
        imports = re.findall(r"^@(\S+)$", (ROOT / "AGENTS.md").read_text(encoding="utf-8"), re.M)
        config = json.loads((ROOT / "opencode.json").read_text(encoding="utf-8"))
        self.assertTrue(imports)
        self.assertEqual(config["instructions"], imports,
                         "OpenCode doesn't follow AGENTS.md's @ lines, so opencode.json names the same files")
        for name in imports:
            self.assertTrue((ROOT / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
