"""Run with: python3 -m unittest discover -s tests

scripts/extensions.py turns an extension on, updates it and takes it out, each as a pull request (SPEC-003).
These are its plans, worked out from the manifest, the source's files and the factory's files alone, so every
refusal and every adapted-file decision is checked here without git.
"""
import contextlib
import email.message
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
import urllib.response
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import quiet_git  # noqa: E402,F401 (git does no upkeep behind a test that removes its repo)
import extensions as ext  # noqa: E402

SHA = "a" * 40
SHA2 = "b" * 40
SOURCE = {"repo": "https://github.com/example/tools", "path": "extensions/notes", "ref": "main", "commit": SHA}
AGENTS = (b"# How to work\n\n## Skills\n\n| Skill | Use when |\n|---|---|\n| `learn` | a mistake |\n\n"
          b"## Agents\n\n| Agent | Does |\n|---|---|\n| `reviewer` | reads |\n")
README = b"# Scripts\n\n| Script | Does |\n|---|---|\n| `loop.py` | the loop |\n"
CORE = {"AGENTS.md": AGENTS, "scripts/README.md": README, "scripts/loop.py": b"loop\n", "factory.json":
        b'{\n  "extensions": {}\n}\n'}


def extension(**changes):
    """An extension.json as a dict: a script, a skill and two rows."""
    found = {"name": "notes", "description": "Takes notes",
             "files": [{"from": "scripts/notes.py", "to": "scripts/notes.py"},
                       {"from": "skills/notes/SKILL.md", "to": "skills/notes/SKILL.md"}],
             "rows": {"AGENTS.md#Skills": ["| `notes` | taking notes |"],
                      "scripts/README.md": ["| `notes.py` | notes |"]},
             "requires": [], "setup": ["Make the notes/ folder"]}
    found.update(changes)
    return found


FILES = {"scripts/notes.py": b"print('notes')\n", "skills/notes/SKILL.md": b"# Notes\n"}


def empty():
    return ext.read_manifest(CORE["factory.json"].decode())


def added():
    """(the manifest with notes on, the factory with its files and rows in)."""
    plan = ext.plan_add(empty(), extension(), SOURCE, FILES, dict(CORE))
    return plan.manifest, applied(dict(CORE), plan)


def applied(tree, plan):
    """tree with plan's writes, deletes and rows done, as the pull request would leave it."""
    tree = dict(tree)
    for path, data in plan.writes.items():
        tree[path] = data
    for path in plan.deletes:
        tree.pop(path, None)
    for target, rows in plan.rows_remove.items():
        path = target.split("#")[0]
        tree[path] = ext.remove_rows(tree[path].decode(), rows).encode()
    for target, rows in plan.rows_add.items():
        path, _, heading = target.partition("#")
        tree[path] = ext.add_rows(tree[path].decode(), rows, heading or None).encode()
    tree["factory.json"] = ext.write_manifest(plan.manifest).encode()
    return tree


class Manifest(unittest.TestCase):
    def test_the_factorys_manifest_is_sound_and_written_canonically(self):
        # Sound and canonical, not empty: once a factory turns an extension on, this file lists it (seen live,
        # 2026-12-19, when the sandbox's add workflows PR failed this test).
        text = (ROOT / "factory.json").read_text(encoding="utf-8")
        self.assertEqual(ext.write_manifest(ext.read_manifest(text)), text)

    def test_an_empty_manifest_is_written_as_the_skeleton_ships_it(self):
        self.assertEqual(ext.write_manifest({"extensions": {}}), '{\n  "extensions": {}\n}\n')

    def test_canonical_form_sorts_keys_indents_two_and_ends_in_a_newline(self):
        text = ext.write_manifest({"extensions": {"b": {"z": 1, "a": 2}, "a": {}}})
        self.assertEqual(text, '{\n  "extensions": {\n    "a": {},\n    "b": {\n      "a": 2,\n      "z": 1\n'
                               '    }\n  }\n}\n')

    def test_the_readme_says_what_each_known_extension_does(self):
        known = json.loads((ROOT / "extensions" / "known.json").read_text(encoding="utf-8"))
        said = (ROOT / "README.md").read_text(encoding="utf-8").split("extensions are listed so far.")
        if len(said) == 1 and not said[0].startswith("# Sanvio Factory Skeleton\n"):
            self.skipTest("this factory wrote a README of its own")
        listed = said[1].split("known.json")[0]
        self.assertEqual([name for name in known if "`{}`".format(name) not in listed], [])

    def test_known_sources_name_only_public_sanvio_repos(self):
        known = json.loads((ROOT / "extensions" / "known.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(known), ["agents", "aws-code-review", "aws-well-architected-review", "azure-devops",
                                         "discovery", "evals", "findings", "jira", "monitor", "open-factory", "pqc",
                                         "projects", "review-replies", "security-review", "tickets", "usage",
                                         "voice", "workflows"])
        public = dict.fromkeys(known, "https://github.com/SanvioLabs/sanvio-factory-extensions")
        public["workflows"] = "https://github.com/SanvioLabs/sanvio-factory"
        for name, source in known.items():
            self.assertEqual(source["repo"], public[name], name)
            ext.check_source(dict(source, commit=SHA))
        text = (ROOT / "extensions" / "known.json").read_text(encoding="utf-8")
        self.assertEqual(text.count("SanvioLabs/"), len(known))

    def test_a_pin_that_isnt_a_full_commit_is_refused(self):
        for commit in ("main", "v1.2.0", "abc1234", "^1", SHA.upper(), "", None):
            with self.subTest(commit=commit), self.assertRaises(ext.Refused):
                ext.check_source(dict(SOURCE, commit=commit))

    def test_a_source_that_isnt_https_or_carries_a_credential_is_refused(self):
        for repo in ("http://github.com/x/y", "git@github.com:x/y", "https://user@github.com/x/y",
                     "https://user:pw@github.com/x/y", "file:///tmp/x", "https://github.com/x/y\nz", ""):
            with self.subTest(repo=repo), self.assertRaises(ext.Refused) as caught:
                ext.check_source(dict(SOURCE, repo=repo))
            self.assertNotIn("pw", str(caught.exception))

    def test_a_pack_names_its_folder_after_the_urls_own_slashes(self):
        self.assertEqual(ext.split_pack("https://github.com/x/y//examples/workflows"),
                         ("https://github.com/x/y", "examples/workflows"))
        self.assertEqual(ext.split_pack("https://github.com/x/y"), ("https://github.com/x/y", ""))

    def test_a_bad_repo_is_refused_before_git_is_asked_anything(self):
        with mock.patch.object(ext, "git", side_effect=AssertionError("git ran")):
            for repo in ("ext::sh -c touch% /tmp/x", "--upload-pack=touch /tmp/x", "ssh://host/x"):
                with self.subTest(repo=repo), self.assertRaises(ext.Refused):
                    ext.resolve(repo, "main")

    def test_a_file_url_is_taken_only_where_a_test_allows_it(self):
        url = Path(tempfile.gettempdir()).as_uri()
        ext.check_source(dict(SOURCE, repo=url), allow_file=True)
        with self.assertRaises(ext.Refused):
            ext.check_source(dict(SOURCE, repo=url))

    def test_a_manifest_naming_a_branch_pin_is_refused_with_the_entry_named(self):
        entry = {"source": dict(SOURCE, commit="main"), "files": {}, "rows": {}, "requires": [], "packs": []}
        with self.assertRaises(ext.Refused) as caught:
            ext.read_manifest(json.dumps({"extensions": {"notes": entry}}))
        self.assertIn("notes", str(caught.exception))

    def test_an_extension_json_missing_a_field_or_naming_a_bad_one_is_refused(self):
        for bad in (dict(extension(), name="Not A Name"), {k: v for k, v in extension().items() if k != "files"},
                    extension(files=[{"from": "a"}]), extension(rows={"AGENTS.md": ["no pipe"]}),
                    extension(rows={"AGENTS.md": ["| two |\n| rows |"]}), extension(requires="notes"),
                    extension(setup=[3])):
            with self.subTest(bad=bad), self.assertRaises(ext.Refused):
                ext.read_extension(json.dumps(bad))
        self.assertEqual(ext.read_extension(json.dumps(extension()))["name"], "notes")


