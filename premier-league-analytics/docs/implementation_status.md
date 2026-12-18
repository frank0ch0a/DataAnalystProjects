# Premier League Analytics implementation status

Updated 2026-12-18 (America/Montevideo). Stages 0–10 are `COMPLETED`. The GitHub Pages deployment and public browser checks passed. Stage 11 is `AWAITING_VALIDATION` with the Power BI project committed and statically checked. The Windows review is pending.

## Stage 0 audit

### Repository and environment

- The Git root is the parent `DataAnalystProjects` directory. This project is a subdirectory, and the tracked parent README contains only a heading. GitHub Actions workflows will need to live at the actual Git root. Stage 10 must confirm the target repository and write access before placing workflows there.
- The active branch is `feature/initial-espn-script`. The last verified commit is `91486c4c473d8fd62d9bf7b7519f92673e65b120` (`Add initial ESPN teams fetch script`). The prior commit is `d24b25dce1723ff560476888e7c505b8ad9132b8`. There were no staged changes at audit start.
- The project tracks `.gitkeep` and `fetch_teams.py`. Existing owner work includes unstaged edits to `fetch_teams.py` and untracked `AGENTS.md`, `requirements.txt`, the local capture and macOS metadata. The virtual environment ignores its own internal files. The raw capture is untracked and has no ignore rule. The full 26-section project guide was read from disk. No additional applicable guide, prior status file or technical decision log was found.
- macOS ARM64. Homebrew and `path/to/venv` both report Python 3.15.2. Python 3.12 was not found on PATH. The venv has Requests 2.34.2, matching the untracked requirements file. Pandas, Psycopg, pytest and Ruff are absent from that venv. Node.js 24.11.0 is available.
- Docker CLI 29.10.0 and Compose 5.7.1 are available. The `desktop-linux` socket returned permission denied in this session, so Docker server readiness is unverified. Neither `psql` nor `pg_isready` resolved on PATH. PostgreSQL runtime verification is deferred to Stage 4, with a documented local installation as fallback.

### Reusable code and baseline checks

Reuse the script's timeout, response handling entry point, team traversal and raw-byte persistence as starting points for the extraction module. Separate HTTP calls, JSON validation and storage when implementing it. Validate before replacing the latest valid capture. A reusable client, pipeline, SQL, tests and dashboards are still to be built.

| Check | Result |
| --- | --- |
| Compile `fetch_teams.py` in memory and parse the existing capture | Passed. The capture contains 20 distinct team IDs and season metadata with year 2026. This is a team snapshot. Match coverage is unknown. |
| Mock HTTP 200 with the existing JSON in a temporary directory | Passed. The request uses a 30-second timeout and writes the exact body. |
| Mock a timeout after creating a valid snapshot | Passed. The script displays the timeout message and preserves the snapshot. |
| Mock HTTP 503 with a JSON error body | Failed. The snapshot is preserved, but success-path parsing raises `KeyError`. |
| Mock HTTP 200 with invalid JSON | Failed. The script overwrites the valid snapshot before raising `JSONDecodeError`. |
| Check installed dependency metadata | `pip check` passed. The pip cache was unavailable in the session. |
| Check working diff whitespace | `git diff --check` flagged trailing whitespace in two lines of the owner's script edits. |
| Automated suite and PostgreSQL integration | No project suite exists. Database integration is not applicable to Stage 0. |

Verification commands included `git --no-optional-locks status --short --branch`, `git log -5`, `git diff -- fetch_teams.py`, `git diff --cached --stat`, `git diff --check`, `git ls-files`, `git check-ignore -v`, `git rev-parse --show-toplevel`, `rg --files`, `uname -sm`, `command -v python3 python3.12 docker psql pg_isready node curl`, `python3 --version`, `./path/to/venv/bin/python3 -m pip show requests pytest ruff psycopg pandas`, `./path/to/venv/bin/python3 -m pip check`, `docker --version`, `docker compose version`, `docker context show`, `docker info --format '{{.ServerVersion}}'`, and `node --version`. The offline scenarios used `./path/to/venv/bin/python3 -B -` with `compile`, `json.loads`, `runpy.run_path`, `unittest.mock.patch` and a temporary directory. They left the workspace snapshot untouched.

### Data source and release gates

