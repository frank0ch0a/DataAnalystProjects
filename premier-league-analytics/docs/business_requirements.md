# Premier League Analytics business requirements

## Context and business case

A football analyst needs to compare clubs and seasons, explain changes in form, and distinguish an actual performance change from a data gap. Fixture and result records alone do not answer those questions. This project turns the OpenFootball snapshot into a reproducible set of league and club metrics. A public dashboard supports quick exploration, and a Power BI report demonstrates how to reproduce those metrics in a semantic model.

The portfolio succeeds when an analyst can answer a league, club, venue, historical, and head-to-head question from the same dataset, and a reviewer can trace the answer back to a SQL result and verified source coverage.

| Stakeholder or persona | Need | Success measure |
| --- | --- | --- |
| Football analyst | Compare performance and explain changes with match-level evidence. | Each analytical section supports a reproducible answer and shows applicable coverage. |
| Football enthusiast | Explore a club and compare opponents without installing software. | The five web sections work in a public browser without sign-in. |
| Data analyst or BI analyst | Reproduce metrics and audit filter behavior. | SQL, web and Power BI agree on the specified acceptance scenarios when each surface is available. |
| Recruiter or technical reviewer | Inspect the architecture and run the pipeline. | Setup, source, scope and limitations are documented, and the demo is linked once verified. |
| Project owner | Maintain data and approve releases with no paid dependency. | A clean rebuild uses a verified source revision. Failed refreshes preserve the last valid publication. |

## Release scope

The first release covers team fixtures and full-time results for 2023/24, 2024/25, 2025/26 and the available part of 2026/27. It includes League Overview, Team Performance, Home vs Away, Historical Analysis and Head-to-Head on the web and in the Power BI project. The web report uses static files. The Power BI project supports a CSV connection and a PostgreSQL alternative. [Power BI project](../dashboards/powerbi/README.md)

Player metrics, protected media, live updates, forecasts, official standings and administrative points adjustments are outside this release. The source uses names rather than stable club IDs and lacks authoritative fixture statuses for unscored matches. Website publication requires the owner's approval and GitHub Pages access. Verifying the Power BI report requires Windows with a supported Power BI Desktop build.

## Functional requirements and user stories

| ID | User story and required behavior | Acceptance |
| --- | --- | --- |
| FR-01 | As an analyst, I can select a season in League Overview and see matches, total goals, goals per match, standings, leading teams, goal distribution and recent results. | AC-01, AC-02, AC-03 |
| FR-02 | As a supporter, I can select a team and see points, W/D/L, goals, recent form and cumulative progress. | AC-04, AC-05 |
| FR-03 | As an analyst, I can compare a club's home and away points, win rates and goals. | AC-06 |
| FR-04 | As an analyst, I can compare seasons and see why a partial or non-consecutive prior season has no deltas. | AC-07 |
| FR-05 | As a supporter, I can select two different clubs and see their scored meetings, result distribution and goal comparison from the first club's perspective. | AC-08 |
| FR-06 | As a web user, I can search teams, sort tables, reset filters and download the rows currently in the active table under its filters. | AC-09 |
| FR-07 | As a reviewer, I can identify the source revision, result coverage and last successful load and distinguish an unavailable result from a scoreless draw. | AC-02, AC-10 |
| FR-08 | As a BI analyst, I can open the report, choose its CSV or PostgreSQL connection, refresh it and check equivalent filters and metrics. | AC-11 |

## Nonfunctional requirements

| ID | Requirement | Acceptance |
| --- | --- | --- |
| NFR-01 | Public access on GitHub Pages from a browser without an application account or live database connection. The first release requires the owner's deployment approval. | AC-12 |
| NFR-02 | Keyboard-operable filters, navigation and table controls, visible focus, readable labels, and layouts usable on desktop and a narrow mobile viewport. | AC-13 |
| NFR-03 | Export only necessary public fields and approved assets. Keep credentials, raw captures and synthetic test rows out of the deployment. Season-specific data can be loaded separately to limit initial downloads. | AC-14 |
| NFR-04 | Rebuild from a known source revision. Validate completeness and integrity before publishing. A failed refresh leaves the previous published version available. | AC-14 |
| NFR-05 | Use English public labels. Apply the same ratio, filter and rounding rules across SQL, the web and Power BI. | AC-01, AC-06, AC-11 |

