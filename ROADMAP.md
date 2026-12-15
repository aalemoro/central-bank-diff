# Roadmap

- [x] Sentence splitter for policy-statement prose (abbreviations, initials, quotes)
- [x] Order-preserving alignment: unchanged, modified, added, removed
- [x] Command-line tool on local text files, with JSON output
- [x] Fetch FOMC statements from federalreserve.gov (meeting calendar, statement pages, clean text) with a local cache
- [ ] Fetch ECB monetary policy statements from ecb.europa.eu
- [x] Regression tests on real statement pairs recorded by the `Live sources` workflow
- [x] Word-level highlighting inside modified sentences
- [ ] Tone measure per statement from a documented, inspectable word list, and its change between meetings
- [ ] Single-file HTML report for a pair of statements
- [ ] Timeline across meetings: how much of each statement was new, set against the similarity figures in Acosta and Meade (2015)
- [ ] FOMC statements before 2021, from the Federal Reserve's historical pages
- [ ] Method notes, data sources and limitations in `docs/`
- [ ] CI on macOS and Windows
- [ ] First tagged release
