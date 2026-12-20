"""``--html FILE``: the comparison written as a page in place of the printed one."""

import datetime as dt
from pathlib import Path

import pytest

from cbdiff import cli
from cbdiff.cli import main

ROOT = Path(__file__).resolve().parent.parent
BEFORE = str(ROOT / "examples" / "before.txt")
AFTER = str(ROOT / "examples" / "after.txt")
RECORDED = ["--offline", "--cache-dir", str(ROOT / "tests" / "fixtures")]
FED = "https://www.federalreserve.gov/newsevents/pressreleases"
ECB = "https://www.ecb.europa.eu/press/pr/date/2026/html"


def written(tmp_path, capsys, *arguments):
    """Run the command with ``--html`` and return the file it wrote and what it printed."""
    path = tmp_path / "report.html"
    assert main([*arguments, "--html", str(path)]) == 0
    return path, capsys.readouterr()


def fails(capsys, *arguments):
    with pytest.raises(SystemExit) as exit_info:
        main(list(arguments))
    assert exit_info.value.code == 2
    return capsys.readouterr()


def sources(page):
    listed = page.one("dl", "sources")
    return [(term.text(), entry.text()) for term, entry in zip(listed.all("dt"), listed.all("dd"))]


# --- what is written -------------------------------------------------------------


def test_the_page_is_written_and_the_command_says_where(tmp_path, capsys):
    path, output = written(tmp_path, capsys, BEFORE, AFTER)
    assert output.out == f"wrote {path}\n"
    assert output.err == ""
    assert path.read_text(encoding="utf-8").startswith("<!DOCTYPE html>\n")


def test_fomc_statements_are_headed_by_their_days_and_credited_to_the_federal_reserve(tmp_path, capsys, read_page):
    path, _ = written(tmp_path, capsys, "fomc", *RECORDED)
    page = read_page(path.read_text(encoding="utf-8"))
    assert page.one("h1").text() == "FOMC statements, 28 October to 9 December 2026"
    assert page.one("p", "counts").text() == "7 unchanged, 2 modified, 1 added, 2 removed"
    assert sources(page) == [
        ("Earlier", f"28 October 2026, {FED}/monetary20261028a.htm"),
        ("Later", f"9 December 2026, {FED}/monetary20261209a.htm"),
    ]
    assert "Source: Board of Governors of the Federal Reserve System." in page.one("footer").text()


def test_ecb_decisions_are_headed_by_their_days_and_credited_to_the_ecb(tmp_path, capsys, read_page):
    path, _ = written(tmp_path, capsys, "ecb", *RECORDED)
    page = read_page(path.read_text(encoding="utf-8"))
    assert page.one("h1").text() == "ECB monetary policy decisions, 10 September to 29 October 2026"
    assert page.one("p", "counts").text() == "9 unchanged, 4 modified, 4 added, 9 removed"
    assert sources(page) == [
        ("Earlier", f"10 September 2026, {ECB}/ecb.mp260910~314e508016.en.html"),
        ("Later", f"29 October 2026, {ECB}/ecb.mp261029~9a493adf17.en.html"),
    ]
    assert "Source: European Central Bank." in page.one("footer").text()


def test_statements_chosen_by_day_are_the_ones_on_the_page(tmp_path, capsys, read_page):
    path, _ = written(tmp_path, capsys, "fomc", "2026-09-16", "2026-12-09", *RECORDED)
    page = read_page(path.read_text(encoding="utf-8"))
    assert page.one("h1").text() == "FOMC statements, 16 September to 9 December 2026"


def test_two_files_are_headed_by_their_names_and_listed_as_they_were_typed(tmp_path, capsys, read_page):
    path, _ = written(tmp_path, capsys, BEFORE, AFTER)
    page = read_page(path.read_text(encoding="utf-8"))
    assert page.one("h1").text() == "before.txt and after.txt"
    assert page.one("p", "counts").text() == "3 unchanged, 4 modified, 1 added, 1 removed"
    assert sources(page) == [("Earlier", BEFORE), ("Later", AFTER)]
    assert "Source:" not in page.one("footer").text()


