import datetime as dt
import os
import time
from pathlib import Path

import pytest

from cbdiff import diff_statements
from cbdiff.ecb import INDEX_URL, Calendar, parse_index, parse_statement, parse_year, unread_blocks
from cbdiff.fetch import Fetcher
from cbdiff.statement import Meeting

# Pages recorded from ecb.europa.eu; see tests/fixtures/README.md.
PAGES = Path(__file__).resolve().parent / "fixtures" / "www.ecb.europa.eu"
LISTS = "https://www.ecb.europa.eu/press/govcdec/mopo"
RELEASES = "https://www.ecb.europa.eu/press/pr/date"


def page(relative: str) -> str:
    return (PAGES / relative).read_bytes().decode("utf-8-sig")


def year_list(year: int) -> str:
    return page(f"press/govcdec/mopo/{year}/html/index_include.en.html")


def decision(name: str):
    return parse_statement(page(f"press/pr/date/2026/html/{name}.en.html"))


JULY, SEPTEMBER, OCTOBER = "ecb.mp260723~29f24d99bc", "ecb.mp260910~314e508016", "ecb.mp261029~9a493adf17"
# Recorded on its own on 18 December 2026. The list of 2026 kept in tests/fixtures
# is older than this decision and does not have it.
DECEMBER = "ecb.mp261217~97b834c192"


def kinds(changes):
    return [change.kind for change in changes]


# --- index of yearly lists ---------------------------------------------------


def test_index_names_one_list_per_year():
    lists = parse_index(page("press/govcdec/mopo/html/index.en.html"))
    assert sorted(lists) == list(range(1990, 2027))
    assert lists[2026] == f"{LISTS}/2026/html/index_include.en.html"
    assert lists[1999] == f"{LISTS}/1999/html/index_include.en.html"


def test_index_address_is_the_page_the_lists_are_relative_to():
    assert INDEX_URL == f"{LISTS}/html/index.en.html"


def test_spaces_between_the_lists_are_ignored():
    html = "<dl data-snippets=' ../2027/html/index_include.en.html , ../2026/html/index_include.en.html '></dl>"
    assert parse_index(html) == {
        2027: f"{LISTS}/2027/html/index_include.en.html",
        2026: f"{LISTS}/2026/html/index_include.en.html",
    }


def test_absolute_list_address_is_accepted():
    html = f'<dl data-snippets="{LISTS}/2027/html/index_include.en.html"></dl>'
    assert parse_index(html) == {2027: f"{LISTS}/2027/html/index_include.en.html"}


@pytest.mark.parametrize(
    "snippet",
    [
        "https://example.org/press/govcdec/mopo/2027/html/index_include.en.html",
        "http://www.ecb.europa.eu/press/govcdec/mopo/2027/html/index_include.en.html",
        "../2027/html/index_include.de.html",
        "../../../pr/date/2027/html/index_include.en.html",
        "../html/index_include.en.html",
    ],
    ids=["another site", "plain http", "another language", "another section", "no year"],
)
def test_snippet_that_is_not_a_yearly_list_is_ignored(snippet):
    assert parse_index(f"<dl data-snippets='{snippet}'></dl>") == {}


def test_page_without_lists_gives_an_empty_index():
    assert parse_index("<html><body><p>Scheduled maintenance.</p></body></html>") == {}


# --- yearly lists ------------------------------------------------------------


def test_list_gives_the_decisions_of_the_year_oldest_first():
    assert parse_year(year_list(2026)) == [
        Meeting(dt.date(2026, 2, 5), f"{RELEASES}/2026/html/ecb.mp260205~001d26959b.en.html"),
        Meeting(dt.date(2026, 3, 19), f"{RELEASES}/2026/html/ecb.mp260319~3057739775.en.html"),
        Meeting(dt.date(2026, 4, 30), f"{RELEASES}/2026/html/ecb.mp260430~81b7179e6f.en.html"),
        Meeting(dt.date(2026, 6, 11), f"{RELEASES}/2026/html/ecb.mp260611~4d41bd5e83.en.html"),
        Meeting(dt.date(2026, 7, 23), f"{RELEASES}/2026/html/ecb.mp260723~29f24d99bc.en.html"),
        Meeting(dt.date(2026, 9, 10), f"{RELEASES}/2026/html/ecb.mp260910~314e508016.en.html"),
        Meeting(dt.date(2026, 10, 29), f"{RELEASES}/2026/html/ecb.mp261029~9a493adf17.en.html"),
    ]


