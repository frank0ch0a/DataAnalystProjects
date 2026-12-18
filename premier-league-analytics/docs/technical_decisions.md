# Technical decisions

| Decision | Rationale and consequence | Evidence |
| --- | --- | --- |
| TD-01 Use OpenFootball as the project source. | The owner approved the CC0-labeled dataset after reviewing the ESPN access and redistribution restrictions. Pin a Git revision and report match coverage by season. | [Source contract](api_reference.md) |
| TD-02 Preserve original bytes and validate processed bundles. | Source snapshots can be replayed offline. A manifest ties the selected input and output bytes to the reviewable CSV package. | [Data quality](data_quality.md) |
| TD-03 Use separate fixture and team-appearance grains. | Fixture facts represent schedules and league-wide totals. Team facts simplify team, venue and opponent analysis with two appearances per scored match. | [Data dictionary](data_dictionary.md) |
| TD-04 Use batched PostgreSQL upserts in one transaction. | Digest checks, staged coverage and post-write validation protect repeatable loads. A change that removes a known fixture or score requires review before modifying stored coverage. | [ETL runbook](pipeline.md) |
| TD-05 Keep SQL as the analytics reference. | Ordinary views recompute from committed facts. Consumers receive enough filtered input to reproduce the definitions. Record SQL, web and DAX verification separately. | [SQL analytics](sql_analytics.md) |
| TD-06 Separate source coverage from load freshness. | A job can refresh the pipeline without obtaining later results. Keep latest scored match date, completeness, source revision and successful load time visible as distinct metadata. | [Business rules](business_requirements.md#business-rules) |
| TD-07 Keep the web site independent of Power BI. | A browser can use static exports without credentials or a persistent database. Power BI will consume the same governed data and requires separate Desktop verification. | [Release scope](business_requirements.md#release-scope) |
| TD-08 Export both consumers from a consistent warehouse snapshot. | Immutable payloads share a version derived from their content and provenance. A small web manifest allows season-specific loading, while typed Power BI CSVs preserve the warehouse grains. | [Export contract](dashboard_exports.md) |
| TD-09 Serve the dashboard as static ES modules with ECharts. | Relative asset paths support project subpaths. The site loads season files on demand and provides working tables and downloads when the pinned chart script is unavailable. | [Web dashboard](web_dashboard.md) |