def test_the_threshold_of_the_command_is_the_one_on_the_page(tmp_path, capsys, read_page):
    path, _ = written(tmp_path, capsys, BEFORE, AFTER, "--threshold", "0.75")
    page = read_page(path.read_text(encoding="utf-8"))
    assert "at least 0.75" in page.one("footer").text()
    # At 0.75 only the sentence on hiring still counts as modified: `cbdiff ... --threshold 0.75` prints the same.
    assert page.one("p", "counts").text() == "3 unchanged, 1 modified, 4 added, 4 removed"


def test_the_page_is_utf8_with_the_same_line_ends_on_every_system(tmp_path, capsys):
    path, _ = written(tmp_path, capsys, "ecb", *RECORDED)
    data = path.read_bytes()
    assert b"\r" not in data
    assert "Governing Council\u2019s".encode() in data


# --- tone ------------------------------------------------------------------------


def test_the_page_has_the_tone_only_when_it_is_asked_for(tmp_path, capsys, read_page):
    path, _ = written(tmp_path, capsys, "ecb", *RECORDED)
    assert read_page(path.read_text(encoding="utf-8")).all("section", "tone") == []

    path, _ = written(tmp_path, capsys, "ecb", "--tone", *RECORDED)
    body = read_page(path.read_text(encoding="utf-8")).one("section", "tone").one("tbody")
    # The figures of `cbdiff ecb --tone`, as the README shows them.
    assert [[cell.text() for cell in row.all()] for row in body.all("tr")] == [
        ["10 September 2026", "5", "1", "+0.67"],
        ["29 October 2026", "3", "4", "\u22120.14"],
        ["change", "\u22122", "+3", "\u22120.81"],
    ]


def test_a_word_list_of_ones_own_is_named_on_the_page(tmp_path, capsys, read_page):
    words = tmp_path / "words.ini"
    words.write_text("[inflation]\nterms = inflation\nhawkish = above\ndovish = eased\n", encoding="utf-8")
    path, _ = written(tmp_path, capsys, BEFORE, AFTER, "--tone", "--lexicon", str(words))
    page = read_page(path.read_text(encoding="utf-8"))
    assert f"the word list in {words}" in page.one("footer").text()
    # With these words the two files share their only phrase.
    assert [phrase.text() for phrase in page.all("span", "phrase")] == ["inflation \u2026 eased"]


# --- what does not go together ---------------------------------------------------


def test_html_and_json_are_two_forms_of_one_output(tmp_path, capsys):
    path = tmp_path / "report.html"
    output = fails(capsys, BEFORE, AFTER, "--json", "--html", str(path))
    assert "argument --html: not allowed with argument --json" in output.err
    assert not path.exists()


def test_html_goes_with_a_comparison_not_with_a_list(tmp_path, capsys):
    path = tmp_path / "report.html"
    output = fails(capsys, "fomc", "--list", "--html", str(path), *RECORDED)
    assert "--html goes with a comparison or with --timeline, not with --list" in output.err
    assert not path.exists()


def test_a_page_that_cannot_be_written_ends_the_command_with_the_reason(tmp_path, capsys):
    path = tmp_path / "no-such-directory" / "report.html"
    output = fails(capsys, BEFORE, AFTER, "--html", str(path))
    assert output.err.startswith("cbdiff: ")
    assert "no-such-directory" in output.err
    assert output.out == ""


# --- days written out ------------------------------------------------------------


@pytest.mark.parametrize(
    ("earlier", "later", "expected"),
    [
        (dt.date(2026, 10, 28), dt.date(2026, 12, 9), "28 October to 9 December 2026"),
        (dt.date(2020, 3, 3), dt.date(2020, 3, 15), "3 to 15 March 2020"),
        (dt.date(2025, 12, 10), dt.date(2026, 1, 28), "10 December 2025 to 28 January 2026"),
    ],
)
def test_two_days_are_written_without_repeating_what_they_share(earlier, later, expected):
    assert cli._days(earlier, later) == expected
