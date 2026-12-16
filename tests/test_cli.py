import errno
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from cbdiff import cli
from cbdiff.cli import main

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
BEFORE = str(EXAMPLES / "before.txt")
AFTER = str(EXAMPLES / "after.txt")


def test_text_output_on_the_bundled_example(capsys):
    assert main([BEFORE, AFTER]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[-1] == "3 unchanged, 4 modified, 1 added, 1 removed"
    assert out[0] == "  Economic activity expanded at a moderate pace in recent months."
    assert "- The Board remains firmly committed to returning inflation to target." in out
    assert "+ The Board will carefully assess incoming data before making further adjustments." in out


def test_changed_words_are_marked_in_both_versions_of_a_modified_sentence(capsys):
    assert main([BEFORE, AFTER]) == 0
    out = capsys.readouterr().out.splitlines()
    assert "~ Hiring has [-slowed,-] and the unemployment rate has [-edged up-] but remains low." in out
    assert "  -> Hiring has {+slowed further,+} and the unemployment rate has {+risen+} but remains low." in out


def test_json_output_round_trips(capsys):
    assert main([BEFORE, AFTER, "--json"]) == 0
    changes = json.loads(capsys.readouterr().out)
    assert [change["kind"] for change in changes].count("modified") == 4
    assert set(changes[0]) == {"kind", "before", "after", "similarity", "words"}


def test_json_output_lists_the_word_changes_of_modified_sentences(capsys):
    assert main([BEFORE, AFTER, "--json"]) == 0
    changes = json.loads(capsys.readouterr().out)
    hiring = changes[1]
    assert hiring["kind"] == "modified"
    assert hiring["words"] == [
        {"kind": "unchanged", "text": "Hiring has"},
        {"kind": "removed", "text": "slowed,"},
        {"kind": "added", "text": "slowed further,"},
        {"kind": "unchanged", "text": "and the unemployment rate has"},
        {"kind": "removed", "text": "edged up"},
        {"kind": "added", "text": "risen"},
        {"kind": "unchanged", "text": "but remains low."},
    ]
    assert all(change["words"] is None for change in changes if change["kind"] != "modified")


def test_missing_file_exits_with_an_error(capsys, tmp_path):
    with pytest.raises(SystemExit) as exit_info:
        main([str(tmp_path / "nope.txt"), AFTER])
    assert exit_info.value.code == 2
    assert "cbdiff:" in capsys.readouterr().err


def test_reader_closing_the_pipe_early_is_not_an_error():
    # Same situation as `cbdiff ... --json | head -1`.
    process = subprocess.Popen(
        [sys.executable, "-m", "cbdiff", BEFORE, AFTER, "--json"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    process.stdout.close()
    stderr = process.stderr.read().decode()
    process.stderr.close()
    assert process.wait(timeout=30) == 0, stderr
    assert "Traceback" not in stderr


@pytest.mark.parametrize(
    ("error", "platform", "gone"),
    [
        (BrokenPipeError(errno.EPIPE, "Broken pipe"), "linux", True),
        (BrokenPipeError(errno.EPIPE, "Broken pipe"), "win32", True),
        # Windows reports a write to a closed pipe as an invalid argument.
        (OSError(errno.EINVAL, "Invalid argument"), "win32", True),
        (OSError(errno.EINVAL, "Invalid argument"), "linux", False),
        (OSError(errno.ENOSPC, "No space left on device"), "win32", False),
    ],
    ids=["broken pipe", "broken pipe on Windows", "invalid argument on Windows", "invalid argument elsewhere", "disk full"],
)
def test_which_write_errors_mean_that_the_reader_went_away(error, platform, gone):
    assert cli._reader_gone(error, platform) is gone


def test_write_error_that_is_not_a_closed_pipe_is_raised(monkeypatch):
    class FullDisk(io.StringIO):
        def flush(self):
            raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(sys, "stdout", FullDisk())
    with pytest.raises(OSError, match="No space left"):
        cli._emit("text")


def test_invalid_threshold_exits_with_an_error(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([BEFORE, AFTER, "--threshold", "0"])
    assert exit_info.value.code == 2
    assert "threshold" in capsys.readouterr().err


# --- colour -------------------------------------------------------------------

RED, GREEN, RESET = "\x1b[31m", "\x1b[32m", "\x1b[0m"


def lines(capsys, *arguments):
    assert main([BEFORE, AFTER, *arguments]) == 0
    return capsys.readouterr().out.splitlines()


def on_a_terminal(monkeypatch) -> None:
    """Make standard output a terminal, with nothing in the environment asking for plain text.

    To be called from the test itself: while fixtures are set up, pytest has
    another stream in place of the one the command will write to.
    """
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("TERM", "xterm-256color")


def test_color_always_paints_what_was_removed_red_and_what_was_added_green(capsys):
    out = lines(capsys, "--color", "always")
    assert (
        f"~ Hiring has {RED}[-slowed,-]{RESET} and the unemployment rate has {RED}[-edged up-]{RESET} but remains low."
        in out
    )
    assert (
        f"  -> Hiring has {GREEN}{{+slowed further,+}}{RESET} and the unemployment rate has "
        f"{GREEN}{{+risen+}}{RESET} but remains low."
    ) in out
    assert f"{RED}- The Board remains firmly committed to returning inflation to target.{RESET}" in out
    assert f"{GREEN}+ The Board will carefully assess incoming data before making further adjustments.{RESET}" in out


def test_unchanged_sentences_and_the_summary_are_never_painted(capsys):
    out = lines(capsys, "--color", "always")
    assert out[0] == "  Economic activity expanded at a moderate pace in recent months."
    assert out[-1] == "3 unchanged, 4 modified, 1 added, 1 removed"


def test_output_that_is_not_a_terminal_gets_no_color(capsys):
    assert "\x1b[" not in "\n".join(lines(capsys))


def test_terminal_gets_color(capsys, monkeypatch):
    on_a_terminal(monkeypatch)
    assert f"{RED}[-slowed,-]{RESET}" in "\n".join(lines(capsys))


def test_no_color_in_the_environment_keeps_a_terminal_plain(capsys, monkeypatch):
    on_a_terminal(monkeypatch)
    monkeypatch.setenv("NO_COLOR", "1")
    assert "\x1b[" not in "\n".join(lines(capsys))


def test_dumb_terminal_stays_plain(capsys, monkeypatch):
    on_a_terminal(monkeypatch)
    monkeypatch.setenv("TERM", "dumb")
    assert "\x1b[" not in "\n".join(lines(capsys))


def test_color_never_keeps_a_terminal_plain(capsys, monkeypatch):
    on_a_terminal(monkeypatch)
    assert "\x1b[" not in "\n".join(lines(capsys, "--color", "never"))


def test_json_is_never_painted(capsys):
    out = "\n".join(lines(capsys, "--json", "--color", "always"))
    assert "\x1b[" not in out
    assert json.loads(out)[1]["kind"] == "modified"


def test_unknown_color_choice_is_rejected(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([BEFORE, AFTER, "--color", "sometimes"])
    assert exit_info.value.code == 2
    assert "--color" in capsys.readouterr().err
