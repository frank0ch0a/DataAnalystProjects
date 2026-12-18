"""Build consistent web and Power BI snapshots from the analytics warehouse."""

import hashlib
import json
import logging
import os
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal
from errno import EEXIST, ENOTEMPTY
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from uuid import UUID

from psycopg import Connection, sql
from psycopg.rows import dict_row

from src.config import PROJECT_ROOT

LOGGER = logging.getLogger(__name__)
SCHEMA_VERSION = 1
SOURCE = {
    "name": "OpenFootball",
    "url": "https://github.com/openfootball/football.json",
    "license": "CC0-1.0",
}
PBI_QUERIES = {
    "dim_teams.csv": """
        SELECT t.team_id, t.team_name
        FROM analytics.dim_teams AS t
        WHERE EXISTS (
            SELECT 1 FROM analytics.fact_fixtures AS f
            WHERE f.season_id = ANY(%s) AND t.team_id IN (f.home_team_id, f.away_team_id)
        )
        ORDER BY t.team_id
    """,
    "dim_date.csv": """
        SELECT (EXTRACT(YEAR FROM d) * 10000 + EXTRACT(MONTH FROM d) * 100 + EXTRACT(DAY FROM d))::int
                   AS date_id,
               d::date AS full_date, EXTRACT(DAY FROM d)::int AS day,
               EXTRACT(MONTH FROM d)::int AS month, TO_CHAR(d, 'FMMonth') AS month_name,
               EXTRACT(QUARTER FROM d)::int AS quarter, EXTRACT(YEAR FROM d)::int AS year,
               EXTRACT(ISODOW FROM d)::int AS day_of_week, TO_CHAR(d, 'FMDay') AS day_name
        FROM (
            SELECT MIN(match_date) AS first_date, MAX(match_date) AS last_date
            FROM analytics.fact_fixtures WHERE season_id = ANY(%s)
        ) AS bounds
        CROSS JOIN LATERAL GENERATE_SERIES(
            first_date::timestamp, last_date::timestamp, INTERVAL '1 day'
        ) AS series(d)
        ORDER BY full_date
    """,
    "dim_season.csv": """
        SELECT season_id, season_name, start_date, end_date
        FROM analytics.dim_season WHERE season_id = ANY(%s) ORDER BY season_id
    """,
    "fact_fixtures.csv": """
        SELECT match_id, season_id, date_id, match_date, kickoff_time, matchday,
               home_team_id, away_team_id, home_goals, away_goals, result_status
        FROM analytics.fact_fixtures WHERE season_id = ANY(%s)
        ORDER BY season_id, match_date, kickoff_time NULLS LAST, match_id
    """,
    "fact_team_matches.csv": """
        SELECT match_id, team_id, opponent_team_id, date_id, season_id, is_home::text AS is_home,
               goals_for, goals_against, goal_difference, result, points
        FROM analytics.fact_team_matches WHERE season_id = ANY(%s)
        ORDER BY season_id, date_id, match_id, is_home DESC
    """,
    "etl_season_loads.csv": """
        SELECT season_id, source_revision, bundle_sha256, fixtures_loaded, scored_fixtures,
               latest_scored_date, results_complete::text AS results_complete, loaded_at
        FROM analytics.etl_season_loads WHERE season_id = ANY(%s) ORDER BY season_id
    """,
    "team_season_standings.csv": """
        SELECT season_id, team_id, matches_played, points, goals_for, goals_against,
               goal_difference, league_position, results_complete::text AS results_complete
        FROM analytics.v_league_standings WHERE season_id = ANY(%s)
        ORDER BY season_id, team_id
    """,
}


class ExportError(ValueError):
    """The data is not suitable for an export release."""


@dataclass(frozen=True)
class ExportPaths:
    web: Path
    powerbi: Path

    def __post_init__(self) -> None:
        web, powerbi = self.web.resolve(), self.powerbi.resolve()
        if web == powerbi or web in powerbi.parents or powerbi in web.parents:
            raise ExportError("Web and Power BI data directories must be separate")

    @classmethod
    def from_env(cls) -> "ExportPaths":
        return cls(
            PROJECT_ROOT
            / Path(
                os.environ.get("PLA_WEB_DATA_DIR", "dashboards/web/data")
            ).expanduser(),
            PROJECT_ROOT
            / Path(
                os.environ.get("PLA_POWERBI_DATA_DIR", "dashboards/powerbi/data")
            ).expanduser(),
        )


def _json_value(value: object) -> str | float:
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError(f"Unsupported JSON type: {type(value).__name__}")


