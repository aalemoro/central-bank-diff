"""Hawkish and dovish phrases in a statement, counted from a word list.

A phrase is a *term*, what the sentence is about (inflation, growth, the
policy rate), with a *modifier* that says where it is going (elevated, weak,
raise), in the same sentence and at most ``window`` words apart. The word
list groups terms into topics, and each topic says which modifiers make a
phrase hawkish and which make it dovish.

The design is the one of Apel, Blix Grimaldi and Hull (2022), who count
term-modifier pairs up to seven words apart in FOMC minutes and transcripts.
The word list is this project's own.
"""

from __future__ import annotations

import configparser
import os
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Literal, TypeVar

from .diff import Change
from .sentences import split_sentences

Direction = Literal["hawkish", "dovish"]
_Label = TypeVar("_Label")

# A word: letters and digits, with hyphens or slashes inside ("second-round", "1/4").
_WORD = re.compile(r"[a-z0-9]+(?:[-/][a-z0-9]+)*")
# A word, or a mark that ends a clause: comma, semicolon, colon, dash, bracket.
_WORD_OR_BREAK = re.compile(_WORD.pattern + r"|[,;:\u2013\u2014()\[\]]")
_POSSESSIVE = re.compile(r"['’]s\b")
# The hyphen and the non-breaking hyphen, which the Federal Reserve uses in "longer-term".
_HYPHENS = str.maketrans({"\u2010": "-", "\u2011": "-"})
_SEPARATOR = re.compile(r"[,\n]")
_TOPIC_KEYS = ("terms", "hawkish", "dovish")


@dataclass(frozen=True)
class Topic:
    """Terms that are read the same way, and the modifiers that give them a direction.

    ``forward`` names the modifiers that act on what follows them, as "weigh
    on" does: they pair only with a term that comes after.
    """

    name: str
    terms: tuple[str, ...]
    hawkish: tuple[str, ...] = ()
    dovish: tuple[str, ...] = ()
    forward: tuple[str, ...] = ()


@dataclass(frozen=True)
class Lexicon:
    """A word list.

    ``neutral`` holds phrases that contain a term without saying anything
    about its direction ("price stability", "productivity growth"): they hide
    the term inside them. ``window`` is the largest number of words allowed
    between a term and its modifier.
    """

    topics: tuple[Topic, ...]
    neutral: tuple[str, ...] = ()
    window: int = 7


@dataclass(frozen=True)
class Hit:
    """One phrase that was counted.

    ``term`` and ``modifier`` are the entries of the word list; ``phrase``
    puts them in the order of the text, with ``...`` for the words between.
    """

    direction: Direction
    topic: str
    term: str
    modifier: str
    phrase: str
    sentence: str


@dataclass(frozen=True)
class Phrase:
    """A phrase counted in two statements.

    ``unchanged`` when both have it, ``removed`` when only the earlier one
    does, ``added`` when only the later one does.
    """

    kind: Literal["unchanged", "added", "removed"]
    hit: Hit


@dataclass(frozen=True)
class Tone:
    """The phrases counted in a text."""

    hits: tuple[Hit, ...]

    @property
    def hawkish(self) -> int:
        return sum(hit.direction == "hawkish" for hit in self.hits)

    @property
    def dovish(self) -> int:
        return len(self.hits) - self.hawkish

    @property
    def net(self) -> float | None:
        """(hawkish - dovish) / (hawkish + dovish): from -1 to +1, ``None`` without hits."""
        if not self.hits:
            return None
        return (self.hawkish - self.dovish) / len(self.hits)


def score_tone(text: str, lexicon: Lexicon | None = None) -> Tone:
    """Count the hawkish and dovish phrases of ``text``, sentence by sentence.

    Without a ``lexicon``, the word list that ships with cbdiff is used.
    """
    lexicon = lexicon or load_lexicon()
    return Tone(tuple(hit for sentence in split_sentences(text) for hit in sentence_hits(sentence, lexicon)))


