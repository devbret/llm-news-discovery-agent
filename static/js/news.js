import { state, defaultNews } from "./state.js";
import { $, show, esc, num, fmtDate } from "./dom.js";
import { showView } from "./views.js";

export function renderNewsControls() {
  const run = state.run;
  const kwSel = $("#news-keyword");
  const kwCounts = new Map();
  for (const k of run.keywords)
    kwCounts.set(k.keyword, (kwCounts.get(k.keyword) || 0) + k.article_count);
  kwSel.innerHTML =
    '<option value="">All keywords</option>' +
    Array.from(kwCounts)
      .map(
        ([k, c]) => `<option value="${esc(k)}">${esc(k)} (${num(c)})</option>`,
      )
      .join("");
  const counts = new Map();
  for (const a of run.articles)
    counts.set(a.source, (counts.get(a.source) || 0) + 1);
  const sources = Array.from(counts.entries()).sort(
    (a, b) => b[1] - a[1] || a[0].localeCompare(b[0]),
  );
  $("#news-source").innerHTML =
    '<option value="">All sources</option>' +
    sources
      .map(
        ([s, c]) => `<option value="${esc(s)}">${esc(s)} (${num(c)})</option>`,
      )
      .join("");
  syncNewsControls();
}

export function syncNewsControls() {
  const f = state.news;
  $("#news-q").value = f.q;
  $("#news-keyword").value = f.keyword;
  $("#news-source").value = f.source;
  $("#news-hot").checked = f.hotOnly;
  $("#news-sort").value = f.sort;
}

export function filteredNews() {
  const f = state.news;
  const q = f.q.trim().toLowerCase();
  const list = state.run.articles.filter(
    (a) =>
      (!f.keyword || a.keywords.includes(f.keyword)) &&
      (!f.source || a.source === f.source) &&
      (!f.hotOnly || a.super_hot.length > 0) &&
      (!q ||
        `${a.title} ${a.description} ${a.source} ${a.author || ""}`
          .toLowerCase()
          .includes(q)),
  );
  const t = (iso) => Date.parse(iso) || 0;
  if (f.sort === "newest")
    list.sort((a, b) => t(b.published_at) - t(a.published_at));
  else if (f.sort === "oldest")
    list.sort((a, b) => t(a.published_at) - t(b.published_at));
  else if (f.sort === "source")
    list.sort(
      (a, b) =>
        a.source.localeCompare(b.source) ||
        t(b.published_at) - t(a.published_at),
    );
  return list;
}

export function newsRow(a) {
  return `
      <div class="news-row">
        <h4>${a.url ? `<a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.title)}</a>` : esc(a.title)}</h4>
        <div class="muted small">${esc(a.source)} | ${fmtDate(a.published_at)}${a.author ? " | " + esc(a.author) : ""}</div>
        <div class="chips">
          ${a.super_hot.map((h) => `<span class="pill pill-superhot" title="${esc(h.reason || "")}">Super hot | ${esc(h.keyword)}</span>`).join("")}
          ${a.keywords.map((k) => `<button class="chip" data-kw="${esc(k)}" title="Filter by this keyword">${esc(k)}</button>`).join("")}
        </div>
        ${a.super_hot.map((h) => `<div class="why why-compact"><strong>Why the LLM flagged it:</strong> ${esc(h.reason || "No reason given.")}${a.super_hot.length > 1 ? ` <span class="muted">(via "${esc(h.keyword)}")</span>` : ""}</div>`).join("")}
        ${a.description ? `<p class="snippet">${esc(a.description)}</p>` : ""}
        <div class="actions"><button class="btn btn-sm" data-ask="${a.id}">Ask the LLM</button></div>
      </div>`;
}

export function renderNews() {
  if (!state.run) return;
  const total = state.run.articles.length;
  const list = filteredNews();
  const shown = list.slice(0, state.news.shown);
  $("#news-count").textContent =
    `${num(shown.length)} of ${num(list.length)} articles${list.length !== total ? ` (filtered from ${num(total)})` : ""}`;
  $("#news-list").innerHTML =
    shown.map(newsRow).join("") ||
    '<p class="muted" style="padding:16px 0">No articles match these filters.</p>';
  show($("#news-more"), list.length > shown.length);
}

export function filterNewsByKeyword(keyword) {
  state.news = { ...defaultNews(), keyword };
  syncNewsControls();
  renderNews();
  showView("news");
  window.scrollTo({ top: 0 });
}
