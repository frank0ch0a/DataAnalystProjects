import assert from "node:assert/strict";
import test from "node:test";

const url = process.env.PLA_PAGES_SMOKE_URL;

test("synthetic Pages artifact works below a repository subpath", { skip: !url }, async () => {
  const { chromium } = await import(process.env.PLA_PLAYWRIGHT_MODULE || "playwright");
  const browser = await chromium.launch({ executablePath: process.env.PLA_CHROMIUM_PATH });
  try {
    const page = await browser.newPage();
    await page.route("https://cdn.jsdelivr.net/**", (route) => route.abort());
    await page.goto(url);
    await page.waitForFunction(() =>
      document.querySelector('[data-metric="goals"]')?.textContent === "4",
    );
    assert.equal(
      await page.locator('[data-metric="matches"]').textContent(),
      "1",
    );
    assert.match(await page.locator("#coverage-detail").textContent(), /1 of 2 scored/);
    await page.getByRole("link", { name: "Team Performance" }).click();
    await page.locator('[data-metric="team-points"]').waitFor();
    assert.equal(await page.locator('[data-metric="team-points"]').textContent(), "3");
    assert.equal(await page.locator('[data-table="team-matches"] tbody tr').count(), 1);
  } finally {
    await browser.close();
  }
});
