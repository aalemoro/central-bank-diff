"""What every source provides: the meetings it lists and the text of a statement."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass


@dataclass(frozen=True)
class Meeting:
    """A meeting that has a statement: the day it was released and its page."""

    date: dt.date
    url: str


@dataclass(frozen=True)
class Statement:
    """The text of one statement, as paragraphs in the order they appear."""

    date: dt.date
    title: str
    paragraphs: tuple[str, ...]

    @property
    def text(self) -> str:
        """Plain text with a blank line between paragraphs."""
        return "\n\n".join(self.paragraphs)
