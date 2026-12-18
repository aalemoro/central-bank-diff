"""The word list that ships with cbdiff, read against real and typical statement wording."""

import pytest

from cbdiff import ecb, fomc
from cbdiff.tone import load_lexicon, score_tone

FOMC_RELEASE = "https://www.federalreserve.gov/newsevents/pressreleases/monetary{}a.htm"
ECB_RELEASE = "https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp{}.en.html"
ECB_FILES = {
    "2026-07-23": "260723~29f24d99bc",
    "2026-09-10": "260910~314e508016",
    "2026-10-29": "261029~9a493adf17",
    "2026-12-17": "261217~97b834c192",
}


def fomc_tone(pages, day):
    return score_tone(fomc.parse_statement(pages.get(FOMC_RELEASE.format(day.replace("-", "")))).text)


def ecb_tone(pages, day):
    return score_tone(ecb.parse_statement(pages.get(ECB_RELEASE.format(ECB_FILES[day]))).text)


def phrases(tone):
    return [(hit.direction, hit.phrase) for hit in tone.hits]


def test_the_bundled_word_list_loads():
    lexicon = load_lexicon()
    assert lexicon.window == 7
    assert [topic.name for topic in lexicon.topics] == [
        "inflation",
        "inflation risks",
        "activity",
        "labour market",
        "unemployment",
        "activity risks",
        "policy rate",
    ]


def test_without_a_word_list_the_bundled_one_is_used():
    assert phrases(score_tone("Inflation remains elevated.")) == [("hawkish", "inflation ... elevated")]


# --- the recorded pages ---------------------------------------------------------


def test_fomc_statement_of_december_2026(recorded_pages):
    assert phrases(fomc_tone(recorded_pages, "2026-12-09")) == [
        ("hawkish", "raise ... target range for the federal funds rate"),
        ("hawkish", "economic activity ... strong"),
        ("hawkish", "domestic spending ... resilient"),
        ("hawkish", "capital investment ... robust"),
        ("hawkish", "inflation ... elevated"),
    ]


def test_the_net_figure_does_not_tell_the_fomc_hold_of_october_2026_from_the_rises_around_it(recorded_pages):
    # Every phrase is hawkish in all three, so each scores +1. In October the
    # phrase on the policy rate comes from the sentence on the two members who
    # voted against the decision because they preferred to raise the range.
    for day in ("2026-09-16", "2026-10-28", "2026-12-09"):
        tone = fomc_tone(recorded_pages, day)
        assert (tone.hawkish, tone.dovish, tone.net) == (5, 0, 1.0)
    october = fomc_tone(recorded_pages, "2026-10-28")
    assert october.hits[-1].phrase == "raise ... target range for the federal funds rate"
    assert october.hits[-1].sentence.startswith("Voting against the monetary policy action were")


def test_ecb_decision_of_july_2026_has_no_phrase_that_counts(recorded_pages):
    tone = ecb_tone(recorded_pages, "2026-07-23")
    assert tone.hits == ()
    assert tone.net is None


def test_ecb_decision_of_september_2026(recorded_pages):
    tone = ecb_tone(recorded_pages, "2026-09-10")
    assert phrases(tone) == [
        ("hawkish", "raise ... key ecb interest rates"),
        ("hawkish", "inflation ... above"),
        ("hawkish", "resilience ... euro area economy"),
        ("hawkish", "upside ... inflation"),
        ("dovish", "downside ... economic growth"),
        ("hawkish", "raise ... key ecb interest rates"),
    ]
    assert tone.net == pytest.approx(4 / 6)


def test_ecb_decision_of_october_2026(recorded_pages):
    tone = ecb_tone(recorded_pages, "2026-10-29")
    assert phrases(tone) == [
        ("hawkish", "energy prices ... rise"),
        ("hawkish", "upside risks to the inflation outlook"),
        ("dovish", "downside risks to the growth outlook"),
        ("hawkish", "drive up inflation"),
        ("dovish", "lower growth"),
        ("dovish", "weigh on inflation"),
        ("dovish", "weigh on ... growth"),
    ]
    assert tone.net == pytest.approx(-1 / 7)


