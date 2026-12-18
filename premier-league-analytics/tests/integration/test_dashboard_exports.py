import csv
import json
import logging
import os
from collections import Counter
from pathlib import Path

import pytest

from src.config import Settings
from src.export.dashboard_exporter import ExportError, _collect
from src.extract.openfootball import DEFAULT_REVISION, snapshot_path
from src.load.postgres import DatabaseSettings, load_bundle
from src.transform.csv_bundle import build_dataset

SEASON = "2092-93"
pytestmark = pytest.mark.skipif(
    os.environ.get("PLA_TEST_POSTGRES") != "1",
    reason="Set PLA_TEST_POSTGRES=1 with a dedicated database and applied views",
)


def test_synthetic_sql_web_and_powerbi_parity(tmp_path: Path):
    settings = Settings(tmp_path / "raw", tmp_path / "processed", logging.INFO)
    snapshot = snapshot_path(settings.raw_dir, SEASON, DEFAULT_REVISION)
    snapshot.parent.mkdir(parents=True)
    snapshot.write_text(
        json.dumps(
            {
                "name": "English Premier League 2092/93",
                "matches": [
                    {
                        "date": "2092-08-01",
                        "team1": "Export Test A",
                        "team2": "Export Test B",
                        "score": {"ft": [3, 1]},
                    },
                    {
                        "date": "2092-08-03",
                        "team1": "Export Test B",
                        "team2": "Export Test A",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    with (
        DatabaseSettings.from_env().connect() as connection,
        connection.transaction(force_rollback=True),
    ):
        load_bundle(connection, build_dataset(settings, DEFAULT_REVISION, [SEASON]))
        coverage, web_files, pbi_files = _collect(connection, [SEASON])
        with pytest.raises(ExportError, match="Seasons not loaded"):
            _collect(connection, [SEASON, "2091-92"])

    [sql] = coverage
    web = json.loads(web_files[f"seasons/{SEASON}.json"])
    csv_fixtures = list(
        csv.DictReader(pbi_files["fact_fixtures.csv"].decode().splitlines())
    )
    csv_facts = list(
        csv.DictReader(pbi_files["fact_team_matches.csv"].decode().splitlines())
    )
    assert (sql["fixtures_available"], sql["matches_played"], sql["total_goals"]) == (
        2,
        1,
        4,
    )
    assert len(web["fixtures"]) == len(csv_fixtures) == sql["fixtures_available"]
    assert (
        web["fixtures"][1]["home_goals"] is None and csv_fixtures[1]["home_goals"] == ""
    )
    assert len(csv_facts) == sql["team_appearances"] == 2
    assert {item["is_home"] for item in csv_facts} == {"true", "false"}

    home_id = web["fixtures"][0]["home_team_id"]
    web_home_points = sum(
        3 * (item["home_goals"] > item["away_goals"])
        + (item["home_goals"] == item["away_goals"])
        for item in web["fixtures"]
        if item["home_team_id"] == home_id and item["result_status"] == "scored"
    )
    csv_home_points = sum(
        int(item["points"])
        for item in csv_facts
        if item["team_id"] == home_id and item["is_home"] == "true"
    )
    assert web_home_points == csv_home_points == web["standings"][0]["points"] == 3
    assert Counter(item["result"] for item in csv_facts) == {"W": 1, "L": 1}
    dates = csv.DictReader(pbi_files["dim_date.csv"].decode().splitlines())
    assert [item["full_date"] for item in dates] == [
        "2092-08-01",
        "2092-08-02",
        "2092-08-03",
    ]

    standings = csv.DictReader(
        pbi_files["team_season_standings.csv"].decode().splitlines()
    )
    by_team = {row["team_id"]: row for row in standings}
    for row in web["standings"]:
        exported = by_team[row["team_id"]]
        for field in (
            "league_position",
            "matches_played",
            "points",
            "goals_for",
            "goals_against",
            "goal_difference",
        ):
            assert int(exported[field]) == row[field]
        assert exported["results_complete"] == "false"