def _json_bytes(data: object) -> bytes:
    return (
        json.dumps(
            data,
            default=_json_value,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


def _sha256(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def _collect(
    connection: Connection, requested: list[str] | None
) -> tuple[list[dict], dict, dict]:
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT k.season_id, k.season_name, k.fixtures_available, k.matches_played,
                   k.team_appearances, k.fixtures_without_score, k.drawn_matches, k.home_wins,
                   k.away_wins, k.total_goals, k.goals_per_match, k.result_coverage,
                   k.latest_scored_date, k.results_complete, l.source_revision, l.loaded_at
            FROM analytics.v_league_kpis AS k
            JOIN analytics.etl_season_loads AS l USING (season_id)
            ORDER BY k.season_id
            """
        )
        coverage = [
            row
            for row in cursor.fetchall()
            if requested is None or row["season_id"] in requested
        ]
        seasons = [row["season_id"] for row in coverage]
        if not seasons:
            raise ExportError("No loaded seasons are available for export")
        if requested is not None and set(seasons) != set(requested):
            raise ExportError(
                f"Seasons not loaded: {', '.join(sorted(set(requested) - set(seasons)))}"
            )
        if any(not re.fullmatch(r"[0-9]{4}-[0-9]{2}", season) for season in seasons):
            raise ExportError("Invalid season identifier in the warehouse")

        for filename in ("validation.sql", "analytics_validation.sql"):
            cursor.execute(
                (PROJECT_ROOT / "sql" / filename).read_text(encoding="utf-8")
            )
            if cursor.fetchone() is not None:
                raise ExportError(f"Warehouse export blocked by {filename}")

        web_files = {}
        for season in seasons:
            cursor.execute(
                """
                SELECT match_id, match_date, kickoff_time, matchday,
                       home_team_id, away_team_id, home_goals, away_goals, result_status
                FROM analytics.fact_fixtures WHERE season_id = %s
                ORDER BY match_date, kickoff_time NULLS LAST, match_id
                """,
                (season,),
            )
            fixtures = cursor.fetchall()
            cursor.execute(
                """
                SELECT team_id, team_name, league_position, matches_played,
                       wins, draws, losses, goals_for, goals_against, goal_difference, points
                FROM analytics.v_league_standings WHERE season_id = %s
                ORDER BY league_position NULLS LAST, team_name, team_id
                """,
                (season,),
            )
            web_files[f"seasons/{season}.json"] = _json_bytes(
                {
                    "schema_version": SCHEMA_VERSION,
                    "season_id": season,
                    "fixtures": fixtures,
                    "standings": cursor.fetchall(),
                }
            )

        powerbi_files = {}
        for filename, query in PBI_QUERIES.items():
            with cursor.copy(
                sql.SQL("COPY ({}) TO STDOUT WITH (FORMAT CSV, HEADER TRUE)").format(
                    sql.SQL(query)
                ),
                (seasons,),
            ) as copy:
                powerbi_files[filename] = b"".join(copy)
    return coverage, web_files, powerbi_files


def _store_release(root: Path, release_id: str, files: dict[str, bytes]) -> None:
    releases = root / "releases"
    releases.mkdir(parents=True, exist_ok=True)
    destination = releases / release_id
    with TemporaryDirectory(dir=releases, prefix=".export-") as temporary:
        batch = Path(temporary) / "release"
        batch.mkdir()
        for name, content in files.items():
            target = batch / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        try:
            batch.rename(destination)
        except OSError as exc:
            if exc.errno not in (EEXIST, ENOTEMPTY) or not destination.is_dir():
                raise
            if any(
                not (destination / name).is_file()
                or (destination / name).read_bytes() != content
                for name, content in files.items()
            ):
                raise ExportError(
                    f"Existing export release is incomplete or modified: {destination}"
                ) from exc


def _replace_manifest(root: Path, data: bytes) -> None:
    with NamedTemporaryFile(dir=root, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(data)
            output.close()
            temporary.replace(root / "manifest.json")
        finally:
            temporary.unlink(missing_ok=True)


def export_dashboards(
    connection: Connection, paths: ExportPaths, seasons: list[str] | None = None
) -> str:
    with connection.transaction():
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        connection.execute("SET LOCAL TIME ZONE 'UTC'")
        connection.execute("SET LOCAL DateStyle TO 'ISO, YMD'")
        coverage, web_files, powerbi_files = _collect(connection, seasons)
    web_hashes = {name: _sha256(body) for name, body in web_files.items()}
    pbi_hashes = {name: _sha256(body) for name, body in powerbi_files.items()}
    shared = {"schema_version": SCHEMA_VERSION, "source": SOURCE, "seasons": coverage}
    release_id = _sha256(
        _json_bytes({**shared, "web": web_hashes, "powerbi": pbi_hashes})
    )
    prefix = f"releases/{release_id}"
    season_files = {
        row["season_id"]: f"seasons/{row['season_id']}.json" for row in coverage
    }
    web_manifest = {
        **shared,
        "release_id": release_id,
        "seasons": [
            {
                **row,
                "data": f"{prefix}/{season_files[row['season_id']]}",
                "sha256": web_hashes[season_files[row["season_id"]]],
            }
            for row in coverage
        ],
    }
    powerbi_manifest = {
        **shared,
        "release_id": release_id,
        "files": {
            name: {"path": f"{prefix}/{name}", "sha256": digest}
            for name, digest in pbi_hashes.items()
        },
    }
    _store_release(paths.web, release_id, web_files)
    _store_release(paths.powerbi, release_id, powerbi_files)
    _replace_manifest(paths.powerbi, _json_bytes(powerbi_manifest))
    _replace_manifest(paths.web, _json_bytes(web_manifest))
    LOGGER.info(
        "Exported %d seasons as dashboard data release %s", len(coverage), release_id
    )
    return release_id