def test_accounts_statements_and_combined_documents_are_not_decisions():
    # The 2025 list also links eight accounts, six combined PDFs and two
    # monetary policy statements with questions and answers.
    meetings = parse_year(year_list(2025))
    assert [meeting.date for meeting in meetings] == [
        dt.date(2025, 1, 30),
        dt.date(2025, 3, 6),
        dt.date(2025, 4, 17),
        dt.date(2025, 6, 5),
        dt.date(2025, 7, 24),
        dt.date(2025, 9, 11),
        dt.date(2025, 10, 30),
        dt.date(2025, 12, 18),
    ]
    assert all(meeting.url.startswith(f"{RELEASES}/2025/html/ecb.mp") for meeting in meetings)


def entry(date: str, href: str, title: str) -> str:
    """One entry of a yearly list, with its language menu, as the site writes it."""
    return (
        f'<dt isoDate="{date}"><div class="date">shown date</div></dt>'
        f'<dd><div class="title"><a href="{href}"  >{title}</a></div>'
        f'<div class="ecb-langSelector"><span class="offeredLanguage"><a class="arrow" lang="en" href="{href}">'
        '<span class="ecb-full">English</span></a></span></div></dd>'
    )


def test_older_file_names_and_capitalised_titles_are_decisions_too():
    # 2016: "pr160310.en.html", and one entry titled "Monetary Policy Decisions".
    html = entry("2016-03-10", "/press/pr/date/2016/html/pr160310.en.html", "Monetary Policy Decisions")
    assert parse_year(html) == [Meeting(dt.date(2016, 3, 10), f"{RELEASES}/2016/html/pr160310.en.html")]


def test_other_press_releases_in_the_list_are_left_out():
    html = entry("2020-03-12", "/press/pr/date/2020/html/ecb.mp200312~8d3aec3ff2.en.html", "Monetary policy decisions") + entry(
        "2020-03-18",
        "/press/pr/date/2020/html/ecb.pr200318_1~3949d6f266.en.html",
        "ECB announces €750 billion Pandemic Emergency Purchase Programme (PEPP)",
    )
    assert [meeting.date for meeting in parse_year(html)] == [dt.date(2020, 3, 12)]


def test_documents_listed_under_a_decision_keep_their_own_dates():
    # An account is nested in the entry of its meeting, with a later date.
    html = (
        '<dt isoDate="2026-06-11"><div class="date">11 June 2026</div></dt><dd><div class="title">'
        '<a href="/press/pr/date/2026/html/ecb.mp260611~4d41bd5e83.en.html">Monetary policy decisions</a></div>'
        '<dl><dt isoDate="2026-07-09"><div class="date">9 July 2026</div></dt><dd><div class="title">'
        '<a href="/press/accounts/2026/html/ecb.mg260709~0e7f8241c9.en.html">Meeting of 10-11 June 2026</a></div></dd></dl></dd>'
        + entry("2026-04-30", "/press/pr/date/2026/html/ecb.mp260430~81b7179e6f.en.html", "Monetary policy decisions")
    )
    assert [meeting.date for meeting in parse_year(html)] == [dt.date(2026, 4, 30), dt.date(2026, 6, 11)]


@pytest.mark.parametrize("date", ["", "11 June 2026", "2026-13-01"], ids=["missing", "not ISO", "impossible"])
def test_entry_without_a_readable_date_is_left_out(date):
    assert parse_year(entry(date, "/press/pr/date/2026/html/ecb.mp260611~4d41bd5e83.en.html", "Monetary policy decisions")) == []


def test_decision_linked_on_another_site_is_left_out():
    html = entry("2026-06-11", "https://example.org/press/pr/date/2026/html/ecb.mp260611.en.html", "Monetary policy decisions")
    assert parse_year(html) == []


def test_empty_list_gives_no_decisions():
    # What the list of 1998 holds: a line break.
    assert parse_year("\r\n") == []


# --- decision pages ----------------------------------------------------------


def test_date_and_title_come_from_the_press_release():
    october = decision(OCTOBER)
    assert october.date == dt.date(2026, 10, 29)
    assert october.title == "Monetary policy decisions"


