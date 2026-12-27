import { state } from "./state.js";
import { $ } from "./dom.js";
import { renderCharts } from "./charts.js";

export function applyTheme(mode) {
  state.theme = mode;
  if (mode === "auto") document.documentElement.removeAttribute("data-theme");
  else document.documentElement.setAttribute("data-theme", mode);
  try {
    localStorage.setItem("theme", mode);
  } catch (_) {}
  const btn = $("#theme-toggle");
  btn.textContent = { auto: "Auto", light: "Light", dark: "Dark" }[mode];
  btn.title = `Theme: ${mode}. Click to change.`;
  if (state.run && state.view === "overview") renderCharts();
}

export function initTheme() {
  let mode = "auto";
  try {
    mode = localStorage.getItem("theme") || "auto";
  } catch (_) {}
  if (!["auto", "light", "dark"].includes(mode)) mode = "auto";
  applyTheme(mode);
  $("#theme-toggle").addEventListener("click", () => {
    const order = ["auto", "light", "dark"];
    applyTheme(order[(order.indexOf(state.theme) + 1) % order.length]);
  });
  window
    .matchMedia("(prefers-color-scheme: dark)")
    .addEventListener("change", () => {
      if (state.theme === "auto" && state.run && state.view === "overview")
        renderCharts();
    });
}
