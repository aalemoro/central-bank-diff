"""Command-line interface.

``cbdiff BEFORE AFTER`` compares two local text files. ``cbdiff fomc`` and
``cbdiff ecb`` compare statements downloaded from the Federal Reserve and
from the European Central Bank. With ``--tone`` each of them also counts the
hawkish and dovish phrases of the two statements, and with ``--html FILE``
each writes the comparison as a web page. ``cbdiff fomc --timeline`` and
``cbdiff ecb --timeline`` set every statement against the one before it.
``cbdiff site DIR`` writes all of it as a site of static pages.
"""

from __future__ import annotations

import argparse
import datetime as dt
import errno
import json
import os
import re
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

from . import __version__, ecb, fomc
from ._days import day as _day
from ._days import days as _days
from ._days import short_day as _short_day
from .diff import Change, diff_statements, diff_words
from .fetch import FetchError, Fetcher, default_cache_dir
from .report import Side, Step, render_html, render_timeline_html
from .site import Publisher, build_site
from .statement import Meeting, Statement
from .timeline import Turnover, mean_turnover, measure_turnover
from .tone import Lexicon, Phrase, Tone, compare_tone, load_lexicon, net_figure, tone_table

_KINDS = ("unchanged", "modified", "added", "removed")
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_YEAR = re.compile(r"\d{4}")
_RED, _GREEN, _RESET = "\x1b[31m", "\x1b[32m", "\x1b[0m"
# How a phrase is marked in the list under the tone table, and its colour.
_PHRASE_MARKS = {"unchanged": (" ", ""), "removed": ("-", _RED), "added": ("+", _GREEN)}


class _Calendar(Protocol):
    """What a source lists, one year at a time."""

    def years(self) -> list[int]: ...

    def year(self, year: int) -> list[Meeting]: ...


@dataclass(frozen=True)
class _Source:
    """What differs between the commands that download statements."""

    command: str
    site: str
    bank: str  # heads its part of a site
    publisher: str  # who is credited for the text
    title: str  # heads the comparison
    one: str  # a single statement, in messages
    many: str
    listed: str  # where the statements are listed, in messages
    address: str  # the page named when nothing is listed
    delay: float  # seconds between two downloads
    list_years: int | None  # years shown by --list, counted from the latest; None for all
    all_listed: str  # the command that lists everything
    calendar: Callable[[Fetcher], _Calendar]
    parse: Callable[[str], Statement]


_SOURCES = {
    "fomc": _Source(
        command="fomc",
        site="federalreserve.gov",
        bank="Federal Reserve",
        publisher="Board of Governors of the Federal Reserve System",
        title="FOMC statements",
        one="FOMC statement",
        many="statements",
        listed="on the Federal Reserve's calendar page",
        address=fomc.CALENDAR_URL,
        delay=1.0,
        list_years=None,
        all_listed="cbdiff fomc --list",
        calendar=fomc.Calendar,
        parse=fomc.parse_statement,
    ),
    "ecb": _Source(
        command="ecb",
        site="ecb.europa.eu",
        bank="European Central Bank",
        publisher="European Central Bank",
        title="ECB monetary policy decisions",
        one="ECB monetary policy decision",
        many="decisions",
        listed="in the ECB's yearly lists",
        address=ecb.INDEX_URL,
        delay=ecb.REQUEST_DELAY,
        list_years=2,
        all_listed=f"cbdiff ecb --list --since {ecb.FIRST_YEAR}",
        calendar=ecb.Calendar,
        parse=ecb.parse_statement,
    ),
}


