"""Shared fixtures: the recorded pages served in place of the network, and a reader for HTML reports."""

import urllib.error
from html.parser import HTMLParser
from pathlib import Path

import pytest

from cbdiff import cli
from cbdiff.fetch import Fetcher

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class Response:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc_info) -> None:
        return None


class RecordedSite:
    """Stands in for the network and logs what was asked for.

    Serves the pages under tests/fixtures, or the ones in ``pages`` when that
    is set, and answers 404 for everything else.
    """

    def __init__(self) -> None:
        self.pages: dict[str, bytes] | None = None
        self.urls: list[str] = []
        self.pauses: list[float] = []

    def __call__(self, request, timeout=None):
        url = request.full_url
        self.urls.append(url)
        if self.pages is not None:
            body = self.pages.get(url)
        else:
            recorded = FIXTURES / url.removeprefix("https://")
            body = recorded.read_bytes() if recorded.is_file() else None
        if body is None:
            raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
        return Response(body)

    def fetcher(self, cache_dir, **options) -> Fetcher:
        """A fetcher that downloads from this site and notes its pauses instead of sleeping."""
        return Fetcher(cache_dir, urlopen=self, monotonic=lambda: 0.0, sleep=self.pauses.append, **options)


class CountingPages:
    """Wraps a fetcher and logs every page it is asked for, cached or not."""

    def __init__(self, pages: Fetcher) -> None:
        self._pages = pages
        self.asked: list[str] = []

    def get(self, url: str, **options) -> str:
        self.asked.append(url)
        return self._pages.get(url, **options)


@pytest.fixture
def recorded_pages():
    """The recorded pages as a read-only cache that counts what is read from it."""
    return CountingPages(Fetcher(FIXTURES, offline=True))


@pytest.fixture
def recorded_site():
    return RecordedSite()


@pytest.fixture
def site(monkeypatch, tmp_path, recorded_site):
    """Route the command's downloads to the recorded pages, with an empty cache."""
    monkeypatch.setattr(cli, "Fetcher", recorded_site.fetcher)
    monkeypatch.setenv("CBDIFF_CACHE_DIR", str(tmp_path / "cache"))
    return recorded_site


# --- reading an HTML report ------------------------------------------------------

_VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"})


class Node:
    """An element of a page, with what the tests ask of it."""

    def __init__(self, tag: str, attrs: dict[str, str | None]) -> None:
        self.tag = tag
        self.attrs = attrs
        self.children: list[Node | str] = []

    @property
    def classes(self) -> list[str]:
        return (self.attrs.get("class") or "").split()

    def walk(self):
        """The elements inside this one, in the order of the page."""
        for child in self.children:
            if isinstance(child, Node):
                yield child
                yield from child.walk()

    def all(self, tag: str | None = None, cls: str | None = None) -> list["Node"]:
        return [
            node
            for node in self.walk()
            if (tag is None or node.tag == tag) and (cls is None or cls in node.classes)
        ]

    def one(self, tag: str | None = None, cls: str | None = None) -> "Node":
        (found,) = self.all(tag, cls)
        return found

    def text(self, *, without: tuple[str, ...] = ()) -> str:
        """The text inside, single-spaced, leaving out the elements named in ``without``."""
        parts: list[str] = []
        for child in self.children:
            if isinstance(child, str):
                parts.append(child)
            elif child.tag not in without:
                parts.append(child.text(without=without))
        return " ".join("".join(parts).split())


class _Reader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("", {})
        self._open = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs))
        self._open[-1].children.append(node)
        if tag not in _VOID:
            self._open.append(node)

    def handle_endtag(self, tag):
        assert self._open[-1].tag == tag, f"</{tag}> closes <{self._open[-1].tag}>"
        self._open.pop()

    def handle_data(self, data):
        self._open[-1].children.append(data)

    def close(self):
        super().close()
        assert len(self._open) == 1, f"<{self._open[-1].tag}> is never closed"


@pytest.fixture
def read_page():
    """Parse a page into nodes, failing on an element that is not closed in order."""

    def read(html: str) -> Node:
        reader = _Reader()
        reader.feed(html)
        reader.close()
        return reader.root

    return read
