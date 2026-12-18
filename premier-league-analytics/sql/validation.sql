-- A valid warehouse returns no rows. Check the facts against the source fixture.
WITH violations AS (
    SELECT
        f.match_id,
        'scored_fixture_requires_two_team_rows' AS violation
    FROM analytics.fact_fixtures AS f
    LEFT JOIN analytics.fact_team_matches AS tm ON tm.match_id = f.match_id
    WHERE f.result_status = 'scored'
    GROUP BY f.match_id
    HAVING COUNT(tm.match_id) <> 2

    UNION ALL

    SELECT tm.match_id, 'team_row_for_unscored_fixture'
    FROM analytics.fact_team_matches AS tm
    JOIN analytics.fact_fixtures AS f ON f.match_id = tm.match_id
    WHERE f.result_status = 'score_unavailable'

    UNION ALL

    SELECT tm.match_id, 'team_or_score_does_not_match_fixture'
    FROM analytics.fact_team_matches AS tm
    JOIN analytics.fact_fixtures AS f ON f.match_id = tm.match_id
    WHERE f.result_status = 'scored'
      AND ROW(tm.team_id, tm.opponent_team_id, tm.goals_for, tm.goals_against)
          IS DISTINCT FROM ROW(
              CASE WHEN tm.is_home THEN f.home_team_id ELSE f.away_team_id END,
              CASE WHEN tm.is_home THEN f.away_team_id ELSE f.home_team_id END,
              CASE WHEN tm.is_home THEN f.home_goals ELSE f.away_goals END,
              CASE WHEN tm.is_home THEN f.away_goals ELSE f.home_goals END
          )

    UNION ALL

    SELECT f.match_id, 'fixture_outside_season_dates'
    FROM analytics.fact_fixtures AS f
    JOIN analytics.dim_season AS s ON s.season_id = f.season_id
    WHERE f.match_date NOT BETWEEN s.start_date AND s.end_date
)
SELECT match_id, violation FROM violations ORDER BY match_id, violation;