def render(changes: list[Change], *, color: bool = False) -> str:
    """Plain-text view: one sentence per line, prefixed by what happened to it.

    Inside a modified sentence the words that went are marked ``[-...-]`` in
    the earlier version and the words that came ``{+...+}`` in the later one,
    the marks of ``git diff --word-diff``. With ``color``, what was removed is
    also painted red and what was added green.
    """
    red, green = (_RED, _GREEN) if color else ("", "")
    reset = _RESET if color else ""
    lines: list[str] = []
    for change in changes:
        if change.kind == "modified":
            spans = diff_words(change.before, change.after)
            earlier = [
                f"{red}[-{span.text}-]{reset}" if span.kind == "removed" else span.text
                for span in spans
                if span.kind != "added"
            ]
            later = [
                f"{green}{{+{span.text}+}}{reset}" if span.kind == "added" else span.text
                for span in spans
                if span.kind != "removed"
            ]
            lines.append("~ " + " ".join(earlier))
            lines.append("  -> " + " ".join(later))
        elif change.kind == "removed":
            lines.append(f"{red}- {change.before}{reset}")
        elif change.kind == "added":
            lines.append(f"{green}+ {change.after}{reset}")
        else:
            lines.append(f"  {change.before}")
    counts = {kind: sum(change.kind == kind for change in changes) for kind in _KINDS}
    lines.append("")
    lines.append(", ".join(f"{counts[kind]} {kind}" for kind in _KINDS))
    return "\n".join(lines)


def render_tone(
    labels: tuple[str, str], before: Tone, after: Tone, phrases: list[Phrase], *, color: bool = False
) -> str:
    """The tone of two statements as a small table, then the phrases behind it.

    ``net`` is (hawkish - dovish) / (hawkish + dovish), and ``n/a`` for a
    statement without phrases. The phrases carry the marks of the sentences:
    ``-`` for one that only the earlier statement has, ``+`` for one that
    only the later has. With ``color`` those are also painted red and green.
    """
    rows = [("Tone", "hawkish", "dovish", "net"), *tone_table(labels, before, after)]
    width = max(len(label) for label, *_ in rows)
    lines = [f"{label:<{width}}{hawkish:>9}{dovish:>8}{net:>7}" for label, hawkish, dovish, net in rows]
    if phrases:
        lines.append("")
        topic_width = max(len(phrase.hit.topic) for phrase in phrases)
        for phrase in phrases:
            mark, paint = _PHRASE_MARKS[phrase.kind]
            hit = phrase.hit
            line = f"{mark} {hit.direction:<7}  {hit.topic:<{topic_width}}  {hit.phrase}"
            lines.append(f"{paint}{line}{_RESET}" if color and paint else line)
    return "\n".join(lines)


