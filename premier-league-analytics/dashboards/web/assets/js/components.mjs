import { drawChart } from "./charts.mjs";
import { sortedRows, toCsv } from "./metrics.mjs";

const whole = new Intl.NumberFormat("en-GB");
const decimal = new Intl.NumberFormat("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const dateLabel = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const clubPalette = ["#2d806a", "#c06a3d", "#5581aa", "#92578a", "#8b7829", "#af4f66", "#627cb2"];

export const fmt = {
  whole: (value) => value == null ? "—" : whole.format(value),
  decimal: (value) => value == null ? "—" : decimal.format(value),
  percent: (value) => value == null ? "—" : `${decimal.format(value * 100)}%`,
  signed: (value) => value == null ? "—" : `${value > 0 ? "+" : ""}${whole.format(value)}`,
  date: (value) => value ? dateLabel.format(new Date(value)) : "—",
};

export function element(tag, className = "", label = null) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (label != null) node.textContent = label;
  return node;
}

function panel(title, note) {
  const root = element("section", "panel");
  const header = element("div", "panel-header");
  const labels = element("div");
  labels.append(element("h2", "", title));
  if (note) labels.append(element("p", "", note));
  header.append(labels);
  root.append(header);
  return { root, header };
}

export function metricGrid(metrics) {
  const grid = element("div", "metrics-grid");
  for (const metric of metrics) {
    const card = element("section", "metric");
    const heading = element("h2", "", metric.label);
    const value = element("p", "metric-value", metric.value);
    value.dataset.metric = metric.key;
    card.append(heading, value, element("p", "metric-caption", metric.caption));
    grid.append(card);
  }
  return grid;
}

function downloadCsv(id, columns, rows) {
  const url = URL.createObjectURL(new Blob([toCsv(columns, rows)], { type: "text/csv;charset=utf-8" }));
  const anchor = element("a");
  anchor.href = url;
  anchor.download = `${id}.csv`;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function clubDot(key) {
  const colorIndex = Array.from(String(key)).reduce((sum, letter) => sum + letter.codePointAt(0), 0)
    % clubPalette.length;
  const dot = element("span", "club-dot");
  dot.setAttribute("aria-hidden", "true");
  dot.style.setProperty("--club-color", clubPalette[colorIndex]);
  return dot;
}

export function tablePanel(id, title, note, rows, columns, options = {}) {
  const { root, header } = panel(title, note);
  root.dataset.table = id;
  const actions = element("div", "table-actions");
  const download = element("button", "export-button", "↓ CSV");
  download.type = "button";
  download.setAttribute("aria-label", `Download ${title} CSV`);
  const scroll = element("div", "table-scroll");
  scroll.setAttribute("role", "region");
  scroll.setAttribute("aria-label", title);
  scroll.tabIndex = 0;
  let visible = rows;
  let sortKey = options.sortBy || columns[0].key;
  let direction = options.direction || "asc";
  let search = "";

  const renderTable = (focusKey) => {
    const matching = search ? rows.filter((row) => (
      (options.searchFields || []).some((field) => String(row[field] ?? "").toLowerCase().includes(search))
    )) : rows;
    visible = sortedRows(matching, sortKey, direction);
    download.disabled = visible.length === 0;
    if (!visible.length) {
      scroll.replaceChildren(element("p", "table-empty", options.empty || "No scored matches in this selection."));
      return;
    }

    const table = element("table");
    const head = element("thead");
    const heading = element("tr");
    let restoreFocus;
    for (const column of columns) {
      const cell = element("th", column.numeric ? "numeric" : "");
      cell.scope = "col";
      const button = element("button", "", column.label);
      button.type = "button";
      button.setAttribute("aria-label", column.label);
      if (sortKey === column.key) cell.setAttribute("aria-sort", direction === "asc" ? "ascending" : "descending");
      if (column.key === focusKey) restoreFocus = button;
      button.addEventListener("click", () => {
        direction = sortKey === column.key && direction === "asc" ? "desc" : "asc";
        sortKey = column.key;
        renderTable(column.key);
      });
      cell.append(button);
      heading.append(cell);
    }
    head.append(heading);
    const body = element("tbody");
    for (const row of visible) {
      const tr = element("tr");
      for (const column of columns) {
        const value = row[column.key];
        const text = column.format ? column.format(value) : value ?? "—";
        const cell = element("td", column.numeric ? "numeric" : "");
        if (column.club) {
          cell.classList.add("club-name");
          cell.append(clubDot(value));
        }
        if (column.key === "result") cell.classList.add(`result-${value}`);
        cell.append(document.createTextNode(String(text)));
        tr.append(cell);
      }
      body.append(tr);
    }
    table.append(head, body);
    scroll.replaceChildren(table);
    restoreFocus?.focus();
  };

  if (options.searchFields?.length) {
    const input = element("input");
    input.type = "search";
    input.placeholder = "Find club…";
    input.setAttribute("aria-label", "Search teams");
    input.addEventListener("input", () => {
      search = input.value.trim().toLowerCase();
      renderTable();
    });
    actions.append(input);
  }
  download.addEventListener("click", () => downloadCsv(id, columns, visible));
  actions.append(download);
  header.append(actions);
  root.append(scroll);
  renderTable();
  return root;
}

export function chartPanel(title, note, spec, tall = false) {
  const { root } = panel(title, note);
  if (!spec?.categories.length) {
    root.append(element("p", "chart-empty", "No scored matches in this selection."));
    return root;
  }
  const target = element("div", tall ? "chart tall" : "chart");
  target.setAttribute("role", "img");
  target.setAttribute("aria-label", title);
  root.append(target);
  requestAnimationFrame(() => {
    if (target.isConnected) drawChart(target, spec);
  });
  return root;
}

export function formPanel(rows) {
  const { root } = panel("Recent form", "Last five scored matches · oldest to newest");
  if (!rows.length) {
    root.append(element("p", "table-empty", "No scored matches for this club."));
    return root;
  }
  const strip = element("div", "form-strip");
  for (const row of rows) {
    const badge = element("span", `result-${row.result}`, row.result);
    badge.title = `${row.date} · ${row.goalsFor}–${row.goalsAgainst}`;
    strip.append(badge);
  }
  strip.append(element("p", "metric-caption", `${fmt.whole(rows.reduce((total, row) => total + row.points, 0))} points from ${rows.length} matches`));
  root.append(strip);
  return root;
}
