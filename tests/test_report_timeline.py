"""The timeline as a page: a line for each statement, drawn like the map of a report."""

import pytest

from cbdiff import Side, Step, __version__, diff_statements, load_lexicon, measure_turnover, render_timeline_html

FIRST = "Economic activity is expanding at a solid pace. Inflation remains elevated. Risks are balanced."
SECOND = "Economic activity is expanding at a strong pace. Inflation remains elevated. Risks are balanced."
# Shorter than the two before it, and all of it new.
THIRD = "The Committee decided to lower the target range."

TITLE = "Timeline of statements"


def step(before, after, earlier, later, **options):
    return Step(Side(before), Side(after), diff_statements(earlier, later), **options)


def steps(**options):
    return [step("January", "March", FIRST, SECOND, **options), step("March", "May", SECOND, THIRD, **options)]


def lines(page):
    return page.one("table", "timeline").one("tbody").all("tr", "step")


def cells(line):
    """The figures of a line by the heading of their column."""
    headings = [heading.text() for heading in line_table_head(line)]
    return dict(zip(headings, [cell.text() for cell in line.all("td")[1:]]))


def line_table_head(line):
    return line.table_head


@pytest.fixture
def read_timeline(read_page):
    """Parse a timeline page and give each line the headings of its table."""

    def read(html):
        page = read_page(html)
        head = page.one("table", "timeline").one("thead").all("th")[1:]
        for line in lines(page):
            line.table_head = head
        return page

    return read


def width(ribbon):
    return float(ribbon.attrs["style"].removeprefix("width:").removesuffix("%"))


# --- the document ----------------------------------------------------------------


def test_the_page_is_a_whole_document_that_asks_the_network_for_nothing(read_page):
    html = render_timeline_html(steps(), title=TITLE, lexicon=load_lexicon())
    assert html.startswith('<!DOCTYPE html>\n<html lang="en">\n')
    assert html.endswith("</html>\n")
    page = read_page(html)
    assert page.one("title").text() == TITLE
    assert page.one("h1").text() == TITLE
    for tag in ("script", "link", "img", "iframe", "object", "embed", "video", "audio", "base", "form"):
        assert page.all(tag) == [], f"<{tag}> in the page"
    style = page.one("style").text()
    assert "url(" not in style and "@import" not in style and "http" not in style


def test_the_same_steps_give_the_same_page():
    assert render_timeline_html(steps(), title=TITLE) == render_timeline_html(steps(), title=TITLE)


def test_the_header_counts_the_comparisons_and_averages_them(read_page):
    page = read_page(render_timeline_html(steps(), title=TITLE))
    turnovers = [measure_turnover(one.changes) for one in steps()]
    new = sum(turnover.new for turnover in turnovers) / 2
    cosine = sum(turnover.cosine for turnover in turnovers) / 2
    assert page.one("p", "counts").text() == (
        f"2 comparisons, the latest first. On average {new:.1%} of the words are new, and the cosine is {cosine:.3f}."
    )


def test_a_single_comparison_is_not_averaged(read_page):
    page = read_page(render_timeline_html(steps()[:1], title=TITLE))
    assert page.one("p", "counts").text() == "1 comparison. 7.1% of the words are new, and the cosine is 0.929."


# --- the lines -------------------------------------------------------------------


def test_there_is_a_line_for_each_step_and_the_latest_comes_first(read_timeline):
    page = read_timeline(render_timeline_html(steps(), title=TITLE))
    assert [line.one("th").text() for line in lines(page)] == ["May", "March"]


def test_a_line_is_named_by_its_label_when_it_has_one(read_timeline):
    page = read_timeline(render_timeline_html(steps(label="short"), title=TITLE))
    assert [line.one("th").text() for line in lines(page)] == ["short", "short"]


def test_the_figures_of_a_line_are_those_of_its_comparison(read_timeline):
    page = read_timeline(render_timeline_html(steps(), title=TITLE))
    may, march = lines(page)
    # One sentence of three was reworded: one word of fourteen is new.
    assert cells(march) == {"unchanged": "2 of 3", "words": "14", "new": "7.1%", "cosine": "0.929"}
    # One sentence where there were three, and not a word in common.
    assert cells(may) == {"unchanged": "0 of 1", "words": "8", "new": "100.0%", "cosine": "0.000"}


