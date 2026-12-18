# Premier League Analytics implementation status

Updated 2026-12-18 (America/Montevideo). Stage 0 is `READY_FOR_MANUAL_COMMIT`. The owner authorized this audit. No implementation stage has been approved or committed through this workflow.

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
| 0 — Repository Audit | READY_FOR_MANUAL_COMMIT | Audit, evidence, release gates and this ledger reviewed by the owner. |
| 1 — Project Foundation | NOT_STARTED | Runtime target, reproducible dependencies, logging, environment configuration, ignore rules and lint checks. |
| 2 — ESPN Data Extraction | NOT_STARTED | Authorized source selected, response contracts and coverage verified, error handling and safe snapshots tested offline. |
| 3 — Data Transformation and Quality | NOT_STARTED | Typed CSV schemas and tests for invalid, missing and duplicate inputs. |
| 4 — PostgreSQL Infrastructure | NOT_STARTED | PostgreSQL runs locally with tested schema, indexes, keys and constraints. |
| 5 — ETL Loading | NOT_STARTED | CLI and transactional batch load verified by consecutive idempotent runs. |
| 6 — SQL Analytics | NOT_STARTED | SQL views validated against business formulas and expected results. |
| 7 — Business Analysis | NOT_STARTED | Requirements, rules, KPI definitions, data dictionary, traceability and acceptance scenarios. |
| 8 — Dashboard Data Export | NOT_STARTED | Validated, versioned JSON and CSV contracts with coverage and refresh metadata. |
| 9 — Interactive Web Dashboard | NOT_STARTED | Five sections with tested filters, KPI, downloads, responsive and failure states. |
| 10 — CI/CD and GitHub Pages | NOT_STARTED | Rebuild from a fresh service, publish approved artifacts after authorization and verify the public URL. |
| 11 — Power BI Project | NOT_STARTED | PBIP, PBIR, TMDL, M and DAX delivered with schema and KPI evidence. Record Windows validation or documented fallback. |
| 12 — Final QA and Portfolio Documentation | NOT_STARTED | Reproduction, security, performance, cross-surface KPI and delivery checks with unresolved items recorded. |

Power BI CSV, Power Query, TMDL, PBIR, PBIP, static validation and Desktop verification are pending. Web deployment has not started, and there is no verified URL.

## Handoff

- Created `docs/implementation_status.md`. Modified existing files: none.
- The Stage 0 commit is unconfirmed. Stage only this file, from the project directory: `git add -- docs/implementation_status.md`.
- Suggested manual commit message: `docs: record repository audit and implementation roadmap`.
- After the owner confirms the commit, verify it with Git. Start Stage 1 by selecting a reproducible Python target and adding scoped ignore rules for local data, virtual environments and secrets. Obtain an owner decision on the data source before Stage 2 and owner authorization in Stage 10 before publishing.
