# Local development

Run the following commands from the Premier League Analytics project directory. The code and Ruff configuration target Python 3.12 syntax and standard library APIs.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip check
python -m ruff check .
python -m ruff format --check .
python -m pytest
```

On Windows PowerShell, activate the environment with `.\.venv\Scripts\Activate.ps1`. In VS Code, select the interpreter inside `.venv`. Use `requirements.txt` for runtime dependencies and `requirements-dev.txt` for development. Top-level versions are pinned. Pip resolves transitive dependencies from the requirements of the pinned packages.

By default, raw and processed paths are rooted in the project directory. Override them by exporting `PLA_RAW_DIR` and `PLA_PROCESSED_DIR`. Export `PLA_LOG_LEVEL` to change the console log level. The application modules read the process environment. For a local POSIX shell session, you can copy `.env.example` to `.env`, edit the values, then run the following commands.

```sh
set -a
. ./.env
set +a
```

Source only environment files that you control. Keep local environment files and downloaded or generated data outside Git. Run `python -m src.extract` to fetch the pinned OpenFootball dataset. See [the source contract and verified coverage](api_reference.md) for options and data freshness. The root `fetch_teams.py` file is the historical ESPN prototype.

Run `python -m src.transform` to build the CSV bundle and manifest from the saved captures. See [the transformation and data-quality guide](data_quality.md) for output grains and rules.

See [local PostgreSQL setup](postgresql.md) to create the warehouse with Docker Compose or a native PostgreSQL server.

See [the ETL runbook](pipeline.md) to load a verified CSV bundle, run the pipeline offline or update selected seasons.
