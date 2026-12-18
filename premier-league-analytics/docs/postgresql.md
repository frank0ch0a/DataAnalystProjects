# Local PostgreSQL warehouse

Use PostgreSQL 16.16 with Docker Compose v2 or later. On macOS and Windows, start Docker Desktop with Linux containers. On Linux, start Docker Engine with the Compose plugin. Run the project commands from the directory that contains `docker-compose.yml`.

## Start, initialize and stop

Create `.env` from `.env.example` if you do not already have one. Set `PLA_DB_PASSWORD` to a unique local password. The default database is `premier_league_analytics`, and its host port is `55432`. Change `PLA_DB_PORT` if it is in use. The port is bound to `127.0.0.1`.

```sh
docker compose config --quiet
docker compose up -d --wait
docker compose ps
docker compose logs postgres
```

Apply the schema and indexes from Bash or Zsh.

```sh
docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/schema.sql
docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/indexes.sql
```

From PowerShell, pipe the files into the same command.

```powershell
Get-Content -Raw sql/schema.sql | docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
Get-Content -Raw sql/indexes.sql | docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

`docker compose stop` stops the service. `docker compose up -d --wait` starts it again with the existing database on the named volume. The official image reads the bootstrap database name, user and password on first initialization. For an existing volume, change credentials inside PostgreSQL and update `.env` to match. The development bootstrap user owns the project database. Use a read-only role with access to the `analytics` schema for shared reporting.

## Connect and back up

- **psql.** Run `docker compose exec postgres sh -c 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"'` for the container client. An installed host client can use `psql -h 127.0.0.1 -p 55432 -U pla_local -d premier_league_analytics -W`.
- **DBeaver Community.** Create a PostgreSQL connection. Select host `127.0.0.1`, port `55432`, and the database and credentials from `.env`. Test the connection and expand the `analytics` schema.
- **Python.** The Psycopg loader reads `PLA_DB_HOST`, `PLA_DB_PORT`, `PLA_DB_NAME`, `PLA_DB_USER` and `PLA_DB_PASSWORD` from the process environment. See the [ETL runbook](pipeline.md) for loading and integration tests.
- **Power BI Desktop.** On Windows, select **Get Data → PostgreSQL database**, enter the reachable host and port as `server:port`, enter the database name, and authenticate with database credentials. The loopback address works when PostgreSQL is on the same Windows host. For a separate Windows machine, use the pipeline's CSV exports or an authorized secure connection to PostgreSQL. The macOS loopback binding is local to the Mac. [Microsoft PostgreSQL connector documentation](https://learn.microsoft.com/en-us/power-query/connectors/postgresql)

To create a local plain-SQL backup on Bash or Zsh, choose a new filename in the ignored `backups/` directory.

```sh
mkdir -p backups
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > backups/premier_league_analytics.sql
```

Restore into a separate database through `psql -X -v ON_ERROR_STOP=1 -d <restore_database> -f <backup_file>` with the appropriate connection options. See [PostgreSQL SQL Dump](https://www.postgresql.org/docs/16/backup-dump.html) for owner and restore considerations.

## Native PostgreSQL alternative

Use a local PostgreSQL 16 installation through the [PostgreSQL downloads page](https://www.postgresql.org/download/). Start the local server, then open `psql` as an existing administrative role. Create the project role and database once.

```sql
CREATE ROLE pla_local LOGIN;
\password pla_local
CREATE DATABASE premier_league_analytics OWNER pla_local;
```

Use the server's port (commonly `5432`) in `.env`. As `pla_local`, apply the definitions with `psql -X -v ON_ERROR_STOP=1 -f sql/schema.sql -f sql/indexes.sql` and the appropriate host, port and database options.

## Schema and validation

The `analytics` schema contains three dimensions and two facts. The dimension keys are a club UUID, an integer calendar key and a season string. `fact_fixtures` contains one row per scheduled match. `fact_team_matches` contains the two analytical perspectives for each scored fixture. A composite foreign key keeps the season and date aligned with the fixture, and a reschedule cascades the date key to its team rows. Distinct-side and points constraints enforce the row rules. The indexes support season, date, team and opponent lookups.

Run the synthetic smoke test through `psql` with `ON_ERROR_STOP=1` after applying the schema and indexes. It checks keys, rejected values, reschedule behavior and the presence of an index. The test rolls back its own rows.

```sh
docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < tests/integration/schema_smoke.sql
docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/validation.sql
```

`validation.sql` should return zero rows. It audits fixture membership, mirrored scores, exactly two rows per scored fixture, no appearances for unscored fixtures, and dates within the season. The ETL runs those checks inside the load transaction and records successful per-season provenance in `analytics.etl_season_loads`.

Once the warehouse is loaded, apply `sql/views.sql` and run the examples in the [SQL analytics guide](sql_analytics.md).
