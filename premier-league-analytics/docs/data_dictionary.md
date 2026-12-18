# Warehouse data dictionary

The tables and views use the PostgreSQL schema `analytics`. The source is the owner-approved [OpenFootball dataset](api_reference.md). The canonical DDL is [sql/schema.sql](../sql/schema.sql). PK means primary key, FK means foreign key, and UQ means unique constraint.

The [data-quality guide](data_quality.md) defines the CSV wire format. UUIDs travel as canonical text, dates as ISO dates, booleans as lowercase text and nulls as empty cells in the warehouse-input CSVs. The date and time columns carry the source calendar date and a wall-clock time without an offset.

## Power BI extensions

| Table or column | Model type and grain | Use |
| --- | --- | --- |
| `dim_opponent` | Copy of `dim_teams`, one row per club. Text keys. | Filters `fact_team_matches.opponent_team_id` independently of the reporting club. |
| `dim_venue` | One row per home/away role. Boolean `is_home` key and text `venue`. | Filters team appearances by venue. |
| `team_season_standings` | One row per season and participating club. Text keys, whole-number counts and rank, Boolean completeness. | Shared `v_league_standings` snapshot for ranking and comparable seasons. Empty rank when no scores are available. |
| `fact_fixtures.home_team`, `fact_fixtures.away_team` | Calculated text labels, one pair per scheduled match. | Display the two club names in fixture visuals without adding competing relationship paths. |
| `fact_fixtures.fixture_goals` | Calculated whole number per scheduled fixture. | Home plus away goals when scored. Blank when the score is unavailable. |
| `fixture_order` | Calculated text key in fixture and appearance tables. | Sort by calendar ID, normalized local kickoff with missing times last, and fixture ID. |
| `dim_date.Calendar` | Year, Quarter, Month, Date hierarchy. | Use the shared continuous calendar and sort names by ordinal. |

`dim_date.full_date` is the calendar date column. Warehouse UUIDs travel as text keys, kickoff time is standardized as `HH:mm:ss`, and `loaded_at` is normalized to UTC before entering the model. See the [Power BI guide](../dashboards/powerbi/README.md) for the DAX denominator and missing-data rules.

## dim_teams

One row per normalized club identity. Loaded from `dim_teams.csv`.

| Column | PostgreSQL type | Nullable | Source and transformation | Constraint or use |
| --- | --- | --- | --- | --- |
| team_id | uuid | No | UUIDv5 of normalized, case-folded OpenFootball `team1` or `team2` name under the project namespace. | PK; join for display name and role filters. |
| team_name | text | No | OpenFootball club name after Unicode normalization and whitespace collapse. | Nonblank; use ID for joins. |

## dim_date

One row for each calendar day between the first and last fixture in the selected input range. Loaded from `dim_date.csv`.

| Column | PostgreSQL type | Nullable | Source and transformation | Constraint or use |
| --- | --- | --- | --- | --- |
| date_id | integer | No | Calendar date as `YYYYMMDD`. | PK; checked against year, month and day. |
| full_date | date | No | Generated calendar date. | UQ; calendar and date filters. |
| day | smallint | No | Day of month from `full_date`. | Checked against `full_date`. |
| month | smallint | No | Month number from `full_date`. | Checked against `full_date`. |
| month_name | text | No | English month label from `full_date`. | Nonblank; sort by month number. |
| quarter | smallint | No | Calendar quarter from `full_date`. | Checked against `full_date`. |
| year | smallint | No | Calendar year from `full_date`. | Checked against `full_date`; season year uses `dim_season`. |
| day_of_week | smallint | No | ISO weekday, Monday 1 to Sunday 7. | Checked against `full_date`. |
| day_name | text | No | English weekday label from `full_date`. | Nonblank; sort by ISO weekday. |

## dim_season

One row per season. Loaded from `dim_season.csv`.

| Column | PostgreSQL type | Nullable | Source and transformation | Constraint or use |
| --- | --- | --- | --- | --- |
| season_id | text | No | OpenFootball season folder in `YYYY-YY` format. | PK; format checked. |
| season_name | text | No | Presentation label from `season_id` using `YYYY/YY`. | Nonblank. |
| start_date | date | No | Earliest fixture date in the source schedule for the season. | At or before `end_date`. |
| end_date | date | No | Latest fixture date in the source schedule for the season. | At or after `start_date`; may follow the latest scored date. |

## fact_fixtures

One row per scheduled league fixture in the selected source dataset. Loaded from `fixtures.csv`. The ordered home and away pairing is unique within a season.

