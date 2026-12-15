"""Helpers shared by the page parsers."""

from __future__ import annotations

import re

_WHITESPACE = re.compile(r"\s+")

MONTHS = {
    name: number
    for number, name in enumerate(
        (
            "january", "february", "march", "april", "may", "june", "july",
            "august", "september", "october", "november", "december",
        ),
        start=1,
    )
}


def clean(text: str) -> str:
    """Collapse runs of whitespace, non-breaking spaces included, and trim the ends."""
    return _WHITESPACE.sub(" ", text).strip()
