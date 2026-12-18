import csv
import hashlib
import json
import logging
import os

import pytest

from src.config import Settings
from src.extract.openfootball import snapshot_path
from src.load.bundle import LoadError
from src.load.postgres import DatabaseSettings, load_bundle
from src.transform.csv_bundle import build_dataset

SEASON = "2097-98"
pytestmark = pytest.mark.skipif(
    os.environ.get("PLA_TEST_POSTGRES") != "1",
    reason="Set PLA_TEST_POSTGRES=1 with a dedicated PostgreSQL test database",
)


def _make_bundle(settings, revision, second_score):
    source = snapshot_path(settings.raw_dir, SEASON, revision)
    source.parent.mkdir(parents=True)
    source.write_text(
        json.dumps(
            {
                "name": "English Premier League 2097/98",
                "matches": [
                    {
                        "team1": "ETL Test Home",
                        "team2": "ETL Test Away",
                        "date": "2097-08-01",
                        "score": [2, 0],
                    },
                    {
                        "team1": "ETL Test Away",
                        "team2": "ETL Test Home",
                        "date": "2097-09-01",
                        "score": second_score,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    return build_dataset(settings, revision, [SEASON])


def _edit_first_row(bundle, filename, changes=None):
    path = bundle / filename
    with path.open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        columns = reader.fieldnames
        rows = list(reader)
    if changes is None:
        rows.pop(0)
    else:
        rows[0].update(changes)
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, columns)
        writer.writeheader()
        writer.writerows(rows)
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"][filename] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")


def test_idempotency_incremental_scores_and_transactional_rollback(tmp_path):
    settings = Settings(tmp_path / "raw", tmp_path / "processed", logging.INFO)
    initial = _make_bundle(settings, "1" * 40, None)
    updated = _make_bundle(settings, "2" * 40, [1, 1])
    invalid = _make_bundle(settings, "3" * 40, [1, 1])
    truncated = _make_bundle(settings, "4" * 40, [1, 1])
    _edit_first_row(invalid, "dim_teams.csv", {"team_name": "Invalid ETL rename"})
    _edit_first_row(
        invalid, "fact_team_matches.csv", {"goals_for": "3", "goal_difference": "3"}
    )
    _edit_first_row(truncated, "fact_team_matches.csv")

    with (
        DatabaseSettings.from_env().connect() as connection,
        connection.transaction(force_rollback=True),
    ):
        assert load_bundle(connection, initial)["fact_team_matches"] == 2
        assert all(count == 0 for count in load_bundle(connection, initial).values())
        assert load_bundle(connection, updated)["fact_team_matches"] == 2
        with pytest.raises(LoadError, match="quality check failed"):
            load_bundle(connection, invalid)
        with pytest.raises(LoadError, match="two staged team rows"):
            load_bundle(connection, truncated)
        with pytest.raises(
            LoadError, match="remove a stored fixture or full-time score"
        ):
            load_bundle(connection, initial)

        assert connection.execute(
            "SELECT COUNT(*) FROM analytics.fact_team_matches WHERE season_id = %s",
            (SEASON,),
        ).fetchone() == (4,)
        assert connection.execute(
            "SELECT source_revision, scored_fixtures FROM analytics.etl_season_loads WHERE season_id = %s",
            (SEASON,),
        ).fetchone() == ("2" * 40, 2)
        assert connection.execute(
            "SELECT COUNT(*) FROM analytics.dim_teams WHERE team_name = %s",
            ("Invalid ETL rename",),
        ).fetchone() == (0,)
