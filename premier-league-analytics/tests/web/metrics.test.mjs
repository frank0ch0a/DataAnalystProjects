import assert from "node:assert/strict";
import test from "node:test";

import {
  appearances, history, leagueTotals, scoredFixtures, sortedRows, teamTotals, toCsv, trends,
} from "../../dashboards/web/assets/js/metrics.mjs";

function fixture(id, date, home, away, goals) {
  return {
    match_id: id, match_date: date, home_team_id: home, away_team_id: away,
    home_goals: goals?.[0] ?? null, away_goals: goals?.[1] ?? null,
    result_status: goals ? "scored" : "score_unavailable",
  };
}

test("league match grain and a zero-result range", () => {
  const fixtures = [
    fixture("one", "2025-08-01", "a", "b", [0, 0]),
    fixture("two", "2025-08-02", "b", "a", [1, 3]),
    fixture("three", "2025-08-03", "a", "c", null),
  ];
  assert.deepEqual(leagueTotals(scoredFixtures(fixtures)), { matches: 2, goals: 4, goalsPerMatch: 2 });
  assert.deepEqual(leagueTotals(scoredFixtures(fixtures, "2025-08-03")), { matches: 0, goals: 0, goalsPerMatch: null });
  assert.equal(teamTotals([]).winRate, null);
});

test("head-to-head reconciles venues and orientation", () => {
  const matches = [
    fixture("one", "2025-08-01", "a", "b", [0, 0]),
    fixture("two", "2025-08-02", "b", "a", [1, 3]),
    fixture("three", "2025-08-03", "a", "c", [3, 1]),
  ];
  assert.deepEqual(appearances(matches, "a", "b").map((row) => row.result), ["D", "W"]);
  assert.deepEqual(appearances(matches, "b", "a").map((row) => row.result), ["D", "L"]);
  assert.equal(teamTotals(appearances(matches, "a", "", "home")).points, 4);
  assert.equal(teamTotals(appearances(matches, "a", "", "away")).points, 3);
});

test("cumulative totals retain results outside the visible dates", () => {
  const results = [3, 0, 1, 3, 3, 1].map((points, index) => ({
    date: `2025-08-0${index + 1}`, points, goalsFor: 1,
  }));
  const cumulative = trends(results);
  assert.equal(cumulative.at(-1).cumulativePoints, 11);
  assert.equal(cumulative[1].cumulativePoints, 3);
  assert.equal(results.slice(-5).reduce((total, result) => total + result.points, 0), 8);
});

test("season deltas use consecutive complete seasons", () => {
  const seasons = ["2021-22", "2022-23", "2024-25", "2025-26"].map((season_id, index) => ({
    season_id, season_name: season_id, results_complete: index < 3,
  }));
  const source = new Map(seasons.map(({ season_id }, index) => [season_id, {
    standings: [{ team_id: "a", points: [12, 18, 60, 10][index] }],
  }]));
  assert.deepEqual(history(seasons, source, "a").map((row) => row.delta), [null, 6, null, null]);
});

test("sorting keeps missing values after numeric results and CSV neutralizes formulas", () => {
  const rows = [{ club: '=HYPERLINK("x")', points: 3 }, { club: "Test", points: null }, { club: "A", points: -2 }];
  const sorted = sortedRows(rows, "points", "desc");
  assert.deepEqual(sorted.map((row) => row.points), [3, -2, null]);
  assert.equal(
    toCsv([{ key: "club", label: "Club" }, { key: "points", label: "Pts" }], sorted),
    '"Club","Pts"\r\n"\'=HYPERLINK(""x"")","3"\r\n"A","-2"\r\n"Test",""\r\n',
  );
});
