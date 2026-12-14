import json
import urllib.error
from pathlib import Path

import pytest

from cbdiff import cli
from cbdiff.cli import main
from cbdiff.fetch import Fetcher

# The recorded pages are laid out like a cache, so --offline runs on them.
FIXTURES = Path(__file__).resolve().parent / "fixtures"
RECORDED = ["--offline", "--cache-dir", str(FIXTURES)]
RELEASES = "https://www.federalreserve.gov/newsevents/pressreleases"
CALENDAR = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"


def run(capsys, *arguments):
    assert main(["fomc", *arguments]) == 0
    return capsys.readouterr().out.splitlines()


def fails(capsys, *arguments):
    with pytest.raises(SystemExit) as exit_info:
        main(["fomc", *arguments])
    assert exit_info.value.code == 2
    return capsys.readouterr().err


# --- on the recorded pages ---------------------------------------------------


def test_latest_statement_is_compared_with_the_one_before(capsys):
    out = run(capsys, *RECORDED)
    assert out[:4] == [
        "FOMC statements: 2026-10-28 -> 2026-12-09",
        f"before: {RELEASES}/monetary20261028a.htm",
        f"after:  {RELEASES}/monetary20261209a.htm",
        "",
    ]
    assert out[4].startswith("~ The Federal Open Market Committee approved the following statement")
    assert out[-1] == "7 unchanged, 2 modified, 1 added, 2 removed"


def test_one_date_selects_the_later_statement(capsys):
    out = run(capsys, "2026-10-28", *RECORDED)
    assert out[0] == "FOMC statements: 2026-09-16 -> 2026-10-28"
    assert out[-1] == "6 unchanged, 3 modified, 2 added, 1 removed"


def test_two_dates_are_compared_oldest_first_whatever_the_order(capsys):
    out = run(capsys, "2026-12-09", "2026-09-16", *RECORDED)
    assert out[0] == "FOMC statements: 2026-09-16 -> 2026-12-09"
    assert out[-1] == "6 unchanged, 4 modified, 0 added, 0 removed"


def test_threshold_applies_to_fetched_statements(capsys):
    out = run(capsys, "--threshold", "0.95", *RECORDED)
    assert out[-1] == "7 unchanged, 0 modified, 3 added, 4 removed"


def test_list_prints_every_statement_date_with_its_address(capsys):
    out = run(capsys, "--list", *RECORDED)
    assert len(out) == 48
    assert out[0] == f"2021-01-27  {RELEASES}/monetary20210127a.htm"
    assert out[-1] == f"2026-12-09  {RELEASES}/monetary20261209a.htm"