def render_timeline(
    title: str, steps: list[tuple[Meeting, Meeting, Turnover]], tones: list[Tone] | None = None
) -> str:
    """One line for each statement after the first: how it differs from the one before it.

    Sentences are counted by what happened to them. ``total`` is the length
    of the statement in words, ``new`` the words the one before did not have
    and ``gone`` the words of the one before that are no longer there;
    ``share new`` is ``new`` over ``total``. The last line averages the rows.
    With ``tones``, one for the statement of each line, a last column gives
    its net tone.
    """
    columns = ("unchanged", "modified", "added", "removed", "total", "new", "gone", "share new", "cosine")
    rows = [
        (
            str(turnover.unchanged),
            str(turnover.modified),
            str(turnover.added),
            str(turnover.removed),
            str(turnover.words_after),
            str(turnover.words_added),
            str(turnover.words_removed),
            "n/a" if turnover.new is None else f"{turnover.new:.1%}",
            f"{turnover.cosine:.3f}",
        )
        for _, _, turnover in steps
    ]
    if tones is not None:
        columns += ("tone",)
        rows = [(*row, net_figure(tone.net)) for row, tone in zip(rows, tones)]
    widths = [max(len(label), *(len(row[index]) for row in rows)) for index, label in enumerate(columns)]
    date_width = len("2026-12-09")

    def line(first: str, cells: tuple[str, ...]) -> str:
        return f"{first:<{date_width}}" + "".join(f"  {cell:>{width}}" for cell, width in zip(cells, widths))

    header = line("released", columns)
    # The two groups of columns are named above their first label.
    groups = " " * header.index("unchanged") + "sentences"
    groups = f"{groups:<{header.index('total')}}words"
    lines = [f"{title}: each one set against the one before it, starting from {steps[0][0].date}", "", groups, header]
    lines += [line(after.date.isoformat(), row) for (_, after, _), row in zip(steps, rows)]
    share, cosine = mean_turnover(turnover for _, _, turnover in steps)
    count = f"{len(steps)} comparisons: on average " if len(steps) > 1 else "1 comparison: "
    new = "" if share is None else f"{share:.1%} of the words are new, and "
    lines += ["", f"{count}{new}the cosine is {cosine:.3f}"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else list(argv)
    if arguments and arguments[0] in _SOURCES:
        return _statements(_SOURCES[arguments[0]], arguments[1:])
    if arguments and arguments[0] == "site":
        return _site(arguments[1:])
    return _files(arguments)


def _files(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="cbdiff",
        description="Sentence-level diff between two central-bank policy statements.",
        epilog=(
            "To compare statements straight from the Federal Reserve or the ECB, "
            "see `cbdiff fomc --help` and `cbdiff ecb --help`; for all of them as a site of "
            "static pages, `cbdiff site --help`."
        ),
    )
    parser.add_argument("before", type=Path, help="earlier statement (plain-text file)")
    parser.add_argument("after", type=Path, help="later statement (plain-text file)")
    _add_diff_options(parser)
    parser.add_argument("--version", action="version", version=f"cbdiff {__version__}")
    args = parser.parse_args(arguments)
    lexicon = _word_list(parser, args)

    try:
        before = args.before.read_text(encoding="utf-8")
        after = args.after.read_text(encoding="utf-8")
        changes = diff_statements(before, after, threshold=args.threshold)
    except (OSError, ValueError) as error:
        parser.exit(2, f"cbdiff: {error}\n")

    result: object = [_as_json(change) for change in changes]
    if lexicon is not None:
        # With the tone there are two things to print, so the list gets a name.
        result = {"changes": result}
    page = {
        "title": f"{args.before.name} and {args.after.name}",
        "before": Side(args.before.name, str(args.before)),
        "after": Side(args.after.name, str(args.after)),
    }
    _report(parser, args, changes, lexicon, ("before", "after"), result, page)
    return 0


def _statements(source: _Source, arguments: list[str]) -> int:
    scope = "" if source.list_years is None else f": the latest {source.list_years} years, or from --since on"
    parser = argparse.ArgumentParser(
        prog=f"cbdiff {source.command}",
        description=(
            f"Sentence-level diff between {source.title} published on {source.site}. "
            f"Without a date, the latest {source.one} is compared with the one before it."
        ),
    )
    parser.add_argument(
        "dates",
        nargs="*",
        type=_date,
        metavar="DATE",
        help=(
            f"release day of an {source.one}, as YYYY-MM-DD. One date compares it "
            "with the one before it; two dates compare those two"
        ),
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help=f"list the {source.many} {source.listed}{scope}")
    mode.add_argument(
        "--timeline",
        action="store_true",
        help=(
            f"set each of the {source.many} that --list shows against the one before it: sentences unchanged, "
            "modified, added and removed, words new and gone, and the cosine similarity of the two texts. "
            "With --tone, the net tone of each one too; with --html FILE, as a page that draws every line"
        ),
    )
    parser.add_argument(
        "--since",
        type=_since,
        metavar="YEAR|DATE",
        help="with --list or --timeline: where to start, a year as YYYY or a day as YYYY-MM-DD",
    )
    _add_diff_options(parser)
    _add_cache_options(parser)
    args = parser.parse_args(arguments)
    if len(args.dates) > 2:
        parser.error("at most two dates")
    if args.list and args.dates:
        parser.error("--list takes no dates")
    if args.timeline and args.dates:
        parser.error("--timeline takes no dates: --since says where it starts")
    if args.since is not None and not (args.list or args.timeline):
        parser.error("--since goes with --list or --timeline")
    if args.tone and args.list:
        parser.error("--tone goes with a comparison or with --timeline, not with --list")
    if args.html is not None and args.list:
        parser.error("--html goes with a comparison or with --timeline, not with --list")
    lexicon = _word_list(parser, args)

    pages = _fetcher(args, source)
    try:
        calendar = source.calendar(pages)
        if args.list:
            meetings = _listed(source, calendar, args.since)
            if args.json:
                _emit(_to_json([_describe(meeting) for meeting in meetings]))
            else:
                _emit("\n".join(f"{meeting.date}  {meeting.url}" for meeting in meetings))
            return 0
        if args.timeline:
            pairs = _pairs(source, pages, _listed(source, calendar, args.since), args.since, args.threshold)
        else:
            before, after = _select(source, calendar, args.dates)
            changes = diff_statements(
                _text(source, pages, before), _text(source, pages, after), threshold=args.threshold
            )
    except (FetchError, ValueError) as error:
        parser.exit(2, f"cbdiff: {error}\n")

    if args.timeline:
        _timeline(parser, args, source, pairs, lexicon)
        return 0
    result = {
        "before": _describe(before),
        "after": _describe(after),
        "changes": [_as_json(change) for change in changes],
    }
    header = [
        f"{source.title}: {before.date} -> {after.date}",
        f"before: {before.url}",
        f"after:  {after.url}",
        "",
    ]
    labels = (before.date.isoformat(), after.date.isoformat())
    page = {
        "title": f"{source.title}, {_days(before.date, after.date)}",
        "before": Side(_day(before.date), before.url),
        "after": Side(_day(after.date), after.url),
        "credit": source.publisher,
    }
    _report(parser, args, changes, lexicon, labels, result, page, header="\n".join(header) + "\n")
    return 0


def _timeline(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
    source: _Source,
    pairs: list[tuple[Meeting, Meeting, list[Change]]],
    lexicon: Lexicon | None,
) -> None:
    """Print a timeline as a table or as JSON, or write it as a page, with the tone of each statement when asked."""
    if args.html is not None:
        html = render_timeline_html(
            [
                Step(Side(_day(before.date), before.url), Side(_day(after.date), after.url), changes, _short_day(after.date))
                for before, after, changes in pairs
            ],
            title=f"Timeline of {source.title}, {_days(pairs[0][0].date, pairs[-1][1].date)}",
            threshold=args.threshold,
            credit=source.publisher,
            lexicon=lexicon,
            word_list=None if args.lexicon is None else str(args.lexicon),
        )
        _write(parser, args.html, html)
        return
    steps = [(before, after, measure_turnover(changes)) for before, after, changes in pairs]
    tones = None if lexicon is None else [compare_tone(changes, lexicon)[1] for _, _, changes in pairs]
    if args.json:
        described = [_step_as_json(*step) for step in steps]
        for step, tone in zip(described, tones or []):
            step["tone"] = {"hawkish": tone.hawkish, "dovish": tone.dovish, "net": tone.net}
        _emit(_to_json(described))
    else:
        _emit(render_timeline(source.title, steps, tones))


def _write(parser: argparse.ArgumentParser, path: Path, html: str) -> None:
    """Write a page and say where it is."""
    try:
        # The same bytes on every system: UTF-8, as the page declares, and Unix line ends.
        path.write_text(html, encoding="utf-8", newline="\n")
    except OSError as error:
        parser.exit(2, f"cbdiff: {error}\n")
    _emit(f"wrote {path}")


def _report(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
    changes: list[Change],
    lexicon: Lexicon | None,
    labels: tuple[str, str],
    result: object,
    page: dict[str, object],
    *,
    header: str = "",
) -> None:
    """Print a comparison as text or as JSON, or write it as a page, with its tone when a word list is given.

    ``result`` is the JSON form of the comparison and ``labels`` name the two
    statements in the printed tone table. ``page`` holds what the HTML report
    needs besides: its title, the two texts and whom to credit.
    """
    if args.html is not None:
        html = render_html(
            changes,
            threshold=args.threshold,
            lexicon=lexicon,
            word_list=None if args.lexicon is None else str(args.lexicon),
            **page,
        )
        _write(parser, args.html, html)
        return
    tone = compare_tone(changes, lexicon) if lexicon is not None else None
    if args.json:
        if tone is not None:
            result["tone"] = _tone_as_json(tone[0], tone[1])
        _emit(_to_json(result))
        return
    color = _use_color(args.color)
    output = header + render(changes, color=color)
    if tone is not None:
        output += "\n\n" + render_tone(labels, *tone, color=color)
    _emit(output)


def _site(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="cbdiff site",
        description=(
            "Write a site of static pages under DIR: a front page with the latest FOMC statement and the latest "
            "ECB monetary policy decision set against the ones before them, and for each bank a timeline and a "
            "page for every pair of consecutive statements, with their tone. The pages load nothing and link to "
            "each other, so DIR/index.html opens from disk."
        ),
    )
    parser.add_argument("directory", type=Path, metavar="DIR", help="where the pages are written; made if missing")
    parser.add_argument(
        "--since",
        type=_since,
        metavar="YEAR|DATE",
        help=(
            "the first statement of each bank, a year as YYYY or a day as YYYY-MM-DD "
            "(default: what `cbdiff fomc --list` and `cbdiff ecb --list` show)"
        ),
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.6,
        help="minimum word similarity for two sentences to count as one modified sentence (default: 0.6)",
    )
    parser.add_argument(
        "--lexicon",
        type=Path,
        metavar="FILE",
        help="count the tone with the word list in FILE instead of the built-in one",
    )
    _add_cache_options(parser)
    args = parser.parse_args(arguments)
    try:
        lexicon = load_lexicon(args.lexicon)
        publishers = []
        for source in _SOURCES.values():
            pages = _fetcher(args, source)
            meetings = _listed(source, source.calendar(pages), args.since)
            if not meetings:
                raise _nothing_found(source)
            publishers.append(
                Publisher(
                    slug=source.command,
                    name=source.bank,
                    title=source.title,
                    one=source.one,
                    credit=source.publisher,
                    meetings=meetings,
                    texts=[_text(source, pages, meeting) for meeting in meetings],
                )
            )
        written = build_site(
            args.directory,
            publishers,
            threshold=args.threshold,
            lexicon=lexicon,
            word_list=None if args.lexicon is None else str(args.lexicon),
        )
    except (FetchError, OSError, ValueError) as error:
        parser.exit(2, f"cbdiff: {error}\n")
    lines = []
    for publisher in publishers:
        pairs = len(publisher.meetings) - 1
        latest = _days(publisher.meetings[-2].date, publisher.meetings[-1].date)
        lines.append(
            f"{publisher.title}: 1 comparison, {latest}"
            if pairs == 1
            else f"{publisher.title}: {pairs} comparisons, the latest {latest}"
        )
    _emit("\n".join([*lines, f"wrote {len(written)} pages, starting from {written[0]}"]))
    return 0


def _add_cache_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--cache-dir",
        type=Path,
        help="where downloaded pages are kept (default: $CBDIFF_CACHE_DIR, $XDG_CACHE_HOME/cbdiff or ~/.cache/cbdiff)",
    )
    network = parser.add_mutually_exclusive_group()
    network.add_argument("--offline", action="store_true", help="use only pages that are already in the cache")
    network.add_argument("--refresh", action="store_true", help="download pages again even when they are cached")


