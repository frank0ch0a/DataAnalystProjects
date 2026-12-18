BEGIN;

CREATE INDEX IF NOT EXISTS fact_fixtures_season_date_idx
    ON analytics.fact_fixtures (season_id, date_id);

CREATE INDEX IF NOT EXISTS fact_fixtures_date_idx
    ON analytics.fact_fixtures (date_id);

CREATE INDEX IF NOT EXISTS fact_fixtures_home_team_idx
    ON analytics.fact_fixtures (home_team_id);

CREATE INDEX IF NOT EXISTS fact_fixtures_away_team_idx
    ON analytics.fact_fixtures (away_team_id);

CREATE INDEX IF NOT EXISTS fact_team_matches_season_team_date_idx
    ON analytics.fact_team_matches (season_id, team_id, date_id, match_id);

CREATE INDEX IF NOT EXISTS fact_team_matches_team_opponent_date_idx
    ON analytics.fact_team_matches (team_id, opponent_team_id, date_id);

CREATE INDEX IF NOT EXISTS fact_team_matches_opponent_idx
    ON analytics.fact_team_matches (opponent_team_id);

CREATE INDEX IF NOT EXISTS fact_team_matches_date_idx
    ON analytics.fact_team_matches (date_id);

COMMIT;
