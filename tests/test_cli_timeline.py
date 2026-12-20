"""``--timeline``: every statement set against the one before it."""

import datetime as dt
import json
from pathlib import Path

import pytest

from cbdiff import Turnover, ecb, fomc
from cbdiff.cli import main, render_timeline
from cbdiff.statement import Meeting

# The recorded pages are laid out like a cache, so --offline runs on them. They
# hold three consecutive FOMC statements and three consecutive ECB decisions.
FIXTURES = Path(__file__).resolve().parent / "fixtures"
RECORDED = ["--offline", "--cache-dir", str(FIXTURES)]
FOMC = "https://www.federalreserve.gov/newsevents/pressreleases"
ECB = "https://www.ecb.europa.eu/press/pr/date/2026/html"
FROM_SEPTEMBER = ["--timeline", "--since", "2026-09-16", *RECORDED]
FROM_JULY = ["--timeline", "--since", "2026-07-23", *RECORDED]


def run(capsys, *arguments):
    assert main(list(arguments)) == 0
    return capsys.readouterr().out.splitlines()


def fails(capsys, *arguments):
    with pytest.raises(SystemExit) as exit_info:
        main(list(arguments))
    assert exit_info.value.code == 2
    return capsys.readouterr().err


def words_of(parse, address: str) -> int:
    page = FIXTURES / address.removeprefix("https://")
    return len(parse(page.read_text(encoding="utf-8-sig")).text.split())


# --- the table ---------------------------------------------------------------


def test_fomc_timeline_on_the_recorded_pages(capsys):
    assert run(capsys, "fomc", *FROM_SEPTEMBER) == [
        "FOMC statements: each one set against the one before it, starting from 2026-09-16",
        "",
        "            sentences                            words",
        "released    unchanged  modified  added  removed  total  new  gone  share new  cosine",
        "2026-10-28          6         3      2        1    173   65    23      37.6%   0.950",
        "2026-12-09          7         2      1        2    132   25    66      18.9%   0.956",
        "",
        "2 comparisons: on average 28.3% of the words are new, and the cosine is 0.953",
    ]


def test_each_row_counts_the_sentences_as_the_comparison_of_that_pair_does(capsys):
    row = run(capsys, "fomc", *FROM_SEPTEMBER)[4].split()
    pair = run(capsys, "fomc", "2026-09-16", "2026-10-28", *RECORDED)
    assert pair[-1] == "6 unchanged, 3 modified, 2 added, 1 removed"
    assert row[:5] == ["2026-10-28", "6", "3", "2", "1"]


def test_ecb_timeline_on_the_recorded_pages(capsys):
    out = run(capsys, "ecb", *FROM_JULY)
    assert out[0] == "ECB monetary policy decisions: each one set against the one before it, starting from 2026-07-23"
    assert [line.split()[0] for line in out[4:6]] == ["2026-09-10", "2026-10-29"]
    assert out[4].split()[1:5] == ["10", "3", "9", "3"]
    assert out[-1].startswith("2 comparisons: ")


def test_groups_of_columns_are_named_above_their_first_label(capsys):
    groups, header = run(capsys, "ecb", *FROM_JULY)[2:4]
    assert groups.split() == ["sentences", "words"]
    assert groups.index("sentences") == header.index("unchanged")
    assert groups.index("words") == header.index("total")


def test_columns_widen_for_figures_longer_than_their_label():
    earlier = Meeting(dt.date(2020, 1, 1), "https://example.org/a")
    later = Meeting(dt.date(2020, 3, 1), "https://example.org/b")
    long = Turnover(
        unchanged=40, modified=12, added=30, removed=2, words_kept=900, words_added=1234, words_removed=56, cosine=0.9
    )
    groups, header, row = render_timeline("Statements", [(earlier, later, long)]).split("\n")[2:5]
    assert row.split() == ["2020-03-01", "40", "12", "30", "2", "2134", "1234", "56", "57.8%", "0.900"]
    # Labels and figures end in the same column, and the group still stands above its first label.
    for label, figure in (("total", "2134"), (" new", "1234"), ("gone", "56"), ("cosine", "0.900")):
        assert header.index(label) + len(label) == row.index(f" {figure}") + 1 + len(figure)
    assert groups.index("words") == header.index("total")


def test_statement_without_words_has_no_share_and_is_left_out_of_the_average():
    earlier = Meeting(dt.date(2020, 1, 1), "https://example.org/a")
    later = Meeting(dt.date(2020, 3, 1), "https://example.org/b")
    emptied = Turnover(
        unchanged=0, modified=0, added=0, removed=1, words_kept=0, words_added=0, words_removed=3, cosine=0.0
    )
    lines = render_timeline("Statements", [(earlier, later, emptied)]).split("\n")
    assert lines[4].split()[-2:] == ["n/a", "0.000"]
    assert lines[-1] == "1 comparison: the cosine is 0.000"