def compare_tone(changes: Iterable[Change], lexicon: Lexicon | None = None) -> tuple[Tone, Tone, list[Phrase]]:
    """The tone of the two statements of a comparison, and the phrases behind it.

    ``changes`` is what ``diff_statements`` returns. The phrases follow the
    order of the comparison and are marked like its sentences. Inside a
    modified sentence a phrase is unchanged when both versions have the same
    term with the same modifier; it is listed once, as the later version
    has it, before the phrases that went and the ones that came.
    """
    lexicon = lexicon or load_lexicon()
    earlier: list[Hit] = []
    later: list[Hit] = []
    phrases: list[Phrase] = []
    for change in changes:
        old = sentence_hits(change.before, lexicon) if change.before is not None else ()
        new = sentence_hits(change.after, lexicon) if change.after is not None else ()
        earlier.extend(old)
        later.extend(new)
        kept = Counter(map(_pair, old)) & Counter(map(_pair, new))
        later_wording: dict[tuple[str, str, str, str], list[Hit]] = {}
        for hit in new:
            later_wording.setdefault(_pair(hit), []).append(hit)
        left = Counter(kept)
        for hit in old:
            if left[_pair(hit)]:
                left[_pair(hit)] -= 1
                phrases.append(Phrase("unchanged", later_wording[_pair(hit)].pop(0)))
            else:
                phrases.append(Phrase("removed", hit))
        left = Counter(kept)
        for hit in new:
            if left[_pair(hit)]:
                left[_pair(hit)] -= 1
            else:
                phrases.append(Phrase("added", hit))
    return Tone(tuple(earlier)), Tone(tuple(later)), phrases


def tone_table(labels: tuple[str, str], before: Tone, after: Tone) -> list[tuple[str, str, str, str]]:
    """The figures of two statements as they are printed: label, hawkish, dovish, net.

    One row per statement, then the change from the first to the second. A
    net figure has two decimals and a sign, and is ``n/a`` for a statement
    without phrases. The change in ``net`` is the difference of the two
    figures as printed, so that the table adds up.
    """
    rows = [(label, str(tone.hawkish), str(tone.dovish), net_figure(tone.net)) for label, tone in zip(labels, (before, after))]
    change = "n/a"
    if before.net is not None and after.net is not None:
        change = net_figure(round(after.net, 2) - round(before.net, 2))
    rows.append(("change", _signed(after.hawkish - before.hawkish), _signed(after.dovish - before.dovish), change))
    return rows


def net_figure(value: float | None) -> str:
    """A net tone as it is printed: two decimals and a sign, ``n/a`` without phrases."""
    if value is None:
        return "n/a"
    return "0.00" if abs(value) < 0.005 else f"{value:+.2f}"


def _signed(count: int) -> str:
    return f"{count:+d}" if count else "0"


def sentence_hits(sentence: str, lexicon: Lexicon | None = None) -> tuple[Hit, ...]:
    """The phrases counted in one sentence, in the order of their terms.

    Every mention of a term counts at most once: with the nearest modifier of
    its topic, and on a tie with the one that comes before the term. A term
    inside a longer term or inside a neutral phrase is not a mention of its
    own.

    A modifier and its term stand in the same clause: a comma, a semicolon, a
    colon, a dash or a bracket between them stops the pairing, so that a word
    is not borrowed from the clause next door ("job gains have remained low,
    and the unemployment rate ..."). The modifiers that a topic lists as
    ``forward`` are verbs that act on what follows them. They pair only with
    a term that comes after, and they are the ones that may cross a comma,
    down a list: "weigh on economic activity, hiring, and inflation". One
    modifier can serve several terms.
    """
    lexicon = lexicon or load_lexicon()
    words, clause = _read(sentence)
    terms, modifiers = _compile(lexicon)
    found: dict[str, list[tuple[int, int, tuple[Direction, str, bool]]]] = {}
    hits: list[Hit] = []
    for start, end, (topic, term) in _occurrences(words, terms):
        if topic is None:
            continue
        if topic not in found:
            found[topic] = _occurrences(words, modifiers[topic])
        nearest: tuple[int, bool, Direction, str] | None = None
        for modifier_start, modifier_end, (direction, modifier, forward) in found[topic]:
            before = modifier_end <= start
            gap = start - modifier_end if before else modifier_start - end
            # A negative gap is a modifier made of the term's own words.
            if not 0 <= gap <= lexicon.window:
                continue
            if forward:
                if not before:
                    continue
            elif clause[modifier_end - 1 if before else end - 1] != clause[start if before else modifier_start]:
                continue
            # Read left to right, so on equal gaps the first one, before the term, stays.
            if nearest is None or gap < nearest[0]:
                nearest = (gap, before, direction, modifier)
        if nearest is not None:
            gap, before, direction, modifier = nearest
            first, second = (modifier, term) if before else (term, modifier)
            phrase = f"{first} {second}" if gap == 0 else f"{first} ... {second}"
            hits.append(Hit(direction, topic, term, modifier, phrase, sentence))
    return tuple(hits)


