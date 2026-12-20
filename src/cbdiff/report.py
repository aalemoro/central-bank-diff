"""Comparisons as HTML pages: a pair of statements, a timeline, a front page.

Every page stands on its own: its styles are inside it, it runs no script
and it loads nothing, so it can be opened from disk, sent to someone or
printed. Everything that comes from outside (the statements, their names and
addresses) is escaped before it is written.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from html import escape
from importlib import resources

from . import __version__
from .diff import Change, diff_words
from .timeline import Turnover, mean_turnover, measure_turnover
from .tone import Lexicon, Phrase, compare_tone, net_figure, tone_table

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


# A link to another page of the same site: what is shown, and where it leads.
Link = tuple[str, str]


@dataclass(frozen=True)
class Step:
    """One line of a timeline: a statement set against the one before it.

    ``changes`` is the comparison of the two, as ``diff_statements`` returns
    it. ``label`` names the line where the label of the later text is too
    long. ``href`` is the page that shows the comparison, when there is one:
    the line and the sentences of its map then lead there.
    """

    before: Side
    after: Side
    changes: Sequence[Change]
    label: str | None = None
    href: str | None = None


@dataclass(frozen=True)
class Series:
    """The statements of one publisher on a front page.

    ``name`` is the publisher as a heading and ``one`` a single statement in
    running text. ``steps`` run from the oldest to the latest, and
    ``timeline`` is the page that shows all of them.
    """

    name: str
    one: str
    steps: Sequence[Step]
    timeline: str | None = None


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
    trail: Sequence[Link] = (),
    earlier: Link | None = None,
    later: Link | None = None,
) -> str:
    """The comparison ``changes`` as a complete HTML document.

    ``changes`` is what ``diff_statements`` returns and ``threshold`` the one
    it was called with, which the notes at the foot of the page repeat.
    ``credit`` names the publisher of the two texts. With a ``lexicon`` the
    page also carries the tone of both statements, and every phrase that was
    counted stands beside its sentence; ``word_list`` is the file the lexicon
    was read from, when it is not the one that ships with cbdiff.

    A page that is part of a site says where it stands: ``trail`` leads back
    up, from the front page down, and ``earlier`` and ``later`` lead to the
    comparisons on either side of this one.

    The same arguments always give the same page: it carries no date and no
    random part.
    """
    changes = list(changes)
    placed = bool(trail or earlier or later)
    parts = _open(title, "with-tone" if lexicon is not None else "", site=placed)
    if placed:
        parts.append(_nav(trail, earlier, later))
    parts += [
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


def _open(title: str, body_class: str, *, site: bool) -> list[str]:
    """The lines of a page down to its ``<body>``. With ``site``, the styles of timelines and front pages too."""
    style = _style("report.css") + (_style("pages.css") if site else "")
    return [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<meta name="generator" content="cbdiff {__version__}">',
        f"<title>{escape(title)}</title>",
        f"<style>\n{style}</style>",
        "</head>",
        f'<body class="{body_class}">' if body_class else "<body>",
    ]


@lru_cache(maxsize=2)
def _style(name: str) -> str:
    return resources.files(__package__).joinpath(name).read_text(encoding="utf-8")


def _nav(trail: Sequence[Link], earlier: Link | None, later: Link | None) -> str:
    """Where a page stands in its site: the way back up, and the pages on either side."""
    parts = ["<nav>"]
    if trail:
        parts.append('<p class="trail">' + ' <span aria-hidden="true">/</span> '.join(map(_link, trail)) + "</p>")
    turns = [_link(link, rel) for link, rel in ((earlier, "prev"), (later, "next")) if link is not None]
    if turns:
        parts.append('<p class="turn">' + " ".join(turns) + "</p>")
    parts.append("</nav>")
    return "\n".join(parts)


def _link(link: Link, rel: str | None = None) -> str:
    label, href = link
    return f'<a href="{escape(href)}"' + (f' rel="{rel}"' if rel else "") + f">{escape(label)}</a>"


def _counts(changes: list[Change]) -> str:
    """How many sentences met each fate, worded as the command prints it."""
    return ", ".join(f"{sum(change.kind == kind for change in changes)} {kind}" for kind in _KINDS)


# --- the map ---------------------------------------------------------------------


def _map(changes: Sequence[Change], before: Side, after: Side, page: str | None = "") -> str:
    """Both statements as two lanes of bars, a column per sentence, a bar per run of words.

    The earlier statement runs along the upper lane and the later one along
    the lower. Widths follow the number of words, so the map shows where the
    statements differ and by how much. Each column leads to its sentence on
    ``page``: this page by default, no page at all with ``None``.
    """
    return (
        '<div class="map">\n'
        f'<p class="side">{_named(before)}</p>\n'
        f'<p class="side">{_named(after)}</p>\n'
        f"{_ribbon(changes, page)}\n"
        "</div>"
    )


def _ribbon(changes: Sequence[Change], page: str | None, share: float | None = None) -> str:
    """The columns of a map. ``share`` is its width as a part of the room it stands in, when not all of it."""
    columns = "".join(_column(number, change, page) for number, change in enumerate(changes, start=1))
    width = "" if share is None else f' style="width:{share:.1%}"'
    return f'<div class="ribbon"{width} aria-hidden="true">{columns}</div>'


def _column(number: int, change: Change, page: str | None) -> str:
    """One sentence of the map: its words in the earlier statement above its words in the later one."""
    earlier, later = _lanes(change)
    width = sum(words for _, words in earlier)
    drawn = f"{_lane(earlier)}{_lane(later)}"
    if page is None:
        return f'<span class="col" style="flex-grow:{width}">{drawn}</span>'
    return f'<a class="col" href="{escape(page)}#s{number}" tabindex="-1" style="flex-grow:{width}">{drawn}</a>'


def _lanes(change: Change) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    """The runs of words of a sentence in the earlier statement and in the later one, equally wide.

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
    return earlier, later


