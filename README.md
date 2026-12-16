<img src="docs/logo.svg" width="72" alt="">

# central-bank-diff

What changed between one central-bank policy statement and the next.

Markets read FOMC and ECB statements against the previous one: a sentence dropped, a qualifier softened, a new line on risks. `cbdiff` makes that comparison explicit. It downloads the statements from the central bank's own site, aligns them sentence by sentence, labels each sentence as unchanged, modified, added or removed, and marks the words that changed inside a modified sentence.

For research and education. Not investment advice.

## Status

Early development, version 0.1.0.

| Source | State |
| --- | --- |
| FOMC statements, federalreserve.gov | Works for every meeting on the Federal Reserve's calendar page, which on 14 December 2026 covered January 2021 to December 2026 (48 statements) |
| ECB monetary policy decisions, ecb.europa.eu | Works for every decision in the ECB's yearly lists: 320 press releases on 16 December 2026, the earliest dated 4 March 1999 |
| Any two plain-text files | Works |

Tested in CI on Linux with Python 3.10 and 3.12 and on Windows with Python 3.12 at every push; a run started by hand adds macOS with Python 3.12.

Still to come: a tone measure, an HTML report and a timeline across meetings. See [ROADMAP.md](ROADMAP.md).

## Install

Python 3.10 or newer. No runtime dependencies.

```bash
git clone https://github.com/aalemoro/central-bank-diff.git
cd central-bank-diff
pip install -e .
```

## Quick start

```bash
cbdiff fomc
```

This downloads the Federal Reserve's meeting calendar and the two most recent statements (three requests, cached afterwards) and prints the comparison. On 14 December 2026:

```text
FOMC statements: 2026-10-28 -> 2026-12-09
before: https://www.federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm
after:  https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm

~ The Federal Open Market Committee approved the following statement for release by a [-10 – 2-] vote:
  -> The Federal Open Market Committee approved the following statement for release by a {+12-0+} vote:
~ The Committee decided to [-maintain-] the target range for the federal funds rate [-at 3-3/4-] to 4 percent, in support of the Federal Reserve's dual mandate.
  -> The Committee decided to {+raise+} the target range for the federal funds rate {+by 1/4 percentage point+} to 4 {+to 4-1/4+} percent, in support of the Federal Reserve's dual mandate.
  The Committee is continuing its policy of maintaining ample reserves in the banking system.
  Economic activity is expanding at a strong pace.
  While uncertainty remains elevated owing, in part, to geopolitical developments, domestic spending has been resilient.
  Productivity growth is strong, and capital investment is robust.
  Job gains have kept pace with the workforce, and the unemployment rate has changed little.
  Inflation remains elevated.
- The accumulation of more information will help the Committee determine the policy stance appropriate to ensure a timely return of inflation to the Committee's 2 percent goal.
+ Today's policy action will help support a timely return of inflation to the Committee's 2 percent goal.
  The Committee will deliver price stability.
- Voting against the monetary policy action were Lisa D. Cook and Beth M. Hammack, who preferred to raise the target range for the federal funds rate by 1/4 percentage point at this meeting.

7 unchanged, 2 modified, 1 added, 2 removed
```

`~` marks a sentence that was reworded, with the new wording after `->`. Inside the pair, `[-...-]` encloses the words that went and `{+...+}` the words that came, the marks of `git diff --word-diff`. `-` marks a sentence that was dropped, `+` one that is new, and lines without a mark are unchanged. On a terminal, what was removed is also shown in red and what was added in green.

The same comparison runs without a network on the pages recorded in this repository:

```bash
cbdiff fomc --offline --cache-dir tests/fixtures
```

The ECB's monetary policy decisions are compared the same way:

```bash
cbdiff ecb
```

The first run downloads the ECB's index, one or two yearly lists and the two press releases. It waits five seconds between requests, the pause that the `robots.txt` of ecb.europa.eu asks for, so it takes about a quarter of a minute. On 16 December 2026 the output started and ended as below; `...` stands for the 21 lines left out here.