def _fetcher(args: argparse.Namespace, source: _Source) -> Fetcher:
    return Fetcher(
        args.cache_dir or default_cache_dir(),
        offline=args.offline,
        refresh=args.refresh,
        delay=source.delay,
        report=_announce if sys.stderr.isatty() else None,
    )


def _add_diff_options(parser: argparse.ArgumentParser) -> None:
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="print the result as JSON")
    output.add_argument(
        "--html",
        type=Path,
        metavar="FILE",
        help="write the result to FILE as a web page that needs nothing else, and print only where it is",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.6,
        help="minimum word similarity for two sentences to count as one modified sentence (default: 0.6)",
    )
    parser.add_argument(
        "--color",
        choices=("auto", "always", "never"),
        default="auto",
        help="paint removed text red and added text green: auto (the default) does it on a terminal only",
    )
    parser.add_argument(
        "--tone",
        action="store_true",
        help=(
            "after the comparison, count the hawkish and dovish phrases of both statements and list them; "
            "with --timeline, give the net tone of each statement"
        ),
    )
    parser.add_argument(
        "--lexicon",
        type=Path,
        metavar="FILE",
        help="with --tone: count with the word list in FILE instead of the built-in one",
    )


def _word_list(parser: argparse.ArgumentParser, args: argparse.Namespace) -> Lexicon | None:
    """The word list to count with, or ``None`` when no tone is asked for.

    Read before anything is downloaded, so that a list that cannot be used
    ends the command at once.
    """
    if args.lexicon is not None and not args.tone:
        parser.error("--lexicon goes with --tone")
    if not args.tone:
        return None
    try:
        return load_lexicon(args.lexicon)
    except (OSError, ValueError) as error:
        parser.exit(2, f"cbdiff: {error}\n")


