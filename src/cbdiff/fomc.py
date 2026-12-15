"""FOMC statements from federalreserve.gov: meeting calendar and statement pages."""

from __future__ import annotations

import datetime as dt
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from ._html import MONTHS, clean
from .fetch import Fetcher
from .statement import Meeting, Statement

CALENDAR_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
# The calendar gains a link on every meeting day.
_CALENDAR_MAX_AGE = 3600.0

_HOST = "www.federalreserve.gov"
# On the calendar, the link labelled "HTML" under "Statement:" points here.
# Other releases use the same pattern (the 2025 notation vote on the
# longer-run goals is monetary20250822a.htm), so the label matters too.
_STATEMENT_PATH = re.compile(r"/newsevents/pressreleases/monetary(\d{4})(\d{2})(\d{2})[a-z]\.htm")
_DATE = re.compile(r"([A-Za-z]+) (\d{1,2}), (\d{4})")
# The press-release template adds a contact line below the statement.
_CONTACT_LINE = "For media inquiries"
# Blocks of the article that hold no statement text: the heading (date, title,
# release time, share menu) and the "Related Information" side panel.
_ASIDES = frozenset({"heading", "panel"})
# Elements that cannot sit inside a paragraph: opening one ends the paragraph,
# which matters because the template leaves some <p> tags unclosed.
_BLOCKS = frozenset({"p", "div", "ul", "ol", "li", "table", "h1", "h2", "h3", "h4", "h5", "h6"})


class Calendar:
    """The statements linked from the calendar page, read through ``pages``.

    The page is downloaded once, on first use, and a cached copy is reused
    for an hour.
    """

    def __init__(self, pages: Fetcher) -> None:
        self._pages = pages
        self._meetings: list[Meeting] | None = None

    def years(self) -> list[int]:
        """Years that have at least one statement, in ascending order."""
        return sorted({meeting.date.year for meeting in self._all()})

    def year(self, year: int) -> list[Meeting]:
        """Statements released in ``year``, oldest first."""
        return [meeting for meeting in self._all() if meeting.date.year == year]

    def _all(self) -> list[Meeting]:
        if self._meetings is None:
            self._meetings = parse_calendar(self._pages.get(CALENDAR_URL, max_age=_CALENDAR_MAX_AGE))
        return self._meetings


def parse_calendar(html: str) -> list[Meeting]:
    """Statements listed on the FOMC calendar page, oldest first.

    Meetings without a statement yet, and other press releases linked from the
    calendar, are left out.
    """
    parser = _LinkParser()
    parser.feed(html)
    parser.close()

    meetings: dict[dt.date, Meeting] = {}
    for href, label in parser.links:
        if label != "HTML":
            continue
        url = urlsplit(urljoin(CALENDAR_URL, href))
        match = _STATEMENT_PATH.fullmatch(url.path)
        if url.scheme != "https" or url.netloc != _HOST or match is None:
            continue
        date = dt.date(*(int(part) for part in match.groups()))
        meetings[date] = Meeting(date, f"https://{_HOST}{url.path}")
    return [meetings[date] for date in sorted(meetings)]


def parse_statement(html: str) -> Statement:
    """Extract date, title and text from a statement page.

    The release time, the media-contact line and links to related documents
    (a paragraph that is nothing but a link, such as the one to the
    implementation note) belong to the press-release template, not to the
    statement, and are dropped. Raises ``ValueError`` when the page does not
    look like a statement.
    """
    parser = _StatementParser()
    parser.feed(html)
    parser.close()

    paragraphs = tuple(
        text
        for text, linked in ((clean(text), clean(linked)) for text, linked in parser.paragraphs)
        if text and text != linked and not text.startswith(_CONTACT_LINE)
    )
    date = _parse_date(clean(parser.date))
    if date is None or not paragraphs:
        raise ValueError("this page does not look like an FOMC statement")
    return Statement(date, clean(parser.title), paragraphs)


def _parse_date(text: str) -> dt.date | None:
    """Read "December 09, 2026" without depending on the locale."""
    match = _DATE.fullmatch(text)
    if match is None or match.group(1).lower() not in MONTHS:
        return None
    try:
        return dt.date(int(match.group(3)), MONTHS[match.group(1).lower()], int(match.group(2)))
    except ValueError:
        return None


class _LinkParser(HTMLParser):
    """Collects every link as ``(href, label)``."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._label: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._label = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._label.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.links.append((self._href, clean("".join(self._label))))
            self._href = None


class _StatementParser(HTMLParser):
    """Collects date, title and body paragraphs from ``<div id="article">``.

    Each paragraph is kept as ``[text, linked]``, where ``linked`` is the part
    of the text that sits inside links.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.date = ""
        self.title = ""
        self.paragraphs: list[list[str]] = []
        self._depth = 0  # <div> nesting inside the article; 0 means outside
        self._aside_depth: int | None = None
        self._field: str | None = None  # "date", "title", "paragraph" or None
        self._in_link = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if tag == "div":
            if self._depth:
                self._depth += 1
                if self._aside_depth is None and _ASIDES.intersection(classes):
                    self._aside_depth = self._depth
            elif attributes.get("id") == "article":
                self._depth = 1
        if not self._depth:
            return

        if tag in _BLOCKS:
            self._field = None
        if tag == "a":
            self._in_link = True
        elif tag == "br":
            self.handle_data(" ")
        elif tag == "p" and "article__time" in classes:
            self._field = "date"
        elif tag == "h3" and "title" in classes:
            self._field = "title"
        elif tag == "p" and self._aside_depth is None:
            self._field = "paragraph"
            self.paragraphs.append(["", ""])

    def handle_endtag(self, tag: str) -> None:
        if not self._depth:
            return
        if tag in _BLOCKS:
            self._field = None
        if tag == "a":
            self._in_link = False
        elif tag == "div":
            if self._aside_depth == self._depth:
                self._aside_depth = None
            self._depth -= 1

    def handle_data(self, data: str) -> None:
        if self._field == "date":
            self.date += data
        elif self._field == "title":
            self.title += data
        elif self._field == "paragraph":
            self.paragraphs[-1][0] += data
            if self._in_link:
                self.paragraphs[-1][1] += data
