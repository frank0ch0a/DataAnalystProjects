# OpenFootball source and extraction

The owner approved [OpenFootball football.json](https://github.com/openfootball/football.json) as the project data source on 2026-12-18. The source repository declares a [CC0 1.0 dedication](https://github.com/openfootball/football.json/blob/master/LICENSE.md) for its datasets. Credit OpenFootball in outputs and preserve the revision and coverage metadata. The legacy ESPN experiment is outside the extraction and release pipeline.

## Source contract

The CLI reads one static file per season at
`https://raw.githubusercontent.com/openfootball/football.json/{revision}/{season}/en.1.json`.
The source uses a `YYYY-YY` directory and takes no query parameters or credentials. Each file provides the competition `name` and a `matches` array. Each verified fixture has a date, matchday, home team (`team1`), away team (`team2`) and scheduled time. The audited data contains two full-time score forms, an object with `score.ft` and a two-element `score` array. An absent full-time score is unknown. Date alone establishes neither completion nor cancellation.

Team names in the fixtures provide the roster for each season. These files provide neither stable team/match IDs nor official standings, administrative adjustments, logos or player statistics. Stable identifiers and cross-season name mapping belong to transformation. A table calculated from supplied results must be labeled accordingly.

## Run and reproduce

```sh
python -m src.extract
python -m src.extract --season 2025-26
python -m src.extract --season 2026-27 --revision 254520874b77d916d77ce64888e7889963b4efc6
```

The first command extracts all four audited seasons. Repeat `--season` to select a subset. A full Git commit SHA identifies the upstream version. Local copies are cached under `data/raw/openfootball/<revision>/<season>/en.1.json`, or under `PLA_RAW_DIR` when configured. A rerun reads and validates the cached file. Use `--refresh` to redownload the **same** revision, including recovery from a damaged cache. For a newer dataset resolve the source branch again and pass the resulting SHA. Review coverage before publishing data regenerated from a new revision.

```sh
git ls-remote https://github.com/openfootball/football.json.git refs/heads/master
```

The client uses one Requests session, a five-second connect timeout and a 30-second read timeout. It makes up to three retry attempts for transient errors, handles 429 and common server errors, uses exponential backoff, and respects Retry-After up to 60 seconds. Validated response bytes are written to a sibling temporary file and then renamed into place. HTTP failures and invalid payloads leave existing snapshots available. Rebuilds can download each file again from the pinned revision without a preexisting cache.

## Verified coverage

Revision `254520874b77d916d77ce64888e7889963b4efc6`, retrieved on 2026-12-18.

| Season | Unique fixtures | Teams | Full-time scores | Latest source date with a score |
| --- | ---: | ---: | ---: | --- |
| 2023/24 | 380 | 20 | 380 | 2024-05-19 |
| 2024/25 | 380 | 20 | 380 | 2025-05-25 |
| 2025/26 | 380 | 20 | 380 | 2026-05-24 |
| 2026/27 | 380 | 20 | 50 | 2026-09-20 |

The 2026/27 file contains 330 entries without full-time scores, including 100 dated before the retrieval day. Use the three completed seasons for full-season comparisons. Label the 2026/27 results as partial through the latest scored date and keep that date distinct from retrieval time. The source alone does not establish what happened in the unscored fixtures.
