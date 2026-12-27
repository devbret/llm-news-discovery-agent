from flask import Flask, abort, jsonify, render_template, request

from dashboard.config import (
    CHAT_CONTEXT_CHARS,
    DATA_DIR,
    OLLAMA_HOST,
    OLLAMA_MODEL,
    OLLAMA_NUM_CTX,
)
from dashboard.context import build_context
from dashboard.llm import clean_history, probe_ollama, stream_ollama_chat
from dashboard.prompts import SUMMARY_PROMPT, SYSTEM_PROMPT
from dashboard.runs import discover_runs, load_payload, load_summary, save_summary, run_listing_entry

app = Flask(__name__, template_folder="../templates", static_folder="../static")
app.json.sort_keys = False


@app.get("/")
def index():
    return render_template("index.html", config={
        "data_dir": DATA_DIR,
        "ollama_host": OLLAMA_HOST,
        "default_model": OLLAMA_MODEL,
    })


@app.get("/api/status")
def api_status():
    reachable, models, err = probe_ollama()
    return jsonify({
        "data_dir": DATA_DIR,
        "run_count": len(discover_runs()),
        "ollama": {
            "host": OLLAMA_HOST,
            "default_model": OLLAMA_MODEL,
            "reachable": reachable,
            "models": models,
            "error": err,
            "num_ctx": OLLAMA_NUM_CTX,
            "context_chars": CHAT_CONTEXT_CHARS,
        },
    })


@app.get("/api/runs")
def api_runs():
    runs = []
    for run_id in discover_runs():
        payload = load_payload(run_id)
        if payload is not None:
            runs.append(run_listing_entry(run_id, payload))
    return jsonify({"data_dir": DATA_DIR, "runs": runs})


@app.get("/api/runs/<run_id>")
def api_run(run_id: str):
    payload = load_payload(run_id)
    if payload is None:
        abort(404, description="Run not found or unreadable")
    return jsonify({**payload, "summary": load_summary(payload["view_id"])})


@app.post("/api/runs/<run_id>/summary")
def api_run_summary(run_id: str):
    payload = load_payload(run_id)
    if payload is None:
        abort(404, description="Run not found or unreadable")
    body = request.get_json(silent=True) or {}
    model = str(body.get("model") or OLLAMA_MODEL).strip() or OLLAMA_MODEL
    context, meta = build_context({**payload, "summary": None}, CHAT_CONTEXT_CHARS, [])
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT + "\n\n" + context},
        {"role": "user", "content": SUMMARY_PROMPT},
    ]
    view_id = payload["view_id"]
    return stream_ollama_chat(model, messages, meta, on_complete=lambda text: save_summary(view_id, model, text))


@app.post("/api/chat")
def api_chat():
    body = request.get_json(silent=True) or {}
    run_id = str(body.get("run_id") or "")
    payload = load_payload(run_id)
    if payload is None:
        abort(404, description="Run not found or unreadable")
    history = clean_history(body.get("messages"))
    if not history or history[-1]["role"] != "user":
        abort(400, description="The last message must come from the user")
    model = str(body.get("model") or OLLAMA_MODEL).strip() or OLLAMA_MODEL
    focus_ids = [i for i in (body.get("focus_ids") or []) if isinstance(i, int)]
    context, meta = build_context({**payload, "summary": load_summary(payload["view_id"])}, CHAT_CONTEXT_CHARS, focus_ids)
    messages = [{"role": "system", "content": SYSTEM_PROMPT + "\n\n" + context}] + history
    return stream_ollama_chat(model, messages, meta)


@app.errorhandler(404)
def not_found(err):
    if request.path.startswith("/api/"):
        return jsonify({"error": getattr(err, "description", "Not found")}), 404
    return err


@app.errorhandler(400)
def bad_request(err):
    return jsonify({"error": getattr(err, "description", "Bad request")}), 400