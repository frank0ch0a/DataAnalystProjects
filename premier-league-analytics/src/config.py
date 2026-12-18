"""Resolve runtime configuration without changing process state."""

import logging
import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    raw_dir: Path
    processed_dir: Path
    log_level: int

    @classmethod
    def from_env(cls) -> "Settings":
        level_name = os.environ.get("PLA_LOG_LEVEL", "INFO").strip().upper()
        levels = logging.getLevelNamesMapping()
        if level_name not in levels:
            raise ValueError(f"Invalid PLA_LOG_LEVEL: {level_name!r}")

        raw_dir = Path(os.environ.get("PLA_RAW_DIR", "data/raw")).expanduser()
        processed_dir = Path(
            os.environ.get("PLA_PROCESSED_DIR", "data/processed")
        ).expanduser()
        return cls(
            raw_dir=PROJECT_ROOT / raw_dir,
            processed_dir=PROJECT_ROOT / processed_dir,
            log_level=levels[level_name],
        )
