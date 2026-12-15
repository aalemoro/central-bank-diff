"""Shared fixtures: the recorded pages served in place of the network."""

import urllib.error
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
