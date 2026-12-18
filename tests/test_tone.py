"""The tone measure: which phrases count, and how they add up."""

import pytest

from cbdiff import diff_statements
from cbdiff.tone import Lexicon, Topic, compare_tone, score_tone, tone_table

INFLATION = Topic(
    "inflation",
    terms=("inflation", "core inflation", "energy prices"),
    hawkish=("elevated", "higher", "rise", "picked up", "drive up"),
    dovish=("eased", "lower", "weigh on"),
    forward=("drive up", "weigh on"),
)
ACTIVITY = Topic(
    "activity",
    terms=("growth", "economic activity"),
    hawkish=("strong", "solid"),
    dovish=("lower", "weak", "weigh on"),
    forward=("weigh on",),
)
WORDS = Lexicon(topics=(INFLATION, ACTIVITY), neutral=("productivity growth",))


def hits(text, lexicon=WORDS):
    return [(hit.direction, hit.topic, hit.term, hit.modifier) for hit in score_tone(text, lexicon).hits]


# --- what counts --------------------------------------------------------------


def test_a_term_followed_by_a_hawkish_modifier_counts_as_hawkish():
    assert hits("Inflation remains elevated.") == [("hawkish", "inflation", "inflation", "elevated")]


def test_a_term_followed_by_a_dovish_modifier_counts_as_dovish():
    assert hits("Inflation has eased over the past year.") == [("dovish", "inflation", "inflation", "eased")]


def test_the_modifier_may_come_before_the_term():
    assert hits("Higher inflation is expected.") == [("hawkish", "inflation", "inflation", "higher")]


def test_a_term_without_a_modifier_does_not_count():
    assert hits("The Committee seeks inflation at the rate of 2 percent over the longer run.") == []


def test_a_modifier_without_a_term_does_not_count():
    assert hits("Uncertainty remains elevated.") == []


def test_a_modifier_counts_only_for_the_topics_that_list_it():
    # "elevated" is on the inflation list, not on the activity list.
    assert hits("Growth remains elevated.") == []


def test_terms_and_modifiers_of_several_words_are_matched_whole():
    assert hits("Energy prices picked up.") == [("hawkish", "inflation", "energy prices", "picked up")]


def test_capitals_and_line_breaks_do_not_matter():
    assert hits("INFLATION\nremains   Elevated.") == [("hawkish", "inflation", "inflation", "elevated")]


def test_a_possessive_ending_is_not_part_of_the_word():
    assert hits("Inflation’s rise was expected.") == [("hawkish", "inflation", "inflation", "rise")]


def test_a_non_breaking_hyphen_joins_a_word_like_a_plain_one():
    # The Federal Reserve writes "longer\u2011term" with U+2011.
    hyphenated = Lexicon(topics=(INFLATION,), neutral=("longer-term inflation",))
    assert hits("Longer\u2011term inflation picked up.", hyphenated) == []
    assert hits("Longer-term inflation picked up.", hyphenated) == []


def test_only_whole_words_match():
    # "strongly" is not "strong", and "disinflation" is not "inflation".
    assert hits("The Committee is strongly committed to growth.") == []
    assert hits("Disinflation picked up.") == []


# --- the window ---------------------------------------------------------------


def test_up_to_seven_words_may_stand_between_term_and_modifier():
    assert len(hits("Inflation one two three four five six seven elevated.")) == 1
    assert hits("Inflation one two three four five six seven eight elevated.") == []


def test_the_window_belongs_to_the_word_list():
    narrow = Lexicon(topics=(INFLATION,), window=1)
    assert len(hits("Inflation remains elevated.", narrow)) == 1
    assert hits("Inflation still remains elevated.", narrow) == []


def test_term_and_modifier_must_share_a_sentence():
    assert hits("The Committee discussed inflation. Elevated uncertainty was noted.") == []


# --- clauses -------------------------------------------------------------------


def test_a_comma_between_term_and_modifier_stops_the_pairing():
    # "eased" is one word before the second term, in the clause that precedes.
    assert hits("Energy prices eased, though inflation was discussed.") == [
        ("dovish", "inflation", "energy prices", "eased")
    ]
    assert hits("Energy prices eased, though inflation remains elevated.") == [
        ("dovish", "inflation", "energy prices", "eased"),
        ("hawkish", "inflation", "inflation", "elevated"),
    ]


