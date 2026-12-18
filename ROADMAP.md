# Roadmap

- [x] Sentence splitter for policy-statement prose (abbreviations, initials, quotes)
- [x] Order-preserving alignment: unchanged, modified, added, removed
- [x] Command-line tool on local text files, with JSON output
- [x] Fetch FOMC statements from federalreserve.gov (meeting calendar, statement pages, clean text) with a local cache
- [x] Fetch ECB monetary policy decisions from ecb.europa.eu (yearly lists and press releases, 1999 to date) with the same cache
- [x] Regression tests on real statement pairs recorded by the `Live sources` workflow
- [x] Word-level highlighting inside modified sentences
- [x] Tone measure per statement from a documented, inspectable word list, and its change between meetings
- [x] Tone: keep a modifier in the clause of its term, and a verb that acts on what follows it on that side, so that words are not borrowed from the next clause; measured on the survey of the `Live sources` workflow
- [ ] Tone: negation ("does not expect it will be appropriate to reduce"), tense ("the past inflation surge") and who is speaking (a dissent)
- [x] Single-file HTML report for a pair of statements (`--html FILE`): a map of both statements, word-level marks, the tone beside the sentences, layouts for narrow screens and for paper
- [ ] HTML report: a look in Safari and Firefox, the paragraphs of the statement, and the counted phrases marked inside their sentence
- [ ] Timeline across meetings: how much of each statement was new, set against the similarity figures in Acosta and Meade (2015)
- [ ] FOMC statements before 2021, from the Federal Reserve's historical pages
- [ ] ECB monetary policy statements read at the press conference, which are pages of their own
- [ ] Method notes, data sources and limitations in `docs/`
- [x] CI on Windows at every push, and on macOS in runs started by hand
- [ ] First tagged release
