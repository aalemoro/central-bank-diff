"""ECB monetary policy decisions from ecb.europa.eu: yearly lists and press releases."""

from __future__ import annotations

import datetime as dt
import re
import time
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from ._html import MONTHS, clean
from .fetch import Fetcher
from .statement import Meeting, Statement

INDEX_URL = "https://www.ecb.europa.eu/press/govcdec/mopo/html/index.en.html"
# The ECB has set monetary policy since January 1999. The index also names
# lists for 1990 to 1998; they are not read.
FIRST_YEAR = 1999
# The robots.txt of www.ecb.europa.eu asks for five seconds between two
# requests ("Crawl-delay: 5").
REQUEST_DELAY = 5.0
# The index gains a list once a year, and the list of the running year gains
# an entry on every meeting day.
_LIST_MAX_AGE = 3600.0

_HOST = "www.ecb.europa.eu"
# The index page loads one list per year from an address of this form.
_YEAR_LIST = re.compile(r"/press/govcdec/mopo/(\d{4})/html/index_include\.en\.html")
# In a yearly list, the press release of a meeting carries this title (in
# 2016 once as "Monetary Policy Decisions"). The lists also link accounts,
# combined PDFs and other press releases.
_DECISION_TITLE = "monetary policy decisions"
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_DATE = re.compile(r"(\d{1,2}) ([A-Za-z]+) (\d{4})")
# The publication date sits in an element of one of these classes: a <div>
# above the text until 2016, later a <p> at its top or an <li> in the heading.
_DATE_CLASSES = frozenset({"ecb-publicationDate", "ecb-pressContentPubDate"})
# Elements that cannot sit inside a paragraph: opening or closing one ends
# the paragraph being read.
_BLOCKS = frozenset(
    {"p", "div", "article", "ul", "ol", "li", "dl", "dt", "dd", "table", "h1", "h2", "h3", "h4", "h5", "h6"}
)
# The text of a release sits in blocks of these classes, directly under
# <main>: "section" everywhere, and on 22 April and 21 October 1999 also
# "orderedlist", which holds the numbered decisions after the opening sentence.
_BODY_CLASSES = frozenset({"section", "orderedlist"})
# Blocks the site puts around the text: heading, category, date, embargo line,
# related topics, the contact box and, in 2015 and 2016, a "see also" box of
# links.
_TEMPLATE_CLASSES = _DATE_CLASSES | {
    "title",
    "ecb-pressCategory",
    "embargo",
    "related-topics",
    "address-box",
    "see-also-boxes",
}
_HEADINGS = frozenset({"h2", "h3", "h4", "h5", "h6"})
# Elements of the body whose text is kept, each as a paragraph of its own.
_TEXT_BLOCKS = _HEADINGS | {"p", "li"}
# The release of 6 September 2012 has no date element. Its page is headed
# "PRESS RELEASE" and its text opens with a heading that carries both date
# and title: "6 September 2012 - Monetary policy decisions".
_DATED_HEADING = re.compile(r"(\d{1,2} [A-Za-z]+ \d{4}) - (\S.*)")


class Calendar:
    """The decisions listed on ecb.europa.eu, read through ``pages`` one year at a time.

    The index is downloaded on first use and the list of a year when that year
    is asked for, so comparing two recent decisions costs two small pages, not
    one per year since 1999.
    """

    def __init__(self, pages: Fetcher) -> None:
        self._pages = pages
        self._lists: dict[int, str] | None = None
        self._meetings: dict[int, list[Meeting]] = {}

    def years(self) -> list[int]:
        """Years that have a list of decisions, in ascending order."""
        return sorted(self._index())

    def year(self, year: int) -> list[Meeting]:
        """Decisions published in ``year``, oldest first."""
        if year not in self._meetings:
            url = self._index().get(year)
            self._meetings[year] = [] if url is None else parse_year(self._pages.get(url, max_age=_list_max_age(year)))
        return self._meetings[year]

    def _index(self) -> dict[int, str]:
        if self._lists is None:
            lists = parse_index(self._pages.get(INDEX_URL, max_age=_LIST_MAX_AGE))
            self._lists = {year: url for year, url in lists.items() if year >= FIRST_YEAR}
        return self._lists