def test_threshold_applies_to_every_pair(capsys):
    strict = run(capsys, "fomc", *FROM_SEPTEMBER, "--threshold", "0.95")
    # Fewer sentences pass for modified, as in the comparison of December with October.
    assert strict[5].split()[:5] == ["2026-12-09", "7", "0", "3", "4"]


# --- JSON --------------------------------------------------------------------


def test_json_is_a_list_with_both_statements_of_every_step(capsys):
    assert main(["fomc", *FROM_SEPTEMBER, "--json"]) == 0
    steps = json.loads(capsys.readouterr().out)
    assert [(step["before"]["date"], step["after"]["date"]) for step in steps] == [
        ("2026-09-16", "2026-10-28"),
        ("2026-10-28", "2026-12-09"),
    ]
    assert steps[0]["before"]["url"] == f"{FOMC}/monetary20260916a.htm"
    assert steps[1]["after"]["url"] == f"{FOMC}/monetary20261209a.htm"


def test_json_carries_the_figures_unrounded(capsys):
    assert main(["fomc", *FROM_SEPTEMBER, "--json"]) == 0
    first = json.loads(capsys.readouterr().out)[0]
    assert set(first) == {"before", "after", "sentences", "words", "new", "cosine"}
    assert first["sentences"] == {"unchanged": 6, "modified": 3, "added": 2, "removed": 1}
    assert first["words"] == {"kept": 108, "added": 65, "removed": 23}
    assert first["new"] == pytest.approx(65 / 173)
    assert first["cosine"] == pytest.approx(0.9504186761823267)


@pytest.mark.parametrize(
    ("command", "arguments", "parse"),
    [("fomc", FROM_SEPTEMBER, fomc.parse_statement), ("ecb", FROM_JULY, ecb.parse_statement)],
)
def test_words_add_up_to_the_length_of_both_statements(capsys, command, arguments, parse):
    assert main([command, *arguments, "--json"]) == 0
    for step in json.loads(capsys.readouterr().out):
        words = step["words"]
        assert words["kept"] + words["removed"] == words_of(parse, step["before"]["url"])
        assert words["kept"] + words["added"] == words_of(parse, step["after"]["url"])


# --- where the timeline starts ------------------------------------------------


def test_since_takes_a_year_and_starts_with_its_first_statement(capsys):
    # Only three statements of 2026 are recorded: the first page asked for is January's.
    error = fails(capsys, "fomc", "--timeline", "--since", "2026", *RECORDED)
    assert f"{FOMC}/monetary20260128a.htm is not in the cache" in error


def test_since_a_day_between_two_statements_starts_with_the_next_one(capsys):
    out = run(capsys, "fomc", "--timeline", "--since", "2026-10-01", *RECORDED)
    assert out[0].endswith("starting from 2026-10-28")
    assert [line.split()[0] for line in out[4:-2]] == ["2026-12-09"]
    assert out[-1] == "1 comparison: 18.9% of the words are new, and the cosine is 0.956"


def test_fomc_timeline_without_since_covers_every_statement_on_the_calendar(capsys):
    error = fails(capsys, "fomc", "--timeline", *RECORDED)
    assert f"{FOMC}/monetary20210127a.htm is not in the cache" in error


def test_ecb_timeline_without_since_covers_the_latest_two_years(capsys):
    error = fails(capsys, "ecb", "--timeline", *RECORDED)
    assert "https://www.ecb.europa.eu/press/pr/date/2025/html/ecb.mp250130~530b29e622.en.html is not in the cache" in error


def test_timeline_needs_two_statements(capsys):
    error = fails(capsys, "fomc", "--timeline", "--since", "2026-12-01", *RECORDED)
    assert "2026-12-09 is the only FOMC statement from 2026-12-01 on" in error


def test_timeline_starting_after_the_latest_statement_is_an_error(capsys):
    error = fails(capsys, "fomc", "--timeline", "--since", "2026-12-10", *RECORDED)
    assert "no FOMC statement from 2026-12-10 on (the latest: 2026-12-09)" in error


def test_since_a_day_also_starts_a_list(capsys):
    out = run(capsys, "fomc", "--list", "--since", "2026-09-16", *RECORDED)
    assert [line.split()[0] for line in out] == ["2026-09-16", "2026-10-28", "2026-12-09"]


def test_since_must_be_a_year_or_a_day(capsys):
    for wrong in ("26", "2026-9-16", "2026-13-01", "September"):
        assert "use YYYY or YYYY-MM-DD" in fails(capsys, "fomc", "--timeline", "--since", wrong, *RECORDED)


# --- what does not go with it -------------------------------------------------


def test_timeline_takes_no_dates(capsys):
    error = fails(capsys, "fomc", "--timeline", "2026-10-28", *RECORDED)
    assert "--timeline takes no dates: --since says where it starts" in error


def test_timeline_and_list_exclude_each_other(capsys):
    assert "not allowed with" in fails(capsys, "fomc", "--timeline", "--list", *RECORDED)


