import json
from pathlib import Path

import pytest

from cbdiff.cli import main

ROOT = Path(__file__).resolve().parent.parent
BEFORE = str(ROOT / "examples" / "before.txt")
AFTER = str(ROOT / "examples" / "after.txt")
RECORDED = ["--offline", "--cache-dir", str(ROOT / "tests" / "fixtures")]


def run(capsys, *arguments):
    assert main(list(arguments)) == 0
    return capsys.readouterr().out.splitlines()


def fails(capsys, *arguments):
    with pytest.raises(SystemExit) as exit_info:
        main(list(arguments))
    assert exit_info.value.code == 2
    return capsys.readouterr().err


def word_list(tmp_path, text):
    path = tmp_path / "words.ini"
    path.write_text(text, encoding="utf-8")
    return str(path)


# --- two files -----------------------------------------------------------------


def test_tone_follows_the_comparison_of_two_files(capsys):
    out = run(capsys, BEFORE, AFTER, "--tone")
    summary = out.index("3 unchanged, 4 modified, 1 added, 1 removed")
    assert out[summary + 1 :] == [
        "",
        "Tone    hawkish  dovish    net",
        "before        0       3  -1.00",
        "after         0       5  -1.00",
        "change        0      +2   0.00",
        "",
        "  dovish   labour market   hiring ... slowed",
        "- dovish   unemployment    unemployment rate ... edged up",
        "+ dovish   unemployment    unemployment rate ... risen",
        "  dovish   inflation       inflation ... eased",
        "+ dovish   activity risks  risks to employment ... increased",
        "+ dovish   policy rate     lower ... policy rate",
    ]


def test_the_comparison_itself_is_the_same_with_and_without_tone(capsys):
    plain = run(capsys, BEFORE, AFTER)
    with_tone = run(capsys, BEFORE, AFTER, "--tone")
    assert with_tone[: len(plain)] == plain
    assert not any(line.startswith("Tone") for line in plain)


def test_phrases_only_in_one_statement_are_painted_like_its_sentences(capsys):
    out = run(capsys, BEFORE, AFTER, "--tone", "--color", "always")
    assert "\x1b[31m- dovish   unemployment    unemployment rate ... edged up\x1b[0m" in out
    assert "\x1b[32m+ dovish   unemployment    unemployment rate ... risen\x1b[0m" in out
    assert "  dovish   inflation       inflation ... eased" in out


def test_json_carries_the_tone_beside_the_changes(capsys):
    result = json.loads("\n".join(run(capsys, BEFORE, AFTER, "--json", "--tone")))
    assert set(result) == {"changes", "tone"}
    assert [change["kind"] for change in result["changes"]].count("modified") == 4
    tone = result["tone"]
    assert set(tone) == {"before", "after", "change"}
    assert {key: tone["before"][key] for key in ("hawkish", "dovish", "net")} == {"hawkish": 0, "dovish": 3, "net": -1.0}
    assert tone["change"] == {"hawkish": 0, "dovish": 2, "net": 0.0}
    assert tone["after"]["hits"][-1] == {
        "direction": "dovish",
        "topic": "policy rate",
        "term": "policy rate",
        "modifier": "lower",
        "phrase": "lower ... policy rate",
        "sentence": (
            "In light of these considerations, the Board decided to lower the policy rate "
            "by 0.25 percentage point to 4.25 percent."
        ),
    }


def test_json_without_tone_is_still_the_list_of_changes(capsys):
    assert isinstance(json.loads("\n".join(run(capsys, BEFORE, AFTER, "--json"))), list)


# --- downloaded statements -------------------------------------------------------


def test_rows_carry_the_release_days_of_downloaded_statements(capsys):
    out = run(capsys, "ecb", "--tone", *RECORDED)
    table = out.index("Tone        hawkish  dovish    net")
    assert out[table - 2 : table] == ["9 unchanged, 4 modified, 4 added, 9 removed", ""]
    assert out[table + 1 : table + 5] == [
        "2026-09-10        6       1  +0.71",
        "2026-10-29        3       4  -0.14",
        "change           -3      +3  -0.85",
        "",
    ]


