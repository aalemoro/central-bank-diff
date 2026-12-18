"""The HTML report: one page, nothing fetched, the same comparison as the command prints."""

from pathlib import Path

import pytest

from cbdiff import Side, __version__, diff_statements, load_lexicon, render_html, split_sentences

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

# One sentence reworded, one kept, one dropped and one new.
BEFORE = (
    "Economic activity is expanding at a solid pace. Inflation remains elevated. "
    "The Committee will act as appropriate."
)
AFTER = "Economic activity is expanding at a strong pace. Inflation remains elevated. Risks have risen."


def render(earlier=BEFORE, later=AFTER, /, **options):
    """The page of two texts; ``before`` and ``after`` in ``options`` say how they are named."""
    options.setdefault("title", "Two statements")
    options.setdefault("before", Side("earlier.txt"))
    options.setdefault("after", Side("later.txt"))
    return render_html(diff_statements(earlier, later), **options)


def render_examples(**options):
    before = (EXAMPLES / "before.txt").read_text(encoding="utf-8")
    after = (EXAMPLES / "after.txt").read_text(encoding="utf-8")
    return render(before, after, **options)


def rows(page):
    return page.one("ol", "comparison").all("li", "row")


def grow(node):
    """The share of the width that a piece of the map asks for."""
    return int(node.attrs["style"].removeprefix("flex-grow:"))


def lanes(column):
    """The two lanes of a column of the map, each as (what happened to the words, how many)."""
    return [[("".join(cell.classes), grow(cell)) for cell in lane.all("i")] for lane in column.all("span", "lane")]


# --- the document ----------------------------------------------------------------


def test_the_page_is_a_whole_document_headed_by_its_title(read_page):
    html = render(title="FOMC statements, 28 October to 9 December 2026")
    assert html.startswith('<!DOCTYPE html>\n<html lang="en">\n')
    assert html.endswith("</html>\n")
    page = read_page(html)
    metas ={meta.attrs.get("name", "charset"): meta.attrs for meta in page.all("meta")}
    assert metas["charset"] == {"charset": "utf-8"}
    assert metas["viewport"]["content"] == "width=device-width, initial-scale=1"
    assert metas["generator"]["content"] == f"cbdiff {__version__}"
    assert page.one("title").text() == "FOMC statements, 28 October to 9 December 2026"
    assert page.one("h1").text() == "FOMC statements, 28 October to 9 December 2026"


def test_the_page_asks_the_network_for_nothing(read_page):
    page = read_page(render_examples(lexicon=load_lexicon()))
    for tag in ("script", "link", "img", "iframe", "object", "embed", "video", "audio", "base", "form"):
        assert page.all(tag) == [], f"<{tag}> in the page"
    assert all("src" not in node.attrs and "srcset" not in node.attrs for node in page.walk())
    style = page.one("style").text()
    assert "url(" not in style and "@import" not in style and "http" not in style


def test_the_same_comparison_gives_the_same_page():
    assert render_examples(lexicon=load_lexicon()) == render_examples(lexicon=load_lexicon())


def test_text_from_outside_cannot_bring_markup_into_the_page(read_page):
    sentence = 'Rates <script>alert("x")</script> & "bonds" rose.'
    html = render(
        sentence,
        sentence + " So did <b>yields</b>.",
        title="<i>Title</i> & more",
        before=Side("<u>a.txt</u>", 'https://example.org/?a=1&b="2"'),
        after=Side("b.txt", "dir/<em>b</em>.txt"),
    )
    for tag in ("<script", "<b>", "<i>", "<u>", "<em>"):
        assert tag not in html
    page = read_page(html)
    assert page.one("h1").text() == "<i>Title</i> & more"
    assert [row.one("p", "sentence").text() for row in rows(page)] == [sentence, "So did <b>yields</b>."]
    assert 'https://example.org/?a=1&b="2"' in [link.attrs["href"] for link in page.all("a")]
    assert "dir/<em>b</em>.txt" in page.one("footer").text()


# --- the comparison --------------------------------------------------------------


def test_every_sentence_has_a_row_named_after_what_happened_to_it(read_page):
    page = read_page(render())
    assert [(row.attrs["id"], row.classes) for row in rows(page)] == [
        ("s1", ["row", "modified"]),
        ("s2", ["row", "unchanged"]),
        ("s3", ["row", "removed"]),
        ("s4", ["row", "added"]),
    ]
    # An unchanged sentence carries no label; the others say in words what the marks show.
    assert [[label.text() for label in row.all("span", "kind")] for row in rows(page)] == [
        ["modified"],
        [],
        ["removed"],
        ["added"],
    ]


def test_a_modified_sentence_marks_the_words_that_went_and_the_words_that_came(read_page):
    sentence = rows(read_page(render()))[0].one("p", "sentence")
    assert [(mark.tag, mark.text()) for mark in sentence.all()] == [("del", "solid"), ("ins", "strong")]
    assert sentence.text() == "Economic activity is expanding at a solid strong pace."


