"""Run with: python3 -m unittest discover -s tests

How much an extension may do without a person, and ./factory mode (SPEC-013). A factory's files in a temporary folder.
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import check_setup  # noqa: E402
import extension_hooks as eh  # noqa: E402
import extensions as ext  # noqa: E402
import modes  # noqa: E402
import test_extensions as te  # noqa: E402

ALL = {mode: "What it does in {}".format(mode) for mode in modes.MODES}
SOME = {"ask": "Waits", "warn": "Mostly alone"}
HOOK = {"at": "pre:discover", "script": "scripts/notes.py", "help": "Notes"}


class Offering(unittest.TestCase):
    def test_they_are_recorded_and_listed(self):
        plan = ext.plan_add(te.empty(), te.extension(modes=SOME), te.SOURCE, te.FILES, dict(te.CORE))
        self.assertEqual(plan.manifest["extensions"]["notes"]["modes"], SOME)
        body = ext.pr_body("add", "notes", plan, te.SOURCE)
        for words in ("It starts in `ask`", "`warn`: Mostly alone", "`./factory mode notes`"):
            self.assertIn(words, body)
        self.assertNotIn("modes", te.added()[0]["extensions"]["notes"])
        ext.read_manifest(ext.write_manifest(plan.manifest))
        gone = ext.plan_remove(plan.manifest, "notes", te.applied(dict(te.CORE), plan))
        self.assertEqual(ext.write_manifest(gone.manifest), te.CORE["factory.json"].decode())

    def test_a_bad_one_is_refused_by_add_update_and_the_manifest(self):
        manifest, tree = te.added()
        for bad in ({"warn": "x"}, dict(SOME, turbo="x"), {"ask": ""}, {"ask": "a\nb"}, {"ask": 3}, ["ask"], []):
            with self.subTest(bad):
                with self.assertRaises(ext.Refused):
                    ext.plan_add(te.empty(), te.extension(modes=bad), te.SOURCE, te.FILES, dict(te.CORE))
                with self.assertRaises(ext.Refused):
                    ext.plan_update(manifest, te.extension(modes=bad), te.SOURCE, te.FILES, tree)
                edited = json.loads(json.dumps(manifest))
                edited["extensions"]["notes"]["modes"] = bad
                with self.assertRaises(ext.Refused):
                    ext.read_manifest(json.dumps(edited))

    def test_an_update_shows_what_changed(self):
        plan = ext.plan_add(te.empty(), te.extension(modes=ALL), te.SOURCE, te.FILES, dict(te.CORE))
        now = ext.plan_update(plan.manifest, te.extension(modes=SOME), te.SOURCE, te.FILES, te.applied(dict(te.CORE), plan))
        body = ext.pr_body("update", "notes", now, te.SOURCE, before=plan.manifest["extensions"]["notes"])
        self.assertIn("`warn`: Mostly alone\n  - It was: What it does in warn", body)
        self.assertIn("`auto` is gone", body)


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.said = []
        self.offer(ALL)

    def offer(self, offered, **more):
        plan = ext.plan_add(te.empty(), te.extension(modes=offered, **more), te.SOURCE, te.FILES, dict(te.CORE))
        (self.root / "factory.json").write_text(ext.write_manifest(plan.manifest), encoding="utf-8")

    def settings(self, value):
        (self.root / "loop.json").write_text(json.dumps(value), encoding="utf-8")

    def held(self):
        path = self.root / "loop.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def change(self, mode, yes=False, typed=None):
        """typed is what a person answers at a terminal; None is no terminal."""
        self.said.clear()
        stdin = io.StringIO(typed or "")
        stdin.isatty = lambda: typed is not None
        with mock.patch.object(sys, "stdin", stdin), contextlib.redirect_stdout(io.StringIO()):
            return modes.change(self.root, "notes", mode, yes, self.said.append)

    def text(self):
        return "\n".join(self.said)


class Changing(Case):
    def test_toward_auto_asks_and_away_from_it_doesnt(self):
        for start, end in [(a, b) for a in modes.MODES for b in modes.MODES if a != b]:
            looser = modes.MODES.index(end) > modes.MODES.index(start)
            before = {"base": "dev", "hooks": [], "modes": {"notes": start}}
            after = {"base": "dev", "hooks": [], "modes": {"notes": end}}
            with self.subTest(start=start, end=end):
                self.settings(before)
                self.assertEqual(self.change(end), 2 if looser else 0)
                self.assertEqual(self.held(), before if looser else after)
                self.assertIn(ALL[end], self.text())
                self.settings(before)
                self.assertEqual(self.change(end, typed="n\n"), 2 if looser else 0)
                self.assertEqual(self.change(end, typed="y\n"), 0)
                self.assertEqual(self.held(), after)
                self.settings(before)
                if looser and start == "strict":
                    with self.assertRaisesRegex(ext.Refused, "typed at a terminal"):
                        self.change(end, yes=True)
                    self.assertEqual(self.held(), before)
                else:
                    self.assertEqual(self.change(end, yes=True), 0)
                    self.assertEqual(self.held(), after)

    def test_saying_ask_out_loud_is_kept(self):
        self.assertEqual(self.change("ask"), 0)
        self.assertEqual(self.held(), {"modes": {"notes": "ask"}})
        self.change("ask")
        self.assertEqual(self.said, ["notes is already on ask"])

    def test_out_of_a_bad_value_always_asks(self):
        self.settings({"modes": {"notes": "atuo"}})
        self.assertEqual(self.change("report"), 2)
        self.assertEqual(self.change("report", yes=True), 0)

    def test_what_it_refuses(self):
        self.offer(SOME)
        for mode in ("auto", "turbo"):
            with self.subTest(mode), self.assertRaisesRegex(ext.Refused, "It has ask, warn"):
                self.change(mode, yes=True)
        (self.root / "factory.json").write_text(ext.write_manifest(te.added()[0]), encoding="utf-8")
        with self.assertRaisesRegex(ext.Refused, "has no modes"):
            self.change("ask")
        with self.assertRaisesRegex(ext.Refused, "isn't on"):
            modes.show(self.root, "voice")
        self.assertIsNone(self.held())


class Keeping(Case):
    def test_the_one_set_or_ask(self):
        self.assertEqual(modes.current({}, "notes", self.root), ("ask", False))
        self.assertEqual(modes.current({"modes": {"jots": "auto"}}, "notes", self.root), ("ask", False))
        for mode in modes.MODES:
            self.assertEqual(modes.current({"modes": {"notes": mode}}, "notes", self.root), (mode, True))

    def test_never_a_guess(self):
        for bad in ("atuo", "AUTO", "", None, True, ["auto"], {}):
            with self.subTest(bad), self.assertRaises(ext.Refused):
                modes.current({"modes": {"notes": bad}}, "notes", self.root)
        for bad in ("auto", [], None):
            with self.subTest(bad), self.assertRaises(ext.Refused):
                modes.current({"modes": bad}, "notes", self.root)
        self.offer(SOME)
        with self.assertRaisesRegex(ext.Refused, "ask, warn"):
            modes.current({"modes": {"notes": "report"}}, "notes", self.root)
        (self.root / "factory.json").unlink()
        with self.assertRaisesRegex(ext.Refused, "it has none"):
            modes.current({"modes": {"notes": "report"}}, "notes", self.root)

    def test_guarded_files(self):
        yes = [".env", "app/.env.local", "certs/site.pem", "deploy.KEY", "infra/main.tf", "Dockerfile", "web/Dockerfile.dev",
               "azure-pipelines.yml", "ci/azure-pipelines-prod.yaml", ".github/workflows/ci.yml", ".github/actions/x/action.yml",
               ".githooks/pre-commit", ".claude/settings.json", "loop.json", "factory.json", "src/auth/session.py",
               "src/OAuthClient.ts", "authorize.py", "web/login.html", "sign-in.tsx", "signIn.tsx", "SignIn/index.ts",
               "lib/secrets.py", "credentials.json", "reset_password.py"]
        no = ["app.py", "docs/authors.md", "src/author.py", "README.md", ".github/CODEOWNERS", "keyboard.py", "environment.py",
              "src/signing.py", "src/design_index.py", "terraform.md", "docs/dockerfile-tips/index.md"]
        self.assertEqual(modes.guarded(yes + no, {}), yes)
        self.assertEqual(modes.guarded(["billing/a/b.py", "app.py"], {"guarded": ["Billing/**"]}), ["billing/a/b.py"])
        for bad in ("billing", [3], [""], {}):
            with self.subTest(bad), self.assertRaises(ext.Refused):
                modes.guarded(["app.py"], {"guarded": bad})


class Showing(Case):
    def show(self, *name):
        self.said.clear()
        modes.show(self.root, *name, out=self.said.append)
        return self.text()

    def test_each_one_and_its_modes(self):
        self.assertEqual(self.show(), "notes: ask, not set. What it does in ask")
        self.settings({"modes": {"notes": "warn"}})
        self.assertEqual(self.show(), "notes: warn. What it does in warn")
        self.assertIn("  report: What it does in report", self.show("notes"))
        self.settings({"modes": {"notes": "atuo"}})
        self.assertIn("won't run until that's fixed", self.show())
        self.offer({})
        self.settings({})
        self.assertIn("None of the extensions", self.show())

    def test_a_persons_own_hook_is_named_while_no_mode_is_set(self):
        own = {"at": "pre:discover", "run": "python3 scripts/notes.py run --send"}
        self.settings({"hooks": [own]})
        self.assertIn(json.dumps(own), self.show())
        self.settings({"hooks": [own], "modes": {"notes": "ask"}})
        self.assertNotIn("--send", self.show())

    def test_turning_a_hook_on_says_the_mode_it_will_run_in(self):
        self.offer(ALL, hooks={"answer": HOOK})
        self.settings({"modes": {"notes": "warn"}})
        eh.turn_on(self.root, "notes", yes=True, out=self.said.append)
        self.assertIn("in the mode notes is in, warn: What it does in warn", self.text())

    def test_the_setup_check(self):
        self.assertEqual(check_setup.check_modes(self.root)[0], "PASS")
        self.settings({"modes": {"notes": "auto"}, "guarded": ["billing/**"]})
        self.assertEqual(check_setup.check_modes(self.root)[0], "PASS")
        for bad in ({"modes": {"notes": "x"}}, {"modes": {"jots": "ask"}}, {"modes": []}, {"guarded": "x"}):
            self.settings(bad)
            with self.subTest(bad):
                self.assertEqual(check_setup.check_modes(self.root)[0], "FAIL")
        (self.root / "loop.json").write_text("{", encoding="utf-8")
        self.assertIsNone(check_setup.check_modes(self.root))

    def test_as_a_command(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(modes.main([], self.root), 0)
            self.assertEqual(modes.main(["notes", "auto", "--yes"], self.root), 0)
            self.assertEqual(modes.main(["notes", "turbo"], self.root), 1)
        self.assertIn("notes is on auto from its next run", out.getvalue())
        self.assertIn("REFUSED: notes has no mode called turbo", err.getvalue())


class RoundTrip(te.Repos):
    def test_an_update_that_drops_the_mode_in_use_is_refused_and_remove_takes_it_out(self):
        path = self.source / "extensions" / "notes" / "extension.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))

        def offer(offered):
            path.write_text(json.dumps(dict(manifest, modes=offered)), encoding="utf-8")
            te.commit_all(self.source, "modes")
        offer(ALL)
        self.add()
        self.merge("extension/add-notes")
        settings = self.work / "loop.json"
        settings.write_text(json.dumps({"base": "main", "modes": {"notes": "report"}}), encoding="utf-8")
        for offered, words in ((SOME, "to one it keeps .*ask, warn"), ({}, "Take it out of loop.json")):
            offer(offered)
            with self.subTest(offered), self.assertRaisesRegex(ext.Refused, words):
                ext.update(self.work, "notes", allow_file=True, out=self.said.append)
        ext.remove(self.work, "notes", dry_run=True, out=self.said.append)
        self.assertIn("modes", json.loads(settings.read_text(encoding="utf-8")))
        with mock.patch.object(ext, "land", side_effect=ext.Refused("no network")), \
                self.assertRaisesRegex(ext.Partly, "Its mode, report, isn't set. To have that back: ./factory mode notes report"):
            ext.remove(self.work, "notes", out=self.said.append)
        self.assertEqual(json.loads(settings.read_text(encoding="utf-8")), {"base": "main"})
        ext.remove(self.work, "notes", out=self.said.append)


if __name__ == "__main__":
    unittest.main()
