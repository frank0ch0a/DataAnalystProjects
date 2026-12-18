# Web dashboard

The dashboard is a static application under `dashboards/web`. It reads the shared [export contract](dashboard_exports.md) and can run without PostgreSQL once the data files exist. Apply the analytics views before generating a local export.

```sh
python -m src.pipeline --export-only
python -m http.server 8000 --bind 127.0.0.1 --directory dashboards/web
```

Open `http://127.0.0.1:8000/`. Use an HTTP server so the browser can load ES modules and data. No frontend build step is required. The initial view shows the latest season in the manifest and explicitly identifies partial results.

## Explore the data

| Section | Scopes and interactions |
| --- | --- |
| League Overview | Change season to update KPI cards and calculated standings. Dates affect recent results and goal distribution. Club search narrows the standings and preserves season rank. |
| Team Performance | Select club, season, dates and venue. Cards and match history use the current selection. Dates clip the cumulative chart without restarting the cumulative sum. Recent form always uses the latest five results in the selected season. |
| Home vs Away | Club, season and dates apply to both venue splits. Empty splits retain zero counts and blank rates. |
| Historical Analysis | Compare a club across available seasons or stop at an earlier season. Partial results remain visible. Point changes require consecutive complete seasons. |
| Head-to-Head | Choose two different clubs, with optional season, date and venue filters. Venue and scores use the first club's perspective. |

Sort tables with their header buttons and use the table's CSV button to download the filtered and sorted rows. CSV timestamps and dates use their canonical input format. Strings that look like spreadsheet formulas are neutralized. Reset returns to the current section defaults. Dark mode persists locally when browser storage is available.

The initial page fetches the manifest and a single season. The historical and all-seasons head-to-head views request additional files only when used. The app uses Apache ECharts 6.0.0 from a versioned CDN URL protected by Subresource Integrity. The tables, filters and downloads remain usable if the chart library cannot load. No user data, credentials or database endpoints are sent through the chart dependency.

## Verify locally

```sh
node --test tests/web/metrics.test.mjs
```

For the browser suite, install Playwright 1.58.2 outside the web artifact and provide a Chromium executable or install Playwright's Chromium. Point the suite at a local server with the audited four-season export.

```sh
npm install --prefix /tmp/pla-browser playwright@1.58.2
/tmp/pla-browser/node_modules/.bin/playwright install chromium
PLA_WEB_URL=http://127.0.0.1:8000/ \
  PLA_PLAYWRIGHT_MODULE=/tmp/pla-browser/node_modules/playwright/index.mjs \
  node --test tests/web/dashboard.browser.test.mjs
```

Set `PLA_CHROMIUM_PATH` to use an existing Chromium or Chrome installation. For a restricted browser test environment, `PLA_ECHARTS_LOCAL` can point to bytes matching the pinned CDN script and integrity hash. `PLA_SCREENSHOT_DIR` is optional for local visual review. The browser checks use the audited revision to verify fixture totals, filtered team points, chart rendering, error recovery, keyboard navigation and mobile width.

Public deployment belongs to Stage 10. The eventual artifact will contain the static app and only the active release referenced by the web manifest.
