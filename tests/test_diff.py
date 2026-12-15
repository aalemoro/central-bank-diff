import pytest

from cbdiff import Change, Span, diff_statements, diff_words, similarity

KEEP = "The Board seeks to keep inflation at 2 percent over the medium term."
RATE_OLD = "In light of these considerations, the Board decided to keep the policy rate at 4.50 percent."
RATE_NEW = (
    "In light of these considerations, the Board decided to lower the policy rate "
    "by 0.25 percentage point to 4.25 percent."
)
COMMIT = "The Board remains firmly committed to returning inflation to target."
DATA = "The Board will carefully assess incoming data before making further adjustments."


def kinds(changes):
    return [change.kind for change in changes]


def test_identical_statements_are_all_unchanged():
    text = f"{KEEP} {RATE_OLD}"
    changes = diff_statements(text, text)
    assert kinds(changes) == ["unchanged", "unchanged"]
    assert all(change.before == change.after and change.similarity == 1.0 for change in changes)


def test_empty_statements_give_no_changes():
    assert diff_statements("", "") == []


def test_everything_added_when_the_earlier_statement_is_empty():
    assert diff_statements("", KEEP) == [Change("added", None, KEEP, 0.0)]


def test_everything_removed_when_the_later_statement_is_empty():
    assert diff_statements(KEEP, "") == [Change("removed", KEEP, None, 0.0)]


def test_reworded_sentence_is_reported_as_modified():
    changes = diff_statements(f"{KEEP} {RATE_OLD}", f"{KEEP} {RATE_NEW}")
    assert kinds(changes) == ["unchanged", "modified"]
    modified = changes[1]
    assert (modified.before, modified.after) == (RATE_OLD, RATE_NEW)
    assert 0.6 <= modified.similarity < 1.0


def test_unrelated_replacement_is_a_removal_and_an_addition():
    changes = diff_statements(f"{KEEP} {COMMIT}", f"{KEEP} {DATA}")
    assert changes[1:] == [Change("removed", COMMIT, None, 0.0), Change("added", None, DATA, 0.0)]


def test_inserted_sentence_is_added_between_unchanged_ones():
    changes = diff_statements(f"{KEEP} {COMMIT}", f"{KEEP} {DATA} {COMMIT}")
    assert kinds(changes) == ["unchanged", "added", "unchanged"]
    assert changes[1].after == DATA


def test_dropped_sentence_is_removed():
    changes = diff_statements(f"{KEEP} {DATA} {COMMIT}", f"{KEEP} {COMMIT}")
    assert kinds(changes) == ["unchanged", "removed", "unchanged"]
    assert changes[1].before == DATA


def test_rewritten_passage_pairs_each_sentence_with_its_counterpart():
    before = f"{RATE_OLD} {COMMIT}"
    after = f"{DATA} {RATE_NEW}"
    changes = diff_statements(before, after)
    assert kinds(changes) == ["added", "modified", "removed"]
    assert (changes[1].before, changes[1].after) == (RATE_OLD, RATE_NEW)


def test_both_statements_can_be_read_back_in_order():
    before = f"{KEEP} {RATE_OLD} {COMMIT}"
    after = f"{DATA} {KEEP} {RATE_NEW}"
    changes = diff_statements(before, after)
    assert " ".join(change.before for change in changes if change.before is not None) == before
    assert " ".join(change.after for change in changes if change.after is not None) == after


def test_threshold_controls_what_counts_as_modified():
    strict = diff_statements(RATE_OLD, RATE_NEW, threshold=0.95)
    assert kinds(strict) == ["removed", "added"]
    loose = diff_statements(RATE_OLD, RATE_NEW, threshold=0.5)
    assert kinds(loose) == ["modified"]


@pytest.mark.parametrize("threshold", [0.0, -0.1, 1.01])
def test_threshold_outside_the_valid_range_is_rejected(threshold):
    with pytest.raises(ValueError):
        diff_statements(KEEP, KEEP, threshold=threshold)


def test_similarity_ignores_case_and_is_symmetric():
    assert similarity("The Board decided", "the board decided") == 1.0
    assert similarity(RATE_OLD, RATE_NEW) == similarity(RATE_NEW, RATE_OLD)
    assert similarity(KEEP, "") == 0.0


# --- words inside a modified sentence -----------------------------------------


def test_changed_word_is_a_removal_and_an_addition():
    assert diff_words(
        "Economic activity is expanding at a solid pace.",
        "Economic activity is expanding at a strong pace.",
    ) == [
        Span("unchanged", "Economic activity is expanding at a"),
        Span("removed", "solid"),
        Span("added", "strong"),
        Span("unchanged", "pace."),
    ]


def test_neighbouring_words_with_the_same_fate_form_one_span():
    assert diff_words(RATE_OLD, RATE_NEW) == [
        Span("unchanged", "In light of these considerations, the Board decided to"),
        Span("removed", "keep"),
        Span("added", "lower"),
        Span("unchanged", "the policy rate"),
        Span("removed", "at 4.50"),
        Span("added", "by 0.25 percentage point to 4.25"),
        Span("unchanged", "percent."),
    ]


def test_words_inserted_without_replacing_any_are_only_added():
    assert diff_words("The Board will act.", "The Board will act as appropriate.") == [
        Span("unchanged", "The Board will"),
        Span("removed", "act."),
        Span("added", "act as appropriate."),
    ]
    assert diff_words("Inflation remains elevated.", "Inflation remains somewhat elevated.") == [
        Span("unchanged", "Inflation remains"),
        Span("added", "somewhat"),
        Span("unchanged", "elevated."),
    ]


def test_dropped_words_are_only_removed():
    assert diff_words("Inflation remains somewhat elevated.", "Inflation remains elevated.") == [
        Span("unchanged", "Inflation remains"),
        Span("removed", "somewhat"),
        Span("unchanged", "elevated."),
    ]


def test_case_and_punctuation_are_part_of_a_word():
    # similarity() ignores case; the reader of a diff should still see it.
    assert diff_words("the board decided", "The Board decided") == [
        Span("removed", "the board"),
        Span("added", "The Board"),
        Span("unchanged", "decided"),
    ]
    assert diff_words("by a 12 – 0 vote:", "by a 12-0 vote:") == [
        Span("unchanged", "by a"),
        Span("removed", "12 – 0"),
        Span("added", "12-0"),
        Span("unchanged", "vote:"),
    ]


def test_spacing_is_not_a_change():
    assert diff_words("Inflation  remains\televated.", "Inflation remains elevated.") == [
        Span("unchanged", "Inflation remains elevated.")
    ]


def test_sentence_without_a_counterpart_is_one_span():
    assert diff_words("", KEEP) == [Span("added", KEEP)]
    assert diff_words(KEEP, "") == [Span("removed", KEEP)]
    assert diff_words("", "") == []


@pytest.mark.parametrize("before, after", [(RATE_OLD, RATE_NEW), (COMMIT, DATA), (KEEP, KEEP)])
def test_both_versions_can_be_read_back_from_the_spans(before, after):
    spans = diff_words(before, after)
    assert " ".join(span.text for span in spans if span.kind != "added") == before
    assert " ".join(span.text for span in spans if span.kind != "removed") == after