def test_ecb_decision_of_december_2026_which_the_word_list_was_not_written_against(recorded_pages):
    # The list and the counting rules were last changed on the morning of
    # 17 December 2026. This decision, a rise of 25 basis points, was
    # published that afternoon, and this is what they made of it unprepared.
    tone = ecb_tone(recorded_pages, "2026-12-17")
    assert phrases(tone) == [
        ("hawkish", "raise ... key ecb interest rates"),
        ("hawkish", "stronger inflationary pressures"),
        ("hawkish", "higher energy prices"),
        ("hawkish", "higher ... inflation"),
        ("hawkish", "inflation ... revised up"),
        ("hawkish", "higher energy prices"),
        ("hawkish", "higher core inflation"),
        ("dovish", "risks to the growth outlook ... downside"),
        ("hawkish", "risks to the inflation outlook ... upside"),
        ("hawkish", "raise ... key ecb interest rates"),
    ]
    assert tone.net == pytest.approx(8 / 10)
    # A misreading, kept on record: "higher" belongs to the energy prices of
    # the same sentence and is counted a second time with "broader inflation".
    assert "the pass-through from higher energy prices to broader inflation" in tone.hits[3].sentence


# --- wording of the kind statements use -----------------------------------------


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        (
            "Job gains have slowed, and the unemployment rate has moved up but remains low.",
            [("dovish", "job gains ... slowed"), ("dovish", "unemployment rate ... moved up")],
        ),
        ("The unemployment rate has remained low.", [("hawkish", "unemployment rate ... low")]),
        (
            "Inflation has made further progress toward the Committee's 2 percent objective but remains somewhat elevated.",
            [("dovish", "inflation ... progress")],
        ),
        (
            "The Committee decided to lower the target range for the federal funds rate by 1/2 percentage point.",
            [("dovish", "lower ... target range for the federal funds rate")],
        ),
        (
            "The Committee anticipates that ongoing increases in the target range will be appropriate.",
            [("hawkish", "increases ... target range")],
        ),
        ("The Committee remains highly attentive to inflation risks.", [("hawkish", "attentive ... inflation risks")]),
        (
            "The Committee judges that downside risks to employment have risen.",
            [("dovish", "downside risks to employment")],
        ),
        (
            "Recent indicators point to modest growth in spending and production.",
            [("dovish", "modest growth in spending and production")],
        ),
        (
            "Household spending and business fixed investment have remained strong.",
            [("hawkish", "household spending ... strong"), ("hawkish", "business fixed investment ... strong")],
        ),
        ("Labor market conditions remain solid.", [("hawkish", "labor market conditions ... solid")]),
        (
            "The Governing Council today decided to lower the deposit facility rate by 25 basis points.",
            [("dovish", "lower ... deposit facility rate")],
        ),
        ("Domestic price pressures remain strong.", [("hawkish", "domestic price pressures ... strong")]),
        ("Wage growth is moderating.", [("dovish", "wage growth ... moderating")]),
        ("The economy is expected to remain weak in the near term.", [("dovish", "economy ... weak")]),
        (
            "The risks to economic growth remain tilted to the downside.",
            [("dovish", "risks to economic growth ... downside")],
        ),
    ],
)
def test_typical_wording_is_read_as_expected(sentence, expected):
    assert phrases(score_tone(sentence)) == expected


@pytest.mark.parametrize(
    "sentence",
    [
        "The Committee decided to maintain the target range for the federal funds rate at 5-1/4 to 5-1/2 percent.",
        "The Governing Council today decided to keep the three key ECB interest rates unchanged.",
        "The Committee seeks to achieve maximum employment and inflation at the rate of 2 percent over the longer run.",
        "The Committee is strongly committed to returning inflation to its 2 percent objective.",
        "In recent months, there has been a lack of further progress toward the Committee's 2 percent inflation objective.",
        "Uncertainty about the economic outlook remains elevated.",
        "Productivity growth is strong.",
        "Economic activity expanded at a moderate pace.",
        "The Governing Council is determined to ensure that inflation stabilises at its 2% target in the medium term.",
        "Longer-term interest rates have increased.",
    ],
)
def test_wording_that_takes_no_side_is_not_counted(sentence):
    assert score_tone(sentence).hits == ()


# --- sentences of FOMC statements that the first version of the list misread -------


def test_supply_and_demand_is_not_a_mention_of_demand():
    # Statement of 27 July 2022. "demand" used to pair with "higher", five words on.
    sentence = (
        "Inflation remains elevated, reflecting supply and demand imbalances related to the pandemic, "
        "higher food and energy prices, and broader price pressures."
    )
    assert phrases(score_tone(sentence)) == [
        ("hawkish", "inflation ... elevated"),
        ("hawkish", "higher food and energy prices"),
    ]


