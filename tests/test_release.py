"""The monthly release's dates and draft notes (.github/release.py)."""
import datetime
import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import quiet_git  # noqa: E402,F401 (git does no upkeep behind a test that removes its repo)

SCRIPT = ROOT / ".github" / "release.py"
spec = importlib.util.spec_from_file_location("release", SCRIPT)
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)

OLD = "# What's new\n\nNewest first.\n\n## 2026-12-01 · Old one\n\nAlready out.\n\n**Do:** nothing.\n"
NEW = OLD.replace("Newest first.\n", """Newest first.

## 2026-12-20 · A new check

It reads [`a.py`](scripts/a.py) and
says what's wrong.

More detail nobody needs here.

**Do:** run
`python3 a.py`.

## 2026-12-10: Quiet one.

Nothing to act on.

**Do:** nothing.
""")


notice_spec = importlib.util.spec_from_file_location("notice", SCRIPT.with_name("release_notice.py"))
notice = importlib.util.module_from_spec(notice_spec)
notice_spec.loader.exec_module(notice)


class TestNotice(unittest.TestCase):
    intro = '<nav><a href="#coming-next">Preview</a></nav>\r\n<div class="sl-markdown-content"><p>Intro</p>'
    preview = ('<div class="sl-heading-wrapper level-h2"><h2 id="coming-next">Coming next</h2>'
               '<a href="#coming-next">Link</a></div><ul><li><a href="one">One</a></li></ul>')
    stable = '<div class="sl-heading-wrapper"><h2 id="2026124">2026.12.4</h2></div></div>'

    def test_the_notice_is_outside_the_heading_once_and_its_link_is_stable(self):
        page = self.intro + self.preview + self.stable
        changed = notice.add_notice(page)
        self.assertEqual(changed, self.intro + notice.NOTICE + "\n" + self.preview + self.stable)
        self.assertEqual(changed, notice.add_notice(changed))
        self.assertIn('aria-label="Security update"', changed)
        self.assertIn("https://docs.sanviolabs.com/skeleton/releases/#2026124", changed)
        for word in ("non-Claude", "Codex", "Restart", "open pull requests"):
            self.assertIn(word, changed)

    def test_a_page_without_a_preview_stays_unchanged(self):
        page = self.intro + self.stable
        self.assertEqual(notice.add_notice(page), page)

    def test_unrecognized_pages_are_refused(self):
        for preview in (self.preview * 2, self.preview.replace("coming-next", "next"),
                        self.preview.replace("h2", "h3"), self.preview.replace("sl-heading-wrapper", "unknown")):
            with self.assertRaises(ValueError):
                notice.add_notice(self.intro + preview + self.stable)
        with self.assertRaises(ValueError):
            notice.add_notice(self.intro + self.preview + "</div>")


class TestRelease(unittest.TestCase):
    def test_one_cut_a_month_a_week_before_its_last_tuesday(self):
        day, cuts = datetime.date(2027, 1, 1), []
        while day.year == 2027:
            if release.version(day):
                cuts.append((day, release.version(day)))
            day += datetime.timedelta(days=1)
        self.assertEqual(len(cuts), 12)
        self.assertEqual(cuts[0], (datetime.date(2027, 1, 19), "2027.01"))
        self.assertEqual(cuts[2], (datetime.date(2027, 3, 23), "2027.03"))  # a month with five Tuesdays

    def test_the_notes_carry_only_what_is_new(self):
        notes = release.notes(OLD, NEW)
        self.assertNotIn("Old one", notes)
        self.assertIn("- **A new check.** It reads `a.py` and says what's wrong.\n", notes)
        self.assertIn("- **Quiet one.** Nothing to act on.\n", notes)
        self.assertNotIn("More detail", notes)

    def test_only_entries_that_ask_for_something_are_things_to_do(self):
        asks = release.notes(OLD, NEW).split("## What's new")[0]
        self.assertIn("- **A new check:** run `python3 a.py`.\n", asks)
        self.assertNotIn("Quiet one", asks)
        self.assertNotIn("What you need to do", release.notes(OLD, OLD))

    def test_conditional_actions_survive_a_leading_nothing(self):
        for text in ("nothing, unless you use a linked checkout.",
                     "Nothing here. Run\n`./factory update projects`."):
            with self.subTest(text=text):
                fresh = NEW.replace("**Do:** nothing.", "**Do:** " + text, 1)
                actions = release.notes(OLD, fresh).split("## What's new")[0]
                self.assertIn(" ".join(text.split()), actions)

    def test_a_standalone_nothing_still_means_no_action(self):
        for text in ("nothing", "  NOTHING.  ", "Nothing."):
            with self.subTest(text=text):
                self.assertEqual(release.to_do("**Do:** " + text), "")

    def test_a_long_month_still_fits_a_pull_request(self):
        many = "".join("## 2026-12-20: Entry {}\n\n{}\n\n**Do:** {}\n\n".format(n, "word " * 90, "step " * 40)
                       for n in range(300))
        notes = release.notes(OLD, many)
        self.assertLessEqual(len(notes), release.LIMIT)
        self.assertIn("- Entry 299\n", notes)

    def test_this_repos_changelog_reads(self):
        text = (SCRIPT.parent.parent / "CHANGELOG.md").read_text(encoding="utf-8")
        headings = [line for line in text.splitlines() if line.startswith("## 20")]
        self.assertEqual(len(release.entries(text)), len(headings))

    def test_an_extension_that_isnt_out_is_named(self):
        known = '{"b": {"repo": "https://github.com/x/y", "ref": "main", "path": "b"}, "a": {"path": "gone"}}'
        self.assertEqual(release.sources(known, lambda source: "404" if source["path"] == "gone" else None),
                         ["a can't be added by name: 404"])
        with mock.patch.object(release.urllib.request, "urlopen", return_value=io.BytesIO(b"{}")) as opened:
            self.assertIsNone(release.there({"repo": "https://github.com/x/y", "ref": "main", "path": "extensions/b"}))
        self.assertEqual(opened.call_args[0][0], "https://raw.githubusercontent.com/x/y/main/extensions/b/extension.json")
        with mock.patch.object(release.urllib.request, "urlopen", side_effect=OSError("no network")):
            self.assertIn("no network", release.there({"repo": "https://github.com/x/y", "ref": "main", "path": "b"}))


