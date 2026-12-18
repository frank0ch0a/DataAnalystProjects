import { clearCharts } from "./charts.mjs";
import { element, fmt } from "./components.mjs";
import { readManifest, readSeason } from "./data.mjs";
import { pages } from "./views.mjs";

const dashboard = document.querySelector("#dashboard");
const filters = document.querySelector("#filters");
const feedback = document.querySelector("#feedback");
const title = document.querySelector("#page-title");
const description = document.querySelector("#page-description");
const theme = document.querySelector("#theme");
const coverageBadge = document.querySelector("#coverage-badge");
const coverageDetail = document.querySelector("#coverage-detail");
const sourceStatus = document.querySelector("#source-status");
const heroContext = document.querySelector("#hero-context");
const navigation = [...document.querySelectorAll("[data-page]")];
let manifest;
let datasets = new Map();
let names = new Map();
let pending = 0;
let ready = false;
let page = currentPage();
let state = defaults();

function currentPage() {
  const key = location.hash.slice(1);
  return Object.hasOwn(pages, key) ? key : "league";
}

function defaults() {
  return {
    season: page === "history" ? "all" : manifest?.seasons.at(-1)?.season_id,
    team: "",
    opponent: "",
    from: "",
    to: "",
    venue: "all",
  };
}

function selectedSeasons() {
  if (page === "history") {
    return manifest.seasons.filter((season) => state.season === "all" || season.season_id <= state.season);
  }
  return state.season === "all"
    ? manifest.seasons
    : manifest.seasons.filter((season) => season.season_id === state.season);
}

function currentSeason() {
  return manifest.seasons.find((season) => season.season_id === state.season);
}

