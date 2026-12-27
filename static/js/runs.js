import { state, defaultNews } from "./state.js";
import { $, show, esc, num, fmtShort, fmtDate } from "./dom.js";
import { getJSON } from "./api.js";
import { renderAll, updateHash } from "./views.js";
import { clearChat } from "./chat.js";

export async function loadStatus() {
  try {
    state.status = await getJSON("/api/status");
  } catch (_) {
    state.status = null;
  }
  renderStatus();
}

export function renderStatus() {
  const pill = $("#ollama-pill");
  const o = state.status && state.status.ollama;
  if (!o) {
    pill.className = "pill pill-muted";
    pill.textContent = "Dashboard server unreachable";
    return;
  }
  if (o.reachable) {
    pill.className = "pill pill-ok";
    pill.innerHTML = `<i class="dot dot-good"></i> Ollama online | ${esc(o.default_model)}`;
  } else {
    pill.className = "pill pill-bad";
    pill.innerHTML = '<i class="dot dot-bad"></i> Ollama offline';
  }
  pill.title = `${o.host}${o.error ? " | " + o.error : ""} | context ${num(o.context_chars)} chars | num_ctx ${num(o.num_ctx)}`;

  const sel = $("#model-select");
  const models = o.models && o.models.length ? o.models.slice() : [];
  if (o.default_model && !models.includes(o.default_model))
    models.unshift(o.default_model);
  if (state.chat.model && !models.includes(state.chat.model))
    models.unshift(state.chat.model);
  if (!state.chat.model) state.chat.model = o.default_model || models[0] || "";
  const signature = models.join("\n");
  if (sel.dataset.signature !== signature) {
    sel.dataset.signature = signature;
    sel.innerHTML = models
      .map((m) => `<option value="${esc(m)}">${esc(m)}</option>`)
      .join("");
  }
  sel.value = state.chat.model;
}

export async function loadRuns() {
  const data = await getJSON("/api/runs");
  state.runs = data.runs || [];
  $("#data-dir").textContent = data.data_dir || "";
  show($("#empty-state"), !state.runs.length);
  show($("#run-picker"), state.runs.length > 0);
  renderRunMenu();
}

export function normalizeIds(ids) {
  const known = new Set(state.runs.map((r) => r.run_id));
  return Array.from(new Set((ids || []).filter((id) => known.has(id)))).sort(
    (a, b) => Number(a) - Number(b),
  );
}

export function runTag(ri) {
  const runs = state.run ? state.run.runs : [];
  const r = runs[ri];
  if (!r) return "";
  const dupes = runs.filter((x) => x.root_keyword === r.root_keyword).length;
  return dupes > 1
    ? `${r.root_keyword} (${fmtShort(r.started_at)})`
    : r.root_keyword;
}

export function keywordLabel(k) {
  const dupes = state.run.keywords.filter(
    (x) => x.keyword.toLowerCase() === k.keyword.toLowerCase(),
  ).length;
  if (dupes <= 1) return k.keyword;
  const r = state.run.runs[k.run];
  const sameRoot =
    r && r.root_keyword.toLowerCase() === k.keyword.toLowerCase();
  return sameRoot
    ? `${k.keyword} (${fmtShort(r.started_at)})`
    : `${k.keyword} | ${runTag(k.run)}`;
}

export function renderRunMenu() {
  const menu = $("#run-menu");
  const selected = state.runs.filter((r) => state.runIds.includes(r.run_id));
  menu.innerHTML =
    state.runs
      .map(
        (r) => `
      <label class="run-option">
        <input type="checkbox" value="${esc(r.run_id)}"${state.runIds.includes(r.run_id) ? " checked" : ""}>
        <span>
          <span class="run-name">${esc(r.root_keyword || "(no keyword)")}</span><br>
          <span class="run-meta">${fmtDate(r.started_at)} | ${num(r.searches)} searches | ${num(r.unique_articles)} articles | ${num(r.super_hot)} super-hot</span>
        </span>
      </label>`,
      )
      .join("") +
    `
      <div class="run-menu-foot">
        <span class="small muted">${num(selected.length)} of ${num(state.runs.length)} selected</span>
        <span>
          <button class="btn btn-sm" type="button" data-runs-all>Select all</button>
          <button class="btn btn-sm" type="button" data-runs-latest>Latest only</button>
        </span>
      </div>`;
  const btn = $("#run-button");
  const label = selected.length
    ? selected.map((r) => r.root_keyword || "(no keyword)").join(" + ")
    : "Select runs";
  btn.innerHTML = `<span class="run-label">${esc(label)}</span>`;
  btn.title = selected
    .map((r) => `${r.root_keyword} | ${fmtDate(r.started_at)}`)
    .join("\n");
}

export function toggleRunMenu(open) {
  const menu = $("#run-menu");
  const on = open === undefined ? menu.classList.contains("hidden") : open;
  show(menu, on);
  $("#run-button").setAttribute("aria-expanded", String(on));
}

export function setLoading(on) {
  show($("#loading"), on);
  document.body.classList.toggle("loading", on);
}

export async function selectRuns(ids) {
  const next = normalizeIds(ids);
  if (!next.length) return;
  const viewId = next.join("+");
  state.runIds = next;
  state.runId = viewId;
  renderRunMenu();
  show($("#load-error"), false);
  const token = ++state.loadToken;
  setLoading(true);
  let run;
  try {
    run = await getJSON(`/api/runs/${encodeURIComponent(viewId)}`);
  } catch (e) {
    if (token !== state.loadToken) return;
    setLoading(false);
    state.run = null;
    show($("#run-header"), false);
    const box = $("#load-error");
    box.textContent = `Could not load the selected run(s): ${e.message}`;
    show(box, true);
    return;
  }
  if (token !== state.loadToken) return;
  setLoading(false);
  state.run = run;
  state.news = defaultNews();
  clearChat(true);
  renderAll();
  updateHash();
}
