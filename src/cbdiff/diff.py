"""Order-preserving alignment of two statements, sentence by sentence."""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal

from .sentences import split_sentences

Kind = Literal["unchanged", "modified", "added", "removed"]
WordKind = Literal["unchanged", "added", "removed"]


@dataclass(frozen=True)
class Change:
    """One aligned unit of the comparison.

    ``before`` is ``None`` for an added sentence and ``after`` is ``None`` for
    a removed one. ``similarity`` is 1.0 for unchanged sentences, 0.0 for
    added or removed ones, and the word-level similarity of the pair otherwise.
    """

    kind: Kind
    before: str | None
    after: str | None
    similarity: float


@dataclass(frozen=True)
class Span:
    """Consecutive words of a sentence that share the same fate."""

    kind: WordKind
    text: str


def similarity(a: str, b: str) -> float:
    """Word-level similarity in [0, 1], ignoring case."""
    return SequenceMatcher(None, a.lower().split(), b.lower().split(), autojunk=False).ratio()


def diff_statements(before: str, after: str, *, threshold: float = 0.6) -> list[Change]:
    """Align ``before`` and ``after`` and label every sentence.

    Identical sentences are ``unchanged``. Inside a rewritten passage, two
    sentences are paired as ``modified`` when their word-level similarity is
    at least ``threshold``; the rest are ``removed`` or ``added``. The order
    of both statements is preserved, so reading the ``before`` values in
    sequence gives back the earlier statement, and likewise for ``after``.
    """
    if not 0.0 < threshold <= 1.0:
        raise ValueError("threshold must be greater than 0 and at most 1")

    old = split_sentences(before)
    new = split_sentences(after)
    changes: list[Change] = []
    matcher = SequenceMatcher(None, old, new, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            changes.extend(Change("unchanged", s, s, 1.0) for s in old[i1:i2])
        elif tag == "delete":
            changes.extend(Change("removed", s, None, 0.0) for s in old[i1:i2])
        elif tag == "insert":
            changes.extend(Change("added", None, s, 0.0) for s in new[j1:j2])
        else:
            changes.extend(_align_block(old[i1:i2], new[j1:j2], threshold))
    return changes


def diff_words(before: str, after: str) -> list[Span]:
    """What changed between two versions of a sentence, word by word.

    Words are compared as written, so a change of case or punctuation shows.
    Reading the ``unchanged`` and ``removed`` spans in order gives back
    ``before``, and the ``unchanged`` and ``added`` ones give back ``after``,
    up to spacing.
    """
    old, new = before.split(), after.split()
    spans: list[Span] = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == "equal":
            spans.append(Span("unchanged", " ".join(old[i1:i2])))
            continue
        if i1 < i2:
            spans.append(Span("removed", " ".join(old[i1:i2])))
        if j1 < j2:
            spans.append(Span("added", " ".join(new[j1:j2])))
    return spans


def _align_block(old: list[str], new: list[str], threshold: float) -> list[Change]:
    """Pair up the sentences of a rewritten passage.

    Chooses, among all order-preserving pairings whose members are at least
    ``threshold`` similar, the one with the highest total similarity.
    """
    n, m = len(old), len(new)
    sim = [[similarity(a, b) for b in new] for a in old]

    # best[i][j] is the highest total similarity when aligning old[i:] with new[j:].
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            score = max(best[i + 1][j], best[i][j + 1])
            if sim[i][j] >= threshold:
                score = max(score, sim[i][j] + best[i + 1][j + 1])
            best[i][j] = score

    out: list[Change] = []
    i = j = 0
    while i < n and j < m:
        if sim[i][j] >= threshold and best[i][j] == sim[i][j] + best[i + 1][j + 1]:
            kind: Kind = "unchanged" if old[i] == new[j] else "modified"
            out.append(Change(kind, old[i], new[j], sim[i][j]))
            i += 1
            j += 1
        elif best[i][j] == best[i + 1][j]:
            out.append(Change("removed", old[i], None, 0.0))
            i += 1
        else:
            out.append(Change("added", None, new[j], 0.0))
            j += 1
    out.extend(Change("removed", s, None, 0.0) for s in old[i:])
    out.extend(Change("added", None, s, 0.0) for s in new[j:])
    return out
