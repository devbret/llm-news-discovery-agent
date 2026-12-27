import { state } from "./state.js";
import { $, num, cssVar, esc, show, utcHourFmt, utcDayFmt } from "./dom.js";
import { keywordLabel, runTag } from "./runs.js";

export function chartTheme() {
  return {
    ink: cssVar("--text-primary"),
    secondary: cssVar("--text-secondary"),
    muted: cssVar("--text-muted"),
    grid: cssVar("--gridline"),
    surface: cssVar("--surface-1"),
    accent: cssVar("--series-1"),
    dim: cssVar("--series-muted"),
  };
}

export function destroyChart(id) {
  if (state.charts[id]) {
    state.charts[id].destroy();
    delete state.charts[id];
  }
}

export function tableHtml(labels, datasets, extraRows = []) {
  const multi = datasets.length > 1;
  const head = `<tr><th></th>${datasets.map((d) => `<th class="num">${esc(d.label)}</th>`).join("")}${multi ? '<th class="num">Total</th>' : ""}</tr>`;
  const row = (label, vals) =>
    `<tr><td>${esc(label)}</td>${vals.map((v) => `<td class="num">${num(v)}</td>`).join("")}${multi ? `<td class="num">${num(vals.reduce((a, b) => a + b, 0))}</td>` : ""}</tr>`;
  const rows = labels
    .map((l, i) =>
      row(
        l,
        datasets.map((d) => Number(d.data[i] || 0)),
      ),
    )
    .join("");
  const extra = extraRows
    .map(([label, ...vals]) => row(label, vals.map(Number)))
    .join("");
  return `<table class="data-table"><thead>${head}</thead><tbody>${rows}${extra}</tbody></table>`;
}

export function makeBar(
  id,
  {
    labels,
    datasets,
    horizontal = false,
    stacked = false,
    legend = false,
    axisTitle = "",
    extraRows = [],
  },
) {
  destroyChart(id);
  $(`#${id}-table`).innerHTML = tableHtml(labels, datasets, extraRows);
  const canvas = document.getElementById(id);
  if (!canvas || typeof Chart === "undefined") return;
  const th = chartTheme();
  const sets = datasets.map((d) => ({
    ...d,
    borderSkipped: false,
    borderWidth: 0,
    maxBarThickness: horizontal ? 32 : 22,
    categoryPercentage: 0.66,
    barPercentage: 0.9,
  }));
  const outer = sets[sets.length - 1];
  outer.borderRadius = horizontal
    ? { topRight: 4, bottomRight: 4 }
    : { topLeft: 4, topRight: 4 };
  if (sets.length > 1) {
    outer.borderWidth = horizontal ? { left: 2 } : { bottom: 2 };
    outer.borderColor = th.surface;
  }
  const valueOf = (item) => (horizontal ? item.parsed.x : item.parsed.y) || 0;
  state.charts[id] = new Chart(canvas, {
    type: "bar",
    data: { labels, datasets: sets },
    options: {
      indexAxis: horizontal ? "y" : "x",
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 200 },
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: {
          display: legend,
          position: "top",
          align: "end",
          labels: {
            color: th.secondary,
            boxWidth: 10,
            boxHeight: 10,
            usePointStyle: true,
            pointStyle: "rectRounded",
          },
        },
        tooltip: {
          backgroundColor: th.surface,
          titleColor: th.ink,
          bodyColor: th.secondary,
          footerColor: th.secondary,
          borderColor: th.grid,
          borderWidth: 1,
          padding: 10,
          displayColors: sets.length > 1,
          callbacks: {
            label: (item) => ` ${item.dataset.label}: ${num(valueOf(item))}`,
            footer: (items) =>
              sets.length > 1
                ? `Total: ${num(items.reduce((s, i) => s + valueOf(i), 0))}`
                : "",
          },
        },
      },
      scales: {
        x: {
          stacked,
          grid: { display: horizontal, color: th.grid, drawTicks: false },
          border: { display: false },
          ticks: {
            color: th.muted,
            precision: 0,
            maxRotation: 0,
            autoSkip: true,
            maxTicksLimit: horizontal ? 8 : 14,
          },
          title:
            axisTitle && !horizontal
              ? { display: true, text: axisTitle, color: th.muted }
              : undefined,
        },
        y: {
          stacked,
          grid: { display: !horizontal, color: th.grid, drawTicks: false },
          border: { display: false },
          ticks: {
            color: horizontal ? th.secondary : th.muted,
            precision: 0,
            autoSkip: !horizontal,
            callback(value) {
              const label = horizontal ? this.getLabelForValue(value) : value;
              return typeof label === "string" && label.length > 40
                ? label.slice(0, 39) + "..."
                : label;
            },
          },
          title:
            axisTitle && horizontal
              ? { display: true, text: axisTitle, color: th.muted }
              : undefined,
        },
      },
    },
  });
}

export function renderCharts() {
  const run = state.run;
  if (!run) return;
  const th = chartTheme();

  const kws = run.keywords;
  $("#chart-keywords-wrap").style.minHeight =
    `${Math.max(240, kws.length * 30 + 70)}px`;
  makeBar("chart-keywords", {
    labels: kws.map(keywordLabel),
    horizontal: true,
    stacked: true,
    legend: true,
    axisTitle: "",
    datasets: [
      {
        label: "Super-hot",
        data: kws.map((k) => k.super_hot_count),
        backgroundColor: th.accent,
      },
      {
        label: "Other articles",
        data: kws.map((k) => Math.max(0, k.article_count - k.super_hot_count)),
        backgroundColor: th.dim,
      },
    ],
  });

  const other = run.sources.find((s) => s.source === "Other");
  const src = run.sources.filter((s) => s !== other);
  $("#chart-sources-wrap").style.height =
    `${Math.max(240, src.length * 30 + 70)}px`;
  makeBar("chart-sources", {
    labels: src.map((s) => s.source),
    horizontal: true,
    datasets: [
      {
        label: "Articles",
        data: src.map((s) => s.count),
        backgroundColor: th.accent,
      },
    ],
    extraRows: other
      ? [[`Other (${num(other.other_count)} sources)`, other.count]]
      : [],
  });

  const hours = run.timeline.by_hour || [];
  const days = run.timeline.by_day || [];
  const useHours = hours.length >= 2 && hours.length <= 24 * 4;
  const buckets = useHours ? hours : days;
  const labels = buckets.map((b) =>
    useHours
      ? utcHourFmt.format(new Date(b.bucket + ":00Z"))
      : utcDayFmt.format(new Date(b.bucket + "T00:00:00Z")),
  );
  makeBar("chart-timeline", {
    labels,
    stacked: true,
    legend: true,
    axisTitle: useHours ? "Published (UTC hour)" : "Published (UTC day)",
    datasets: [
      {
        label: "Super-hot",
        data: buckets.map((b) => b.super_hot),
        backgroundColor: th.accent,
      },
      {
        label: "Other articles",
        data: buckets.map((b) => Math.max(0, b.count - b.super_hot)),
        backgroundColor: th.dim,
      },
    ],
  });

  for (const id of ["chart-keywords", "chart-sources", "chart-timeline"])
    applyTableToggle(id);
}

export function applyTableToggle(id) {
  const on = !!state.chartTables[id];
  show($(`#${id}-wrap`), !on);
  show($(`#${id}-table`), on);
  const btn = $(`[data-table-toggle="${id}"]`);
  if (btn) btn.textContent = on ? "Chart" : "Table";
  if (!on && state.charts[id]) state.charts[id].resize();
}