def _width(changes: Iterable[Change]) -> int:
    """How wide a map is, in words: each sentence as wide as the longer of its two versions."""
    return sum(sum(words for _, words in _lanes(change)[0]) for change in changes)


def _lane(cells: list[tuple[str, int]]) -> str:
    """One statement's share of a column: a bar for each run of words, nothing drawn in a gap."""
    drawn = "".join(
        f'<i class="{name}" style="flex-grow:{words}"></i>' if name else f'<i style="flex-grow:{words}"></i>'
        for name, words in cells
    )
    return f'<span class="lane">{drawn}</span>'


# --- the sentences ---------------------------------------------------------------


def _row(number: int | None, change: Change, phrases: list[Phrase]) -> str:
    """A sentence of the comparison. Without a number it cannot be linked to."""
    anchor = "" if number is None else f' id="s{number}"'
    parts = [f'<li class="row {change.kind}"{anchor}>']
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


# --- the timeline ----------------------------------------------------------------

# The figures of a line and when they are left out: on a screen of middling
# width ("s"), on a narrow one ("w"), or never.
_TIMELINE_COLUMNS = (
    ("unchanged", "s"),
    ("words", "w"),
    ("new", ""),
    ("cosine", "w"),
)


def render_timeline_html(
    steps: Iterable[Step],
    *,
    title: str,
    threshold: float = 0.6,
    credit: str | None = None,
    lexicon: Lexicon | None = None,
    word_list: str | None = None,
    trail: Sequence[Link] = (),
) -> str:
    """Every statement set against the one before it, as a complete HTML document.

    ``steps`` run from the oldest to the latest; the page shows the latest
    first. Each line draws its comparison as the map of a report does, as
    wide as the comparison is long, and beside it how many sentences of the
    statement are unchanged, its length, the share of new words and the
    cosine similarity, as ``--timeline`` prints them. With a ``lexicon``
    each line also has the net tone of its statement. ``threshold``,
    ``credit``, ``word_list`` and ``trail`` are as in ``render_html``.

    The same arguments always give the same page.
    """
    steps = list(steps)
    new, cosine = mean_turnover(measure_turnover(step.changes) for step in steps)
    summary = "1 comparison." if len(steps) == 1 else f"{len(steps)} comparisons, the latest first."
    if cosine is not None:
        words = "" if new is None else f"{new:.1%} of the words are new, and "
        figures = ("on average " if len(steps) > 1 else "") + f"{words}the cosine is {cosine:.3f}."
        summary += " " + figures[0].upper() + figures[1:]
    parts = _open(title, "wide", site=True)
    if trail:
        parts.append(_nav(trail, None, None))
    parts += [
        "<header>",
        f"<h1>{escape(title)}</h1>",
        f'<p class="counts">{summary}</p>',
        '<p class="key"><span class="gone">words that went</span> <span class="came">words that came</span></p>',
        "</header>",
        "<main>",
        _timeline(steps, lexicon),
        "</main>",
        "<footer>",
    ]
    if credit:
        parts.append(f"<p>Source: {escape(credit)}.</p>")
    parts += [
        "<h2>How to read this page</h2>",
        *_timeline_notes(threshold, lexicon, word_list),
        _closing(),
        "</footer>",
        "</body>",
        "</html>",
    ]
    return "\n".join(parts) + "\n"