def test_the_map_of_a_line_has_a_column_for_each_sentence_of_the_comparison(read_timeline):
    page = read_timeline(render_timeline_html(steps(), title=TITLE))
    may, march = lines(page)
    assert len(march.one("div", "ribbon").all(None, "col")) == 3
    # Three sentences that went and one that came.
    assert len(may.one("div", "ribbon").all(None, "col")) == 4


def test_the_maps_share_one_scale(read_timeline):
    page = read_timeline(render_timeline_html(steps(), title=TITLE))
    may, march = (line.one("div", "ribbon") for line in lines(page))
    # March is 14 words wide. May sets 14 words that went beside 8 that came: 22.
    assert width(may) == 100.0
    assert width(march) == pytest.approx(100 * 14 / 22, abs=0.05)


def test_without_pages_the_map_leads_nowhere_and_the_line_to_nothing(read_timeline):
    page = read_timeline(render_timeline_html(steps(), title=TITLE))
    assert page.one("table", "timeline").all("a") == []
    assert {column.tag for column in page.all(None, "col")} == {"span"}


def test_a_line_leads_to_its_statement_when_that_has_a_web_address(read_timeline):
    one = Step(Side("January"), Side("March", "https://example.org/march"), diff_statements(FIRST, SECOND))
    page = read_timeline(render_timeline_html([one], title=TITLE))
    assert lines(page)[0].one("th").one("a").attrs["href"] == "https://example.org/march"


def test_with_a_page_the_line_and_every_sentence_of_its_map_lead_there(read_timeline):
    page = read_timeline(render_timeline_html(steps(href="pair.html"), title=TITLE))
    march = lines(page)[1]
    assert march.one("th").one("a").attrs["href"] == "pair.html"
    assert [column.attrs["href"] for column in march.all("a", "col")] == ["pair.html#s1", "pair.html#s2", "pair.html#s3"]


def test_what_comes_from_outside_is_escaped(read_timeline):
    one = Step(
        Side("<b>January</b>"),
        Side("<b>March</b>"),
        diff_statements(FIRST, SECOND),
        label='<i>"Mar"</i>',
        href='a"b.html',
    )
    html = render_timeline_html([one], title="<script>alert(1)</script>", credit="Board & <Bank>")
    assert "<script>" not in html and "<i>" not in html and "<b>" not in html
    page = read_timeline(html)
    assert page.one("h1").text() == "<script>alert(1)</script>"
    assert lines(page)[0].one("th").one("a").attrs["href"] == 'a"b.html'
    assert [column.attrs["href"] for column in page.all("a", "col")][:1] == ['a"b.html#s1']
    assert "Source: Board & <Bank>." in page.one("footer").text()


# --- tone, and the foot of the page ----------------------------------------------


def test_with_a_word_list_each_line_has_the_net_tone_of_its_statement(read_timeline):
    page = read_timeline(render_timeline_html(steps(), title=TITLE, lexicon=load_lexicon()))
    may, march = lines(page)
    # A strong pace and elevated inflation are hawkish; a lower target range is dovish.
    assert cells(march)["tone"] == "+1.00"
    assert cells(may)["tone"] == "\u22121.00"


def test_without_a_word_list_there_is_no_tone(read_timeline):
    page = read_timeline(render_timeline_html(steps(), title=TITLE))
    assert "tone" not in cells(lines(page)[0])
    assert "Tone is counted" not in page.one("footer").text()


def test_the_foot_says_how_to_read_the_page_and_that_it_is_not_advice(read_page):
    page = read_page(render_timeline_html(steps(), title=TITLE, threshold=0.75, lexicon=load_lexicon()))
    foot = page.one("footer").text()
    assert "a word-level similarity of at least 0.75" in foot
    assert "Tone is counted, not read" in foot
    assert f"the word list that ships with cbdiff {__version__}" in foot
    assert "Not investment advice." in foot


def test_a_page_of_a_site_says_where_it_stands(read_page):
    page = read_page(render_timeline_html(steps(), title=TITLE, trail=[("cbdiff", "../index.html")]))
    assert [(link.text(), link.attrs["href"]) for link in page.one("nav").all("a")] == [("cbdiff", "../index.html")]
    assert read_page(render_timeline_html(steps(), title=TITLE)).all("nav") == []
