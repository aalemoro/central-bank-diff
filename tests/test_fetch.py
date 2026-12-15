import os
import time
import urllib.error
from pathlib import Path

import pytest

from cbdiff.fetch import FetchError, Fetcher, default_cache_dir

STATEMENT = "https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm"
CALENDAR = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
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


class Site:
    """Stands in for ``urllib.request.urlopen`` and records every request."""

    def __init__(self, pages: dict[str, bytes]) -> None:
        self.pages = pages
        self.requests = []
        self.timeouts = []

    def __call__(self, request, timeout=None):
        self.requests.append(request)
        self.timeouts.append(timeout)
        if request.full_url not in self.pages:
            raise urllib.error.HTTPError(request.full_url, 404, "Not Found", None, None)
        return Response(self.pages[request.full_url])

    @property
    def urls(self) -> list[str]:
        return [request.full_url for request in self.requests]


def fetcher(cache: Path, site: Site, **options) -> Fetcher:
    return Fetcher(cache, urlopen=site, delay=0, **options)


def test_page_is_downloaded_once_and_then_read_from_the_cache(tmp_path):
    site = Site({STATEMENT: b"<p>Inflation remains elevated.</p>"})
    pages = fetcher(tmp_path, site)

    assert pages.get(STATEMENT) == "<p>Inflation remains elevated.</p>"
    assert pages.get(STATEMENT) == "<p>Inflation remains elevated.</p>"
    assert site.urls == [STATEMENT]


def test_cache_survives_a_new_process(tmp_path):
    fetcher(tmp_path, Site({STATEMENT: b"first copy"})).get(STATEMENT)
    later = Site({STATEMENT: b"second copy"})
    assert fetcher(tmp_path, later).get(STATEMENT) == "first copy"
    assert later.urls == []


def test_cached_file_mirrors_the_address_and_keeps_the_bytes(tmp_path):
    body = "﻿<p>4 to 4-1/4 percent</p>\r\n".encode("utf-8")
    fetcher(tmp_path, Site({STATEMENT: body})).get(STATEMENT)

    files = [path.relative_to(tmp_path) for path in tmp_path.rglob("*") if path.is_file()]
    assert files == [Path("www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm")]
    assert (tmp_path / files[0]).read_bytes() == body


def test_byte_order_mark_is_not_part_of_the_text(tmp_path):
    site = Site({STATEMENT: "﻿<!DOCTYPE html>".encode("utf-8")})
    assert fetcher(tmp_path, site).get(STATEMENT) == "<!DOCTYPE html>"


def test_request_identifies_the_tool(tmp_path):
    site = Site({STATEMENT: b"ok"})
    fetcher(tmp_path, site, user_agent="cbdiff-test (+https://example.org)").get(STATEMENT)
    assert site.requests[0].get_header("User-agent") == "cbdiff-test (+https://example.org)"


def test_default_user_agent_names_the_project_and_carries_no_email(tmp_path):
    site = Site({STATEMENT: b"ok"})
    fetcher(tmp_path, site).get(STATEMENT)
    agent = site.requests[0].get_header("User-agent")
    assert agent.startswith("cbdiff/")
    assert "github.com/aalemoro/central-bank-diff" in agent
    assert "@" not in agent


def test_copy_older_than_max_age_is_downloaded_again(tmp_path):
    site = Site({CALENDAR: b"calendar"})
    pages = fetcher(tmp_path, site)
    pages.get(CALENDAR, max_age=3600)
    cached = tmp_path / "www.federalreserve.gov" / "monetarypolicy" / "fomccalendars.htm"
    two_hours_ago = time.time() - 7200
    os.utime(cached, (two_hours_ago, two_hours_ago))

    pages.get(CALENDAR, max_age=3 * 3600)
    assert len(site.urls) == 1
    pages.get(CALENDAR, max_age=3600)
    assert len(site.urls) == 2


def test_refresh_downloads_again_but_only_once_per_run(tmp_path):
    fetcher(tmp_path, Site({STATEMENT: b"old"})).get(STATEMENT)
    site = Site({STATEMENT: b"new"})
    pages = fetcher(tmp_path, site, refresh=True)

    assert pages.get(STATEMENT) == "new"
    assert pages.get(STATEMENT) == "new"
    assert site.urls == [STATEMENT]


def test_offline_reads_the_cache_whatever_its_age(tmp_path):
    fetcher(tmp_path, Site({CALENDAR: b"calendar"})).get(CALENDAR)
    cached = tmp_path / "www.federalreserve.gov" / "monetarypolicy" / "fomccalendars.htm"
    os.utime(cached, (0, 0))
    site = Site({CALENDAR: b"newer calendar"})

    assert fetcher(tmp_path, site, offline=True).get(CALENDAR, max_age=3600) == "calendar"
    assert site.urls == []


