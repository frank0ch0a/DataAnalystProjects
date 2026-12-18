import { chartPanel, element, fmt, formPanel, metricGrid, tablePanel } from "./components.mjs";
import { appearances, history, leagueTotals, scoredFixtures, teamTotals, trends } from "./metrics.mjs";

const col = (key, label, format, numeric = false) => ({ key, label, format, numeric });
const number = (key, label) => col(key, label, fmt.whole, true);
const recordColumns = [
  col("date", "Date", fmt.date), { key: "opponentName", label: "Opponent", club: true },
  col("venue", "Venue"), col("score", "Score"), col("result", "Result"), number("points", "Pts"),
];
const shortName = (name) => name.replace(/\s+(?:AFC|FC)$/u, "").replace(" & Hove Albion", "");
const metric = (key, label, value, caption) => ({ key, label, value, caption });
const chart = (categories, series, description, options = {}) => ({ categories, series, description, ...options });

function stack(...panels) {
  const wrapper = element("div", "layout-stack");
  wrapper.append(...panels);
  return wrapper;
}

function columns(left, ...right) {
  const grid = element("div", "content-grid");
  const rail = element("div", "chart-stack");
  rail.append(...right);
  grid.append(left, rail);
  return grid;
}

function namedMatches(rows, names) {
  return rows.map((row) => ({
    ...row,
    opponentName: names.get(row.opponent) || "Unknown club",
    score: `${row.goalsFor}–${row.goalsAgainst}`,
  })).reverse();
}

function overview({ season, dataset, state, names }) {
  const scored = scoredFixtures(dataset.fixtures);
  const visible = scoredFixtures(dataset.fixtures, state.from, state.to);
  const totals = leagueTotals(scored);
  const metrics = metricGrid([
    metric("matches", "Matches played", fmt.whole(totals.matches), "Fixtures with a full-time score"),
    metric("goals", "Total goals", fmt.whole(totals.goals), "Home and away goals"),
    metric("goals-per-match", "Goals per match", fmt.decimal(totals.goalsPerMatch), "Across scored fixtures"),
    metric("coverage", "Result coverage", fmt.percent(season.result_coverage), `${fmt.whole(season.fixtures_without_score)} fixtures without a score`),
  ]);
  const standings = tablePanel("standings", "Calculated standings", "Full season · points, goal difference and goals scored", dataset.standings, [
    number("league_position", "Pos"), { key: "team_name", label: "Club", club: true },
    number("matches_played", "P"), number("wins", "W"), number("draws", "D"), number("losses", "L"),
    col("goal_difference", "GD", fmt.signed, true), number("points", "Pts"),
  ], { searchFields: ["team_name"], empty: "No clubs match this search." });
  const bins = Array(7).fill(0);
  for (const match of visible) bins[Math.min(6, match.home_goals + match.away_goals)] += 1;
  const top = dataset.standings.filter((row) => row.matches_played > 0).slice(0, 5);
  const latest = visible.slice(-8).reverse().map((match) => ({
    date: match.match_date,
    home: names.get(match.home_team_id),
    away: names.get(match.away_team_id),
    score: `${match.home_goals}–${match.away_goals}`,
  }));
  return stack(
    metrics,
    columns(
      standings,
      chartPanel("Goal distribution", "Scored fixtures by total goals", visible.length ? chart(
        ["0", "1", "2", "3", "4", "5", "6+"], [{ name: "Matches", data: bins }],
        "Number of scored fixtures grouped by total goals.",
      ) : null),
      chartPanel("Leading clubs", "Top five by calculated position", chart(
        top.map((row) => shortName(row.team_name)), [{ name: "Points", data: top.map((row) => row.points) }],
        "Points for the top five clubs.", { horizontal: true },
      )),
    ),
    tablePanel("latest-results", "Recent results", "Latest eight scored fixtures in the selected dates", latest, [
      col("date", "Date", fmt.date), { key: "home", label: "Home club", club: true },
      col("score", "Score"), { key: "away", label: "Away club", club: true },
    ], { direction: "desc" }),
  );
}

function team({ dataset, state, names }) {
  const scored = scoredFixtures(dataset.fixtures);
  const all = appearances(scored, state.team);
  const rows = appearances(scoredFixtures(dataset.fixtures, state.from, state.to), state.team, "", state.venue);
  const total = teamTotals(rows);
  const series = trends(all).filter(({ date }) => (!state.from || date >= state.from) && (!state.to || date <= state.to));
  return stack(
    metricGrid([
      metric("team-points", "Points", fmt.whole(total.points), `${total.matches} scored appearances`),
      metric("team-win-rate", "Win rate", fmt.percent(total.winRate), `${total.wins} wins · ${total.draws} draws · ${total.losses} losses`),
      metric("team-goals", "Goals scored", fmt.whole(total.goalsFor), `${total.goalsAgainst} conceded`),
      metric("team-goal-difference", "Goal difference", fmt.signed(total.goalDifference), "Goals scored minus goals conceded"),
    ]),
    columns(
      chartPanel("Cumulative performance", "Season totals at each match · date filter clips the series", chart(
        series.map((row) => fmt.date(row.date)),
        [{ type: "line", name: "Points", data: series.map((row) => row.cumulativePoints) },
          { type: "line", name: "Goals", data: series.map((row) => row.cumulativeGoals) }],
        "Cumulative points and goals at each scored match.",
      ), true),
      formPanel(all.slice(-5)),
    ),
    tablePanel("team-matches", "Match history", "Scored appearances in the current selection", namedMatches(rows, names), recordColumns, { direction: "desc" }),
  );
}

