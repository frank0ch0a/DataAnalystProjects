# Premier League Analytics in Power BI

Open [PremierLeagueAnalytics.pbip](PremierLeagueAnalytics.pbip) in a current 64-bit **Power BI Desktop for Windows**. The project contains five report pages in PBIR, a TMDL semantic model, Power Query connections and DAX measures. The PBIR and model passed static validation on macOS. Opening, refreshing and visually reviewing the report in Desktop is pending. [Power BI Project format](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview) · [PBIR report folder](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report) · [TMDL](https://learn.microsoft.com/en-us/analysis-services/tmdl/tmdl-overview)

## Refresh from CSV

1. Run `python -m src.pipeline --export-only` from the project directory with the populated warehouse available. Copy `dashboards/powerbi/data` to Windows as a unit, including the manifest and its referenced `releases` directory. A Power BI refresh from this directory requires access to the CSV files only. [Export guide](../../docs/dashboard_exports.md)
2. Open the PBIP and use **Home → Transform data → Edit parameters**. Set `DataMode` to `CSV` and `CsvRoot` to the absolute directory containing `manifest.json`. The repository default for `CsvRoot` is blank. Confirm any data-source privacy prompts in Desktop and apply changes.
3. Refresh the model, open the five pages and run [validation.dax](validation.dax) in DAX query view. Capture the Power BI build, results and screenshots once verified. Use **File → Save As** to create `PremierLeagueAnalytics.pbix` if needed and keep it local until distribution is approved.

An earlier CSV release without `team_season_standings.csv` needs to be regenerated. The shared Power Query functions and parameters are in [expressions.tmdl](PremierLeagueAnalytics.SemanticModel/definition/expressions.tmdl).

## Refresh from PostgreSQL

Set `DataMode` to `PostgreSQL` and configure `PostgresHost`, `PostgresPort` and `PostgresDatabase`. Supply database credentials in Desktop. The connection uses an import model and reads the warehouse's loaded seasons. To compare it with a scoped CSV export, select the same seasons in Desktop or regenerate CSV for the entire warehouse. A loopback address can reach PostgreSQL running on the same Windows host. For PostgreSQL running on a separate Mac, use the CSV method or an authorized secure connection. [Local PostgreSQL setup](../../docs/postgresql.md) · [Power Query PostgreSQL connector](https://learn.microsoft.com/en-us/power-query/connectors/postgresql)

## Layout and filter behavior

| Page | Analysis and filter policy |
| --- | --- |
| League Overview | League totals, coverage, scored cutoff and calculated standings use the selected season. A date range filters goal distribution and latest scored results. Club rankings use the full season snapshot and are provisional for a partial season. |
| Team Performance | Season and club select the trend and recent form. Date and venue filter the point, win and goal cards and match history. Date clips the trend display while the cumulative and rolling measures include earlier scored appearances. The last-five cards use the full season. |
| Home vs Away | Season, club and date apply to both venue buckets. The venue selector narrows the team table. The side-by-side comparisons retain both sides. |
| Historical Analysis | Season and club apply to the comparisons. The rankings matrix retains all clubs. Points change is shown for two consecutive complete seasons. |
| Head-to-Head | The two club slicers use separate roles. Season, date and venue narrow the scored meetings from the first club's perspective. Choose distinct clubs to evaluate the matchup. |

The initial league and club views use complete 2025/26 results. Club examples use Arsenal FC and the head-to-head example uses Arsenal FC and Chelsea FC across the available seasons. Use the slicer clear control to remove an individual selection. Native tabs and the page navigator switch pages. The report has configured interaction overrides for the venue comparisons, league standings and head-to-head charts. A single reset bookmark and visible behavior of those interactions remain to be checked on Windows.

## Measures and SQL equivalents

The canonical formulas and model descriptions are in [fact_team_matches.tmdl](PremierLeagueAnalytics.SemanticModel/definition/tables/fact_team_matches.tmdl). Measures are grouped by purpose. SQL definitions live in [views.sql](../../sql/views.sql), with examples in [queries.sql](../../sql/queries.sql).

| Measures | Definition, filter context and equivalent SQL |
| --- | --- |
| Total Matches | Count scored fixtures at league grain. Under a club, opponent or venue filter, count distinct appearance fixture IDs. Use `COUNT(*)` on scored `fact_fixtures` or `COUNT(DISTINCT match_id)` on filtered `fact_team_matches`. |
| Total Team Appearances | Count club appearances in filter context. Use `COUNT(*)` on `fact_team_matches`. |
| Total Wins, Total Draws, Total Losses | Count appearances with W, D or L in filter context. Use `COUNT(*) FILTER (WHERE result = ...)` on filtered appearances. League draws at match grain instead use a single fixture outcome. |
| Total Points | Sum the 3/1/0 points of scoped appearances. Equivalent to `SUM(points)` on filtered appearances. |
| Total Goals Scored, Total Goals Conceded | Sum goals for or against in perspective context. League-wide goals use `SUM(home_goals + away_goals)` once per scored fixture. League conceded equals the league goal total. |
| Goal Difference | Subtract scoped goals conceded from goals scored. Equivalent to `SUM(goals_for - goals_against)` for the applicable appearance scope. |
| Win Percentage, Draw Percentage, Loss Percentage | Divide the respective result counts by scoped appearances. Use the SQL count of a specific result divided by `NULLIF(COUNT(*), 0)`. |
| Average Goals per Match | Divide league goals by scored fixtures, or perspective goals by appearance count. Use `v_league_kpis` or aggregate `goals_for` over scoped appearances. |
| Home Win Percentage, Away Win Percentage | Divide venue-specific wins by scored appearances for that venue. See `v_team_venue_performance.win_rate`. Existing venue filters intersect the measures' venue predicates. |
| Home Points, Away Points | Sum scoped points in the named venue using the same filter intersection. See `v_team_venue_performance.points`. |
| Points per Match | Divide points by scored appearances in the same context. See `v_team_performance.points_per_match` and `v_team_venue_performance.points_per_match`. |
| Last Five Matches Points, Recent Form | Use the latest five scored appearances in one club and season using the fixture chronology key. The date, venue and opponent filters are ignored for these full-snapshot measures. See `v_team_recent_form`. |
| Cumulative Points, Rolling Points per Match | Evaluate one club and season as of each scored match date. Date limits the displayed dates. Both measures retain appearances at all venues through the current date. See `v_team_match_trends`. |
| League Position | Read the SQL rank for the selected club and season. `v_league_standings` applies points, goal difference and goals for with shared ranks for ties. Date, venue and opponent cannot change this rank. |
| Season-over-Season Performance | Current points minus the immediately previous season's points for the same club when both seasons are complete. See `v_team_season_comparison.points_change`. |
| Scored Coverage, Season Status, Last Scored Date, Last Refresh UTC | Count scored versus available fixtures and show the season completeness flag and provenance timestamps. See `v_league_kpis` and `etl_season_loads`. |
| H2H matches, results and goals | Evaluate the equivalent appearance measures for one distinct club and opponent. See `v_head_to_head`. |

Additive totals use zero when the active scope has no scored rows. `DIVIDE` returns blank for a missing or zero denominator. Recent-form points are zero for a valid club-season with no scored appearances. Missing trend dates, unavailable ranks, incomparable season deltas and invalid matchups return blank. A valid matchup with no scored meetings returns zero counts.

## Validation evidence

| Scenario | PostgreSQL reference |
| --- | --- |
| 2025/26 league totals | 380 scored fixtures, 760 appearances, 1,045 goals, 2.75 goals per match |
| 2026/27 audited snapshot | 50 scored, 330 without a result, 141 goals, last score date 2026-09-20 |
| Arsenal FC, 2025/26 home through 2025-12-31 | 10 matches, 28 points. Full season rank 1, 85 total points, 15 points from the latest five, and +11 points against 2024/25 |
| Arsenal FC versus Chelsea FC, all loaded seasons | 7 meetings, 4 wins, 3 draws, 0 losses, 14 goals for, 6 against |
| 2026/27 season comparison | Blank points change while results are partial |

Refresh and compare these results in Desktop using [validation.dax](validation.dax). Also switch the connection to PostgreSQL, refresh with the same scope and check the same queries. Confirm the date and venue overrides, navigation, sorting and the invalid matchup state. Screenshots and a PBIX can be produced once the Desktop checks pass.

The base report theme was emitted by Microsoft's report authoring CLI under its included [MIT license](LICENSE-Microsoft.txt). The custom palette matches the web dashboard and uses no club logos.
