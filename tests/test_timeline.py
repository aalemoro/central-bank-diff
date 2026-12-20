import pytest

from cbdiff import Turnover, cosine_similarity, diff_statements, measure_turnover
from cbdiff.timeline import mean_turnover

HOLD = "Inflation remains elevated. The Committee decided to maintain the target range. Risks are balanced."
RAISE = "Inflation remains elevated. The Committee decided to raise the target range. Risks are balanced."


def measured(before: str, after: str, **options) -> Turnover:
    return measure_turnover(diff_statements(before, after, **options))


# --- sentences and words -----------------------------------------------------


def test_identical_statements_keep_every_sentence_and_every_word():
    turnover = measured(HOLD, HOLD)
    assert (turnover.unchanged, turnover.modified, turnover.added, turnover.removed) == (3, 0, 0, 0)
    assert (turnover.words_kept, turnover.words_added, turnover.words_removed) == (14, 0, 0)


def test_modified_sentence_gives_only_its_changed_words():
    turnover = measured(HOLD, RAISE)
    assert (turnover.unchanged, turnover.modified, turnover.added, turnover.removed) == (2, 1, 0, 0)
    # "maintain" went and "raise" came; the other thirteen words stayed.
    assert (turnover.words_kept, turnover.words_added, turnover.words_removed) == (13, 1, 1)


def test_added_sentence_gives_all_its_words_as_new():
    turnover = measured("Inflation remains elevated.", "Inflation remains elevated. Job gains have slowed.")
    assert (turnover.unchanged, turnover.added) == (1, 1)
    assert (turnover.words_kept, turnover.words_added, turnover.words_removed) == (3, 4, 0)


def test_removed_sentence_gives_all_its_words_as_gone():
    turnover = measured("Inflation remains elevated. Job gains have slowed.", "Inflation remains elevated.")
    assert (turnover.unchanged, turnover.removed) == (1, 1)
    assert (turnover.words_kept, turnover.words_added, turnover.words_removed) == (3, 0, 4)


def test_words_of_each_statement_are_the_kept_ones_plus_its_own():
    before = "Economic activity expanded at a solid pace. Job gains have slowed. Inflation remains elevated."
    after = "Economic activity expanded at a moderate pace. Inflation has eased. The Committee is attentive."
    turnover = measured(before, after)
    assert turnover.words_before == len(before.split())
    assert turnover.words_after == len(after.split())


def test_new_is_the_share_of_the_later_statement_that_the_earlier_one_did_not_have():
    turnover = measured("Inflation remains elevated.", "Inflation remains elevated. Job gains have slowed.")
    assert turnover.new == pytest.approx(4 / 7)


def test_nothing_is_new_in_a_statement_that_did_not_change():
    assert measured(HOLD, HOLD).new == 0.0


def test_new_is_undefined_for_an_empty_later_statement():
    assert measured("Inflation remains elevated.", "").new is None


def test_a_sentence_that_moves_counts_as_gone_and_new():
    # The comparison keeps the order of both statements, so a move is a removal and an addition.
    before = "Inflation remains elevated. Job gains have slowed. Risks are balanced."
    after = "Job gains have slowed. Risks are balanced. Inflation remains elevated."
    turnover = measured(before, after)
    assert (turnover.unchanged, turnover.added, turnover.removed) == (2, 1, 1)
    assert turnover.new == pytest.approx(3 / 10)
    # The same words in another order: the cosine does not see the move.
    assert turnover.cosine == 1.0


# --- cosine similarity -------------------------------------------------------


def test_cosine_of_a_text_with_itself_is_one():
    assert cosine_similarity(HOLD, HOLD) == 1.0


def test_cosine_ignores_word_order():
    assert cosine_similarity("inflation remains elevated", "elevated inflation remains") == 1.0


def test_cosine_ignores_case_and_the_punctuation_around_words():
    assert cosine_similarity("Inflation, remains “elevated”.", "inflation remains ELEVATED") == 1.0


def test_cosine_keeps_the_punctuation_inside_a_word():
    # A range such as 3-3/4 is one word, and not the same word as 3-1/2.
    assert cosine_similarity("3-3/4 percent", "3-1/2 percent") == pytest.approx(0.5)


def test_cosine_counts_how_often_each_word_occurs():
    # Counts (2, 1) and (1, 2): 4 / (sqrt(5) * sqrt(5)).
    assert cosine_similarity("rates rates inflation", "rates inflation inflation") == pytest.approx(0.8)


def test_cosine_of_texts_without_a_common_word_is_zero():
    assert cosine_similarity("inflation remains elevated", "job gains slowed") == 0.0


def test_cosine_with_an_empty_text_is_zero():
    assert cosine_similarity("inflation remains elevated", "") == 0.0
    assert cosine_similarity("", " – ") == 0.0


def test_turnover_carries_the_cosine_of_the_two_statements():
    assert measured(HOLD, RAISE).cosine == pytest.approx(cosine_similarity(HOLD, RAISE))
    # Twelve of the thirteen distinct words are shared, and "the" occurs twice on both sides.
    assert measured(HOLD, RAISE).cosine == pytest.approx(15 / 16)


# --- several comparisons -----------------------------------------------------


def test_the_mean_of_several_comparisons():
    same, raised = measured(HOLD, HOLD), measured(HOLD, RAISE)
    share, cosine = mean_turnover([same, raised])
    assert share == pytest.approx((0 + 1 / 14) / 2)
    assert cosine == pytest.approx((1 + 15 / 16) / 2)


def test_the_mean_share_leaves_out_a_statement_without_words():
    emptied = measure_turnover(diff_statements(HOLD, ""))
    assert emptied.new is None
    share, cosine = mean_turnover([emptied, measured(HOLD, RAISE)])
    assert share == pytest.approx(1 / 14)
    assert cosine == pytest.approx((0 + 15 / 16) / 2)
    assert mean_turnover([emptied]) == (None, 0.0)


def test_there_is_no_mean_of_no_comparisons():
    assert mean_turnover([]) == (None, None)
