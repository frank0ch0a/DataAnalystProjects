const instances = new Map();
const resize = new ResizeObserver((entries) => {
  for (const { target } of entries) instances.get(target)?.resize();
});

export function clearCharts() {
  for (const [target, chart] of instances) {
    resize.unobserve(target);
    chart.dispose();
  }
  instances.clear();
}

export function palette() {
  const style = getComputedStyle(document.documentElement);
  return {
    ink: style.getPropertyValue("--ink").trim(),
    muted: style.getPropertyValue("--muted").trim(),
    panel: style.getPropertyValue("--panel").trim(),
    border: style.getPropertyValue("--border").trim(),
    colors: ["--primary", "--chart-blue", "--chart-amber"].map((name) => style.getPropertyValue(name).trim()),
  };
}

export function drawChart(target, spec) {
  if (!globalThis.echarts) {
    target.className = "chart-empty";
    target.textContent = "Charts are unavailable. Use the tables to explore the data.";
    return;
  }
  const theme = palette();
  const chart = globalThis.echarts.init(target, null, { renderer: "canvas" });
  instances.set(target, chart);
  resize.observe(target);
  const labels = { color: theme.muted, fontSize: 10, hideOverlap: true };
  const category = {
    type: "category", data: spec.categories, axisLabel: { ...labels, interval: "auto" },
    axisTick: { show: false }, axisLine: { lineStyle: { color: theme.border } },
  };
  const scale = {
    type: "value", minInterval: 1, axisLabel: labels,
    splitLine: { lineStyle: { color: theme.border } },
    ...(spec.inverseValue ? { inverse: true } : {}),
  };
  if (spec.horizontal) category.inverse = true;
  chart.setOption({
    color: theme.colors,
    animation: !matchMedia("(prefers-reduced-motion: reduce)").matches,
    animationDuration: 240,
    textStyle: { fontFamily: "system-ui, sans-serif", color: theme.ink },
    aria: { enabled: true, label: { description: spec.description } },
    tooltip: { trigger: "axis", renderMode: "richText", backgroundColor: theme.panel, borderColor: theme.border, textStyle: { color: theme.ink } },
    legend: spec.series.length > 1 ? { bottom: 3, textStyle: { color: theme.ink, fontSize: 10 } } : { show: false },
    grid: { left: spec.horizontal ? 101 : 39, right: 16, top: 14, bottom: spec.series.length > 1 ? 54 : 33 },
    xAxis: spec.horizontal ? scale : category,
    yAxis: spec.horizontal ? category : scale,
    series: spec.series.map((series) => ({
      ...series,
      type: series.type || "bar",
      ...(series.type === "line"
        ? { symbolSize: 6, lineStyle: { width: 2.5 }, connectNulls: false }
        : { barMaxWidth: 28, itemStyle: { borderRadius: spec.horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0] } }),
    })),
  });
}
