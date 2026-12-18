# ETL pipeline runbook

Install the project dependencies and [initialize PostgreSQL](postgresql.md) from the project directory. Apply the current `sql/schema.sql` even if you already initialized the Stage 4 warehouse. It adds `analytics.etl_season_loads` while preserving the existing tables. Set the `PLA_DB_*` environment variables in the shell that runs Python. On Bash or Zsh, the [setup guide](setup.md) shows how to export the values from a local `.env` file.

## Run modes

```sh
python -m src.pipeline --help
python -m src.pipeline
python -m src.pipeline --season 2025
python -m src.pipeline --offline
python -m src.pipeline --extract-only --season 2025-26
python -m src.pipeline --transform-only --season 2025-26
python -m src.pipeline --load-only --bundle 'path/to/processed/bundle'
```

The default run extracts or reuses the pinned local OpenFootball captures, transforms the selected seasons, loads PostgreSQL, and exports all committed seasons. Repeat `--season` to select multiple seasons to load. With `--offline`, the full pipeline reads raw snapshots from disk, and PostgreSQL still needs to be available. `--transform-only` prints a processed bundle directory for a later `--load-only` run. Extract and transform modes can run without database credentials.

Run `python -m src.pipeline --export-only` to regenerate both dashboard datasets from the last committed warehouse snapshot. See the [export contract](dashboard_exports.md) for file locations, season selection and manifest behavior.

For updates, select the audited upstream commit with `--revision <full-sha>` and specify the seasons to refresh. `--refresh` redownloads the selected revision and keeps its source identity. Review coverage before changing revisions. The source revision is not an ordering signal. Two different revisions with full scores for the same fixture may contain corrections, and the explicitly selected bundle supplies the accepted values.

## Transaction behavior

The loader verifies the manifest schema, selected seasons and SHA-256 of the five exact CSV payloads. PostgreSQL copies them into transaction-local staging tables with header validation. Staged coverage must match the manifest, and every scored fixture must contribute two team rows. The loader then upserts dimensions, fixtures and team-match facts in order. It runs the warehouse cross-row quality checks before committing.

The entire database operation rolls back if a header, constraint, coverage or consistency check fails. A transaction advisory lock serializes pipelines using this loader against the same warehouse. Upserts avoid rewriting rows whose values are unchanged. A load revisits only the seasons selected in its bundle. A bundle that would lose a previously stored fixture or full-time score is rejected for review. Previously unavailable scores can become completed results in a subsequent revision. The pipeline does not perform a destructive full-table refresh.

`analytics.etl_season_loads` records the selected revision, bundle digest, fixture and score counts, latest scored date, completeness and time of successful load for each season. Reloading the identical bundle leaves the load timestamp unchanged. Display the latest scored date separately from the load timestamp when reporting freshness.

## Verify

For a dedicated PostgreSQL test database initialized with the project schema, export the database configuration and enable integration checks.

```sh
PLA_TEST_POSTGRES=1 python -m pytest
```

The integration tests roll back their synthetic seasons and verify first load, zero-change reload, incremental score availability, failed consistency checks, preservation of previous results, and dashboard data parity. The default test run skips PostgreSQL checks when the opt-in variable is absent.
