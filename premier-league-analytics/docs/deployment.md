# CI and GitHub Pages deployment

The Git root is the parent `DataAnalystProjects` directory. GitHub discovers the two workflows in that root's `.github/workflows/`. Project commands run inside `premier-league-analytics/`. The owner controls all commits, pushes and repository settings.

| Workflow | Trigger and result |
| --- | --- |
| Premier League Analytics CI | Pushes and pull requests that touch the project or its workflows, plus manual dispatch. Checks Python 3.12, JavaScript, SQL integration and a Chromium smoke test on a synthetic export. |
| Premier League Analytics data and Pages | Manual dispatch and a daily schedule at 06:17 UTC when the public repository is enabled for publication. Rebuilds a disposable PostgreSQL warehouse, validates results and prepares a Pages artifact. |

CI uses an isolated PostgreSQL service. Its temporary runner password is generated from run identifiers and has no use outside that job. The browser opens a synthetic artifact at a nested URL to verify the relative paths used by GitHub Project Pages. The deployment workflow reads public OpenFootball data and requires no personal access token, billing secrets or persistent database.

## Local artifact rehearsal

Initialize PostgreSQL using [the local guide](postgresql.md) and apply `sql/views.sql`. In a dedicated test database, rebuild from the audited revision and write to a new artifact directory.

```sh
python -m src.export.pages --output /tmp/pla-pages-preview
python -m http.server 8000 --bind 127.0.0.1 --directory /tmp/pla-pages-preview
```

The packager verifies the four-season scope, historical coverage, manifest paths and payload digests. It includes only the dashboard HTML, CSS, JavaScript, active web manifest and referenced season files. Other exports and working files are outside the artifact.

## First publication

1. Review the repository's visibility and any existing Pages site. The deployment job permits the public default branch. If Pages already serves a different site, review a separate repository or a combined site before proceeding.
2. Manually commit and push the workflows and place them on the default branch through your normal review process.
3. After authorizing publication, select **Settings → Pages → Build and deployment → Source → GitHub Actions**. Keep the `github-pages` environment restricted to the default branch. Add the repository Actions variable `PLA_PAGES_ENABLED` with value `true`. Only set it when publication is approved. [GitHub Pages configuration](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
4. In **Actions → Premier League Analytics data and Pages**, select **Run workflow** on the default branch. The default dispatch is a dry run. For the approved first publication, set both `publish` and `bootstrap` to true. Leave the revision empty for the audited baseline, or enter a reviewed full OpenFootball commit SHA for the active season. Bootstrap requires an empty Pages site.
5. Use the deployment job's reported URL after its verification step passes. Open it in a signed-out browser and check the five sections, default partial-season label, season and club filters, table search and sorting, CSV, and empty and error states. Record the real URL and verification result in the implementation ledger.

The build uses read-only GitHub permissions. The deploy job receives only the Pages and identity permissions needed by the official artifact workflow. Deployment runs after a successful build and is serialized across schedule and manual runs. [GitHub Pages custom workflows](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)

## Refresh, recover and advance the season scope

- Each refresh rebuilds the three historical seasons from the audited Git revision, then reconstructs the last published active-season revision from the public site manifest. Only the active season is updated from the new candidate. The scheduled build resolves the current upstream Git commit and uses its immutable SHA. A manual publication with a blank revision keeps the prior active-season revision when one has been published.
- The previous public manifest is a revision pointer, and OpenFootball is the durable source. There is no runner cache dependency for history. The loader rejects a candidate that loses a known fixture or score. The workflow skips deployment after any failed extraction, reconstruction, validation or packaging step. During initial bootstrap, a reachable existing site or manifest prevents replacement.
- If an upstream revision is unavailable, confirm its availability and coverage before selecting a new candidate. A retry needs neither a push from Actions nor an automatic commit. The published site's last successful load time and latest scored date remain distinct.
- Review the season baseline at rollover. Update the approved season set, pins and acceptance values together. A scheduled workflow can be delayed or disabled after 60 days of public-repository inactivity. Standard GitHub-hosted runners are free for public repositories. This project uses the standard runner and short Pages artifact retention. [GitHub Actions schedule](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) · [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)

The first public run and URL verification require the owner's GitHub approval and are tracked separately from local workflow and artifact checks.