@pytest.mark.parametrize(
    "sentence",
    [
        "Inflation was discussed, and elevated uncertainty was noted.",
        "Inflation was discussed; elevated uncertainty was noted.",
        "Inflation was discussed: elevated uncertainty was noted.",
        "Inflation was discussed \u2013 elevated uncertainty was noted.",
        "Inflation was discussed \u2014 elevated uncertainty was noted.",
        "Inflation was discussed (elevated uncertainty was noted).",
    ],
)
def test_the_marks_that_end_a_clause(sentence):
    assert hits(sentence) == []


def test_a_hyphen_or_a_point_inside_a_word_ends_nothing():
    assert len(hits("Inflation in the near-term remains elevated.")) == 1
    assert len(hits("Inflation of 2.5 percent remains elevated.")) == 1


def test_a_verb_that_acts_on_what_follows_does_not_reach_back():
    # Inflation is not what is weighed on here.
    assert hits("Inflation and tariffs weigh on growth.") == [("dovish", "activity", "growth", "weigh on")]


def test_such_a_verb_runs_down_a_list_across_its_commas():
    assert hits("Tighter credit conditions will weigh on growth, hiring, and inflation.") == [
        ("dovish", "activity", "growth", "weigh on"),
        ("dovish", "inflation", "inflation", "weigh on"),
    ]


# --- one count per mention ----------------------------------------------------


def test_each_mention_of_a_term_counts_once_with_its_nearest_modifier():
    assert hits("Inflation eased but remains elevated.") == [("dovish", "inflation", "inflation", "eased")]
    assert hits("Economic activity is expanding at a strong, solid pace.") == [
        ("hawkish", "activity", "economic activity", "strong")
    ]


def test_on_a_tie_the_modifier_before_the_term_wins():
    # Both are two words away from "energy prices"; the one after it describes the euro.
    assert hits("Lower assumptions for energy prices and a higher euro.") == [
        ("dovish", "inflation", "energy prices", "lower")
    ]


def test_two_mentions_count_twice():
    assert hits("Inflation eased, though core inflation remains elevated.") == [
        ("dovish", "inflation", "inflation", "eased"),
        ("hawkish", "inflation", "core inflation", "elevated"),
    ]


def test_a_term_inside_a_longer_term_is_one_mention():
    assert hits("Core inflation picked up.") == [("hawkish", "inflation", "core inflation", "picked up")]


def test_a_neutral_phrase_hides_the_term_inside_it():
    assert hits("Productivity growth is strong.") == []
    assert hits("Growth is strong.") == [("hawkish", "activity", "growth", "strong")]


def test_the_words_of_a_term_are_not_its_modifier():
    jobs = Lexicon(topics=(Topic("jobs", terms=("job gains",), hawkish=("gains",)),))
    assert hits("Job gains continued.", jobs) == []
    assert hits("Job gains showed further gains.", jobs) == [("hawkish", "jobs", "job gains", "gains")]


def test_one_modifier_can_serve_two_terms():
    assert hits("Tighter financing conditions weigh on inflation and growth.") == [
        ("dovish", "inflation", "inflation", "weigh on"),
        ("dovish", "activity", "growth", "weigh on"),
    ]


def test_each_topic_reads_a_shared_word_its_own_way():
    reversed_for_jobs = Lexicon(
        topics=(INFLATION, Topic("unemployment", terms=("unemployment",), hawkish=("lower",), dovish=("higher",)))
    )
    assert hits("Higher inflation and higher unemployment.", reversed_for_jobs) == [
        ("hawkish", "inflation", "inflation", "higher"),
        ("dovish", "unemployment", "unemployment", "higher"),
    ]


# --- what a hit and a tone hold ------------------------------------------------


def test_a_hit_keeps_the_sentence_it_was_found_in():
    tone = score_tone("Growth is weak. Inflation remains elevated.", WORDS)
    assert [hit.sentence for hit in tone.hits] == ["Growth is weak.", "Inflation remains elevated."]


def test_a_hit_reads_as_a_phrase_in_the_order_of_the_text():
    tone = score_tone("Higher inflation is expected. Inflation remains elevated. Energy prices picked up.", WORDS)
    assert [hit.phrase for hit in tone.hits] == [
        "higher inflation",
        "inflation ... elevated",
        "energy prices picked up",
    ]


def test_net_tone_is_the_balance_of_the_hits_over_their_number():
    tone = score_tone("Inflation remains elevated. Growth is weak. Energy prices picked up.", WORDS)
    assert (tone.hawkish, tone.dovish) == (2, 1)
    assert tone.net == pytest.approx(1 / 3)


def test_net_tone_runs_from_minus_one_to_plus_one():
    assert score_tone("Inflation remains elevated.", WORDS).net == 1.0
    assert score_tone("Growth is weak.", WORDS).net == -1.0


