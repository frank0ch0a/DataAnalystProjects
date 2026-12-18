# SQL analytics

Apply `sql/views.sql` after [initializing PostgreSQL](postgresql.md) and [loading the warehouse](pipeline.md). Run the query examples and the reconciliation script from Bash or Zsh.

```sh
docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/views.sql
docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/queries.sql
docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/analytics_validation.sql
```

The reconciliation script should return zero rows. It compares fixture and team results, points, load provenance, final cumulative totals and last-five form. The views are ordinary PostgreSQL views that reflect the latest committed warehouse transaction.

## View contract

| View in `analytics` | Grain | Measures and behavior |
| --- | --- | --- |
| `v_league_kpis` | Season | Scored matches, fixture coverage, recorded goals, venue wins, draws, load revision and latest scored date. |
| `v_team_venue_performance` | Season, team, home/away flag | Games, points, W/D/L and goal splits. Calendar fixtures preserve teams with no scored matches. |
| `v_team_performance` | Season and team | Totals and per-match rates aggregated across venues. |
| `v_league_standings` | Season and team | Calculated rank by points, goal difference and goals for. Sporting ties share the same rank. An entire season without results has null positions. |
| `v_team_match_results` | Scored fixture and team | Named club and opponent, date, kickoff, venue, goals, result and points. |
| `v_team_match_trends` | Scored fixture and team | Match number, cumulative points and goals, and rolling points and goals over up to five games. |
| `v_team_recent_form` | Season and team | Points, number of games and W/D/L sequence for the last five scored matches in chronological order. |
| `v_team_season_comparison` | Season and team | Previous observed season and deltas only for two consecutive, complete seasons. A club absent for a season retains its previous observed season without a delta. |
| `v_head_to_head` | Scored fixture and ordered team perspective | Select one team and one opponent to count each meeting once. |

## KPI interpretation

League KPIs use the fixture grain, with one row per match. The team fact has two perspectives per scored fixture. Count distinct match IDs when computing league matches from it, and sum only goals for across both perspectives to reconstruct league goals. Points follow 3/1/0, so a drawn match contributes two league-wide points, and a decisive match contributes three.

Win, draw and loss rates are fractions of scored team appearances. The examples multiply by 100 to display percentages. Rates are null when the denominator is zero. Empty result sets retain zero additive totals where a fixture or team roster exists. Goal difference uses goals for minus goals against. Unscored fixtures contribute only to schedule coverage.

The standings reflect OpenFootball results. They exclude administrative deductions and any further official tiebreakers. Use the full-season view for the league position. Filtering its rows keeps that position. Recalculating a ranking over a selected venue or date range defines a different metric.

Windows partition by season and team and order by match date, kickoff time and stable match ID. The `ROWS` frame counts appearances even if games share a date. For example, six consecutive points values of `3, 0, 1, 3, 3, 1` yield 11 cumulative points, while the last five contribute 8. The cumulative total appears on the corresponding match row and should never be summed across match rows. The early rolling averages use the available games. If kickoff is missing, it sorts after known kickoffs on that date.

## Verified reference results

Source revision `254520874b77d916d77ce64888e7889963b4efc6`. These are snapshot-based analytical results.

| Season | Matches with score | Goals | Fixtures without score | Leading club in the calculated table | Points |
| --- | ---: | ---: | ---: | --- | ---: |
| 2023/24 | 380 | 1,246 | 0 | Manchester City FC | 91 |
| 2024/25 | 380 | 1,115 | 0 | Liverpool FC | 84 |
| 2025/26 | 380 | 1,045 | 0 | Arsenal FC | 85 |
| 2026/27, partial through 2026-09-20 | 50 | 141 | 330 | Manchester City FC | 15 |

`sql/queries.sql` includes league positions, win rates, goal difference, venue splits, match trends, recent form, consistency, scoring rates, season comparison and head-to-head. Its final `EXPLAIN (ANALYZE, BUFFERS)` ran an indexed team/season lookup. PostgreSQL used the season/team/date index to find 38 Arsenal appearances for 2025/26. Node choice and timing may change with data size, statistics and cache state.