def test_pressure_on_inflation_is_read_with_its_own_direction():
    # Statement of 15 June 2022. "inflation" used to pair with "weighing on", which belongs to what follows.
    sentence = (
        "The invasion and related events are creating additional upward pressure on inflation "
        "and are weighing on global economic activity."
    )
    assert phrases(score_tone(sentence)) == [
        ("hawkish", "upward pressure on inflation"),
        ("dovish", "weighing on ... economic activity"),
    ]


def test_the_aim_of_inflation_above_2_percent_is_not_read_as_high_inflation():
    # Statement of 27 January 2021. Only the first mention says where inflation is; the other two state the aim.
    sentence = (
        "With inflation running persistently below this longer-run goal, the Committee will aim to achieve "
        "inflation moderately above 2 percent for some time so that inflation averages 2 percent over time "
        "and longer\u2011term inflation expectations remain well anchored at 2 percent."
    )
    assert phrases(score_tone(sentence)) == [("dovish", "inflation ... below")]


def test_a_condition_for_raising_rates_is_not_read_as_rising_inflation():
    # Statement of 27 January 2021. Rates stay where they are until inflation "has risen to 2 percent".
    sentence = (
        "The Committee decided to keep the target range for the federal funds rate at 0 to 1/4 percent and "
        "expects it will be appropriate to maintain this target range until labor market conditions have reached "
        "levels consistent with the Committee's assessments of maximum employment and inflation has risen to "
        "2 percent and is on track to moderately exceed 2 percent for some time."
    )
    assert score_tone(sentence).hits == ()


# --- sentences that were misread until a modifier had to share a clause with its term --


def test_a_word_is_not_borrowed_from_the_clause_before():
    # FOMC statement of 28 January 2026. "low" used to count for the unemployment rate as well.
    sentence = "Job gains have remained low, and the unemployment rate has shown some signs of stabilization."
    assert phrases(score_tone(sentence)) == [("dovish", "job gains ... low")]


def test_a_word_is_not_borrowed_from_the_phrase_that_opens_the_sentence():
    # FOMC statement of 28 July 2021. "strong" describes the policy support.
    sentence = (
        "With progress on vaccinations and strong policy support, indicators of economic activity "
        "and employment have continued to strengthen."
    )
    assert phrases(score_tone(sentence)) == [
        ("hawkish", "economic activity ... strengthen"),
        ("hawkish", "employment ... strengthen"),
    ]


def test_a_verb_that_acts_on_a_list_counts_for_each_item():
    # FOMC statement of 22 March 2023.
    sentence = (
        "Recent developments are likely to result in tighter credit conditions for households and businesses "
        "and to weigh on economic activity, hiring, and inflation."
    )
    assert phrases(score_tone(sentence)) == [
        ("dovish", "weigh on economic activity"),
        ("dovish", "weigh on ... hiring"),
        ("dovish", "weigh on ... inflation"),
    ]


def test_between_two_modifiers_equally_near_the_one_before_the_term_counts():
    # ECB decision of 5 June 2025. "stronger" describes the euro.
    sentence = (
        "The downward revisions compared with the March projections, by 0.3 percentage points for both "
        "2025 and 2026, mainly reflect lower assumptions for energy prices and a stronger euro."
    )
    assert phrases(score_tone(sentence)) == [("dovish", "lower ... energy prices")]


# --- known misreadings, kept here so that the README's list of limits stays true --


def test_a_negation_is_not_read():
    # Statement of 31 January 2024. The sentence rules a cut out for now; the count sees "reduce" next to "target range".
    sentence = (
        "The Committee does not expect it will be appropriate to reduce the target range "
        "until it has gained greater confidence that inflation is moving sustainably toward 2 percent."
    )
    assert phrases(score_tone(sentence)) == [("dovish", "reduce ... target range")]


def test_the_past_is_read_like_the_present():
    # ECB decision of 30 January 2025. The surge is over; the count sees "inflation surge".
    sentence = (
        "Domestic inflation remains high, mostly because wages and prices in certain sectors are still "
        "adjusting to the past inflation surge with a substantial delay."
    )
    assert phrases(score_tone(sentence)) == [
        ("hawkish", "domestic inflation ... high"),
        ("hawkish", "inflation surge"),
    ]