def test_json_output_names_both_statements(capsys):
    assert main(["fomc", "--json", *RECORDED]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["before"] == {"date": "2026-10-28", "url": f"{RELEASES}/monetary20261028a.htm"}
    assert result["after"] == {"date": "2026-12-09", "url": f"{RELEASES}/monetary20261209a.htm"}
    assert [change["kind"] for change in result["changes"]].count("unchanged") == 7
    assert result["changes"][-1]["before"].startswith("Voting against the monetary policy action")
    assert result["changes"][-1]["after"] is None


def test_list_as_json(capsys):
    assert main(["fomc", "--list", "--json", *RECORDED]) == 0
    meetings = json.loads(capsys.readouterr().out)
    assert len(meetings) == 48
    assert meetings[-1] == {"date": "2026-12-09", "url": f"{RELEASES}/monetary20261209a.htm"}


def test_date_without_a_statement_names_the_closest_one(capsys):
    error = fails(capsys, "2026-12-08", *RECORDED)
    assert "no FOMC statement dated 2026-12-08" in error
    assert "2026-12-09" in error


def test_earliest_statement_has_nothing_before_it(capsys):
    error = fails(capsys, "2021-01-27", *RECORDED)
    assert "2021-01-27" in error
    assert "earliest" in error


def test_statement_missing_from_the_cache_fails_offline(capsys):
    error = fails(capsys, "2026-09-16", *RECORDED)
    assert "monetary20260729a.htm is not in the cache" in error


@pytest.mark.parametrize("date", ["9-12-2026", "2026-13-01", "december"])
def test_malformed_date_is_rejected(capsys, date):
    assert "YYYY-MM-DD" in fails(capsys, date, *RECORDED)


def test_same_date_twice_is_rejected(capsys):
    assert "two different dates" in fails(capsys, "2026-12-09", "2026-12-09", *RECORDED)


def test_more_than_two_dates_are_rejected(capsys):
    assert "at most two dates" in fails(capsys, "2026-09-16", "2026-10-28", "2026-12-09", *RECORDED)


def test_list_takes_no_dates(capsys):
    assert "--list takes no dates" in fails(capsys, "--list", "2026-12-09", *RECORDED)


def test_offline_and_refresh_exclude_each_other(capsys):
    assert "not allowed with" in fails(capsys, "--offline", "--refresh", "--cache-dir", str(FIXTURES))


def test_page_that_is_not_a_statement_is_reported_with_its_address(capsys, tmp_path):
    for relative in ("monetarypolicy/fomccalendars.htm", "newsevents/pressreleases/monetary20261028a.htm"):
        target = tmp_path / "www.federalreserve.gov" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((FIXTURES / "www.federalreserve.gov" / relative).read_bytes())
    broken = tmp_path / "www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm"
    broken.write_text("<html><body><h1>Service unavailable</h1></body></html>")

    error = fails(capsys, "--offline", "--cache-dir", str(tmp_path))
    assert f"{RELEASES}/monetary20261209a.htm" in error
    assert "does not look like an FOMC statement" in error


# --- with a network ----------------------------------------------------------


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
    """Serves the recorded pages in place of the network and logs what was asked for."""

    def __init__(self) -> None:
        self.urls = []

    def __call__(self, request, timeout=None):
        self.urls.append(request.full_url)
        recorded = FIXTURES / request.full_url.removeprefix("https://")
        if not recorded.is_file():
            raise urllib.error.HTTPError(request.full_url, 404, "Not Found", None, None)
        return Response(recorded.read_bytes())


@pytest.fixture
def site(monkeypatch, tmp_path):
    """Route the command's downloads to the recorded pages, with an empty cache."""
    recorded_site = RecordedSite()

    def fetcher(cache_dir, **options):
        return Fetcher(cache_dir, urlopen=recorded_site, delay=0, **options)

    monkeypatch.setattr(cli, "Fetcher", fetcher)
    monkeypatch.setenv("CBDIFF_CACHE_DIR", str(tmp_path / "cache"))
    return recorded_site


def test_first_run_downloads_the_calendar_and_the_two_statements(capsys, site):
    out = run(capsys)
    assert out[-1] == "7 unchanged, 2 modified, 1 added, 2 removed"
    assert site.urls == [CALENDAR, f"{RELEASES}/monetary20261028a.htm", f"{RELEASES}/monetary20261209a.htm"]


def test_second_run_downloads_nothing(capsys, site):
    run(capsys)
    del site.urls[:]
    out = run(capsys)
    assert out[-1] == "7 unchanged, 2 modified, 1 added, 2 removed"
    assert site.urls == []


def test_refresh_downloads_everything_again(capsys, site):
    run(capsys)
    del site.urls[:]
    run(capsys, "--refresh")
    assert site.urls == [CALENDAR, f"{RELEASES}/monetary20261028a.htm", f"{RELEASES}/monetary20261209a.htm"]


def test_list_downloads_only_the_calendar(capsys, site):
    run(capsys, "--list")
    assert site.urls == [CALENDAR]


def test_cache_dir_option_wins_over_the_environment(capsys, site, tmp_path):
    run(capsys, "--list", "--cache-dir", str(tmp_path / "elsewhere"))
    assert (tmp_path / "elsewhere/www.federalreserve.gov/monetarypolicy/fomccalendars.htm").is_file()
    assert not (tmp_path / "cache").exists()


def test_download_failure_is_reported_without_a_traceback(capsys, site):
    error = fails(capsys, "2026-09-16")  # the statement before it was not recorded
    assert f"{RELEASES}/monetary20260729a.htm: HTTP 404" in error
    assert "Traceback" not in error


def test_calendar_without_statements_is_reported(capsys, monkeypatch, tmp_path):
    def empty_site(request, timeout=None):
        return Response(b"<html><body><p>Scheduled maintenance.</p></body></html>")

    monkeypatch.setattr(cli, "Fetcher", lambda cache_dir, **options: Fetcher(cache_dir, urlopen=empty_site, delay=0, **options))
    error = fails(capsys, "--cache-dir", str(tmp_path))
    assert "no statements found" in error
