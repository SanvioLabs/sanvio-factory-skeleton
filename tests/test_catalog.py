"""Run with: python3 -m unittest discover -s tests

CATALOG.md lists everything the factory can switch on (issue #197). These checks keep it in step with
extensions/known.json and skills/, offline: an extension's own skills are written in the catalog by hand and
checked by a person when its source changes.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "CATALOG.md"
TOTALS = re.compile(r"\*\*(\d+) extensions available\. (\d+) skills in the core, (\d+) more across the "
                    r"extensions, (\d+) in all\.\*\*")
ROW = re.compile(r"^\|\s*(.+?)\s*\|")
TICKED = re.compile(r"`([^`]+)`")


def section(text, heading):
    """The lines under '## heading', up to the next '## '."""
    part = text.split("\n## {}\n".format(heading), 1)
    return part[1].split("\n## ", 1)[0] if len(part) == 2 else ""


def table_rows(block):
    """Each table row's cells, header and rule left out."""
    rows = [line for line in block.splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in row.strip().strip("|").split("|")] for row in rows[2:]]


def placed_by_extensions():
    """Skill folders an extension put in this factory, from factory.json: they're the extension's, not core."""
    path = ROOT / "factory.json"
    text = path.read_text(encoding="utf-8") if path.exists() else "{}"
    return set(re.findall(r"skills/([A-Za-z0-9._-]+)/", text))


class Catalog(unittest.TestCase):
    def setUp(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        if not readme.startswith("# Sanvio Factory Skeleton\n") or not CATALOG.exists():
            self.skipTest("this factory wrote a README of its own, or keeps no catalog")
        self.text = CATALOG.read_text(encoding="utf-8")
        self.known = json.loads((ROOT / "extensions" / "known.json").read_text(encoding="utf-8"))
        self.extensions = table_rows(section(self.text, "Extensions"))
        self.core = table_rows(section(self.text, "Core"))

    def names(self, rows):
        return [TICKED.search(row[0]).group(1) for row in rows if TICKED.search(row[0])]

    def test_the_catalog_and_known_json_name_the_same_extensions(self):
        listed = self.names(self.extensions)
        self.assertEqual(sorted(set(self.known) - set(listed)), [], "in known.json, missing from CATALOG.md: "
                         "add a row under Extensions and change the totals")
        self.assertEqual(sorted(set(listed) - set(self.known)), [], "in CATALOG.md, not in known.json")
        self.assertEqual(len(listed), len(set(listed)), "an extension has more than one row")

    def test_each_row_names_its_own_source_ref_and_add_command(self):
        for row in self.extensions:
            name = TICKED.search(row[0]).group(1)
            if name not in self.known:
                continue
            source = self.known[name]
            with self.subTest(extension=name):
                link = "{}/tree/{}/{}".format(source["repo"], source["ref"], source["path"])
                self.assertIn(link, row[3])
                self.assertIn("`{}`".format(source["ref"]), row[4])
                self.assertEqual(row[5], "`./factory add {}`".format(name))

    def test_every_core_skill_has_a_row(self):
        folders = {path.parent.name for path in (ROOT / "skills").glob("*/SKILL.md")} - placed_by_extensions()
        missing = sorted(folders - set(self.names(self.core)))
        self.assertEqual(missing, [], "a skill in skills/ has no row under Core in CATALOG.md: add one and "
                         "change the totals")

    def test_the_totals_match_the_rows(self):
        found = TOTALS.search(self.text)
        self.assertIsNotNone(found, "CATALOG.md's totals line is missing or reworded")
        extensions, core, more, total = (int(group) for group in found.groups())
        skills = sum(len(TICKED.findall(row[2])) for row in self.extensions)
        self.assertEqual((extensions, core, more, total),
                         (len(self.extensions), len(self.core), skills, len(self.core) + skills))


if __name__ == "__main__":
    unittest.main()