## Business rules

- **BR-01 Match grain.** Count scored fixtures once at league level and twice only for league-wide team appearances. Club results use one appearance per match for the selected team. Unknown full-time scores contribute to fixture coverage but produce zero appearances and no result or points.
- **BR-02 Scoring.** Points are 3 for a win, 1 for a draw and 0 for a loss. Rank the season by points, goal difference and goals for in descending order. Exact ties share a rank. Use the label *Calculated standings*. Club filters narrow displayed ranking rows while preserving their season rank. Date and venue filters do not define a replacement league position.
- **BR-03 Rates.** Compute ratios from numerator and denominator under the same supported filters. A zero denominator yields blank. Counts, scores and points are integers. Percentages and per-match rates retain precision internally and round only for display, normally to two decimals. Differences in percentages are displayed in percentage points.
- **BR-04 History.** Use `match_date`, then kickoff time with missing times last, then match ID to determine sequence within one season and team. Last-five form uses the latest up to five scored appearances. Cumulative points add the current and prior scored appearances. Show the value on its match date. Sum the underlying points if aggregating over a period.
- **BR-05 Historical comparison.** Show absolute season totals where available. Only report year-over-year deltas against the previous consecutive complete season. Treat 2026/27 as partial until the verified data shows full coverage.
- **BR-06 Freshness.** Display match coverage and the last scored date separately from the successful warehouse load time. A new load can reproduce an older source revision and does not imply new match results.
- **BR-07 Export scope.** Export the active table's filtered rows, in its current sort order, using the table's grain and labels. The date and venue rules for the table apply to its CSV as well.

### Filter policy

| Section | Active filters and scope |
| --- | --- |
| League Overview | Season selects the full-season KPI reference and standings. An optional date range filters recent results and goal distribution only. |
| Team Performance | Season and team define the full-season recent form and cumulative series. A date range clips the visible series and filters match-based cards and history. Home/away can filter those cards and history. It does not recompute the full-season trend or recent form. |
| Home vs Away | Season, team and optional date range apply to both venue buckets. Keep both sides visible for comparison. Show unobserved splits with blank rates. |
| Historical Analysis | Team and season selection drive season totals. Complete consecutive results are required for year-over-year deltas. Date and venue are outside the season-comparison context. |
| Head-to-Head | Select two distinct teams and apply any season, date and venue filters to both the summary and visible rows. Venue refers to the first team. With no scored meetings, counts are zero and rates are blank. |

## KPI contract

`F` means scored fixture rows and `T` means scored team appearances in the active context. A metric uses the filters defined above for its section. Season-level views are references for their full season context. With narrower filters, aggregate the corresponding fixture or team-appearance rows. The DAX measures are defined in TMDL and can be compared with SQL in Power BI Desktop. [Validation queries](../dashboards/powerbi/validation.dax)

