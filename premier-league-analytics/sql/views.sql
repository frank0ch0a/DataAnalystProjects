BEGIN;

-- Season KPIs use the fixture grain, so goals and matches are counted once.
CREATE OR REPLACE VIEW analytics.v_league_kpis AS
WITH totals AS (
    SELECT season_id, COUNT(*) AS fixtures_available,
           COUNT(*) FILTER (WHERE result_status = 'scored') AS matches_played,
           COUNT(*) FILTER (WHERE result_status = 'score_unavailable') AS fixtures_without_score,
           COUNT(*) FILTER (WHERE home_goals = away_goals) AS drawn_matches,
           COUNT(*) FILTER (WHERE home_goals > away_goals) AS home_wins,
           COUNT(*) FILTER (WHERE away_goals > home_goals) AS away_wins,
           SUM(home_goals::bigint + away_goals) AS total_goals,
           MAX(match_date) FILTER (WHERE result_status = 'scored') AS latest_scored_date
    FROM analytics.fact_fixtures
    GROUP BY season_id
)
SELECT s.season_id, s.season_name,
       COALESCE(t.fixtures_available, 0) AS fixtures_available,
       COALESCE(t.matches_played, 0) AS matches_played,
       2 * COALESCE(t.matches_played, 0) AS team_appearances,
       COALESCE(t.fixtures_without_score, 0) AS fixtures_without_score,
       COALESCE(t.drawn_matches, 0) AS drawn_matches,
       COALESCE(t.home_wins, 0) AS home_wins, COALESCE(t.away_wins, 0) AS away_wins,
       COALESCE(t.total_goals, 0) AS total_goals,
       t.total_goals::numeric / NULLIF(t.matches_played, 0) AS goals_per_match,
       t.matches_played::numeric / NULLIF(t.fixtures_available, 0) AS result_coverage,
       t.latest_scored_date, COALESCE(l.results_complete, false) AS results_complete,
       l.source_revision, l.loaded_at
FROM analytics.dim_season AS s
LEFT JOIN totals AS t USING (season_id)
LEFT JOIN analytics.etl_season_loads AS l USING (season_id);

-- Venue rows keep clubs and venues that have fixtures but no scored appearances.
CREATE OR REPLACE VIEW analytics.v_team_venue_performance AS
WITH assignments AS (
    SELECT match_id, season_id, home_team_id AS team_id, true AS is_home
    FROM analytics.fact_fixtures
    UNION ALL
    SELECT match_id, season_id, away_team_id, false
    FROM analytics.fact_fixtures
),
totals AS (
    SELECT a.season_id, a.team_id, a.is_home,
           COUNT(*) AS fixtures_available,
           COUNT(tm.match_id) AS matches_played,
           COUNT(*) FILTER (WHERE tm.result = 'W') AS wins,
           COUNT(*) FILTER (WHERE tm.result = 'D') AS draws,
           COUNT(*) FILTER (WHERE tm.result = 'L') AS losses,
           COALESCE(SUM(tm.goals_for), 0) AS goals_for,
           COALESCE(SUM(tm.goals_against), 0) AS goals_against,
           COALESCE(SUM(tm.points), 0) AS points
    FROM assignments AS a
    LEFT JOIN analytics.fact_team_matches AS tm USING (match_id, team_id)
    GROUP BY a.season_id, a.team_id, a.is_home
)
SELECT totals.*, goals_for - goals_against AS goal_difference,
       wins::numeric / NULLIF(matches_played, 0) AS win_rate,
       points::numeric / NULLIF(matches_played, 0) AS points_per_match,
       goals_for::numeric / NULLIF(matches_played, 0) AS goals_per_match
FROM totals;

CREATE OR REPLACE VIEW analytics.v_team_performance AS
WITH totals AS (
    SELECT season_id, team_id,
           SUM(fixtures_available)::bigint AS fixtures_available,
           SUM(matches_played)::bigint AS matches_played,
           SUM(wins)::bigint AS wins, SUM(draws)::bigint AS draws, SUM(losses)::bigint AS losses,
           SUM(goals_for)::bigint AS goals_for, SUM(goals_against)::bigint AS goals_against,
           SUM(goal_difference)::bigint AS goal_difference, SUM(points)::bigint AS points
    FROM analytics.v_team_venue_performance
    GROUP BY season_id, team_id
)
SELECT totals.*, teams.team_name,
       wins::numeric / NULLIF(matches_played, 0) AS win_rate,
       draws::numeric / NULLIF(matches_played, 0) AS draw_rate,
       losses::numeric / NULLIF(matches_played, 0) AS loss_rate,
       points::numeric / NULLIF(matches_played, 0) AS points_per_match,
       goals_for::numeric / NULLIF(matches_played, 0) AS goals_per_match
FROM totals
JOIN analytics.dim_teams AS teams USING (team_id);

