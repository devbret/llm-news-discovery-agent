import { MAX_FOCUS, state } from "./state.js";
import { $, show, esc } from "./dom.js";
import { streamNdjson } from "./api.js";
import { renderMarkdown } from "./markdown.js";
import { showView } from "./views.js";

export function clearChat(resetFocus) {
  if (state.chat.abort) state.chat.abort.abort();
  state.chat.messages = [];
  state.chat.busy = false;
  state.chat.abort = null;
  if (resetFocus) state.chat.focus = [];
  setChatBusy(false);
  renderChat();
  renderFocus();
}

export function messageHtml(m, i) {
  const cls = `msg ${m.role}${m.error ? " error" : ""}${m.streaming ? " streaming" : ""}`;
  const body =
    m.role === "user"
      ? esc(m.content).replace(/\n/g, "<br>")
      : `<div class="md">${renderMarkdown(m.content)}</div>`;
  const copy =
    m.role === "assistant" && !m.streaming && !m.error
      ? `<button class="copy-btn" data-copy="${i}" title="Copy this reply">Copy</button>`
      : "";
  return `<div class="${cls}" data-i="${i}">${body}${copy}</div>`;
}

export function copyMessage(index, btn) {
  const m = state.chat.messages[index];
  if (!m || !navigator.clipboard) {
    btn.textContent = "Copy unavailable";
  } else
    navigator.clipboard
      .writeText(m.content)
      .then(() => {
        btn.textContent = "Copied";
      })
      .catch(() => {
        btn.textContent = "Copy failed";
      });
  setTimeout(() => {
    btn.textContent = "Copy";
  }, 1500);
}

export function renderChat() {
  const box = $("#chat-messages");
  $("#chat-export").disabled = !state.chat.messages.some(
    (m) => !m.streaming && !m.error && m.content.trim(),
  );
  if (!state.run) {
    box.innerHTML = "";
    return;
  }
  if (!state.chat.messages.length) {
    box.innerHTML = `<div class="chat-empty muted">Ask about the "${esc(state.run.root_keyword)}" run. The model answers from the run's data only, so questions about specific stories, keywords and sources work best.</div>`;
    return;
  }
  box.innerHTML = state.chat.messages.map(messageHtml).join("");
  box.scrollTop = box.scrollHeight;
}

export function patchLastMessage() {
  const msgs = state.chat.messages;
  const last = msgs[msgs.length - 1];
  const el = $(`#chat-messages .msg[data-i="${msgs.length - 1}"] .md`);
  const box = $("#chat-messages");
  if (!el || !last) {
    renderChat();
    return;
  }
  const stick = box.scrollHeight - box.scrollTop - box.clientHeight < 60;
  el.innerHTML = renderMarkdown(last.content);
  if (stick) box.scrollTop = box.scrollHeight;
}

export function setChatBusy(busy) {
  $("#chat-send").disabled = busy;
  show($("#chat-stop"), busy);
  $("#chat-input").disabled = busy;
}

export async function sendChat(text) {
  const input = $("#chat-input");
  const content = (text !== undefined ? text : input.value).trim();
  if (!content || state.chat.busy || !state.run) return;
  input.value = "";
  input.style.height = "";
  const runId = state.runId;
  const history = state.chat.messages
    .filter((m) => !m.error && !m.streaming)
    .map((m) => ({ role: m.role, content: m.content }));
  history.push({ role: "user", content });
  state.chat.messages.push({ role: "user", content });
  const assistant = { role: "assistant", content: "", streaming: true };
  state.chat.messages.push(assistant);
  renderChat();
  state.chat.busy = true;
  setChatBusy(true);
  const ctrl = new AbortController();
  state.chat.abort = ctrl;
  try {
    await streamNdjson(
      "/api/chat",
      {
        run_id: runId,
        model: state.chat.model,
        messages: history,
        focus_ids: state.chat.focus.map((f) => f.id),
      },
      (ev) => {
        if (state.runId !== runId) return;
        if (ev.error) throw new Error(ev.error);
        if (ev.content) {
          assistant.content += ev.content;
          patchLastMessage();
        }
      },
      ctrl.signal,
    );
  } catch (e) {
    if (e.name === "AbortError") {
      assistant.content = assistant.content
        ? `${assistant.content}\n\n*(stopped)*`
        : "*(stopped)*";
    } else if (assistant.content) {
      assistant.content += `\n\n*(error: ${e.message})*`;
    } else {
      assistant.error = true;
      assistant.content = e.message;
    }
  } finally {
    assistant.streaming = false;
    if (state.runId === runId) {
      state.chat.busy = false;
      state.chat.abort = null;
      setChatBusy(false);
      renderChat();
      input.focus();
    }
  }
}

export function addFocus(aid) {
  const a = state.run && state.run.articles[aid];
  if (!a) return;
  if (!state.chat.focus.some((f) => f.id === aid)) {
    if (state.chat.focus.length >= MAX_FOCUS) state.chat.focus.shift();
    state.chat.focus.push({ id: aid, title: a.title });
  }
  renderFocus();
  showView("chat");
  const input = $("#chat-input");
  if (!input.value.trim())
    input.value = `What is the significance of "${a.title}" and how does it relate to the rest of this run?`;
  input.focus();
}

export function renderFocus() {
  const el = $("#focus-list");
  if (!state.chat.focus.length) {
    el.innerHTML = "";
    return;
  }
  el.innerHTML = state.chat.focus
    .map(
      (f) =>
        `<div class="focus-item"><span title="${esc(f.title)}">${esc(f.title)}</span><button class="icon-btn" data-unfocus="${f.id}" title="Remove from context">x</button></div>`,
    )
    .join("");
}
