# central-bank-diff

What changed between one central-bank policy statement and the next.

Markets read FOMC and ECB statements against the previous one: a sentence dropped, a qualifier softened, a new paragraph on risks. `cbdiff` makes that comparison explicit. It aligns two statements sentence by sentence and labels each sentence as unchanged, modified, added or removed.

> **Status: early development.** The tool compares local text files and FOMC statements fetched from federalreserve.gov (2021 onwards). ECB statements come next; see [ROADMAP.md](ROADMAP.md).

## Install

Python 3.10 or newer, no runtime dependencies.

```bash
git clone https://github.com/aalemoro/central-bank-diff.git
cd central-bank-diff
pip install -e .
```

## Use

```bash
cbdiff examples/before.txt examples/after.txt
```

```text
  Economic activity expanded at a moderate pace in recent months.
~ Hiring has slowed, and the unemployment rate has edged up but remains low.
  -> Hiring has slowed further, and the unemployment rate has risen but remains low.
~ Inflation has eased over the past year but remains somewhat above target.
  -> Inflation has eased over the past year and is now close to target.
  The Board seeks to keep inflation at 2 percent over the medium term.
~ The Board judges that the risks to the outlook are broadly balanced.
  -> The Board judges that the risks to employment have increased.
~ In light of these considerations, the Board decided to keep the policy rate at 4.50 percent.
  -> In light of these considerations, the Board decided to lower the policy rate by 0.25 percentage point to 4.25 percent.
  The Board will continue to reduce its holdings of U.S. Treasury securities at the current pace.
- The Board remains firmly committed to returning inflation to target.
+ The Board will carefully assess incoming data before making further adjustments.

3 unchanged, 4 modified, 1 added, 1 removed
```

The two files in `examples/` are short texts written for this repository in the style of a policy statement. They are not real central-bank communications.

| Command | What it does |
| --- | --- |
| `cbdiff BEFORE AFTER` | Print the sentence-level diff of two plain-text files |
| `cbdiff fomc` | Diff the latest FOMC statement against the one before it |
| `cbdiff fomc 2026-10-28` | Diff the statement released on that day against the one before it |
| `cbdiff fomc 2026-09-16 2026-12-09` | Diff two statements chosen by release day |
| `cbdiff fomc --list` | List the statements on the Federal Reserve's calendar page: release day and address |
| `cbdiff --version` | Print the version |

| Option | What it does |
| --- | --- |
| `--json` | Print the result as JSON (`kind`, `before`, `after`, `similarity` for every sentence) |
| `--threshold 0.75` | Require more overlap before two sentences count as one modified sentence (default `0.6`) |
| `--offline` | `fomc` only: use only pages that are already in the cache |
| `--refresh` | `fomc` only: download pages again even when they are cached |
| `--cache-dir DIR` | `fomc` only: where downloaded pages are kept |

From Python:

```python
from cbdiff import diff_statements

for change in diff_statements(before_text, after_text):
    print(change.kind, change.similarity)
```

## How it works

1. **Sentences.** A blank line always ends a sentence. Inside a paragraph, whitespace is normalised and the text is split on sentence punctuation. Periods inside abbreviations (`U.S.`, `p.m.`) and initials (`Jerome H. Powell`) do not split.
2. **Exact matches.** Sentences that appear verbatim in both statements anchor the alignment.
3. **Rewritten passages.** Between anchors, sentences are paired by word-level similarity. Among all order-preserving pairings above the threshold, the one with the highest total similarity wins. Paired sentences are reported as modified, the rest as removed or added.

Reading the `before` values in order gives back the earlier statement, and the `after` values give back the later one, so nothing is dropped or reordered.

### Limitations

- A sentence that ends in an abbreviation (`... at 2:00 p.m.`) is merged with the one that follows it in the same paragraph.
- Sentences that move to a different position are reported as removed and added, not as moved.
- Similarity is lexical. Two sentences with the same meaning and different wording can fall below the threshold.

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT. See [LICENSE](LICENSE).
