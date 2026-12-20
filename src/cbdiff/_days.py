"""Days as the pages and the messages write them."""

from __future__ import annotations

import datetime as dt

from ._html import MONTHS

_MONTH_NAMES = {number: name.capitalize() for name, number in MONTHS.items()}


def day(date: dt.date) -> str:
    """9 December 2026."""
    return f"{date.day} {_MONTH_NAMES[date.month]} {date.year}"


def short_day(date: dt.date) -> str:
    """9 Dec 2026, for the places where a line has to stay short."""
    return f"{date.day} {_MONTH_NAMES[date.month][:3]} {date.year}"


def days(earlier: dt.date, later: dt.date) -> str:
    """Two days, leaving out of the first what it shares with the second."""
    if earlier.year != later.year:
        return f"{day(earlier)} to {day(later)}"
    if earlier.month != later.month:
        return f"{earlier.day} {_MONTH_NAMES[earlier.month]} to {day(later)}"
    return f"{earlier.day} to {day(later)}"
