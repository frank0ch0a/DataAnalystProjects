"""Command-line entry point for a standalone OpenFootball extraction."""

import argparse
import logging
from collections.abc import Sequence

from src.config import Settings
from src.extract.openfootball import (
    DEFAULT_REVISION,
    DEFAULT_SEASONS,
    ExtractionError,
    create_session,
    extract_season,
)
from src.logging_config import configure_logging

LOGGER = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract OpenFootball Premier League JSON."
    )
    parser.add_argument("--season", action="append", help="Season YYYY-YY, repeatable")
    parser.add_argument(
        "--revision", default=DEFAULT_REVISION, help="Full upstream Git commit SHA"
    )
    parser.add_argument(
        "--refresh", action="store_true", help="Download even if cached locally"
    )
    args = parser.parse_args(argv)

    try:
        settings = Settings.from_env()
        configure_logging(settings.log_level)
        with create_session() as session:
            for season in dict.fromkeys(args.season or DEFAULT_SEASONS):
                coverage = extract_season(
                    session,
                    settings.raw_dir,
                    season,
                    args.revision,
                    refresh=args.refresh,
                )
                LOGGER.info(
                    "%s: %d fixtures, %d teams, %d with a full-time score, latest scored date %s",
                    season,
                    coverage.fixtures,
                    coverage.teams,
                    coverage.scored_fixtures,
                    coverage.latest_scored_date,
                )
    except (ExtractionError, OSError, ValueError) as exc:
        LOGGER.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
