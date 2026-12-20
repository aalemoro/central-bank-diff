"""``cbdiff site DIR``: the statements of both banks as a site of static pages."""

from pathlib import Path

import pytest

from cbdiff.cli import main

ROOT = Path(__file__).resolve().parent.parent
RECORDED = ["--offline", "--cache-dir", str(ROOT / "tests" / "fixtures")]
# From this day on the recorded pages hold three FOMC statements and two ECB decisions.
SINCE = ["--since", "2026-09-10"]


def fails(capsys, *arguments):
    with pytest.raises(SystemExit) as exit_info:
        main(list(arguments))
    assert exit_info.value.code == 2
    return capsys.readouterr()


@pytest.fixture
def site(tmp_path, capsys):
    directory = tmp_path / "site"
    assert main(["site", str(directory), *SINCE, *RECORDED]) == 0
    return directory, capsys.readouterr()


def test_the_command_says_what_it_compared_and_where_the_site_starts(site):
    directory, output = site
    assert output.err == ""
    assert output.out.splitlines() == [
        "FOMC statements: 2 comparisons, the latest 28 October to 9 December 2026",
        "ECB monetary policy decisions: 1 comparison, 10 September to 29 October 2026",
        f"wrote 6 pages, starting from {directory / 'index.html'}",
    ]


def test_the_pages_of_both_banks_are_written(site):
    directory, _ = site
    assert sorted(path.relative_to(directory).as_posix() for path in directory.rglob("*")) == [
        "ecb",
        "ecb/2026-10-29.html",
        "ecb/index.html",
        "fomc",
        "fomc/2026-10-28.html",
        "fomc/2026-12-09.html",
        "fomc/index.html",
        "index.html",
    ]


def test_the_front_page_names_both_banks_and_their_latest_statements(site, read_page):
    directory, _ = site
    page = read_page((directory / "index.html").read_text(encoding="utf-8"))
    assert page.one("title").text() == "cbdiff: what changed in the latest statements of the Fed and the ECB"
    fed, ecb = page.all("section", "series")
    assert fed.one("h2").text() == "Federal Reserve"
    assert fed.one("p", "pair").text() == (
        "The FOMC statement of 9 December 2026, set against the one of 28 October 2026."
    )
    assert fed.one("p", "counts").text() == "7 unchanged, 2 modified, 1 added, 2 removed. 18.9% of the words are new."
    assert ecb.one("h2").text() == "European Central Bank"
    assert ecb.one("p", "pair").text() == (
        "The ECB monetary policy decision of 29 October 2026, set against the one of 10 September 2026."
    )


def test_a_pair_of_the_site_is_the_page_that_html_writes_plus_its_place_in_the_site(site, tmp_path, capsys, read_page):
    directory, _ = site
    alone = tmp_path / "alone.html"
    assert main(["fomc", "--tone", "--html", str(alone), *RECORDED]) == 0
    pair = read_page((directory / "fomc" / "2026-12-09.html").read_text(encoding="utf-8"))
    page = read_page(alone.read_text(encoding="utf-8"))
    assert pair.one("h1").text() == page.one("h1").text() == "FOMC statements, 28 October to 9 December 2026"
    assert pair.one("ol", "comparison").text() == page.one("ol", "comparison").text()
    assert pair.one("section", "tone").text() == page.one("section", "tone").text()
    assert pair.one("footer").text() == page.one("footer").text()
    assert page.all("nav") == []
    assert [link.text() for link in pair.one("nav").all("a")] == ["cbdiff", "FOMC statements", "Earlier: 28 October 2026"]


def test_the_timeline_of_the_site_has_the_figures_of_the_command(site, capsys, read_page):
    directory, _ = site
    page = read_page((directory / "fomc" / "index.html").read_text(encoding="utf-8"))
    lines = page.one("table", "timeline").all("tr", "step")
    assert [[cell.text() for cell in line.all("td")[1:]] for line in lines] == [
        ["7 of 10", "132", "18.9%", "0.956", "+1.00"],
        ["6 of 11", "173", "37.6%", "0.950", "+1.00"],
    ]
    assert page.one("p", "counts").text() == (
        "2 comparisons, the latest first. On average 28.3% of the words are new, and the cosine is 0.953."
    )


def test_another_word_list_is_named_on_the_pages(tmp_path, capsys):
    words = tmp_path / "my-words.ini"
    words.write_text((ROOT / "src" / "cbdiff" / "lexicon.ini").read_text(encoding="utf-8"), encoding="utf-8")
    directory = tmp_path / "site"
    assert main(["site", str(directory), *SINCE, "--lexicon", str(words), *RECORDED]) == 0
    assert f"the word list in {words}" in (directory / "fomc" / "index.html").read_text(encoding="utf-8")


def test_a_statement_that_is_not_in_the_cache_ends_the_command_and_writes_nothing(tmp_path, capsys):
    directory = tmp_path / "site"
    # Without --since the site starts in 2021, and the recorded pages do not go that far back.
    output = fails(capsys, "site", str(directory), *RECORDED)
    assert output.err.startswith("cbdiff: https://www.federalreserve.gov/")
    assert "is not in the cache" in output.err
    assert output.out == ""
    assert not directory.exists()


def test_a_bank_with_a_single_statement_cannot_be_compared(tmp_path, capsys):
    # From 16 September on the recorded pages hold one ECB decision.
    output = fails(capsys, "site", str(tmp_path / "site"), "--since", "2026-09-16", *RECORDED)
    assert "a site needs two ECB monetary policy decisions to compare, and has 1" in output.err


def test_a_word_list_that_cannot_be_read_ends_the_command(tmp_path, capsys):
    output = fails(capsys, "site", str(tmp_path / "site"), "--lexicon", str(tmp_path / "missing.ini"), *RECORDED)
    assert output.err.startswith("cbdiff: ")
    assert "missing.ini" in output.err


def test_the_directory_is_required(capsys):
    assert "DIR" in fails(capsys, "site").err
