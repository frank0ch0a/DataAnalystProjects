"""Build a browser-test artifact from a synthetic season on an isolated CI database."""

import argparse
import json
import logging
from pathlib import Path

from src.config import Settings
from src.export.dashboard_exporter import ExportPaths, export_dashboards
from src.export.pages import WEB_ROOT, pack_pages
from src.extract.openfootball import DEFAULT_REVISION, snapshot_path
from src.load.postgres import DatabaseSettings, load_bundle
from src.transform.csv_bundle import build_dataset

SEASON = "2090-91"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    args = parser.parse_args()
    root = args.work_dir
    settings = Settings(root / "raw", root / "processed", logging.INFO)
    source = snapshot_path(settings.raw_dir, SEASON, DEFAULT_REVISION)
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(
        json.dumps(
            {
                "name": "English Premier League 2090/91",
                "matches": [
                    {
                        "date": "2090-08-10",
                        "team1": "Test City",
                        "team2": "Test Town",
                        "score": [3, 1],
                    },
                    {"date": "2090-08-15", "team1": "Test Town", "team2": "Test City"},
                ],
            }
        ),
        encoding="utf-8",
    )
    paths = ExportPaths(root / "web-data", root / "powerbi-data")
    with DatabaseSettings.from_env().connect() as connection:
        load_bundle(connection, build_dataset(settings, DEFAULT_REVISION, [SEASON]))
        export_dashboards(connection, paths, [SEASON])
    pack_pages(WEB_ROOT, paths.web, root / "site", (SEASON,))


if __name__ == "__main__":
    main()
