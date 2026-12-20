"""``build_site``: a front page, and for each publisher a timeline and a page for every pair."""

import datetime as dt

import pytest

from cbdiff import Publisher, Series, Side, Step, build_site, diff_statements, load_lexicon, render_index_html
from cbdiff.statement import Meeting

JANUARY = "Economic activity is expanding at a solid pace. Inflation remains elevated. Risks are balanced."
MARCH = "Economic activity is expanding at a strong pace. Inflation remains elevated. Risks are balanced."
MAY = "Economic activity is expanding at a strong pace. Inflation has eased. The Committee decided to wait."
LONGER = MAY + " Risks have risen. Job gains have slowed."


def meeting(month: int, day: int) -> Meeting:
    return Meeting(dt.date(2026, month, day), f"https://example.org/2026-{month:02d}-{day:02d}")


def bank(slug="fed", texts=(JANUARY, MARCH, MAY)):
    meetings = [meeting(1, 28), meeting(3, 18), meeting(5, 6)][: len(texts)]
    return Publisher(
        slug=slug,
        name="A central bank",
        title="Policy statements",
        one="policy statement",
        credit="The Bank",
        meetings=meetings,
        texts=list(texts),
    )


def links(page):
    return [(link.text(), link.attrs["href"]) for link in page.all("a") if "col" not in link.classes]


@pytest.fixture
def built(tmp_path, read_page):
    """Build a site and read its pages by their path under the directory."""

    def build(*publishers, **options):
        written = build_site(tmp_path / "site", publishers or [bank()], **options)
        return {
            path.relative_to(tmp_path / "site").as_posix(): read_page(path.read_text(encoding="utf-8"))
            for path in written
        }

    return build


def test_the_pages_of_a_site(built):
    pages = built()
    assert list(pages) == ["index.html", "fed/2026-03-18.html", "fed/2026-05-06.html", "fed/index.html"]


def test_every_link_between_the_pages_leads_to_a_page_and_to_a_place_in_it(built, tmp_path):
    pages = built(bank("fed"), bank("ecb"))
    assert len(pages) == 7
    for name, page in pages.items():
        folder = name.rpartition("/")[0]
        for link in page.all("a"):
            href = link.attrs["href"]
            if href.startswith(("https://", "#")):
                continue
            target, _, place = href.partition("#")
            parts = [part for part in f"{folder}/{target}".split("/") if part]
            while ".." in parts:
                at = parts.index("..")
                del parts[at - 1 : at + 1]
            there = pages["/".join(parts)]
            if place:
                assert [node for node in there.walk() if node.attrs.get("id") == place], f"{name}: {href}"


def test_a_pair_is_the_report_of_its_two_statements(built):
    page = built(lexicon=load_lexicon())["fed/2026-05-06.html"]
    assert page.one("h1").text() == "Policy statements, 18 March to 6 May 2026"
    assert [side.text() for side in page.all("p", "side")] == ["18 March 2026", "6 May 2026"]
    assert page.one("p", "counts").text() == "1 unchanged, 0 modified, 2 added, 2 removed"
    assert "Source: The Bank." in page.one("footer").text()
    # The tone is there because the site was built with a word list.
    assert page.one("section", "tone").one("h2").text() == "Tone"


def test_a_pair_leads_back_up_and_to_the_pairs_on_either_side(built):
    pages = built()
    first, last = pages["fed/2026-03-18.html"], pages["fed/2026-05-06.html"]
    trail = [("cbdiff", "../index.html"), ("Policy statements", "index.html")]
    assert links(first.one("nav")) == [*trail, ("Later: 6 May 2026", "2026-05-06.html")]
    assert links(last.one("nav")) == [*trail, ("Earlier: 18 March 2026", "2026-03-18.html")]
    assert [link.attrs.get("rel") for link in first.one("p", "turn").all("a")] == ["next"]
    assert [link.attrs.get("rel") for link in last.one("p", "turn").all("a")] == ["prev"]


def test_the_timeline_of_a_publisher_leads_to_each_pair(built):
    page = built()["fed/index.html"]
    assert page.one("h1").text() == "Timeline of Policy statements, 28 January to 6 May 2026"
    lines = page.one("table", "timeline").all("tr", "step")
    assert [(line.one("th").text(), line.one("th").one("a").attrs["href"]) for line in lines] == [
        ("6 May 2026", "2026-05-06.html"),
        ("18 Mar 2026", "2026-03-18.html"),
    ]
    assert links(page.one("nav")) == [("cbdiff", "../index.html")]


def test_the_front_page_shows_the_latest_comparison_of_each_publisher(built):
    page = built(bank("fed"), bank("ecb", texts=(JANUARY, MARCH)))["index.html"]
    fed, ecb = page.all("section", "series")
    assert fed.one("h2").text() == "A central bank"
    assert fed.one("p", "pair").text() == "The policy statement of 6 May 2026, set against the one of 18 March 2026."
    assert fed.one("p", "counts").text() == "1 unchanged, 0 modified, 2 added, 2 removed. 50.0% of the words are new."
    # The first three sentences that are not the same in both; the fourth is on the page of the pair.
    assert [row.classes[1] for row in fed.one("ol", "comparison").all("li", "row")] == ["removed", "removed", "added"]
    assert ("The whole comparison, with 1 more sentence that changed", "fed/2026-05-06.html") in links(fed)
    assert ("All 2 comparisons", "fed/index.html") in links(fed)
    # Before the latest comparison, the earlier one as a line that leads to its page.
    assert fed.one("h3").text() == "Before it"
    (line,) = fed.one("table", "timeline").all("tr", "step")
    assert line.one("th").one("a").attrs["href"] == "fed/2026-03-18.html"
    # A publisher with a single comparison has nothing before it.
    assert ecb.all("h3") == [] and ecb.all("table") == []
    assert ("The timeline", "ecb/index.html") in links(ecb)