```text
ECB monetary policy decisions: 2026-09-10 -> 2026-10-29
before: https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp260910~314e508016.en.html
after:  https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261029~9a493adf17.en.html

~ The Governing Council today decided to [-raise-] the three key ECB interest rates [-by 25 basis points.-]
  -> The Governing Council today decided to {+keep+} the three key ECB interest rates {+unchanged.+}
- The conflict in the Middle East continues to generate inflation pressures, and inflation is set to remain well above target for an extended period.
+ Energy prices have continued to rise, posing upside risks to the inflation outlook and downside risks to the growth outlook.
+ While the full effects of the energy shock are still unfolding, underlying inflation has remained broadly stable so far and wages do not show a material response at this stage.
+ The increased magnitude and duration of the energy shock, as well as the implications for indirect and second-round effects, are likely to drive up inflation and lower growth.
+ Financing conditions have tightened since the Governing Council’s last meeting, which is likely to weigh on inflation and growth.
~ [-Today’s decision underscores the-] Governing [-Council’s commitment-] to setting monetary policy to ensure that inflation stabilises at its 2% target in the medium term.
  -> {+The+} Governing {+Council is committed+} to setting monetary policy to ensure that inflation stabilises at its 2% target in the medium term.
...

9 unchanged, 4 modified, 4 added, 9 removed
```

It runs on the recorded pages too:

```bash
cbdiff ecb --offline --cache-dir tests/fixtures
```

Any two plain-text files can be compared as well:

```bash
cbdiff examples/before.txt examples/after.txt
```

```text
  Economic activity expanded at a moderate pace in recent months.
~ Hiring has [-slowed,-] and the unemployment rate has [-edged up-] but remains low.
  -> Hiring has {+slowed further,+} and the unemployment rate has {+risen+} but remains low.
~ Inflation has eased over the past year [-but remains somewhat above-] target.
  -> Inflation has eased over the past year {+and is now close to+} target.
  The Board seeks to keep inflation at 2 percent over the medium term.
~ The Board judges that the risks to [-the outlook are broadly balanced.-]
  -> The Board judges that the risks to {+employment have increased.+}
~ In light of these considerations, the Board decided to [-keep-] the policy rate [-at 4.50-] percent.
  -> In light of these considerations, the Board decided to {+lower+} the policy rate {+by 0.25 percentage point to 4.25+} percent.
  The Board will continue to reduce its holdings of U.S. Treasury securities at the current pace.
- The Board remains firmly committed to returning inflation to target.
+ The Board will carefully assess incoming data before making further adjustments.

3 unchanged, 4 modified, 1 added, 1 removed
```

The two files in `examples/` are short texts written for this repository in the style of a policy statement. They are not real central-bank communications.

## Commands

| Command | What it does |
| --- | --- |
| `cbdiff fomc` | Compare the latest FOMC statement with the one before it |
| `cbdiff fomc 2026-10-28` | Compare the statement released on that day with the one before it |
| `cbdiff fomc 2026-09-16 2026-12-09` | Compare two statements chosen by release day |
| `cbdiff fomc --list` | List the statements on the Federal Reserve's calendar page: release day and address |
| `cbdiff fomc --list --since 2025` | List the statements from that year on |
| `cbdiff ecb` | Compare the latest ECB monetary policy decision with the one before it |
| `cbdiff ecb 2026-09-10` | Compare the decision released on that day with the one before it |
| `cbdiff ecb 2026-07-23 2026-10-29` | Compare two decisions chosen by release day |
| `cbdiff ecb --list` | List the decisions of the latest two years: release day and address |
| `cbdiff ecb --list --since 2024` | List the decisions from that year on; the ECB's lists go back to 1999 |
| `cbdiff BEFORE AFTER` | Compare two plain-text files |
| `cbdiff --version` | Print the version |

| Option | What it does |
| --- | --- |
| `--json` | Print the result as JSON instead of text |
| `--threshold 0.75` | Require more overlap before two sentences count as one modified sentence (default `0.6`) |
| `--color always` | Use red and green even when the output is not a terminal. `never` turns colour off; the default, `auto`, uses it on a terminal unless `NO_COLOR` is set or `TERM` is `dumb` |
| `--offline` | With `fomc` and `ecb`: use only pages that are already in the cache |
| `--refresh` | With `fomc` and `ecb`: download pages again even when they are cached |
| `--cache-dir DIR` | With `fomc` and `ecb`: keep downloaded pages in `DIR` |