class Paths(unittest.TestCase):
    def test_a_path_in_an_allowed_folder_is_taken_as_it_is(self):
        for path in ("scripts/notes.py", "skills/notes/SKILL.md", "examples/workflows/x/README.md", "docs/a.md",
                     "tests/test_notes.py", "agents/a.md", "steering/s.md", "gates/g.py"):
            self.assertEqual(ext.check_to(path), path)
        self.assertEqual(ext.check_to("workflows/x/workflow.json", packs_into=("workflows",)),
                         "workflows/x/workflow.json")

    def test_a_path_outside_the_allowed_folders_or_escaping_them_is_refused(self):
        for path in ("/etc/passwd", "../x", "scripts/../../x", "scripts/../AGENTS.md", "README.md", ".github/x.yml",
                     ".githooks/pre-commit", "company/COMPANY.md", "projects/x", "workflows/x", "C:/x", "scripts\\x",
                     "scripts/", "scripts", "scripts//x", "scripts/./x", ""):
            with self.subTest(path=path), self.assertRaises(ext.Refused):
                ext.check_to(path)

    def test_a_core_file_is_refused_even_in_an_allowed_folder(self):
        for path in ("scripts/loop.py", "scripts/check_setup.py", "scripts/extensions.py", "scripts/README.md",
                     "skills/README.md", "tests/test_loop.py", "tests/test_extensions.py"):
            with self.subTest(path=path), self.assertRaises(ext.Refused):
                ext.check_to(path)

    @unittest.skipIf(os.name == "nt", "making a symlink needs a privilege on Windows")
    def test_a_symlink_already_in_the_factory_cant_redirect_a_write(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as away:
            os.symlink(away, os.path.join(tmp, "docs"))
            with self.assertRaises(ext.Refused):
                ext.Disk(tmp).get("docs/a.md")


class Hashes(unittest.TestCase):
    def test_a_crlf_copy_hashes_the_same_as_the_original(self):
        self.assertEqual(ext.digest(b"a\nb\n"), ext.digest(b"a\r\nb\r\n"))
        self.assertNotEqual(ext.digest(b"a\nb\n"), ext.digest(b"a\nc\n"))

    def test_adapted_means_present_with_another_hash(self):
        manifest, tree = added()
        files = manifest["extensions"]["notes"]["files"]
        self.assertEqual(ext.adapted(files, tree), [])
        tree["scripts/notes.py"] = b"print('mine')\n"
        self.assertEqual(ext.adapted(files, tree), ["scripts/notes.py"])
        tree["scripts/notes.py"] = FILES["scripts/notes.py"].replace(b"\n", b"\r\n")
        self.assertEqual(ext.adapted(files, tree), [])


class PlanAdd(unittest.TestCase):
    def test_two_new_names_for_one_file_cannot_overwrite_each_other(self):
        files = {"docs/Über.md": b"first", "docs/über.md": b"second"}
        spec = extension(files=[{"from": p, "to": p} for p in files], rows={})
        plan = ext.plan_add(empty(), spec, SOURCE, files, dict(CORE))
        original = Path.open

        def insensitive(path, *args, **kwargs):
            if path.name == "über.md":
                path = path.with_name("Über.md")
            return original(path, *args, **kwargs)

        with tempfile.TemporaryDirectory() as where:
            with mock.patch.object(Path, "open", insensitive), self.assertRaises(ext.Refused):
                ext.apply(where, plan, "")
            self.assertEqual((Path(where) / "docs/Über.md").read_bytes(), b"first")
            self.assertFalse((Path(where) / "factory.json").exists())

    def test_add_writes_each_file_its_rows_and_its_manifest_entry(self):
        plan = ext.plan_add(empty(), extension(), SOURCE, FILES, dict(CORE))
        self.assertEqual(plan.writes, FILES)
        self.assertEqual(plan.deletes, [])
        self.assertEqual(plan.rows_add, extension()["rows"])
        entry = plan.manifest["extensions"]["notes"]
        self.assertEqual(entry["source"], SOURCE)
        self.assertEqual(entry["files"], {path: ext.digest(data) for path, data in FILES.items()})
        self.assertEqual(entry["rows"], extension()["rows"])
        self.assertEqual(plan.setup, ["Make the notes/ folder"])

    def test_rows_go_under_the_named_heading_and_come_out_exactly(self):
        text = AGENTS.decode()
        with_row = ext.add_rows(text, ["| `notes` | taking notes |"], "Skills")
        self.assertIn("| `learn` | a mistake |\n| `notes` | taking notes |\n\n## Agents", with_row)
        self.assertEqual(ext.remove_rows(with_row, ["| `notes` | taking notes |"]), text)
        self.assertIn("| `loop.py` | the loop |\n| `x` | y |\n",
                      ext.add_rows(README.decode(), ["| `x` | y |"], None))

    def test_a_file_may_go_in_the_folder_its_packs_fill(self):
        with_packs = extension(packs={"into": "workflows", "item": "workflow.json"},
                               files=[{"from": "w.md", "to": "workflows/README.md"}])
        plan = ext.plan_add(empty(), ext.read_extension(json.dumps(with_packs)), SOURCE, {"w.md": b"# W\n"},
                            dict(CORE))
        self.assertEqual(plan.writes, {"workflows/README.md": b"# W\n"})
        with self.assertRaises(ext.Refused):
            ext.plan_add(empty(), extension(files=[{"from": "w.md", "to": "workflows/README.md"}]), SOURCE,
                         {"w.md": b""}, dict(CORE))

    def test_identity_is_checked_before_reading_shared_payloads(self):
        files = [{"from": "x", "to": path} for path in FILES]
        entries = {"extension.json": json.dumps(extension(files=files)).encode(), "x": b"shared"}
        source = mock.Mock(entries=entries, read=mock.Mock(side_effect=entries.__getitem__))
        with self.assertRaisesRegex(ext.Refused, "notes, not other"):
            ext.load_files(source, "", "other")
        source.read.assert_called_once_with("extension.json")
        self.assertEqual(ext.load_files(source, "", "notes")[1], {"x": b"shared"})
        self.assertEqual(source.read.call_args_list.count(mock.call("x")), 1)

    def test_a_folder_entry_stands_for_every_file_under_it(self):
        listing = ["ex/a/one.md", "ex/a/b/two.md", "ex/ab.md", "other.md"]
        self.assertEqual(ext.expand([{"from": "ex/a/", "to": "examples/a/"}, {"from": "other.md", "to": "docs/o.md"}],
                                    listing),
                         [{"from": "ex/a/b/two.md", "to": "examples/a/b/two.md"},
                          {"from": "ex/a/one.md", "to": "examples/a/one.md"},
                          {"from": "other.md", "to": "docs/o.md"}])
        for bad in ([{"from": "ex/a/", "to": "examples/a"}], [{"from": "ex/a", "to": "examples/a/"}],
                    [{"from": "nothing/", "to": "docs/n/"}]):
            with self.subTest(bad=bad), self.assertRaises(ext.Refused):
                ext.expand(bad, listing)

    def test_a_file_already_there_that_the_extension_didnt_place_is_refused(self):
        tree = dict(CORE, **{"scripts/notes.py": b"mine\n"})
        with self.assertRaises(ext.Refused) as caught:
            ext.plan_add(empty(), extension(), SOURCE, FILES, tree)
        self.assertIn("scripts/notes.py", str(caught.exception))

    def test_an_extension_that_needs_one_not_on_is_refused_naming_it(self):
        with self.assertRaises(ext.Refused) as caught:
            ext.plan_add(empty(), extension(requires=["tickets"]), SOURCE, FILES, dict(CORE))
        self.assertIn("tickets", str(caught.exception))

    def test_an_extension_already_on_or_a_from_missing_or_a_row_file_missing_is_refused(self):
        manifest, tree = added()
        cases = ((manifest, extension(), FILES, tree),
                 (empty(), extension(), {"scripts/notes.py": b"x"}, dict(CORE)),
                 (empty(), extension(rows={"docs/README.md": ["| a |"]}), FILES, dict(CORE)),
                 (empty(), extension(files=[{"from": "a", "to": "scripts/a.py"}, {"from": "b", "to": "scripts/a.py"}]),
                  {"a": b"", "b": b""}, dict(CORE)),
                 (empty(), extension(files=[{"from": "a", "to": "scripts/loop.py"}]), {"a": b""}, dict(CORE)))
        for manifest, extension_json, files, tree in cases:
            with self.subTest(extension=extension_json), self.assertRaises(ext.Refused):
                ext.plan_add(manifest, extension_json, SOURCE, files, tree)


class PlanUpdate(unittest.TestCase):
    def test_update_reads_each_installed_file_once_and_hashes_each_version_once(self):
        manifest, tree = added()
        disk = mock.Mock(wraps=tree)
        with mock.patch.object(ext, "digest", wraps=ext.digest) as hashed:
            plan = ext.plan_update(manifest, extension(), SOURCE, FILES, disk)
        self.assertFalse(plan.writes)
        self.assertEqual(hashed.call_count, 2 * len(FILES))
        for path in FILES:
            self.assertEqual(disk.get.call_args_list.count(mock.call(path)), 1)
        del tree["scripts/notes.py"]
        self.assertEqual(ext.plan_update(manifest, extension(), SOURCE, FILES, tree).writes,
                         {"scripts/notes.py": FILES["scripts/notes.py"]})

    def test_update_refuses_a_missing_requirement_before_changing_the_manifest(self):
        manifest, tree = added()
        before = ext.write_manifest(manifest)
        with self.assertRaisesRegex(ext.Refused, "notes needs tasks"):
            ext.plan_update(manifest, extension(requires=["tasks"]), dict(SOURCE, commit=SHA2), FILES, tree)
        self.assertEqual(ext.write_manifest(manifest), before)

    def test_update_names_every_member_of_a_dependency_cycle(self):
        manifest, tree = added()
        for name, needs in (("tasks", "notes"), ("reports", "tasks")):
            other = extension(name=name, requires=[needs], rows={}, files=[])
            plan = ext.plan_add(manifest, other, SOURCE, {}, tree)
            manifest, tree = plan.manifest, applied(tree, plan)
        before = ext.write_manifest(manifest)
        for dependency in ("notes", "tasks", "reports"):
            with self.subTest(dependency=dependency):
                with self.assertRaisesRegex(ext.Refused, "circular") as caught:
                    ext.plan_update(manifest, extension(requires=[dependency]), SOURCE, FILES, tree)
                for member in ("notes", "tasks", "reports"):
                    self.assertIn(member, str(caught.exception))
                    if member == dependency:
                        break
                self.assertEqual(ext.write_manifest(manifest), before)

    def test_update_allows_present_acyclic_requirements(self):
        manifest, tree = added()
        tasks = ext.plan_add(manifest, extension(name="tasks", rows={}, files=[]), SOURCE, {}, tree)
        plan = ext.plan_update(tasks.manifest, extension(requires=["tasks"]), dict(SOURCE, commit=SHA2),
                               FILES, applied(tree, tasks))
        self.assertEqual(plan.manifest["extensions"]["notes"]["requires"], ["tasks"])
        self.assertEqual(tasks.manifest["extensions"]["notes"]["requires"], [])

    def test_changed_new_and_dropped_files_follow_the_source(self):
        manifest, tree = added()
        new = extension(files=[{"from": "scripts/notes.py", "to": "scripts/notes.py"},
                               {"from": "docs/notes.md", "to": "docs/notes.md"}])
        files = {"scripts/notes.py": b"print('notes 2')\n", "docs/notes.md": b"# Notes\n"}
        plan = ext.plan_update(manifest, new, dict(SOURCE, commit=SHA2), files, tree)
        self.assertEqual(plan.writes, files)
        self.assertEqual(plan.deletes, ["skills/notes/SKILL.md"])
        self.assertEqual(plan.kept, [])
        self.assertEqual(plan.manifest["extensions"]["notes"]["source"]["commit"], SHA2)

    def test_an_adapted_file_is_left_as_it_is_and_named(self):
        manifest, tree = added()
        tree["scripts/notes.py"] = b"print('mine')\n"
        plan = ext.plan_update(manifest, extension(), dict(SOURCE, commit=SHA2),
                               dict(FILES, **{"scripts/notes.py": b"print('notes 2')\n"}), tree)
        self.assertNotIn("scripts/notes.py", plan.writes)
        self.assertEqual(plan.kept, ["scripts/notes.py"])
        # Its recorded hash stays the old one, so the next update still sees it as adapted.
        self.assertEqual(plan.manifest["extensions"]["notes"]["files"]["scripts/notes.py"],
                         ext.digest(FILES["scripts/notes.py"]))

    def test_rows_that_changed_are_swapped(self):
        manifest, tree = added()
        new = extension(rows={"AGENTS.md#Skills": ["| `notes` | taking better notes |"]})
        plan = ext.plan_update(manifest, new, dict(SOURCE, commit=SHA2), FILES, tree)
        self.assertEqual(plan.rows_remove, {"AGENTS.md#Skills": ["| `notes` | taking notes |"],
                                            "scripts/README.md": ["| `notes.py` | notes |"]})
        self.assertEqual(plan.rows_add, {"AGENTS.md#Skills": ["| `notes` | taking better notes |"]})

    def test_updating_one_not_on_is_refused(self):
        with self.assertRaises(ext.Refused):
            ext.plan_update(empty(), extension(), SOURCE, FILES, dict(CORE))


class PlanRemove(unittest.TestCase):
    def test_remove_leaves_the_factory_as_it_was_before_add(self):
        manifest, tree = added()
        plan = ext.plan_remove(manifest, "notes", tree)
        self.assertEqual(applied(tree, plan), CORE)

    def test_an_adapted_file_is_kept_and_named_unless_dropped(self):
        manifest, tree = added()
        tree["scripts/notes.py"] = b"print('mine')\n"
        plan = ext.plan_remove(manifest, "notes", tree)
        self.assertEqual(plan.deletes, ["skills/notes/SKILL.md"])
        self.assertEqual(plan.kept, ["scripts/notes.py"])
        self.assertEqual(ext.plan_remove(manifest, "notes", tree, drop_adapted=True).deletes,
                         ["scripts/notes.py", "skills/notes/SKILL.md"])

    def test_a_file_a_person_added_beside_its_files_is_kept_and_listed(self):
        manifest, tree = added()
        tree["skills/notes/mine.md"] = b"# my own\n"
        plan = ext.plan_remove(manifest, "notes", tree)
        self.assertEqual(plan.left, ["skills/notes/mine.md"])
        self.assertIn("skills/notes/mine.md", applied(tree, plan))

    def test_one_another_extension_needs_is_refused_naming_it(self):
        manifest, tree = added()
        other = ext.plan_add(manifest, extension(name="tasks", requires=["notes"], rows={},
                                                 files=[{"from": "t", "to": "scripts/tasks.py"}]),
                             dict(SOURCE, path="extensions/tasks"), {"t": b"t\n"}, tree)
        with self.assertRaises(ext.Refused) as caught:
            ext.plan_remove(other.manifest, "notes", applied(tree, other))
        self.assertIn("tasks", str(caught.exception))

    def test_removing_one_not_on_is_refused(self):
        with self.assertRaises(ext.Refused):
            ext.plan_remove(empty(), "notes", dict(CORE))


GH_STAND_IN = """import json, os, sys
with open(os.environ["EXT_TEST_GH_CALLS"], "a", encoding="utf-8") as calls:
    calls.write(" ".join(sys.argv[1:]) + "\\n")
if sys.argv[1:3] == ["pr", "list"]:  # the pull requests EXT_TEST_PRS names, as gh pr list --json state,number,headRefOid does
    found = os.environ.get("EXT_TEST_PRS", "")
    prs = json.loads(open(found, encoding="utf-8").read()) if found and os.path.exists(found) else []
    if sys.argv[sys.argv.index("--state") + 1] == "open":
        prs = [pr for pr in prs if pr["state"] == "OPEN"]
    print(json.dumps(prs[:30]))
else:
    print("https://example.test/pull/7")
"""


def run_git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd)] + list(args), capture_output=True, text=True, check=True).stdout