def test_body_is_the_press_release_with_its_headings_and_nothing_else():
    assert decision(OCTOBER).paragraphs == (
        "The Governing Council today decided to keep the three key ECB interest rates unchanged. Energy prices "
        "have continued to rise, posing upside risks to the inflation outlook and downside risks to the growth "
        "outlook. While the full effects of the energy shock are still unfolding, underlying inflation has "
        "remained broadly stable so far and wages do not show a material response at this stage. The increased "
        "magnitude and duration of the energy shock, as well as the implications for indirect and second-round "
        "effects, are likely to drive up inflation and lower growth. Financing conditions have tightened since "
        "the Governing Council’s last meeting, which is likely to weigh on inflation and growth. The Governing "
        "Council is committed to setting monetary policy to ensure that inflation stabilises at its 2% target "
        "in the medium term.",
        "The Governing Council remains well positioned to navigate the current elevated uncertainty. It will "
        "follow a data-dependent and meeting-by-meeting approach to determining the appropriate monetary policy "
        "stance. In particular, the Governing Council’s interest rate decisions will be based on its assessment "
        "of the inflation outlook and the risks surrounding it, in light of the incoming economic and financial "
        "data, as well as the dynamics of underlying inflation and the strength of monetary policy transmission. "
        "The Governing Council is not pre-committing to a particular rate path.",
        "Key ECB interest rates",
        "The interest rates on the deposit facility, the main refinancing operations and the marginal lending "
        "facility will remain unchanged at 2.50%, 2.65% and 2.90% respectively.",
        "Asset purchase programme (APP) and pandemic emergency purchase programme (PEPP)",
        "The APP and PEPP portfolios are declining at a measured and predictable pace, as the Eurosystem no "
        "longer reinvests the principal payments from maturing securities.",
        "The Governing Council stands ready to adjust all of its instruments within its mandate to ensure that "
        "inflation stabilises at its 2% target in the medium term and to preserve the smooth functioning of "
        "monetary policy transmission. Moreover, the Transmission Protection Instrument is available to counter "
        "unwarranted, disorderly market dynamics that pose a serious threat to the transmission of monetary "
        "policy across all euro area countries, thus allowing the Governing Council to more effectively deliver "
        "on its price stability mandate.",
        "The President of the ECB will comment on the considerations underlying these decisions at a press "
        "conference starting at 14:45 CET today.",
    )


def test_non_breaking_space_becomes_a_plain_space():
    # The source reads "by 25&nbsp;basis points".
    assert decision(SEPTEMBER).paragraphs[0].startswith(
        "The Governing Council today decided to raise the three key ECB interest rates by 25 basis points. "
    )


def test_text_separates_paragraphs_and_headings_with_a_blank_line():
    assert (
        "The Governing Council is not pre-committing to a particular rate path."
        "\n\nKey ECB interest rates\n\nThe interest rates on the deposit facility,"
    ) in decision(OCTOBER).text


HEAD_2022 = '<div class="title"><ul><li>PRESS RELEASE</li></ul><h1>Monetary policy decisions</h1></div>'


def release(inner: str) -> str:
    """A page in the layout used since 2022, with the site's blocks around the press release."""
    return (
        "<html><body><nav><p>Monetary policy &amp; markets</p></nav><main>"
        f'{HEAD_2022}<div class="section"><p class="ecb-publicationDate">17 December 2026 </p>{inner}</div>'
        '<div class="related-topics"><h4>Related topics</h4><ul><li><a href="/x">Inflation</a></li></ul>'
        '<div class="disclaimer center"><p><strong>Disclaimer</strong> Please note.</p></div></div>'
        '<div class="address-box -top-arrow"><div class="headline">CONTACT</div><h2>European Central Bank</h2>'
        "<ul><li>Sonnemannstrasse 20</li></ul><p>Reproduction is permitted provided that the source is acknowledged.</p>"
        "</div></main><footer><p>Follow us</p></footer></body></html>"
    )


def test_navigation_related_topics_and_contact_box_are_not_text():
    statement = parse_statement(release("<p>The Governing Council today decided to keep rates unchanged.</p>"))
    assert statement.date == dt.date(2026, 12, 17)
    assert statement.paragraphs == ("The Governing Council today decided to keep rates unchanged.",)


def test_row_of_asterisks_is_not_text():
    statement = parse_statement(release("<p>Rates are unchanged.</p><p>***</p><p>The Council stands ready.</p>"))
    assert statement.paragraphs == ("Rates are unchanged.", "The Council stands ready.")


def test_items_of_a_list_are_paragraphs():
    # Layout of 8 October 2008, when the three rate cuts were given as bullet points.
    statement = parse_statement(
        release(
            "<p>The Governing Council has taken the following monetary policy decisions:</p>"
            "<ul><li>The minimum bid rate will be reduced by 50 basis points to 3.75 %.</li>"
            "<li>The interest rate on the deposit facility will be reduced to 2.75 %.</li></ul>"
            "<p>It remains imperative to avoid second-round effects.</p>"
        )
    )
    assert statement.paragraphs == (
        "The Governing Council has taken the following monetary policy decisions:",
        "The minimum bid rate will be reduced by 50 basis points to 3.75 %.",
        "The interest rate on the deposit facility will be reduced to 2.75 %.",
        "It remains imperative to avoid second-round effects.",
    )


def test_line_break_inside_a_paragraph_separates_words():
    statement = parse_statement(release("<p>Inflation is likely to stay above target.<br>Staff now see it at 2.5%.</p>"))
    assert statement.paragraphs == ("Inflation is likely to stay above target. Staff now see it at 2.5%.",)