def _timeline(steps: Sequence[Step], lexicon: Lexicon | None) -> str:
    """A table with a line for each step, the latest first, their maps drawn to one scale."""
    columns = _TIMELINE_COLUMNS + ((("tone", "w"),) if lexicon is not None else ())
    head = "".join(
        f'<th scope="col"{_class(css)}>{label}</th>' for label, css in columns
    )
    widest = max((_width(step.changes) for step in steps), default=0)
    parts = [
        '<table class="timeline">',
        f'<thead><tr><th scope="col">released</th><td></td>{head}</tr></thead>',
        "<tbody>",
    ]
    for step in reversed(steps):
        turnover = measure_turnover(step.changes)
        cells = _figures(turnover)
        if lexicon is not None:
            cells.append(net_figure(compare_tone(step.changes, lexicon)[1].net).replace("-", _MINUS))
        label = escape(step.label or step.after.label)
        target = step.href or (step.after.address if _is_web_address(step.after.address) else None)
        named = label if target is None else f'<a href="{escape(target)}">{label}</a>'
        share = _width(step.changes) / widest if widest else 1.0
        figures = "".join(f"<td{_class(css)}>{cell}</td>" for cell, (_, css) in zip(cells, columns))
        parts.append(
            f'<tr class="step"><th scope="row">{named}</th>'
            f'<td class="strip">{_ribbon(step.changes, step.href, share)}</td>{figures}</tr>'
        )
    parts += ["</tbody>", "</table>"]
    return "\n".join(parts)


def _figures(turnover: Turnover) -> list[str]:
    """The figures of a line: its unchanged sentences among those of the statement, then as ``--timeline`` prints them."""
    return [
        f"{turnover.unchanged} of {turnover.unchanged + turnover.modified + turnover.added}",
        str(turnover.words_after),
        "n/a" if turnover.new is None else f"{turnover.new:.1%}",
        f"{turnover.cosine:.3f}",
    ]


def _class(css: str) -> str:
    return f' class="{css}"' if css else ""


def _timeline_notes(threshold: float, lexicon: Lexicon | None, word_list: str | None) -> list[str]:
    notes = [
        "<p>Each line sets a statement against the one before it. In its map the earlier statement runs along "
        "the upper lane and the later one along the lower, a column for each sentence and as wide as the "
        "sentence has words; the maps of a table share one scale, so a shorter statement has a shorter map. "
        "Unchanged is how many of the statement's sentences stand word for word in the one before it; the "
        f"others were added, or modified (a word-level similarity of at least {threshold:g} with a sentence "
        "of the one before).</p>",
        "<p>Words is the length of the statement. New is the share of those words that the statement before "
        "it did not have at that place: a sentence that moves counts as gone in one place and new in another. "
        "Cosine is the cosine similarity of how often each word occurs in the two statements, whatever their "
        "order: 1 when both use the same words in the same proportions. The comparison is of wording, not of "
        "meaning.</p>",
    ]
    if lexicon is not None:
        notes.append(f"<p>{_tone_note(lexicon, word_list)}</p>")
    return notes


