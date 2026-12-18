"""Run the transformation against local OpenFootball snapshots."""

import argparse
import logging

from src.config import Settings
from src.extract.openfootball import DEFAULT_REVISION, DEFAULT_SEASONS, ExtractionError
from src.logging_config import configure_logging
from src.transform.csv_bundle import build_dataset

LOGGER = logging.getLogger(__name__)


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
        print(
            build_dataset(settings, args.revision, args.season or list(DEFAULT_SEASONS))
        )
    except (ExtractionError, OSError, ValueError) as exc:
        LOGGER.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