def test_link_inside_a_paragraph_keeps_its_text():
    statement = parse_statement(release('<p>Bank of England: <a href="http://www.bankofengland.co.uk">www.bankofengland.co.uk</a></p>'))
    assert statement.paragraphs == ("Bank of England: www.bankofengland.co.uk",)


BODY = "<p>At today's meeting the Governing Council decided that rates will remain unchanged.</p>"
EXPECTED_BODY = ("At today's meeting the Governing Council decided that rates will remain unchanged.",)


def test_layout_of_1999_to_2016_has_the_date_above_the_text():
    html = (
        '<main><div class="ecb-pressCategory">PRESS RELEASE</div>'
        '<div class="title"><h1 class="ecb-pressContentTitle">Monetary policy decisions</h1></div>'
        f'<div class="ecb-pressContentPubDate">4 March 1999</div><div class="section">{BODY}</div>'
        '<div class="address-box -top-arrow"><p>Reproduction is permitted.</p></div></main>'
    )
    statement = parse_statement(html)
    assert (statement.date, statement.title) == (dt.date(1999, 3, 4), "Monetary policy decisions")
    assert statement.paragraphs == EXPECTED_BODY


def test_layout_of_2015_wraps_the_text_in_an_article():
    html = (
        '<main><div class="title"><h1 class="ecb-pressContentTitle">Monetary policy decisions</h1></div>'
        f'<div class="ecb-pressContentPubDate">22 January 2015</div><div class="section"><article>{BODY}</article></div></main>'
    )
    statement = parse_statement(html)
    assert statement.date == dt.date(2015, 1, 22)
    assert statement.paragraphs == EXPECTED_BODY


def test_layout_of_2019_has_the_date_as_the_first_paragraph():
    html = (
        '<main><div class="title"><ul><li class="ecb-pressCategory">PRESS RELEASE</li></ul>'
        '<h1 class="ecb-pressContentTitle">Monetary policy decisions</h1></div>'
        f'<div class="section"><p class="ecb-pressContentPubDate">12 September 2019</p>{BODY}</div></main>'
    )
    statement = parse_statement(html)
    assert statement.date == dt.date(2019, 9, 12)
    assert statement.paragraphs == EXPECTED_BODY


def test_layout_of_2020_has_the_date_beside_the_category():
    html = (
        '<main><div class="title"><ul><li class="ecb-pressCategory">PRESS RELEASE</li>'
        '<li class="ecb-publicationDate">12 March 2020</li></ul>'
        '<h1 class="ecb-pressContentTitle">Monetary policy decisions</h1></div>'
        f'<div class="section">{BODY}</div></main>'
    )
    statement = parse_statement(html)
    assert (statement.date, statement.title) == (dt.date(2020, 3, 12), "Monetary policy decisions")
    assert statement.paragraphs == EXPECTED_BODY


# The decision of 6 September 2012 is the only one of the 320 published since
# 1999 whose page has no date element: the page is headed "PRESS RELEASE", and
# date and title share a heading at the top of the text.
HEAD_SEPTEMBER_2012 = (
    '<div class="title"><h1 class="press0">PRESS RELEASE</h1></div>'
    '<div class="embargo">Transmission embargo until <br>3 p.m. CET on Monday, 20 August 2012</div>'
)


def test_layout_of_6_september_2012_has_date_and_title_in_a_heading_of_the_text():
    html = (
        f'<main>{HEAD_SEPTEMBER_2012}<div class="section">'
        f"<h2>6 September 2012 - Monetary policy decisions</h2>{BODY}</div>"
        '<div class="address-box -top-arrow"><p>Reproduction is permitted.</p></div></main>'
    )
    statement = parse_statement(html)
    assert (statement.date, statement.title) == (dt.date(2012, 9, 6), "Monetary policy decisions")
    assert statement.paragraphs == EXPECTED_BODY


def test_heading_with_a_date_is_text_when_the_page_has_a_date_of_its_own():
    html = (
        '<main><div class="title"><h1 class="ecb-pressContentTitle">Monetary policy decisions</h1></div>'
        '<div class="ecb-pressContentPubDate">4 March 1999</div>'
        f'<div class="section"><h2>25 March 1999 - Next meeting</h2>{BODY}</div></main>'
    )
    statement = parse_statement(html)
    assert (statement.date, statement.title) == (dt.date(1999, 3, 4), "Monetary policy decisions")
    assert statement.paragraphs == ("25 March 1999 - Next meeting",) + EXPECTED_BODY


