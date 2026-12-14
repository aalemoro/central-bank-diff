"""Sentence splitting tuned for central-bank policy statements."""

from __future__ import annotations

import re

# Abbreviations that end in a period without ending a sentence.
_ABBREVIATIONS = frozenset(
    {
        "u.s.", "u.k.", "a.m.", "p.m.", "e.g.", "i.e.", "no.", "vs.",
        "mr.", "ms.", "mrs.", "dr.", "st.", "jr.", "sr.",
        "inc.", "corp.", "co.",
        "jan.", "feb.", "mar.", "apr.", "jun.", "jul.", "aug.",
        "sep.", "sept.", "oct.", "nov.", "dec.",
    }
)

# A candidate boundary: sentence punctuation, optional closing quotes or
# brackets, then whitespace.
_BOUNDARY = re.compile(r"[.!?][\"'”’)\]]*\s+")
_WHITESPACE = re.compile(r"\s+")
_INITIAL = re.compile(r"[A-Z]\.")
_OPENERS = "\"'“‘(["


def split_sentences(text: str) -> list[str]:
    """Split ``text`` into sentences.

    Whitespace is normalised first, so line wrapping in the source does not
    change the result. A period does not end a sentence when the next
    character is lower case, when it closes a known abbreviation
    ("U.S. Treasury securities"), or when it follows a single capital letter
    (the initial in "Jerome H. Powell").
    """
    text = _WHITESPACE.sub(" ", text).strip()
    if not text:
        return []

    sentences: list[str] = []
    start = 0
    for match in _BOUNDARY.finditer(text):
        end = match.end()
        if end >= len(text):
            break
        if text[end].islower():
            continue
        token = text[start : match.start() + 1].rsplit(" ", 1)[-1].lstrip(_OPENERS)
        if token.lower() in _ABBREVIATIONS or _INITIAL.fullmatch(token):
            continue
        sentences.append(text[start:end].strip())
        start = end
    tail = text[start:].strip()
    if tail:
        sentences.append(tail)
    return sentences
