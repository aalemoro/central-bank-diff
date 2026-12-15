"""The recorded pages are the ones listed, with their checksums, in tests/fixtures/README.md."""

import hashlib
import re
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"
_ROW = re.compile(r"^\| `(www\.[^`]+)` \| `([0-9a-f]{64})` \|$", flags=re.MULTILINE)
LISTED = dict(_ROW.findall((FIXTURES / "README.md").read_text(encoding="utf-8")))


def test_every_recorded_page_is_listed():
    recorded = {path.relative_to(FIXTURES).as_posix() for path in FIXTURES.glob("www.*/**/*") if path.is_file()}
    assert recorded == set(LISTED)


def test_recorded_pages_match_their_checksums():
    changed = [
        name
        for name, checksum in LISTED.items()
        if hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() != checksum
    ]
    assert changed == []
