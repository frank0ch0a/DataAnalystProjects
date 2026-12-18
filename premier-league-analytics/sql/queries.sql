-- 01. Which clubs earned the most points in each season?
-- Grain: season and club. The standings view uses RANK on points, goal difference and goals for.
-- Expect the top five sporting positions, including ties. Seasons without results have no rank.
SELECT season_id, league_position, team_name, matches_played, points, goal_difference,
       results_complete, latest_scored_date
FROM analytics.v_league_standings
WHERE league_position <= 5
ORDER BY season_id, league_position, team_name;

-- 02. Which clubs had the highest win percentage in 2025/26?
-- Grain: club. DENSE_RANK keeps adjacent ranks for distinct win rates.
-- Expect clubs with at least 10 scored matches. Null rates and division by zero are excluded.
SELECT DENSE_RANK() OVER (ORDER BY win_rate DESC) AS win_rate_rank,
       team_name, wins, matches_played, ROUND(win_rate * 100, 2) AS win_percentage
FROM analytics.v_team_performance
WHERE season_id = '2025-26' AND matches_played >= 10
ORDER BY win_rate_rank, team_name;

-- 03. Which clubs had the best goal difference in 2025/26?
-- Grain: club. Use goals for minus goals against and break display ties by goals scored.
-- Expect the 20 clubs with scored matches. Clubs without scores are excluded.
SELECT team_name, goals_for, goals_against, goal_difference
FROM analytics.v_team_performance
WHERE season_id = '2025-26' AND matches_played > 0
ORDER BY goal_difference DESC, goals_for DESC, team_name;

-- 04. Which clubs earned the most points at home in 2025/26?
-- Grain: club within the home split. Compare total points and expose the match denominator.
-- Expect a ranked home table. Points per match is null when the club has no home results.
SELECT t.team_name, v.matches_played, v.points, ROUND(v.points_per_match, 2) AS points_per_match
FROM analytics.v_team_venue_performance AS v
JOIN analytics.dim_teams AS t USING (team_id)
WHERE v.season_id = '2025-26' AND v.is_home
ORDER BY v.points DESC, t.team_name;

-- 05. Which clubs earned the most points away in 2025/26?
-- Grain: club within the away split. Filter the opposite venue on the same calculation.
-- Expect an away table. Rates use scored away fixtures only and stay null without results.
SELECT t.team_name, v.matches_played, v.points, ROUND(v.points_per_match, 2) AS points_per_match
FROM analytics.v_team_venue_performance AS v
JOIN analytics.dim_teams AS t USING (team_id)
WHERE v.season_id = '2025-26' AND NOT v.is_home
ORDER BY v.points DESC, t.team_name;

-- 06. How did Arsenal's cumulative points and scoring form change in 2025/26?
-- Grain: one scored match from Arsenal's perspective. The trend view uses ROW_NUMBER,
-- SUM OVER and AVG OVER with explicit frames. LAG and LEAD show adjacent recorded matches.
-- Expect a nondecreasing cumulative total. The first prior and last next value are null.
SELECT match_number, match_date, opponent_name, points, cumulative_points,
       LAG(points) OVER (ORDER BY match_number) AS previous_match_points,
       LEAD(points) OVER (ORDER BY match_number) AS next_match_points,
       rolling_match_count, ROUND(rolling_goals_per_match, 2) AS rolling_goals_per_match
FROM analytics.v_team_match_trends
WHERE season_id = '2025-26' AND team_name = 'Arsenal FC'
ORDER BY match_number;

-- 07. How many points did each club earn in its five latest scored games?
-- Grain: season and club. The recent-form view limits the sequence using match number.
-- Expect 0–15 points. With fewer than five results use the available games; empty form is null.
SELECT season_id, team_name, last_five_matches, last_five_points, last_five_form
FROM analytics.v_team_recent_form
WHERE season_id = '2026-27'
ORDER BY last_five_points DESC, team_name;

-- 08. Which clubs had the least variable match points in 2025/26?
-- Grain: club. Compare population standard deviation of match points alongside mean points.
-- Expect the smallest deviations first. HAVING requires at least 10 scored appearances.
-- A low deviation can also describe repeated defeats; mean points distinguishes that pattern.
SELECT team_name, COUNT(*) AS matches_played,
       ROUND(AVG(points), 2) AS points_per_match,
       ROUND(STDDEV_POP(points), 3) AS points_stddev
