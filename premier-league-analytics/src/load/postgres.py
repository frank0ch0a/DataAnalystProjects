"""Stage and upsert a verified bundle in one PostgreSQL transaction."""

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from psycopg import Connection, connect, sql

from src.config import PROJECT_ROOT
from src.load.bundle import TABLES, Bundle, LoadError, read_bundle

LOGGER = logging.getLogger(__name__)
VALIDATION_SQL = PROJECT_ROOT / "sql" / "validation.sql"


@dataclass(frozen=True)
class DatabaseSettings:
    host: str
    port: int
    name: str
    user: str
    password: str = field(repr=False)

    @classmethod
    def from_env(cls) -> "DatabaseSettings":
        password = os.environ.get("PLA_DB_PASSWORD")
        if not password:
            raise LoadError("Set PLA_DB_PASSWORD before loading the warehouse")
        try:
            port = int(os.environ.get("PLA_DB_PORT", "55432"))
        except ValueError as exc:
            raise LoadError("PLA_DB_PORT must be an integer from 1 to 65535") from exc
        if not 1 <= port <= 65535:
            raise LoadError("PLA_DB_PORT must be an integer from 1 to 65535")
        return cls(
            os.environ.get("PLA_DB_HOST", "127.0.0.1"),
            port,
            os.environ.get("PLA_DB_NAME", "premier_league_analytics"),
            os.environ.get("PLA_DB_USER", "pla_local"),
            password,
        )

    def connect(self) -> Connection:
        return connect(
            host=self.host,
            port=self.port,
            dbname=self.name,
            user=self.user,
            password=self.password,
            connect_timeout=10,
            autocommit=True,
        )


def _stage_table(connection: Connection, table: str, body: bytes) -> list[str]:
    stage = sql.Identifier(f"stage_{table}")
    target = sql.Identifier("analytics", table)
    connection.execute(
        sql.SQL("CREATE TEMP TABLE {} (LIKE {}) ON COMMIT DROP").format(stage, target)
    )
    with connection.cursor() as cursor:
        with cursor.copy(
            sql.SQL("COPY {} FROM STDIN WITH (FORMAT CSV, HEADER MATCH)").format(stage)
        ) as copy:
            copy.write(body)
        cursor.execute(sql.SQL("SELECT * FROM {} LIMIT 0").format(stage))
        return [column.name for column in cursor.description]


def _upsert(
    connection: Connection, table: str, columns: list[str], key: tuple[str, ...]
) -> int:
    join = sql.SQL(", ").join
    all_columns = join(map(sql.Identifier, columns))
    non_key = [column for column in columns if column not in key]
    current = join(sql.Identifier("destination", column) for column in non_key)
    incoming = join(sql.Identifier("excluded", column) for column in non_key)
    statement = sql.SQL(
        "INSERT INTO {} AS destination ({}) SELECT {} FROM {} "
        "ON CONFLICT ({}) DO UPDATE SET ({}) = ROW({}) "
        "WHERE ROW({}) IS DISTINCT FROM ROW({})"
    ).format(
        sql.Identifier("analytics", table),
        all_columns,
        all_columns,
        sql.Identifier("pg_temp", f"stage_{table}"),
        join(map(sql.Identifier, key)),
        join(map(sql.Identifier, non_key)),
        incoming,
        current,
        incoming,
    )
    return connection.execute(statement).rowcount