def test_offline_fails_on_a_page_that_is_not_cached(tmp_path):
    site = Site({STATEMENT: b"statement"})
    with pytest.raises(FetchError, match="not in the cache"):
        fetcher(tmp_path, site, offline=True).get(STATEMENT)
    assert site.urls == []


def test_recorded_pages_work_as_a_read_only_cache():
    site = Site({})
    text = fetcher(FIXTURES, site, offline=True).get(STATEMENT)
    assert "Federal Reserve issues FOMC statement" in text
    assert site.urls == []


def test_http_error_is_reported_and_nothing_is_cached(tmp_path):
    with pytest.raises(FetchError, match="404"):
        fetcher(tmp_path, Site({})).get(STATEMENT)
    assert not any(path.is_file() for path in tmp_path.rglob("*"))


def test_network_failure_is_reported(tmp_path):
    def unreachable(request, timeout=None):
        raise urllib.error.URLError("Name or service not known")

    with pytest.raises(FetchError, match="Name or service not known"):
        Fetcher(tmp_path, urlopen=unreachable, delay=0).get(STATEMENT)


def test_download_has_a_time_limit(tmp_path):
    site = Site({STATEMENT: b"statement"})
    fetcher(tmp_path, site, timeout=5).get(STATEMENT)
    assert site.timeouts == [5]


def test_downloads_are_spaced_out_and_cache_hits_are_not(tmp_path):
    now = [100.0]
    naps = []

    def sleep(seconds):
        naps.append(seconds)
        now[0] += seconds

    site = Site({STATEMENT: b"statement", CALENDAR: b"calendar"})
    pages = Fetcher(tmp_path, urlopen=site, delay=1.0, monotonic=lambda: now[0], sleep=sleep)

    pages.get(STATEMENT)
    assert naps == []  # nothing to wait for before the first download
    pages.get(STATEMENT)
    assert naps == []  # served from the cache
    now[0] += 0.25
    pages.get(CALENDAR)
    assert naps == [pytest.approx(0.75)]


def test_each_download_is_announced_and_cache_hits_are_not(tmp_path):
    site = Site({STATEMENT: b"statement", CALENDAR: b"calendar"})
    announced = []
    pages = fetcher(tmp_path, site, report=announced.append)

    pages.get(STATEMENT)
    pages.get(STATEMENT)
    pages.get(CALENDAR)
    assert announced == [STATEMENT, CALENDAR]


def test_download_is_announced_before_the_pause_that_precedes_it(tmp_path):
    events = []
    site = Site({STATEMENT: b"statement", CALENDAR: b"calendar"})
    pages = Fetcher(
        tmp_path,
        urlopen=site,
        delay=5.0,
        monotonic=lambda: 100.0,
        sleep=lambda seconds: events.append(("pause", seconds)),
        report=lambda url: events.append(("announced", url)),
    )

    pages.get(STATEMENT)
    pages.get(CALENDAR)
    assert events == [("announced", STATEMENT), ("announced", CALENDAR), ("pause", 5.0)]


def test_nothing_is_announced_offline(tmp_path):
    fetcher(tmp_path, Site({STATEMENT: b"statement"})).get(STATEMENT)
    announced = []
    fetcher(tmp_path, Site({}), offline=True, report=announced.append).get(STATEMENT)
    assert announced == []


@pytest.mark.parametrize(
    "url",
    [
        "http://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
        "https://www.federalreserve.gov/monetarypolicy/../../outside.htm",
        "https://www.federalreserve.gov/search?q=statement",
        "https://www.federalreserve.gov/",
        "file:///etc/hostname",
    ],
    ids=["plain http", "parent directory", "query string", "no file name", "local file"],
)
def test_address_that_cannot_be_cached_safely_is_refused(tmp_path, url):
    site = Site({url: b"content"})
    with pytest.raises(ValueError):
        fetcher(tmp_path, site).get(url)
    assert site.urls == []
    assert not any(path.is_file() for path in tmp_path.rglob("*"))


def test_cache_directory_can_be_set_from_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("CBDIFF_CACHE_DIR", str(tmp_path / "pages"))
    assert default_cache_dir() == tmp_path / "pages"


def test_cache_directory_follows_the_xdg_convention(tmp_path, monkeypatch):
    monkeypatch.delenv("CBDIFF_CACHE_DIR", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert default_cache_dir() == tmp_path / "cbdiff"


def test_cache_directory_defaults_to_the_home_cache(tmp_path, monkeypatch):
    monkeypatch.delenv("CBDIFF_CACHE_DIR", raising=False)
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    assert default_cache_dir() == tmp_path / ".cache" / "cbdiff"
