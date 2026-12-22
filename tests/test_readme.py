"""The outputs shown in the README are what the code prints."""

import contextlib
import io
import os
import re
from pathlib import Path

from cbdiff.cli import main

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
_BLOCK = r"```{language}\n(.*?)\n```"


def shown_after(command: str) -> str:
    """The ``text`` block that follows the first ``bash`` block holding ``command``."""
    marker = f"```bash\n{command}\n```"
    assert marker in README, f"the README no longer shows `{command}`"
    rest = README.split(marker, 1)[1]
    return re.search(_BLOCK.format(language="text"), rest, flags=re.DOTALL).group(1)


def printed_by(*arguments: str, capsys) -> str:
    assert main(list(arguments)) == 0
    return capsys.readouterr().out.rstrip("\n")


def test_quick_start_output_matches_the_recorded_pages(capsys):
    recorded = str(ROOT / "tests" / "fixtures")
    assert shown_after("cbdiff fomc") == printed_by("fomc", "--offline", "--cache-dir", recorded, capsys=capsys)


def test_ecb_excerpt_is_how_the_output_on_the_recorded_pages_starts_and_ends(capsys):
    recorded = str(ROOT / "tests" / "fixtures")
    printed = printed_by("ecb", "--offline", "--cache-dir", recorded, capsys=capsys).split("\n")
    shown = shown_after("cbdiff ecb").split("\n")
    cut = shown.index("...")
    start, end = shown[:cut], shown[cut + 1 :]
    assert start and end
    assert printed[: len(start)] == start
    assert printed[-len(end) :] == end
    left_out = len(printed) - len(start) - len(end)
    assert f"`...` stands for the {left_out} lines left out here" in README


def test_tone_block_is_how_the_ecb_comparison_ends_on_the_recorded_pages(capsys):
    recorded = str(ROOT / "tests" / "fixtures")
    printed = printed_by("ecb", "--tone", "--offline", "--cache-dir", recorded, capsys=capsys).split("\n")
    shown = shown_after("cbdiff ecb --tone").split("\n")
    # The block starts with the last line of the comparison shown further up.
    assert shown[0] == shown_after("cbdiff ecb").split("\n")[-1]
    assert printed[-len(shown) :] == shown


def test_file_example_output_is_current(capsys):
    before, after = str(ROOT / "examples" / "before.txt"), str(ROOT / "examples" / "after.txt")
    assert shown_after("cbdiff examples/before.txt examples/after.txt") == printed_by(before, after, capsys=capsys)


def test_html_report_is_written_where_the_readme_says_and_announced_as_it_shows(capsys, tmp_path, monkeypatch):
    recorded = str(ROOT / "tests" / "fixtures")
    monkeypatch.chdir(tmp_path)
    printed = printed_by("fomc", "--offline", "--cache-dir", recorded, "--html", "fomc.html", capsys=capsys)
    assert shown_after("cbdiff fomc --html fomc.html") == printed
    assert (tmp_path / "fomc.html").read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_timeline_output_matches_the_recorded_pages(capsys):
    recorded = str(ROOT / "tests" / "fixtures")
    command = "cbdiff fomc --timeline --since 2026-09-16"
    assert shown_after(command) == printed_by(*command.split()[1:], "--offline", "--cache-dir", recorded, capsys=capsys)


def test_timeline_page_is_written_as_the_readme_shows(capsys, tmp_path, monkeypatch):
    recorded = str(ROOT / "tests" / "fixtures")
    command = "cbdiff fomc --timeline --since 2026-09-16 --html timeline.html"
    assert f"```bash\n{command}\n```" in README
    monkeypatch.chdir(tmp_path)
    assert printed_by(*command.split()[1:], "--offline", "--cache-dir", recorded, capsys=capsys) == "wrote timeline.html"
    assert (tmp_path / "timeline.html").read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_site_is_written_where_the_readme_says_and_announced_as_it_shows(capsys, tmp_path, monkeypatch):
    command = "cbdiff site site --since 2026-09-10 --offline --cache-dir tests/fixtures"
    arguments = command.split()[1:]
    arguments[arguments.index("tests/fixtures")] = str(ROOT / "tests" / "fixtures")
    monkeypatch.chdir(tmp_path)
    # The command names the front page with the separator of the system: site\\index.html on Windows.
    assert shown_after(command) == printed_by(*arguments, capsys=capsys).replace(os.sep, "/")
    pages = sorted(set(re.findall(r"`(site/[^`]+\.html)`", README)))
    written = sorted(str(page.relative_to(tmp_path)).replace("\\", "/") for page in (tmp_path / "site").rglob("*.html"))
    assert pages == written


def test_the_pictures_of_the_report_are_in_the_repository():
    pictures = re.findall(r'(?:srcset|src)="(docs/[^"]+)"', README)
    assert sorted(pictures) == ["docs/logo.svg", "docs/report-dark.png", "docs/report-light.png"]
    assert all((ROOT / picture).is_file() for picture in pictures)


def test_python_examples_print_what_the_readme_shows():
    example = _BLOCK.format(language="python") + r"\n\n" + _BLOCK.format(language="text")
    examples = re.findall(example, README, flags=re.DOTALL)
    assert len(examples) == 2, "the README no longer has its two Python examples, each followed by its output"
    for code, shown in examples:
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            exec(code, {})
        assert printed.getvalue().rstrip("\n") == shown
