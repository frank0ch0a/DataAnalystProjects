# Premier League Analytics

Premier League Analytics turns English Premier League fixtures and full-time results into a PostgreSQL warehouse and two interactive reports. It covers 2023/24, 2024/25, 2025/26 and the available portion of 2026/27. The audited 2026/27 snapshot contains 50 scored fixtures through September 20, 2026, out of 380 scheduled fixtures.

The reports answer five questions. How did the league finish? How did a club's form change? How did home and away performance differ? How did seasons compare? How did two clubs perform against each other?

[Open the live dashboard](https://frank0ch0a.github.io/DataAnalystProjects/)

```mermaid
flowchart LR
    OpenFootball --> Python[Python ingestion and validation]
    Python --> PostgreSQL[PostgreSQL star schema and SQL views]
    PostgreSQL --> JSON[Versioned JSON]
    PostgreSQL --> CSV[Versioned CSV]
    JSON --> Web[Static web dashboard]
    CSV --> PBI[Power BI project]
```

## Run locally

1. Create a Python 3.12 environment and install the dependencies. [Python setup](docs/setup.md)
2. Start PostgreSQL 16 and apply the schema, indexes and analytics views. [PostgreSQL setup](docs/postgresql.md) · [ETL runbook](docs/pipeline.md)
3. Run `python -m src.pipeline` to load OpenFootball and generate both exports. Use `python -m src.pipeline --export-only` after a warehouse load to rebuild the reports' data.
4. Run `python -m http.server 8000 --directory dashboards/web` and open `http://localhost:8000/`. For Power BI, open the PBIP on Windows and configure the exported data directory. [Web guide](docs/web_dashboard.md) · [Power BI guide](dashboards/powerbi/README.md)

## Review the project

- [Architecture](docs/architecture.md), [warehouse dictionary](docs/data_dictionary.md) and [SQL analytics](docs/sql_analytics.md).
- [Business requirements, KPI definitions and acceptance cases](docs/business_requirements.md).
- [Source and license](docs/api_reference.md). The reports use OpenFootball's CC0 release and calculated sporting standings. Unscored fixtures contribute to coverage.
- [Deployment runbook](docs/deployment.md) and [implementation status](docs/implementation_status.md). The web dashboard passed public verification. The Power BI refresh and visual review in Windows are pending.

Built by Francisco Ochoa.