@pytest.mark.parametrize(
    "section",
    [
        "<h2>6 September 2012 - Monetary policy decisions</h2>",
        f"<h2>Monetary policy decisions</h2>{BODY}",
        f"<h2>31 September 2012 - Monetary policy decisions</h2>{BODY}",
        f"<p>6 September 2012 - Monetary policy decisions</p>{BODY}",
    ],
    ids=["heading and nothing else", "heading without a date", "impossible date", "not a heading"],
)
def test_page_without_a_date_element_needs_a_dated_heading_and_text(section):
    with pytest.raises(ValueError):
        parse_statement(f'<main>{HEAD_SEPTEMBER_2012}<div class="section">{section}</div></main>')


# On 22 April and 21 October 1999 the numbered decisions follow the opening
# sentence in a block of their own, beside the section and not inside it.
APRIL_1999 = (
    '<main><div class="ecb-pressCategory">PRESS RELEASE</div>'
    '<div class="title"><h1 class="ecb-pressContentTitle">Monetary policy decisions</h1></div>'
    '<div class="ecb-pressContentPubDate">22 April 1999</div>'
    '<div class="section"><p>At today\'s meeting, the Governing Council of the ECB took the following decisions: </p></div>'
    '<div class="orderedlist"><ol style="list-style-type:decimal;">'
    "<li> The interest rates will remain unchanged at 2.5%, 3.5% and 1.5%, respectively. </li>"
    "<li> The intention is to allot an unchanged amount of EUR 15 billion per operation. </li></ol></div>"
    '<div class="address-box -top-arrow"><ul><li>Sonnemannstrasse 20</li></ul><p>Reproduction is permitted.</p></div></main>'
)


def test_numbered_decisions_beside_the_section_are_text():
    statement = parse_statement(APRIL_1999)
    assert statement.date == dt.date(1999, 4, 22)
    assert statement.paragraphs == (
        "At today's meeting, the Governing Council of the ECB took the following decisions:",
        "The interest rates will remain unchanged at 2.5%, 3.5% and 1.5%, respectively.",
        "The intention is to allot an unchanged amount of EUR 15 billion per operation.",
    )


# --- blocks that are not read -------------------------------------------------


def test_every_block_of_the_recorded_decisions_is_text_or_part_of_the_page():
    for name in (JULY, SEPTEMBER, OCTOBER, DECEMBER):
        assert unread_blocks(page(f"press/pr/date/2026/html/{name}.en.html")) == []


def test_layouts_of_1999_and_2012_have_no_unread_block():
    september_2012 = (
        f'<main>{HEAD_SEPTEMBER_2012}<div class="section">'
        f"<h2>6 September 2012 - Monetary policy decisions</h2>{BODY}</div>"
        '<div class="address-box -top-arrow"><p>Reproduction is permitted.</p></div></main>'
    )
    assert unread_blocks(APRIL_1999) == []
    assert unread_blocks(september_2012) == []


def test_see_also_box_of_2015_and_2016_is_part_of_the_page():
    # After the contact box: links to calendars, related press releases and pictures.
    html = (
        '<main><div class="ecb-pressCategory">PRESS RELEASE</div>'
        '<div class="title"><h1 class="ecb-pressContentTitle">Monetary policy decisions</h1></div>'
        f'<div class="ecb-pressContentPubDate">10 March 2016</div><div class="section">{BODY}</div>'
        '<div class="address-box -top-arrow"><p>Reproduction is permitted.</p></div>'
        '<div class="see-also-boxes -align-center -two-columns"><div class="see-also-box">'
        '<h3>SEE ALSO</h3><p>Find out more about related content</p><ul><li><a href="/x">Calendars</a></li></ul>'
        "</div></div></main>"
    )
    assert unread_blocks(html) == []
    assert parse_statement(html).paragraphs == EXPECTED_BODY


def test_block_that_is_neither_text_nor_part_of_the_page_is_named():
    html = (
        f'<main>{HEAD_2022}<div class="section"><p class="ecb-publicationDate">29 October 2026</p>{BODY}</div>'
        '<div class="footnotes extra"><div><p>Rates in percentages per annum.</p></div></div>'
        '<div><p>No class at all.</p></div>'
        '<div class="address-box -top-arrow"><div class="content-box"><p>Reproduction is permitted.</p></div></div></main>'
    )
    assert unread_blocks(html) == ["div.footnotes.extra", "div"]
    assert parse_statement(html).paragraphs == EXPECTED_BODY


def test_text_directly_under_the_page_heading_is_named():
    html = (
        f'<main>{HEAD_2022}<div class="section"><p class="ecb-publicationDate">29 October 2026</p>{BODY}</div>'
        "<p>A sentence outside every block.</p><ul><li>An item outside every block.</li></ul></main>"
    )
    assert unread_blocks(html) == ["p", "li"]