| KPI | DAX measure | Formula and grain |
| --- | --- | --- |
| K01 | Total Matches | Count scored `F`, or distinct match IDs in `T` when the filter is a team or opponent. |
| K02 | Total Team Appearances | Count `T`. Equals twice K01 only with both participants present. |
| K03 | Total Wins | Count `T` where result is W. For league match outcomes use one result per `F`. |
| K04 | Total Draws | Count `T` where result is D. A league draw counted per fixture appears twice in `T`. |
| K05 | Total Losses | Count `T` where result is L. |
| K06 | Total Points | Sum `T.points`. |
| K07 | Total Goals Scored | Sum `T.goals_for` for team context. League total uses home plus away goals once per `F`. |
| K08 | Total Goals Conceded | Sum `T.goals_against` for team context. |
| K09 | Goal Difference | K07 in team context minus K08. |
| K10 | Win Percentage | K03 divided by K02. |
| K11 | Draw Percentage | K04 divided by K02. |
| K12 | Loss Percentage | K05 divided by K02. |
| K13 | Average Goals per Match | Team goals for divided by scored team appearances, or league goals divided by scored fixtures in league context. |
| K14 | Home Win Percentage | Home wins divided by scored home appearances in `T`. |
| K15 | Away Win Percentage | Away wins divided by scored away appearances in `T`. |
| K16 | Home Points | Sum points over home `T`. |
| K17 | Away Points | Sum points over away `T`. |
| K18 | Points per Match | K06 divided by K02 for the selected club or split. |
| K19 | Last Five Matches Points | Sum points from the last up to five scored `T` for a season and team. |
| K20 | Cumulative Points | Sum points from the first scored appearance through the current match under BR-04. |
| K21 | League Position | Rank with ties by BR-02. When the selected season has no scored fixtures, leave blank. |
| K22 | Season-over-Season Performance | Current minus previous points, win rate or points per match for comparable seasons under BR-05. Rate differences use percentage points when displayed. |
| K23 | Result Coverage / Latest Scored Date | Count scored fixtures divided by known fixture count at season grain. Show maximum scored fixture date and independent UTC load timestamp. Unscored fixtures are the known fixture count minus K01 in the season context. |

## Traceability

| Requirement | KPI | SQL reference | DAX parity case | Visualization | Acceptance |
| --- | --- | --- | --- | --- | --- |
| FR-01 | K01, K07, K13, K21 | `v_league_kpis`, `v_league_standings`, `fact_fixtures` | Same KPI IDs | League cards, standings, distribution and recent results | AC-01, AC-02, AC-03 |
| FR-02 | K02–K12, K18–K20 | `v_team_performance`, `v_team_match_results`, `v_team_match_trends`, `v_team_recent_form` | Same KPI IDs | Team cards, recent-form strip, cumulative line and match table | AC-04, AC-05 |
| FR-03 | K07, K08, K14–K18 | `v_team_venue_performance`, `v_team_match_results` | Same KPI IDs | Home and away cards and bars | AC-06 |
| FR-04 | K06, K10, K18, K21, K22 | `v_team_season_comparison`, `v_league_standings` | Same KPI IDs | Historical table, rankings and trend comparison | AC-07 |
| FR-05 | K01, K03–K05, K07, K08 | `v_head_to_head` | Same KPI IDs with team/opponent roles | H2H cards and history table | AC-08 |
| FR-06 | Active table metrics | Filtered source view for the active section | Web CSV and row-level report review | Search, sorting, reset and CSV | AC-09 |
| FR-07 | K23 | `v_league_kpis`, `etl_season_loads` | Same KPI IDs and provenance fields | Coverage note and load timestamp | AC-02, AC-10 |
| FR-08 | K01–K23 | Applicable views above | CSV and PostgreSQL alternatives | Five PBIR pages | AC-11 |
| NFR-01, NFR-02 | Interaction rather than a metric | Published build verification | Desktop validation is separate | Public web and keyboard access | AC-12, AC-13 |
| NFR-03, NFR-04, NFR-05 | K01, K13 and K23 as cross-surface checks | `v_league_kpis`, `etl_season_loads` | Equivalent typed inputs and measures | Site artifact and freshness label | AC-01, AC-06, AC-11, AC-14 |

## Acceptance scenarios