def test_a_removed_sentence_is_marked_as_a_whole_and_so_is_an_added_one(read_page):
    removed, added = rows(read_page(render()))[2:]
    assert [(mark.tag, mark.text()) for mark in removed.one("p", "sentence").all()] == [
        ("del", "The Committee will act as appropriate.")
    ]
    assert [(mark.tag, mark.text()) for mark in added.one("p", "sentence").all()] == [("ins", "Risks have risen.")]


def test_an_unchanged_sentence_is_written_once_without_marks(read_page):
    sentence = rows(read_page(render()))[1].one("p", "sentence")
    assert sentence.text() == "Inflation remains elevated."
    assert sentence.all() == []


def test_reading_the_page_without_its_insertions_gives_back_the_earlier_statement(read_page):
    page = read_page(render_examples())
    earlier = [row.one("p", "sentence").text(without=("ins",)) for row in rows(page)]
    assert [sentence for sentence in earlier if sentence] == split_sentences(
        (EXAMPLES / "before.txt").read_text(encoding="utf-8")
    )


def test_reading_the_page_without_its_deletions_gives_back_the_later_statement(read_page):
    page = read_page(render_examples())
    later = [row.one("p", "sentence").text(without=("del",)) for row in rows(page)]
    assert [sentence for sentence in later if sentence] == split_sentences(
        (EXAMPLES / "after.txt").read_text(encoding="utf-8")
    )


def test_the_counts_are_worded_as_the_command_prints_them(read_page):
    assert read_page(render()).one("p", "counts").text() == "1 unchanged, 1 modified, 1 added, 1 removed"
    assert read_page(render_examples()).one("p", "counts").text() == "3 unchanged, 4 modified, 1 added, 1 removed"


def test_two_statements_without_sentences_still_make_a_page(read_page):
    page = read_page(render("", ""))
    assert rows(page) == []
    assert page.one("p", "counts").text() == "0 unchanged, 0 modified, 0 added, 0 removed"


# --- the map ---------------------------------------------------------------------


def test_the_map_has_a_column_per_sentence_as_wide_as_its_words(read_page):
    columns = read_page(render()).one("div", "ribbon").all("a")
    assert [column.attrs["href"] for column in columns] == ["#s1", "#s2", "#s3", "#s4"]
    assert [grow(column) for column in columns] == [8, 3, 6, 3]


def test_the_map_draws_each_statement_in_a_lane_of_its_own_word_by_word(read_page):
    modified, unchanged, removed, added = read_page(render()).one("div", "ribbon").all("a")
    assert lanes(modified) == [
        [("kept", 6), ("gone", 1), ("kept", 1)],
        [("kept", 6), ("came", 1), ("kept", 1)],
    ]
    assert lanes(unchanged) == [[("kept", 3)], [("kept", 3)]]
    # The statement that lacks the sentence gets a gap of the same width.
    assert lanes(removed) == [[("gone", 6)], [("", 6)]]
    assert lanes(added) == [[("", 3)], [("came", 3)]]


def test_inside_a_modified_sentence_the_words_that_both_versions_share_stand_one_above_the_other(read_page):
    page = read_page(
        render(
            "Inflation has eased over the past year.",
            "Inflation has eased markedly over the past year and is low.",
        )
    )
    (column,) = page.one("div", "ribbon").all("a")
    # A word that only came faces a gap; where words were replaced, the shorter side ends in a gap.
    assert lanes(column) == [
        [("kept", 3), ("", 1), ("kept", 3), ("gone", 1), ("", 3)],
        [("kept", 3), ("came", 1), ("kept", 3), ("came", 4)],
    ]
    assert grow(column) == 11


def test_the_map_is_kept_from_screen_readers_and_from_the_tab_order(read_page):
    ribbon = read_page(render()).one("div", "ribbon")
    assert ribbon.attrs["aria-hidden"] == "true"
    assert {column.attrs["tabindex"] for column in ribbon.all("a")} == {"-1"}


# --- where the texts come from -----------------------------------------------------


def test_a_downloaded_statement_is_linked_to_its_page_and_credited(read_page):
    page = read_page(
        render(
            before=Side("28 October 2026", "https://www.federalreserve.gov/a.htm"),
            after=Side("9 December 2026", "https://www.federalreserve.gov/b.htm"),
            credit="Board of Governors of the Federal Reserve System",
        )
    )
    labels = {link.text(): link.attrs["href"] for link in page.one("div", "map").all("a") if "col" not in link.classes}
    assert labels == {
        "28 October 2026": "https://www.federalreserve.gov/a.htm",
        "9 December 2026": "https://www.federalreserve.gov/b.htm",
    }
    sources = page.one("dl", "sources")
    assert [(term.text(), entry.text()) for term, entry in zip(sources.all("dt"), sources.all("dd"))] == [
        ("Earlier", "28 October 2026, https://www.federalreserve.gov/a.htm"),
        ("Later", "9 December 2026, https://www.federalreserve.gov/b.htm"),
    ]
    assert "Source: Board of Governors of the Federal Reserve System." in page.one("footer").text()