def test_blocks_nested_in_the_text_or_in_the_page_furniture_are_not_named():
    html = (
        f'<main>{HEAD_2022}<div class="section"><p class="ecb-publicationDate">29 October 2026</p>'
        f'<div class="box"><div class="inner">{BODY}</div></div></div>'
        '<div class="related-topics"><div class="taxonomy-tags"><ul><li>Monetary policy</li></ul></div></div></main>'
    )
    assert unread_blocks(html) == []
    assert parse_statement(html).paragraphs == EXPECTED_BODY


def test_page_without_a_release_has_nothing_to_name():
    assert unread_blocks("<html><body><h1>Page not found</h1><p>Unavailable.</p></body></html>") == []


@pytest.mark.parametrize(
    "html",
    [
        "",
        "<html><body><h1>Page not found</h1><p>The page you requested is unavailable.</p></body></html>",
        f'<main>{HEAD_2022}<div class="section"><p class="ecb-publicationDate">17 December 2026</p></div></main>',
        f'<main>{HEAD_2022}<div class="section"><p>Rates are unchanged.</p></div></main>',
        f'<main>{HEAD_2022}<div class="section"><p class="ecb-publicationDate">Soon</p><p>Rates are unchanged.</p></div></main>',
        f'<main>{HEAD_2022}<div class="section"><p class="ecb-publicationDate">31 February 2026</p><p>Rates.</p></div></main>',
    ],
    ids=["empty", "error page", "no body text", "no date", "unreadable date", "impossible date"],
)
def test_page_that_is_not_a_press_release_is_rejected(html):
    with pytest.raises(ValueError):
        parse_statement(html)


def test_index_page_is_not_mistaken_for_a_decision():
    with pytest.raises(ValueError):
        parse_statement(page("press/govcdec/mopo/html/index.en.html"))


# --- real pairs of decisions -------------------------------------------------


def test_july_to_september_2026():
    changes = diff_statements(decision(JULY).text, decision(SEPTEMBER).text)
    assert kinds(changes) == [
        "modified",  # "keep the three key ECB interest rates unchanged" becomes "raise ... by 25 basis points"
        "removed",  # outlook for energy prices close to the June baseline
        "removed",  # uncertainty remains high
        "removed",  # closely monitoring the intensity and duration of the shock
        "added",  # the conflict continues to generate inflation pressures
        "modified",  # "is committed to setting monetary policy" becomes "today's decision underscores the ... commitment"
        "added",  # staff projections, headline inflation
        "added",  # inflation excluding energy and food
        "added",  # revision of the inflation baseline
        "added",  # growth baseline
        "added",  # upward revision of growth
        "added",  # the outlook remains highly uncertain
        "added",  # staff scenarios for the energy shock
        "unchanged",  # well positioned to navigate the uncertainty
        "unchanged",  # data-dependent and meeting-by-meeting approach
        "unchanged",  # what the rate decisions will be based on
        "unchanged",  # not pre-committing to a particular rate path
        "unchanged",  # heading: Key ECB interest rates
        "added",  # decided to raise the three key ECB interest rates
        "modified",  # "will remain unchanged at 2.25%, ..." becomes "will be increased to 2.50%, ..., with effect from"
        "unchanged",  # heading: APP and PEPP
        "unchanged",  # portfolios are declining
        "unchanged",  # stands ready to adjust all of its instruments
        "unchanged",  # Transmission Protection Instrument
        "unchanged",  # press conference at 14:45 CET
    ]
    decided = changes[0]
    assert decided.before == "The Governing Council today decided to keep the three key ECB interest rates unchanged."
    assert decided.after == (
        "The Governing Council today decided to raise the three key ECB interest rates by 25 basis points."
    )
    assert decided.similarity == pytest.approx(24 / 31)
    rates = changes[19]
    assert rates.before.endswith("facility will remain unchanged at 2.25%, 2.40% and 2.65% respectively.")
    assert rates.after.endswith(
        "facility will be increased to 2.50%, 2.65% and 2.90% respectively, with effect from 16 September 2026."
    )
    assert rates.similarity == pytest.approx(36 / 57)


def test_decision_of_december_2026_is_read_from_its_first_line_to_its_last():
    december = decision(DECEMBER)
    assert december.date == dt.date(2026, 12, 17)
    assert december.title == "Monetary policy decisions"
    assert len(december.paragraphs) == 10
    assert december.paragraphs[0].startswith(
        "The Governing Council today decided to raise the three key ECB interest rates by 25 basis points."
    )
    assert december.paragraphs[-1] == (
        "The President of the ECB will comment on the considerations underlying these decisions "
        "at a press conference starting at 14:45 CET today."
    )


