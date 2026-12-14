"""Command-line interface.

``cbdiff BEFORE AFTER`` compares two local text files. ``cbdiff fomc``
compares statements downloaded from the Federal Reserve.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from dataclasses import asdict
from pathlib import Path

from . import __version__, fomc
from .diff import Change, diff_statements
from .fetch import FetchError, Fetcher, default_cache_dir

_KINDS = ("unchanged", "modified", "added", "removed")
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
# The calendar gains a link on every meeting day; a statement page, once
# published, is kept for good.
_CALENDAR_MAX_AGE = 3600.0


def render(changes: list[Change]) -> str:
    """Plain-text view: one sentence per line, prefixed by what happened to it."""
    lines: list[str] = []
    for change in changes:
        if change.kind == "modified":
            lines.append(f"~ {change.before}")
            lines.append(f"  -> {change.after}")
        elif change.kind == "removed":
            lines.append(f"- {change.before}")
        elif change.kind == "added":
            lines.append(f"+ {change.after}")
        else:
            lines.append(f"  {change.before}")
    counts = {kind: sum(change.kind == kind for change in changes) for kind in _KINDS}
    lines.append("")
    lines.append(", ".join(f"{counts[kind]} {kind}" for kind in _KINDS))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else list(argv)
    if arguments[:1] == ["fomc"]:
        return _fomc(arguments[1:])
    return _files(arguments)


def _files(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="cbdiff",
        description="Sentence-level diff between two central-bank policy statements.",
        epilog="To compare statements straight from the Federal Reserve, see `cbdiff fomc --help`.",
    )
    parser.add_argument("before", type=Path, help="earlier statement (plain-text file)")
    parser.add_argument("after", type=Path, help="later statement (plain-text file)")
    _add_diff_options(parser)
    parser.add_argument("--version", action="version", version=f"cbdiff {__version__}")
    args = parser.parse_args(arguments)

    try:
        before = args.before.read_text(encoding="utf-8")
        after = args.after.read_text(encoding="utf-8")
        changes = diff_statements(before, after, threshold=args.threshold)
    except (OSError, ValueError) as error:
        parser.exit(2, f"cbdiff: {error}\n")

    if args.json:
        _emit(_to_json([asdict(change) for change in changes]))
    else:
        _emit(render(changes))
    return 0


def _fomc(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="cbdiff fomc",
        description=(
            "Sentence-level diff between FOMC statements published on federalreserve.gov. "
            "Without a date, the latest statement is compared with the one before it."
        ),
    )
    parser.add_argument(
        "dates",
        nargs="*",
        type=_date,
        metavar="DATE",
        help=(
            "release day of a statement, as YYYY-MM-DD. One date compares that statement "
            "with the one before it; two dates compare those two statements"
        ),
    )
    parser.add_argument("--list", action="store_true", help="list the statements on the Federal Reserve's calendar page")
    _add_diff_options(parser)
    parser.add_argument(
        "--cache-dir",
        type=Path,
        help="where downloaded pages are kept (default: $CBDIFF_CACHE_DIR, $XDG_CACHE_HOME/cbdiff or ~/.cache/cbdiff)",
    )
    network = parser.add_mutually_exclusive_group()
    network.add_argument("--offline", action="store_true", help="use only pages that are already in the cache")
    network.add_argument("--refresh", action="store_true", help="download pages again even when they are cached")
    args = parser.parse_args(arguments)
    if len(args.dates) > 2:
        parser.error("at most two dates")
    if args.list and args.dates:
        parser.error("--list takes no dates")

    pages = Fetcher(args.cache_dir or default_cache_dir(), offline=args.offline, refresh=args.refresh)
    try:
        meetings = fomc.parse_calendar(pages.get(fomc.CALENDAR_URL, max_age=_CALENDAR_MAX_AGE))
        if not meetings:
            raise ValueError(f"no statements found on {fomc.CALENDAR_URL}")
        if args.list:
            if args.json:
                _emit(_to_json([_describe(meeting) for meeting in meetings]))
            else:
                _emit("\n".join(f"{meeting.date}  {meeting.url}" for meeting in meetings))
            return 0
        before, after = _select(meetings, args.dates)
        changes = diff_statements(
            _statement(pages, before).text, _statement(pages, after).text, threshold=args.threshold
        )
    except (FetchError, ValueError) as error:
        parser.exit(2, f"cbdiff: {error}\n")

    if args.json:
        result = {
            "before": _describe(before),
            "after": _describe(after),
            "changes": [asdict(change) for change in changes],
        }
        _emit(_to_json(result))
    else:
        header = [
            f"FOMC statements: {before.date} -> {after.date}",
            f"before: {before.url}",
            f"after:  {after.url}",
            "",
        ]
        _emit("\n".join(header) + "\n" + render(changes))
    return 0


def _add_diff_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.6,
        help="minimum word similarity for two sentences to count as one modified sentence (default: 0.6)",
    )


def _date(text: str) -> dt.date:
    try:
        if not _ISO_DATE.fullmatch(text):
            raise ValueError
        return dt.date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a date: {text!r} (use YYYY-MM-DD)") from None


def _select(meetings: list[fomc.Meeting], dates: list[dt.date]) -> tuple[fomc.Meeting, fomc.Meeting]:
    """The two statements to compare, earlier one first."""
    by_date = {meeting.date: meeting for meeting in meetings}
    for date in dates:
        if date not in by_date:
            closest = min(by_date, key=lambda known: abs((known - date).days))
            raise ValueError(
                f"no FOMC statement dated {date} (closest: {closest}); `cbdiff fomc --list` shows them all"
            )
    if len(dates) == 2:
        if dates[0] == dates[1]:
            raise ValueError("two different dates are needed")
        earlier, later = sorted(dates)
        return by_date[earlier], by_date[later]

    index = meetings.index(by_date[dates[0]]) if dates else len(meetings) - 1
    if index == 0:
        raise ValueError(
            f"{meetings[0].date} is the earliest statement on the Federal Reserve's calendar page; "
            "there is nothing before it to compare with"
        )
    return meetings[index - 1], meetings[index]


def _statement(pages: Fetcher, meeting: fomc.Meeting) -> fomc.Statement:
    html = pages.get(meeting.url)
    try:
        return fomc.parse_statement(html)
    except ValueError as error:
        raise ValueError(f"{meeting.url}: {error} (--refresh downloads the page again)") from None


def _describe(meeting: fomc.Meeting) -> dict[str, str]:
    return {"date": meeting.date.isoformat(), "url": meeting.url}


def _to_json(value: object) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False)


def _emit(output: str) -> None:
    try:
        sys.stdout.write(output + "\n")
        sys.stdout.flush()
    except BrokenPipeError:
        # The reader went away, as in `cbdiff ... | head`. Point stdout at
        # /dev/null so the interpreter's exit-time flush stays quiet.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


if __name__ == "__main__":
    raise SystemExit(main())