With `--json`, every sentence is an object with `kind`, `before`, `after`, `similarity` and `words`. For a modified sentence, `words` holds its runs of words in order, each with a `kind` (`unchanged`, `removed` or `added`) and a `text`; for the others it is `null`. `cbdiff BEFORE AFTER --json` prints the list of these objects; `cbdiff fomc --json` and `cbdiff ecb --json` print an object with `before` and `after` (the `date` and `url` of each statement) and the list under `changes`; with `--list --json` they print a list of `date` and `url` pairs.

From Python:

```python
from cbdiff import diff_statements, diff_words

before = "Economic activity is expanding at a solid pace. Inflation remains elevated."
after = "Economic activity is expanding at a strong pace. Inflation remains elevated."

for change in diff_statements(before, after):
    print(change.kind, change.similarity, change.after)
    if change.kind == "modified":
        print([(span.kind, span.text) for span in diff_words(change.before, change.after)])
```

```text
modified 0.875 Economic activity is expanding at a strong pace.
[('unchanged', 'Economic activity is expanding at a'), ('removed', 'solid'), ('added', 'strong'), ('unchanged', 'pace.')]
unchanged 1.0 Inflation remains elevated.
```

## How it works

1. **Calendar.** *FOMC:* the Federal Reserve's [meeting calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) lists the meetings of recent years. For each meeting that has a statement, the link labelled "HTML" under "Statement" leads to the statement's page, and its file name carries the release day. *ECB:* the page of [monetary policy decisions](https://www.ecb.europa.eu/press/govcdec/mopo/html/index.en.html) loads one list per year. `cbdiff` reads only the lists it needs, starting with the latest year, and keeps the entries titled "Monetary policy decisions", each with the date the list gives it.
2. **Text.** The paragraphs of the press release are kept in order. *FOMC:* the release time, the media-contact line, the "Related Information" panel and paragraphs that are nothing but a link (such as the one to the implementation note) belong to the page template and are left out. *ECB:* headings and list items are paragraphs of their own, including the numbered decisions that 35 releases from 1999 to 2009 keep in a block beside the main text; the rows of asterisks between the parts of a release, the navigation, the related topics and the contact box are left out. Runs of whitespace, including non-breaking spaces, become single spaces.
3. **Sentences.** A blank line always ends a sentence. Inside a paragraph the text is split on sentence punctuation, except after abbreviations (`U.S.`, `p.m.`) and initials (`Jerome H. Powell`).
4. **Exact matches.** Sentences that appear verbatim in both statements anchor the alignment.
5. **Rewritten passages.** Between anchors, sentences are paired by word-level similarity: twice the number of matching words over the number of words in both sentences, case ignored (the `ratio()` of Python's `difflib.SequenceMatcher`). Among all order-preserving pairings above the threshold, the one with the highest total similarity wins. Paired sentences are reported as modified, the rest as removed or added.
6. **Words.** The two versions of a modified sentence go through the same matcher once more, this time with the words as written: a word is whatever stands between two spaces, punctuation and capitals included. The matcher finds the longest run of words that both versions share, then repeats the search on each side of it; what is left over is marked as removed or added.

Reading the `before` values in order gives back the earlier statement, and the `after` values give back the later one, so nothing is dropped or reordered.

Downloaded pages are stored exactly as received under `~/.cache/cbdiff/<host>/<path>` (`$XDG_CACHE_HOME` is honoured; `$CBDIFF_CACHE_DIR` or `--cache-dir` choose another place). The Federal Reserve's calendar, the ECB's index and its list of the running year are reused for an hour. Statement pages are kept for good, on the assumption that a published statement is not edited, and so is the list of a year that has ended; `--refresh` overrides all of this. Requests carry a User-Agent that names this project and are at least one second apart on federalreserve.gov and five on ecb.europa.eu, the `Crawl-delay` in that site's `robots.txt`. The tool makes no other network requests.

## Limitations

- **Coverage.** For the FOMC, only the statements linked from the calendar page are available. Older statements sit on the Federal Reserve's historical pages, which `cbdiff` does not read yet. For the ECB, every press release titled "Monetary policy decisions" in the yearly lists is available.
- **ECB: the decisions, not the statement.** `cbdiff ecb` reads the press release published when the decision is announced. The monetary policy statement that the President reads at the press conference, and the questions and answers that follow, are separate pages and are not read.
- **ECB: early releases are short.** In the live check of 16 December 2026 the median release had two sentences in every year from 1999 to 2015, the rates and the time of the press conference, and eighteen or more in every year from 2020 on. A comparison across the early years shows a changed rate or nothing at all.
- **Wording, not meaning.** Similarity is lexical. A sentence rewritten beyond the threshold is reported as one removal and one addition: in the example above, the sentence on the return of inflation to 2 percent scores 0.59 against its predecessor, just under the default of 0.6.
- **Formatting counts.** The September and December 2026 statements write the same unanimous vote as "12 – 0" and "12-0", and the two lines are reported as modified.
- **Moves.** A sentence that changes position is reported as removed and added, not as moved.
- **Word marks can look choppy.** A word that survives between two rewritten passages stays unmarked, even when a reader would call the whole passage new. Punctuation belongs to its word: `slowed,` against `slowed further,` marks `slowed,` as removed.
- **Sentence splitting.** A sentence that ends in an abbreviation (`... at 2:00 p.m.`) is merged with the one that follows it in the same paragraph.
- **Page template.** The text is read from the HTML of federalreserve.gov and ecb.europa.eu. If a template changes, parsing can break; the `Live sources` workflow parses every statement on the Federal Reserve's calendar and every ECB decision since a chosen year to detect that. The ECB's releases come in several layouts, and the parser reads the blocks it knows: for each release the workflow also names any block that is neither text nor a known part of the page. On 16 December 2026 it named none in the 320 decisions.
- **No interpretation.** The tool shows what changed. It does not score tone or say what a change means for policy or for markets.

## Data sources and terms

| Source | Used for | Terms |
| --- | --- | --- |
| [FOMC meeting calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) and statement press releases, Board of Governors of the Federal Reserve System | Release days, statement text | Information on the Board's website is in the public domain unless otherwise indicated, and the Board asks to be cited as the source ([disclaimer](https://www.federalreserve.gov/disclaimer.htm)) |
| [Monetary policy decisions](https://www.ecb.europa.eu/press/govcdec/mopo/html/index.en.html) and their press releases, European Central Bank | Release days, text of the decisions | Free use of information from the ECB's website is allowed on the conditions of its [disclaimer and copyright](https://www.ecb.europa.eu/home/disclaimer/html/index.en.html) page: reproduced information must appear accurately, and the ECB must be cited as the source. Each press release adds that "reproduction is permitted provided that the source is acknowledged" |

Statements are downloaded when the tool runs and stay in the local cache. The repository itself holds ten recorded pages in [`tests/fixtures`](tests/fixtures), four from the Federal Reserve and six from the ECB, used by the test suite.

## Related work

- Acosta, Miguel, and Ellen E. Meade (2015). "Hanging on Every Word: Semantic Analysis of the FOMC's Postmeeting Statement." FEDS Notes, Board of Governors of the Federal Reserve System, 30 September 2015. <https://doi.org/10.17016/2380-7172.1580>. Measures how similar each FOMC statement is to the previous one, as the cosine similarity of their word vectors, from May 1999 to December 2014.
- Ehrmann, Michael, and Jonathan Talmi (2020). "Starting from a blank page? Semantic similarity in central bank communication and market volatility." *Journal of Monetary Economics* 111, 48–62. <https://doi.org/10.1016/j.jmoneco.2019.01.028>. Studies Bank of Canada press releases and finds that similar releases reduce market volatility, while substantial changes after a run of similar statements raise it.

`cbdiff` does not compute these similarity measures. It shows the sentences behind them: which were kept, reworded, dropped or added. A series of how much each statement changed, set against the published figures, is on the roadmap.

## Development

```bash
pip install -e ".[dev]"
pytest
```

The tests need no network: they run on the recorded pages. The `Live sources` workflow, started by hand, runs the commands above against federalreserve.gov and ecb.europa.eu, then parses every statement on the Federal Reserve's calendar and every ECB decision since a chosen year. All the ECB decisions since 1999 take about half an hour, at five seconds a page.

## License

MIT. Copyright (c) 2026 Alessandro Gaudio. See [LICENSE](LICENSE).
