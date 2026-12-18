"""A comparison as a single HTML page.

The page stands on its own: its styles are inside it, it runs no script and
it loads nothing, so it can be opened from disk, sent to someone or printed.
Everything that comes from outside (the statements, their names and
addresses) is escaped before it is written.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from html import escape
from importlib import resources

from . import __version__
from .diff import Change, diff_words
from .tone import Lexicon, Phrase, compare_tone, tone_table

PROJECT_URL = "https://github.com/aalemoro/central-bank-diff"

_KINDS = ("unchanged", "modified", "added", "removed")
# How the words of a sentence are drawn in the map, by what happened to them.
_DRAWN = {"unchanged": "kept", "removed": "gone", "added": "came"}
_MINUS = "\u2212"
_ELLIPSIS = "\u2026"
_PHRASE_MARKS = {"unchanged": "", "removed": _MINUS, "added": "+"}


@dataclass(frozen=True)
class Side:
    """One of the two texts of a report.

    ``label`` names it where space is short: a release day, a file name.
    ``address`` says where it comes from, a web address or a path. Only an
    address that starts with ``http://`` or ``https://`` becomes a link.
    """

    label: str
    address: str | None = None


def render_html(
    changes: Iterable[Change],
    *,
    title: str,
    before: Side,
    after: Side,
    threshold: float = 0.6,
    credit: str | None = None,
    lexicon: Lexicon | None = None,
    word_list: str | None = None,
) -> str:
    """The comparison ``changes`` as a complete HTML document.

    ``changes`` is what ``diff_statements`` returns and ``threshold`` the one
    it was called with, which the notes at the foot of the page repeat.
    ``credit`` names the publisher of the two texts. With a ``lexicon`` the
    page also carries the tone of both statements, and every phrase that was
    counted stands beside its sentence; ``word_list`` is the file the lexicon
    was read from, when it is not the one that ships with cbdiff.

    The same arguments always give the same page: it carries no date and no
    random part.
    """
    changes = list(changes)
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<meta name="generator" content="cbdiff {__version__}">',
        f"<title>{escape(title)}</title>",
        f"<style>\n{_style()}</style>",
        "</head>",
        '<body class="with-tone">' if lexicon is not None else "<body>",
        "<header>",
        f"<h1>{escape(title)}</h1>",
        _map(changes, before, after),
        f'<p class="counts">{_counts(changes)}</p>',
        '<p class="key"><span class="gone">words that went</span> <span class="came">words that came</span></p>',
        "</header>",
    ]
    if lexicon is not None:
        parts.append(_tone(changes, before, after, lexicon))
    parts.append("<main>")
    parts.append('<ol class="comparison">')
    for number, change in enumerate(changes, start=1):
        phrases = compare_tone([change], lexicon)[2] if lexicon is not None else []
        parts.append(_row(number, change, phrases))
    parts.append("</ol>")
    parts.append("</main>")
    parts.append(_footer(before, after, threshold, credit, lexicon, word_list))
    parts.append("</body>")
    parts.append("</html>")
    return "\n".join(parts) + "\n"


@lru_cache(maxsize=1)
def _style() -> str:
    return resources.files(__package__).joinpath("report.css").read_text(encoding="utf-8")


def _counts(changes: list[Change]) -> str:
    """How many sentences met each fate, worded as the command prints it."""
    return ", ".join(f"{sum(change.kind == kind for change in changes)} {kind}" for kind in _KINDS)


# --- the map ---------------------------------------------------------------------


def _map(changes: list[Change], before: Side, after: Side) -> str:
    """Both statements as two lanes of bars, a column per sentence, a bar per run of words.

    The earlier statement runs along the upper lane and the later one along
    the lower. Widths follow the number of words, so the map shows where the
    statements differ and by how much. Each column leads to its sentence.
    """
    columns = "".join(_column(number, change) for number, change in enumerate(changes, start=1))
    return (
        '<div class="map">\n'
        f'<p class="side">{_named(before)}</p>\n'
        f'<p class="side">{_named(after)}</p>\n'
        f'<div class="ribbon" aria-hidden="true">{columns}</div>\n'
        "</div>"
    )


def _column(number: int, change: Change) -> str:
    """One sentence of the map: its words in the earlier statement above its words in the later one.

    Words that both versions share stand one above the other. Words that
    went stand above the words that took their place, and the shorter side
    ends in a gap; a sentence that only one statement has faces a gap as
    wide as itself.
    """
    earlier: list[tuple[str, int]] = []
    later: list[tuple[str, int]] = []

    def kept(words: int) -> None:
        earlier.append(("kept", words))
        later.append(("kept", words))

    def replaced(went: int, came: int) -> None:
        width = max(went, came)
        for lane, name, words in ((earlier, "gone", went), (later, "came", came)):
            if words:
                lane.append((name, words))
            if width - words:
                lane.append(("", width - words))

    if change.kind == "modified":
        went = came = 0
        for span in diff_words(change.before, change.after):
            words = len(span.text.split())
            if span.kind == "removed":
                went += words
            elif span.kind == "added":
                came += words
            else:
                replaced(went, came)
                went = came = 0
                kept(words)
        replaced(went, came)
    elif change.kind == "unchanged":
        kept(len(change.before.split()))
    elif change.kind == "removed":
        replaced(len(change.before.split()), 0)
    else:
        replaced(0, len(change.after.split()))
    width = sum(words for _, words in earlier)
    return (
        f'<a class="col" href="#s{number}" tabindex="-1" style="flex-grow:{width}">'
        f"{_lane(earlier)}{_lane(later)}</a>"
    )


def _lane(cells: list[tuple[str, int]]) -> str:
    """One statement's share of a column: a bar for each run of words, nothing drawn in a gap."""
    drawn = "".join(
        f'<i class="{name}" style="flex-grow:{words}"></i>' if name else f'<i style="flex-grow:{words}"></i>'
        for name, words in cells
    )
    return f'<span class="lane">{drawn}</span>'


