-- Every row returned here identifies a discrepancy in the analytics layer.
WITH team_totals AS (
    SELECT season_id, SUM(matches_played) AS appearances, SUM(goals_for) AS goals,
           SUM(wins) AS wins, SUM(draws) AS draws, SUM(losses) AS losses, SUM(points) AS points
    FROM analytics.v_team_performance
    GROUP BY season_id
),
recent_reference AS (
    SELECT season_id, team_id, COUNT(*) AS appearances,
           ARRAY_AGG(points::integer ORDER BY match_date DESC, kickoff_time DESC NULLS FIRST, match_id DESC)
               AS points_desc
    FROM analytics.v_team_match_results
    GROUP BY season_id, team_id
),
last_trend AS (
    SELECT season_id, team_id, MAX(match_number) AS matches_played,
           MAX(cumulative_points) AS cumulative_points
    FROM analytics.v_team_match_trends
    GROUP BY season_id, team_id
),
violations AS (
    SELECT l.season_id, 'fixture_and_team_totals_disagree' AS violation, NULL::uuid AS team_id
    FROM analytics.v_league_kpis AS l
    LEFT JOIN team_totals AS t USING (season_id)
    WHERE l.matches_played + l.fixtures_without_score <> l.fixtures_available
       OR l.home_wins + l.away_wins + l.drawn_matches <> l.matches_played
       OR COALESCE(t.appearances, 0) <> 2 * l.matches_played
       OR COALESCE(t.goals, 0) <> l.total_goals
       OR COALESCE(t.wins, 0) <> l.home_wins + l.away_wins
       OR COALESCE(t.losses, 0) <> COALESCE(t.wins, 0)
       OR COALESCE(t.draws, 0) <> 2 * l.drawn_matches
       OR COALESCE(t.points, 0) <> 3 * (l.home_wins + l.away_wins) + 2 * l.drawn_matches

    UNION ALL

    SELECT k.season_id, 'load_metadata_disagrees_with_fixtures', NULL::uuid
    FROM analytics.v_league_kpis AS k
    JOIN analytics.etl_season_loads AS l USING (season_id)
    WHERE k.fixtures_available <> l.fixtures_loaded
       OR k.matches_played <> l.scored_fixtures
       OR k.latest_scored_date IS DISTINCT FROM l.latest_scored_date

    UNION ALL

    SELECT p.season_id, 'final_trend_disagrees_with_team_totals', p.team_id
    FROM analytics.v_team_performance AS p
    LEFT JOIN last_trend AS t USING (season_id, team_id)
    WHERE p.matches_played <> COALESCE(t.matches_played, 0)
       OR p.points <> COALESCE(t.cumulative_points, 0)

    UNION ALL

    SELECT f.season_id, 'recent_form_disagrees_with_last_five_results', f.team_id
    FROM analytics.v_team_recent_form AS f
    LEFT JOIN recent_reference AS r USING (season_id, team_id)
    WHERE f.last_five_matches <> LEAST(5, COALESCE(r.appearances, 0))
       OR f.last_five_points <> COALESCE(
           (SELECT SUM(points) FROM UNNEST(r.points_desc[1:5]) AS recent(points)), 0
       )
)
SELECT season_id, violation, team_id FROM violations
ORDER BY season_id, violation, team_id;
