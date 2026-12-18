import hashlib
import json
from unittest.mock import MagicMock

import pytest

from src.export.dashboard_exporter import ExportError, ExportPaths, export_dashboards


def test_versioned_release_is_repeatable_and_corruption_preserves_manifests(
    tmp_path, monkeypatch
):
    paths = ExportPaths(tmp_path / "web", tmp_path / "powerbi")
    season_data = b'{"season_id":"2025-26","fixtures":[],"standings":[]}\n'
    csv_data = b"team_id,team_name\n"
    monkeypatch.setattr(
        "src.export.dashboard_exporter._collect",
        lambda *_: (
            [{"season_id": "2025-26", "results_complete": False}],
            {"seasons/2025-26.json": season_data},
            {"dim_teams.csv": csv_data},
        ),
    )
    connection = MagicMock()
    release = export_dashboards(connection, paths)
    assert export_dashboards(connection, paths) == release
    web_manifest = paths.web / "manifest.json"
    pbi_manifest = paths.powerbi / "manifest.json"
    web_bytes, pbi_bytes = web_manifest.read_bytes(), pbi_manifest.read_bytes()
    web, pbi = json.loads(web_bytes), json.loads(pbi_bytes)

    assert web["release_id"] == pbi["release_id"] == release
    season = web["seasons"][0]
    season_file = paths.web / season["data"]
    assert season_file.read_bytes() == season_data
    assert season["sha256"] == hashlib.sha256(season_data).hexdigest()
    pbi_file = pbi["files"]["dim_teams.csv"]
    assert (paths.powerbi / pbi_file["path"]).read_bytes() == csv_data
    assert pbi_file["sha256"] == hashlib.sha256(csv_data).hexdigest()

    season_file.write_bytes(b"modified export")
    with pytest.raises(ExportError, match="incomplete or modified"):
        export_dashboards(connection, paths)
    assert web_manifest.read_bytes() == web_bytes
    assert pbi_manifest.read_bytes() == pbi_bytes


def test_export_paths_cannot_embed_powerbi_csvs_in_public_web_root(tmp_path):
    with pytest.raises(ExportError, match="must be separate"):
        ExportPaths(tmp_path, tmp_path / "powerbi")
