# Recorded pages

Pages from federalreserve.gov, saved byte for byte by the `Live sources`
workflow on 14 December 2026. They are laid out the way the local cache stores
them (`<host>/<path>`), so the directory can be used as a read-only cache:

```bash
cbdiff fomc 2026-12-09 --offline --cache-dir tests/fixtures
```

| File | SHA-256 |
| --- | --- |
| `www.federalreserve.gov/monetarypolicy/fomccalendars.htm` | `fdda16027a1a8b65c816146ecf081204e951b7ac3e68b465f275dd40af118d1c` |
| `www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm` | `5ede3ea42286d1b6a2aa8483cd53840cc2e8c483a32d4219e9ea15eca91ed4c4` |
| `www.federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm` | `b57c67a5fe5e52ec55f41ff44c1ffff37f5a6ede22e9f292e1c0d8665a9c17e9` |
| `www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm` | `2137a8c1b795d0e7c4983adc4cf96a9f99eef1bbfdeda3602f92a664910cfec9` |

Each file is the response to `https://<path of the file>`.

Source: Board of Governors of the Federal Reserve System. Unless otherwise
indicated, information on the Board's website is in the public domain
(<https://www.federalreserve.gov/disclaimer.htm>).