def _date(text: str) -> dt.date:
    try:
        if not _ISO_DATE.fullmatch(text):
            raise ValueError
        return dt.date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a date: {text!r} (use YYYY-MM-DD)") from None


def _since(text: str) -> int | dt.date:
    """Where a list or a timeline starts: a year, or a day."""
    if _YEAR.fullmatch(text):
        return int(text)
    try:
        return _date(text)
    except argparse.ArgumentTypeError:
        raise argparse.ArgumentTypeError(f"not a year or a day: {text!r} (use YYYY or YYYY-MM-DD)") from None


def _listed(source: _Source, calendar: _Calendar, since: int | dt.date | None) -> list[Meeting]:
    """What ``--list`` shows: the statements from ``since`` on, a year or a day, oldest first."""
    years = calendar.years()
    if not years:
        raise _nothing_found(source)
    if since is None:
        start = dt.date(years[0] if source.list_years is None else years[-1] - source.list_years + 1, 1, 1)
    else:
        start = dt.date(since, 1, 1) if isinstance(since, int) else since
    meetings = [
        meeting for year in years if year >= start.year for meeting in calendar.year(year) if meeting.date >= start
    ]
    if not meetings and since is not None:
        latest = _latest(calendar, 1)
        if latest:
            raise ValueError(f"no {source.one} from {since} on (the latest: {latest[0].date})")
    return meetings