-- Equal sporting criteria share a position. The consumer may sort on team_name.
CREATE OR REPLACE VIEW analytics.v_league_standings AS
SELECT p.*, l.latest_scored_date, l.results_complete,
       CASE WHEN l.matches_played > 0 THEN
           RANK() OVER (
               PARTITION BY p.season_id
               ORDER BY p.points DESC, p.goal_difference DESC, p.goals_for DESC
           )
       END AS league_position
FROM analytics.v_team_performance AS p
JOIN analytics.v_league_kpis AS l USING (season_id);

-- Shared match grain for result history and chronological windows.
CREATE OR REPLACE VIEW analytics.v_team_match_results AS
SELECT tm.match_id, tm.season_id, tm.date_id, f.match_date, f.kickoff_time, f.matchday,
       tm.team_id, team.team_name, tm.opponent_team_id, opponent.team_name AS opponent_name,
       tm.is_home, tm.goals_for, tm.goals_against, tm.goal_difference, tm.result, tm.points
FROM analytics.fact_team_matches AS tm
JOIN analytics.fact_fixtures AS f USING (match_id)
JOIN analytics.dim_teams AS team ON team.team_id = tm.team_id
JOIN analytics.dim_teams AS opponent ON opponent.team_id = tm.opponent_team_id;

CREATE OR REPLACE VIEW analytics.v_team_match_trends AS
SELECT r.*,
       ROW_NUMBER() OVER team_order AS match_number,
       SUM(points) OVER (team_order ROWS UNBOUNDED PRECEDING) AS cumulative_points,
       SUM(goals_for) OVER (team_order ROWS UNBOUNDED PRECEDING) AS cumulative_goals_for,
       COUNT(*) OVER last_five AS rolling_match_count,
       SUM(points) OVER last_five AS rolling_points,
       AVG(points) OVER last_five AS rolling_points_per_match,
       AVG(goals_for) OVER last_five AS rolling_goals_per_match
FROM analytics.v_team_match_results AS r
WINDOW team_order AS (
    PARTITION BY season_id, team_id
    ORDER BY match_date, kickoff_time NULLS LAST, match_id
),
last_five AS (team_order ROWS BETWEEN 4 PRECEDING AND CURRENT ROW);

CREATE OR REPLACE VIEW analytics.v_team_recent_form AS
SELECT p.season_id, p.team_id, p.team_name,
       COUNT(r.match_id) AS last_five_matches,
       COALESCE(SUM(r.points), 0) AS last_five_points,
       STRING_AGG(r.result, '' ORDER BY r.match_number) AS last_five_form
FROM analytics.v_team_performance AS p
LEFT JOIN analytics.v_team_match_trends AS r
    ON r.season_id = p.season_id AND r.team_id = p.team_id
   AND r.match_number > p.matches_played - 5
GROUP BY p.season_id, p.team_id, p.team_name;

-- The previous observed season may be non-consecutive after a relegation.
CREATE OR REPLACE VIEW analytics.v_team_season_comparison AS
WITH history AS (
    SELECT p.season_id, p.team_id, p.team_name, p.matches_played, p.points,
           p.win_rate, p.points_per_match, l.results_complete,
           LAG(p.season_id) OVER club_seasons AS previous_observed_season,
           LAG(p.matches_played) OVER club_seasons AS previous_matches_played,
           LAG(p.points) OVER club_seasons AS previous_points,
           LAG(p.win_rate) OVER club_seasons AS previous_win_rate,
           LAG(p.points_per_match) OVER club_seasons AS previous_points_per_match,
           LAG(l.results_complete) OVER club_seasons AS previous_results_complete
    FROM analytics.v_team_performance AS p
    JOIN analytics.v_league_kpis AS l USING (season_id)
    WINDOW club_seasons AS (PARTITION BY p.team_id ORDER BY p.season_id)
),
comparisons AS (
    SELECT history.*,
           COALESCE(
               results_complete AND previous_results_complete
               AND LEFT(season_id, 4)::integer = LEFT(previous_observed_season, 4)::integer + 1,
               false
           ) AS is_comparable
    FROM history
)
SELECT comparisons.*,
       CASE WHEN is_comparable THEN points - previous_points END AS points_change,
       CASE WHEN is_comparable THEN win_rate - previous_win_rate END AS win_rate_change,
       CASE WHEN is_comparable THEN points_per_match - previous_points_per_match END
           AS points_per_match_change
FROM comparisons;

-- Ordered team and opponent IDs select exactly one perspective of each match.
CREATE OR REPLACE VIEW analytics.v_head_to_head AS
SELECT season_id, match_id, match_date, kickoff_time,
       team_id, team_name, opponent_team_id, opponent_name,
       is_home, goals_for, goals_against, result, points
FROM analytics.v_team_match_results;

COMMIT;