def _list_max_age(year: int) -> float:
    """How old a cached copy of the list of ``year`` may be.

    A copy saved after the year ended is final. One saved earlier may lack the
    last decisions of the year and is reused for an hour only.
    """
    year_end = dt.datetime(year + 1, 1, 1, tzinfo=dt.timezone.utc).timestamp()
    return max(_LIST_MAX_AGE, time.time() - year_end)


def parse_index(html: str) -> dict[int, str]:
    """Addresses of the yearly lists that the index page loads, by year.

    The page itself holds no decisions: a script fills it from the lists named
    in its ``data-snippets`` attribute.
    """
    parser = _SnippetParser()
    parser.feed(html)
    parser.close()

    lists: dict[int, str] = {}
    for snippet in parser.snippets:
        url = urlsplit(urljoin(INDEX_URL, snippet.strip()))
        match = _YEAR_LIST.fullmatch(url.path)
        if url.scheme == "https" and url.netloc == _HOST and match is not None:
            lists[int(match.group(1))] = f"https://{_HOST}{url.path}"
    return lists


def parse_year(html: str) -> list[Meeting]:
    """Decisions in one yearly list, oldest first.

    An entry counts when its title is "Monetary policy decisions". Its date is
    the ``isoDate`` of the entry, since the file names changed over the years
    (``pr160310.en.html``, later ``ecb.mp260910~314e508016.en.html``).
    """
    parser = _ListParser()
    parser.feed(html)
    parser.close()

    meetings: dict[dt.date, Meeting] = {}
    for iso_date, href, title in parser.entries:
        url = urlsplit(urljoin(INDEX_URL, href))
        date = _parse_iso_date(iso_date)
        if title.lower() != _DECISION_TITLE or date is None or url.scheme != "https" or url.netloc != _HOST:
            continue
        meetings[date] = Meeting(date, f"https://{_HOST}{url.path}")
    return [meetings[date] for date in sorted(meetings)]


def parse_statement(html: str) -> Statement:
    """Extract date, title and text from the press release of a decision.

    The text is everything in the body of the release, headings and list items
    included, in the order it appears. The rows of asterisks that separate
    parts of recent releases are dropped, and so is whatever the site puts
    around the release: navigation, related topics, the contact box. Raises
    ``ValueError`` when the page does not look like a press release.

    Date and title come from the elements the site marks as such. On a page
    without a date element they are read from the heading that opens the
    text, when it has the form "6 September 2012 - Monetary policy decisions";
    that heading is then not part of the text.
    """
    parser = _ReleaseParser()
    parser.feed(html)
    parser.close()

    blocks = [(tag, text) for tag, text in zip(parser.tags, map(clean, parser.paragraphs)) if text.strip("* ")]
    date = _parse_date(clean(parser.date))
    title = clean(parser.title)
    if not clean(parser.date) and blocks and blocks[0][0] in _HEADINGS:
        heading = _DATED_HEADING.fullmatch(blocks[0][1])
        if heading is not None:
            date, title, blocks = _parse_date(heading.group(1)), heading.group(2), blocks[1:]
    if date is None or not blocks:
        raise ValueError("this page does not look like an ECB press release")
    return Statement(date, title, tuple(text for _, text in blocks))


def unread_blocks(html: str) -> list[str]:
    """Blocks of a press release that ``parse_statement`` neither reads nor knows.

    Each is named by its element and classes, as in ``div.footnotes``. The
    list is empty when everything directly under ``<main>`` is either text of
    the release or one of the blocks the site puts around it. The live check
    reports anything else, so that text in a block of an unfamiliar kind is
    not left out without a word.
    """
    parser = _ReleaseParser()
    parser.feed(html)
    parser.close()
    return parser.unread


