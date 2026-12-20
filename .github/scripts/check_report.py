"""Check pages written with --html or by `cbdiff site`: whole documents that load nothing.

Run by the workflows after the commands of the README:

    python .github/scripts/check_report.py fomc.html ecb.html
    python .github/scripts/check_report.py site

A directory stands for every page under it. For each page it prints the
title, the number of sentences and of timeline lines, the size and the start
of the SHA-256 of the file, which is the same wherever the same comparison
is written. It fails when a page is not a complete document, closes an
element out of order, has neither sentences nor lines, holds an element or
an attribute that would make the browser fetch something, or has a link
that leads nowhere: to a place that is not in the page, or to another page
of the site that is not there.
"""

from __future__ import annotations

import hashlib
import sys
from html.parser import HTMLParser
from pathlib import Path

_VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"})
_FETCHING_TAGS = frozenset(
    {"script", "link", "img", "iframe", "object", "embed", "video", "audio", "source", "base", "form"}
)
_FETCHING_ATTRIBUTES = frozenset({"src", "srcset", "poster", "data", "background", "action", "ping"})


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.problems: list[str] = []
        self.title = ""
        self.style = ""
        self.sentences = 0
        self.lines = 0
        self.ids: set[str] = set()
        self.anchors: set[str] = set()
        self.pages: set[str] = set()
        self.links_out = 0
        self._open: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag in _FETCHING_TAGS:
            self.problems.append(f"<{tag}> in the page")
        for name in attributes:
            if name in _FETCHING_ATTRIBUTES or name.startswith("on"):
                self.problems.append(f"<{tag} {name}=...> in the page")
        if "id" in attributes:
            self.ids.add(attributes["id"] or "")
        if tag == "li" and "row" in (attributes.get("class") or "").split():
            self.sentences += 1
        if tag == "tr" and "step" in (attributes.get("class") or "").split():
            self.lines += 1
        href = attributes.get("href")
        if href is not None:
            if tag != "a":
                self.problems.append(f"<{tag} href=...> in the page")
            elif href.startswith("#"):
                self.anchors.add(href[1:])
            elif href.startswith(("https://", "http://")):
                self.links_out += 1
            elif ":" in href or href.startswith("/") or "\\" in href:
                self.problems.append(f"a link to {href!r}")
            else:
                # Another page of the same site, perhaps a place in it.
                self.pages.add(href)
        if tag not in _VOID:
            self._open.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if not self._open or self._open[-1] != tag:
            self.problems.append(f"</{tag}> closes <{self._open[-1] if self._open else 'nothing'}>")
            return
        self._open.pop()

    def handle_data(self, data: str) -> None:
        if self._open and self._open[-1] == "title":
            self.title += data
        if self._open and self._open[-1] == "style":
            self.style += data

    def close(self) -> None:
        super().close()
        if self._open:
            self.problems.append(f"<{self._open[-1]}> is never closed")


def _read(path: Path) -> _Page:
    page = _Page()
    page.feed(path.read_bytes().decode("utf-8"))
    page.close()
    return page


def check(path: Path) -> list[str]:
    """What is wrong with the page at ``path``; nothing when it is as it should be."""
    data = path.read_bytes()
    if b"\r" in data:
        return ["line ends are not the same on every system"]
    text = data.decode("utf-8")
    page = _read(path)
    problems = page.problems
    if not text.startswith("<!DOCTYPE html>\n") or not text.endswith("</html>\n"):
        problems.append("not a whole document")
    if "url(" in page.style or "@import" in page.style:
        problems.append("the styles refer to another file")
    if not page.sentences and not page.lines:
        problems.append("no sentences and no lines of a timeline")
    for anchor in sorted(page.anchors - page.ids):
        problems.append(f"a link to #{anchor}, which is not in the page")
    for href in sorted(page.pages):
        name, _, place = href.partition("#")
        target = path.parent / name
        if not target.is_file():
            problems.append(f"a link to {href!r}, which is not there")
        elif place and place not in _ids(target):
            problems.append(f"a link to {href!r}, a place that page does not have")
    if not problems:
        lines = f"{page.lines} lines, " if page.lines else ""
        inside = f"{len(page.pages)} links to other pages, " if page.pages else ""
        print(
            f"{path}: {page.title.strip()!r}, {page.sentences} sentences, {lines}{len(data)} bytes, "
            f"sha256 {hashlib.sha256(data).hexdigest()[:16]}, {inside}{page.links_out} links out, nothing loaded"
        )
    return problems


_seen: dict[Path, set[str]] = {}


def _ids(path: Path) -> set[str]:
    """The places a page can be linked at, read once."""
    if path not in _seen:
        _seen[path] = _read(path).ids
    return _seen[path]


def main(arguments: list[str]) -> int:
    if not arguments:
        sys.stderr.write("usage: python .github/scripts/check_report.py PAGE.html|DIRECTORY ...\n")
        return 2
    failed = False
    for name in arguments:
        pages = sorted(Path(name).rglob("*.html")) if Path(name).is_dir() else [Path(name)]
        if not pages:
            failed = True
            print(f"{name}: no pages")
        for page in pages:
            for problem in check(page):
                failed = True
                print(f"{page}: {problem}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