| Column | PostgreSQL type | Nullable | Source and transformation | Constraint or use |
| --- | --- | --- | --- | --- |
| match_id | uuid | No | UUIDv5 of season ID and ordered home and away club IDs. | PK; stable when a date or score changes. |
| season_id | text | No | Source season folder. | FK to `dim_season`; part of fixture context key. |
| date_id | integer | No | Source match date as `YYYYMMDD`. | FK to `dim_date`; checked against `match_date` and part of context key. |
| match_date | date | No | OpenFootball fixture `date` as supplied. | Must match `date_id`; quality check requires the date within observed season bounds. |
| kickoff_time | time without time zone | Yes | Optional source `time` parsed as wall-clock time. | Null when absent; use after date in result chronology. |
| matchday | text | Yes | Optional trimmed source `round`. | Nonblank if set. |
| home_team_id | uuid | No | Club key from `team1`. | FK to `dim_teams`; distinct from away club. |
| away_team_id | uuid | No | Club key from `team2`. | FK to `dim_teams`; distinct from home club. |
| home_goals | integer | Yes | First item of `score.ft` or direct full-time score array. | Nonnegative; both goal fields null or both populated according to status. |
| away_goals | integer | Yes | Second item of the same full-time score pair. | Nonnegative; null for unscored fixtures. |
| result_status | text | No | `scored` if a validated full-time score pair exists, otherwise `score_unavailable`. | Status and goal slots agree. Source status detail is unavailable. |

## fact_team_matches

One scored fixture from one team's perspective. Loaded from `fact_team_matches.csv`, with two mirrored rows per scored fixture.

| Column | PostgreSQL type | Nullable | Source and transformation | Constraint or use |
| --- | --- | --- | --- | --- |
| match_id | uuid | No | Fixture key. | Composite PK with `team_id`; part of the fixture-context FK. |
| team_id | uuid | No | Home or away club for the current perspective. | Composite PK; FK to `dim_teams`. |
| opponent_team_id | uuid | No | The club at the opposite side of the same fixture. | FK to `dim_teams`; distinct from `team_id`. |
| date_id | integer | No | Date key of the fixture. | Part of composite FK to the matching fixture; cascades on reschedule. |
| season_id | text | No | Season of the fixture. | Part of composite FK to the matching fixture; identifies the aggregation partition. |
| is_home | boolean | No | True for the home perspective and false for away. | UQ with `match_id` ensures at most one row per side. |
| goals_for | integer | No | Goals of the selected team from the full-time score pair. | Nonnegative; must mirror the opponent's goals against. |
| goals_against | integer | No | Goals of the opponent from the score pair. | Nonnegative; must mirror the opponent's goals for. |
| goal_difference | integer | No | Goals for minus goals against. | Checked against both goal values. |
| result | text | No | W, D or L according to the sign of goal difference. | Checked together with points. |
| points | smallint | No | 3 for W, 1 for D or 0 for L. | Checked together with result and goal difference. |

The cross-row validation checks fixture membership, score symmetry, two team rows per scored fixture, zero team rows for unscored fixtures and dates within the season. See [sql/validation.sql](../sql/validation.sql).

## etl_season_loads

One provenance row for the last accepted bundle for each loaded season. The PostgreSQL loader writes it in the same transaction as the facts.

| Column | PostgreSQL type | Nullable | Source and transformation | Constraint or use |
| --- | --- | --- | --- | --- |
| season_id | text | No | Season key from the verified bundle. | PK and FK to `dim_season`. |
| source_revision | text | No | OpenFootball upstream Git revision from the manifest. | 40 lowercase hexadecimal digits. |
| bundle_sha256 | text | No | SHA-256 of the exact bundle manifest bytes. | 64 lowercase hexadecimal digits. |
| fixtures_loaded | integer | No | Staged fixture count reconciled to the manifest. | Positive. |
| scored_fixtures | integer | No | Staged fixture count whose status is `scored`. | Between zero and `fixtures_loaded`. |
| latest_scored_date | date | Yes | Maximum source match date among scored fixtures. | Null exactly when the scored count is zero. |
| results_complete | boolean | No | Manifest coverage flag for a complete result schedule. | True requires a score for every loaded fixture. |
| loaded_at | timestamp with time zone | No | PostgreSQL transaction timestamp of the accepted bundle. | Replaying the same manifest preserves the value. Render in UTC. |

## Analyst and consumer layer

The [view contract and reference results](sql_analytics.md) document all nine SQL views. The [KPI contract and filter policy](business_requirements.md#kpi-contract) describe which aggregates are valid for web and Power BI. Keep the following distinctions in export and presentation layers.

| Column family | Meaning and type policy |
| --- | --- |
| Fixture counts, appearances, wins, draws, losses, goals and points | Whole numbers. The SQL aggregates generally use PostgreSQL `bigint`. Use one fixture row for league totals and one team row for club totals. |
| Result coverage, rates and per-match averages | Numeric ratios, null for zero denominator. Store fractions for percentage formatting and only round for presentation. |
| League position | `bigint` season rank with shared ties, or null when the league has no scored fixtures in that season. |
| Match number, cumulative points, rolling counts and totals | Values at the team-appearance grain. Cumulative and rolling totals have overlapping windows and cannot be summed across match rows. |
| Historical changes | Whole-number differences for points, numeric rate differences for win rate and points per match. Nullable for incomplete or non-consecutive seasons. |
| Result and freshness labels | W/D/L is a scored-team result code. Fixture result availability and the latest scored date differ from successful warehouse load time. |

The [versioned export contract](dashboard_exports.md) defines the external JSON and Power BI CSV datasets. Report relationships, Power Query and DAX measures remain Stage 11 deliverables.
