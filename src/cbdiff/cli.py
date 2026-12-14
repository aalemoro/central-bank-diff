"""Command-line interface: ``cbdiff BEFORE AFTER``."""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .diff import Change, diff_statements

_KINDS = ("unchanged", "modified", "added", "removed")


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
    parser = argparse.ArgumentParser(
        prog="cbdiff",
        description="Sentence-level diff between two central-bank policy statements.",
    )
    parser.add_argument("before", type=Path, help="earlier statement (plain-text file)")
    parser.add_argument("after", type=Path, help="later statement (plain-text file)")
    parser.add_argument("--json", action="store_true", help="print the alignment as JSON")
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.6,
        help="minimum word similarity for two sentences to count as one modified sentence (default: 0.6)",
    )
    parser.add_argument("--version", action="version", version=f"cbdiff {__version__}")
    args = parser.parse_args(argv)

    try:
        before = args.before.read_text(encoding="utf-8")
        after = args.after.read_text(encoding="utf-8")
        changes = diff_statements(before, after, threshold=args.threshold)
    except (OSError, ValueError) as error:
        parser.exit(2, f"cbdiff: {error}\n")

    if args.json:
        output = json.dumps([asdict(change) for change in changes], indent=2, ensure_ascii=False)
    else:
        output = render(changes)
    try:
        sys.stdout.write(output + "\n")
        sys.stdout.flush()
    except BrokenPipeError:
        # The reader went away, as in `cbdiff ... | head`. Point stdout at
        # /dev/null so the interpreter's exit-time flush stays quiet.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
