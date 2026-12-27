export const CONFIG = JSON.parse(
  document.getElementById("app-config").textContent || "{}",
);
export const PAGE = 100;
export const MAX_FOCUS = 5;

export const defaultNews = () => ({
  q: "",
  keyword: "",
  source: "",
  hotOnly: false,
  sort: "newest",
  shown: PAGE,
});

export const state = {
  status: null,
  runs: [],
  runIds: [],
  runId: null,
  run: null,
  view: "overview",
  theme: "auto",
  charts: {},
  chartTables: {},
  news: defaultNews(),
  chat: {
    messages: [],
    focus: [],
    busy: false,
    abort: null,
    model: CONFIG.default_model || "",
  },
  summaryRun: null,
  loadToken: 0,
};