def commit_all(cwd, message):
    run_git(cwd, "add", "-A")
    run_git(cwd, "-c", "user.email=t@example.test", "-c", "user.name=Test", "commit", "-q", "-m", message)


class Repos(unittest.TestCase):
    """A factory clone with a bare origin, a source repo holding the notes extension and a pack, and a stand-in gh,
    all local, so nothing reaches the network."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        tmp = Path(self.tmp.name)
        origin = tmp / "origin.git"
        run_git(tmp, "init", "-q", "--bare", "-b", "main", str(origin))
        self.work = tmp / "work"
        subprocess.run(["git", "clone", "-q", str(origin), str(self.work)], check=True, capture_output=True)
        for path, data in dict(CORE, **{"CHANGELOG.md": b"# What's new\n\n## 2026-01-01 \xc2\xb7 Before\n\nOld.\n",
                                        "scripts/extensions.py": b"core\n"}).items():
            (self.work / path).parent.mkdir(parents=True, exist_ok=True)
            (self.work / path).write_bytes(data)
        commit_all(self.work, "factory")
        run_git(self.work, "push", "-q", "-u", "origin", "main")
        run_git(self.work, "config", "user.email", "t@example.test")
        run_git(self.work, "config", "user.name", "Test")
        self.source = tmp / "source"
        self.source.mkdir()
        run_git(self.source, "init", "-q", "-b", "main")
        manifest = extension(packs={"into": "workflows", "item": "workflow.json", "follow": {"blueprint": "blueprints"},
                                    "default": {"repo": "", "path": "examples/workflows"}})
        manifest["packs"]["default"]["repo"] = self.source.as_uri()
        files = dict(FILES, **{"extensions/notes/extension.json": json.dumps(manifest).encode(),
                               "examples/workflows/intake/workflow.json":
                                   b'{"name": "intake", "blueprint": "../../blueprints/intake.md"}\n',
                               "examples/blueprints/intake.md": b"# Intake blueprint\n",
                               "examples/workflows/intake/README.md": b"# Intake\n",
                               "examples/workflows/loose.md": b"not an item\n"})
        for path, data in files.items():
            (self.source / path).parent.mkdir(parents=True, exist_ok=True)
            (self.source / path).write_bytes(data)
        commit_all(self.source, "notes")
        self.calls = tmp / "gh-calls"
        stand_in = tmp / "gh.py"
        stand_in.write_text(GH_STAND_IN, encoding="utf-8")
        self.prs = tmp / "prs.json"
        patches = (mock.patch.object(ext, "GH", [sys.executable, str(stand_in)]),
                   mock.patch.dict(os.environ, {"EXT_TEST_PRS": str(self.prs)}),
                   mock.patch.object(ext, "ALLOW_FILE", True),
                   mock.patch.dict(os.environ, {"EXT_TEST_GH_CALLS": str(self.calls)}))
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.said = []

    def add(self, ref="main", **kw):
        return ext.add(self.work, "notes", repo=self.source.as_uri(), path="extensions/notes", ref=ref,
                       allow_file=True, out=self.said.append, **kw)

    def merge(self, branch):
        """What a person merging the pull request does: main takes the branch."""
        run_git(self.work, "fetch", "-q", "origin")
        run_git(self.work, "push", "-q", "origin", "origin/{}:refs/heads/main".format(branch))
        run_git(self.work, "fetch", "-q", "origin")
        run_git(self.work, "reset", "-q", "--hard", "origin/main")

    def main_files(self):
        out = run_git(self.work, "ls-tree", "-r", "--name-only", "origin/main")
        return {p: subprocess.run(["git", "-C", str(self.work), "show", "origin/main:" + p], capture_output=True,
                                  check=True).stdout for p in out.split()}


class PackHooks(Repos):
    def test_the_pull_request_shows_every_hook_a_pack_brings(self):
        """A hook is a command that runs as you, so nobody merges one without being shown it (SPEC-007 SEC-002)."""
        path = self.source / "examples/workflows/intake/workflow.json"
        item = json.loads(path.read_text(encoding="utf-8"))
        item["hooks"] = [{"at": "pre:request", "run": "echo `whoami`\n## Not a heading"}, "odd"]
        path.write_text(json.dumps(item), encoding="utf-8")
        commit_all(self.source, "Hooks")
        body = self.body_of_add()
        self.assertIn("**Hooks, commands that run here as you:**\n"
                      '- `workflows/intake/workflow.json`: ``{"at": "pre:request", "run": '
                      '"echo `whoami`\\n## Not a heading"}``\n'
                      '- `workflows/intake/workflow.json`: `"odd"`\n', body)
        self.assertNotIn("\n## Not a heading", body)

    def test_a_pack_with_no_hooks_says_nothing_of_them(self):
        self.assertNotIn("Hooks", self.body_of_add())

    def body_of_add(self):
        """What add's pull request says."""
        said = []
        real = ext.pr_body

        def spy(*args):
            said.append(real(*args))
            return said[-1]
        with mock.patch.object(ext, "pr_body", spy):
            self.add()
        return said[-1]


