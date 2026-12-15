"""ECB monetary policy decisions from ecb.europa.eu: yearly lists and press releases."""

from __future__ import annotations

import datetime as dt
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from .statement import Meeting, Statement

INDEX_URL = "https://www.ecb.europa.eu/press/govcdec/mopo/html/index.en.html"

_HOST = "www.ecb.europa.eu"
# The index page loads one list per year from an address of this form.
_YEAR_LIST = re.compile(r"/press/govcdec/mopo/(\d{4})/html/index_include\.en\.html")
# In a yearly list, the press release of a meeting carries this title (in
# 2016 once as "Monetary Policy Decisions"). The lists also link accounts,
# combined PDFs and other press releases.
_DECISION_TITLE = "monetary policy decisions"
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_WHITESPACE = re.compile(r"\s+")
_MONTHS = {
    name: number
    for number, name in enumerate(
        (
            "january", "february", "march", "april", "may", "june", "july",
            "august", "september", "october", "november", "december",
        ),
        start=1,
    )
}
_DATE = re.compile(r"(\d{1,2}) ([A-Za-z]+) (\d{4})")
# The publication date sits in an element of one of these classes: a <div>
# above the text until 2016, later a <p> at its top or an <li> in the heading.
_DATE_CLASSES = frozenset({"ecb-publicationDate", "ecb-pressContentPubDate"})
# Elements that cannot sit inside a paragraph: opening or closing one ends
# the paragraph being read.
_BLOCKS = frozenset(
    {"p", "div", "article", "ul", "ol", "li", "dl", "dt", "dd", "table", "h1", "h2", "h3", "h4", "h5", "h6"}
)
# Elements of the body whose text is kept, each as a paragraph of its own.
_TEXT_BLOCKS = frozenset({"p", "li", "h2", "h3", "h4", "h5", "h6"})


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
    """
    parser = _ReleaseParser()
    parser.feed(html)
    parser.close()

    paragraphs = tuple(text for text in map(_clean, parser.paragraphs) if text.strip("* "))
    date = _parse_date(_clean(parser.date))
    if date is None or not paragraphs:
        raise ValueError("this page does not look like an ECB press release")
    return Statement(date, _clean(parser.title), paragraphs)


def _clean(text: str) -> str:
    return _WHITESPACE.sub(" ", text).strip()


def _parse_date(text: str) -> dt.date | None:
    """Read "29 October 2026" without depending on the locale."""
    match = _DATE.fullmatch(text)
    if match is None or match.group(2).lower() not in _MONTHS:
        return None
    try:
        return dt.date(int(match.group(3)), _MONTHS[match.group(2).lower()], int(match.group(1)))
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
            self.entries.append((self._date, self._href, _clean("".join(self._label))))
            self._href = None
        elif tag == "div":
            self._in_title = False


class _ReleaseParser(HTMLParser):
    """Collects date, title and body paragraphs from the ``<main>`` block.

    The body is what sits in ``<div class="section">`` inside ``<main>``. Title
    and date are read wherever they are in ``<main>``, because the date moved
    between layouts.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.date = ""
        self.title = ""
        self.paragraphs: list[str] = []
        self._in_main = False
        self._depth = 0  # <div> nesting inside the body; 0 means outside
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
            elif "section" in classes:
                self._depth = 1
        if tag in _BLOCKS:
            self._field = None
        if tag == "br":
            self.handle_data(" ")
        elif _DATE_CLASSES.intersection(classes):
            self._field = "date"
        elif tag == "h1" and not self.title:
            self._field = "title"
        elif self._depth and tag in _TEXT_BLOCKS:
            self._field = "paragraph"
            self.paragraphs.append("")

    def handle_endtag(self, tag: str) -> None:
        if not self._in_main:
            return
        if tag in _BLOCKS or tag == "main":
            self._field = None
        if tag == "main":
            self._in_main = False
        elif tag == "div" and self._depth:
            self._depth -= 1

    def handle_data(self, data: str) -> None:
        if self._field == "date":
            self.date += data
        elif self._field == "title":
            self.title += data
        elif self._field == "paragraph":
            self.paragraphs[-1] += data