def test_net_tone_is_undefined_without_hits():
    tone = score_tone("The Committee met today.", WORDS)
    assert tone.hits == ()
    assert (tone.hawkish, tone.dovish) == (0, 0)
    assert tone.net is None


# --- the figures as printed ------------------------------------------------------


def test_the_table_has_a_row_for_each_statement_and_one_for_the_change():
    before = score_tone("Inflation remains elevated. Growth is weak. Energy prices picked up.", WORDS)
    after = score_tone("Inflation has eased. Growth is weak.", WORDS)
    assert tone_table(("September", "October"), before, after) == [
        ("September", "2", "1", "+0.33"),
        ("October", "0", "2", "-1.00"),
        ("change", "-2", "+1", "-1.33"),
    ]


def test_the_change_in_net_is_the_difference_of_the_figures_as_printed():
    # 1/3 and 2/3 print as +0.33 and +0.67, so the change is +0.34, though the exact difference rounds to +0.33.
    third = score_tone("Inflation remains elevated. Growth is weak. Energy prices picked up.", WORDS)
    two_thirds = score_tone(
        "Inflation remains elevated. Energy prices picked up. Higher inflation is expected. "
        "Growth is strong. Economic activity is solid. Growth is weak.",
        WORDS,
    )
    assert (two_thirds.hawkish, two_thirds.dovish) == (5, 1)
    assert [row[3] for row in tone_table(("a", "b"), third, two_thirds)] == ["+0.33", "+0.67", "+0.34"]


def test_a_statement_without_phrases_leaves_the_table_without_net_figures():
    nothing = score_tone("The Committee met today.", WORDS)
    hawkish = score_tone("Inflation remains elevated.", WORDS)
    assert tone_table(("a", "b"), nothing, hawkish) == [
        ("a", "0", "0", "n/a"),
        ("b", "1", "0", "+1.00"),
        ("change", "+1", "0", "n/a"),
    ]


# --- two statements --------------------------------------------------------------


def compared(before, after):
    earlier, later, phrases = compare_tone(diff_statements(before, after), WORDS)
    return earlier, later, [(phrase.kind, phrase.hit.phrase) for phrase in phrases]


def test_phrases_of_two_statements_are_marked_like_their_sentences():
    earlier, later, phrases = compared(
        "Inflation remains elevated. Growth is weak. Energy prices picked up.",
        "Inflation remains elevated. Growth is strong. Core inflation eased.",
    )
    assert phrases == [
        ("unchanged", "inflation ... elevated"),
        ("removed", "growth ... weak"),
        ("added", "growth ... strong"),
        ("removed", "energy prices picked up"),
        ("added", "core inflation eased"),
    ]
    assert (earlier.hawkish, earlier.dovish) == (2, 1)
    assert (later.hawkish, later.dovish) == (2, 1)


def test_a_phrase_kept_by_a_reworded_sentence_is_unchanged():
    earlier, later, phrases = compare_tone(
        diff_statements(
            "Inflation remains elevated, the Board said today.",
            "Inflation remains elevated, the Board noted today.",
        ),
        WORDS,
    )
    assert [(phrase.kind, phrase.hit.phrase) for phrase in phrases] == [("unchanged", "inflation ... elevated")]
    # Each tone keeps the sentence as its own statement has it; the list shows the later wording.
    assert earlier.hits[0].sentence == "Inflation remains elevated, the Board said today."
    assert later.hits[0].sentence == "Inflation remains elevated, the Board noted today."
    assert phrases[0].hit.sentence == "Inflation remains elevated, the Board noted today."


def test_a_reworded_sentence_lists_what_it_kept_then_what_went_then_what_came():
    _, _, phrases = compared(
        "Growth is strong, inflation remains elevated and energy prices picked up over the year.",
        "Growth is strong, inflation has eased and energy prices picked up over the year.",
    )
    assert phrases == [
        ("unchanged", "growth ... strong"),
        ("removed", "inflation ... elevated"),
        ("unchanged", "energy prices picked up"),
        ("added", "inflation ... eased"),
    ]


def test_the_tones_are_those_of_the_two_statements_scored_alone():
    before = "Inflation remains elevated. Growth is weak."
    after = "Inflation has eased. Growth is weak. Energy prices picked up."
    earlier, later, _ = compare_tone(diff_statements(before, after), WORDS)
    assert earlier == score_tone(before, WORDS)
    assert later == score_tone(after, WORDS)
