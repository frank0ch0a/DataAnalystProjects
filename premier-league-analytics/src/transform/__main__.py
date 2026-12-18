"""Run the transformation against local OpenFootball snapshots."""

import argparse
import csv
import errno
import hashlib
import json
import logging
import os
from dataclasses import asdict, fields
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from src.config import Settings
from src.extract.openfootball import (
    DEFAULT_REVISION,
    DEFAULT_SEASONS,
    ExtractionError,
    snapshot_path,
)
from src.logging_config import configure_logging
from src.transform.openfootball import (
    CalendarDate,
    Fixture,
    QualityError,
    Season,
    Team,
    TeamMatch,
    calendar,
    transform_season,
)

LOGGER = logging.getLogger(__name__)


def _write_csv(path: Path, record_type: type, records) -> None:
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, [field.name for field in fields(record_type)])
        writer.writeheader()
        writer.writerows(
            {
                key: str(value).lower() if isinstance(value, bool) else value
                for key, value in asdict(record).items()
            }
            for record in records
        )


def build_dataset(settings: Settings, revision: str, seasons: list[str]) -> Path:
    results = []
    sources = {}
    for season in sorted(set(seasons)):
        source = snapshot_path(settings.raw_dir, season, revision)
        with source.open("rb") as snapshot:
            body = snapshot.read()
            timestamp = datetime.fromtimestamp(
                os.fstat(snapshot.fileno()).st_mtime, UTC
            )
        data = transform_season(body, season)
        if season in DEFAULT_SEASONS and (len(data.teams), len(data.fixtures)) != (
            20,
            380,
        ):
            raise QualityError(f"{season}: expected 20 clubs and 380 unique fixtures")
        results.append(data)
        sources[season] = {
            **data.coverage,
            "sha256": hashlib.sha256(body).hexdigest(),
            "raw_file_modified_at": timestamp.isoformat(),
        }

    teams = {}
    for team in sorted(
        (team for data in results for team in data.teams.values()),
        key=lambda row: (row.team_id, row.team_name),
    ):
        teams.setdefault(team.team_id, team)
    start = min(data.season.start_date for data in results)
    end = max(data.season.end_date for data in results)
    tables = {
        "dim_teams.csv": (Team, teams.values()),
        "dim_date.csv": (CalendarDate, calendar(start, end)),
        "dim_season.csv": (Season, [data.season for data in results]),
        "fixtures.csv": (Fixture, [row for data in results for row in data.fixtures]),
        "fact_team_matches.csv": (
            TeamMatch,
            [row for data in results for row in data.team_matches],
        ),
    }
    parent = settings.processed_dir / "openfootball" / revision
    parent.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory(dir=parent, prefix=".transform-") as staging:
        batch = Path(staging) / "bundle"
        batch.mkdir()
        for filename, (record_type, records) in tables.items():
            _write_csv(batch / filename, record_type, records)
        files = {
            filename: hashlib.sha256((batch / filename).read_bytes()).hexdigest()
            for filename in tables
        }
        manifest = (
            json.dumps(
                {
                    "schema_version": 1,
                    "source_revision": revision,
                    "seasons": sources,
                    "files": files,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n"
        )
        (batch / "manifest.json").write_text(manifest, encoding="utf-8")
        destination = parent / hashlib.sha256(manifest.encode("utf-8")).hexdigest()
        try:
            batch.rename(destination)
        except OSError as exc:
            if (
                exc.errno not in (errno.EEXIST, errno.ENOTEMPTY)
                or not destination.is_dir()
            ):
                raise
            if any(
                not (destination / file.name).is_file()
                or (destination / file.name).read_bytes() != file.read_bytes()
                for file in batch.iterdir()
            ):
                raise QualityError(
                    f"Existing processed bundle differs: {destination}"
                ) from exc
    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Transform local OpenFootball JSON into CSV."
    )
    parser.add_argument("--season", action="append", help="Season YYYY-YY, repeatable")
    parser.add_argument(
        "--revision", default=DEFAULT_REVISION, help="Full upstream Git commit SHA"
    )
    args = parser.parse_args(argv)
    try:
        settings = Settings.from_env()
        configure_logging(settings.log_level)
        destination = build_dataset(
            settings, args.revision, args.season or list(DEFAULT_SEASONS)
        )
    except (ExtractionError, OSError, ValueError) as exc:
        LOGGER.error("%s", exc)
        return 1
    print(destination)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
