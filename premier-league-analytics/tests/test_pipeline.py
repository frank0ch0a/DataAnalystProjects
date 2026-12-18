import hashlib
import json

import pytest

from src.load.bundle import TABLES, LoadError, read_bundle
from src.load.postgres import DatabaseSettings
from src.pipeline import main


def test_manifest_verifies_the_exact_csv_bytes(tmp_path):
    body = b"fixture contents\n"
    files = {}
    for filename, _, _ in TABLES:
        (tmp_path / filename).write_bytes(body)
        files[filename] = hashlib.sha256(body).hexdigest()
    manifest = {
        "schema_version": 1,
        "source_revision": "a" * 40,
        "seasons": {
            "2025-26": {
                "valid": 380,
                "scored": 300,
                "rejected": 0,
                "results_complete": False,
            }
        },
        "files": files,
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert read_bundle(tmp_path).tables["fixtures.csv"] == body
    (tmp_path / "fixtures.csv").write_bytes(body + b"unexpected")

    with pytest.raises(LoadError, match="SHA-256 mismatch for fixtures.csv"):
        read_bundle(tmp_path)


def test_database_config_keeps_password_out_of_repr(monkeypatch):
    monkeypatch.setenv("PLA_DB_PASSWORD", "synthetic-test-secret")
    settings = DatabaseSettings.from_env()
    assert "synthetic-test-secret" not in repr(settings)
    monkeypatch.setenv("PLA_DB_PORT", "65536")
    with pytest.raises(LoadError, match="PLA_DB_PORT"):
        DatabaseSettings.from_env()


def test_extract_mode_accepts_start_year_without_database(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setenv("PLA_RAW_DIR", str(tmp_path))
    monkeypatch.delenv("PLA_DB_PASSWORD", raising=False)
    monkeypatch.setattr(
        "src.pipeline.extract_batch", lambda *args, **kwargs: calls.append(args)
    )

    assert main(["--extract-only", "--season", "2025"]) == 0
    assert calls[0][:2] == (tmp_path, ["2025-26"])


def test_load_mode_requires_bundle():
    with pytest.raises(SystemExit) as error:
        main(["--load-only"])
    assert error.value.code == 2