class Changelog(unittest.TestCase):
    def test_a_factorys_entry_and_a_releases_merge_without_a_conflict(self):
        head, first = "# What's new\n\n", "## 2026-12-01 \u00b7 First\n\nText.\n"
        ours, theirs = "## 2026-12-20 \u00b7 Ours\n\nOurs.\n\n", "## 2027-01-19 \u00b7 Theirs\n\nTheirs.\n\n"
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            def git(*args):
                subprocess.run(("git", "-c", "user.name=t", "-c", "user.email=t@example.test") + args, cwd=tmp, check=True,
                               capture_output=True)
            def entry(text, branch):
                git("switch", "-q", "-C", branch, "start")
                (repo / "CHANGELOG.md").write_text(head + text + first, encoding="utf-8")
                git("commit", "-q", "-am", branch)
            git("init", "-q", "-b", "start")
            (repo / ".gitattributes").write_bytes((ROOT / ".gitattributes").read_bytes())
            (repo / "CHANGELOG.md").write_text(head + first, encoding="utf-8")
            git("add", "-A")
            git("commit", "-q", "-m", "start")
            entry(theirs, "release")
            entry(ours, "factory")
            git("merge", "-q", "--no-edit", "release")
            text = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
        for part in (head, ours.strip(), theirs.strip(), first):
            self.assertEqual(text.count(part), 1, text)


date_spec = importlib.util.spec_from_file_location("dates", SCRIPT.with_name("release_dates.py"))
dates = importlib.util.module_from_spec(date_spec)
date_spec.loader.exec_module(dates)


class TestReleaseDates(unittest.TestCase):
    header = ('<div><h2 id="2026121">2026.12.1</h2><a href="#2026121">Link</a></div>\r\n'
              '<p>24 December 2026 · <a href="' + dates.TAGS + '2026.12.1">On GitHub</a></p>')
    page = ('<nav>24 December 2026</nav><div class="sl-markdown-content"><h2 id="coming-next">Soon</h2>'
            + header + '<p>24 December 2026</p></div>')
    record = {"tag_name": "2026.12.1", "published_at": "2026-12-25T00:53:13Z"}

    def test_the_published_day_is_in_utc_and_only_the_date_label_changes(self):
        out = dates.render(self.page, [self.record])
        self.assertEqual(out, self.page.replace("24 December 2026 ·", "25 December 2026 UTC ·"))
        self.assertEqual(out, dates.render(out, [self.record]))

    def test_offsets_cross_a_year_boundary_in_both_directions(self):
        day = dates.publication_day
        self.assertEqual(day("a", "2027-01-01T00:30:00+01:00"), "31 December 2026 UTC")
        self.assertEqual(day("b", "2026-12-31T22:30:00-03:00"), "1 January 2027 UTC")

    def test_missing_invalid_or_ambiguous_metadata_fails(self):
        for stamp in (None, "", "2026-12-25", "2026-12-25T00:53:13", "2026-02-30T00:00:00Z",
                      "2026-12-25T00:53:13+01:60"):
            with self.assertRaisesRegex(ValueError, "published_at"):
                dates.render(self.page, [dict(self.record, published_at=stamp)])
        for data in ([], {}, [self.record, self.record], [{"tag_name": "other"}]):
            with self.assertRaises(ValueError):
                dates.render(self.page, data)

    def test_a_second_release_cannot_be_skipped_or_dated_under_the_wrong_title(self):
        second = self.header.replace("2026121", "2026122").replace("2026.12.1", "2026.12.2")
        rows = [self.record, dict(self.record, tag_name="2026.12.2")]
        page = self.page.replace(self.header, self.header + second)
        self.assertEqual(dates.render(page, rows).count("25 December 2026 UTC"), 2)
        for broken in (page.replace('id="2026122"', 'id="changed"'),
                       page.replace(">2026.12.2<", ">2026.12.3<"),
                       page.replace("tag/2026.12.2", "tag/2026.12.1")):
            with self.assertRaises(ValueError):
                dates.render(broken, rows)

    def test_missing_or_mismatched_headers_fail(self):
        for page in ("<p>date</p>", self.page.replace("2026121", "2026122"),
                     self.page.replace(" · ", " / "), self.page.replace(dates.TAGS, "other/")):
            with self.assertRaises(ValueError):
                dates.render(page, [self.record])


if __name__ == "__main__":
    unittest.main()