def _pair(hit: Hit) -> tuple[str, str, str, str]:
    """What makes two hits the same phrase, whatever the sentence around them."""
    return hit.direction, hit.topic, hit.term, hit.modifier


def _words(text: str) -> list[str]:
    return _WORD.findall(_normalise(text))


def _read(sentence: str) -> tuple[list[str], list[int]]:
    """The words of a sentence and, for each word, the number of the clause it stands in."""
    words: list[str] = []
    clause: list[int] = []
    number = 0
    for token in _WORD_OR_BREAK.findall(_normalise(sentence)):
        if token[0].isalnum():
            words.append(token)
            clause.append(number)
        else:
            number += 1
    return words, clause


def _normalise(text: str) -> str:
    return _POSSESSIVE.sub("", text.lower().translate(_HYPHENS))


def _occurrences(
    words: list[str], phrases: dict[tuple[str, ...], _Label]
) -> list[tuple[int, int, _Label]]:
    """Where ``phrases`` occur in ``words``: reading left to right, the longest one first, no overlaps."""
    longest = max(map(len, phrases), default=0)
    found: list[tuple[int, int, _Label]] = []
    position = 0
    while position < len(words):
        for size in range(min(longest, len(words) - position), 0, -1):
            key = tuple(words[position : position + size])
            if key in phrases:
                found.append((position, position + size, phrases[key]))
                position += size
                break
        else:
            position += 1
    return found


@lru_cache(maxsize=8)
def _compile(
    lexicon: Lexicon,
) -> tuple[
    dict[tuple[str, ...], tuple[str | None, str]],
    dict[str, dict[tuple[str, ...], tuple[Direction, str, bool]]],
]:
    """The word list as lookups: terms (neutral phrases under ``None``) and each topic's modifiers."""
    terms: dict[tuple[str, ...], tuple[str | None, str]] = {
        tuple(_words(phrase)): (None, phrase) for phrase in lexicon.neutral
    }
    modifiers: dict[str, dict[tuple[str, ...], tuple[Direction, str, bool]]] = {}
    for topic in lexicon.topics:
        for term in topic.terms:
            terms[tuple(_words(term))] = (topic.name, term)
        modifiers[topic.name] = {
            **{tuple(_words(word)): ("hawkish", word, word in topic.forward) for word in topic.hawkish},
            **{tuple(_words(word)): ("dovish", word, word in topic.forward) for word in topic.dovish},
        }
    return terms, modifiers


def load_lexicon(path: str | os.PathLike[str] | None = None) -> Lexicon:
    """Read a word list from ``path``; without a path, the one that ships with cbdiff.

    The file has one section per topic, with the keys ``terms``, ``hawkish``
    and ``dovish``, and two optional sections: ``[settings]`` with ``window``
    and ``[neutral]`` with ``phrases``. A modifier written with ``>`` after
    it ("weigh on >") acts on what follows it only. Raises ``ValueError``,
    naming the file, when the list cannot be used.
    """
    if path is None:
        return _bundled()
    return _parse(Path(path).read_text(encoding="utf-8"), str(path))


