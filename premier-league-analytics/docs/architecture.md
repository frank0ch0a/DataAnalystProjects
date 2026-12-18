# Project architecture

OpenFootball's pinned JSON enters the raw layer. Python records the source revision and normalizes data into a typed, validated CSV bundle. A PostgreSQL transaction loads a star schema and provenance. Analytics views define the shared league, club, venue, trend and comparison results.

```mermaid
flowchart LR
    Raw[Raw JSON and source metadata] --> Processed[Typed CSV bundle and quality manifest]
    Processed --> Warehouse[PostgreSQL facts and dimensions]
    Warehouse --> SQL[Analytics views]
    SQL --> Export[Read-only snapshot export]
    Export --> Web[Web JSON and static dashboard]
    Export --> BI[Power BI CSV and semantic model]
    SQL -. Optional local PostgreSQL connection .-> BI
```

The export calculates a release identifier from the files and their provenance. Each report consumes the manifest in its own data directory. The Pages packager includes only the allowlisted web application and active web data. [Export contract](dashboard_exports.md) · [Deployment](deployment.md)

## Power BI model

```mermaid
flowchart LR
    S[dim_season] --> F[fact_fixtures]
    D[dim_date] --> F
    S --> T[fact_team_matches]
    D --> T
    C[dim_teams] --> T
    O[dim_opponent] --> T
    V[dim_venue] --> T
    C --> R[team_season_standings]
    S --> R
    S --> L[etl_season_loads]
```

All links filter from a dimension to a fact. Fixture and appearance rows use different grains. The fixture table carries the two club IDs and uses them to display club names through calculated columns. The separate opponent role filters team appearances without introducing bidirectional filtering or two active paths to the same fact. A fixture chronology key orders matches by date, kickoff with missing times last, then fixture ID. Team appearances look up that key in the fixture table.

The calendar is continuous and exposes Year → Quarter → Month → Date. Power Query imports either the CSV release manifest or the PostgreSQL warehouse. The two inputs cover the same analytics when their season scopes agree. The Power BI standings and web ranks come from the same SQL view. The Power BI standings grain permits independent date and venue contexts for fixture and appearance visuals. [Power BI filters and measure reference](../dashboards/powerbi/README.md)