def test_phrases_follow_the_order_of_the_comparison(capsys):
    out = run(capsys, "ecb", "--tone", *RECORDED)
    assert out[out.index("change           -3      +3  -0.85") + 2 :] == [
        "- hawkish  policy rate      raise ... key ecb interest rates",
        "- hawkish  inflation        inflation pressures ... above",
        "- hawkish  inflation        inflation ... above",
        "+ hawkish  inflation        energy prices ... rise",
        "+ hawkish  inflation risks  upside risks to the inflation outlook",
        "+ dovish   activity risks   downside risks to the growth outlook",
        "+ hawkish  inflation        drive up inflation",
        "+ dovish   activity         lower growth",
        "+ dovish   inflation        weigh on inflation",
        "+ dovish   activity         weigh on ... growth",
        "- hawkish  activity         resilience ... euro area economy",
        "- hawkish  inflation        upside ... inflation",
        "- dovish   activity         downside ... economic growth",
        "- hawkish  policy rate      raise ... key ecb interest rates",
    ]


def test_a_statement_without_phrases_has_no_net_figure(capsys):
    out = run(capsys, "ecb", "2026-09-10", "--tone", *RECORDED)
    table = out.index("Tone        hawkish  dovish    net")
    assert out[table + 1 : table + 4] == [
        "2026-07-23        0       0    n/a",
        "2026-09-10        6       1  +0.71",
        "change           +6      +1    n/a",
    ]


def test_phrases_in_both_statements_are_listed_once(capsys):
    out = run(capsys, "fomc", "--tone", *RECORDED)
    table = out.index("Tone        hawkish  dovish    net")
    assert out[table + 1 :] == [
        "2026-10-28        5       0  +1.00",
        "2026-12-09        5       0  +1.00",
        "change            0       0   0.00",
        "",
        "+ hawkish  policy rate  raise ... target range for the federal funds rate",
        "  hawkish  activity     economic activity ... strong",
        "  hawkish  activity     domestic spending ... resilient",
        "  hawkish  activity     capital investment ... robust",
        "  hawkish  inflation    inflation ... elevated",
        "- hawkish  policy rate  raise ... target range for the federal funds rate",
    ]


def test_json_of_downloaded_statements_gains_a_tone(capsys):
    result = json.loads("\n".join(run(capsys, "fomc", "--json", "--tone", *RECORDED)))
    assert set(result) == {"before", "after", "changes", "tone"}
    assert result["tone"]["after"]["net"] == 1.0
    assert result["tone"]["change"] == {"hawkish": 0, "dovish": 0, "net": 0.0}


def test_json_of_a_statement_without_phrases_has_no_net(capsys):
    result = json.loads("\n".join(run(capsys, "ecb", "2026-09-10", "--json", "--tone", *RECORDED)))
    assert result["tone"]["before"] == {"hawkish": 0, "dovish": 0, "net": None, "hits": []}
    assert result["tone"]["change"] == {"hawkish": 6, "dovish": 1, "net": None}


# --- a word list of one's own -----------------------------------------------------


def test_a_word_list_of_ones_own_replaces_the_built_in_one(capsys, tmp_path):
    words = word_list(tmp_path, "[board]\nterms = board\nhawkish = firmly\ndovish = carefully\n")
    out = run(capsys, BEFORE, AFTER, "--tone", "--lexicon", words)
    assert out[out.index("Tone    hawkish  dovish    net") + 1 :] == [
        "before        1       0  +1.00",
        "after         0       1  -1.00",
        "change       -1      +1  -2.00",
        "",
        "- hawkish  board  board ... firmly",
        "+ dovish   board  board ... carefully",
    ]


def test_a_word_list_without_the_tone_option_is_refused(capsys, tmp_path):
    words = word_list(tmp_path, "[board]\nterms = board\nhawkish = firmly\n")
    assert "--lexicon goes with --tone" in fails(capsys, BEFORE, AFTER, "--lexicon", words)
    assert "--lexicon goes with --tone" in fails(capsys, "fomc", "--lexicon", words, *RECORDED)


def test_a_word_list_that_cannot_be_used_is_reported(capsys, tmp_path):
    words = word_list(tmp_path, "[board]\nterms = board\n")
    error = fails(capsys, BEFORE, AFTER, "--tone", "--lexicon", words)
    assert error.startswith("cbdiff: ")
    assert "words.ini: [board] has no modifiers" in error
    assert "cbdiff: " in fails(capsys, "fomc", "--tone", "--lexicon", words, *RECORDED)


def test_a_missing_word_list_is_reported(capsys, tmp_path):
    error = fails(capsys, BEFORE, AFTER, "--tone", "--lexicon", str(tmp_path / "nope.ini"))
    assert error.startswith("cbdiff: ")
    assert "nope.ini" in error


def test_tone_does_not_go_with_a_list_of_statements(capsys):
    assert "--tone goes with a comparison" in fails(capsys, "fomc", "--list", "--tone", *RECORDED)
