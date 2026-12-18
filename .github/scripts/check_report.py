"""Check pages written with --html: whole documents that load nothing.

Run by the workflows after the commands of the README:

    python .github/scripts/check_report.py fomc.html ecb.html

For each page it prints the title, the number of sentences, the size and the
start of the SHA-256 of the file, which is the same wherever the same
comparison is written. It fails when a page is not a complete document,
closes an element out of order, has no sentences, holds an element or an
attribute that would make the browser fetch something, or has a link in its
map that leads nowhere.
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
        self.ids: set[str] = set()
        self.anchors: set[str] = set()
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
        href = attributes.get("href")
        if href is not None:
            if tag != "a":
                self.problems.append(f"<{tag} href=...> in the page")
            elif href.startswith("#"):
                self.anchors.add(href[1:])
            elif href.startswith(("https://", "http://")):
                self.links_out += 1
            else:
                self.problems.append(f"a link to {href!r}")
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


def check(path: Path) -> list[str]:
    """What is wrong with the page at ``path``; nothing when it is as it should be."""
    data = path.read_bytes()
    if b"\r" in data:
        return ["line ends are not the same on every system"]
    text = data.decode("utf-8")
    page = _Page()
    page.feed(text)
    page.close()
    problems = page.problems
    if not text.startswith("<!DOCTYPE html>\n") or not text.endswith("</html>\n"):
        problems.append("not a whole document")
    if "url(" in page.style or "@import" in page.style:
        problems.append("the styles refer to another file")
    if not page.sentences:
        problems.append("no sentences")
    for anchor in sorted(page.anchors - page.ids):
        problems.append(f"a link to #{anchor}, which is not in the page")
    if not problems:
        print(
            f"{path}: {page.title.strip()!r}, {page.sentences} sentences, {len(data)} bytes, "
            f"sha256 {hashlib.sha256(data).hexdigest()[:16]}, {page.links_out} links out, nothing loaded"
        )
    return problems


def main(arguments: list[str]) -> int:
    if not arguments:
        sys.stderr.write("usage: python .github/scripts/check_report.py PAGE.html [PAGE.html ...]\n")
        return 2
    failed = False
    for name in arguments:
        for problem in check(Path(name)):
            failed = True
            print(f"{name}: {problem}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
