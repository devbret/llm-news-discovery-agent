import { PAGE, defaultNews, state } from "./state.js";
import { $, $$, show, debounce } from "./dom.js";
import { initTheme } from "./theme.js";
import { applyTableToggle } from "./charts.js";
import {
  loadStatus,
  loadRuns,
  normalizeIds,
  selectRuns,
  toggleRunMenu,
} from "./runs.js";
import {
  showView,
  parseHash,
  generateSummary,
  exportBriefing,
  exportChat,
} from "./views.js";
import { filterNewsByKeyword, syncNewsControls, renderNews } from "./news.js";
import { jumpToKeyword } from "./keywords.js";
import {
  sendChat,
  clearChat,
  addFocus,
  copyMessage,
  renderFocus,
} from "./chat.js";

export function bindEvents() {
  $$(".tab").forEach((b) =>
    b.addEventListener("click", () => showView(b.dataset.view)),
  );
  $("#run-button").addEventListener("click", () => toggleRunMenu());
  $("#run-menu").addEventListener("change", (e) => {
    if (e.target.type !== "checkbox") return;
    const ids = $$('#run-menu input[type="checkbox"]:checked').map(
      (c) => c.value,
    );
    if (!ids.length) {
      e.target.checked = true;
      return;
    }
    selectRuns(ids);
  });
  document.addEventListener("click", (e) => {
    if (!e.target.closest("#run-picker")) toggleRunMenu(false);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") toggleRunMenu(false);
  });
  $("#summary-btn").addEventListener("click", generateSummary);
  $("#summary-export").addEventListener("click", exportBriefing);
  $("#chat-export").addEventListener("click", exportChat);
  $("#model-select").addEventListener("change", (e) => {
    state.chat.model = e.target.value;
  });

  document.addEventListener("click", (e) => {
    const t = e.target.closest(
      "[data-ask],[data-kw],[data-kw-hot],[data-jump],[data-unfocus],[data-table-toggle],[data-copy],[data-runs-all],[data-runs-latest]",
    );
    if (!t) return;
    if (t.dataset.ask !== undefined) addFocus(Number(t.dataset.ask));
    else if (t.dataset.copy !== undefined)
      copyMessage(Number(t.dataset.copy), t);
    else if (t.dataset.runsAll !== undefined)
      selectRuns(state.runs.map((r) => r.run_id));
    else if (t.dataset.runsLatest !== undefined)
      selectRuns(state.runs.length ? [state.runs[0].run_id] : []);
    else if (t.dataset.kwHot !== undefined) {
      filterNewsByKeyword(t.dataset.kwHot);
      state.news.hotOnly = true;
      syncNewsControls();
      renderNews();
    } else if (t.dataset.kw !== undefined) filterNewsByKeyword(t.dataset.kw);
    else if (t.dataset.jump !== undefined)
      jumpToKeyword(Number(t.dataset.jump));
    else if (t.dataset.unfocus !== undefined) {
      state.chat.focus = state.chat.focus.filter(
        (f) => f.id !== Number(t.dataset.unfocus),
      );
      renderFocus();
    } else if (t.dataset.tableToggle !== undefined) {
      const id = t.dataset.tableToggle;
      state.chartTables[id] = !state.chartTables[id];
      applyTableToggle(id);
    }
  });

  const refilter = () => {
    state.news.shown = PAGE;
    renderNews();
  };
  $("#news-q").addEventListener(
    "input",
    debounce((e) => {
      state.news.q = e.target.value;
      refilter();
    }, 150),
  );
  $("#news-keyword").addEventListener("change", (e) => {
    state.news.keyword = e.target.value;
    refilter();
  });
  $("#news-source").addEventListener("change", (e) => {
    state.news.source = e.target.value;
    refilter();
  });
  $("#news-hot").addEventListener("change", (e) => {
    state.news.hotOnly = e.target.checked;
    refilter();
  });
  $("#news-sort").addEventListener("change", (e) => {
    state.news.sort = e.target.value;
    refilter();
  });
  $("#news-reset").addEventListener("click", () => {
    state.news = defaultNews();
    syncNewsControls();
    renderNews();
  });
  $("#news-more").addEventListener("click", () => {
    state.news.shown += PAGE;
    renderNews();
  });

  $("#chat-form").addEventListener("submit", (e) => {
    e.preventDefault();
    sendChat();
  });
  $("#chat-input").addEventListener("input", (e) => {
    e.target.style.height = "auto";
    e.target.style.height = `${Math.min(e.target.scrollHeight, 200)}px`;
  });
  $("#chat-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendChat();
    }
  });
  $("#chat-stop").addEventListener("click", () => {
    if (state.chat.abort) state.chat.abort.abort();
  });
  $("#chat-clear").addEventListener("click", () => clearChat(false));
  window.addEventListener("hashchange", () => {
    const h = parseHash();
    if (h.run.length) {
      const ids = normalizeIds(h.run);
      if (ids.length && ids.join("+") !== state.runId) selectRuns(ids);
    }
    if (h.view && h.view !== state.view) showView(h.view);
  });
}

async function init() {
  initTheme();
  bindEvents();
  await Promise.all([
    loadStatus(),
    loadRuns().catch((e) => {
      const box = $("#load-error");
      box.textContent = `Could not list runs: ${e.message}`;
      show(box, true);
    }),
  ]);
  const h = parseHash();
  if (h.view) showView(h.view);
  const ids = normalizeIds(h.run);
  if (ids.length) await selectRuns(ids);
  else if (state.runs.length) await selectRuns([state.runs[0].run_id]);
  setInterval(loadStatus, 30000);
}

init();
