import datetime as dt
import os
import time
from pathlib import Path

import pytest

from cbdiff import diff_statements
from cbdiff.fetch import Fetcher
from cbdiff.fomc import CALENDAR_URL, Calendar, Meeting, parse_calendar, parse_statement

# Pages recorded from federalreserve.gov; see tests/fixtures/README.md.
PAGES = Path(__file__).resolve().parent / "fixtures" / "www.federalreserve.gov"
RELEASES = "https://www.federalreserve.gov/newsevents/pressreleases"


def page(relative: str) -> str:
    return (PAGES / relative).read_bytes().decode("utf-8-sig")


def statement(day: str):
    return parse_statement(page(f"newsevents/pressreleases/monetary{day}a.htm"))


def kinds(changes):
    return [change.kind for change in changes]


# --- statement pages ---------------------------------------------------------


def test_date_and_title_come_from_the_article_heading():
    december = statement("20261209")
    assert december.date == dt.date(2026, 12, 9)
    assert december.title == "Federal Reserve issues FOMC statement"


def test_body_is_the_statement_without_release_time_or_contact_lines():
    assert statement("20261209").paragraphs == (
        "The Federal Open Market Committee approved the following statement for release by a 12-0 vote:",
        "The Committee decided to raise the target range for the federal funds rate by 1/4 percentage "
        "point to 4 to 4-1/4 percent, in support of the Federal Reserve's dual mandate. The Committee "
        "is continuing its policy of maintaining ample reserves in the banking system.",
        "Economic activity is expanding at a strong pace. While uncertainty remains elevated owing, "
        "in part, to geopolitical developments, domestic spending has been resilient. Productivity "
        "growth is strong, and capital investment is robust. Job gains have kept pace with the "
        "workforce, and the unemployment rate has changed little.",
        "Inflation remains elevated. Today's policy action will help support a timely return of "
        "inflation to the Committee's 2 percent goal. The Committee will deliver price stability.",
    )


def test_inline_markup_leaves_single_spaces():
    # The source reads "point<strong> </strong>to 3-3/4<strong> </strong>to 4 percent".
    rate_paragraph = statement("20260916").paragraphs[1]
    assert rate_paragraph.startswith(
        "The Committee decided to raise the target range for the federal funds rate "
        "by 1/4 percentage point to 3-3/4 to 4 percent, in support of"
    )


def test_empty_paragraph_is_dropped_and_the_dissent_is_kept():
    october = statement("20261028")
    assert len(october.paragraphs) == 5
    assert october.paragraphs[3].endswith("The Committee will deliver price stability.")
    assert october.paragraphs[4] == (
        "Voting against the monetary policy action were Lisa D. Cook and Beth M. Hammack, who preferred "
        "to raise the target range for the federal funds rate by 1/4 percentage point at this meeting."
    )


def test_text_separates_paragraphs_with_a_blank_line():
    assert statement("20261209").text.startswith(
        "The Federal Open Market Committee approved the following statement for release by a 12-0 vote:"
        "\n\nThe Committee decided to raise"
    )


HEADING = (
    '<div class="heading"><p class="article__time">January 27, 2027</p>'
    '<h3 class="title">Federal Reserve issues FOMC statement</h3></div>'
)


def test_line_break_inside_a_paragraph_separates_words():
    html = f'<div id="article">{HEADING}<div><p>Voting for the action were<br>Member One and<br/>Member Two.</p></div></div>'
    assert parse_statement(html).paragraphs == ("Voting for the action were Member One and Member Two.",)


def test_unclosed_paragraph_ends_where_the_next_block_starts():
    html = (
        f'<div id="article">{HEADING}<div><p>The Committee decided to maintain the target range.'
        '<div class="note">Related information</div></div></div>'
    )
    assert parse_statement(html).paragraphs == ("The Committee decided to maintain the target range.",)


def test_related_information_panel_is_not_statement_text():
    # Layout of the May 2022 statement, which links a second release in a side panel.
    html = (
        f'<div id="article">{HEADING}'
        '<div class="col-xs-12 col-sm-8 col-md-8"><p>The Committee is highly attentive to inflation risks.</p></div>'
        '<div class="col-xs-12 col-sm-4 col-md-4"><div class="panel panel-related">'
        '<div class="panel-heading"><h5 class="panel-title text-capitalize">Related Information</h5></div>'
        '<div class="panel-body"><p>Issued with this statement: <a href="/newsevents/pressreleases/'
        'monetary20220504b.htm">Plans for Reducing the Size of the Federal Reserve\'s Balance Sheet</a></p></div>'
        "</div></div></div>"
    )
    assert parse_statement(html).paragraphs == ("The Committee is highly attentive to inflation risks.",)


