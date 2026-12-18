<img src="docs/logo.svg" width="72" alt="">

# central-bank-diff

What changed between one central-bank policy statement and the next.

Markets read FOMC and ECB statements against the previous one: a sentence dropped, a qualifier softened, a new line on risks. `cbdiff` makes that comparison explicit. It downloads the statements from the central bank's own site, aligns them sentence by sentence, labels each sentence as unchanged, modified, added or removed, and marks the words that changed inside a modified sentence. On request it also counts the hawkish and dovish phrases of each statement, from a word list that anyone can read and replace, and it can write the comparison as a single web page to keep, send or print.

For research and education. Not investment advice.

## Status

Early development, version 0.1.0.

| Source | State |
| --- | --- |
| FOMC statements, federalreserve.gov | Works for every meeting on the Federal Reserve's calendar page, which on 14 December 2026 covered January 2021 to December 2026 (48 statements) |
| ECB monetary policy decisions, ecb.europa.eu | Works for every decision in the ECB's yearly lists: 320 press releases on 16 December 2026, the earliest dated 4 March 1999 |
| Any two plain-text files | Works |

Tested in CI on Linux with Python 3.10 and 3.12 and on Windows with Python 3.12 at every push; a run started by hand adds macOS with Python 3.12.

The tone count (`--tone`) is new and crude: it counts phrases from a hand-written word list and misreads some sentences, as set out under [Limits of the tone count](#limits-of-the-tone-count).

The HTML report (`--html`) is new as well and has been looked at in one browser only: see [Limits of the HTML report](#limits-of-the-html-report).

Still to come: a timeline of how much each statement changed. See [ROADMAP.md](ROADMAP.md).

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

## Tone

With `--tone`, any of these comparisons is followed by a count of the hawkish and dovish phrases in the two statements:

```bash
cbdiff ecb --tone
```

For the two ECB decisions shown above, the output then ends like this:

```text
9 unchanged, 4 modified, 4 added, 9 removed

Tone        hawkish  dovish    net
2026-09-10        5       1  +0.67
2026-10-29        3       4  -0.14
change           -2      +3  -0.81

- hawkish  policy rate      raise ... key ecb interest rates
- hawkish  inflation        inflation ... above
+ hawkish  inflation        energy prices ... rise
+ hawkish  inflation risks  upside risks to the inflation outlook
+ dovish   activity risks   downside risks to the growth outlook
+ hawkish  inflation        drive up inflation
+ dovish   activity         lower growth
+ dovish   inflation        weigh on inflation
+ dovish   activity         weigh on ... growth
- hawkish  activity         resilience ... euro area economy
- hawkish  inflation        upside ... inflation
- dovish   activity         downside ... economic growth
- hawkish  policy rate      raise ... key ecb interest rates
```

A phrase is a term with a modifier of its topic, in the same clause of a sentence and at most seven words apart: `raise ... key ecb interest rates`, `weigh on inflation`. The `...` stands for the words between the two. A phrase is hawkish when it points to tighter policy and dovish when it points to easier policy. `net` is (hawkish - dovish) / (hawkish + dovish): +1 when every phrase is hawkish, -1 when every phrase is dovish, `n/a` when the statement has none. Under the table come the phrases themselves, in the order of the comparison and with the marks of its sentences: `-` for a phrase that only the earlier statement has, `+` for one that only the later has, no mark for one that both have.

The phrases are there to be read before the figure is trusted. Here the net figure falls from +0.67 to -0.14 because October no longer has the rise in rates or the line on inflation staying above target, and adds a passage on the energy shock whose phrases point both ways: up for inflation, down for growth. But two of September's five hawkish phrases are the same rise in rates, which the release states in its first line and again under "Key ECB interest rates".

On the three recorded FOMC statements the figure says less. September, October and December 2026 each have five hawkish phrases and no dovish one, so each scores +1.00, although the Committee raised the target range in September and in December and held it in October. October's fifth phrase is the dissent of two members who "preferred to raise the target range".

The count runs on the recorded pages and on two files as well:

```bash
cbdiff ecb --tone --offline --cache-dir tests/fixtures
cbdiff examples/before.txt examples/after.txt --tone
```

The word list is [`src/cbdiff/lexicon.ini`](src/cbdiff/lexicon.ini), a plain text file. It has seven topics (inflation, risks to inflation, activity, the labour market, unemployment, risks to activity, the policy rate), each with its terms and with the modifiers that make a phrase hawkish or dovish, and comments on the choices that are not obvious. To count with other words, copy the file, edit the copy and pass it with `--lexicon`:

```bash
cp src/cbdiff/lexicon.ini my-words.ini
cbdiff ecb --tone --lexicon my-words.ini
```

## HTML report

With `--html FILE`, the comparison is written to a file as a web page instead of being printed:

```bash
cbdiff fomc --html fomc.html
```

```text
wrote fomc.html
```

Open the file in a browser. It is a single file: its styles are inside it, it runs no script and it loads nothing, so it can be kept, sent to someone or printed as it is. With `--tone`, the count goes into the page too:

```bash
cbdiff ecb --tone --html ecb.html
```

The picture shows the top of that page for the ECB decisions of 10 September and 29 October 2026, as this command writes it from the pages recorded in this repository:

```bash
cbdiff ecb --tone --offline --cache-dir tests/fixtures --html ecb.html
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
  <img src="docs/report-light.png" alt="The report on the ECB decisions of 10 September and 29 October 2026. At the top, a map of both statements as two rows of bars. Below it the tone table, then the first sentences: words that went are struck through in red, words that came are underlined in green, and the phrases counted in each sentence stand in the margin.">
</picture>

- **The map** at the top draws both statements word by word: the earlier one in the upper row and the later one in the lower, a column for each sentence, its width following the number of words. Grey is wording that both statements have, red is wording that went and green is wording that came; a gap means that the other statement has words there. A click on a column leads to its sentence.
- **The sentences** follow in order. Words that went are struck through and words that came are underlined, so the two can be told apart without colour and on a black-and-white printer. A modified sentence carries both marks in one line of text. `modified`, `removed` and `added` stand in the margin, and unchanged sentences are set in grey.
- **The tone**, with `--tone`: the table of the count, and beside each sentence the phrases that were counted in it, each followed by its topic in brackets. `−` marks a phrase that only the earlier statement has, `+` one that only the later has.
- **The foot of the page** gives the addresses of both press releases, names the central bank as the source, repeats the threshold that was used and says how to read the page.

The page uses the fonts of the reader's system and follows its light or dark setting; it has a layout for narrow screens and one for paper. It carries no date, so the same comparison gives the same file again, byte for byte: CI writes the page on Linux and on Windows, under Python 3.10 and 3.12, and prints the same digest for it each time.

The two pictures, one for each setting, were taken by [`docs/screenshots.py`](docs/screenshots.py) in Chromium on Linux, where the fonts of the page are TeX Gyre Pagella and Fira Sans. They show the page as the browser draws it.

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
| `--html FILE` | Write the comparison to `FILE` as a web page and print only `wrote FILE`. Not together with `--json` or `--list`. See [HTML report](#html-report) |
| `--threshold 0.75` | Require more overlap before two sentences count as one modified sentence (default `0.6`) |
| `--color always` | Use red and green even when the output is not a terminal. `never` turns colour off; the default, `auto`, uses it on a terminal unless `NO_COLOR` is set or `TERM` is `dumb` |
| `--tone` | After the comparison, count the hawkish and dovish phrases of both statements and list them. See [Tone](#tone) |
| `--lexicon FILE` | With `--tone`: count with the word list in `FILE` instead of the built-in one |
| `--offline` | With `fomc` and `ecb`: use only pages that are already in the cache |
| `--refresh` | With `fomc` and `ecb`: download pages again even when they are cached |
| `--cache-dir DIR` | With `fomc` and `ecb`: keep downloaded pages in `DIR` |

With `--json`, every sentence is an object with `kind`, `before`, `after`, `similarity` and `words`. For a modified sentence, `words` holds its runs of words in order, each with a `kind` (`unchanged`, `removed` or `added`) and a `text`; for the others it is `null`. `cbdiff BEFORE AFTER --json` prints the list of these objects; `cbdiff fomc --json` and `cbdiff ecb --json` print an object with `before` and `after` (the `date` and `url` of each statement) and the list under `changes`; with `--list --json` they print a list of `date` and `url` pairs.

With `--tone`, the JSON gains a `tone` object. Its `before` and `after` each hold `hawkish`, `dovish`, `net` (`null` when no phrase was counted) and `hits`: every phrase with its `direction`, `topic`, `term`, `modifier`, `phrase` and the `sentence` it was found in. Its `change` holds the three differences, unrounded. For two files, `--json --tone` prints an object with `changes` and `tone` in place of the bare list.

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

The tone of a single text:

```python
from cbdiff import score_tone

tone = score_tone("Inflation remains elevated. Job gains have slowed, and the unemployment rate has moved up.")
print(tone.hawkish, tone.dovish, round(tone.net, 2))
for hit in tone.hits:
    print(hit.direction, "|", hit.topic, "|", hit.phrase)
```

```text
1 2 -0.33
hawkish | inflation | inflation ... elevated
dovish | labour market | job gains ... slowed
dovish | unemployment | unemployment rate ... moved up
```

`compare_tone(diff_statements(before, after))` returns the tone of both statements and the phrases marked as unchanged, removed or added; `load_lexicon("my-words.ini")` reads a word list to pass to either function.

`render_html(diff_statements(before, after), title="Two drafts", before=Side("first"), after=Side("second"))` returns the HTML report as a string. `Side` takes the name of a text and, optionally, its address; `lexicon=load_lexicon()` adds the tone to the page.

## How it works

1. **Calendar.** *FOMC:* the Federal Reserve's [meeting calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) lists the meetings of recent years. For each meeting that has a statement, the link labelled "HTML" under "Statement" leads to the statement's page, and its file name carries the release day. *ECB:* the page of [monetary policy decisions](https://www.ecb.europa.eu/press/govcdec/mopo/html/index.en.html) loads one list per year. `cbdiff` reads only the lists it needs, starting with the latest year, and keeps the entries titled "Monetary policy decisions", each with the date the list gives it.
2. **Text.** The paragraphs of the press release are kept in order. *FOMC:* the release time, the media-contact line, the "Related Information" panel and paragraphs that are nothing but a link (such as the one to the implementation note) belong to the page template and are left out. *ECB:* headings and list items are paragraphs of their own, including the numbered decisions that 35 releases from 1999 to 2009 keep in a block beside the main text; the rows of asterisks between the parts of a release, the navigation, the related topics and the contact box are left out. Runs of whitespace, including non-breaking spaces, become single spaces.
3. **Sentences.** A blank line always ends a sentence. Inside a paragraph the text is split on sentence punctuation, except after abbreviations (`U.S.`, `p.m.`) and initials (`Jerome H. Powell`).
4. **Exact matches.** Sentences that appear verbatim in both statements anchor the alignment.
5. **Rewritten passages.** Between anchors, sentences are paired by word-level similarity: twice the number of matching words over the number of words in both sentences, case ignored (the `ratio()` of Python's `difflib.SequenceMatcher`). Among all order-preserving pairings above the threshold, the one with the highest total similarity wins. Paired sentences are reported as modified, the rest as removed or added.
6. **Words.** The two versions of a modified sentence go through the same matcher once more, this time with the words as written: a word is whatever stands between two spaces, punctuation and capitals included. The matcher finds the longest run of words that both versions share, then repeats the search on each side of it; what is left over is marked as removed or added.
7. **Tone**, with `--tone`. The word list groups *terms* (inflation, economic activity, the unemployment rate, the target range) into topics and gives each topic its hawkish and its dovish *modifiers* (elevated, strong, raise; eased, weak, lower). A phrase is counted when a term and a modifier of its topic stand in the same clause of a sentence, with no comma, semicolon, colon, dash or bracket between them and at most seven words apart. Verbs that act on what follows them, such as "weigh on" and "drive up", count only for a term that comes after them, and they alone may cross a comma: "weigh on economic activity, hiring, and inflation" is three phrases. Each mention of a term counts once, with its nearest modifier, and on a tie with the one before it. Where two terms overlap, the longer one is the mention ("wage growth" is not also "growth"), and a short list of neutral phrases hides the term inside them ("inflation objective", "maximum employment", "productivity growth"). Words are matched whole and without stemming: "strong" does not match "strongly". The net figure is (hawkish - dovish) / (hawkish + dovish). Counting term-modifier pairs up to seven words apart in a sentence, and this net figure up to a constant, come from Apel, Blix Grimaldi and Hull (2022); the word list, the topics on risks and on the policy rate, the rule on clauses and the rules for overlaps and ties are this project's, as described under [Related work](#related-work).
8. **Page**, with `--html`. The page is built from the same list of sentences and the same runs of words as the printed comparison. In its map every run of words is a bar whose share of the width is its number of words. Inside a modified sentence the words that both versions share stand one above the other; where words were replaced, the shorter side ends in a gap. Everything that comes from outside, the text of the statements included, is escaped before it is written, and only an address that starts with `http://` or `https://` becomes a link.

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
- **No interpretation.** The comparison shows what changed. It does not say what a change means for policy or for markets, and the tone count below is no substitute for reading the sentences.

### Limits of the tone count

- **It counts words; it does not read.** A negation is not seen: "The Committee does not expect it will be appropriate to reduce the target range until it has gained greater confidence that inflation is moving sustainably toward 2 percent" counts as a dovish phrase, in the five FOMC statements from January to July 2024. Nor is the speaker: a dissenter's preference counts like the Committee's decision. Nor is the time: "the past inflation surge" counts as a surge.
- **Clauses are told apart by punctuation alone.** Seven words is the distance that Apel, Blix Grimaldi and Hull (2022) settle on for minutes and transcripts. In a statement it often reaches into the next clause: the first version of the count read "Job gains have remained low, and the unemployment rate has shown some signs of stabilization" (January 2026) as low unemployment, a hawkish phrase. A comma, a semicolon, a colon, a dash or a bracket now stops the pairing. Where there is no such mark a word can still be read with the wrong term, and where a comma stands between a term and its own modifier the phrase is lost.
- **Aims and conditions are not readings of the economy.** In 2021 the FOMC wrote that it would "aim to achieve inflation moderately above 2 percent", and that rates would stay unchanged until "inflation has risen to 2 percent". Both were counted as hawkish until they were hidden by hand in the word list. Other sentences of this kind will be misread.
- **The net figure is coarse.** A statement whose phrases all point one way scores +1 or -1 whether it has one phrase or ten, and one with none has no figure. The three recorded FOMC statements score +1.00 each. Read the two counts with it.
- **Repetition counts.** The ECB states a change of rates in the first line of its release and again further down, so a rise or a cut is counted two or three times.
- **Not covered.** Asset purchases and the balance sheet, guidance on future policy that names no rate, financing conditions.
- **The word list is one person's judgement.** It was written by hand and then corrected against the statements it is used on, sentence by sentence, as the comments in the file and the tests record. It has not been checked against human coding or against market reactions. Another list gives other figures, which is why the list is a file and not code.
- **Not a published index.** The figures cannot be set beside those of Apel, Blix Grimaldi and Hull, who score minutes and transcripts from 1993 to 2012 with their own dictionary, nor compared between the Federal Reserve and the ECB, whose releases differ in length and form.

The `Live sources` workflow prints the count for every statement it parses, beside the decision read from the statement. On 18 December 2026 this gave:

| Statements | Decision | Number | Mean net | Mean net without the policy rate |
| --- | --- | --- | --- | --- |
| FOMC, January 2021 to December 2026 | raise | 13 | +0.62 | +0.51 |
| | hold | 29 | +0.29 | +0.37 |
| | lower | 6 | -0.67 | -0.54 |
| ECB, January 2025 to December 2026 | raise | 3 | +0.60 | +0.42 |
| | hold | 9 | +0.33 | +0.33 |
| | lower | 4 | -0.25 | +0.11 |

The last column leaves out the phrases on the policy rate, because a decision to raise is itself a hawkish phrase and would be compared with itself. One of the nine ECB releases that held rates has no phrase and no figure; the mean is over the other eight. These figures describe the word list and the counting rules on texts they were corrected against, with the one exception set out below. They are not a test on new data, and the groups are small. For the FOMC the mean is clearly lower in the statements that lowered rates, and only a little higher in those that raised them than in those that held. For the ECB the three groups come in the expected order but lie close together: without the policy rate, the four releases that lowered rates average +0.11, against +0.33 for those that held and +0.42 for the three that raised.

The exception is the ECB's decision of 17 December 2026, a rise of 25 basis points, which was published a few hours after the word list and the counting rules were last changed: it is the only text in the table that they were not corrected against. It counts nine hawkish phrases and one dovish, a net figure of +0.80, or +0.75 without its two phrases on the policy rate; the release of 29 October, which held rates, counts -0.14. One of the nine is borrowed: in "the pass-through from higher energy prices to broader inflation", the word "higher" is counted with energy prices and again with inflation. One release is an example, not a test. Its page is recorded in `tests/fixtures`, and a test keeps this count as it was first made, the borrowed phrase included.

### Limits of the HTML report

- **Looked at in one browser.** Chromium 158, at 1280 and 390 pixels wide, in the light and the dark setting, and printed to PDF on A4. Safari and Firefox have not been tried.
- **Static.** The page runs no script: nothing can be folded or filtered, and the two statements cannot be set side by side.
- **Sentences, not paragraphs.** The page lists sentences, as the command prints them. Where the statement began a new paragraph is not shown, and a heading looks like a short sentence.
- **Phrases stand beside the sentence, not in it.** The page does not mark which words of the sentence a counted phrase is made of.
- **Fonts differ by system.** The page asks for fonts that come with macOS, Windows and common Linux systems and otherwise takes the browser's own, so line breaks and the look of the page change from one machine to another.
- **The map counts words.** A long word and a short one are drawn alike, and for a long statement on a narrow screen the bar of a single word becomes too thin to see.

## Data sources and terms

| Source | Used for | Terms |
| --- | --- | --- |
| [FOMC meeting calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) and statement press releases, Board of Governors of the Federal Reserve System | Release days, statement text | Information on the Board's website is in the public domain unless otherwise indicated, and the Board asks to be cited as the source ([disclaimer](https://www.federalreserve.gov/disclaimer.htm)) |
| [Monetary policy decisions](https://www.ecb.europa.eu/press/govcdec/mopo/html/index.en.html) and their press releases, European Central Bank | Release days, text of the decisions | Free use of information from the ECB's website is allowed on the conditions of its [disclaimer and copyright](https://www.ecb.europa.eu/home/disclaimer/html/index.en.html) page: reproduced information must appear accurately, and the ECB must be cited as the source. Each press release adds that "reproduction is permitted provided that the source is acknowledged" |

Statements are downloaded when the tool runs and stay in the local cache. A page written with `--html` names the central bank as the source and links both press releases. The repository itself holds eleven recorded pages in [`tests/fixtures`](tests/fixtures), four from the Federal Reserve and seven from the ECB, used by the test suite. The tests of the word list also quote five sentences from FOMC statements of 2021, 2022 and 2024, each with the day of its statement.

## Related work

- Acosta, Miguel, and Ellen E. Meade (2015). "Hanging on Every Word: Semantic Analysis of the FOMC's Postmeeting Statement." FEDS Notes, Board of Governors of the Federal Reserve System, 30 September 2015. <https://doi.org/10.17016/2380-7172.1580>. Measures how similar each FOMC statement is to the previous one, as the cosine similarity of their word vectors, from May 1999 to December 2014.
- Ehrmann, Michael, and Jonathan Talmi (2020). "Starting from a blank page? Semantic similarity in central bank communication and market volatility." *Journal of Monetary Economics* 111, 48–62. <https://doi.org/10.1016/j.jmoneco.2019.01.028>. Studies Bank of Canada press releases and finds that similar releases reduce market volatility, while substantial changes after a run of similar statements raise it.

`cbdiff` does not compute these similarity measures. It shows the sentences behind them: which were kept, reworded, dropped or added. A series of how much each statement changed, set against the published figures, is on the roadmap.

On the tone count:

- Apel, Mikael, Marianna Blix Grimaldi, and Isaiah Hull (2022). "How Much Information Do Monetary Policy Committees Disclose? Evidence from the FOMC's Minutes and Transcripts." *Journal of Money, Credit and Banking* 54(5), 1459–1490. <https://doi.org/10.1111/jmcb.12885>. Working paper: [Sveriges Riksbank Working Paper Series No. 381](https://www.riksbank.se/globalassets/media/rapporter/working-papers/2019/no.-381--how-much-information-do-monetary-policy-committees-disclose-evidence-from-the-fomcs-minutes-and-transcripts.pdf), November 2019. Scores the FOMC's minutes and transcripts from 1993 to 2012 with a dictionary of terms on inflation, economic activity and employment, each with hawkish and dovish modifiers. A term and a modifier count when they are adjacent or up to seven words apart in the same sentence, and the net index is 1 + (hawkish - dovish) / (hawkish + dovish). `cbdiff` takes the pairing, the seven words and the net figure, without the constant, so that zero is the balance. Its word list is its own: written for statements and not for minutes, with the policy rate and the two kinds of risk as further topics. The rules on clauses, on overlapping terms, on a term with several modifiers in reach and on ties are those of `cbdiff` and are not taken from the paper.
- Apel, Mikael, and Marianna Blix Grimaldi (2012). "The Information Content of Central Bank Minutes." Sveriges Riksbank Working Paper Series No. 261, April 2012. <https://ideas.repec.org/p/hhs/rbnkwp/0261.html>. Measures the tone of the Riksbank's minutes by automated content analysis and finds that the measure helps to predict future policy rate decisions. The 2022 paper describes its dictionary as an extended and revised version of the one in this paper.
- Picault, Matthieu, and Thomas Renault (2017). "Words are not all created equal: A new measure of ECB communication." *Journal of International Money and Finance* 79, 136–156. <https://doi.org/10.1016/j.jimonfin.2017.09.005>. A different route: a dictionary built for ECB press conferences, in which sequences of words carry weights on two dimensions, the policy stance and the economic outlook. `cbdiff` gives every phrase the same weight.
- Gonzalez, Mario, and Raul Cruz Tadle (2022). "Monetary policy press releases: an international comparison." BIS Working Papers No. 1023, June 2022. <https://www.bis.org/publ/work1023.htm>. Builds a dictionary for each country and a sentiment score for each press release, the kind of text that `cbdiff` reads.
- Loughran, Tim, and Bill McDonald (2011). "When Is a Liability Not a Liability? Textual Analysis, Dictionaries, and 10-Ks." *Journal of Finance* 66(1), 35–65. Widely used word lists for financial text, written for company filings: their negative and positive words do not say whether a central bank leans towards tighter or easier policy, so they are not used here. The lists are free for academic research and licensed for commercial use ([terms](https://sraf.nd.edu/loughranmcdonald-master-dictionary/)); none of them is included in this repository.

## Development

```bash
pip install -e ".[dev]"
pytest
```

The tests need no network: they run on the recorded pages. The `Live sources` workflow, started by hand, runs the commands above against federalreserve.gov and ecb.europa.eu, then parses every statement on the Federal Reserve's calendar and every ECB decision since a chosen year. All the ECB decisions since 1999 take about half an hour, at five seconds a page. Its last step prints the tone count of each of these statements and every phrase behind it with a sentence it was found in: the place to look before and after changing the word list.

Both workflows also write the HTML report with the commands above and read the page back with `.github/scripts/check_report.py`: it has to be a whole document that holds every sentence and nothing a browser would fetch. `Live sources` keeps the two reports as artifacts of the run. The pictures in this README are taken again with `docs/screenshots.py` whenever the look of the page changes; the script needs Playwright, which `cbdiff` itself does not use.

## License

MIT. Copyright (c) 2026 Alessandro Gaudio. See [LICENSE](LICENSE).

Built with AI assistance.
