"""Tone of every statement a source lists: one line each, a summary by decision, every phrase counted.

Run by the "Live sources" workflow once the statements are in the cache:

    python .github/scripts/tone_survey.py fomc
    python .github/scripts/tone_survey.py ecb 2025

The decision is read from the statement itself. The tone is shown twice: with
every topic of the word list, and without the policy rate, because a decision
to raise or to lower is itself a phrase of that topic and would otherwise be
compared with itself.
"""

from __future__ import annotations

import re
import sys
from collections import Counter

from cbdiff import ecb, fomc
from cbdiff.fetch import Fetcher, default_cache_dir
from cbdiff.tone import Tone, score_tone

_DECIDED = re.compile(
    r"\bdecided to (raise|increase|lower|reduce|cut|maintain|keep)\b"
    r"|\bwill (remain unchanged|be (?:increased|raised)|be (?:decreased|reduced|lowered|cut))\b"
)
_MOVES = {
    "raise": "raise", "increase": "raise", "be increased": "raise", "be raised": "raise",
    "lower": "lower", "reduce": "lower", "cut": "lower",
    "be decreased": "lower", "be reduced": "lower", "be lowered": "lower", "be cut": "lower",
    "maintain": "hold", "keep": "hold", "remain unchanged": "hold",
}  # fmt: skip


def main(arguments: list[str]) -> int:
    source = arguments[0]
    since = int(arguments[1]) if len(arguments) > 1 and arguments[1] else None
    if source == "fomc":
        pages = Fetcher(default_cache_dir())
        calendar, parse = fomc.Calendar(pages), fomc.parse_statement
    else:
        pages = Fetcher(default_cache_dir(), delay=ecb.REQUEST_DELAY)
        calendar, parse = ecb.Calendar(pages), ecb.parse_statement
    years = calendar.years()
    if since is None:
        since = years[0] if source == "fomc" else years[-1] - 1

    by_move: dict[str, list[tuple[Tone, Tone]]] = {}
    statements_with: Counter[tuple[str, str, str]] = Counter()
    first_seen: dict[tuple[str, str, str], str] = {}
    for year in years:
        if year < since:
            continue
        for meeting in calendar.year(year):
            text = parse(pages.get(meeting.url)).text
            tone = score_tone(text)
            economy = Tone(tuple(hit for hit in tone.hits if hit.topic != "policy rate"))
            found = _DECIDED.search(text)
            move = _MOVES[found.group(1) or found.group(2)] if found else "?"
            by_move.setdefault(move, []).append((tone, economy))
            statements_with.update({(hit.direction, hit.topic, hit.phrase) for hit in tone.hits})
            for hit in tone.hits:
                first_seen.setdefault((hit.direction, hit.topic, hit.phrase), f"{meeting.date}: {hit.sentence}")
            print(f"{meeting.date}  {move:5}  {_show(tone)}   without the policy rate: {_show(economy)}", flush=True)

    print()
    for move, tones in sorted(by_move.items()):
        print(
            f"{move:5}  {len(tones):3d} statements"
            f"   mean net {_mean([tone.net for tone, _ in tones])}"
            f"   without the policy rate {_mean([economy.net for _, economy in tones])}"
        )
    print()
    print("Phrases, by the number of statements that have them, each with the first sentence it was found in:")
    for key, count in sorted(statements_with.items(), key=lambda item: (-item[1], item[0])):
        direction, topic, phrase = key
        print(f"{count:4d}  {direction:<7}  {topic:<15}  {phrase}")
        print(f"          {first_seen[key]}")
    return 0


def _show(tone: Tone) -> str:
    net = "  n/a" if tone.net is None else f"{tone.net:+.2f}"
    return f"{tone.hawkish:2d} hawkish {tone.dovish:2d} dovish  net {net}"


def _mean(values: list[float | None]) -> str:
    known = [value for value in values if value is not None]
    if not known:
        return "  n/a"
    missing = len(values) - len(known)
    return f"{sum(known) / len(known):+.2f}" + (f" ({missing} without phrases)" if missing else "")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
