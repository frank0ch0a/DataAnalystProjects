export function mean(total, count) {
  return count === 0 ? null : total / count;
}

export function scoredFixtures(fixtures, from = "", to = "") {
  return fixtures.filter((match) => (
    match.result_status === "scored"
    && (!from || match.match_date >= from)
    && (!to || match.match_date <= to)
  ));
}

export function leagueTotals(matches) {
  const goals = matches.reduce((total, item) => total + item.home_goals + item.away_goals, 0);
  return { matches: matches.length, goals, goalsPerMatch: mean(goals, matches.length) };
}

export function appearances(matches, team, opponent = "", venue = "all") {
  const results = [];
  for (const match of matches) {
    const home = match.home_team_id === team;
    if (!home && match.away_team_id !== team) continue;
    if ((venue === "home" && !home) || (venue === "away" && home)) continue;
    const other = home ? match.away_team_id : match.home_team_id;
    if (opponent && other !== opponent) continue;
    const goalsFor = home ? match.home_goals : match.away_goals;
    const goalsAgainst = home ? match.away_goals : match.home_goals;
    const result = goalsFor > goalsAgainst ? "W" : goalsFor < goalsAgainst ? "L" : "D";
    results.push({
      id: match.match_id,
      date: match.match_date,
      time: match.kickoff_time,
      opponent: other,
      venue: home ? "Home" : "Away",
      goalsFor,
      goalsAgainst,
      result,
      points: result === "W" ? 3 : result === "D" ? 1 : 0,
    });
  }
  return results;
}

export function teamTotals(rows) {
  const total = { matches: rows.length, wins: 0, draws: 0, losses: 0, points: 0, goalsFor: 0, goalsAgainst: 0 };
  const outcome = { W: "wins", D: "draws", L: "losses" };
  for (const row of rows) {
    total[outcome[row.result]] += 1;
    total.points += row.points;
    total.goalsFor += row.goalsFor;
    total.goalsAgainst += row.goalsAgainst;
  }
  return {
    ...total,
    goalDifference: total.goalsFor - total.goalsAgainst,
    winRate: mean(total.wins, total.matches),
    pointsPerMatch: mean(total.points, total.matches),
  };
}

export function trends(rows) {
  let points = 0;
  let goals = 0;
  return rows.map((row) => {
    points += row.points;
    goals += row.goalsFor;
    return { ...row, cumulativePoints: points, cumulativeGoals: goals };
  });
}

export function history(manifest, datasets, team) {
  let previous = null;
  const rows = [];
  for (const season of manifest) {
    const standing = datasets.get(season.season_id)?.standings.find((item) => item.team_id === team);
    if (!standing) continue;
    const year = Number(season.season_id.slice(0, 4));
    const comparable = previous?.complete && season.results_complete && year === previous.year + 1;
    rows.push({
      season: season.season_name,
      complete: season.results_complete,
      position: standing.league_position,
      played: standing.matches_played,
      points: standing.points,
      goals: standing.goals_for,
      delta: comparable ? standing.points - previous.points : null,
    });
    previous = { year, complete: season.results_complete, points: standing.points };
  }
  return rows;
}

export function sortedRows(rows, key, direction = "asc") {
  return [...rows].sort((a, b) => {
    const left = a[key];
    const right = b[key];
    if (left == null) return right == null ? 0 : 1;
    if (right == null) return -1;
    const order = typeof left === "number" && typeof right === "number"
      ? left - right
      : String(left).localeCompare(String(right), "en", { numeric: true });
    return direction === "desc" ? -order : order;
  });
}

export function toCsv(columns, rows) {
  const cell = (value) => {
    let content = value == null ? "" : String(value);
    if (typeof value === "string" && /^[\s\uFEFF]*[=+@-]|^[\t\r\n]/u.test(content)) {
      content = `'${content}`;
    }
    return `"${content.replaceAll('"', '""')}"`;
  };
  return [
    columns.map((column) => cell(column.label)).join(","),
    ...rows.map((row) => columns.map(({ key }) => cell(row[key])).join(",")),
  ].join("\r\n") + "\r\n";
}
