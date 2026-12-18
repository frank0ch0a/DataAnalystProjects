"""Run the OpenFootball extract, transform and PostgreSQL load pipeline."""

import argparse
import logging
import re
from pathlib import Path

from psycopg import Error as DatabaseError

from src.config import Settings
from src.export.dashboard_exporter import ExportPaths, export_dashboards
from src.extract.openfootball import (
    DEFAULT_REVISION,
    DEFAULT_SEASONS,
    ExtractionError,
    extract_batch,
)
from src.load.postgres import DatabaseSettings, load_bundle
from src.logging_config import configure_logging
from src.transform.csv_bundle import build_dataset

LOGGER = logging.getLogger(__name__)


def _season_key(value: str) -> str:
    if re.fullmatch(r"[0-9]{4}", value):
        return f"{value}-{(int(value) + 1) % 100:02d}"
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Premier League Analytics ETL.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--extract-only", action="store_true")
    mode.add_argument("--transform-only", action="store_true")
    mode.add_argument("--load-only", action="store_true")
    mode.add_argument(
        "--export-only",
        action="store_true",
        help="Export dashboard data from PostgreSQL",
    )
    parser.add_argument(
        "--bundle", type=Path, help="Existing CSV bundle for --load-only"
    )
    parser.add_argument(
        "--season",
        action="append",
        type=_season_key,
        help="YYYY or YYYY-YY, repeatable",
    )
    parser.add_argument("--revision", help="Full upstream Git commit SHA")
    network = parser.add_mutually_exclusive_group()
    network.add_argument(
        "--offline", action="store_true", help="Run ETL from local raw snapshots"
    )
    network.add_argument(
        "--refresh", action="store_true", help="Redownload the selected revision"
    )
    args = parser.parse_args(argv)

    if args.load_only != (args.bundle is not None):
        parser.error("--load-only and --bundle are required together")
    if args.load_only and (
        args.season or args.revision or args.refresh or args.offline
    ):
        parser.error("--load-only takes its revision and seasons from the bundle")
    if args.export_only and (args.revision or args.refresh or args.offline):
        parser.error("--export-only uses the committed source revisions in PostgreSQL")
    if (args.extract_only and args.offline) or (
        args.transform_only and (args.refresh or args.offline)
    ):
        parser.error("The selected mode does not use that network option")

    seasons = args.season or list(DEFAULT_SEASONS)
    revision = args.revision or DEFAULT_REVISION
    try:
        settings = Settings.from_env()
        configure_logging(settings.log_level)
        if args.extract_only:
            extract_batch(settings.raw_dir, seasons, revision, refresh=args.refresh)
            return 0
        if args.transform_only:
            print(build_dataset(settings, revision, seasons))
            return 0

        database = DatabaseSettings.from_env()
        if args.export_only:
            with database.connect() as connection:
                export_dashboards(connection, ExportPaths.from_env(), args.season)
            return 0
        if args.load_only:
            bundle = args.bundle
        else:
            export_paths = ExportPaths.from_env()
            if not args.offline:
                extract_batch(settings.raw_dir, seasons, revision, refresh=args.refresh)
            bundle = build_dataset(settings, revision, seasons)
        with database.connect() as connection:
            load_bundle(connection, bundle)
            if not args.load_only:
                export_dashboards(connection, export_paths)
    except (DatabaseError, ExtractionError, OSError, ValueError) as exc:
        LOGGER.error("ETL failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