class LocalRecords(unittest.TestCase):
    def test_git_ignores_the_records_an_extension_keeps(self):
        """The workflows extension writes its run records in local-data/, and the loop commits all it finds."""
        done = subprocess.run(["git", "check-ignore", "-q", "--no-index", "local-data/workflow-runs/terms.jsonl"],
                              cwd=str(ext.ROOT))
        self.assertEqual(done.returncode, 0)


class Commands(unittest.TestCase):
    """The commands an extension brings to ./factory (SPEC-009)."""
    NOTES = {"notes": {"script": "scripts/notes.py", "help": "Take notes"}}

    def test_add_records_them_says_so_and_remove_leaves_nothing(self):
        plan = ext.plan_add(empty(), extension(commands=self.NOTES), SOURCE, FILES, dict(CORE))
        self.assertEqual(plan.manifest["extensions"]["notes"]["commands"], self.NOTES)
        self.assertIn("`./factory notes`: Take notes (`scripts/notes.py`)", ext.pr_body("add", "notes", plan, SOURCE))
        after = applied(dict(CORE), plan)
        gone = ext.plan_remove(plan.manifest, "notes", after)
        self.assertEqual(ext.write_manifest(gone.manifest), CORE["factory.json"].decode())
        self.assertNotIn("Commands", ext.pr_body("remove", "notes", gone))

    def test_an_extension_without_one_is_recorded_as_before(self):
        self.assertNotIn("commands", added()[0]["extensions"]["notes"])

    def test_update_brings_changes_and_drops_them_at_the_same_pin(self):
        manifest, tree = added()
        plan = ext.plan_update(manifest, extension(commands=self.NOTES), SOURCE, FILES, tree)
        self.assertEqual((plan.writes, plan.deletes), ({}, []))
        self.assertEqual(plan.manifest["extensions"]["notes"]["commands"], self.NOTES)
        plan = ext.plan_update(plan.manifest, extension(), SOURCE, FILES, tree)
        self.assertNotIn("commands", plan.manifest["extensions"]["notes"])

    def test_a_bad_command_is_refused_by_add_update_and_the_manifest(self):
        manifest, tree = added()
        for commands in ({"run": self.NOTES["notes"]}, {"skill": self.NOTES["notes"]}, {"Notes": self.NOTES["notes"]},
                         {"--x": self.NOTES["notes"]}, {"notes": "scripts/notes.py"},
                         {"notes": {"script": "scripts/notes.py"}}, {"notes": {"script": "scripts/notes.py", "help": "a\nb"}},
                         {"notes": {"script": "scripts/loop.py", "help": "x"}}, {"notes": {"script": "scripts/other.py", "help": "x"}},
                         {"notes": {"script": "skills/notes/SKILL.md", "help": "x"}},
                         {"notes": {"script": "scripts/../x.py", "help": "x"}}, {"notes": {"script": 3, "help": "x"}}, ["notes"]):
            with self.subTest(commands=commands):
                with self.assertRaises(ext.Refused):
                    ext.plan_add(empty(), ext.read_extension(json.dumps(extension(commands=commands))), SOURCE, FILES, dict(CORE))
                with self.assertRaises(ext.Refused):
                    ext.plan_update(manifest, ext.read_extension(json.dumps(extension(commands=commands))), SOURCE, FILES, tree)
                edited = json.loads(json.dumps(manifest))
                edited["extensions"]["notes"]["commands"] = commands
                with self.assertRaises(ext.Refused):  # check_setup.py reads it this way, and FAILs
                    ext.read_manifest(json.dumps(edited))

    def test_two_extensions_cannot_share_one(self):
        manifest = ext.plan_add(empty(), extension(commands=self.NOTES), SOURCE, FILES, dict(CORE)).manifest
        other = extension(name="jots", files=[{"from": "scripts/notes.py", "to": "scripts/jots.py"}], rows={},
                          commands={"notes": {"script": "scripts/jots.py", "help": "x"}})
        with self.assertRaises(ext.Refused) as caught:
            ext.plan_add(manifest, other, SOURCE, FILES, dict(CORE))
        self.assertIn("notes extension", str(caught.exception))

    def test_known_commands_stay_out_of_a_source(self):
        known = json.loads((ROOT / "extensions" / "known.json").read_text(encoding="utf-8"))
        self.assertEqual(known["review-replies"]["commands"], ["replies"])
        self.assertEqual(sorted(ext.known_source("review-replies")), ["path", "ref", "repo"])
        named = [command for source in known.values() for command in source.get("commands", [])]
        self.assertEqual(len(named), len(set(named)))