@pytest.mark.parametrize("option", [["--tone"], ["--html", "page.html"]])
def test_tone_and_html_do_not_go_with_a_list(capsys, tmp_path, monkeypatch, option):
    monkeypatch.chdir(tmp_path)
    error = fails(capsys, "ecb", "--list", *RECORDED, *option)
    assert f"{option[0]} goes with a comparison or with --timeline, not with --list" in error
    assert not (tmp_path / "page.html").exists()


# --- with the tone ---------------------------------------------------------------


def test_with_tone_each_line_ends_with_the_net_tone_of_its_statement(capsys):
    lines = run(capsys, "fomc", *FROM_SEPTEMBER, "--tone")
    assert lines[3:6] == [
        "released    unchanged  modified  added  removed  total  new  gone  share new  cosine   tone",
        "2026-10-28          6         3      2        1    173   65    23      37.6%   0.950  +1.00",
        "2026-12-09          7         2      1        2    132   25    66      18.9%   0.956  +1.00",
    ]
    # Without the tone the table is as it was.
    assert [line[: -len("   tone")] for line in lines[3:6]] == run(capsys, "fomc", *FROM_SEPTEMBER)[3:6]


def test_the_tone_of_a_line_is_the_tone_of_the_later_statement_of_that_pair(capsys):
    lines = run(capsys, "ecb", *FROM_JULY, "--tone")
    tones = {line.split()[0]: line.split()[-1] for line in lines[4:6]}
    for day, earlier in (("2026-09-10", "2026-07-23"), ("2026-10-29", "2026-09-10")):
        table = run(capsys, "ecb", earlier, day, *RECORDED, "--tone")
        (row,) = [line for line in table if line.startswith(day)]
        assert row.split()[-1] == tones[day]


def test_json_with_tone_counts_the_phrases_of_each_statement(capsys):
    steps = json.loads("\n".join(run(capsys, "ecb", *FROM_JULY, "--tone", "--json")))
    pair = json.loads("\n".join(run(capsys, "ecb", "2026-09-10", "2026-10-29", *RECORDED, "--tone", "--json")))
    later = pair["tone"]["after"]
    assert steps[1]["tone"] == {"hawkish": later["hawkish"], "dovish": later["dovish"], "net": later["net"]}
    assert "tone" not in json.loads("\n".join(run(capsys, "ecb", *FROM_JULY, "--json")))[0]


def test_a_word_list_of_ones_own_counts_the_tone_of_the_timeline(capsys, tmp_path):
    words = tmp_path / "words.ini"
    words.write_text("[inflation]\nterms = inflation\nhawkish = elevated\ndovish = eased\n", encoding="utf-8")
    lines = run(capsys, "fomc", *FROM_SEPTEMBER, "--tone", "--lexicon", str(words))
    assert lines[3].endswith("  tone")


# --- as a page -------------------------------------------------------------------


def test_html_writes_the_timeline_as_a_page_and_says_where(capsys, tmp_path, read_page):
    path = tmp_path / "timeline.html"
    assert run(capsys, "fomc", *FROM_SEPTEMBER, "--html", str(path)) == [f"wrote {path}"]
    page = read_page(path.read_text(encoding="utf-8"))
    assert page.one("h1").text() == "Timeline of FOMC statements, 16 September to 9 December 2026"
    lines = page.one("table", "timeline").all("tr", "step")
    # The latest first, each line named by its day and leading to its statement.
    assert [(line.one("th").text(), line.one("th").one("a").attrs["href"]) for line in lines] == [
        ("9 Dec 2026", f"{FOMC}/monetary20261209a.htm"),
        ("28 Oct 2026", f"{FOMC}/monetary20261028a.htm"),
    ]
    assert [[cell.text() for cell in line.all("td")[1:]] for line in lines] == [
        ["7 of 10", "132", "18.9%", "0.956"],
        ["6 of 11", "173", "37.6%", "0.950"],
    ]
    assert "Source: Board of Governors of the Federal Reserve System." in page.one("footer").text()


def test_the_page_has_the_tone_only_when_it_is_asked_for(capsys, tmp_path, read_page):
    path = tmp_path / "timeline.html"
    run(capsys, "ecb", *FROM_JULY, "--tone", "--html", str(path))
    page = read_page(path.read_text(encoding="utf-8"))
    heads = [head.text() for head in page.one("table", "timeline").one("thead").all("th")]
    assert heads == ["released", "unchanged", "words", "new", "cosine", "tone"]
    run(capsys, "ecb", *FROM_JULY, "--html", str(path))
    assert "tone" not in read_page(path.read_text(encoding="utf-8")).one("thead").text()


def test_html_and_json_exclude_each_other_on_a_timeline(capsys, tmp_path):
    assert "not allowed with" in fails(capsys, "fomc", *FROM_SEPTEMBER, "--json", "--html", str(tmp_path / "t.html"))


def test_since_goes_with_a_list_or_a_timeline(capsys):
    assert "--since goes with --list or --timeline" in fails(capsys, "fomc", "--since", "2025", *RECORDED)


def test_files_have_no_timeline(capsys):
    error = fails(capsys, "examples/before.txt", "examples/after.txt", "--timeline")
    assert "unrecognized arguments: --timeline" in error
