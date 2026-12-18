import json
import logging
import os
from datetime import date, timedelta
from decimal import Decimal
from itertools import permutations

import pytest

from src.config import PROJECT_ROOT, Settings
from src.extract.openfootball import DEFAULT_REVISION, snapshot_path
from src.load.postgres import DatabaseSettings, load_bundle
from src.transform.csv_bundle import build_dataset

pytestmark = pytest.mark.skipif(
    os.environ.get("PLA_TEST_POSTGRES") != "1",
    reason="Set PLA_TEST_POSTGRES=1 with a dedicated database and applied views",
)
CLUB_A, CLUB_B, CLUB_C, CLUB_D = (
    "SQL Test A",
    "SQL Test B",
    "SQL Test C",
    "SQL Test D",
)


def _write_season(settings, season, clubs, score, *, vary_a=False):
    source = snapshot_path(settings.raw_dir, season, DEFAULT_REVISION)
    source.parent.mkdir(parents=True)
    start = date(int(season[:4]), 8, 1)
    a_scores = iter(([2, 0], [0, 1], [2, 2], [0, 2], [0, 2], [0, 0]))
    fixtures = []
    for index, (home, away) in enumerate(permutations(clubs, 2)):
        fixtures.append(
            {
                "date": (start + timedelta(days=index)).isoformat(),
                "team1": home,
                "team2": away,
                "score": next(a_scores) if vary_a and CLUB_A in (home, away) else score,
            }
        )
    source.write_text(
        json.dumps(
            {
                "name": f"English Premier League {season.replace('-', '/')}",
                "matches": fixtures,
            }
        ),
        encoding="utf-8",
    )


def test_views_cover_window_frames_ties_incomplete_results_and_gaps(tmp_path):
    settings = Settings(tmp_path / "raw", tmp_path / "processed", logging.INFO)
    all_clubs = (CLUB_A, CLUB_B, CLUB_C, CLUB_D)
    _write_season(settings, "2080-81", all_clubs, [1, 1], vary_a=True)
    _write_season(settings, "2081-82", all_clubs, [1, 1])
    _write_season(settings, "2082-83", (CLUB_A, CLUB_C), None)
    _write_season(settings, "2083-84", (CLUB_B, CLUB_D), [1, 1])
    bundle = build_dataset(
        settings, DEFAULT_REVISION, ["2080-81", "2081-82", "2082-83", "2083-84"]
    )

    with (
        DatabaseSettings.from_env().connect() as connection,
        connection.transaction(force_rollback=True),
    ):
        load_bundle(connection, bundle)

        def rows(query, *parameters):
            return connection.execute(query, parameters).fetchall()

        assert rows(
            "SELECT matches_played, team_appearances, total_goals, results_complete "
            "FROM analytics.v_league_kpis WHERE season_id = %s",
            "2080-81",
        ) == [(12, 24, 23, True)]
        assert rows(
            "SELECT COUNT(*), MIN(league_position), MAX(league_position) "
            "FROM analytics.v_league_standings WHERE season_id = %s",
            "2081-82",
        ) == [(4, 1, 1)]
        assert rows(
            "SELECT matches_played, fixtures_without_score, goals_per_match, results_complete "
            "FROM analytics.v_league_kpis WHERE season_id = %s",
            "2082-83",
        ) == [(0, 2, None, False)]
        assert rows(
            "SELECT league_position, points, win_rate FROM analytics.v_league_standings "
            "WHERE season_id = %s AND team_name = %s",
            "2082-83",
            CLUB_A,
        ) == [(None, 0, None)]
        assert rows(
            "SELECT match_number, cumulative_points, rolling_match_count, rolling_points "
            "FROM analytics.v_team_match_trends "
            "WHERE season_id = %s AND team_name = %s ORDER BY match_number",
            "2080-81",
            CLUB_A,
        ) == [
            (1, 3, 1, 3),
            (2, 3, 2, 3),
            (3, 4, 3, 4),
            (4, 7, 4, 7),
            (5, 10, 5, 10),
            (6, 11, 5, 8),
        ]
        assert rows(
            "SELECT last_five_matches, last_five_points, last_five_form "
            "FROM analytics.v_team_recent_form WHERE season_id = %s AND team_name = %s",
            "2080-81",
            CLUB_A,
        ) == [(5, 8, "LDWWD")]
        assert rows(
            "SELECT v.is_home, v.points, ROUND(v.points_per_match, 2) "
            "FROM analytics.v_team_venue_performance AS v JOIN analytics.dim_teams AS t USING (team_id) "
            "WHERE v.season_id = %s AND t.team_name = %s ORDER BY v.is_home DESC",
            "2080-81",
            CLUB_A,
        ) == [(True, 4, Decimal("1.33")), (False, 7, Decimal("2.33"))]
        assert rows(
            "SELECT previous_observed_season, is_comparable, points_change "
            "FROM analytics.v_team_season_comparison WHERE season_id = %s AND team_name = %s",
            "2081-82",
            CLUB_A,
        ) == [("2080-81", True, -5)]
        assert rows(
            "SELECT previous_observed_season, is_comparable, points_change "
            "FROM analytics.v_team_season_comparison WHERE season_id = %s AND team_name = %s",
            "2083-84",
            CLUB_B,
        ) == [("2081-82", False, None)]
        assert rows(
            "SELECT COUNT(*), COUNT(DISTINCT match_id) FROM analytics.v_head_to_head "
            "WHERE season_id = %s AND team_name = %s AND opponent_name = %s",
            "2080-81",
            CLUB_A,
            CLUB_B,
        ) == [(2, 2)]
        assert (
            connection.execute(
                (PROJECT_ROOT / "sql" / "analytics_validation.sql").read_text(
                    encoding="utf-8"
                )
            ).fetchall()
            == []
        )