def test_paragraph_that_is_only_a_link_is_not_statement_text():
    html = (
        f'<div id="article">{HEADING}<div><p>The Committee is highly attentive to inflation risks.</p>'
        '<p> <a href="/newsevents/pressreleases/monetary20220504b.htm">Plans for Reducing the Size of the '
        "Federal Reserve's Balance Sheet</a> </p></div></div>"
    )
    assert parse_statement(html).paragraphs == ("The Committee is highly attentive to inflation risks.",)


def test_link_inside_a_sentence_keeps_its_text():
    html = (
        f'<div id="article">{HEADING}<div><p>The Committee decided to begin reducing its holdings, as described '
        'in the <a href="/newsevents/pressreleases/monetary20220504b.htm">Plans for Reducing the Size of the '
        "Federal Reserve's Balance Sheet</a>.</p></div></div>"
    )
    assert parse_statement(html).paragraphs == (
        "The Committee decided to begin reducing its holdings, as described in the Plans for Reducing "
        "the Size of the Federal Reserve's Balance Sheet.",
    )


@pytest.mark.parametrize(
    "html",
    [
        "",
        "<html><body><h1>Page not found</h1><p>The page you requested is unavailable.</p></body></html>",
        '<div id="article"><p class="article__time">December 09, 2026</p><h3 class="title">Notice</h3></div>',
        '<div id="article"><h3 class="title">Notice</h3><div><p>Some text.</p></div></div>',
        '<div id="article"><p class="article__time">Soon</p><h3 class="title">Notice</h3><div><p>Text.</p></div></div>',
    ],
    ids=["empty", "error page", "no body text", "no date", "unreadable date"],
)
def test_page_that_is_not_a_statement_is_rejected(html):
    with pytest.raises(ValueError):
        parse_statement(html)


def test_calendar_page_is_not_mistaken_for_a_statement():
    with pytest.raises(ValueError):
        parse_statement(page("monetarypolicy/fomccalendars.htm"))


# --- real statement pairs ----------------------------------------------------


def test_september_to_october_2026():
    changes = diff_statements(statement("20260916").text, statement("20261028").text)
    assert kinds(changes) == [
        "modified",  # vote count, 12 – 0 to 10 – 2
        "modified",  # "raise ... by 1/4 percentage point to 3-3/4 to 4" becomes "maintain ... at 3-3/4 to 4"
        "unchanged",  # ample reserves
        "modified",  # activity expanding at a "solid" pace becomes "strong"
        "unchanged",  # uncertainty, domestic spending
        "unchanged",  # productivity, investment
        "unchanged",  # job gains, unemployment
        "unchanged",  # inflation remains elevated
        "removed",  # today's policy action will support a timelier return
        "added",  # the accumulation of more information will help the Committee
        "unchanged",  # price stability
        "added",  # two members voted against
    ]
    pace = changes[3]
    assert pace.before == "Economic activity is expanding at a solid pace."
    assert pace.after == "Economic activity is expanding at a strong pace."
    assert pace.similarity == pytest.approx(14 / 16)
    assert changes[-1].after.startswith("Voting against the monetary policy action were Lisa D. Cook")


def test_october_to_december_2026():
    changes = diff_statements(statement("20261028").text, statement("20261209").text)
    assert kinds(changes) == [
        "modified",  # vote count, 10 – 2 to 12-0
        "modified",  # "maintain ... at 3-3/4 to 4" becomes "raise ... by 1/4 percentage point to 4 to 4-1/4"
        "unchanged",  # ample reserves
        "unchanged",  # activity expanding at a strong pace
        "unchanged",  # uncertainty, domestic spending
        "unchanged",  # productivity, investment
        "unchanged",  # job gains, unemployment
        "unchanged",  # inflation remains elevated
        "removed",  # the accumulation of more information will help the Committee
        "added",  # today's policy action will help support a timely return
        "unchanged",  # price stability
        "removed",  # no dissent in December
    ]
    vote, rate = changes[0], changes[1]
    assert vote.similarity == pytest.approx(28 / 32)
    assert rate.before == (
        "The Committee decided to maintain the target range for the federal funds rate at 3-3/4 to 4 percent, "
        "in support of the Federal Reserve's dual mandate."
    )
    assert rate.after == (
        "The Committee decided to raise the target range for the federal funds rate by 1/4 percentage point "
        "to 4 to 4-1/4 percent, in support of the Federal Reserve's dual mandate."
    )
    assert rate.similarity == pytest.approx(46 / 56)
    assert changes[9].after == (
        "Today's policy action will help support a timely return of inflation to the Committee's 2 percent goal."
    )


