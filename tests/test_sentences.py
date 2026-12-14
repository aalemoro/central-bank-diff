from cbdiff import split_sentences


def test_empty_and_blank_text_give_no_sentences():
    assert split_sentences("") == []
    assert split_sentences("  \n\t ") == []


def test_splits_on_sentence_punctuation():
    text = "Inflation has eased. Hiring has slowed! Will rates fall? The Board will decide."
    assert split_sentences(text) == [
        "Inflation has eased.",
        "Hiring has slowed!",
        "Will rates fall?",
        "The Board will decide.",
    ]


def test_line_wrapping_does_not_change_the_result():
    wrapped = "Inflation has eased over\nthe past year.\n\nHiring has\n  slowed."
    assert split_sentences(wrapped) == ["Inflation has eased over the past year.", "Hiring has slowed."]


def test_abbreviation_before_a_capital_does_not_split():
    text = "The Board will reduce its holdings of U.S. Treasury securities. The pace is unchanged."
    assert split_sentences(text) == [
        "The Board will reduce its holdings of U.S. Treasury securities.",
        "The pace is unchanged.",
    ]


def test_abbreviation_after_an_opening_bracket_does_not_split():
    text = "Demand for safe assets (U.S. Treasury bills in particular) rose. Yields fell."
    assert split_sentences(text) == [
        "Demand for safe assets (U.S. Treasury bills in particular) rose.",
        "Yields fell.",
    ]


def test_time_of_day_abbreviation_does_not_split():
    text = "The decision is announced at 2:00 p.m. Eastern time. A press conference follows."
    assert split_sentences(text) == [
        "The decision is announced at 2:00 p.m. Eastern time.",
        "A press conference follows.",
    ]


def test_initials_in_names_do_not_split():
    text = "Voting for the action were Jerome H. Powell and John C. Williams. No member dissented."
    assert split_sentences(text) == [
        "Voting for the action were Jerome H. Powell and John C. Williams.",
        "No member dissented.",
    ]


def test_decimal_numbers_and_fractions_are_left_alone():
    text = "The rate was lowered to 4.25 percent. The range is 5-1/4 to 5-1/2 percent."
    assert split_sentences(text) == [
        "The rate was lowered to 4.25 percent.",
        "The range is 5-1/4 to 5-1/2 percent.",
    ]


def test_closing_quote_stays_with_its_sentence():
    text = 'The Chair called the stance "restrictive." Markets had expected that.'
    assert split_sentences(text) == ['The Chair called the stance "restrictive."', "Markets had expected that."]


def test_text_without_final_punctuation_is_kept():
    assert split_sentences("Inflation has eased. Hiring has slowed") == ["Inflation has eased.", "Hiring has slowed"]


def test_blank_line_ends_a_sentence_without_final_punctuation():
    text = (
        "The Committee approved the following statement for release by a 12-0 vote:\n"
        "\n"
        "The Committee decided to raise the target range."
    )
    assert split_sentences(text) == [
        "The Committee approved the following statement for release by a 12-0 vote:",
        "The Committee decided to raise the target range.",
    ]


def test_blank_line_ends_a_sentence_that_closes_with_an_abbreviation():
    text = "The decision is announced at 2:00 p.m.\r\n  \r\nA press conference follows."
    assert split_sentences(text) == ["The decision is announced at 2:00 p.m.", "A press conference follows."]
