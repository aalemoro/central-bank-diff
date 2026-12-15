import json
import sys
from pathlib import Path

import pytest

from cbdiff.cli import main

# The recorded pages are laid out like a cache, so --offline runs on them.
FIXTURES = Path(__file__).resolve().parent / "fixtures"
RECORDED = ["--offline", "--cache-dir", str(FIXTURES)]
LISTS = "https://www.ecb.europa.eu/press/govcdec/mopo"
INDEX = f"{LISTS}/html/index.en.html"
LIST_2025 = f"{LISTS}/2025/html/index_include.en.html"
LIST_2026 = f"{LISTS}/2026/html/index_include.en.html"
RELEASES = "https://www.ecb.europa.eu/press/pr/date"
JULY = f"{RELEASES}/2026/html/ecb.mp260723~29f24d99bc.en.html"
SEPTEMBER = f"{RELEASES}/2026/html/ecb.mp260910~314e508016.en.html"
OCTOBER = f"{RELEASES}/2026/html/ecb.mp261029~9a493adf17.en.html"


def run(capsys, *arguments):
    assert main(["ecb", *arguments]) == 0
    return capsys.readouterr().out.splitlines()


def fails(capsys, *arguments):
    with pytest.raises(SystemExit) as exit_info:
        main(["ecb", *arguments])
    assert exit_info.value.code == 2
    return capsys.readouterr().err


# --- on the recorded pages ---------------------------------------------------


def test_latest_decision_is_compared_with_the_one_before(capsys):
    out = run(capsys, *RECORDED)
    assert out[:4] == [
        "ECB monetary policy decisions: 2026-09-10 -> 2026-10-29",
        f"before: {SEPTEMBER}",
        f"after:  {OCTOBER}",
        "",
    ]
    assert out[4:6] == [
        "~ The Governing Council today decided to [-raise-] the three key ECB interest rates [-by 25 basis points.-]",
        "  -> The Governing Council today decided to {+keep+} the three key ECB interest rates {+unchanged.+}",
    ]
    assert out[-1] == "9 unchanged, 4 modified, 4 added, 9 removed"


def test_one_date_selects_the_later_decision(capsys):
    out = run(capsys, "2026-09-10", *RECORDED)
    assert out[0] == "ECB monetary policy decisions: 2026-07-23 -> 2026-09-10"
    assert out[-1] == "10 unchanged, 3 modified, 9 added, 3 removed"


def test_two_dates_are_compared_oldest_first_whatever_the_order(capsys):
    out = run(capsys, "2026-10-29", "2026-07-23", *RECORDED)
    assert out[0] == "ECB monetary policy decisions: 2026-07-23 -> 2026-10-29"
    assert out[1:3] == [f"before: {JULY}", f"after:  {OCTOBER}"]
    assert out[-1] == "11 unchanged, 2 modified, 4 added, 3 removed"


def test_threshold_applies_to_fetched_decisions(capsys):
    out = run(capsys, "--threshold", "0.95", *RECORDED)
    assert out[-1] == "9 unchanged, 0 modified, 8 added, 13 removed"


def test_list_shows_the_latest_two_years(capsys):
    out = run(capsys, "--list", *RECORDED)
    assert len(out) == 15  # eight decisions in 2025, seven so far in 2026
    assert out[0] == f"2025-01-30  {RELEASES}/2025/html/ecb.mp250130~530b29e622.en.html"
    assert out[-1] == f"2026-10-29  {OCTOBER}"


def test_since_chooses_the_year_the_list_starts_with(capsys):
    out = run(capsys, "--list", "--since", "2026", *RECORDED)
    assert len(out) == 7
    assert out[0].startswith("2026-02-05  ")


def test_list_reaching_into_a_year_that_is_not_cached_fails_offline(capsys):
    error = fails(capsys, "--list", "--since", "2024", *RECORDED)
    assert f"{LISTS}/2024/html/index_include.en.html is not in the cache" in error


def test_list_starting_after_the_latest_year_is_an_error(capsys):
    error = fails(capsys, "--list", "--since", "2031", *RECORDED)
    assert "2031" in error
    assert "2026" in error


