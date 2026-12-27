import { esc } from "./dom.js";

export function inlineMd(s) {
  return s
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*\w])\*([^*\n]+)\*(?!\w)/g, "$1<em>$2</em>")
    .replace(
      /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener">$1</a>',
    )
    .replace(/(^|[^"'>])(https?:\/\/[^\s<]+)/g, (match, pre, url) => {
      const trail = (url.match(/[.,;:!?)\]]+$/) || [""])[0];
      const clean = url.slice(0, url.length - trail.length);
      return `${pre}<a href="${clean}" target="_blank" rel="noopener">${clean}</a>${trail}`;
    });
}

export function renderMarkdown(md) {
  const lines = esc(md || "").split("\n");
  let html = "";
  let list = null;
  let para = [];
  let code = null;
  let table = null;
  const flushPara = () => {
    if (para.length) {
      html += `<p>${inlineMd(para.join(" "))}</p>`;
      para = [];
    }
  };
  const closeList = () => {
    if (list) {
      html += `</${list}>`;
      list = null;
    }
  };
  const flushTable = () => {
    if (!table) return;
    const cell = (tag, c) => `<${tag}>${inlineMd(c)}</${tag}>`;
    const head = table.header
      ? `<thead><tr>${table.header.map((c) => cell("th", c)).join("")}</tr></thead>`
      : "";
    const body = table.rows.length
      ? `<tbody>${table.rows.map((r) => `<tr>${r.map((c) => cell("td", c)).join("")}</tr>`).join("")}</tbody>`
      : "";
    html += `<div class="md-table"><table>${head}${body}</table></div>`;
    table = null;
  };
  for (const raw of lines) {
    const line = raw.replace(/\s+$/, "");
    if (code !== null) {
      if (line.startsWith("```")) {
        html += `<pre><code>${code.join("\n")}</code></pre>`;
        code = null;
      } else code.push(line);
      continue;
    }
    if (line.startsWith("```")) {
      flushPara();
      closeList();
      flushTable();
      code = [];
      continue;
    }
    const isTableLine = /^\s*\|.*\|\s*$/.test(line);
    if (table && !isTableLine) flushTable();
    if (isTableLine) {
      flushPara();
      closeList();
      if (!table) table = { header: null, rows: [] };
      const cells = line
        .trim()
        .slice(1, -1)
        .split("|")
        .map((c) => c.trim());
      if (cells.every((c) => /^:?-{2,}:?$/.test(c))) continue;
      if (!table.header) table.header = cells;
      else table.rows.push(cells);
      continue;
    }
    if (!line.trim()) {
      flushPara();
      closeList();
      continue;
    }
    let m;
    if ((m = line.match(/^(#{1,4})\s+(.*)$/))) {
      flushPara();
      closeList();
      const level = Math.min(m[1].length + 2, 5);
      html += `<h${level}>${inlineMd(m[2])}</h${level}>`;
      continue;
    }
    if ((m = line.match(/^\s*[-*]\s+(.*)$/))) {
      flushPara();
      if (list !== "ul") {
        closeList();
        list = "ul";
        html += "<ul>";
      }
      html += `<li>${inlineMd(m[1])}</li>`;
      continue;
    }
    if ((m = line.match(/^\s*\d+[.)]\s+(.*)$/))) {
      flushPara();
      if (list !== "ol") {
        closeList();
        list = "ol";
        html += "<ol>";
      }
      html += `<li>${inlineMd(m[1])}</li>`;
      continue;
    }
    para.push(line.trim());
  }
  if (code !== null) html += `<pre><code>${code.join("\n")}</code></pre>`;
  flushPara();
  closeList();
  flushTable();
  return html;
}