def _pairs(
    source: _Source, pages: Fetcher, meetings: list[Meeting], since: int | dt.date | None, threshold: float
) -> list[tuple[Meeting, Meeting, list[Change]]]:
    """Each of ``meetings`` after the first with the one before it and the comparison of the two."""
    if not meetings:
        raise _nothing_found(source)
    if len(meetings) < 2:
        scope = source.listed if since is None else f"from {since} on"
        raise ValueError(
            f"{meetings[0].date} is the only {source.one} {scope}; a timeline needs two. "
            "An earlier --since gives it something to be set against"
        )
    texts = [_text(source, pages, meeting) for meeting in meetings]
    return [
        (before, after, diff_statements(earlier, later, threshold=threshold))
        for before, after, earlier, later in zip(meetings, meetings[1:], texts, texts[1:])
    ]


def _select(source: _Source, calendar: _Calendar, dates: list[dt.date]) -> tuple[Meeting, Meeting]:
    """The two statements to compare, earlier one first."""
    if len(dates) == 2:
        if dates[0] == dates[1]:
            raise ValueError("two different dates are needed")
        earlier, later = sorted(dates)
        return _on(source, calendar, earlier), _on(source, calendar, later)

    if dates:
        pair = _latest(calendar, 2, until=dates[0])
        if not pair or pair[-1].date != dates[0]:
            raise _no_statement(source, calendar, dates[0])
    else:
        pair = _latest(calendar, 2)
        if not pair:
            raise _nothing_found(source)
    if len(pair) < 2:
        raise ValueError(
            f"{pair[0].date} is the earliest {source.one} {source.listed}; "
            "there is nothing before it to compare with"
        )
    return pair[0], pair[1]


def _latest(calendar: _Calendar, count: int, *, until: dt.date | None = None) -> list[Meeting]:
    """The ``count`` latest statements, oldest first; with ``until``, those released by that day.

    Years are read from the latest backwards and only as far as needed.
    """
    found: list[Meeting] = []
    for year in reversed(calendar.years()):
        if until is not None and year > until.year:
            continue
        found = [meeting for meeting in calendar.year(year) if until is None or meeting.date <= until] + found
        if len(found) >= count:
            break
    return found[-count:]


