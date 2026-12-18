# Dashboard export contract v1

The exporter reads the analytics warehouse in one read-only PostgreSQL snapshot. It runs the warehouse and KPI validation queries before writing files. The full ETL automatically exports all committed seasons after loading. Use export-only mode with a populated database to regenerate dashboard files without contacting OpenFootball.

```sh
python -m src.pipeline --export-only
python -m src.pipeline --offline
PLA_WEB_DATA_DIR=/tmp/pla-web PLA_POWERBI_DATA_DIR=/tmp/pla-powerbi \
  python -m src.pipeline --export-only --season 2025-26
```

The default roots are `dashboards/web/data` and `dashboards/powerbi/data`. `PLA_WEB_DATA_DIR` and `PLA_POWERBI_DATA_DIR` accept absolute paths or paths relative to the project directory. Use separate roots. Explicitly scoped exports are useful for development. The release workflow must confirm the authorized season set before publishing the web build.

## Release structure and metadata

Each root contains an active `manifest.json` and immutable files under `releases/<release_id>/`. The web and Power BI manifests from a successful export share a release ID, calculated from the source metadata and both sets of payload digests. Regenerating the same warehouse snapshot yields the same release ID. Each manifest is replaced atomically after both sets of release files are present. A failed build before manifest replacement leaves the existing releases available.

With web deployment, ship `data/manifest.json` and only its referenced web release files. All manifest paths are relative to the manifest's directory. Keep CSVs, older release directories, source captures, configuration, tests and secrets out of the web artifact. Exports are generated locally and ignored by Git.

Both manifests carry `schema_version`, `release_id`, `source` (name, URL and license) and `seasons`. Each season record carries `season_id`, `season_name`, `source_revision`, `loaded_at`, `latest_scored_date`, `results_complete`, `fixtures_available`, `matches_played`, `team_appearances`, `fixtures_without_score`, `drawn_matches`, `home_wins`, `away_wins`, `total_goals`, `goals_per_match` and `result_coverage`. `loaded_at` is the last successful warehouse load for that season in UTC. The latest scored date and result count communicate coverage separately.

## Web JSON

The web bootstrap reads `data/manifest.json`. Each season record adds `data`, the season JSON path, and its `sha256`. Fetch only the selected season or seasons needed for a comparison. A season document contains `schema_version`, `season_id`, `fixtures` and `standings`.

| Array | Grain | Fields |
| --- | --- | --- |
| `fixtures` | One schedule row per match, ordered by match date, kickoff and match ID. | `match_id`, `match_date`, `kickoff_time`, `matchday`, `home_team_id`, `away_team_id`, `home_goals`, `away_goals`, `result_status`. |
| `standings` | One club per season. The array also supplies the season's club labels. | `team_id`, `team_name`, `league_position`, `matches_played`, `wins`, `draws`, `losses`, `goals_for`, `goals_against`, `goal_difference`, `points`. |

Dates, kickoff times and UUIDs are strings, and timestamps use UTC. Missing scores and unavailable ranks are JSON null. Whole-number counts and goals are JSON integers, while rates are JSON numbers or null. Team and fixture keys are consistent across files and the SQL warehouse. A fixture contains both sides so the web can reconstruct team appearances under the documented filters. The full-season standings already carry the calculated league rank.

## Power BI CSV

The Power BI manifest adds `files`, keyed by filename, with `path` and `sha256` for each CSV inside its release directory. Point the report at the Power BI data root and resolve the paths from the active manifest. An alternative connection to PostgreSQL should select the same season scope.

| File | Grain and relationship |
| --- | --- |
| `dim_teams.csv` | One participating club per `team_id` across selected seasons. |
| `dim_date.csv` | One day per `date_id`. Generated as a continuous analytics calendar spanning the selected warehouse fixtures, including offseason days. |
| `dim_season.csv` | One row per selected season keyed by `season_id`. |
| `fact_team_matches.csv` | One scored match and team. Relate the primary club, date and season. Use a separate opponent role or explicit filter relationship. |
| `fact_fixtures.csv` | One fixture per `match_id`. Includes unscored fixtures and supports league aggregates and coverage. |
| `etl_season_loads.csv` | One provenance row per selected season, related by `season_id`. |
| `team_season_standings.csv` | One club per season from `v_league_standings`. Includes full-snapshot points, goals, rank and season completeness. |

The files use UTF-8, a header row, ISO dates, timezone-free source kickoff times, lowercase Boolean strings and empty CSV fields for nulls. The Power BI model imports UUIDs and season IDs as text, counts and scores as whole numbers, kickoff as normalized `HH:mm:ss` text for chronological order and `loaded_at` as a UTC date/time value. The [warehouse dictionary](data_dictionary.md) defines the columns and constraints.

## Parity evidence

For each of the four audited seasons, the JSON and Power BI CSV match counts and goals matched SQL. The same filtered comparison for Arsenal home fixtures in 2025/26 through 2025-12-31 returned 10 scored matches and 28 points from SQL, the JSON rows and the CSV team-appearance rows. The fixture-to-team relationship was also checked on a synthetic export with one unknown score. The 2026/27 manifest identifies 50 scores and 330 fixtures without a score, with the latest result dated 2026-09-20.

Stage 11 also verified every exported standings row against its web counterpart across the four seasons. Power Query and DAX are defined in the [Power BI project](../dashboards/powerbi/README.md). The Desktop refresh and DAX comparison remain pending.
