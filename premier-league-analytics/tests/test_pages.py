import hashlib
import json
from unittest.mock import Mock

import pytest

from src.export.dashboard_exporter import SOURCE, ExportError
from src.export.pages import STATIC_FILES, WEB_ROOT, pack_pages, previous_release
from src.extract.openfootball import DEFAULT_REVISION

SEASON = "2090-91"
RELEASE = "a" * 64
ASSET = f"releases/{RELEASE}/seasons/{SEASON}.json"


@pytest.fixture
def web_data(tmp_path):
    data = tmp_path / "web-data"
    asset = data / ASSET
    asset.parent.mkdir(parents=True)
    body = json.dumps(
        {
            "schema_version": 1,
            "season_id": SEASON,
            "fixtures": [{"result_status": "scored"}],
            "standings": [],
        }
    ).encode()
    asset.write_bytes(body)
    (data / "manifest.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "release_id": RELEASE,
                "source": SOURCE,
                "seasons": [
                    {
                        "season_id": SEASON,
                        "data": ASSET,
                        "sha256": hashlib.sha256(body).hexdigest(),
                        "source_revision": DEFAULT_REVISION,
                        "fixtures_available": 1,
                        "matches_played": 1,
                        "fixtures_without_score": 0,
                        "team_appearances": 2,
                        "latest_scored_date": "2090-08-10",
                        "results_complete": False,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return data


def test_pack_contains_only_reviewed_assets_and_active_release(tmp_path, web_data):
    (web_data / ".env").write_text("SECRET=synthetic", encoding="utf-8")
    stale = web_data / "releases" / "old"
    stale.mkdir()
    (stale / "other.json").write_text("{}", encoding="utf-8")
    output = tmp_path / "artifact"

    assert pack_pages(WEB_ROOT, web_data, output, (SEASON,)) == RELEASE
    actual = {
        item.relative_to(output).as_posix()
        for item in output.rglob("*")
        if item.is_file()
    }
    assert actual == {*STATIC_FILES, "data/manifest.json", f"data/{ASSET}"}
    with pytest.raises(ExportError, match="Choose a new Pages artifact"):
        pack_pages(WEB_ROOT, web_data, output, (SEASON,))


def test_checksum_failure_leaves_no_new_artifact(tmp_path, web_data):
    (web_data / ASSET).write_text("{}", encoding="utf-8")
    output = tmp_path / "artifact"

    with pytest.raises(ExportError, match="checksum mismatch"):
        pack_pages(WEB_ROOT, web_data, output, (SEASON,))
    assert not output.exists()


def test_no_bootstrap_over_an_existing_site(monkeypatch):
    session = Mock()
    session.get.side_effect = [Mock(status_code=404), Mock(status_code=200)]
    session_context = Mock()
    session_context.__enter__ = Mock(return_value=session)
    session_context.__exit__ = Mock(return_value=False)
    monkeypatch.setattr("src.export.pages.requests.Session", lambda: session_context)

    with pytest.raises(ExportError, match="already serves a site"):
        previous_release("https://example.github.io/project", bootstrap=True)


def test_missing_release_is_rejected_during_refresh(monkeypatch):
    session = Mock()
    session.get.return_value = Mock(status_code=404)
    session_context = Mock()
    session_context.__enter__ = Mock(return_value=session)
    session_context.__exit__ = Mock(return_value=False)
    monkeypatch.setattr("src.export.pages.requests.Session", lambda: session_context)

    with pytest.raises(ExportError, match="Could not verify the previous"):
        previous_release("https://example.github.io/project", bootstrap=False)
