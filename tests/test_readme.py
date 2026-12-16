"""The outputs shown in the README are what the code prints."""

import contextlib
import io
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


def test_file_example_output_is_current(capsys):
    before, after = str(ROOT / "examples" / "before.txt"), str(ROOT / "examples" / "after.txt")
    assert shown_after("cbdiff examples/before.txt examples/after.txt") == printed_by(before, after, capsys=capsys)


def test_python_example_prints_what_the_readme_shows():
    example = re.search(_BLOCK.format(language="python") + r"\n\n" + _BLOCK.format(language="text"), README, flags=re.DOTALL)
    assert example is not None, "the README no longer has a Python example followed by its output"
    code, shown = example.groups()
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        exec(code, {})
    assert printed.getvalue().rstrip("\n") == shown