# --- the sentences ---------------------------------------------------------------


def _row(number: int, change: Change, phrases: list[Phrase]) -> str:
    parts = [f'<li class="row {change.kind}" id="s{number}">']
    if change.kind != "unchanged":
        parts.append(f'<span class="kind">{change.kind}</span>')
    parts.append(f'<p class="sentence">{_sentence(change)}</p>')
    if phrases:
        parts.append('<ul class="phrases">')
        parts.extend(_phrase(phrase) for phrase in phrases)
        parts.append("</ul>")
    parts.append("</li>")
    return "\n".join(parts)


def _sentence(change: Change) -> str:
    """The sentence with the words that went in ``<del>`` and the words that came in ``<ins>``."""
    if change.kind == "unchanged":
        return escape(change.before)
    if change.kind == "removed":
        return f"<del>{escape(change.before)}</del>"
    if change.kind == "added":
        return f"<ins>{escape(change.after)}</ins>"
    marks = {"unchanged": "{}", "removed": "<del>{}</del>", "added": "<ins>{}</ins>"}
    return " ".join(marks[span.kind].format(escape(span.text)) for span in diff_words(change.before, change.after))


def _phrase(phrase: Phrase) -> str:
    hit = phrase.hit
    mark = _PHRASE_MARKS[phrase.kind]
    # The command prints three dots for the words between a term and its modifier.
    wording = hit.phrase.replace(" ... ", f" {_ELLIPSIS} ")
    return (
        f'<li class="{phrase.kind}">'
        + (f'<span class="mark">{mark}</span>' if mark else "")
        + f'<span class="direction">{hit.direction}</span> '
        f'<span class="phrase">{escape(wording)}</span> '
        f'<span class="topic">{escape(hit.topic)}</span>'
        "</li>"
    )


# --- tone ------------------------------------------------------------------------


def _tone(changes: list[Change], before: Side, after: Side, lexicon: Lexicon) -> str:
    earlier, later, _ = compare_tone(changes, lexicon)
    rows = tone_table((before.label, after.label), earlier, later)
    parts = [
        '<section class="tone">',
        "<h2>Tone</h2>",
        "<table>",
        '<thead><tr><td></td><th scope="col">hawkish</th><th scope="col">dovish</th><th scope="col">net</th></tr></thead>',
        "<tbody>",
    ]
    for index, (label, *figures) in enumerate(rows):
        # A true minus sign where the command prints a hyphen.
        cells = "".join(f"<td>{figure.replace('-', _MINUS)}</td>" for figure in figures)
        css = ' class="change"' if index == len(rows) - 1 else ""
        parts.append(f'<tr{css}><th scope="row">{escape(label)}</th>{cells}</tr>')
    parts += [
        "</tbody>",
        "</table>",
        "<p>Counted from a word list, not read: a negation, a condition or a dissent counts like a plain "
        "statement. Each phrase stands beside its sentence. Read them before relying on the figures.</p>",
        "</section>",
    ]
    return "\n".join(parts)


# --- the foot of the page --------------------------------------------------------


def _footer(
    before: Side, after: Side, threshold: float, credit: str | None, lexicon: Lexicon | None, word_list: str | None
) -> str:
    parts = [
        "<footer>",
        "<h2>Sources</h2>",
        '<dl class="sources">',
        f"<dt>Earlier</dt><dd>{_located(before)}</dd>",
        f"<dt>Later</dt><dd>{_located(after)}</dd>",
        "</dl>",
    ]
    if credit:
        parts.append(f"<p>Source: {escape(credit)}.</p>")
    parts += [
        "<h2>How to read this page</h2>",
        "<p>Both texts are split into sentences and aligned in order. A sentence found word for word in both "
        f"is unchanged. Two sentences with a word-level similarity of at least {threshold:g} are shown as one "
        "modified sentence: the words that went are struck through and the words that came are underlined. "
        "Every other sentence is removed or added. The comparison is of wording, not of meaning.</p>",
    ]
    if lexicon is not None:
        counted_with = (
            f"the word list in {escape(word_list)}"
            if word_list
            else f"the word list that ships with cbdiff {__version__}"
        )
        parts.append(
            "<p>A phrase is a term with a modifier of its topic in the same clause, at most "
            f"{lexicon.window} words apart, counted with {counted_with}. It is hawkish when it points to "
            "tighter policy and dovish when it points to easier policy. Net is "
            f"(hawkish {_MINUS} dovish) / (hawkish + dovish). Beside a sentence, each phrase is followed by "
            f"its topic in brackets; {_MINUS} marks a phrase that only the earlier text has and + one that "
            "only the later text has.</p>"
        )
    parts += [
        "<p>For research and education. Not investment advice. "
        f'Made with <a href="{PROJECT_URL}">cbdiff {__version__}</a>.</p>',
        "</footer>",
    ]
    return "\n".join(parts)


def _named(side: Side) -> str:
    """The label of a text, linked to its page when it has one."""
    if _is_web_address(side.address):
        return f'<a href="{escape(side.address)}">{escape(side.label)}</a>'
    return escape(side.label)


def _located(side: Side) -> str:
    """Where a text comes from, written out in full; a long address may break after a slash."""
    if _is_web_address(side.address):
        shown = "/<wbr>".join(escape(part) for part in side.address.split("/"))
        return f'{escape(side.label)}, <a href="{escape(side.address)}">{shown}</a>'
    return escape(side.address or side.label)


def _is_web_address(address: str | None) -> bool:
    return address is not None and address.startswith(("https://", "http://"))
