"""A site of static pages: every statement of each publisher set against the one before it.

``build_site`` writes a front page with the latest comparison of each
publisher, and for each publisher a timeline and a page for every pair of
consecutive statements. The pages link to each other with relative
addresses and load nothing, so the directory can be opened from disk or
served from anywhere.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from ._days import day, days, short_day
from .diff import Change, diff_statements
from .report import Series, Side, Step, render_html, render_index_html, render_timeline_html
from .statement import Meeting
from .tone import Lexicon

HEADING = "What changed in the latest statements of the Fed and the ECB"
INTRO = (
    "Each new statement of the Federal Open Market Committee and each monetary policy decision of the "
    "European Central Bank, set against the one before it sentence by sentence."
)


@dataclass(frozen=True)
class Publisher:
    """The statements of one central bank, as a site shows them.

    ``slug`` names its directory. ``name`` is the bank, ``title`` its
    statements as a heading and ``one`` a single statement in running text;
    ``credit`` is who is credited for the text. ``texts`` holds the text of
    each of ``meetings``, oldest first.
    """

    slug: str
    name: str
    title: str
    one: str
    credit: str
    meetings: Sequence[Meeting]
    texts: Sequence[str]


def build_site(
    out_dir: str | os.PathLike[str],
    publishers: Sequence[Publisher],
    *,
    threshold: float = 0.6,
    lexicon: Lexicon | None = None,
    word_list: str | None = None,
) -> list[Path]:
    """Write the site under ``out_dir`` and return its pages, the front page first.

    Each publisher needs at least two statements. Pages are replaced when
    they exist; nothing else in ``out_dir`` is touched. The same statements
    always give the same files.
    """
    out_dir = Path(out_dir)
    pages: dict[Path, str] = {}
    front: list[Series] = []
    for publisher in publishers:
        if len(publisher.meetings) < 2:
            raise ValueError(f"a site needs two {publisher.title} to compare, and has {len(publisher.meetings)}")
        pairs = [
            (before, after, diff_statements(earlier, later, threshold=threshold))
            for before, after, earlier, later in zip(
                publisher.meetings, publisher.meetings[1:], publisher.texts, publisher.texts[1:]
            )
        ]
        folder = Path(publisher.slug)
        home = ("cbdiff", "../index.html")
        for index, (before, after, changes) in enumerate(pairs):
            previous = pairs[index - 1][1] if index else None
            following = pairs[index + 1][1] if index + 1 < len(pairs) else None
            pages[folder / _page(after)] = render_html(
                changes,
                title=f"{publisher.title}, {days(before.date, after.date)}",
                before=Side(day(before.date), before.url),
                after=Side(day(after.date), after.url),
                threshold=threshold,
                credit=publisher.credit,
                lexicon=lexicon,
                word_list=word_list,
                trail=[home, (publisher.title, "index.html")],
                earlier=None if previous is None else (f"Earlier: {day(previous.date)}", _page(previous)),
                later=None if following is None else (f"Later: {day(following.date)}", _page(following)),
            )
        first, last = publisher.meetings[0], publisher.meetings[-1]
        pages[folder / "index.html"] = render_timeline_html(
            _steps(pairs, ""),
            title=f"Timeline of {publisher.title}, {days(first.date, last.date)}",
            threshold=threshold,
            credit=publisher.credit,
            lexicon=lexicon,
            word_list=word_list,
            trail=[home],
        )
        front.append(
            Series(
                name=publisher.name,
                one=publisher.one,
                steps=_steps(pairs, f"{publisher.slug}/"),
                timeline=f"{publisher.slug}/index.html",
            )
        )
    index = render_index_html(
        front,
        title=f"cbdiff: {HEADING[0].lower()}{HEADING[1:]}",
        heading=HEADING,
        intro=INTRO,
        threshold=threshold,
        lexicon=lexicon,
        word_list=word_list,
    )
    written = []
    for path, html in {Path("index.html"): index, **pages}.items():
        target = out_dir / path
        target.parent.mkdir(parents=True, exist_ok=True)
        # The same bytes on every system: UTF-8, as the pages declare, and Unix line ends.
        target.write_text(html, encoding="utf-8", newline="\n")
        written.append(target)
    return written


def _page(meeting: Meeting) -> str:
    """The file of the comparison that ends with the statement of ``meeting``."""
    return f"{meeting.date.isoformat()}.html"


def _steps(pairs: Sequence[tuple[Meeting, Meeting, list[Change]]], folder: str) -> list[Step]:
    """The pairs as the lines of a timeline that lead to their pages under ``folder``."""
    return [
        Step(
            before=Side(day(before.date), before.url),
            after=Side(day(after.date), after.url),
            changes=changes,
            label=short_day(after.date),
            href=f"{folder}{_page(after)}",
        )
        for before, after, changes in pairs
    ]
