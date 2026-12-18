import json
from datetime import date
from unittest.mock import create_autospec

import pytest
import requests

from src.extract.__main__ import main
from src.extract.openfootball import (
    BASE_URL,
    DEFAULT_REVISION,
    Coverage,
    ExtractionError,
    create_session,
    extract_season,
    parse_season_document,
)

SEASON = "2025-26"


@pytest.fixture
def fixture_matches():
    return [
        {
            "date": "2025-08-15",
            "team1": "Test Town",
            "team2": "Test City",
            "score": {"ft": [0, 0]},
        },
        {
            "date": "2025-08-16",
            "team1": "Test City",
            "team2": "Test AFC",
            "score": [2, 1],
        },
        {"date": "2025-08-17", "team1": "Test AFC", "team2": "Test Town"},
    ]


def document(matches):
    return json.dumps(
        {"name": "English Premier League 2025/26", "matches": matches}, indent=1
    ).encode()


def http_response(status, body):
    response = requests.Response()
    response.status_code = status
    response._content = body
    response.url = BASE_URL
    return response


def test_parse_both_score_formats_and_missing_score(fixture_matches):
    assert parse_season_document(document(fixture_matches), SEASON) == Coverage(
        fixtures=3, teams=3, scored_fixtures=2, latest_scored_date=date(2025, 8, 16)
    )


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"date": "invalid"}, "invalid date"),
        ({"team1": None}, "invalid teams"),
        ({"score": [True, 0]}, "invalid full-time score"),
        ({"score": {"ft": [1, -1]}}, "invalid full-time score"),
    ],
)
def test_reject_malformed_fixture(fixture_matches, changes, error):
    fixture_matches[0].update(changes)
    with pytest.raises(ExtractionError, match=error):
        parse_season_document(document(fixture_matches), SEASON)


def test_reject_duplicate_home_away_pair(fixture_matches):
    fixture_matches.append(fixture_matches[0].copy())
    with pytest.raises(ExtractionError, match="duplicate pairing"):
        parse_season_document(document(fixture_matches), SEASON)


def test_reject_wrong_season(fixture_matches):
    with pytest.raises(ExtractionError, match="expected league name"):
        parse_season_document(document(fixture_matches), "2024-25")


def test_reject_empty_matches():
    with pytest.raises(ExtractionError, match="non-empty matches"):
        parse_season_document(document([]), SEASON)


def test_save_exact_body_and_reuse_cache(tmp_path, fixture_matches):
    session = create_autospec(requests.Session, instance=True)
    body = document(fixture_matches)
    session.get.return_value = http_response(200, body)

    extract_season(session, tmp_path, SEASON, DEFAULT_REVISION)
    extract_season(session, tmp_path, SEASON, DEFAULT_REVISION)

    destination = tmp_path / "openfootball" / DEFAULT_REVISION / SEASON / "en.1.json"
    assert destination.read_bytes() == body
    session.get.assert_called_once_with(
        f"{BASE_URL}/{DEFAULT_REVISION}/{SEASON}/en.1.json", timeout=(5, 30)
    )


@pytest.mark.parametrize(
    ("status", "body", "error"),
    [(503, b"{}", "request failed"), (200, b"not JSON", "invalid JSON")],
)
def test_failed_refresh_preserves_previous_snapshot(
    tmp_path, fixture_matches, status, body, error
):
    session = create_autospec(requests.Session, instance=True)
    original = document(fixture_matches)
    session.get.side_effect = [
        http_response(200, original),
        http_response(status, body),
    ]
    extract_season(session, tmp_path, SEASON, DEFAULT_REVISION)

    with pytest.raises(ExtractionError, match=error):
        extract_season(session, tmp_path, SEASON, DEFAULT_REVISION, refresh=True)

    destination = tmp_path / "openfootball" / DEFAULT_REVISION / SEASON / "en.1.json"
    assert destination.read_bytes() == original
    assert list(destination.parent.iterdir()) == [destination]


def test_timeout_leaves_no_snapshot(tmp_path):
    session = create_autospec(requests.Session, instance=True)
    session.get.side_effect = requests.exceptions.Timeout("mock timeout")

    with pytest.raises(ExtractionError, match="mock timeout"):
        extract_season(session, tmp_path, SEASON, DEFAULT_REVISION)

    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    ("season", "revision"),
    [("2025-25", DEFAULT_REVISION), ("../..", DEFAULT_REVISION), (SEASON, "master")],
)
def test_invalid_input_never_requests_data(tmp_path, season, revision):
    session = create_autospec(requests.Session, instance=True)
    with pytest.raises(ExtractionError):
        extract_season(session, tmp_path, season, revision)
    session.get.assert_not_called()


def test_retry_policy_for_transient_errors():
    with create_session() as session:
        retries = session.get_adapter(f"{BASE_URL}/example").max_retries
    assert retries.total == 3
    assert retries.is_retry("GET", 429)
    assert retries.is_retry("GET", 503)
    assert not retries.is_retry("GET", 404)
    assert not retries.is_retry("POST", 503)
    assert retries.respect_retry_after_header


def test_cli_reuses_snapshot(tmp_path, fixture_matches, monkeypatch, caplog):
    monkeypatch.setenv("PLA_RAW_DIR", str(tmp_path))
    destination = tmp_path / "openfootball" / DEFAULT_REVISION / SEASON / "en.1.json"
    destination.parent.mkdir(parents=True)
    destination.write_bytes(document(fixture_matches))

    with caplog.at_level("INFO"):
        assert main(["--season", SEASON]) == 0

    assert "3 fixtures, 3 teams, 2 with a full-time score" in caplog.text


def test_cli_returns_failure_for_invalid_season(caplog):
    assert main(["--season", "2025-00"]) == 1
    assert "Invalid season" in caplog.text