| ESPN candidate | Audit evidence |
| --- | --- |
| [Teams](https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/teams) | Web lookup returned JSON metadata. Local JSON independently verified the `sports → leagues → teams` hierarchy. |
| [Scoreboard](https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard) | Web lookup exposed `leagues`, `season`, `events`, competition status and home/away competitors. A scheduled event exhibited a score placeholder. |
| [Standings](https://site.api.espn.com/apis/v2/sports/soccer/eng.1/standings) | Web lookup identified JSON. The response structure and historical coverage remain unverified. |
| [Seasons](https://sports.core.api.espn.com/v2/sports/soccer/leagues/eng.1/seasons) | Inaccessible through the web lookup. Responding status, schema and coverage remain unverified. |

The audit used public web lookups and the existing local capture. Date parameters, limits, pagination and historical completeness are open. The [Disney terms for Latin America](https://disneytermsofuse.com/spanish-latin-american/) restrict extraction or database compilation absent express written authorization and limit reproduction and distribution. The audit located no affirmative permission for this ESPN pipeline. Keep the capture local and exclude ESPN downloads, derived exports and logos from automated collection and public releases unless permitted. If permission cannot be confirmed, propose [OpenFootball football.json](https://github.com/openfootball/football.json) to the owner as the free CC0-labeled alternative. Verify provenance, pin upstream revisions and check fixtures, results and completeness for the selected seasons before adopting it. This audit does not change the project source.

## Scope and acceptance gates

- Target three complete Premier League seasons plus the current season, subject to verified permitted coverage. Record seasons, gaps and last successful refresh. The initial release covers league, team, home/away, historical and head-to-head analysis using teams, fixtures and full-time results. Player analytics, protected media and paid services are outside the initial scope.
- Use a batch pipeline from raw JSON through validated CSV and a PostgreSQL star schema to shared web and Power BI exports. A completed match produces two team appearances and counts as one distinct league match. Derive league goals without summing both perspectives twice. Award 3/1/0 points for completed wins/draws/losses. Exclude unfinished fixtures from points and result KPIs, retain missing scores as unknown and label result-based standings separately from official standings with potential administrative deductions.
- For CI, rebuild against a fresh PostgreSQL service from a complete manifest of authorized per-season inputs. Prefer pinned source revisions or durable permitted snapshots, with coverage and integrity checks and a full reconstruction path. Treat Actions cache as optional. Reject incomplete builds and retain the previous successful Pages deployment. Deploy only static approved artifacts with relative paths, minimum permissions and concurrency control. Free Pages requires a public repository, an authorized maintainer must select GitHub Actions as the publishing source, and the owner must authorize initial deployment. See [GitHub Pages publishing requirements](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site).
- Microsoft documents text-based [PBIP](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview), [PBIR](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report) and [TMDL model folders](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset). Authoring and static checks are feasible on macOS. Use the latest supported [64-bit Power BI Desktop for Windows](https://learn.microsoft.com/en-us/power-bi/fundamentals/desktop-get-the-desktop) for runtime validation. Record the exact validated build and schema versions in Stage 11. Windows access is unconfirmed. Evaluate whether an owner-generated template is needed after testing schema-backed generation. Keep public web delivery independent.

Stage 0 acceptance is met for repository and dependency inspection, baseline execution, endpoint and terms review, documented scope and roadmap, and creation of this ledger. Endpoint details, data authorization, server readiness and Power BI runtime checks remain explicitly open. Decisions are recorded here pending creation of `docs/technical_decisions.md` in a later stage.

## Roadmap

| Stage | Status | Exit evidence |
| --- | --- | --- |
| 0 — Repository Audit | COMPLETED | Audit and ledger committed manually and verified. Open data and infrastructure questions remain documented. |
| 1 — Project Foundation | COMPLETED | Clean install on Python 3.15.2, four tests, Git exclusions and lint and format checks. Manual commit verified. |
| 2 — OpenFootball Data Extraction | COMPLETED | Four source files verified and saved, three complete result seasons and one partial season, cache replay and offline tests passed. Manual commit verified. |
| 3 — Data Transformation and Quality | COMPLETED | Five typed CSV schemas, reproducible bundle and manifest, quality tests and verified manual commit. |
| 4 — PostgreSQL Infrastructure | COMPLETED | PostgreSQL 16.16, tested schema, keys and CSV contract. Manual commit verified. |
| 5 — ETL Loading | COMPLETED | Psycopg load, verified repeatability, rollback, provenance and manual commit. |
| 6 — SQL Analytics | COMPLETED | Nine views, query pack, synthetic edge cases, reconciliation to four seasons and verified manual commit. |
| 7 — Business Analysis | COMPLETED | 13 requirements, 23 KPIs, 14 acceptance scenarios, verified dictionary and manual commit. |
| 8 — Dashboard Data Export | COMPLETED | Versioned JSON and six CSVs match SQL. Manual commit verified. |
| 9 — Interactive Web Dashboard | COMPLETED | Five sections and browser acceptance tests passed locally. Manual commit verified. |
| 10 — CI/CD and GitHub Pages | COMPLETED | Manual commit verified. Hosted CI, owner-approved Pages deployment and public browser validation passed. |
| 11 — Power BI Project | AWAITING_VALIDATION | PBIP, five PBIR pages, TMDL, M and DAX committed. Schema and KPI input checks passed. Desktop refresh, DAX and visual review are pending. |
| 12 — Final QA and Portfolio Documentation | NOT_STARTED | Reproduction, security, performance, cross-surface KPI and delivery checks with unresolved items recorded. |

Power BI has seven generated CSVs and a versioned report project. The web application and deployment artifact passed local and public validation.

## Stage 1 foundation

- Reused the owner's `requirements.txt` (`requests==2.34.2`) unchanged as the runtime manifest. Added `requirements-dev.txt` with pinned pytest and Ruff. Transitive dependencies are resolved by pip. The foundation tests ran on Python 3.15.2. Stage 10 later verified the full suite with the project's Python 3.12 target.
- Added `.gitignore` for local environment files, virtual environments, generated data and caches, and `.env.example` for optional path and log-level overrides. Configuration resolves relative paths from the project directory and leaves absolute paths intact. Logging configuration is explicit at the future application entry point.
- Added the `src` package, `src/config.py`, `src/logging_config.py`, `pyproject.toml`, `tests/test_foundation.py` and `docs/setup.md`. Updated this ledger. The existing prototype and its uncommitted edits were preserved. Ruff is scoped to project code and excludes that prototype while it awaits Stage 2. Technical decisions are recorded here until `docs/technical_decisions.md` is created.
- No data was refreshed. The source authorization, historical match coverage, PostgreSQL integration, Power BI deliverables and web deployment retain the audit status above. Database and source integration tests are not applicable to the foundation.

| Stage 1 verification | Result |
| --- | --- |
| `git log -5`, `git show --format= --name-status HEAD`, `git show HEAD --format= --check` | Confirmed the owner commit and verified its scope and whitespace. |
| `python3 -m venv /private/tmp/pla-stage1-6af0b4e`, then `python -m pip install -r requirements-dev.txt` | Clean installation passed using the temporary venv. The first attempt failed on sandbox DNS; the authorized network retry succeeded. |
| `python -m pip check` | Passed in the temporary venv. |
| `python -B -m pytest -p no:cacheprovider` | Four tests passed for default paths, environment overrides, invalid log levels and logging setup. |
| `python -m ruff check --no-cache .`, `python -m ruff format --no-cache --check .` | Passed after fixing new-code import classification and formatting. |
| `git check-ignore -v` and a separate `git check-ignore -- .env.example` | Verified ignored local secrets, raw/processed data, venv and metadata. The example file is eligible for staging. |

## Stage 2 OpenFootball extraction

- Added `src/extract/__init__.py`, `src/extract/__main__.py`, `src/extract/openfootball.py`, `tests/test_openfootball.py` and `docs/api_reference.md`. Updated `requirements.txt`, `docs/setup.md` and this ledger. Pinned urllib3 as a direct dependency because the client uses its retry policy. The owner's legacy script is outside this delivery.
- The OpenFootball contract, license, source URL, provenance and coverage are documented in [the source reference](api_reference.md). The pinned revision is `254520874b77d916d77ce64888e7889963b4efc6`. From 2023/24 through 2025/26, all 380 fixtures per season have scores. For 2026/27, 50 of 380 have scores, with the latest scored fixture on 2026-09-20. A hundred unscored entries are dated before the retrieval day. Label that season as partial and retain nulls. Names are the only source-team identifiers verified, so identity mapping and match keys remain Stage 3 work. ESPN data and protected media remain outside public exports.
- The client uses immutable revision URLs and caches by revision and season. Validation precedes atomic replacement. A GitHub network attempt failed under sandbox DNS, then the authorized retry succeeded. The raw captures are ignored by Git. Stage 3 can use them offline, and a clean checkout can reproduce them from the pinned source.

| Stage 2 verification | Result |
| --- | --- |
| Query the GitHub API for the public revision and GET the four pinned raw URLs | Four HTTP 200 responses. Audited fixture counts, distinct pairings, rosters and score formats. |
| `PLA_RAW_DIR=data/raw python -B -m src.extract` | Passed live on Python 3.15.2. Wrote four snapshots. |
| Repeat `PLA_RAW_DIR=data/raw python -B -m src.extract` in the network-restricted environment | Passed for all four seasons through the local cache. |
| Compute SHA-256 of local captures and compare to live probe | Four exact matches. |
| `python -B -m src.extract --help` | Passed. |
| `python -B -m pytest -p no:cacheprovider` | 22 passed, including 18 new offline extraction cases. |
| `python -m ruff check --no-cache .`, `python -m ruff format --no-cache --check .`, `python -m pip check` | Passed in the temporary development venv. |
| Database, Power BI and web integration | Not applicable to extraction. Existing deployment and validation states are unchanged. |

## Stage 3 transformation and quality

- Created `src/transform/__init__.py`, `src/transform/__main__.py`, `src/transform/openfootball.py`, `tests/test_transform.py` and `docs/data_quality.md`. Modified `src/extract/openfootball.py` to share source envelope, snapshot-path and score parsing, and updated `docs/setup.md` and this ledger. The owner's changes to the ESPN prototype are outside the Stage 3 commit.
- Kept this transformation on the standard library. The typed records, validation and CSV output fit the current data volume without another runtime dependency. Used deterministic UUIDs for club names and season/home/away pairings. The calendar uses continuous ISO dates. The fixture table retains the entire schedule and null scores, and the team-match table includes only scored fixtures, with two mirrored rows apiece. See [data quality](data_quality.md) for technical decisions, source limitations and grain. The source does not support distinguishing unscored statuses. Richer date types and constraints will be implemented in PostgreSQL.
- Audited bundle from OpenFootball revision `254520874b77d916d77ce64888e7889963b4efc6`: `df7cc10f6582d8546592d473bd169cec8f3deac27407d394ee44f4d6f0a713bb` for the local captures. Counts were 27 clubs, 4 seasons, 1,389 dates, 1,520 fixtures and 2,380 team-match rows. No invalid or duplicate fixtures in the inputs. Results coverage remains three complete seasons and a partial 2026/27 with 50 scores and 330 missing scores. Raw and processed data remain ignored. Power BI exports and Desktop validation, PostgreSQL integration and web deployment are pending later stages.

| Stage 3 verification | Result |
| --- | --- |
| `git log -3`, `git show --format= --name-status HEAD`, `git show --format= --check HEAD` | Confirmed the manual Stage 2 commit contains the eight expected files and has no whitespace errors. |
| `python -B -m src.transform` (twice, using local `data/raw`) | Both offline runs passed and produced the same five CSVs and manifest in the same bundle. |
| Independent CSV verification with Python `csv`, `hashlib` and `collections` | Verified all file hashes, row counts, unique fixture keys, dimension references, two mirrored team rows per scored fixture and points/null invariants. |
| `python -B -m pytest -p no:cacheprovider` | 33 tests passed, including 11 Stage 3 cases. |
| `python -m ruff check --no-cache .`, `python -m ruff format --no-cache --check .`, `python -m pip check` | Passed on Python 3.15.2. |

## Stage 4 PostgreSQL infrastructure

- Created `docker-compose.yml`, `sql/schema.sql`, `sql/indexes.sql`, `sql/validation.sql`, `tests/integration/schema_smoke.sql` and `docs/postgresql.md`. Updated `.env.example`, `.gitignore`, `docs/setup.md` and this ledger. The owner's unstaged ESPN prototype changes remain outside this stage.
- Used the official PostgreSQL 16.16 Bookworm image. Compose binds to loopback, accepts local environment configuration, and uses a named persistent volume. The default database is `premier_league_analytics`, host port `55432`. The test instance used a separate Compose project and port `55439` with temporary local configuration. Docker socket access needed approval. The test service was stopped after verification and its volume retained.
- The `analytics` schema contains the three dimensions, one fixture row per match and one fact row per scored team appearance. Native UUID, date and time types match the CSV contract. Keys and row checks enforce participation, known scores and points. A fixture context foreign key cascades reschedule dates. A separate validation query audits cross-row invariants for the future loader transaction. Decisions and local setup are in [PostgreSQL setup](postgresql.md).
- Data coverage stays at four seasons with 1,520 fixtures, 1,190 scored and 330 unscored. The CSV test was rolled back. DBeaver, native PostgreSQL, Power BI Desktop and backup restore steps are documented and were not exercised. Python authentication and loading, Power BI deliverables and web deployment are still pending. Production data loading belongs to Stage 5.

| Stage 4 verification | Result |
| --- | --- |
| `git log -4`, `git show --format= --name-status HEAD`, `git show --format= --check HEAD` | Stage 3 manual commit has the eight expected files and no whitespace errors. |
| `docker info --format '{{.ServerVersion}}'`, `docker compose ... config --quiet`, `docker compose ... up -d --wait`, `docker compose ... ps` | Docker Engine 29.9.3 reachable with approval, Compose configuration valid, test container healthy. PostgreSQL reported version 16.16. A host TCP probe reached the published port. |
| `psql -X -v ON_ERROR_STOP=1` with `sql/schema.sql`, `sql/indexes.sql`, `tests/integration/schema_smoke.sql`, and `sql/validation.sql` | Applied the schema and indexes twice. Seven targeted constraint rejections, fixture-date cascade and index-presence assertion passed. Synthetic transaction rolled back. |
| `psql COPY FROM STDIN WITH (FORMAT CSV, HEADER MATCH)` for the five Stage 3 CSVs | 27 clubs, 1,389 dates, 4 seasons, 1,520 fixtures and 2,380 team rows loaded in one test transaction. Zero audit violations, then rollback verified. |
| `pg_dump --schema-only`, `docker compose ... stop`, restart with `up -d --wait` and query `to_regclass` | Dump contained five tables. The schema persisted across the restart with zero retained test rows. Final container state stopped. |
| `python -B -m pytest -p no:cacheprovider`, `python -m ruff check --no-cache .`, `python -m ruff format --no-cache --check .` | 33 Python tests passed, lint and formatting passed. |

## Stage 5 transactional ETL loading

- Created `src/pipeline.py`, `src/load/__init__.py`, `src/load/bundle.py`, `src/load/postgres.py`, `src/transform/csv_bundle.py`, `tests/test_pipeline.py`, `tests/integration/test_postgres_loader.py` and `docs/pipeline.md`. Refactored the extraction and transformation entry points to share the batch functions. Updated `requirements.txt`, `sql/schema.sql`, `tests/test_transform.py`, `docs/setup.md`, `docs/postgresql.md` and this ledger. Existing owner edits in `fetch_teams.py` remain outside the commit.
- Pinned Psycopg with its binary package at 3.3.10. Connection parameters come from the environment. The loader authenticates over TCP, verifies bundle digests, copies into temporary tables and uses ordered set-based upserts. It checks staged and warehouse integrity in one transaction and serializes pipeline writes with a transaction advisory lock. Named season provenance stores revision, bundle digest, completeness, latest score and load time. See [the ETL runbook](pipeline.md) for decisions, CLI modes and operation.
- A selected season can gain scores or receive corrected scores. A bundle that would remove a known fixture or score is rejected. The stage supports extract-only, transform-only, load-only, full and offline runs. Export-only is deferred to Stage 8. No Docker production database or owner credentials were used.
- The isolated PostgreSQL 16.16 database contains 1,520 actual fixtures, 2,380 team rows and four provenance records. The integration fixture uses a synthetic season that was rolled back. The test instance is stopped with its volume retained. Results coverage remains partial for 2026/27, with 50 scores through 2026-09-20. Power BI assets, runtime validation and web deployment remain pending.

| Stage 5 verification | Result |
| --- | --- |
| `git log -5`, `git show --format= --name-status HEAD`, `git show --format= --check HEAD` | Verified the Stage 4 commit contained the 10 proposed files with no whitespace errors. |
| `python -m pip install 'psycopg[binary]==3.3.10'`, `python -m pip check` | Package index unavailable in the sandbox. Authorized retry installed the pinned package on Python 3.15.2 and the final dependency check passed. |
| `python -B -m src.pipeline --help`, `--extract-only --season 2025`, `--transform-only --season 2025` | Passed using the existing raw capture and the start-year shorthand. |
| `python -B -m src.pipeline --offline` (twice), followed by `--load-only --bundle` on the same bundle | First load inserted 27 teams, 1,389 dates, four seasons, 1,520 fixtures and 2,380 team rows. Both repeats returned zero inserts or updates. PostgreSQL verification found four provenance rows and zero audit violations. |
| `PLA_TEST_POSTGRES=1 python -B -m pytest -p no:cacheprovider` | 38 passed, including TCP integration for incremental scores, idempotency, incomplete and stale bundle rejection and rollback after a deliberately inconsistent score. |
| `python -m ruff check --no-cache .`, `python -m ruff format --no-cache --check .`, `git diff --check` scoped to Stage 5 files | Passed. |

## Stage 6 SQL analytics

- Created `sql/views.sql`, `sql/queries.sql`, `sql/analytics_validation.sql`, `tests/integration/test_sql_analytics.py` and `docs/sql_analytics.md`. Updated `docs/postgresql.md` and this ledger. The owner's script remains outside this stage.
- Used one fixture as the league match grain and one roster/team perspective for team metrics. Rate denominators use scored appearances; zero denominators return null. Calculated rankings use points, goal difference and goals for, with shared sporting ties. Windows retain the match grain. Season deltas require consecutive complete seasons. See [SQL analytics](sql_analytics.md) for view grains, KPI definitions, decisions and expected results.
- The four loaded seasons have 1,190 scored fixtures and 330 without scores. Results for 2026/27 are partial through 2026-09-20. SQL validation returned no discrepancies. SQL references are available for later JavaScript and DAX checks. Power BI exports and Windows testing and web publication remain pending.

| Stage 6 verification | Result |
| --- | --- |
| `git log -6`, `git show --format= --name-status HEAD`, `git show --format= --check HEAD` | Confirmed the manual Stage 5 commit contains the 17 expected files and no whitespace errors. |
| `psql -X -v ON_ERROR_STOP=1` with `sql/views.sql`, `sql/queries.sql`, `sql/validation.sql` and `sql/analytics_validation.sql` | Nine views applied and reapplied. The entire query pack ran. Both validation scripts returned zero rows. |
| `EXPLAIN (ANALYZE, BUFFERS)` in the query pack | PostgreSQL 16.16 used the season/team/date index for the Arsenal 2025/26 lookup and found 38 rows. |
| `PLA_TEST_POSTGRES=1 python -B -m pytest -p no:cacheprovider` | 39 passed, including a synthetic SQL integration test for standings ties, windows shorter and longer than five games, null rates, venue splits, head-to-head and season gaps. Synthetic rows rolled back. |
| Independent Python aggregation of the four existing OpenFootball captures | Reconciled matches, W/D/L, goals and points for all 80 club-season standings rows against PostgreSQL. |
| `python -m ruff check --no-cache .`, `python -m ruff format --no-cache --check .` and scoped `git diff --check` | Passed. The isolated test container stopped with its volume retained. |

## Stage 7 Business Analysis

- Created [business requirements](business_requirements.md), the [data dictionary](data_dictionary.md), the [technical decisions log](technical_decisions.md) and the [learning log](learning_log.md). Updated this ledger. The stage covers the project case, personas, scope, 13 functional/nonfunctional requirements, seven business rules, 23 KPI definitions, per-section filter policy, 14 acceptance scenarios, the release process and traceability into SQL and planned Power BI/web features.
- Verified the data contract against the database as built. Required comparison filters leave published season rank intact. A narrower venue or date filter applies only to the relevant match metrics. Web CSV download scope is the filtered and sorted active table. These are presentation acceptance criteria for stages ahead. The warehouse still covers three complete seasons and one partial season, with 50 scored fixtures for 2026/27 through 2026-09-20.
- This stage made no code or data changes. JavaScript parity, web acceptance, Power BI measures and Desktop refresh, and initial public deployment remain pending. The matrix records the implemented SQL evidence and the future test conditions without claiming execution on other surfaces.

| Stage 7 verification | Result |
| --- | --- |
| `git log -4`, `git show --format= --name-status HEAD`, `git show --format= --check HEAD` | Stage 6 manual commit contained the seven planned files and passed the whitespace check. |
| Python document consistency check | All 13 requirement IDs, 23 KPI IDs, 14 acceptance cases, nine SQL view references and local documentation links resolved. |
| Psycopg queries against `information_schema`, `v_league_kpis`, `v_league_standings` and `v_team_season_comparison` | All six tables and 45 columns matched documented data types and nullability. Verified AC-01, AC-02, AC-03 and the partial-season condition in AC-07 against the loaded snapshot. |
| `PLA_TEST_POSTGRES=1 python -B -m pytest -p no:cacheprovider` | 39 passed, including the existing analytical and rollback tests. The test container was stopped and its volume retained. |
| Scoped `git diff --check` and documentation whitespace check | Passed. |

## Stage 8 dashboard data export

- Created `src/export/__init__.py`, `src/export/dashboard_exporter.py`, `tests/test_dashboard_exporter.py`, `tests/integration/test_dashboard_exports.py` and `docs/dashboard_exports.md`. Updated `src/pipeline.py`, `.env.example`, `.gitignore`, `docs/pipeline.md`, `docs/data_dictionary.md`, `docs/technical_decisions.md`, `docs/learning_log.md` and this ledger. Existing owner script edits are outside the stage.
- The new `--export-only` mode reads a repeatable, read-only PostgreSQL snapshot and validates the warehouse first. The full ETL exports all committed seasons after loading. Each consumer uses an active manifest with immutable payload paths, content digests, coverage and separate score/load freshness. Web JSON packages fixtures and standings by season, with no application or deployment changes. Power BI CSV has dimensions, fixture and team facts and season provenance. See [the export contract](dashboard_exports.md) for types, filters and paths.
- The default local export covered four seasons using release `38175d3472479d3e3ed89c39ca6c09c0027d08be2f36c38bd63475ee42cd0131`. It contains 466,965 bytes of season JSON and 676,277 bytes of Power BI CSV data, excluding their manifests. In 2026/27, the reference remains partial, with 50 of 380 fixtures scored through 2026-09-20. Generated data is ignored by Git. Only the active web release is intended for an approved site artifact.

| Stage 8 verification | Result |
| --- | --- |
| `git log -4`, `git show --format= --name-status HEAD`, `git show --format= --check HEAD` | Verified the Stage 7 manual commit with the five expected files and no whitespace errors. |
| `python -B -m src.pipeline --export-only` and `python -B -m src.pipeline --offline` | Both generated the same shared release. An unchanged ETL load reported zero fact and dimension changes. |
| `--export-only --season 2025` with temporary `PLA_WEB_DATA_DIR` and `PLA_POWERBI_DATA_DIR` | Both manifests contained only 2025/26 and the default four-season release was preserved. |
| Python digest and KPI verification against PostgreSQL | Verified all payload checksums, 1,520 fixture rows and 2,380 team appearances. Each season matched SQL for played matches and goals. A filtered Arsenal home case through 2025-12-31 matched at 10 scored matches and 28 points, with SQL, JSON and CSV agreeing. |
| `PLA_TEST_POSTGRES=1 python -B -m pytest -p no:cacheprovider` | 42 passed, including the synthetic export parity scenario. The isolated container stopped after testing and its volume remained available. |
| `python -m ruff check --no-cache .`, `python -m ruff format --no-cache --check .`, scoped `git diff --check` | Passed. |

## Stage 9 interactive web dashboard

- Created `dashboards/web/index.html`, `dashboards/web/assets/css/dashboard.css` and six ES modules under `dashboards/web/assets/js/` (`app.mjs`, `charts.mjs`, `components.mjs`, `data.mjs`, `metrics.mjs` and `views.mjs`). Added Node metric tests and Playwright browser tests under `tests/web/`. Created [the web dashboard guide](web_dashboard.md) and updated the learning log, technical decisions and this ledger. The owner's existing script edits remain outside the stage.
- Built League Overview, Team Performance, Home vs Away, Historical Analysis and Head-to-Head. Used the versioned manifest, on-demand season requests and Apache ECharts 6.0.0 with an integrity-pinned CDN URL. The static tables remain usable if the chart dependency fails. The application has sortable tables, scoped CSV downloads, keyboard navigation, source and coverage metadata, and light and dark layouts. Ranking and window logic follow the Stage 7 business rules.
- The local application uses the four-season Stage 8 release. The active 2026/27 snapshot still contains 50 results through 2026-09-20. Public deployment, GitHub Pages verification and Power BI Desktop validation remain pending.

| Stage 9 verification | Result |
| --- | --- |
| `git log -4`, `git show --format= --name-status HEAD`, `git show --format= --check HEAD` | Stage 8 manual commit had the 13 expected files and no whitespace errors. |
| `node --test tests/web/metrics.test.mjs`, `node --check dashboards/web/assets/js/*.mjs` (per module) | Five metric tests passed, with valid syntax for all six modules. |
| `python3 -m http.server 8769 --bind 127.0.0.1 --directory dashboards/web`, then `node --test tests/web/dashboard.browser.test.mjs` with local preview URL, Playwright 1.58.2 and Chrome | Two browser scenarios passed. Checked five sections, the 2025/26 league total, Arsenal home filter parity at 10 matches and 28 points, scope of CSV downloads, numeric sort, team search, head-to-head orientation, recovery from 503, chart fallback, keyboard focus and 390px mobile width. |
| Manual review of browser screenshots | Reviewed desktop standings and chart and the dark-theme mobile venue view. |
| `python -B -m pytest -p no:cacheprovider` | 39 passed and three database-dependent tests skipped. This stage used the already verified static data export. |

## Stage 10 CI and GitHub Pages

- Created the Git-root workflows `../.github/workflows/ci.yml` and `../.github/workflows/data-pipeline.yml` with approved workspace-boundary access. Added `src/export/pages.py`, `scripts/ci_smoke_data.py`, `tests/test_pages.py`, `tests/web/pages.browser.test.mjs` and [the deployment runbook](deployment.md). Updated the web guide, learning log, technical decisions and this ledger. Existing owner changes are outside the stage.
- CI runs without OpenFootball for its tests and uses ephemeral PostgreSQL plus a browser smoke check. The deployment workflow starts with the audited historical revision, replays any previous public active-season revision and verifies the candidate before packaging. The artifact allowlist contains exactly the static application, active manifest and referenced season files. GitHub workflow actions use full commit pins. Publication requires an explicitly enabled public default branch, a prepared GitHub Pages environment, and an initial manual approval. See [deployment decisions](deployment.md).
- Local baseline coverage is three complete historical seasons and partial 2026/27 with 50 scored fixtures through 2026-09-20. The isolated PostgreSQL service was stopped after tests. Hosted verification is documented below.

| Stage 10 verification | Result |
| --- | --- |
| `git log -4`, `git show --format= --name-status HEAD`, `git show --format= --check HEAD` | Stage 9 commit matched the 14 expected files and passed the whitespace check. |
| Official public Git tag lookup and `actionlint 1.7.12` on both root workflows | Resolved all six action pins and passed workflow linting. The actionlint archive checksum matched the release checksum. |
| PostgreSQL 16.16 cold start, SQL initialization, `python -m pip install -r requirements-dev.txt` and `PLA_TEST_POSTGRES=1 python -B -m pytest -p no:cacheprovider` | Schema smoke test and 46 tests passed on a clean Python 3.12.13 environment. |
| `python -m src.export.pages --output ...` from an empty warehouse and empty data directories | Downloaded and loaded all four seasons, then verified 13 allowlisted files. Replay reproduced the prior release. An incompatible previous-coverage value failed before a new artifact was created and left the prior one intact. |
| `python -m scripts.ci_smoke_data --work-dir ...` and `node --test tests/web/pages.browser.test.mjs` | Chromium passed against a synthetic artifact served below a project subpath, including the league KPI and club filter. |
| `pip check`, Ruff, Node metrics, scoped whitespace and workflow checks | Passed. Public deployment permissions were not exercised. |

## Stage 11 Power BI Project

- The owner authorized Stage 11 before public validation and asked to resume the public checks afterward.
- Generated the real PBIP shell using Microsoft's report authoring CLI 0.5.0. Added 87 visual containers across five PBIR pages, a custom theme, TMDL compatibility level 1604, 9 tables, 10 relationships, 46 DAX measures and 16 Power Query expressions and partitions. PBIR uses report schema 3.3.0, page schema 2.1.0, and visual container schema 2.9.0.
- Added `team_season_standings.csv` to the ETL export so the web and PBIP use the same SQL ranking. Documented the portable CSV and PostgreSQL modes and the filter behavior. [Power BI runbook](../dashboards/powerbi/README.md) · [DAX check queries](../dashboards/powerbi/validation.dax)
- Static validation passed with zero report errors or warnings. Microsoft Analysis Services 19.114.12 deserialized the full TMDL model. Microsoft's Power Query parser parsed all 16 expressions. Compared visual bindings to the model and checked the seven exported CSV headers and digests.
- Python 3.12 ran 46 tests including PostgreSQL integration. Ruff, five Node metrics tests and two Chrome browser scenarios passed. The local Pages build contained the 13 allowlisted files and the web tests ran at a project subpath. The captured export was `ab31ec98a253826623f62aeb0a5cea04ec7528d3869bb592c0a0d1e979000938`.
- Verified four seasons and all standings against web JSON and SQL. SQL checks include 2025/26 league totals of 380 matches and 1,045 goals, 28 points for Arsenal FC in 10 home matches through December 2025, and 7 Arsenal FC–Chelsea FC meetings with a 4–3–0 result record and 14–6 goals.
- Power BI Desktop on Windows must still open and refresh the model, evaluate the DAX cases under both connection modes and verify visual behavior. The recommended first refresh uses CSV. Keep the exact Desktop build and evidence in this ledger when checks are performed.

## Public validation handoff

- Verified the owner's local Stage 10 commit `fa966b8f0d20fbd53c587608a4407583260d0541` and Stage 11 commit `e6d030d204893aaa1071d5de17fe371ebf0c4279`. The owner integrated the changes into `main` at `1a7dec38eb6fa35ca68b8aec88c7167555aa108b`, enabled GitHub Actions as the Pages source and dispatched the first publication. [Hosted CI](https://github.com/frank0ch0a/DataAnalystProjects/actions/runs/50380200347) · [Deployment run](https://github.com/frank0ch0a/DataAnalystProjects/actions/runs/50381520244)
- Public HTML and manifest returned HTTP 200. All four season payloads matched their manifest SHA-256 digests. Release `e24f8bddf43476cdc3339bc7986540ae5083686b313f65256f82b090952d97a2` retains 380 scores for each historical season and 50 of 380 for 2026/27, through 2026-09-20. [Public dashboard](https://frank0ch0a.github.io/DataAnalystProjects/)
- Two browser scenarios passed in a signed-out Chromium context against the public site. They exercised all five sections, filters, sorting, CSV, mobile layout and keyboard navigation. The tests used simulated failures to confirm the empty, data-error, retry and chart-library fallback behavior.
- Stage 11 awaits Windows validation. Stage 12 has not begun.
