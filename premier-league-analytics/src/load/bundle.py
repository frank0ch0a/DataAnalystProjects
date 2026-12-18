"""Read and verify the processed bundle before PostgreSQL writes begin."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

TABLES = (
    ("dim_teams.csv", "dim_teams", ("team_id",)),
    ("dim_date.csv", "dim_date", ("date_id",)),
    ("dim_season.csv", "dim_season", ("season_id",)),
    ("fixtures.csv", "fact_fixtures", ("match_id",)),
    ("fact_team_matches.csv", "fact_team_matches", ("match_id", "team_id")),
)


class LoadError(ValueError):
    """A bundle cannot be safely loaded."""


@dataclass(frozen=True)
class Bundle:
    revision: str
    sha256: str
    seasons: dict[str, dict]
    tables: dict[str, bytes]


def read_bundle(path: Path) -> Bundle:
    manifest = (path / "manifest.json").read_bytes()
    try:
        metadata = json.loads(manifest)
    except ValueError as exc:
        raise LoadError("Invalid bundle manifest JSON") from exc
    if (
        not isinstance(metadata, dict)
        or type(metadata.get("schema_version")) is not int
        or metadata["schema_version"] != 1
    ):
        raise LoadError("Expected a processed bundle manifest with schema version 1")

    revision = metadata.get("source_revision")
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise LoadError("Invalid source revision in bundle manifest")

    seasons = metadata.get("seasons")
    if not isinstance(seasons, dict) or not seasons:
        raise LoadError("Bundle manifest must list at least one season")
    for season, coverage in seasons.items():
        if (
            not re.fullmatch(r"[0-9]{4}-[0-9]{2}", season)
            or int(season[-2:]) != (int(season[:4]) + 1) % 100
            or not isinstance(coverage, dict)
            or not all(
                type(coverage.get(field)) is int for field in ("valid", "scored")
            )
            or not 0 <= coverage["scored"] <= coverage["valid"]
            or coverage["valid"] == 0
            or type(coverage.get("rejected")) is not int
            or coverage["rejected"] != 0
            or type(coverage.get("results_complete")) is not bool
        ):
            raise LoadError(f"Invalid coverage for season {season!r}")

    expected_files = {filename for filename, _, _ in TABLES}
    file_hashes = metadata.get("files")
    if not isinstance(file_hashes, dict) or set(file_hashes) != expected_files:
        raise LoadError("Bundle manifest does not list exactly the expected CSV files")

    tables = {}
    for filename, _, _ in TABLES:
        body = (path / filename).read_bytes()
        if hashlib.sha256(body).hexdigest() != file_hashes[filename]:
            raise LoadError(f"SHA-256 mismatch for {filename}")
        tables[filename] = body

    return Bundle(revision, hashlib.sha256(manifest).hexdigest(), seasons, tables)
