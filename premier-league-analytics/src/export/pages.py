"""Validate, rebuild and package the Premier League GitHub Pages artifact."""

import argparse
import hashlib
import json
import logging
import re
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import requests
from psycopg import Error as DatabaseError

from src.config import PROJECT_ROOT, Settings
from src.export.dashboard_exporter import (
    SOURCE,
    ExportError,
    ExportPaths,
    export_dashboards,
)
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
OPEN_SEASON = DEFAULT_SEASONS[-1]
WEB_ROOT = PROJECT_ROOT / "dashboards" / "web"
STATIC_FILES = (
    "index.html",
    "assets/css/dashboard.css",
    "assets/js/app.mjs",
    "assets/js/charts.mjs",
    "assets/js/components.mjs",
    "assets/js/data.mjs",
    "assets/js/metrics.mjs",
    "assets/js/views.mjs",
)


def _digest(value: object, length: int) -> bool:
    return (
        isinstance(value, str)
        and re.fullmatch(rf"[a-f0-9]{{{length}}}", value) is not None
    )


def _manifest(raw: bytes, seasons: tuple[str, ...]) -> dict:
    data = json.loads(raw)
    if (
        not isinstance(data, dict)
        or data.get("schema_version") != 1
        or data.get("source") != SOURCE
        or not _digest(data.get("release_id"), 64)
        or not isinstance(data.get("seasons"), list)
    ):
        raise ExportError("Expected a version 1 Premier League Analytics web manifest")
    rows = data["seasons"]
    if len(rows) != len(seasons) or any(
        not isinstance(row, dict) or not isinstance(row.get("season_id"), str)
        for row in rows
    ):
        raise ExportError("Web manifest does not cover exactly the expected seasons")
    if sorted(row["season_id"] for row in rows) != sorted(seasons):
        raise ExportError("Web manifest does not cover exactly the expected seasons")

    for row in rows:
        season = row["season_id"]
        files = f"releases/{data['release_id']}/seasons/{season}.json"
        if row.get("data") != files or not _digest(row.get("source_revision"), 40):
            raise ExportError(f"{season}: invalid asset path or source revision")
        if not _digest(row.get("sha256"), 64):
            raise ExportError(f"{season}: invalid asset checksum")
        fixtures, scored = row.get("fixtures_available"), row.get("matches_played")
        if (
            type(fixtures) is not int
            or type(scored) is not int
            or not 0 <= scored <= fixtures
            or row.get("fixtures_without_score") != fixtures - scored
            or row.get("team_appearances") != 2 * scored
            or type(row.get("results_complete")) is not bool
        ):
            raise ExportError(f"{season}: invalid fixture coverage")
        latest = row.get("latest_scored_date")
        try:
            if (latest is None) != (scored == 0):
                raise ValueError
            if latest is not None:
                date.fromisoformat(latest)
        except (TypeError, ValueError) as exc:
            raise ExportError(f"{season}: invalid latest scored date") from exc
        if seasons == DEFAULT_SEASONS and (
            fixtures != 380
            or (
                season != OPEN_SEASON
                and (
                    scored != 380
                    or not row["results_complete"]
                    or row["source_revision"] != DEFAULT_REVISION
                )
            )
        ):
            raise ExportError(f"{season}: published historical coverage is incomplete")
    return data


def _read_file(root: Path, name: str) -> bytes:
    file = root / name
    if (
        not file.is_file()
        or file.is_symlink()
        or not file.resolve().is_relative_to(root.resolve())
    ):
        raise ExportError(f"Missing or unsafe artifact file: {name}")
    return file.read_bytes()