def test_october_to_december_2026():
    changes = diff_statements(decision(OCTOBER).text, decision(DECEMBER).text)
    assert kinds(changes) == [
        "modified",  # "keep ... unchanged" becomes "raise ... by 25 basis points"
        "removed",  # energy prices have continued to rise
        "removed",  # underlying inflation broadly stable, no material response of wages
        "removed",  # magnitude and duration of the energy shock
        "removed",  # financing conditions have tightened
        "added",  # the energy shock has proved more persistent
        "added",  # stronger inflationary pressures
        "added",  # impact on underlying inflation and wages limited so far
        "added",  # the economy has continued to grow, at a slower pace
        "added",  # today's decision will help to contain the pass-through
        "unchanged",  # committed to inflation stabilising at 2%
        "added",  # staff projections, headline inflation
        "added",  # inflation excluding energy and food
        "added",  # the inflation path has been revised up
        "added",  # staff project the economy to grow
        "added",  # the outlook remains highly uncertain
        "added",  # risks to the growth outlook
        "added",  # risks to the inflation outlook
        "unchanged",  # well positioned to navigate the current elevated uncertainty
        "unchanged",  # data-dependent and meeting-by-meeting approach
        "unchanged",  # what the rate decisions will be based on
        "unchanged",  # not pre-committing to a particular rate path
        "unchanged",  # heading: Key ECB interest rates
        "added",  # decided to raise the three key ECB interest rates
        "modified",  # "will remain unchanged at" becomes "will be increased to ..., with effect from 23 December 2026"
        "unchanged",  # heading: APP and PEPP
        "unchanged",  # portfolios are declining
        "unchanged",  # stands ready to adjust all of its instruments
        "unchanged",  # Transmission Protection Instrument
        "unchanged",  # press conference
    ]
    rates = changes[24]
    assert rates.before.endswith("will remain unchanged at 2.50%, 2.65% and 2.90% respectively.")
    assert rates.after.endswith(
        "will be increased to 2.75%, 2.90% and 3.15% respectively, with effect from 23 December 2026."
    )


def test_september_to_october_2026():
    changes = diff_statements(decision(SEPTEMBER).text, decision(OCTOBER).text)
    assert kinds(changes) == [
        "modified",  # "raise ... by 25 basis points" becomes "keep ... unchanged"
        "removed",  # the conflict continues to generate inflation pressures
        "added",  # energy prices have continued to rise
        "added",  # underlying inflation broadly stable, no material response of wages
        "added",  # magnitude and duration of the energy shock
        "added",  # financing conditions have tightened
        "modified",  # "today's decision underscores the ... commitment" becomes "is committed"
        "removed",  # staff projections, headline inflation
        "removed",  # inflation excluding energy and food
        "removed",  # revision of the inflation baseline
        "removed",  # growth baseline
        "removed",  # upward revision of growth
        "removed",  # the outlook remains highly uncertain
        "removed",  # staff scenarios for the energy shock
        "modified",  # "the uncertainty caused by the conflict" becomes "the current elevated uncertainty"
        "unchanged",  # data-dependent and meeting-by-meeting approach
        "unchanged",  # what the rate decisions will be based on
        "unchanged",  # not pre-committing to a particular rate path
        "unchanged",  # heading: Key ECB interest rates
        "removed",  # decided to raise the three key ECB interest rates
        "modified",  # "will be increased to ..., with effect from 16 September 2026" becomes "will remain unchanged at"
        "unchanged",  # heading: APP and PEPP
        "unchanged",  # portfolios are declining
        "unchanged",  # stands ready to adjust all of its instruments
        "unchanged",  # Transmission Protection Instrument
        "unchanged",  # press conference at 14:45 CET
    ]
    positioned = changes[14]
    assert positioned.before == (
        "With today’s decision, the Governing Council remains well positioned to navigate the uncertainty "
        "caused by the conflict."
    )
    assert positioned.after == "The Governing Council remains well positioned to navigate the current elevated uncertainty."
    assert positioned.similarity == pytest.approx(18 / 29)
    rates = changes[20]
    assert rates.after == (
        "The interest rates on the deposit facility, the main refinancing operations and the marginal lending "
        "facility will remain unchanged at 2.50%, 2.65% and 2.90% respectively."
    )
    assert rates.similarity == pytest.approx(42 / 57)


def test_a_decision_compared_with_itself_is_unchanged():
    text = decision(OCTOBER).text
    assert set(kinds(diff_statements(text, text))) == {"unchanged"}


# --- lists read through the fetcher ------------------------------------------


def test_calendar_covers_the_years_since_1999():
    # The index also names lists for 1990 to 1998, before the ECB set monetary policy.
    calendar = Calendar(Fetcher(PAGES.parent, offline=True))
    assert calendar.years() == list(range(1999, 2027))