def _check_staged_data(connection: Connection, bundle: Bundle) -> dict:
    seasons = {
        season
        for (season,) in connection.execute("SELECT season_id FROM stage_dim_season")
    }
    coverage = {
        season: (fixtures, scored, latest_score)
        for season, fixtures, scored, latest_score in connection.execute(
            """
            SELECT season_id, COUNT(*),
                   COUNT(*) FILTER (WHERE result_status = 'scored'),
                   MAX(match_date) FILTER (WHERE result_status = 'scored')
            FROM stage_fact_fixtures
            GROUP BY season_id
            """
        )
    }
    if seasons != set(bundle.seasons) or set(coverage) != seasons:
        raise LoadError(
            "Manifest, fixture and season CSVs disagree on the loaded seasons"
        )
    appearances = dict(
        connection.execute(
            "SELECT season_id, COUNT(*) FROM stage_fact_team_matches GROUP BY season_id"
        ).fetchall()
    )
    for season, (fixtures, scored, latest) in coverage.items():
        expected = bundle.seasons[season]
        if (fixtures, scored, latest.isoformat() if latest else None) != (
            expected["valid"],
            expected["scored"],
            expected.get("latest_scored_date"),
        ):
            raise LoadError(f"{season}: staged fixture coverage differs from manifest")
        if expected["results_complete"] and scored != fixtures:
            raise LoadError(
                f"{season}: complete results require a score for every fixture"
            )
        if appearances.get(season, 0) != 2 * scored:
            raise LoadError(
                f"{season}: expected two staged team rows per scored fixture"
            )

    if connection.execute(
        """
        SELECT 1 FROM stage_fact_team_matches AS tm
        LEFT JOIN stage_fact_fixtures AS f USING (match_id, season_id, date_id)
        WHERE f.match_id IS NULL LIMIT 1
        """
    ).fetchone():
        raise LoadError(
            "Bundle contains a team row without its matching staged fixture"
        )

    if connection.execute(
        """
        SELECT 1 FROM analytics.fact_fixtures AS existing
        JOIN stage_dim_season AS seasons USING (season_id)
        LEFT JOIN stage_fact_fixtures AS incoming USING (match_id)
        WHERE incoming.match_id IS NULL
           OR (existing.result_status = 'scored' AND incoming.result_status <> 'scored')
        LIMIT 1
        """
    ).fetchone():
        raise LoadError(
            "Incoming coverage would remove a stored fixture or full-time score"
        )
    return coverage


def _record_coverage(connection: Connection, bundle: Bundle, coverage: dict) -> None:
    with connection.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO analytics.etl_season_loads AS destination
                (season_id, source_revision, bundle_sha256, fixtures_loaded,
                 scored_fixtures, latest_scored_date, results_complete)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (season_id) DO UPDATE SET
                source_revision = EXCLUDED.source_revision,
                bundle_sha256 = EXCLUDED.bundle_sha256,
                fixtures_loaded = EXCLUDED.fixtures_loaded,
                scored_fixtures = EXCLUDED.scored_fixtures,
                latest_scored_date = EXCLUDED.latest_scored_date,
                results_complete = EXCLUDED.results_complete,
                loaded_at = transaction_timestamp()
            WHERE destination.bundle_sha256 IS DISTINCT FROM EXCLUDED.bundle_sha256
            """,
            [
                (
                    season,
                    bundle.revision,
                    bundle.sha256,
                    *counts,
                    bundle.seasons[season]["results_complete"],
                )
                for season, counts in coverage.items()
            ],
        )


def load_bundle(connection: Connection, path: Path) -> dict[str, int]:
    bundle = read_bundle(path)
    with connection.transaction():
        connection.execute("SET LOCAL lock_timeout = '10s'")
        connection.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            ("pla.warehouse.load",),
        )
        columns = {
            table: _stage_table(connection, table, bundle.tables[filename])
            for filename, table, _ in TABLES
        }
        coverage = _check_staged_data(connection, bundle)
        changed = {
            table: _upsert(connection, table, columns[table], key)
            for _, table, key in TABLES
        }
        violations = connection.execute(VALIDATION_SQL.read_text(encoding="utf-8"))
        rows = violations.fetchmany(5)
        if rows:
            details = ", ".join(f"{match_id} {reason}" for match_id, reason in rows)
            raise LoadError(f"Warehouse quality check failed: {details}")
        _record_coverage(connection, bundle, coverage)
        for _, table, _ in TABLES:
            connection.execute(
                sql.SQL("DROP TABLE {}").format(
                    sql.Identifier("pg_temp", f"stage_{table}")
                )
            )
    LOGGER.info(
        "Loaded %s at %s. Rows inserted or changed: %s", path, bundle.revision, changed
    )
    return changed