def pack_pages(
    static_root: Path,
    data_root: Path,
    output: Path,
    seasons: tuple[str, ...] = DEFAULT_SEASONS,
) -> str:
    raw = _read_file(data_root, "manifest.json")
    manifest = _manifest(raw, seasons)
    files = {name: _read_file(static_root, name) for name in STATIC_FILES}
    files["data/manifest.json"] = raw

    for row in manifest["seasons"]:
        season = row["season_id"]
        body = _read_file(data_root, row["data"])
        if hashlib.sha256(body).hexdigest() != row["sha256"]:
            raise ExportError(f"{season}: web asset checksum mismatch")
        payload = json.loads(body)
        if not isinstance(payload, dict):
            raise ExportError(f"{season}: web asset must be a JSON object")
        fixtures = payload.get("fixtures")
        standings = payload.get("standings")
        if (
            payload.get("schema_version") != 1
            or payload.get("season_id") != season
            or not isinstance(fixtures, list)
            or len(fixtures) != row["fixtures_available"]
            or any(
                not isinstance(item, dict)
                or item.get("result_status") not in ("scored", "score_unavailable")
                for item in fixtures
            )
            or not isinstance(standings, list)
            or sum(item["result_status"] == "scored" for item in fixtures)
            != row["matches_played"]
        ):
            raise ExportError(f"{season}: web asset disagrees with its manifest")
        files[f"data/{row['data']}"] = body

    if output.exists():
        raise ExportError(f"Choose a new Pages artifact directory: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".pages-") as temporary:
        stage = Path(temporary) / "artifact"
        for name, body in files.items():
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        stage.rename(output)
    return manifest["release_id"]


def previous_release(site: str, bootstrap: bool) -> dict | None:
    url = urlsplit(site)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or url.query
        or url.fragment
    ):
        raise ExportError("Use the canonical HTTPS Pages base URL")
    base = site.rstrip("/")
    with requests.Session() as session:
        response = session.get(
            f"{base}/data/manifest.json",
            timeout=(5, 20),
            allow_redirects=False,
            headers={"Cache-Control": "no-cache"},
        )
        if bootstrap:
            if response.status_code != 404:
                raise ExportError(
                    "Bootstrap requires a site without a published manifest"
                )
            home = session.get(f"{base}/", timeout=(5, 20), allow_redirects=False)
            if home.status_code != 404:
                raise ExportError(
                    "Pages already serves a site or redirects; review it before deployment"
                )
            return None
        if response.status_code != 200:
            raise ExportError(
                f"Could not verify the previous Pages release (HTTP {response.status_code})"
            )
        return _manifest(response.content, DEFAULT_SEASONS)


def refresh(revision: str, output: Path, previous: dict | None = None) -> str:
    if not _digest(revision, 40):
        raise ExportError("Use a full lowercase source commit SHA")
    settings = Settings.from_env()
    paths = ExportPaths.from_env()
    with DatabaseSettings.from_env().connect() as connection:

        def load(source_revision: str, seasons: tuple[str, ...]) -> None:
            extract_batch(settings.raw_dir, seasons, source_revision)
            load_bundle(
                connection, build_dataset(settings, source_revision, list(seasons))
            )

        load(DEFAULT_REVISION, DEFAULT_SEASONS)
        prior_revision = DEFAULT_REVISION
        if previous is not None:
            [prior] = (
                row for row in previous["seasons"] if row["season_id"] == OPEN_SEASON
            )
            prior_revision = prior["source_revision"]
            if prior_revision != DEFAULT_REVISION:
                load(prior_revision, (OPEN_SEASON,))
            stored = connection.execute(
                "SELECT scored_fixtures, latest_scored_date FROM analytics.etl_season_loads "
                "WHERE season_id = %s",
                (OPEN_SEASON,),
            ).fetchone()
            count, latest = stored
            if (
                count != prior["matches_played"]
                or (latest.isoformat() if latest is not None else None)
                != prior["latest_scored_date"]
            ):
                raise ExportError(
                    "Could not reconstruct the coverage of the last deployed release"
                )
        if revision != prior_revision:
            load(revision, (OPEN_SEASON,))
        export_dashboards(connection, paths, list(DEFAULT_SEASONS))
    return pack_pages(WEB_ROOT, paths.web, output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build an unpublished GitHub Pages artifact."
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--revision", help="Full Git SHA; defaults to the previous or audited revision"
    )
    parser.add_argument("--previous-site", help="Canonical HTTPS URL from GitHub Pages")
    parser.add_argument(
        "--bootstrap", action="store_true", help="Allow an explicitly empty site"
    )
    args = parser.parse_args(argv)
    if args.bootstrap and not args.previous_site:
        parser.error("--bootstrap requires --previous-site")
    try:
        configure_logging(Settings.from_env().log_level)
        previous = (
            previous_release(args.previous_site, args.bootstrap)
            if args.previous_site
            else None
        )
        previous_revision = DEFAULT_REVISION
        if previous is not None:
            previous_revision = next(
                row["source_revision"]
                for row in previous["seasons"]
                if row["season_id"] == OPEN_SEASON
            )
        print(refresh(args.revision or previous_revision, args.output, previous))
    except (
        DatabaseError,
        ExtractionError,
        OSError,
        ValueError,
        requests.RequestException,
    ) as exc:
        LOGGER.error("Pages build failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
