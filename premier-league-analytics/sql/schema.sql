BEGIN;

CREATE SCHEMA IF NOT EXISTS analytics;

CREATE TABLE IF NOT EXISTS analytics.dim_teams (
    team_id uuid PRIMARY KEY,
    team_name text NOT NULL CHECK (btrim(team_name) <> '')
);

CREATE TABLE IF NOT EXISTS analytics.dim_date (
    date_id integer PRIMARY KEY,
    full_date date NOT NULL UNIQUE,
    day smallint NOT NULL CHECK (day = EXTRACT(DAY FROM full_date)),
    month smallint NOT NULL CHECK (month = EXTRACT(MONTH FROM full_date)),
    month_name text NOT NULL CHECK (btrim(month_name) <> ''),
    quarter smallint NOT NULL CHECK (quarter = EXTRACT(QUARTER FROM full_date)),
    year smallint NOT NULL CHECK (year = EXTRACT(YEAR FROM full_date)),
    day_of_week smallint NOT NULL CHECK (day_of_week = EXTRACT(ISODOW FROM full_date)),
    day_name text NOT NULL CHECK (btrim(day_name) <> ''),
    CONSTRAINT dim_date_id_matches_date CHECK (
        date_id = year * 10000 + month * 100 + day
    )
);

CREATE TABLE IF NOT EXISTS analytics.dim_season (
    season_id text PRIMARY KEY,
    season_name text NOT NULL CHECK (btrim(season_name) <> ''),
    start_date date NOT NULL,
    end_date date NOT NULL,
    CONSTRAINT dim_season_id_format CHECK (season_id ~ '^[0-9]{4}-[0-9]{2}$'),
    CONSTRAINT dim_season_date_order CHECK (start_date <= end_date)
);

CREATE TABLE IF NOT EXISTS analytics.fact_fixtures (
    match_id uuid PRIMARY KEY,
    season_id text NOT NULL REFERENCES analytics.dim_season,
    date_id integer NOT NULL REFERENCES analytics.dim_date,
    match_date date NOT NULL,
    kickoff_time time without time zone,
    matchday text CHECK (btrim(matchday) <> ''),
    home_team_id uuid NOT NULL REFERENCES analytics.dim_teams,
    away_team_id uuid NOT NULL REFERENCES analytics.dim_teams,
    home_goals integer CHECK (home_goals >= 0),
    away_goals integer CHECK (away_goals >= 0),
    result_status text NOT NULL,
    CONSTRAINT fact_fixtures_schedule_key UNIQUE (season_id, home_team_id, away_team_id),
    CONSTRAINT fact_fixtures_context_key UNIQUE (match_id, season_id, date_id),
    CONSTRAINT fact_fixtures_distinct_teams CHECK (home_team_id <> away_team_id),
    CONSTRAINT fact_fixtures_date_matches_key CHECK (
        date_id = EXTRACT(YEAR FROM match_date) * 10000
                + EXTRACT(MONTH FROM match_date) * 100
                + EXTRACT(DAY FROM match_date)
    ),
    CONSTRAINT fact_fixtures_status_matches_score CHECK (
        (result_status = 'scored' AND home_goals IS NOT NULL AND away_goals IS NOT NULL)
        OR (result_status = 'score_unavailable' AND home_goals IS NULL AND away_goals IS NULL)
    )
);

CREATE TABLE IF NOT EXISTS analytics.fact_team_matches (
    match_id uuid NOT NULL,
    team_id uuid NOT NULL REFERENCES analytics.dim_teams,
    opponent_team_id uuid NOT NULL REFERENCES analytics.dim_teams,
    date_id integer NOT NULL,
    season_id text NOT NULL,
    is_home boolean NOT NULL,
    goals_for integer NOT NULL CHECK (goals_for >= 0),
    goals_against integer NOT NULL CHECK (goals_against >= 0),
    goal_difference integer NOT NULL,
    result text NOT NULL,
    points smallint NOT NULL,
    PRIMARY KEY (match_id, team_id),
    CONSTRAINT fact_team_matches_one_per_side UNIQUE (match_id, is_home),
    CONSTRAINT fact_team_matches_fixture_context_fk
        FOREIGN KEY (match_id, season_id, date_id)
        REFERENCES analytics.fact_fixtures (match_id, season_id, date_id)
        ON UPDATE CASCADE,
    CONSTRAINT fact_team_matches_distinct_teams CHECK (team_id <> opponent_team_id),
    CONSTRAINT fact_team_matches_goal_difference CHECK (
        goal_difference = goals_for - goals_against
    ),
    CONSTRAINT fact_team_matches_result_points CHECK (
        (goal_difference > 0 AND result = 'W' AND points = 3)
        OR (goal_difference = 0 AND result = 'D' AND points = 1)
        OR (goal_difference < 0 AND result = 'L' AND points = 0)
    )
);

CREATE TABLE IF NOT EXISTS analytics.etl_season_loads (
    season_id text PRIMARY KEY REFERENCES analytics.dim_season,
    source_revision text NOT NULL CHECK (source_revision ~ '^[0-9a-f]{40}$'),
    bundle_sha256 text NOT NULL CHECK (bundle_sha256 ~ '^[0-9a-f]{64}$'),
    fixtures_loaded integer NOT NULL CHECK (fixtures_loaded > 0),
    scored_fixtures integer NOT NULL CHECK (scored_fixtures BETWEEN 0 AND fixtures_loaded),
    latest_scored_date date,
    results_complete boolean NOT NULL,
    loaded_at timestamptz NOT NULL DEFAULT transaction_timestamp(),
    CONSTRAINT etl_season_loads_score_date CHECK (
        (scored_fixtures = 0) = (latest_scored_date IS NULL)
    ),
    CONSTRAINT etl_season_loads_complete_scores CHECK (
        NOT results_complete OR scored_fixtures = fixtures_loaded
    )
);

COMMIT;
