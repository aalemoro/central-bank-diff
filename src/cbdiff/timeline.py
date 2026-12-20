"""How much of a statement changed against the one before it, in figures.

Two measures that answer different questions. The share of new words comes
from the aligned comparison and follows the order of the text: a sentence
that moves counts as gone in one place and new in another. The cosine
similarity compares how often each word occurs and ignores order altogether.
"""

from __future__ import annotations

import math
import string
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from .diff import Change, diff_words

# Dropped from both ends of a word before it is counted: ASCII punctuation
# and the typographic quotes, dashes and ellipsis of the statements.
_EDGES = string.punctuation + "“”‘’«»–—…"


@dataclass(frozen=True)
class Turnover:
    """One statement set against the one before it.

    The first four fields count sentences by what happened to them. The
    next three count words: ``words_kept`` stand in both statements at the
    same place of the alignment, ``words_added`` only in the later one and
    ``words_removed`` only in the earlier one. ``cosine`` is the cosine
    similarity of the two statements' word counts.
    """

    unchanged: int
    modified: int
    added: int
    removed: int
    words_kept: int
    words_added: int
    words_removed: int
    cosine: float

    @property
    def words_before(self) -> int:
        """The length of the earlier statement, in words."""
        return self.words_kept + self.words_removed

    @property
    def words_after(self) -> int:
        """The length of the later statement, in words."""
        return self.words_kept + self.words_added

    @property
    def new(self) -> float | None:
        """The share of the later statement's words that the earlier one did not have; ``None`` if it has no words."""
        return self.words_added / self.words_after if self.words_after else None


def measure_turnover(changes: Iterable[Change]) -> Turnover:
    """Sum up a comparison, as returned by ``diff_statements``.

    Words are what spaces separate, as in the word-level marks: an unchanged
    sentence keeps all of its words, an added or a removed one gives all of
    them, and a modified sentence gives only the words that came or went.
    """
    changes = list(changes)
    sentences = Counter(change.kind for change in changes)
    words = Counter()
    for change in changes:
        if change.kind == "modified":
            for span in diff_words(change.before, change.after):
                words[span.kind] += len(span.text.split())
        elif change.kind == "unchanged":
            words["unchanged"] += len(change.before.split())
        elif change.kind == "added":
            words["added"] += len(change.after.split())
        else:
            words["removed"] += len(change.before.split())
    earlier = " ".join(change.before for change in changes if change.before is not None)
    later = " ".join(change.after for change in changes if change.after is not None)
    return Turnover(
        unchanged=sentences["unchanged"],
        modified=sentences["modified"],
        added=sentences["added"],
        removed=sentences["removed"],
        words_kept=words["unchanged"],
        words_added=words["added"],
        words_removed=words["removed"],
        cosine=cosine_similarity(earlier, later),
    )


def mean_turnover(turnovers: Iterable[Turnover]) -> tuple[float | None, float | None]:
    """The mean share of new words and the mean cosine of several comparisons.

    The share is averaged over the statements that have words, and is
    ``None`` when none has; both are ``None`` without comparisons.
    """
    turnovers = list(turnovers)
    shares = [turnover.new for turnover in turnovers if turnover.new is not None]
    return (
        sum(shares) / len(shares) if shares else None,
        sum(turnover.cosine for turnover in turnovers) / len(turnovers) if turnovers else None,
    )


def cosine_similarity(a: str, b: str) -> float:
    """Cosine similarity of the word counts of two texts, in [0, 1].

    Words are lower-cased and lose the punctuation at their ends; nothing
    else is done to them: no stop words, no stemming, no weights. The order
    of the words does not matter. 0.0 when either text has no words.
    """
    counts_a, counts_b = _word_counts(a), _word_counts(b)
    if not counts_a or not counts_b:
        return 0.0
    dot = sum(count * counts_b[word] for word, count in counts_a.items())
    norms = sum(count * count for count in counts_a.values()) * sum(count * count for count in counts_b.values())
    return dot / math.sqrt(norms)


def _word_counts(text: str) -> Counter[str]:
    words = (word.strip(_EDGES).lower() for word in text.split())
    return Counter(word for word in words if word)