def test_json_output_names_both_decisions(capsys):
    assert main(["ecb", "--json", *RECORDED]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["before"] == {"date": "2026-09-10", "url": SEPTEMBER}
    assert result["after"] == {"date": "2026-10-29", "url": OCTOBER}
    assert [change["kind"] for change in result["changes"]].count("unchanged") == 9
    assert result["changes"][-1]["after"].startswith("The President of the ECB will comment")


def test_list_as_json(capsys):
    assert main(["ecb", "--list", "--json", *RECORDED]) == 0
    decisions = json.loads(capsys.readouterr().out)
    assert len(decisions) == 15
    assert decisions[-1] == {"date": "2026-10-29", "url": OCTOBER}


def test_first_decision_of_a_year_is_compared_with_the_last_of_the_year_before(capsys):
    # The page of 18 December 2025 is not recorded: asking for it shows which one was chosen.
    error = fails(capsys, "2026-02-05", *RECORDED)
    assert f"{RELEASES}/2025/html/ecb.mp251218~58b0e415a6.en.html is not in the cache" in error


def test_date_without_a_decision_names_the_closest_one(capsys):
    error = fails(capsys, "2026-10-28", *RECORDED)
    assert "no ECB monetary policy decision dated 2026-10-28" in error
    assert "closest: 2026-10-29" in error


def test_closest_decision_can_be_in_the_year_before(capsys):
    # 2 January 2026 is 15 days after 18 December 2025 and 34 days before 5 February 2026.
    assert "closest: 2025-12-18" in fails(capsys, "2026-01-02", *RECORDED)


def test_date_after_the_latest_decision_names_the_latest(capsys):
    assert "closest: 2026-10-29" in fails(capsys, "2026-12-01", *RECORDED)


@pytest.mark.parametrize("date", ["29-10-2026", "2026-13-01", "october"])
def test_malformed_date_is_rejected(capsys, date):
    assert "YYYY-MM-DD" in fails(capsys, date, *RECORDED)


def test_same_date_twice_is_rejected(capsys):
    assert "two different dates" in fails(capsys, "2026-10-29", "2026-10-29", *RECORDED)


def test_more_than_two_dates_are_rejected(capsys):
    assert "at most two dates" in fails(capsys, "2026-07-23", "2026-09-10", "2026-10-29", *RECORDED)


def test_list_takes_no_dates(capsys):
    assert "--list takes no dates" in fails(capsys, "--list", "2026-10-29", *RECORDED)


def test_since_is_only_for_lists(capsys):
    assert "--since goes with --list" in fails(capsys, "--since", "2025", *RECORDED)


def test_offline_and_refresh_exclude_each_other(capsys):
    assert "not allowed with" in fails(capsys, "--offline", "--refresh", "--cache-dir", str(FIXTURES))


def test_page_that_is_not_a_decision_is_reported_with_its_address(capsys, tmp_path):
    for url in (INDEX, LIST_2026, SEPTEMBER):
        relative = url.removeprefix("https://")
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_bytes((FIXTURES / relative).read_bytes())
    broken = tmp_path / OCTOBER.removeprefix("https://")
    broken.write_text("<html><body><h1>Service unavailable</h1></body></html>")

    error = fails(capsys, "--offline", "--cache-dir", str(tmp_path))
    assert OCTOBER in error
    assert "does not look like an ECB press release" in error


# --- with a network (the `site` fixture serves the recorded pages) ------------


def test_first_run_downloads_the_index_one_list_and_the_two_decisions(capsys, site):
    out = run(capsys)
    assert out[-1] == "9 unchanged, 4 modified, 4 added, 9 removed"
    assert site.urls == [INDEX, LIST_2026, SEPTEMBER, OCTOBER]


def test_downloads_are_five_seconds_apart(capsys, site):
    # The pause asked for by the robots.txt of www.ecb.europa.eu.
    run(capsys)
    assert site.pauses == [5.0, 5.0, 5.0]


def test_second_run_downloads_nothing(capsys, site):
    run(capsys)
    del site.urls[:]
    out = run(capsys)
    assert out[-1] == "9 unchanged, 4 modified, 4 added, 9 removed"
    assert site.urls == []


def test_refresh_downloads_everything_again(capsys, site):
    run(capsys)
    del site.urls[:]
    run(capsys, "--refresh")
    assert site.urls == [INDEX, LIST_2026, SEPTEMBER, OCTOBER]


def test_list_downloads_the_index_and_the_lists_it_shows(capsys, site):
    run(capsys, "--list")
    assert site.urls == [INDEX, LIST_2025, LIST_2026]


def test_date_in_an_earlier_year_leaves_later_lists_alone(capsys, site):
    error = fails(capsys, "2025-03-06")  # the pages of 2025 were not recorded
    assert f"{RELEASES}/2025/html/ecb.mp250130~530b29e622.en.html: HTTP 404" in error
    assert site.urls == [INDEX, LIST_2025, f"{RELEASES}/2025/html/ecb.mp250130~530b29e622.en.html"]


def test_cache_dir_option_wins_over_the_environment(capsys, site, tmp_path):
    run(capsys, "--list", "--since", "2026", "--cache-dir", str(tmp_path / "elsewhere"))
    assert (tmp_path / "elsewhere/www.ecb.europa.eu/press/govcdec/mopo/2026/html/index_include.en.html").is_file()
    assert not (tmp_path / "cache").exists()


def test_download_failure_is_reported_without_a_traceback(capsys, site):
    error = fails(capsys, "2026-07-23")  # the decision before it was not recorded
    assert f"{RELEASES}/2026/html/ecb.mp260611~4d41bd5e83.en.html: HTTP 404" in error
    assert "Traceback" not in error


def test_index_without_lists_is_reported(capsys, site):
    site.pages = {INDEX: b"<html><body><p>Scheduled maintenance.</p></body></html>"}
    error = fails(capsys)
    assert "no decisions found" in error
    assert INDEX in error


def test_nothing_is_announced_when_the_output_is_not_a_terminal(capsys, site):
    assert main(["ecb"]) == 0
    assert capsys.readouterr().err == ""


def test_downloads_are_announced_on_a_terminal(capsys, site, monkeypatch):
    monkeypatch.setattr(sys.stderr, "isatty", lambda: True)
    assert main(["ecb"]) == 0
    assert capsys.readouterr().err.splitlines() == [
        f"cbdiff: downloading {INDEX}",
        f"cbdiff: downloading {LIST_2026}",
        f"cbdiff: downloading {SEPTEMBER}",
        f"cbdiff: downloading {OCTOBER}",
    ]