def test_the_front_page_names_the_sentences_left_out(built):
    # Two sentences went and four came: three are shown.
    page = built(bank(texts=(JANUARY, MARCH, LONGER)))["index.html"]
    assert ("The whole comparison, with 3 more sentences that changed", "fed/2026-05-06.html") in links(page)
    assert len(page.one("ol", "comparison").all("li", "row")) == 3
    # When all of them fit, the link says no more than where it leads.
    short = built(bank(texts=(JANUARY, MARCH)))["index.html"]
    assert ("The whole comparison", "fed/2026-03-18.html") in links(short)


def test_the_front_page_has_the_tone_of_both_statements_with_a_word_list(built):
    with_tone = built(bank(texts=(JANUARY, MARCH, LONGER)), lexicon=load_lexicon())["index.html"]
    # Two hawkish phrases before; now one, beside eased inflation and slower job gains.
    assert with_tone.one("p", "tone-line").text() == "Tone, counted from a word list: +1.00 before, \u22120.33 now."
    assert built()["index.html"].all("p", "tone-line") == []


def test_sentences_of_the_front_page_cannot_be_linked_to_and_its_map_leads_to_the_pair(built):
    page = built()["index.html"]
    assert all("id" not in row.attrs for row in page.all("li", "row"))
    columns = page.one("div", "map").all("a", "col")
    assert [column.attrs["href"] for column in columns][:2] == ["fed/2026-05-06.html#s1", "fed/2026-05-06.html#s2"]


def test_the_same_statements_give_the_same_files(tmp_path):
    first = build_site(tmp_path / "one", [bank()], lexicon=load_lexicon())
    second = build_site(tmp_path / "two", [bank()], lexicon=load_lexicon())
    assert [path.read_bytes() for path in first] == [path.read_bytes() for path in second]
    assert all(b"\r" not in path.read_bytes() for path in first)


def test_building_again_replaces_the_pages_and_leaves_other_files_alone(tmp_path):
    site = tmp_path / "site"
    build_site(site, [bank()])
    (site / "CNAME").write_text("example.org\n", encoding="utf-8")
    (site / "index.html").write_text("stale", encoding="utf-8")
    build_site(site, [bank()])
    assert (site / "index.html").read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
    assert (site / "CNAME").read_text(encoding="utf-8") == "example.org\n"


def test_a_publisher_needs_two_statements(tmp_path):
    with pytest.raises(ValueError, match="needs two Policy statements to compare, and has 1"):
        build_site(tmp_path / "site", [bank(texts=(JANUARY,))])
    assert not (tmp_path / "site").exists()


# --- the front page on its own ---------------------------------------------------


def front(read_page, count, **options):
    """A front page for one publisher with ``count`` comparisons, named by their number."""
    texts = [JANUARY, MARCH, MAY, LONGER, JANUARY]
    steps = [
        Step(Side(f"day {n}"), Side(f"day {n + 1}"), diff_statements(texts[n - 1], texts[n]), href=f"{n + 1}.html")
        for n in range(1, count + 1)
    ]
    series = Series("A central bank", "policy statement", steps, timeline="all.html")
    return read_page(render_index_html([series], title="Front", heading="Latest", intro="What changed.", **options))


def test_before_the_latest_comparison_come_the_most_recent_ones_the_latest_first(read_page):
    page = front(read_page, 4, recent=2)
    assert page.one("p", "pair").text() == "The policy statement of day 5, set against the one of day 4."
    assert [line.one("th").text() for line in page.one("table", "timeline").all("tr", "step")] == ["day 4", "day 3"]
    assert ("All 4 comparisons", "all.html") in links(page)


def test_the_front_page_can_show_more_or_fewer_sentences(read_page):
    # The latest statement added two sentences to the one before it.
    assert len(front(read_page, 3, changed=1).one("ol", "comparison").all("li", "row")) == 1
    assert len(front(read_page, 3, changed=10).one("ol", "comparison").all("li", "row")) == 2


def test_the_front_page_opens_with_its_heading_and_says_what_wrote_it(read_page):
    page = front(read_page, 1)
    assert page.one("title").text() == "Front"
    assert page.one("h1").text() == "Latest"
    assert page.one("p", "lede").text() == "What changed."
    assert page.one("p", "about").one("a").attrs["href"] == "https://github.com/aalemoro/central-bank-diff"
    assert "Not investment advice." in page.one("footer").text()


def test_a_publisher_without_a_comparison_is_named_without_one(read_page):
    series = Series("A central bank", "policy statement", [])
    page = read_page(render_index_html([series], title="Front", heading="Latest", intro="What changed."))
    assert page.one("p", "pair").text() == "No two policy statements to compare yet."
