import { state } from "./state.js";
import { $, esc, num } from "./dom.js";
import { showView } from "./views.js";
import { runTag } from "./runs.js";

export function renderKeywords() {
  const run = state.run;
  const searched = new Map(
    run.keywords.map((k) => [k.keyword.toLowerCase(), k]),
  );
  const multi = run.runs.length > 1;
  $("#keywords-count").textContent =
    `${num(run.keywords.length)} searched | ${num(run.totals.hot_keywords)} judged hot | ${num(run.totals.unsearched_keywords)} suggested but not searched`;
  $("#keywords-list").innerHTML =
    run.keywords
      .map((k) => {
        const related = k.related_keywords.length
          ? k.related_keywords
              .map((r) => {
                const s = searched.get(r.toLowerCase());
                return s
                  ? `<button class="chip" data-jump="${s.order}" title="Searched as keyword #${s.order + 1}">${esc(r)}</button>`
                  : `<span class="chip unsearched" title="Suggested but never searched (quota reached or queue full)">${esc(r)}</span>`;
              })
              .join("")
          : '<span class="muted small">none</span>';
        return `
        <article class="card kw-card" id="kw-${k.order}">
          <div class="kw-head">
            <span class="kw-order">${k.order + 1}</span>
            <h3>${esc(k.keyword)}</h3>
            ${multi ? `<span class="chip" title="Run">${esc(runTag(k.run))}</span>` : ""}
            ${k.is_hot ? '<span class="pill pill-hot">Hot</span>' : '<span class="pill pill-cold">Not hot</span>'}
            ${k.llm_failed ? '<span class="pill pill-warn">LLM call failed</span>' : ""}
            <span class="muted small push">${num(k.article_count)} articles | ${num(k.super_hot_count)} super-hot</span>
          </div>
          <p class="reason">${k.reason ? esc(k.reason) : '<span class="muted">No reasoning recorded.</span>'}</p>
          <div class="related"><span class="small muted">Suggested next:</span> ${related}</div>
          <div class="actions">
            <button class="btn btn-sm" data-kw="${esc(k.keyword)}">View ${num(k.article_count)} articles</button>
            ${k.super_hot_count ? `<button class="btn btn-sm" data-kw-hot="${esc(k.keyword)}">View super-hot</button>` : ""}
          </div>
        </article>`;
      })
      .join("") || '<p class="muted">No searches recorded.</p>';
}

export function jumpToKeyword(order) {
  showView("keywords");
  const card = $(`#kw-${order}`);
  if (!card) return;
  card.scrollIntoView({ behavior: "smooth", block: "center" });
  card.classList.add("flash");
  setTimeout(() => card.classList.remove("flash"), 1600);
}