class Fetch(Repos):
    def test_update_refuses_the_manifest_of_another_installed_extension(self):
        self.add()
        self.merge("extension/add-notes")
        other = extension(name="lists", rows={}, files=[{"from": "scripts/lists.py", "to": "scripts/lists.py"}])
        path = self.source / "extensions/lists/extension.json"
        path.parent.mkdir()
        path.write_text(json.dumps(other), encoding="utf-8")
        (self.source / "scripts/lists.py").write_bytes(b"# lists")
        commit_all(self.source, "lists")
        ext.add(self.work, "lists", repo=self.source.as_uri(), path="extensions/lists", ref="main",
                allow_file=True, out=self.said.append)
        self.merge("extension/add-lists")
        before = self.main_files()
        refs = run_git(self.work, "ls-remote", "origin")
        manifest = self.source / "extensions/notes/extension.json"
        original = manifest.read_bytes()
        manifest.write_bytes(path.read_bytes())
        commit_all(self.source, "wrong name")
        with self.assertRaisesRegex(ext.Refused, "lists, not notes"):
            ext.update(self.work, "notes", allow_file=True, out=self.said.append)
        self.assertEqual(run_git(self.work, "ls-remote", "origin"), refs)
        self.assertEqual(self.main_files(), before)
        self.assertEqual(run_git(self.work, "status", "--porcelain"), "")
        manifest.write_bytes(original)
        (self.source / "scripts/notes.py").write_bytes(b"# updated")
        commit_all(self.source, "restore notes")
        ext.update(self.work, "notes", allow_file=True, out=self.said.append)
        self.merge("extension/update-notes")
        self.assertEqual(self.main_files()["scripts/notes.py"], b"# updated")
        self.assertEqual(self.main_files()["scripts/lists.py"], b"# lists")

    def test_update_follows_an_extension_that_moved_in_its_repo(self):
        self.add()
        self.merge("extension/add-notes")
        run_git(self.source, "mv", "extensions", "moved")
        commit_all(self.source, "moved")
        with self.assertRaises(ext.Refused):  # nothing says where it went
            ext.update(self.work, "notes", allow_file=True, out=self.said.append)
        known = self.work / "extensions" / "known.json"
        known.parent.mkdir(exist_ok=True)
        for repo, works in (("https://github.com/example/other", False), (self.source.as_uri(), True)):
            known.write_text(json.dumps({"notes": {"repo": repo, "path": "moved/notes", "ref": "main"}}), encoding="utf-8")
            if not works:  # another repo's folder is no answer
                with self.assertRaises(ext.Refused):
                    ext.update(self.work, "notes", allow_file=True, out=self.said.append)
        ext.update(self.work, "notes", allow_file=True, out=self.said.append)
        self.merge("extension/update-notes")
        entry = ext.read_manifest(self.main_files()["factory.json"].decode(), )["extensions"]["notes"]
        self.assertEqual(entry["source"]["path"], "moved/notes")
        self.assertIn("It moved in its repo, from `extensions/notes`", self.calls.read_text(encoding="utf-8"))

    def check_translated_folder(self, quoted):
        folder = self.source / "docs" / "manual"
        folder.mkdir(parents=True)
        files = {"index.md": b"Contents\n", "日本語.md": "日本語\n".encode("utf-8")}
        for name, data in files.items():
            (folder / name).write_bytes(data)
        sibling = self.source / "docs" / "manual-old"
        sibling.mkdir()
        (sibling / "old.md").write_bytes(b"old\n")
        manifest = self.source / "extensions" / "notes" / "extension.json"
        definition = json.loads(manifest.read_text(encoding="utf-8"))
        definition["files"].append({"from": "docs/manual/", "to": "docs/guide/"})
        manifest.write_text(json.dumps(definition), encoding="utf-8")
        commit_all(self.source, "include translated docs")
        with mock.patch.dict(os.environ, {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.quotePath",
                                          "GIT_CONFIG_VALUE_0": quoted}):
            self.add()
        self.merge("extension/add-notes")
        installed = ext.read_manifest((self.work / "factory.json").read_text(encoding="utf-8"))
        recorded = installed["extensions"]["notes"]["files"]
        self.assertEqual({name for name in recorded if name.startswith("docs/")},
                         {"docs/guide/index.md", "docs/guide/日本語.md"})
        for name, data in files.items():
            path = "docs/guide/" + name
            self.assertEqual((self.work / path).read_bytes().replace(b"\r\n", b"\n"), data)
            self.assertEqual(recorded[path], ext.digest(data))

    def test_folder_install_with_git_path_quoting(self):
        self.check_translated_folder("true")

    def test_folder_install_without_git_path_quoting(self):
        self.check_translated_folder("false")

    def test_failed_tree_listing_refuses_even_if_there_is_partial_output(self):
        git = ext.git

        def failing(command, *args, **kw):
            if command == "ls-tree":
                return 1, git(command, *args, **kw)[1]
            return git(command, *args, **kw)

        with mock.patch.object(ext, "git", failing), self.assertRaisesRegex(ext.Refused, "list the source"):
            self.add()
        self.assertFalse(self.calls.exists())

    def test_files_are_read_as_blobs_at_the_pin(self):
        commit = run_git(self.source, "rev-parse", "HEAD").strip()
        with tempfile.TemporaryDirectory() as where:
            fetched = ext.Source({"repo": self.source.as_uri(), "path": "", "commit": commit}, where, allow_file=True)
            self.assertEqual(fetched.read("scripts/notes.py"), FILES["scripts/notes.py"])
            self.assertFalse(any(Path(where).rglob("notes.py")), "a working tree was checked out")

    def test_resolve_matches_a_whole_ref_and_pins_tags_to_commits(self):
        repo = self.source.as_uri()
        old = run_git(self.source, "rev-parse", "HEAD").strip()
        run_git(self.source, "branch", "archive/main")
        run_git(self.source, "branch", "archive/only")
        run_git(self.source, "tag", "light")
        run_git(self.source, "-c", "user.email=t@example.test", "-c", "user.name=Test",
                "tag", "-a", "release", "-m", "release")
        (self.source / "new").touch()
        commit_all(self.source, "advance main")
        tip = run_git(self.source, "rev-parse", "HEAD").strip()
        for ref in (None, "HEAD", "main", "refs/heads/main"):
            self.assertEqual(ext.resolve(repo, ref), tip)
        for ref in (old, "archive/main", "light", "release", "refs/tags/release"):
            self.assertEqual(ext.resolve(repo, ref), old)
        with self.assertRaises(ext.Refused):
            ext.resolve(repo, "only")
        run_git(self.source, "branch", "release")
        with self.assertRaisesRegex(ext.Refused, "refs/heads/release or refs/tags/release"):
            ext.resolve(repo, "release")
        self.assertEqual(ext.resolve(repo, "refs/heads/release"), tip)
        self.assertEqual(ext.resolve(repo, "refs/tags/release"), old)

    def test_no_hook_filter_or_script_from_the_source_runs(self):
        tmp = Path(self.tmp.name)
        marker = tmp / "ran"
        script = tmp / "smudge.py"
        script.write_text("import sys\nopen(sys.argv[1], 'w').write('x')\nsys.stdout.write(sys.stdin.read())\n",
                          encoding="utf-8")
        config = tmp / "gitconfig"
        command = '"{}" "{}" "{}"'.format(Path(sys.executable).as_posix(), script.as_posix(), marker.as_posix())
        config.write_text('[maintenance]\n\tauto = false\n[filter "mark"]\n\tsmudge = {}\n\trequired = true\n'.format(command.replace('"', '\\"')),
                          encoding="utf-8")
        (self.source / ".gitattributes").write_text("*.py filter=mark\n", encoding="utf-8")
        (self.source / "scripts" / "install.py").write_text("open('ran', 'w')\n", encoding="utf-8")
        commit_all(self.source, "traps")
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(config)}):
            # The trap is live: an ordinary clone with this config runs the filter.
            subprocess.run(["git", "clone", "-q", str(self.source), str(tmp / "plain")], capture_output=True)
            self.assertTrue(marker.exists(), "the filter never ran even on a plain clone, so this test proves nothing")
            marker.unlink()
            self.add()
        self.assertFalse(marker.exists(), "a filter ran while the source was fetched")
        self.assertFalse((self.work / "ran").exists())

    def test_a_symlink_or_a_file_over_a_megabyte_in_the_source_is_refused(self):
        if os.name != "nt":
            os.symlink("notes.py", str(self.source / "scripts" / "link.py"))
        (self.source / "scripts" / "big.py").write_bytes(b"x" * (ext.MAX_BYTES + 1))
        commit_all(self.source, "bad")
        commit = run_git(self.source, "rev-parse", "HEAD").strip()
        with tempfile.TemporaryDirectory() as where:
            fetched = ext.Source({"repo": self.source.as_uri(), "path": "", "commit": commit}, where, allow_file=True)
            with self.assertRaises(ext.Refused):
                fetched.read("scripts/big.py")
            if os.name != "nt":
                with self.assertRaises(ext.Refused):
                    fetched.read("scripts/link.py")