| Test | Given and action | Expected outcome | Stage 7 evidence |
| --- | --- | --- | --- |
| AC-01 | Select the audited 2025/26 snapshot in League Overview. | 380 scored fixtures, 1,045 goals and 2.75 goals per match. The corresponding team rows number 760. | SQL reference verified. Display parity pending. |
| AC-02 | Select the audited 2026/27 snapshot. | 50 scored and 330 unscored fixtures, latest scored date 2026-09-20 and partial results prominently indicated. | SQL reference verified. Display pending. |
| AC-03 | Select 2025/26 and apply an optional display filter to the standings. | Arsenal has 85 points and the calculated position 1. Display filters retain the underlying season position. Sporting ties share a position. | SQL totals/ties checked. Filter interaction pending. |
| AC-04 | Use a synthetic sequence of points 3, 0, 1, 3, 3, 1. | Final cumulative total is 11 and last-five points is 8. The last-five sequence is LDWWD for the synthetic results. | SQL integration verified. Display parity pending. |
| AC-05 | Use a team and date/venue filter with no scored matches. | Additive card counts are zero, rates blank, and the history shows an empty state. | SQL no-score reference verified. Interactive filter behavior pending. |
| AC-06 | Use the synthetic club with three scored home games and three away games. | The split returns 4 home points and 7 away points. Points per match display as 1.33 and 2.33 respectively. | SQL integration verified. Display parity pending. |
| AC-07 | Compare the synthetic complete consecutive seasons, then a gap and the partial real season. | Valid points delta is −5 in the consecutive case. Gap and partial comparisons show blank deltas. | SQL integration and warehouse references verified. Display pending. |
| AC-08 | Select the two clubs in the synthetic two-meeting season and then reverse the selection. | Two meetings in each orientation, with wins/losses and goals for/against mirrored. Selecting the same club twice cannot run a comparison. | SQL directed grain verified. Reverse/duplicate control pending. |
| AC-09 | Set filters, sort a table, export, then reset. | CSV rows and their order match the visible filtered table, and reset restores the section defaults. | Pending web implementation. |
| AC-10 | Reprocess the identical bundle and compare provenance and coverage. | Last scored date and unchanged successful load timestamp remain stable. A later refresh can update load time independently of score coverage. | Identical-load SQL behavior verified. Display pending. |
| AC-11 | In Power BI Desktop, open the project and run AC-01 through AC-08 and AC-10 using the applicable filters, then switch the data connection. | CSV and PostgreSQL produce consistent results. The five pages refresh and navigate correctly. | Static report validation passed. Windows refresh, DAX and visual checks are pending. |
| AC-12 | After approved deployment, open the Pages URL in a signed-out browser. | Five sections load without a local PostgreSQL instance or created account. | Pending deployment approval and verification. |
| AC-13 | Navigate by keyboard and test desktop and narrow layouts. | Focus remains visible, filters and reset work, status is communicated, and page navigation stays usable. | Pending web implementation. |
| AC-14 | Inspect the Pages payload and simulate a source or integrity failure during refresh. | Only approved assets and export data are in the artifact. No partial deployment replaces the last valid version. | Source authorization and warehouse rejection tested. Artifact and deployment continuity pending. |

## Risks and release decisions

| Risk | Handling |
| --- | --- |
| The active season has stale results in the pinned snapshot. | Label partial coverage with the latest result date and keep incomplete seasons out of full-season deltas. |
| A source name changes or the shape of the result changes. | Validate the source contract, review a new revision and require a verified club alias when normalization is insufficient. |
| Power BI runtime is unavailable on the Mac. | Deliver web independently and record template or Windows validation needs separately. |
| Data policy or GitHub Pages configuration changes. | Publish only approved OpenFootball-derived exports and verify Pages settings with the owner before enabling deployment. |
| Duplicated matches or mismatched aggregates alter rankings. | Reconcile the two fact grains and run the parity cases before accepting each presentation surface. |

## Data release process

```mermaid
flowchart LR
    A[Select approved OpenFootball revision] --> B[Extract and validate season captures]
    B --> C[Transform and load PostgreSQL]
    C --> D{Coverage and KPI checks pass?}
    D -->|Yes| E[Build approved web and Power BI exports]
    D -->|No| F[Record failure and retain prior publication]
    E --> G{Web publication authorized?}
    G -->|Yes| H[Deploy and verify public site]
    G -->|Pending| I[Keep verified build available locally]
    E --> J[Verify report separately in Power BI Desktop]
```

Use the [SQL reference values](sql_analytics.md), [warehouse dictionary](data_dictionary.md) and [implementation ledger](implementation_status.md) to distinguish verified data rules from pending presentation and publication tests.