function venue({ dataset, state, names }) {
  const matches = scoredFixtures(dataset.fixtures, state.from, state.to);
  const home = teamTotals(appearances(matches, state.team, "", "home"));
  const away = teamTotals(appearances(matches, state.team, "", "away"));
  return stack(
    metricGrid([
      metric("home-points", "Home points", fmt.whole(home.points), `${home.matches} scored home matches`),
      metric("away-points", "Away points", fmt.whole(away.points), `${away.matches} scored away matches`),
      metric("home-win-rate", "Home win rate", fmt.percent(home.winRate), `${home.wins} home wins`),
      metric("away-win-rate", "Away win rate", fmt.percent(away.winRate), `${away.wins} away wins`),
    ]),
    columns(
      tablePanel("venue-splits", "Venue comparison", names.get(state.team), [{ venue: "Home", ...home }, { venue: "Away", ...away }], [
        col("venue", "Venue"), number("matches", "P"), number("wins", "W"), number("draws", "D"), number("losses", "L"),
        number("goalsFor", "GF"), number("goalsAgainst", "GA"), number("points", "Pts"),
        col("pointsPerMatch", "Pts / match", fmt.decimal, true),
      ], { direction: "desc" }),
      chartPanel("Goals by venue", "Goals scored and conceded", home.matches + away.matches ? chart(
        ["Home", "Away"],
        [{ name: "Scored", data: [home.goalsFor, away.goalsFor] }, { name: "Conceded", data: [home.goalsAgainst, away.goalsAgainst] }],
        "Goals scored and conceded at home and away.",
      ) : null),
    ),
  );
}

function historical({ manifest, datasets, state, names }) {
  const selected = manifest.seasons.filter((item) => state.season === "all" || item.season_id <= state.season);
  const records = history(selected, datasets, state.team);
  const labels = records.map((row) => `${row.season}${row.complete ? "" : " *"}`);
  const plotted = records.some((row) => row.played > 0);
  return stack(
    columns(
      chartPanel("Season performance", "Points and goals · * partial season", plotted ? chart(
        labels,
        [{ type: "line", name: "Points", data: records.map((row) => row.points) },
          { type: "line", name: "Goals", data: records.map((row) => row.goals) }],
        "Points and goals by season. Partial seasons are marked with an asterisk.",
      ) : null, true),
      chartPanel("Calculated positions", "Lower position numbers rank higher", plotted ? chart(
        labels, [{ type: "line", name: "Position", data: records.map((row) => row.position) }],
        "Calculated league positions by season.", { inverseValue: true },
      ) : null),
    ),
    tablePanel("season-comparison", "Season comparison", `${names.get(state.team) || "Club"} · point changes use consecutive complete seasons`,
      records.map((row) => ({ ...row, coverage: row.complete ? "Complete" : "Partial" })), [
        col("season", "Season"), col("coverage", "Coverage"), number("position", "Pos"),
        number("played", "P"), number("points", "Pts"), number("goals", "GF"),
        col("delta", "Pts change", fmt.signed, true),
      ], { empty: "No seasons for this club in the selected range." }),
  );
}

function meetings({ datasets, state, names }) {
  const selected = state.season === "all" ? [...datasets.values()] : [datasets.get(state.season)];
  const matches = selected.filter(Boolean).flatMap((item) => scoredFixtures(item.fixtures, state.from, state.to));
  const rows = state.team !== state.opponent ? appearances(matches, state.team, state.opponent, state.venue) : [];
  const totals = teamTotals(rows);
  const first = names.get(state.team) || "First club";
  const second = names.get(state.opponent) || "Second club";
  return stack(
    metricGrid([
      metric("meeting-count", "Scored meetings", fmt.whole(totals.matches), "One row per fixture"),
      metric("meeting-wins", "First club wins", fmt.whole(totals.wins), first),
      metric("meeting-draws", "Draws", fmt.whole(totals.draws), "Equal full-time scores"),
      metric("opponent-wins", "Second club wins", fmt.whole(totals.losses), second),
    ]),
    columns(
      tablePanel("meeting-history", "Meeting history", `${first} perspective`, namedMatches(rows, names), recordColumns,
        { direction: "desc", empty: "These clubs have no scored meetings in the selected filters." }),
      chartPanel("Head-to-head goals", "Total goals across scored meetings", rows.length ? chart(
        [shortName(first), shortName(second)], [{ name: "Goals", data: [totals.goalsFor, totals.goalsAgainst] }],
        "Goals by the first and second clubs in their scored meetings.", { horizontal: true },
      ) : null),
    ),
  );
}

export const pages = {
  league: { title: "League Overview", description: "Results, scoring trends and calculated standings.", render: overview },
  team: { title: "Team Performance", description: "Follow a club’s results, points and form.", render: team },
  venue: { title: "Home vs Away", description: "Compare the same club at home and on the road.", render: venue },
  history: { title: "Historical Analysis", description: "Compare a club’s results across available seasons.", render: historical },
  meetings: { title: "Head-to-Head", description: "Explore the fixture history between two clubs.", render: meetings },
};
