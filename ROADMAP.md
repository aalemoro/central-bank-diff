# Roadmap

- [x] Sentence splitter for policy-statement prose (abbreviations, initials, quotes)
- [x] Order-preserving alignment: unchanged, modified, added, removed
- [x] Command-line tool on local text files, with JSON output
- [x] Fetch FOMC statements from federalreserve.gov (meeting calendar, statement pages, clean text) with a local cache
- [x] Fetch ECB monetary policy decisions from ecb.europa.eu (yearly lists and press releases, 1999 to date) with the same cache
- [x] Regression tests on real statement pairs recorded by the `Live sources` workflow
- [x] Word-level highlighting inside modified sentences
- [x] Tone measure per statement from a documented, inspectable word list, and its change between meetings
- [ ] Tone: read a modifier on the side its grammar allows (a verb before the term it acts on, an adjective next to its term or after it), so that it is not borrowed from the next clause; measure the change on the survey of the `Live sources` workflow
- [ ] Tone: negation, and words that describe something else ("a stronger euro")
- [ ] Single-file HTML report for a pair of statements
- [ ] Timeline across meetings: how much of each statement was new, set against the similarity figures in Acosta and Meade (2015)
- [ ] FOMC statements before 2021, from the Federal Reserve's historical pages
- [ ] ECB monetary policy statements read at the press conference, which are pages of their own
- [ ] Method notes, data sources and limitations in `docs/`
- [x] CI on Windows at every push, and on macOS in runs started by hand
- [ ] First tagged release