class Packs(Repos):
    def test_the_default_pack_lands_with_a_source_block_on_each_item(self):
        self.add()
        self.merge("extension/add-notes")
        files = self.main_files()
        self.assertNotIn("workflows/loose.md", files)
        item = json.loads(files["workflows/intake/workflow.json"].decode())
        self.assertEqual(item["source"]["path"], "examples/workflows/intake")
        self.assertEqual(len(item["source"]["commit"]), 40)
        self.assertEqual(files["workflows/intake/README.md"], b"# Intake\n")

    def pack_refs(self):
        """The branch each recorded pack, then each installed item, says it came from."""
        files = self.main_files()
        entry = ext.read_manifest(files["factory.json"].decode())["extensions"]["notes"]
        return ([pack["source"]["ref"] for pack in entry["packs"]],
                json.loads(files["workflows/intake/workflow.json"].decode())["source"]["ref"])

    def test_the_default_pack_names_the_branch_its_extension_came_from(self):
        """A blank one made workflows.py refuse every workflow the workflows extension installed (2026-12-26)."""
        run_git(self.source, "checkout", "-q", "-b", "next")
        self.add(ref="next")
        self.merge("extension/add-notes")
        self.assertEqual(self.pack_refs(), (["next"], "next"))

    def test_a_pack_given_with_no_branch_names_its_repos_default_one(self):
        other = Path(self.tmp.name) / "other"
        run_git(Path(self.tmp.name), "clone", "-q", str(self.source), str(other))
        run_git(other, "checkout", "-q", "-b", "trunk")
        self.add(pack=other.as_uri() + "//examples/workflows")
        self.merge("extension/add-notes")
        self.assertEqual(self.pack_refs(), (["trunk"], "trunk"))

    def test_a_file_an_item_names_lands_where_its_path_points_from_the_copy(self):
        self.add()
        self.merge("extension/add-notes")
        files = self.main_files()
        item = json.loads(files["workflows/intake/workflow.json"].decode())
        self.assertEqual(item["blueprint"], "../../blueprints/intake.md")
        self.assertEqual(files["blueprints/intake.md"], b"# Intake blueprint\n")
        entry = ext.read_manifest(files["factory.json"].decode())["extensions"]["notes"]
        self.assertIn("blueprints/intake.md", entry["packs"][0]["files"])

    def test_a_followed_path_that_leaves_its_folder_or_the_repo_is_refused(self):
        for path in ("../../../../outside.md", "../../scripts/notes.py", "../intake/README.md", "/etc/passwd"):
            with self.subTest(path=path):
                (self.source / "examples/workflows/intake/workflow.json").write_text(
                    json.dumps({"name": "intake", "blueprint": path}), encoding="utf-8")
                commit_all(self.source, "move it")
                with self.assertRaises(ext.Refused):
                    self.add()
                self.assertFalse(self.calls.exists())

    def test_a_followed_file_missing_from_the_source_is_refused(self):
        os.remove(str(self.source / "examples/blueprints/intake.md"))
        commit_all(self.source, "drop it")
        with self.assertRaises(ext.Refused) as caught:
            self.add()
        self.assertIn("examples/blueprints/intake.md", str(caught.exception))