def _parse_date(text: str) -> dt.date | None:
    """Read "29 October 2026" without depending on the locale."""
    match = _DATE.fullmatch(text)
    if match is None or match.group(2).lower() not in MONTHS:
        return None
    try:
        return dt.date(int(match.group(3)), MONTHS[match.group(2).lower()], int(match.group(1)))
    except ValueError:
        return None


def _parse_iso_date(text: str) -> dt.date | None:
    if not _ISO_DATE.fullmatch(text):
        return None
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        return None


class _SnippetParser(HTMLParser):
    """Collects the addresses named in ``data-snippets`` attributes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.snippets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.snippets.extend((dict(attrs).get("data-snippets") or "").split(","))


class _ListParser(HTMLParser):
    """Collects every entry of a yearly list as ``(isoDate, href, title)``.

    An entry is a ``<dt isoDate="...">`` followed by a ``<dd>`` whose
    ``<div class="title">`` holds the link. Documents that belong to a meeting
    (its account, the combined PDF) are entries of a list nested in its
    ``<dd>``, each with a ``<dt>`` of its own.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.entries: list[tuple[str, str, str]] = []
        self._date = ""
        self._in_title = False
        self._href: str | None = None
        self._label: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "dt":
            self._date = attributes.get("isodate") or ""
        elif tag == "div":
            self._in_title = "title" in (attributes.get("class") or "").split()
        elif tag == "a" and self._in_title:
            self._href = attributes.get("href") or ""
            self._label = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._label.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.entries.append((self._date, self._href, clean("".join(self._label))))
            self._href = None
        elif tag == "div":
            self._in_title = False


class _ReleaseParser(HTMLParser):
    """Collects date, title and body paragraphs from the ``<main>`` block.

    The body is what sits in the ``<div>`` blocks of ``_BODY_CLASSES`` inside
    ``<main>``. Title and date are read wherever they are in ``<main>``,
    because the date moved between layouts. Blocks outside the body that are
    not among ``_TEMPLATE_CLASSES`` are noted in ``unread``.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.date = ""
        self.title = ""
        self.paragraphs: list[str] = []
        self.tags: list[str] = []  # the element each paragraph was read from
        self.unread: list[str] = []
        self._in_main = False
        self._depth = 0  # <div> nesting inside the body; 0 means outside
        self._outside = 0  # <div> nesting outside the body
        self._field: str | None = None  # "date", "title", "paragraph" or None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "main":
            self._in_main = True
        if not self._in_main:
            return

        classes = (dict(attrs).get("class") or "").split()
        if tag == "div":
            if self._depth:
                self._depth += 1
            elif _BODY_CLASSES.intersection(classes):
                self._depth = 1
            else:
                if not self._outside and not _TEMPLATE_CLASSES.intersection(classes):
                    self.unread.append(".".join(["div", *classes]))
                self._outside += 1
        if tag in _BLOCKS:
            self._field = None
        if tag == "br":
            self.handle_data(" ")
        elif _DATE_CLASSES.intersection(classes):
            self._field = "date"
        elif tag == "h1" and not self.title:
            self._field = "title"
        elif tag in _TEXT_BLOCKS:
            if self._depth:
                self._field = "paragraph"
                self.paragraphs.append("")
                self.tags.append(tag)
            elif not self._outside:
                self.unread.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if not self._in_main:
            return
        if tag in _BLOCKS or tag == "main":
            self._field = None
        if tag == "main":
            self._in_main = False
        elif tag == "div":
            if self._depth:
                self._depth -= 1
            elif self._outside:
                self._outside -= 1

    def handle_data(self, data: str) -> None:
        if self._field == "date":
            self.date += data
        elif self._field == "title":
            self.title += data
        elif self._field == "paragraph":
            self.paragraphs[-1] += data