def _tone_note(lexicon: Lexicon, word_list: str | None) -> str:
    counted_with = (
        f"the word list in {escape(word_list)}" if word_list else f"the word list that ships with cbdiff {__version__}"
    )
    return (
        "Tone is counted, not read: the hawkish phrases of the statement less the dovish ones, over their sum. "
        f"A phrase is a term with a modifier of its topic in the same clause, at most {lexicon.window} words "
        f"apart, from {counted_with}. A negation, a condition or a dissent counts like a plain statement."
    )


def _closing() -> str:
    return (
        "<p>For research and education. Not investment advice. "
        f'Made with <a href="{PROJECT_URL}">cbdiff {__version__}</a>.</p>'
    )


# --- the front page --------------------------------------------------------------


def render_index_html(
    series: Iterable[Series],
    *,
    title: str,
    heading: str,
    intro: str,
    threshold: float = 0.6,
    lexicon: Lexicon | None = None,
    word_list: str | None = None,
    changed: int = 3,
    recent: int = 5,
) -> str:
    """The front page of a site: for each publisher the latest statement set against the one before it.

    Under the map of the latest comparison stand the first ``changed``
    sentences that are not the same in both statements, then the ``recent``
    comparisons before it as the lines of a timeline. ``title`` names the
    page in the browser, ``heading`` and ``intro`` open it.

    The same arguments always give the same page.
    """
    series = list(series)
    parts = _open(title, "wide", site=True)
    parts += [
        "<header>",
        f"<h1>{escape(heading)}</h1>",
        f'<p class="lede">{escape(intro)}</p>',
        '<p class="about">Wording is compared, not meaning. The pages are written by '
        f'<a href="{PROJECT_URL}">cbdiff</a>, a small open-source tool that you can run yourself.</p>',
        '<p class="key"><span class="gone">words that went</span> <span class="came">words that came</span></p>',
        "</header>",
        "<main>",
    ]
    for one in series:
        parts.append(_latest(one, lexicon, changed, recent))
    parts += [
        "</main>",
        "<footer>",
        "<h2>How to read this page</h2>",
        *_timeline_notes(threshold, lexicon, word_list),
        _closing(),
        "</footer>",
        "</body>",
        "</html>",
    ]
    return "\n".join(parts) + "\n"


def _latest(series: Series, lexicon: Lexicon | None, changed: int, recent: int) -> str:
    """One publisher on the front page: its latest comparison, then the ones before it."""
    parts = ['<section class="series">', f"<h2>{escape(series.name)}</h2>"]
    if not series.steps:
        parts += [f'<p class="pair">No two {escape(series.one)}s to compare yet.</p>', "</section>"]
        return "\n".join(parts)
    *before, step = series.steps
    changes = list(step.changes)
    turnover = measure_turnover(changes)
    parts += [
        f'<p class="pair">The {escape(series.one)} of {escape(step.after.label)}, '
        f"set against the one of {escape(step.before.label)}.</p>",
        _map(changes, step.before, step.after, step.href),
    ]
    summary = _counts(changes) + "."
    if turnover.new is not None:
        summary += f" {turnover.new:.1%} of the words are new."
    parts.append(f'<p class="counts">{summary}</p>')
    if lexicon is not None:
        earlier, later, _ = compare_tone(changes, lexicon)
        was, now = (net_figure(tone.net).replace("-", _MINUS) for tone in (earlier, later))
        parts.append(f'<p class="tone-line">Tone, counted from a word list: {was} before, {now} now.</p>')
    differing = [change for change in changes if change.kind != "unchanged"]
    if differing:
        parts.append('<ol class="comparison">')
        parts.extend(_row(None, change, []) for change in differing[:changed])
        parts.append("</ol>")
    if step.href:
        left = len(differing) - min(changed, len(differing))
        more = "The whole comparison" if not left else (
            f"The whole comparison, with {left} more sentence{'s' if left != 1 else ''} that changed"
        )
        parts.append(f'<p class="more">{_link((more, step.href))}</p>')
    shown = before[-recent:] if recent else []
    if shown:
        parts += ["<h3>Before it</h3>", _timeline(shown, lexicon)]
    if series.timeline:
        every = len(series.steps)
        label = f"All {every} comparisons" if every > 1 else "The timeline"
        parts.append(f'<p class="more">{_link((label, series.timeline))}</p>')
    parts.append("</section>")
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
