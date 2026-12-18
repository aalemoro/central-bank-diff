# Recorded pages

Pages from federalreserve.gov and ecb.europa.eu, saved byte for byte in GitHub
Actions: the Federal Reserve pages by the `Live sources` workflow on
14 December 2026, the ECB pages by the `Record pages` workflow on
15 December 2026, and the ECB decision of 17 December on the day after it
was published. They are laid out the way the local cache stores them
(`<host>/<path>`), so the directory can be used as a read-only cache:

```bash
cbdiff fomc 2026-12-09 --offline --cache-dir tests/fixtures
```

Each file is the response to `https://<path of the file>`.

## Federal Reserve

| File | SHA-256 |
| --- | --- |
| `www.federalreserve.gov/monetarypolicy/fomccalendars.htm` | `fdda16027a1a8b65c816146ecf081204e951b7ac3e68b465f275dd40af118d1c` |
| `www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm` | `5ede3ea42286d1b6a2aa8483cd53840cc2e8c483a32d4219e9ea15eca91ed4c4` |
| `www.federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm` | `b57c67a5fe5e52ec55f41ff44c1ffff37f5a6ede22e9f292e1c0d8665a9c17e9` |
| `www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm` | `2137a8c1b795d0e7c4983adc4cf96a9f99eef1bbfdeda3602f92a664910cfec9` |

Source: Board of Governors of the Federal Reserve System. Unless otherwise
indicated, information on the Board's website is in the public domain
(<https://www.federalreserve.gov/disclaimer.htm>).

## European Central Bank

The index of monetary policy decisions, the lists of 2025 and 2026 that it
loads, and the decisions of 23 July, 10 September, 29 October and
17 December 2026.

The list of 2026 was saved before the decision of 17 December was published
and does not have it. With `--offline --cache-dir tests/fixtures` the latest
decision is therefore still the one of 29 October; the page of 17 December
is read by the tests of the parser and of the tone count.

| File | SHA-256 |
| --- | --- |
| `www.ecb.europa.eu/press/govcdec/mopo/html/index.en.html` | `183346ba1260a15f3b4b19b8c268f0347476f93d3ea41cf1e9e03c8426e5b53c` |
| `www.ecb.europa.eu/press/govcdec/mopo/2025/html/index_include.en.html` | `d7a568db1045be795f4269039c8228670ce2bf88de276a40f715f49fc502f5ed` |
| `www.ecb.europa.eu/press/govcdec/mopo/2026/html/index_include.en.html` | `9b1634714497f5b6e877834a3bf776741338093ac3c732b623b6481eec5542a2` |
| `www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp260723~29f24d99bc.en.html` | `c6d58cdd9668daeb18124b23580fc5a27cc132f45709c80c2f3de4ef40b9e71f` |
| `www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp260910~314e508016.en.html` | `b3dce217b4ed47e0e369b930ef160a9ae2ed6d798c35d84a9629948d4cf92a75` |
| `www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261029~9a493adf17.en.html` | `3c705eb49c8d6f24ca0941de58f1061398ecea4bdf3488107b6323d5c06364f3` |
| `www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261217~97b834c192.en.html` | `d91956d7823c22c1d5b3611d4fc839ca9784d790e84e53c13c61022a12b151cd` |

Source: European Central Bank. Each press release states that "reproduction is
permitted provided that the source is acknowledged"; the conditions for using
information from the ECB's website are at
<https://www.ecb.europa.eu/home/disclaimer/html/index.en.html>.
