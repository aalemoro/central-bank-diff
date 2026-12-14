import json
import subprocess
import sys
from pathlib import Path

import pytest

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


def test_json_output_round_trips(capsys):
    assert main([BEFORE, AFTER, "--json"]) == 0
    changes = json.loads(capsys.readouterr().out)
    assert [change["kind"] for change in changes].count("modified") == 4
    assert set(changes[0]) == {"kind", "before", "after", "similarity"}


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
    assert process.wait(timeout=30) == 0
    assert "Traceback" not in stderr


def test_invalid_threshold_exits_with_an_error(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([BEFORE, AFTER, "--threshold", "0"])
    assert exit_info.value.code == 2
    assert "threshold" in capsys.readouterr().err
