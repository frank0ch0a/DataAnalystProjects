-- Run after schema.sql and indexes.sql. Synthetic test rows are rolled back.
BEGIN;

INSERT INTO analytics.dim_teams (team_id, team_name) VALUES
    ('00000000-0000-0000-0000-000000000001', 'Schema Test Home'),
    ('00000000-0000-0000-0000-000000000002', 'Schema Test Away'),
    ('00000000-0000-0000-0000-000000000003', 'Schema Test Other');

INSERT INTO analytics.dim_date VALUES
    (20990808, '2099-08-08', 8, 8, 'August', 3, 2099, 6, 'Saturday'),
    (20990809, '2099-08-09', 9, 8, 'August', 3, 2099, 7, 'Sunday');

INSERT INTO analytics.dim_season VALUES ('2099-00', 'Schema Test', '2099-08-01', '2100-05-31');

INSERT INTO analytics.fact_fixtures VALUES
    (
        '00000000-0000-0000-0000-000000000010', '2099-00', 20990808, '2099-08-08',
        '15:00', 'Matchday 1', '00000000-0000-0000-0000-000000000001',
        '00000000-0000-0000-0000-000000000002', 2, 1, 'scored'
    );

INSERT INTO analytics.fact_team_matches VALUES
    (
        '00000000-0000-0000-0000-000000000010', '00000000-0000-0000-0000-000000000001',
        '00000000-0000-0000-0000-000000000002', 20990808, '2099-00', true, 2, 1, 1, 'W', 3
    ),
    (
        '00000000-0000-0000-0000-000000000010', '00000000-0000-0000-0000-000000000002',
        '00000000-0000-0000-0000-000000000001', 20990808, '2099-00', false, 1, 2, -1, 'L', 0
    );

CREATE FUNCTION pg_temp.assert_constraint(statement text, expected_constraint text)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    actual_constraint text;
BEGIN
    BEGIN
        EXECUTE statement;
    EXCEPTION WHEN integrity_constraint_violation THEN
        GET STACKED DIAGNOSTICS actual_constraint = CONSTRAINT_NAME;
        IF actual_constraint IS DISTINCT FROM expected_constraint THEN
            RAISE EXCEPTION 'Expected constraint %, got %', expected_constraint, actual_constraint;
        END IF;
        RETURN;
    END;
    RAISE EXCEPTION 'Expected constraint % to reject statement', expected_constraint;
END;
$$;

SELECT pg_temp.assert_constraint(
    $$INSERT INTO analytics.dim_teams VALUES ('00000000-0000-0000-0000-000000000001', 'Duplicate')$$,
    'dim_teams_pkey'
);

SELECT pg_temp.assert_constraint(
    $$UPDATE analytics.fact_team_matches SET opponent_team_id = '00000000-0000-0000-0000-000000000099'
      WHERE is_home AND season_id = '2099-00'$$,
    'fact_team_matches_opponent_team_id_fkey'
);

SELECT pg_temp.assert_constraint(
    $$UPDATE analytics.fact_team_matches SET date_id = 20990809
      WHERE is_home AND season_id = '2099-00'$$,
    'fact_team_matches_fixture_context_fk'
);

SELECT pg_temp.assert_constraint(
    $$UPDATE analytics.fact_team_matches SET is_home = true
      WHERE NOT is_home AND season_id = '2099-00'$$,
    'fact_team_matches_one_per_side'
);

SELECT pg_temp.assert_constraint(
    $$UPDATE analytics.fact_team_matches SET points = 1 WHERE is_home AND season_id = '2099-00'$$,
    'fact_team_matches_result_points'
);

SELECT pg_temp.assert_constraint(
    $$UPDATE analytics.fact_fixtures SET result_status = 'score_unavailable'
      WHERE season_id = '2099-00'$$,
    'fact_fixtures_status_matches_score'
);

SELECT pg_temp.assert_constraint(
    $$UPDATE analytics.fact_fixtures SET away_team_id = home_team_id WHERE season_id = '2099-00'$$,
    'fact_fixtures_distinct_teams'
);

UPDATE analytics.fact_fixtures
SET date_id = 20990809, match_date = '2099-08-09'
WHERE season_id = '2099-00';

DO $$
BEGIN
    IF (SELECT COUNT(*) FROM analytics.fact_team_matches
        WHERE season_id = '2099-00' AND date_id = 20990809) <> 2 THEN
        RAISE EXCEPTION 'Fixture date change did not propagate to both team rows';
    END IF;
    IF to_regclass('analytics.fact_team_matches_season_team_date_idx') IS NULL THEN
        RAISE EXCEPTION 'Expected team season index is missing';
    END IF;
END;
$$;

ROLLBACK;