# --- meeting calendar --------------------------------------------------------


def test_calendar_lists_every_statement_oldest_first():
    meetings = parse_calendar(page("monetarypolicy/fomccalendars.htm"))
    assert len(meetings) == 48  # eight a year, 2021 to 2026
    assert meetings[0] == Meeting(dt.date(2021, 1, 27), f"{RELEASES}/monetary20210127a.htm")
    assert meetings[-1] == Meeting(dt.date(2026, 12, 9), f"{RELEASES}/monetary20261209a.htm")
    assert [meeting.date for meeting in meetings] == sorted(meeting.date for meeting in meetings)


def test_meeting_spanning_two_months_is_dated_by_its_statement():
    dates = [meeting.date for meeting in parse_calendar(page("monetarypolicy/fomccalendars.htm"))]
    assert dt.date(2024, 5, 1) in dates  # the meeting of 30 April and 1 May 2024
    assert dt.date(2024, 4, 30) not in dates


def test_other_press_releases_on_the_calendar_are_not_statements():
    dates = [meeting.date for meeting in parse_calendar(page("monetarypolicy/fomccalendars.htm"))]
    # 22 August 2025 was a notation vote on the longer-run goals; its release has
    # the same file-name pattern as a policy statement.
    assert dt.date(2025, 8, 22) not in dates
    # The January 2026 meeting also released the longer-run goals ("...b.htm").
    assert dates.count(dt.date(2026, 1, 28)) == 1


def test_meetings_that_have_not_happened_are_left_out():
    meetings = parse_calendar(page("monetarypolicy/fomccalendars.htm"))
    assert all(meeting.date.year <= 2026 for meeting in meetings)


def test_page_without_meetings_gives_an_empty_calendar():
    assert parse_calendar("<html><body><p>Nothing here.</p></body></html>") == []


def test_absolute_statement_link_is_accepted():
    html = f'<a href="{RELEASES}/monetary20270127a.htm">HTML</a>'
    assert parse_calendar(html) == [Meeting(dt.date(2027, 1, 27), f"{RELEASES}/monetary20270127a.htm")]


def test_statement_link_to_another_site_is_ignored():
    html = '<a href="https://example.org/newsevents/pressreleases/monetary20270127a.htm">HTML</a>'
    assert parse_calendar(html) == []


# --- calendar read through the fetcher ---------------------------------------


def test_calendar_groups_the_statements_by_year():
    calendar = Calendar(Fetcher(PAGES.parent, offline=True))
    assert calendar.years() == [2021, 2022, 2023, 2024, 2025, 2026]
    assert [meeting.date for meeting in calendar.year(2026)][-2:] == [dt.date(2026, 10, 28), dt.date(2026, 12, 9)]
    assert len(calendar.year(2021)) == 8
    assert calendar.year(2020) == []


def test_calendar_page_is_read_once_however_many_years_are_asked_for(recorded_pages):
    calendar = Calendar(recorded_pages)
    calendar.years()
    calendar.year(2026)
    calendar.year(2025)
    assert recorded_pages.asked == [CALENDAR_URL]


def test_calendar_page_is_reused_for_an_hour(recorded_site, tmp_path):
    Calendar(recorded_site.fetcher(tmp_path)).years()
    Calendar(recorded_site.fetcher(tmp_path)).years()
    assert recorded_site.urls == [CALENDAR_URL]

    two_hours_ago = time.time() - 7200
    os.utime(tmp_path / "www.federalreserve.gov/monetarypolicy/fomccalendars.htm", (two_hours_ago, two_hours_ago))
    Calendar(recorded_site.fetcher(tmp_path)).years()
    assert recorded_site.urls == [CALENDAR_URL, CALENDAR_URL]
