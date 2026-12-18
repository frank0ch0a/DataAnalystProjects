# Project concepts and review log

This log records concepts applied by the project and links to implementation evidence.

| Stage | Concepts applied | Where to study the implementation |
| --- | --- | --- |
| 0–1 | Environment isolation, direct and transitive dependencies, config from process variables and repository hygiene. | [Setup](setup.md) and [implementation history](implementation_status.md). |
| 2 | HTTP sessions, timeouts, bounded retries, immutable revisions and byte-preserving local snapshots. | [Extraction client](../src/extract/openfootball.py) and [source contract](api_reference.md). |
| 3 | Deterministic keys, nullable scores, typed rows, duplicate detection and reproducible CSV manifests. | [Transformer](../src/transform/openfootball.py) and [quality rules](data_quality.md). |
| 4–5 | Fixture versus team grain, constraints, COPY staging, transactional UPSERT and rollback. | [DDL](../sql/schema.sql), [loader](../src/load/postgres.py) and [ETL runbook](pipeline.md). |
| 6 | Grouped aggregation versus window functions, ranking ties, explicit rolling frames and comparable season deltas. | [SQL examples](../sql/queries.sql), [views](../sql/views.sql) and [analytics guide](sql_analytics.md). |
| 7 | Stakeholder requirements, denominator and filter definitions, data dictionary, traceability and evidence status. | [Business requirements](business_requirements.md) and [data dictionary](data_dictionary.md). |
| 8 | Read-only export snapshots, separate fixture/team grains across consumers, versioned manifests, and parity under identical filters. | [Exporter](../src/export/dashboard_exporter.py) and [export contract](dashboard_exports.md). |
| 9 | Static ES modules, filter-aware KPI calculations, table sorting and CSV export, chart accessibility and browser acceptance tests. | [Web dashboard guide](web_dashboard.md), [JavaScript metrics](../dashboards/web/assets/js/metrics.mjs) and [browser tests](../tests/web/dashboard.browser.test.mjs). |
| 10 | CI integration services, content-addressed deployment inputs, artifact allowlists, first-release controls and last-good release protection. | [Deployment runbook](deployment.md) and [Pages packager](../src/export/pages.py). |
| 11 | Role-playing dimensions, one-way model relationships, reusable SQL standings, typed imports, `CALCULATE` filter context and `DIVIDE` behavior. | [Power BI guide](../dashboards/powerbi/README.md), [model](../dashboards/powerbi/PremierLeagueAnalytics.SemanticModel/definition/model.tmdl) and [DAX validation cases](../dashboards/powerbi/validation.dax). |

For a portfolio walkthrough, follow one scored fixture from its source record through the two team perspectives, then explain the denominator used by a league KPI. Compare the 11-point cumulative result and eight-point recent-form result in AC-04. For Stage 11, explain why filtering Arsenal FC to home matches through December changes its points total and leaves its season rank unchanged. The DAX query records the expected 28 points and rank 1. It is ready to run when Desktop is available. [Traceability matrix](business_requirements.md#traceability)