def _first_after(calendar: _Calendar, date: dt.date) -> Meeting | None:
    for year in calendar.years():
        if year < date.year:
            continue
        for meeting in calendar.year(year):
            if meeting.date > date:
                return meeting
    return None


def _on(source: _Source, calendar: _Calendar, date: dt.date) -> Meeting:
    for meeting in calendar.year(date.year):
        if meeting.date == date:
            return meeting
    raise _no_statement(source, calendar, date)


def _no_statement(source: _Source, calendar: _Calendar, date: dt.date) -> ValueError:
    after = _first_after(calendar, date)
    neighbours = _latest(calendar, 1, until=date) + ([after] if after is not None else [])
    if not neighbours:
        return _nothing_found(source)
    closest = min(neighbours, key=lambda meeting: abs((meeting.date - date).days))
    return ValueError(
        f"no {source.one} dated {date} (closest: {closest.date}); `{source.all_listed}` shows them all"
    )


def _nothing_found(source: _Source) -> ValueError:
    return ValueError(f"no {source.many} found on {source.address}")


def _text(source: _Source, pages: Fetcher, meeting: Meeting) -> str:
    html = pages.get(meeting.url)
    try:
        return source.parse(html).text
    except ValueError as error:
        raise ValueError(f"{meeting.url}: {error} (--refresh downloads the page again)") from None


def _use_color(choice: str) -> bool:
    """``auto`` means a terminal that has not asked for plain text (``NO_COLOR``, ``TERM=dumb``)."""
    if choice != "auto":
        return choice == "always"
    return sys.stdout.isatty() and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb"


def _as_json(change: Change) -> dict[str, object]:
    """A change with, for a modified sentence, its word-level spans under ``words``."""
    words = None
    if change.kind == "modified":
        words = [asdict(span) for span in diff_words(change.before, change.after)]
    return {**asdict(change), "words": words}


def _tone_as_json(before: Tone, after: Tone) -> dict[str, object]:
    """Both tones with their phrases, and the change from one to the other, unrounded."""
    return {
        "before": _one_tone_as_json(before),
        "after": _one_tone_as_json(after),
        "change": {
            "hawkish": after.hawkish - before.hawkish,
            "dovish": after.dovish - before.dovish,
            "net": None if before.net is None or after.net is None else after.net - before.net,
        },
    }


def _one_tone_as_json(tone: Tone) -> dict[str, object]:
    return {
        "hawkish": tone.hawkish,
        "dovish": tone.dovish,
        "net": tone.net,
        "hits": [asdict(hit) for hit in tone.hits],
    }


def _step_as_json(before: Meeting, after: Meeting, turnover: Turnover) -> dict[str, object]:
    """One step of a timeline: both statements and the figures, unrounded."""
    return {
        "before": _describe(before),
        "after": _describe(after),
        "sentences": {kind: getattr(turnover, kind) for kind in _KINDS},
        "words": {
            "kept": turnover.words_kept,
            "added": turnover.words_added,
            "removed": turnover.words_removed,
        },
        "new": turnover.new,
        "cosine": turnover.cosine,
    }


def _describe(meeting: Meeting) -> dict[str, str]:
    return {"date": meeting.date.isoformat(), "url": meeting.url}


def _announce(url: str) -> None:
    sys.stderr.write(f"cbdiff: downloading {url}\n")
    sys.stderr.flush()


def _to_json(value: object) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False)


def _emit(output: str) -> None:
    try:
        sys.stdout.write(output + "\n")
        sys.stdout.flush()
    except OSError as error:
        if not _reader_gone(error):
            raise
        # As in `cbdiff ... | head`. Point stdout at the null device so the
        # interpreter's exit-time flush stays quiet.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


def _reader_gone(error: OSError, platform: str = sys.platform) -> bool:
    """Whether a failed write means that whoever read the output closed the pipe.

    Elsewhere that is a ``BrokenPipeError``; Windows reports it as an invalid
    argument.
    """
    return isinstance(error, BrokenPipeError) or (platform == "win32" and error.errno == errno.EINVAL)


if __name__ == "__main__":
    raise SystemExit(main())
