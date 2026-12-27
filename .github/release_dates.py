"""Use the GitHub publication day in UTC on a built Starlight releases page.

    python3 .github/release_dates.py dist/skeleton/releases/index.html releases.json

Supply the GitHub releases array for all displayed tags. Run after rendering and
before deployment. Only date text in release headers is replaced.
"""
import argparse
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

TAGS = "https://github.com/SanvioLabs/sanvio-factory-skeleton/releases/tag/"
MONTHS = "January February March April May June July August September October November December".split()
STAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:[0-5]\d)")
LABEL = re.compile(r"\s*(\d{1,2} [A-Za-z]+ \d{4}(?: UTC)?)\s*·\s*")


def publication_day(tag, stamp):
    try:
        if not isinstance(stamp, str) or not STAMP.fullmatch(stamp):
            raise ValueError
        day = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise ValueError("Missing or invalid published_at for " + tag) from None
    return f"{day.day} {MONTHS[day.month - 1]} {day.year} UTC"


class Headers(HTMLParser):
    """Locate each numeric release heading's date without reserializing the HTML."""
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.lines = [0] + [m.end() for m in re.finditer("\n", page)]
        self.depth = 0
        self.articles = 0
        self.heading = None
        self.pending = None
        self.start = None
        self.labels = {}

    def source_offset(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, name, attrs):
        attrs = dict(attrs)
        if name == "div" and "sl-markdown-content" in (attrs.get("class") or "").split():
            self.articles += 1
            self.depth = 1
        elif not self.depth:
            return
        elif name == "div":
            self.depth += 1
        elif name == "h2":
            if self.pending or self.heading:
                raise ValueError("Incomplete release heading or missing date")
            self.heading = (attrs.get("id"), self.source_offset() + len(self.get_starttag_text()))
        elif name == "p" and self.pending:
            self.start = self.source_offset() + len(self.get_starttag_text())
        elif name == "a" and self.pending and self.start is not None:
            href = attrs.get("href") or ""
            tag = self.pending
            if href != TAGS + tag or tag in self.labels:
                raise ValueError("Unexpected or duplicate GitHub tag for heading " + self.pending)
            label = LABEL.fullmatch(self.page, self.start, self.source_offset())
            if not label:
                raise ValueError("Unexpected release date layout for " + tag)
            self.labels[tag] = label.span(1)
            self.start = self.pending = None

    def handle_endtag(self, name):
        if name == "h2" and self.heading:
            anchor, start = self.heading
            title = self.page[start:self.source_offset()].strip()
            self.heading = None
            if re.fullmatch(r"\d{4}\.\d{2}(?:\.\d+)?", title):
                if title.replace(".", "") != anchor:
                    raise ValueError("Heading ID does not match release " + title)
                self.pending = title
            elif anchor != "coming-next":
                raise ValueError("Unexpected release heading")
        if name == "p" and self.start is not None:
            raise ValueError("Missing GitHub link for heading " + self.pending)
        if name == "div" and self.depth:
            self.depth -= 1


def render(page, releases):
    headers = Headers(page)
    headers.feed(page)
    headers.close()
    if headers.articles != 1 or headers.depth or headers.heading or headers.pending or not headers.labels:
        raise ValueError("Expected one complete releases article with dated GitHub links")
    if not isinstance(releases, list):
        raise ValueError("Expected a GitHub releases array")
    published = {}
    for release in releases:
        if not isinstance(release, dict) or not isinstance(release.get("tag_name"), str):
            raise ValueError("Expected a GitHub release with tag_name")
        tag = release["tag_name"]
        if tag in published:
            raise ValueError("Duplicate release metadata for " + tag)
        published[tag] = release.get("published_at")
    pieces, last = [], 0
    for tag, (start, end) in headers.labels.items():
        pieces.extend((page[last:start], publication_day(tag, published.get(tag))))
        last = end
    return "".join(pieces) + page[last:]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("page", type=Path)
    parser.add_argument("releases", type=Path)
    args = parser.parse_args()
    try:
        original = args.page.read_bytes().decode("utf-8")
        result = render(original, json.loads(args.releases.read_text(encoding="utf-8")))
    except ValueError as error:
        parser.error(str(error))
    if result != original:
        args.page.write_bytes(result.encode("utf-8"))
