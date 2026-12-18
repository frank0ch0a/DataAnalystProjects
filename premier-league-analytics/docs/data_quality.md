# Transformation and data quality

Run `python -m src.transform` after [extracting the snapshots](api_reference.md). The command reads local JSON only. Repeat `--season YYYY-YY` to select seasons and pass `--revision SHA` to select a different captured OpenFootball revision. The command prints the path of the finished bundle under `PLA_PROCESSED_DIR/openfootball/<revision>/<manifest-sha256>/`.

## Processed tables

| CSV | Grain and key | Main rules |
| --- | --- | --- |
| `dim_teams.csv` | One club per `team_id` | Normalized source name and deterministic UUID. |
| `dim_date.csv` | One calendar day per `date_id` | Continuous date range across selected schedules. Numeric key `YYYYMMDD`, ISO weekday and English calendar labels. |
| `dim_season.csv` | One season per `season_id` | First and last dates observed in the fixture schedule. |
| `fixtures.csv` | One ordered home/away pairing per season, identified by `match_id` | Matchday, match date, optional kickoff time, home and away club IDs, optional goals and result coverage. |
| `fact_team_matches.csv` | One row per scored match and participant, keyed by `(match_id, team_id)` | Two mirrored rows per scored match. Result is `W`, `D` or `L` with 3, 1 or 0 points. |

CSV files use UTF-8, ISO dates and times, lowercase Boolean values and empty fields for nulls. The source provides a calendar date and a kickoff wall-clock time without an explicit offset. The CSV preserves these separately and avoids a UTC conversion based on an unverified zone.

Club IDs normalize Unicode, whitespace and case while retaining meaningful words and punctuation. Match IDs depend on the season and ordered club IDs, so a postponement, new score or reorder of rows preserves the match ID. The audited seasons use consistent club names. Future changes to names beyond these normalization rules will require a verified alias mapping before being merged. `fixtures.csv` uses `scored` or `score_unavailable` because OpenFootball does not supply authoritative scheduled, suspended or cancelled states. Missing results produce no analytical points or appearances. The results support a calculated table and do not encode administrative adjustments.

## Validation and reproducibility

- Validate competition, row structure, club names, distinct participants, dates and nonnegative integer score pairs. Accept both published score shapes. Collapse equivalent duplicate fixtures and report the count. Reject a batch that contains conflicting duplicates or invalid rows before publishing a CSV bundle. The four audited seasons must each contain 20 clubs and 380 unique fixtures.
- The manifest records input SHA-256, the upstream revision, schema version, output SHA-256, received/valid/rejected and duplicate counts, missing values, and season result coverage with latest scored date. The raw modification timestamp is filesystem provenance for the local capture. A copy or restore can change it, and it does not establish when the underlying results were updated.
- The writer stages a whole bundle before moving it into place. Repeating the transform on the same captures produces the same bundle. A successful batch can be loaded by later stages using the manifest rather than guessing which output is current.
- For the audited revision there are 1,520 fixtures with 1,190 usable scores and 2,380 team-match rows. The 330 unscored fixtures are all in 2026/27. Present 2026/27 as partial through 2026-09-20 and use the three prior seasons for complete-season comparisons.
