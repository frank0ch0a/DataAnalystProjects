import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const url = process.env.PLA_WEB_URL;
const browserModule = process.env.PLA_PLAYWRIGHT_MODULE || "playwright";

async function useBrowser(run) {
  const { chromium } = await import(browserModule);
  const browser = await chromium.launch({ executablePath: process.env.PLA_CHROMIUM_PATH });
  try {
    await run(browser);
  } finally {
    await browser.close();
  }
}

async function openDashboard(browser, viewport = { width: 1440, height: 1000 }) {
  const page = await browser.newPage({ viewport, acceptDownloads: true, reducedMotion: "reduce" });
  if (process.env.PLA_ECHARTS_LOCAL) {
    const script = await readFile(process.env.PLA_ECHARTS_LOCAL);
    await page.route("https://cdn.jsdelivr.net/npm/echarts@6.0.0/dist/echarts.min.js", (route) =>
      route.fulfill({ body: script, contentType: "application/javascript", headers: { "access-control-allow-origin": "*" } }),
    );
  }
  return page;
}

async function waitMetric(page, key, expected) {
  await page.waitForFunction(
    ([metric, value]) => document.querySelector(`[data-metric="${metric}"]`)?.textContent === value,
    [key, expected],
  );
}

test("five dashboards, filters, sortable CSV, chart rendering, mobile and keyboard", { skip: !url }, async () => {
  await useBrowser(async (browser) => {
    const page = await openDashboard(browser);
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const fetched = [];
    page.on("request", (request) => {
      if (request.url().includes("/seasons/")) fetched.push(request.url());
    });
    await page.goto(url);
    const filters = page.getByRole("region", { name: "Dashboard filters" });
    await waitMetric(page, "matches", "50");
    await page.locator(".chart canvas").first().waitFor();
    assert.equal(fetched.length, 1, "initial view should fetch one season");
    assert.match(await page.locator("#coverage-detail").textContent(), /50 of 380 scored/);
    await filters.getByLabel("Season", { exact: true }).selectOption("2025-26");
    await waitMetric(page, "goals", "1,045");
    await waitMetric(page, "goals-per-match", "2.75");
    if (process.env.PLA_SCREENSHOT_DIR) await page.screenshot({ path: `${process.env.PLA_SCREENSHOT_DIR}/league.png` });

    const standings = page.locator('[data-table="standings"]');
    await standings.getByRole("button", { name: "Pts", exact: true }).click();
    const points = await standings.locator("tbody tr td:last-child").evaluateAll(
      (cells) => cells.map((cell) => Number(cell.textContent)),
    );
    assert.deepEqual(points, [...points].sort((a, b) => a - b));
    await standings.getByRole("searchbox", { name: "Search teams" }).fill("arsenal");
    assert.equal(await standings.locator("tbody tr").count(), 1);
    assert.equal(await standings.locator("tbody td").first().textContent(), "1");
    await standings.getByRole("button", { name: "Pts", exact: true }).click();
    assert.equal(await standings.getByRole("columnheader", { name: "Pts" }).getAttribute("aria-sort"), "descending");
    const filePromise = page.waitForEvent("download");
    await standings.getByRole("button", { name: "Download Calculated standings CSV" }).click();
    const file = await filePromise;
    const downloaded = await readFile(await file.path(), "utf8");
    assert.match(downloaded, /Arsenal FC/);
    assert.doesNotMatch(downloaded, /Manchester City/);

    await page.getByRole("link", { name: "Team Performance" }).click();
    await filters.getByLabel("Club", { exact: true }).selectOption({ label: "Arsenal FC" });
    await filters.getByLabel("Venue", { exact: true }).selectOption("home");
    await filters.getByLabel("To date").fill("2025-12-31");
    await waitMetric(page, "team-points", "28");
    assert.equal(await page.locator('[data-table="team-matches"] tbody tr').count(), 10);
    await filters.getByLabel("From date").fill("2025-12-31");
    await waitMetric(page, "team-points", "0");
    assert.match(await page.locator('[data-table="team-matches"]').textContent(), /No scored matches/);
    await page.getByRole("button", { name: "Reset filters" }).click();
    await page.waitForFunction(() => document.querySelector("#filter-from")?.value === "");

    await page.getByRole("link", { name: "Home vs Away" }).click();
    await page.locator('[data-table="venue-splits"] tbody tr').first().waitFor();
    assert.equal(await page.locator('[data-table="venue-splits"] tbody tr').count(), 2);
    await page.getByRole("link", { name: "Historical Analysis" }).click();
    await filters.getByLabel("Through season", { exact: true }).waitFor();
    await filters.getByLabel("Club", { exact: true }).selectOption({ label: "Arsenal FC" });
    await page.locator('[data-table="season-comparison"] tbody tr').first().waitFor();
    assert.equal(await page.locator('[data-table="season-comparison"] tbody tr').count(), 4);
    assert.match(await page.locator('[data-table="season-comparison"]').textContent(), /Partial/);

    await page.getByRole("link", { name: "Head-to-Head" }).click();
    await filters.getByLabel("Season", { exact: true }).selectOption("2025-26");
    await filters.getByLabel("Club", { exact: true }).selectOption({ label: "Arsenal FC" });
    await filters.getByLabel("Opponent").selectOption({ label: "Chelsea FC" });
    await waitMetric(page, "meeting-count", "2");
    const club = await filters.getByLabel("Club", { exact: true }).inputValue();
    assert.equal(await page.locator('#filter-opponent option').evaluateAll(
      (options, selected) => options.some((option) => option.value === selected), club,
    ), false);
    const firstWins = await page.locator('[data-metric="meeting-wins"]').textContent();
    const secondWins = await page.locator('[data-metric="opponent-wins"]').textContent();
    await filters.getByLabel("Club", { exact: true }).selectOption({ label: "Chelsea FC" });
    await filters.getByLabel("Opponent").selectOption({ label: "Arsenal FC" });
    await waitMetric(page, "meeting-count", "2");
    await waitMetric(page, "meeting-wins", secondWins);
    await waitMetric(page, "opponent-wins", firstWins);
    await page.getByRole("button", { name: "Dark mode" }).click();
    assert.equal(await page.locator("html").getAttribute("data-theme"), "dark");
    await page.setViewportSize({ width: 390, height: 844 });
    const sizes = await page.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    assert.ok(sizes[0] <= sizes[1], `mobile page overflows: ${sizes}`);
    await page.getByRole("link", { name: "Home vs Away" }).focus();
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => document.activeElement?.id === "page-title");
    assert.equal(await page.locator("h1").textContent(), "Home vs Away");
    if (process.env.PLA_SCREENSHOT_DIR) await page.screenshot({ path: `${process.env.PLA_SCREENSHOT_DIR}/venue-mobile.png` });
    assert.deepEqual(errors, []);
  });
});

test("data error, retry, and chart-library failure leave usable tables", { skip: !url }, async () => {
  await useBrowser(async (browser) => {
    const page = await openDashboard(browser);
    await page.route("https://cdn.jsdelivr.net/**", (route) => route.abort());
    await page.route("**/data/manifest.json", (route) => route.fulfill({ status: 503 }), { times: 1 });
    await page.goto(url);
    await page.getByText("Dashboard data is unavailable.", { exact: false }).waitFor();
    await page.getByRole("button", { name: "Retry", exact: true }).click();
    await waitMetric(page, "matches", "50");
    await page.getByText("Charts are unavailable.", { exact: false }).first().waitFor();
    assert.equal(await page.locator('[data-table="standings"] tbody tr').count(), 20);
  });
});