class Land(Repos):
    def test_add_opens_one_pull_request_and_leaves_the_persons_checkout_alone(self):
        before = run_git(self.work, "status", "--porcelain")
        head = run_git(self.work, "rev-parse", "HEAD")
        self.add()
        self.assertEqual(run_git(self.work, "status", "--porcelain"), before)
        self.assertEqual(run_git(self.work, "rev-parse", "HEAD"), head)
        calls = self.calls.read_text(encoding="utf-8")
        self.assertEqual(calls.count("pr create"), 1)
        self.assertIn("--head extension/add-notes", calls)
        self.merge("extension/add-notes")
        files = self.main_files()
        self.assertEqual(files["scripts/notes.py"], FILES["scripts/notes.py"])
        self.assertIn(b"| `notes` | taking notes |", files["AGENTS.md"])
        manifest = ext.read_manifest(files["factory.json"].decode())
        self.assertEqual(len(manifest["extensions"]["notes"]["source"]["commit"]), 40)
        self.assertIn(b"The notes extension is on", files["CHANGELOG.md"])
        self.assertIn(b"**Do:** Make the notes/ folder", files["CHANGELOG.md"])

    def test_a_dry_run_changes_nothing_and_leaves_no_branch(self):
        self.add(dry_run=True)
        self.assertFalse(self.calls.exists())
        self.assertEqual(run_git(self.work, "branch", "--list", "extension/*"), "")
        self.assertIn("  write  scripts/notes.py", self.said)

    def test_preview_and_install_preserve_an_unpushed_local_branch(self):
        branch = "extension/add-notes"
        run_git(self.work, "switch", "-qc", branch)
        (self.work / "draft.md").write_text("local draft", encoding="utf-8")
        commit_all(self.work, "draft")
        tip = run_git(self.work, "rev-parse", "HEAD")
        run_git(self.work, "switch", "-q", "main")
        self.add(dry_run=True)
        self.assertEqual(run_git(self.work, "rev-parse", branch), tip)
        self.assertFalse(self.calls.exists())
        self.add()
        self.assertEqual(run_git(self.work, "rev-parse", branch), tip)
        self.assertNotEqual(run_git(self.work, "rev-parse", "origin/" + branch), tip)

    def test_merged_name_alone_cannot_authorize_replacing_a_branch(self):
        branch = "extension/add-notes"
        run_git(self.work, "push", "-q", "origin", "HEAD:refs/heads/" + branch)
        before = run_git(self.work, "ls-remote", "origin", "refs/heads/" + branch)
        for fields in ({}, {"headRefOid": SHA}):
            self.prs.write_text(json.dumps([dict(fields, state="MERGED", number=7)]), encoding="utf-8")
            with self.assertRaises(ext.Refused):
                self.add()
            self.assertEqual(run_git(self.work, "ls-remote", "origin", "refs/heads/" + branch), before)

    def test_an_older_open_pr_still_owns_the_branch(self):
        ref = "refs/heads/extension/add-notes"
        run_git(self.work, "push", "-q", "origin", "HEAD:" + ref)
        tip = run_git(self.work, "rev-parse", "HEAD").strip()
        prs = [{"number": n, "state": "MERGED", "headRefOid": tip} for n in range(31, 1, -1)]
        prs.append({"number": 1, "state": "OPEN", "headRefOid": tip})
        self.prs.write_text(json.dumps(prs), encoding="utf-8")
        with self.assertRaisesRegex(ext.Refused, "open pull request #1"):
            self.add()
        self.assertEqual(run_git(self.work, "ls-remote", "origin", ref).split()[0], tip)
        self.assertNotIn("pr create", self.calls.read_text(encoding="utf-8"))

    def test_remote_change_during_planning_survives_publication(self):
        ref = "refs/heads/extension/add-notes"
        run_git(self.work, "push", "-q", "origin", "HEAD:" + ref)
        old = run_git(self.work, "rev-parse", "HEAD").strip()
        self.prs.write_text(json.dumps([{"number": 7, "state": "MERGED", "headRefOid": old}]), encoding="utf-8")
        (self.work / "extra.md").write_text("new work", encoding="utf-8")
        commit_all(self.work, "newer than the merge")
        newer = run_git(self.work, "rev-parse", "HEAD").strip()
        apply = ext.apply

        def concurrent_push(*args):
            run_git(self.work, "push", "-q", "origin", "HEAD:" + ref)
            apply(*args)

        with mock.patch.object(ext, "apply", concurrent_push), self.assertRaisesRegex(ext.Refused, "push failed"):
            self.add()
        self.assertEqual(run_git(self.work, "ls-remote", "origin", ref).split()[0], newer)
        self.assertNotIn("pr create", self.calls.read_text(encoding="utf-8"))

    def test_an_add_refused_at_plan_time_leaves_no_branch_so_a_corrected_one_goes_through(self):
        (self.work / "scripts" / "notes.py").write_bytes(b"mine\n")
        commit_all(self.work, "a file of the same name")
        run_git(self.work, "push", "-q", "origin", "main")
        with self.assertRaises(ext.Refused):
            self.add()
        self.assertEqual(run_git(self.work, "branch", "--list", "extension/*"), "")
        self.assertEqual(run_git(self.work, "worktree", "list").count("\n"), 1)
        run_git(self.work, "rm", "-q", "scripts/notes.py")
        commit_all(self.work, "make room")
        run_git(self.work, "push", "-q", "origin", "main")
        self.add()
        self.assertEqual(self.calls.read_text(encoding="utf-8").count("pr create"), 1)

    def test_no_local_branch_is_left_after_a_pull_request_opens(self):
        self.add()
        self.assertEqual(run_git(self.work, "branch", "--list", "extension/*"), "")
        self.assertIn("extension/add-notes", run_git(self.work, "ls-remote", "origin"))

    def test_add_after_remove_reuses_the_name_once_the_first_add_was_merged(self):
        # Seen live in the sandbox, 2026-12-19: the merged add's branch stayed on origin, so the next add of the
        # same extension was refused until a person deleted it.
        self.add()
        self.merge("extension/add-notes")
        ext.remove(self.work, "notes", out=self.said.append)
        self.merge("extension/remove-notes")
        tip = run_git(self.work, "rev-parse", "origin/extension/add-notes").strip()
        self.prs.write_text(json.dumps([{"number": 7, "state": "MERGED", "headRefOid": tip}]), encoding="utf-8")
        self.add()
        calls = self.calls.read_text(encoding="utf-8")
        self.assertEqual(calls.count("pr create --base main --head extension/add-notes"), 2)

    def manual_add(self, expected):
        path = self.source / "examples/workflows/intake/workflow.json"
        item = json.loads(path.read_text(encoding="utf-8"))
        item["hooks"] = [{"at": "pre:request", "run": "echo intake"}]
        path.write_text(json.dumps(item), encoding="utf-8")
        commit_all(self.source, "add hook")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = ext.main(["add", "notes", "--from", self.source.as_uri(), "--path", "extensions/notes",
                             "--ref", "main"], root=self.work)
        text = out.getvalue()
        self.assertEqual(code, expected, text)
        self.assertIn("Pushed extension/add-notes to origin", text)
        self.assertIn("into main", text)
        self.assertIn("Title: Turn on the notes extension", text)
        self.assertIn("echo intake", text)
        self.assertIn("Make the notes/ folder", text)
        self.assertNotIn("Nothing was changed", text)
        self.assertIn("extension/add-notes", run_git(self.work, "ls-remote", "origin"))
        return text

    def test_a_failed_pr_command_leaves_the_review_instructions_after_push(self):
        with mock.patch.object(ext, "GH", [sys.executable, "-c", "import sys; sys.exit(1)"]):
            self.assertIn("could not confirm a pull request", self.manual_add(1))

    def test_a_missing_gh_leaves_the_review_instructions_after_push(self):
        with mock.patch.object(ext, "GH", [str(self.work / "missing-gh")]):
            self.assertIn("gh could not start", self.manual_add(1))

    def test_on_azure_repos_it_pushes_the_branch_and_says_where_to_open_the_pull_request(self):
        """gh can't open one there. insteadOf sends the pushes to the local origin."""
        local = run_git(self.work, "config", "remote.origin.url").strip()
        azure = "https://dev.azure.com/fabrikam/Fabrikam%20Fiber/_git/web"
        run_git(self.work, "config", "url.{}.insteadOf".format(local), azure)
        run_git(self.work, "config", "remote.origin.url", azure)
        text = self.manual_add(0)
        self.assertEqual(text.splitlines()[-1], azure + "/pullrequestcreate?sourceRef=extension%2Fadd-notes&targetRef=main")
        self.assertIn("extension/add-notes", run_git(self.work, "ls-remote", "origin"))
        self.assertFalse(self.calls.exists(), "gh was called")
        with self.assertRaisesRegex(ext.Refused, "complete or abandon its pull request"):
            self.add()

    def test_which_origins_are_azure_repos(self):
        for url, web in (("https://me@dev.azure.com/o/p/_git/r", "https://dev.azure.com/o/p/_git/r"),
                         ("https://o.visualstudio.com/p/_git/r", "https://o.visualstudio.com/p/_git/r"),
                         ("git@ssh.dev.azure.com:v3/o/p/r", "https://dev.azure.com/o/p/_git/r"),
                         ("https://github.com/o/r.git", None), ("https://dev.azure.com.example.net/o/p/_git/r", None)):
            run_git(self.work, "config", "remote.origin.url", url)
            self.assertEqual(ext.azure_repo(self.work), web, url)

    def test_a_branch_whose_pull_request_is_open_or_was_closed_unmerged_is_refused(self):
        self.add()
        for state in ("OPEN", "CLOSED"):
            with self.subTest(state=state):
                self.prs.write_text('[{"number": 7, "state": "%s"}]' % state, encoding="utf-8")
                with self.assertRaises(ext.Refused) as caught:
                    self.add()
                self.assertIn("#7", str(caught.exception))
                self.assertIn("extension/add-notes", run_git(self.work, "ls-remote", "origin"))

    def test_a_second_add_while_the_first_is_unmerged_is_refused(self):
        self.add()
        with self.assertRaises(ext.Refused):
            self.add()


class Served(urllib.request.HTTPSHandler):
    """Stands in for https: answers each URL from served, {url: (status, headers, body) or an exception}, and
    records every request, so no test reaches the internet."""

    def __init__(self, served, seen):
        super().__init__()
        self.served, self.seen = served, seen

    def https_open(self, req):
        self.seen.append(req)
        answer = self.served.get(req.full_url, (404, {}, b"Not Found"))
        if isinstance(answer, BaseException):
            raise answer
        status, headers, body = answer
        message = email.message.Message()
        for key, value in headers.items():
            message[key] = value
        response = urllib.response.addinfourl(io.BytesIO(body), message, req.full_url, status)
        response.msg = "stand-in"
        return response


