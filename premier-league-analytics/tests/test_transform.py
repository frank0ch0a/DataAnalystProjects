import csv
import json
import logging
from datetime import date

import pytest

from src.config import Settings
from src.extract.openfootball import DEFAULT_REVISION, snapshot_path
from src.transform.csv_bundle import build_dataset
from src.transform.openfootball import QualityError, calendar, club, transform_season

SEASON = "2022-23"


def fixture(home="Example FC", away="Sample AFC", when="2022-08-06", **extra):
    return {"team1": home, "team2": away, "date": when, **extra}


def document(*fixtures, season=SEASON):
    return json.dumps(
        {
            "name": f"English Premier League {season.replace('-', '/')}",
            "matches": fixtures,
        }
    ).encode("utf-8")


def test_normalize_both_score_formats_and_leave_missing_scores_out_of_facts():
    data = transform_season(
        document(
            fixture(score={"ft": [2, 0]}, time="15:00"),
            fixture("Sample AFC", "Example FC", "2023-01-08", score=[0, 0]),
            fixture("Example FC", "Other Town", "2023-02-01"),
        ),
        SEASON,
    )

    assert data.coverage["scored"] == 2
    assert data.coverage["missing_full_time_score"] == 1
    assert data.coverage["missing_kickoff_time"] == 2
    assert data.coverage["latest_scored_date"] == "2023-01-08"
    unknown = data.fixtures[-1]
    assert unknown.result_status == "score_unavailable"
    assert unknown.home_goals is None and unknown.away_goals is None
    assert all(row.match_id != unknown.match_id for row in data.team_matches)
    winner, loser, draw_home, draw_away = data.team_matches
    assert (winner.result, winner.points, winner.goal_difference) == ("W", 3, 2)
    assert (loser.result, loser.points, loser.goal_difference) == ("L", 0, -2)
    assert (
        winner.team_id == loser.opponent_team_id and winner.match_id == loser.match_id
    )
    assert (
        (draw_home.result, draw_home.points)
        == (draw_away.result, draw_away.points)
        == ("D", 1)
    )


def test_club_and_fixture_ids_are_independent_of_case_date_and_score():
    assert club(" Example  FC ").team_id == club("example fc").team_id
    original = transform_season(document(fixture()), SEASON)
    revised = transform_season(
        document(fixture("example FC", when="2023-03-03", score=[2, 2])), SEASON
    )
    assert original.fixtures[0].match_id == revised.fixtures[0].match_id


def test_equivalent_duplicate_is_counted_once():
    data = transform_season(
        document(fixture(score=[1, 0]), fixture(score={"ft": [1, 0]})), SEASON
    )

    assert data.coverage["received"] == 2
    assert data.coverage["duplicates"] == 1
    assert len(data.fixtures) == 1 and len(data.team_matches) == 2


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ((fixture(), fixture(score=[1, 0])), "conflicting records"),
        ((fixture(score=[True, 0]),), "invalid full-time score"),
        ((fixture(away="example fc"),), "home and away clubs are identical"),
        ((fixture(when="2029-08-06"),), "outside the season years"),
        ((fixture(time="12:30+00:00"),), "unexpected time zone offset"),
    ],
)
def test_invalid_rows_are_reported(rows, message, caplog):
    with pytest.raises(QualityError, match=message):
        transform_season(document(*rows), SEASON)
    assert "rejected=1" in caplog.text


def test_calendar_preserves_leap_date_and_iso_weekday():
    rows = calendar(date(2024, 2, 28), date(2024, 3, 1))
    assert [row.date_id for row in rows] == [20240228, 20240229, 20240301]
    assert (rows[1].day_name, rows[1].day_of_week, rows[1].quarter) == (
        "Thursday",
        4,
        1,
    )


def test_csv_bundle_is_reusable_and_contains_manifest(tmp_path):
    settings = Settings(tmp_path / "raw", tmp_path / "processed", logging.INFO)
    source = snapshot_path(settings.raw_dir, SEASON, DEFAULT_REVISION)
    source.parent.mkdir(parents=True)
    source.write_bytes(
        document(
            fixture(score=[3, 1]), fixture("Sample AFC", "Example FC", "2023-02-01")
        )
    )
    bundle = build_dataset(settings, DEFAULT_REVISION, [SEASON])
    assert build_dataset(settings, DEFAULT_REVISION, [SEASON]) == bundle

    manifest = json.loads((bundle / "manifest.json").read_text())
    assert set(manifest["files"]) == {
        "dim_date.csv",
        "dim_season.csv",
        "dim_teams.csv",
        "fact_team_matches.csv",
        "fixtures.csv",
    }
    assert manifest["seasons"][SEASON]["scored"] == 1
    with (bundle / "fixtures.csv").open(newline="") as source_file:
        records = list(csv.DictReader(source_file))
    assert records[1]["away_goals"] == ""
    with (bundle / "fact_team_matches.csv").open(newline="") as source_file:
        records = list(csv.DictReader(source_file))
    assert {row["is_home"] for row in records} == {"true", "false"}
    assert {row["points"] for row in records} == {"0", "3"}


def test_reject_partial_fixture_schedule_before_publishing(tmp_path):
    settings = Settings(tmp_path / "raw", tmp_path / "processed", logging.INFO)
    season = "2023-24"
    source = snapshot_path(settings.raw_dir, season, DEFAULT_REVISION)
    source.parent.mkdir(parents=True)
    source.write_bytes(document(fixture(when="2023-08-06"), season=season))

    with pytest.raises(QualityError, match="expected 20 clubs and 380 unique fixtures"):
        build_dataset(settings, DEFAULT_REVISION, [season])
    assert not settings.processed_dir.exists()