def test_yearly_list_is_downloaded_only_when_its_year_is_asked_for(recorded_site, tmp_path):
    calendar = Calendar(recorded_site.fetcher(tmp_path))
    assert calendar.years()[-1] == 2026
    assert recorded_site.urls == [INDEX_URL]

    assert [meeting.date for meeting in calendar.year(2026)][-1] == dt.date(2026, 10, 29)
    assert len(calendar.year(2026)) == 7
    assert recorded_site.urls == [INDEX_URL, f"{LISTS}/2026/html/index_include.en.html"]


def test_index_and_lists_are_read_once_per_calendar(recorded_pages):
    calendar = Calendar(recorded_pages)
    calendar.years()
    calendar.year(2026)
    calendar.years()
    calendar.year(2026)
    assert recorded_pages.asked == [INDEX_URL, f"{LISTS}/2026/html/index_include.en.html"]


def test_year_without_a_list_has_no_decisions_and_costs_no_request(recorded_site, tmp_path):
    calendar = Calendar(recorded_site.fetcher(tmp_path))
    assert calendar.year(2031) == []
    assert calendar.year(1998) == []
    assert recorded_site.urls == [INDEX_URL]


THIS_YEAR = dt.datetime.now(dt.timezone.utc).year
LAST_YEAR = THIS_YEAR - 1


def serve_two_years(recorded_site) -> None:
    """An index with the running year and the one before, each with one decision."""
    recorded_site.pages = {
        INDEX_URL: (
            f"<dl data-snippets='../{THIS_YEAR}/html/index_include.en.html,"
            f"../{LAST_YEAR}/html/index_include.en.html'></dl>"
        ).encode(),
        f"{LISTS}/{THIS_YEAR}/html/index_include.en.html": entry(
            f"{THIS_YEAR}-01-30", f"/press/pr/date/{THIS_YEAR}/html/first.en.html", "Monetary policy decisions"
        ).encode(),
        f"{LISTS}/{LAST_YEAR}/html/index_include.en.html": entry(
            f"{LAST_YEAR}-12-18", f"/press/pr/date/{LAST_YEAR}/html/last.en.html", "Monetary policy decisions"
        ).encode(),
    }


def saved_at(cache: Path, year: int, when: dt.datetime) -> None:
    """Pretend the cached list of ``year`` was downloaded at ``when``."""
    cached = cache / f"www.ecb.europa.eu/press/govcdec/mopo/{year}/html/index_include.en.html"
    os.utime(cached, (when.timestamp(), when.timestamp()))


def downloads(recorded_site, year: int) -> int:
    return recorded_site.urls.count(f"{LISTS}/{year}/html/index_include.en.html")


def test_list_of_the_running_year_is_reused_for_an_hour(recorded_site, tmp_path):
    serve_two_years(recorded_site)
    assert [meeting.date for meeting in Calendar(recorded_site.fetcher(tmp_path)).year(THIS_YEAR)] == [dt.date(THIS_YEAR, 1, 30)]
    Calendar(recorded_site.fetcher(tmp_path)).year(THIS_YEAR)
    assert downloads(recorded_site, THIS_YEAR) == 1

    saved_at(tmp_path, THIS_YEAR, dt.datetime.fromtimestamp(time.time() - 7200, dt.timezone.utc))
    Calendar(recorded_site.fetcher(tmp_path)).year(THIS_YEAR)
    assert downloads(recorded_site, THIS_YEAR) == 2


def test_list_of_a_finished_year_is_kept_once_it_was_saved_after_the_year_ended(recorded_site, tmp_path):
    serve_two_years(recorded_site)
    Calendar(recorded_site.fetcher(tmp_path)).year(LAST_YEAR)
    saved_at(tmp_path, LAST_YEAR, dt.datetime(THIS_YEAR, 1, 1, 0, 0, 1, tzinfo=dt.timezone.utc))

    assert [meeting.date for meeting in Calendar(recorded_site.fetcher(tmp_path)).year(LAST_YEAR)] == [dt.date(LAST_YEAR, 12, 18)]
    assert downloads(recorded_site, LAST_YEAR) == 1


def test_list_of_a_finished_year_saved_before_its_end_is_downloaded_again(recorded_site, tmp_path):
    # A copy from early December would miss the decision of the last meeting.
    serve_two_years(recorded_site)
    Calendar(recorded_site.fetcher(tmp_path)).year(LAST_YEAR)
    saved_at(tmp_path, LAST_YEAR, dt.datetime(LAST_YEAR, 12, 10, tzinfo=dt.timezone.utc))

    Calendar(recorded_site.fetcher(tmp_path)).year(LAST_YEAR)
    assert downloads(recorded_site, LAST_YEAR) == 2