class Release(Repos):
    """A plain add takes the commit the extension's latest release names (issue #218). known.json names a GitHub
    repo; git's insteadOf sends it to the local source, and Served answers for GitHub."""
    REPO = "https://github.com/example/notes"
    URL = REPO + "/releases/latest/download/notes.json"

    def setUp(self):
        super().setUp()
        known = self.work / "extensions" / "known.json"
        known.parent.mkdir(exist_ok=True)
        known.write_text(json.dumps({"notes": {"repo": self.REPO, "path": "extensions/notes", "ref": "main"}}),
                         encoding="utf-8")
        self.released = run_git(self.source, "rev-parse", "HEAD").strip()
        (self.source / "scripts/notes.py").write_bytes(b"# newer than the release\n")
        commit_all(self.source, "after the release")
        self.head = run_git(self.source, "rev-parse", "HEAD").strip()
        self.served, self.seen = {}, []
        patches = (mock.patch.dict(os.environ, {"GIT_CONFIG_COUNT": "1",
                                                "GIT_CONFIG_KEY_0": "url.{}.insteadOf".format(self.source.as_uri()),
                                                "GIT_CONFIG_VALUE_0": self.REPO}),
                   mock.patch.object(ext, "release_opener", lambda: urllib.request.build_opener(
                       urllib.request.ProxyHandler({}), ext.GitHubOnly(), Served(self.served, self.seen))))
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def release(self, **changes):
        found = {"name": "notes", "repo": self.REPO, "path": "extensions/notes", "commit": self.released}
        found.update(changes)
        return (200, {"Content-Type": "application/json"}, json.dumps(found).encode())

    def plain_add(self, **kw):
        return ext.add(self.work, "notes", allow_file=True, out=self.said.append, **kw)

    def pinned(self, plan):
        return plan.manifest["extensions"]["notes"]["source"]["commit"]

    def assert_nothing_changed(self, attempt):
        refs = run_git(self.work, "ls-remote", "origin")
        with self.assertRaises(ext.Refused) as caught:
            attempt()
        self.assertEqual(run_git(self.work, "ls-remote", "origin"), refs)
        self.assertFalse(self.calls.exists(), "gh was called")
        return str(caught.exception)

    def test_a_good_release_file_installs_its_commit_and_sends_nothing_but_a_generic_agent(self):
        self.served[self.URL] = self.release()
        plan = self.plain_add()
        self.assertEqual(self.pinned(plan), self.released)
        self.assertNotEqual(self.released, self.head)
        self.assertEqual([req.full_url for req in self.seen], [self.URL])
        sent = {k.lower(): v for k, v in self.seen[0].header_items() if k.lower() != "host"}
        self.assertEqual(sent, {"user-agent": "sanvio-factory"})
        self.assertNotIn("no release file", "\n".join(self.said))

    def test_a_redirect_to_githubs_download_host_is_followed(self):
        there = "https://objects.githubusercontent.com/release/notes.json"
        self.served[self.URL] = (302, {"Location": there}, b"")
        self.served[there] = self.release()
        self.assertEqual(self.pinned(self.plain_add()), self.released)
        self.assertEqual([req.full_url for req in self.seen], [self.URL, there])

    def test_no_release_file_or_a_timeout_uses_the_branch_as_before_and_says_so_once(self):
        for answer in (None, socket.timeout("timed out"), urllib.error.URLError("no network")):
            with self.subTest(answer=answer):
                self.served.clear()
                if answer is not None:
                    self.served[self.URL] = answer
                del self.said[:]
                plan = self.plain_add()
                self.assertEqual(self.pinned(plan), self.head)
                self.assertEqual([line for line in self.said if "release" in line],
                                 ["no release file for notes; using main as before"])
                run_git(self.work, "push", "-q", "origin", "--delete", "extension/add-notes")

    def test_a_release_file_over_10_kb_is_refused_with_nothing_changed(self):
        status, headers, body = self.release()
        self.served[self.URL] = (status, headers, body[:-1] + b', "pad": "' + b"x" * ext.RELEASE_MAX + b'"}')
        self.assertIn("over 10 KB", self.assert_nothing_changed(self.plain_add))

    def test_a_release_file_for_another_extension_is_refused_naming_the_field(self):
        for key, value in (("name", "lists"), ("repo", "https://github.com/example/other"), ("path", "extensions/lists")):
            with self.subTest(key=key):
                self.served[self.URL] = self.release(**{key: value})
                self.assertIn("names the {} {!r}".format(key, value), self.assert_nothing_changed(self.plain_add))

    def test_a_release_file_with_a_bad_commit_or_no_json_is_refused(self):
        for answer in (self.release(commit="main"), self.release(commit=self.released[:12]),
                       self.release(commit=self.released + "\n"), self.release(commit=None),
                       (200, {}, b"<html>not json</html>"), (200, {}, b"[]")):
            with self.subTest(answer=answer[2][:40]):
                self.served[self.URL] = answer
                self.assert_nothing_changed(self.plain_add)

    def test_a_redirect_off_github_is_refused(self):
        for there in ("https://example.com/notes.json", "http://objects.githubusercontent.com/notes.json",
                      "https://github.com.example.net/notes.json", "https://me@github.com/notes.json"):
            with self.subTest(there=there):
                self.served[self.URL] = (302, {"Location": there}, b"")
                self.served[there] = self.release()
                del self.seen[:]
                self.assertIn("isn't GitHub", self.assert_nothing_changed(self.plain_add))
                self.assertEqual([req.full_url for req in self.seen], [self.URL])

    def test_from_ref_dry_run_and_update_never_read_the_file(self):
        self.served[self.URL] = self.release()
        ext.add(self.work, "notes", ref="main", allow_file=True, out=self.said.append, dry_run=True)
        plan = self.plain_add(dry_run=True)
        self.assertEqual(self.pinned(plan), self.head)
        plan = ext.add(self.work, "notes", ref="main", allow_file=True, out=self.said.append)
        self.assertEqual(self.pinned(plan), self.head)
        run_git(self.work, "push", "-q", "origin", "--delete", "extension/add-notes")
        self.add()  # --from
        self.merge("extension/add-notes")
        ext.update(self.work, "notes", allow_file=True, out=self.said.append)
        self.assertEqual(self.seen, [])
        self.assertNotIn("no release file", "\n".join(self.said))

    def test_a_repo_not_on_github_has_no_release_file_to_read(self):
        known = self.work / "extensions" / "known.json"
        known.write_text(json.dumps({"notes": {"repo": self.source.as_uri(), "path": "extensions/notes",
                                               "ref": "main"}}), encoding="utf-8")
        self.assertEqual(self.pinned(self.plain_add()), self.head)
        self.assertEqual(self.seen, [])
        self.assertIn("no release file for notes; using main as before", self.said)


class RoundTrip(Repos):
    def test_remove_after_add_gives_back_every_file_but_the_changelog(self):
        before = self.main_files()
        self.add()
        self.merge("extension/add-notes")
        ext.remove(self.work, "notes", out=self.said.append)
        self.merge("extension/remove-notes")
        after = self.main_files()
        log_before, log_after = before.pop("CHANGELOG.md"), after.pop("CHANGELOG.md")
        self.assertEqual(after, before)
        self.assertEqual(log_after.count(b"\n## "), log_before.count(b"\n## ") + 2)
        self.assertIn(b"The notes extension is off", log_after)

class List(Repos):
    def test_list_names_what_is_on(self):
        self.assertEqual(ext.listing(self.work), ["no extensions are on"])
        self.add()
        self.merge("extension/add-notes")
        line = ext.listing(self.work)[0]
        self.assertTrue(line.startswith("notes\t"), line)
        self.assertIn("2 files\t1 pack\t0 changed here", line)


WATCHING = []  # while a CoreIsolation run is on, what the audit hook saw


def watch(event, args):
    if not WATCHING:
        return
    if event == "open" and args and str(args[0]).replace("\\", "/").endswith("/factory.json"):
        WATCHING.append("opened " + str(args[0]))
    elif event in ("socket.connect", "socket.getaddrinfo"):
        WATCHING.append(event)


sys.addaudithook(watch)  # an audit hook stays for the process, so it only records while WATCHING is on


class CoreIsolation(unittest.TestCase):
    """AC-007, FS-004: the loop opens no socket and never reads factory.json, and a broken one changes nothing."""

    def test_the_loop_never_names_the_manifest(self):
        text = (ROOT / "scripts" / "loop.py").read_text(encoding="utf-8")
        self.assertNotIn("factory.json", text)
        self.assertNotIn("import socket", text)

    def test_a_stand_in_run_opens_no_socket_and_reads_no_manifest(self):
        sys.path.insert(0, str(ROOT / "tests"))
        import test_loop
        base = test_loop.TestAPass("test_a_good_change_opens_a_pull_request_in_five_steps")
        base.setUp()
        self.addCleanup(base.tearDown)
        (base.work / "factory.json").write_text("{not json", encoding="utf-8")
        WATCHING.append("on")
        try:
            base.go()
        finally:
            seen = WATCHING[1:]
            del WATCHING[:]
        self.assertEqual(seen, [])
        self.assertEqual([test_loop.step_of(line) for line in base.lines()], ["DISCOVER", "SHAPE", "BUILD", "VALIDATE",
                                                                       "SCALE"])


if __name__ == "__main__":
    unittest.main()