function refreshHeader() {
  title.textContent = pages[page].title;
  description.textContent = pages[page].description;
  for (const link of navigation) {
    if (link.dataset.page === page) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (!manifest) return;
  const season = currentSeason();
  const available = selectedSeasons();
  const completed = available.filter((item) => item.results_complete).length;
  const historical = page === "history" && available.length > 1;
  const single = season && !historical;
  heroContext.textContent = single ? `${season.season_name} season` : `${available.length} seasons`;
  coverageBadge.hidden = false;
  coverageBadge.classList.toggle("partial", single ? !season.results_complete : completed < available.length);
  coverageBadge.textContent = single
    ? season.results_complete ? "Complete results" : "Partial results"
    : `${completed} of ${available.length} seasons complete`;
  coverageDetail.textContent = single
    ? `${season.matches_played} of ${season.fixtures_available} scored · ${season.latest_scored_date ? `through ${fmt.date(season.latest_scored_date)}` : "no scored date"}`
    : "Coverage varies by season";
  const loadDates = available.map((item) => item.loaded_at).filter(Boolean).sort();
  sourceStatus.textContent = loadDates.length
    ? `OpenFootball · Warehouse loaded ${fmt.date(loadDates.at(-1))}`
    : "OpenFootball data";
}

function showStatus(message, error = false, retry = null) {
  feedback.classList.toggle("error", error);
  feedback.replaceChildren();
  if (!message) return;
  feedback.append(element("span", "", message));
  if (retry) {
    const button = element("button", "quiet-button", "Retry");
    button.type = "button";
    button.addEventListener("click", retry);
    feedback.append(button);
  }
}

function syncTeams() {
  names = new Map();
  for (const dataset of [...datasets.values()].reverse()) {
    for (const row of dataset.standings) {
      if (!names.has(row.team_id)) names.set(row.team_id, row.team_name);
    }
  }
  const [first] = names.keys();
  if (!names.has(state.team)) state.team = first || "";
  if (!names.has(state.opponent) || state.team === state.opponent) {
    state.opponent = [...names.keys()].find((id) => id !== state.team) || "";
  }
}

function inputField(label, key, options = null) {
  const field = element("div", `filter-field${["team", "opponent"].includes(key) ? " team-field" : ""}`);
  const fieldLabel = element("label", "", label);
  const control = element(options ? "select" : "input");
  control.id = `filter-${key}`;
  fieldLabel.htmlFor = control.id;
  if (options) {
    for (const [value, name] of options) {
      const option = element("option", "", name);
      option.value = value;
      control.append(option);
    }
  } else {
    control.type = "date";
  }
  control.value = state[key] || "";
  control.addEventListener("change", () => {
    state[key] = control.value;
    if (key === "season") {
      state.from = "";
      state.to = "";
      refresh();
    } else {
      if (key === "team" && page === "meetings") {
        syncTeams();
        renderFilters();
      }
      renderDashboard();
    }
  });
  field.append(fieldLabel, control);
  return field;
}

function renderFilters() {
  const focus = document.activeElement?.id;
  const seasonal = [...manifest.seasons].reverse().map((season) => [
    season.season_id,
    `${season.season_name}${season.results_complete ? "" : " · partial"}`,
  ]);
  if (page === "history" || page === "meetings") seasonal.unshift(["all", "All seasons"]);
  filters.replaceChildren(inputField(page === "history" ? "Through season" : "Season", "season", seasonal));
  const clubs = [...names].sort((a, b) => a[1].localeCompare(b[1], "en"));
  if (page !== "league") filters.append(inputField("Club", "team", clubs));
  if (page === "meetings") filters.append(inputField("Opponent", "opponent", clubs.filter(([id]) => id !== state.team)));
  if (page !== "history") filters.append(inputField("From date", "from"), inputField("To date", "to"));
  if (page === "team" || page === "meetings") {
    filters.append(inputField("Venue", "venue", [["all", "All venues"], ["home", "Home"], ["away", "Away"]]));
  }
  const reset = element("button", "quiet-button", "Reset filters");
  reset.type = "button";
  reset.id = "reset-filters";
  reset.addEventListener("click", () => {
    state = defaults();
    refresh();
  });
  filters.append(reset);
  filters.hidden = false;
  if (focus?.startsWith("filter-") || focus === "reset-filters") {
    document.getElementById(focus)?.focus();
  }
}

function renderDashboard() {
  if (!ready) return;
  clearCharts();
  refreshHeader();
  if (state.from && state.to && state.from > state.to) {
    dashboard.replaceChildren();
    showStatus("From date must be on or before To date.", true);
    return;
  }
  showStatus("");
  const season = currentSeason() || selectedSeasons().at(-1);
  const dataset = datasets.get(season.season_id);
  dashboard.replaceChildren(pages[page].render({ manifest, season, dataset, datasets, state, names }));
}

async function refresh() {
  if (!manifest) return;
  const id = ++pending;
  const selection = selectedSeasons();
  ready = false;
  dashboard.setAttribute("aria-busy", "true");
  clearCharts();
  dashboard.replaceChildren();
  for (const control of filters.querySelectorAll("input, select, button")) control.disabled = true;
  refreshHeader();
  showStatus("Loading season data…");
  try {
    const entries = await Promise.all(selection.map(async (season) => [season.season_id, await readSeason(season)]));
    if (id !== pending) return;
    datasets = new Map(entries);
    syncTeams();
    ready = true;
    renderFilters();
    renderDashboard();
  } catch {
    if (id !== pending) return;
    showStatus("The selected season data could not be loaded. Check the connection and try again.", true, refresh);
  } finally {
    if (id === pending) {
      dashboard.setAttribute("aria-busy", "false");
      for (const control of filters.querySelectorAll("input, select, button")) control.disabled = false;
    }
  }
}

async function start() {
  dashboard.setAttribute("aria-busy", "true");
  showStatus("Loading dashboard data…");
  try {
    manifest = await readManifest();
    state = defaults();
    await refresh();
  } catch {
    dashboard.setAttribute("aria-busy", "false");
    showStatus("Dashboard data is unavailable. Retry when the data export is available.", true, start);
  }
}

function setTheme(mode) {
  const dark = mode === "dark";
  document.documentElement.dataset.theme = mode;
  theme.setAttribute("aria-pressed", String(dark));
}

try {
  setTheme(localStorage.getItem("pla-theme") === "dark" ? "dark" : "light");
} catch {
  setTheme("light");
}
theme.addEventListener("click", () => {
  const mode = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  setTheme(mode);
  try {
    localStorage.setItem("pla-theme", mode);
  } catch {
    // The current theme still works without persisted browser storage.
  }
  renderDashboard();
});
document.querySelector(".skip-link").addEventListener("click", (event) => {
  event.preventDefault();
  dashboard.closest("main").focus();
});
window.addEventListener("hashchange", () => {
  const next = currentPage();
  if (next === page) return;
  const previous = state;
  page = next;
  state = defaults();
  if (page !== "history" && previous.season && previous.season !== "all") state.season = previous.season;
  state.team = previous.team;
  refreshHeader();
  title.focus();
  refresh();
});
refreshHeader();
start();