FROM analytics.v_team_match_results
WHERE season_id = '2025-26'
GROUP BY team_id, team_name
HAVING COUNT(*) >= 10
ORDER BY points_stddev, points_per_match DESC, team_name;

-- 09. Which clubs scored most per match, relative to the league team average?
-- Grain: club. A scalar subquery builds the league's weighted team-appearance baseline.
-- Expect goals-per-appearance rates. Null ratios remain undefined when no scores exist.
SELECT p.team_name, p.goals_for, p.matches_played, ROUND(p.goals_per_match, 2) AS goals_per_match,
       ROUND(p.goals_per_match - (
           SELECT SUM(goals_for)::numeric / NULLIF(SUM(matches_played), 0)
           FROM analytics.v_team_performance
           WHERE season_id = p.season_id
       ), 2) AS above_league_appearance_average
FROM analytics.v_team_performance AS p
WHERE p.season_id = '2025-26' AND p.matches_played > 0
ORDER BY p.goals_per_match DESC, p.team_name;

-- 10. How did club performance change from the previous season?
-- Grain: season and club. The comparison view uses LAG over observed seasons.
-- Expect deltas for consecutive complete seasons only. Partial seasons and gaps have null deltas.
SELECT season_id, team_name, matches_played, points, previous_observed_season, previous_points,
       is_comparable, points_change, ROUND(points_per_match_change, 2) AS points_per_match_change
FROM analytics.v_team_season_comparison
ORDER BY team_name, season_id;

-- 11. What is Arsenal's head-to-head record against Chelsea by season?
-- Grain: season from the selected club's perspective. A CTE filters the ordered team pair.
-- Expect at most two scored games per season. Unscored fixtures do not count as draws.
WITH meetings AS (
    SELECT season_id, match_id, result, goals_for, goals_against
    FROM analytics.v_head_to_head
    WHERE team_name = 'Arsenal FC' AND opponent_name = 'Chelsea FC'
)
SELECT season_id, COUNT(*) AS matches_played,
       SUM(CASE WHEN result = 'W' THEN 1 ELSE 0 END) AS wins,
       SUM(CASE WHEN result = 'D' THEN 1 ELSE 0 END) AS draws,
       SUM(CASE WHEN result = 'L' THEN 1 ELSE 0 END) AS losses,
       SUM(goals_for) AS goals_for, SUM(goals_against) AS goals_against
FROM meetings
GROUP BY season_id
ORDER BY season_id;

-- 12. Which clubs had the greatest gap between home and away win percentages?
-- Grain: season and club. Pivot venue rates with filtered aggregation and compare their gap.
-- Expect a signed percentage-point difference. A club with one undefined split has a null gap.
WITH split AS (
    SELECT v.season_id, v.team_id, t.team_name,
           MAX(v.win_rate) FILTER (WHERE v.is_home) AS home_win_rate,
           MAX(v.win_rate) FILTER (WHERE NOT v.is_home) AS away_win_rate
    FROM analytics.v_team_venue_performance AS v
    JOIN analytics.dim_teams AS t USING (team_id)
    WHERE v.season_id = '2025-26'
    GROUP BY v.season_id, v.team_id, t.team_name
)
SELECT season_id, team_name, ROUND(home_win_rate * 100, 2) AS home_win_percentage,
       ROUND(away_win_rate * 100, 2) AS away_win_percentage,
       ROUND((home_win_rate - away_win_rate) * 100, 2) AS home_minus_away_pp
FROM split
ORDER BY ABS(home_win_rate - away_win_rate) DESC NULLS LAST, team_name;

-- 13. How do we reconcile unique matches when starting from the team-match fact?
-- Grain: season. A fixture has two appearances, so COUNT(DISTINCT ...) eliminates duplication.
-- Expect twice as many appearances as unique matches; absent result seasons are omitted.
SELECT season_id, COUNT(*) AS team_appearances, COUNT(DISTINCT match_id) AS unique_matches
FROM analytics.fact_team_matches
GROUP BY season_id
ORDER BY season_id;

-- Plan example. Check row estimates and buffers for an indexed team/season time series.
-- Data volume and selectivity determine whether PostgreSQL chooses an index.
EXPLAIN (ANALYZE, BUFFERS)
SELECT tm.date_id, tm.match_id, tm.points
FROM analytics.fact_team_matches AS tm
WHERE tm.season_id = '2025-26'
  AND tm.team_id = (SELECT MIN(team_id::text)::uuid
                    FROM analytics.dim_teams WHERE team_name = 'Arsenal FC')
ORDER BY tm.date_id, tm.match_id;
