"""Word lists for the tone measure: the file format, and what is refused."""

import pytest

from cbdiff.tone import Lexicon, Topic, load_lexicon

MINIMAL = "[prices]\nterms = prices\nhawkish = rise\ndovish = fall\n"


def write(tmp_path, text):
    path = tmp_path / "words.ini"
    path.write_text(text, encoding="utf-8")
    return path


def refused(tmp_path, text):
    with pytest.raises(ValueError) as error:
        load_lexicon(write(tmp_path, text))
    return str(error.value)


def test_a_word_list_is_read_from_a_file(tmp_path):
    path = write(
        tmp_path,
        "# My own list.\n"
        "[settings]\n"
        "window = 3\n"
        "\n"
        "[neutral]\n"
        "phrases = price stability, Productivity   growth\n"
        "\n"
        "[prices]\n"
        "terms = Prices, energy prices\n"
        "hawkish =\n"
        "    rise, rising\n"
        "    # a comment between two lines of a list\n"
        "    picked up\n"
        "dovish = fall\n",
    )
    assert load_lexicon(path) == Lexicon(
        topics=(Topic("prices", ("prices", "energy prices"), ("rise", "rising", "picked up"), ("fall",)),),
        neutral=("price stability", "productivity growth"),
        window=3,
    )


def test_window_and_neutral_phrases_are_optional(tmp_path):
    lexicon = load_lexicon(write(tmp_path, MINIMAL))
    assert lexicon.window == 7
    assert lexicon.neutral == ()


def test_topics_keep_the_order_of_the_file(tmp_path):
    lexicon = load_lexicon(write(tmp_path, MINIMAL + "\n[activity]\nterms = growth\nhawkish = strong\n"))
    assert [topic.name for topic in lexicon.topics] == ["prices", "activity"]


def test_a_topic_may_list_modifiers_on_one_side_only(tmp_path):
    lexicon = load_lexicon(write(tmp_path, "[prices]\nterms = prices\ndovish = fall\n"))
    assert lexicon.topics == (Topic("prices", ("prices",), (), ("fall",)),)


def test_a_repeated_entry_is_kept_once(tmp_path):
    lexicon = load_lexicon(write(tmp_path, "[prices]\nterms = prices\nhawkish = rise, rising, rise\n"))
    assert lexicon.topics[0].hawkish == ("rise", "rising")


def test_a_mark_after_a_modifier_makes_it_act_on_what_follows_only(tmp_path):
    lexicon = load_lexicon(
        write(tmp_path, "[prices]\nterms = prices\nhawkish = push up >, rise\ndovish = weigh on>, fall\n")
    )
    topic = lexicon.topics[0]
    assert topic.hawkish == ("push up", "rise")
    assert topic.dovish == ("weigh on", "fall")
    assert topic.forward == ("push up", "weigh on")


def test_a_missing_file_is_an_error_of_its_own(tmp_path):
    with pytest.raises(OSError):
        load_lexicon(tmp_path / "nope.ini")


# --- what is refused, always naming the file -----------------------------------


def test_a_file_without_topics_is_refused(tmp_path):
    message = refused(tmp_path, "[settings]\nwindow = 5\n")
    assert "words.ini" in message
    assert "no topics" in message


def test_a_topic_without_terms_is_refused(tmp_path):
    assert "[prices] has no terms" in refused(tmp_path, "[prices]\nhawkish = rise\n")


def test_a_topic_without_modifiers_is_refused(tmp_path):
    assert "[prices] has no modifiers" in refused(tmp_path, "[prices]\nterms = prices\n")


def test_a_modifier_on_both_sides_of_a_topic_is_refused(tmp_path):
    message = refused(tmp_path, "[prices]\nterms = prices\nhawkish = rise, firm\ndovish = fall, Firm\n")
    assert "'firm'" in message
    assert "both hawkish and dovish" in message


def test_a_term_in_two_topics_is_refused(tmp_path):
    message = refused(tmp_path, MINIMAL + "\n[costs]\nterms = wages, prices\nhawkish = rise\n")
    assert "'prices'" in message
    assert "[prices]" in message and "[costs]" in message


def test_a_term_that_is_also_a_neutral_phrase_is_refused(tmp_path):
    message = refused(tmp_path, "[neutral]\nphrases = prices\n\n" + MINIMAL)
    assert "'prices'" in message
    assert "[neutral]" in message


def test_the_mark_of_a_verb_is_refused_on_a_term(tmp_path):
    message = refused(tmp_path, "[prices]\nterms = prices >\nhawkish = rise\n")
    assert "'prices >'" in message
    assert "only a modifier" in message
    assert "only a modifier" in refused(tmp_path, "[neutral]\nphrases = price stability >\n\n" + MINIMAL)


def test_a_misspelt_key_is_refused(tmp_path):
    message = refused(tmp_path, "[prices]\nterms = prices\nhawkisch = rise\n")
    assert "'hawkisch'" in message
    assert "terms, hawkish, dovish" in message


def test_a_window_that_is_not_a_whole_number_is_refused(tmp_path):
    assert "window" in refused(tmp_path, "[settings]\nwindow = wide\n\n" + MINIMAL)
    assert "window" in refused(tmp_path, "[settings]\nwindow = -1\n\n" + MINIMAL)


def test_a_file_that_is_not_a_word_list_is_refused(tmp_path):
    message = refused(tmp_path, "terms = prices\n")
    assert "words.ini" in message