def test_a_file_is_named_and_not_linked(read_page):
    page = read_page(render(before=Side("before.txt", "examples/before.txt"), after=Side("after.txt", "examples/after.txt")))
    sources = page.one("dl", "sources")
    assert [entry.text() for entry in sources.all("dd")] == ["examples/before.txt", "examples/after.txt"]
    assert sources.all("a") == []
    assert [link for link in page.one("div", "map").all("a") if "col" not in link.classes] == []
    assert "Source:" not in page.one("footer").text()


@pytest.mark.parametrize("address", ["javascript:alert(1)", "data:text/html,x", "file:///etc/passwd", "//example.org/x"])
def test_only_a_web_address_becomes_a_link(read_page, address):
    page = read_page(render(before=Side("a", address)))
    assert address in page.one("dl", "sources").text()
    assert all(link.attrs["href"] != address for link in page.all("a"))


def test_every_link_leads_to_a_sentence_to_a_statement_or_to_the_project(read_page):
    page = read_page(
        render(before=Side("a", "https://example.org/a"), after=Side("b", "https://example.org/b"))
    )
    elsewhere = {link.attrs["href"] for link in page.all("a") if not link.attrs["href"].startswith("#")}
    assert elsewhere == {
        "https://example.org/a",
        "https://example.org/b",
        "https://github.com/aalemoro/central-bank-diff",
    }
    anchors = {link.attrs["href"] for link in page.all("a") if link.attrs["href"].startswith("#")}
    assert anchors == {f"#{row.attrs['id']}" for row in rows(page)}


# --- the notes -------------------------------------------------------------------


def test_the_notes_give_the_threshold_that_was_used(read_page):
    assert "at least 0.6" in read_page(render()).one("footer").text()
    assert "at least 0.75" in read_page(render(threshold=0.75)).one("footer").text()


def test_the_page_says_what_it_is_for_and_what_made_it(read_page):
    footer = read_page(render()).one("footer").text()
    assert "For research and education. Not investment advice." in footer
    assert f"cbdiff {__version__}" in footer


# --- tone ------------------------------------------------------------------------


def test_without_a_word_list_the_page_says_nothing_of_tone(read_page):
    page = read_page(render_examples())
    assert page.all("table") == []
    assert page.all("ul", "phrases") == []
    text = page.one("body").text().lower()
    assert "hawkish" not in text and "tone" not in text


def test_the_tone_table_has_the_figures_that_the_command_prints(read_page):
    page = read_page(
        render_examples(before=Side("before.txt"), after=Side("after.txt"), lexicon=load_lexicon())
    )
    table = page.one("section", "tone").one("table")
    assert [cell.text() for cell in table.one("thead").one("tr").all()] == ["", "hawkish", "dovish", "net"]
    # The page writes a true minus sign where the command prints a hyphen.
    assert [[cell.text() for cell in row.all()] for row in table.one("tbody").all("tr")] == [
        ["before.txt", "0", "3", "−1.00"],
        ["after.txt", "0", "5", "−1.00"],
        ["change", "0", "+2", "0.00"],
    ]


def test_each_phrase_stands_with_the_sentence_it_was_counted_in(read_page):
    page = read_page(render_examples(lexicon=load_lexicon()))
    found = {
        row.attrs["id"]: [
            (
                " ".join(phrase.classes),
                phrase.one("span", "direction").text(),
                phrase.one("span", "topic").text(),
                phrase.one("span", "phrase").text(),
            )
            for phrase in row.all("li")
        ]
        for row in rows(page)
        if row.all("ul", "phrases")
    }
    assert found == {
        "s2": [
            ("unchanged", "dovish", "labour market", "hiring … slowed"),
            ("removed", "dovish", "unemployment", "unemployment rate … edged up"),
            ("added", "dovish", "unemployment", "unemployment rate … risen"),
        ],
        "s3": [("unchanged", "dovish", "inflation", "inflation … eased")],
        "s5": [("added", "dovish", "activity risks", "risks to employment … increased")],
        "s6": [("added", "dovish", "policy rate", "lower … policy rate")],
    }


def test_a_statement_without_phrases_has_no_net_figure(read_page):
    page = read_page(render("The Board met today.", "The Board met again today.", lexicon=load_lexicon()))
    body = page.one("section", "tone").one("tbody")
    assert [[cell.text() for cell in row.all()] for row in body.all("tr")] == [
        ["earlier.txt", "0", "0", "n/a"],
        ["later.txt", "0", "0", "n/a"],
        ["change", "0", "0", "n/a"],
    ]


def test_the_notes_name_the_word_list_that_was_counted_with(read_page):
    built_in = read_page(render_examples(lexicon=load_lexicon())).one("footer").text()
    assert f"the word list that ships with cbdiff {__version__}" in built_in
    own = read_page(render_examples(lexicon=load_lexicon(), word_list="my-words.ini")).one("footer").text()
    assert "the word list in my-words.ini" in own
    assert "ships with" not in own
