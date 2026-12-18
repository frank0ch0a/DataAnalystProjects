import logging

import pytest

from src.config import PROJECT_ROOT, Settings
from src.logging_config import configure_logging


def test_defaults_are_independent_of_working_directory(monkeypatch, tmp_path):
    for name in ("PLA_RAW_DIR", "PLA_PROCESSED_DIR", "PLA_LOG_LEVEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)

    assert Settings.from_env() == Settings(
        raw_dir=PROJECT_ROOT / "data/raw",
        processed_dir=PROJECT_ROOT / "data/processed",
        log_level=logging.INFO,
    )


def test_environment_overrides(monkeypatch, tmp_path):
    monkeypatch.setenv("PLA_RAW_DIR", str(tmp_path))
    monkeypatch.setenv("PLA_PROCESSED_DIR", "output/csv")
    monkeypatch.setenv("PLA_LOG_LEVEL", " debug ")

    settings = Settings.from_env()

    assert settings.raw_dir == tmp_path
    assert settings.processed_dir == PROJECT_ROOT / "output/csv"
    assert settings.log_level == logging.DEBUG


def test_invalid_log_level_is_rejected(monkeypatch):
    monkeypatch.setenv("PLA_LOG_LEVEL", "verbose")

    with pytest.raises(ValueError, match="Invalid PLA_LOG_LEVEL"):
        Settings.from_env()


def test_logging_configuration_uses_the_requested_level(monkeypatch):
    calls = []
    monkeypatch.setattr(logging, "basicConfig", lambda **kwargs: calls.append(kwargs))

    configure_logging(logging.WARNING)

    assert calls[0]["level"] == logging.WARNING
    assert "%(name)s" in calls[0]["format"]