@lru_cache(maxsize=1)
def _bundled() -> Lexicon:
    name = "lexicon.ini"
    return _parse(resources.files(__package__).joinpath(name).read_text(encoding="utf-8"), name)


def _parse(text: str, name: str) -> Lexicon:
    parser = configparser.ConfigParser(
        delimiters=("=",),
        comment_prefixes=("#",),
        inline_comment_prefixes=None,
        interpolation=None,
    )
    try:
        parser.read_string(text)
    except configparser.Error as error:
        raise ValueError(f"{name}: not a word list ({str(error).splitlines()[0]})") from None

    window = Lexicon.window
    neutral: tuple[str, ...] = ()
    topics: list[Topic] = []
    for section in parser.sections():
        keys = dict(parser.items(section))
        if section == "settings":
            _check_keys(keys, ("window",), section, name)
            if "window" in keys:
                window = _whole_number(keys["window"], name)
        elif section == "neutral":
            _check_keys(keys, ("phrases",), section, name)
            neutral = _unmarked(_entries(keys.get("phrases", "")), section, name)
        else:
            _check_keys(keys, _TOPIC_KEYS, section, name)
            terms = _unmarked(_entries(keys.get("terms", "")), section, name)
            hawkish, hawkish_forward = _marked(_entries(keys.get("hawkish", "")))
            dovish, dovish_forward = _marked(_entries(keys.get("dovish", "")))
            topic = Topic(section, terms, hawkish, dovish, hawkish_forward + dovish_forward)
            if not topic.terms:
                raise ValueError(f"{name}: [{section}] has no terms")
            if not (topic.hawkish or topic.dovish):
                raise ValueError(f"{name}: [{section}] has no modifiers")
            for word in topic.hawkish:
                if word in topic.dovish:
                    raise ValueError(f"{name}: [{section}] lists {word!r} as both hawkish and dovish")
            topics.append(topic)
    if not topics:
        raise ValueError(f"{name}: no topics, so there is nothing to count")

    # A phrase is looked up by its words, so two spellings of the same words clash too.
    listed: dict[tuple[str, ...], str] = {}
    for section, phrases in [("neutral", neutral), *((topic.name, topic.terms) for topic in topics)]:
        for phrase in phrases:
            words = tuple(_words(phrase))
            if words in listed:
                raise ValueError(f"{name}: {phrase!r} is listed in [{listed[words]}] and in [{section}]")
            listed[words] = section
    return Lexicon(tuple(topics), neutral, window)


def _check_keys(keys: dict[str, str], known: tuple[str, ...], section: str, name: str) -> None:
    for key in keys:
        if key not in known:
            raise ValueError(f"{name}: [{section}] has an unknown key {key!r} (known: {', '.join(known)})")


def _marked(entries: tuple[str, ...]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Modifiers without their ``>`` mark, and the ones that carried it."""
    words = [entry.rstrip("> ") for entry in entries]
    forward = [word for word, entry in zip(words, entries) if entry.endswith(">")]
    return tuple(dict.fromkeys(words)), tuple(dict.fromkeys(forward))


def _unmarked(entries: tuple[str, ...], section: str, name: str) -> tuple[str, ...]:
    for entry in entries:
        if entry.endswith(">"):
            raise ValueError(f"{name}: [{section}] marks {entry!r} with '>', which only a modifier can carry")
    return entries


def _whole_number(value: str, name: str) -> int:
    value = value.strip()
    if not (value.isascii() and value.isdigit()):
        raise ValueError(f"{name}: window must be a whole number of words, not {value!r}")
    return int(value)


def _entries(value: str) -> tuple[str, ...]:
    """The entries of a list, lower case and single-spaced, each one once, in the order written."""
    cleaned = (" ".join(entry.lower().split()) for entry in _SEPARATOR.split(value))
    return tuple(dict.fromkeys(entry for entry in cleaned if entry))
