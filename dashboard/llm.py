import json
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests
from flask import Response, stream_with_context

from dashboard.config import (
    CHAT_TIMEOUT,
    MAX_HISTORY_MESSAGES,
    OLLAMA_HOST,
    OLLAMA_NUM_CTX,
    logger,
)


def probe_ollama() -> Tuple[bool, List[str], Optional[str]]:
    try:
        resp = requests.get(f"{OLLAMA_HOST}/api/tags", timeout=5)
    except requests.RequestException as e:
        return False, [], str(e)
    if resp.status_code != 200:
        return False, [], f"HTTP {resp.status_code}"
    try:
        models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
    except ValueError:
        models = []
    return True, models, None


def stream_ollama_chat(model: str, messages: List[Dict[str, str]], meta: Dict[str, Any],
                       on_complete: Optional[Callable[[str], None]] = None) -> Response:

    def generate():
        yield json.dumps({"meta": {**meta, "model": model, "num_ctx": OLLAMA_NUM_CTX}}) + "\n"
        collected: List[str] = []
        finished = False
        body = {
            "model": model,
            "messages": messages,
            "stream": True,
            "options": {"num_ctx": OLLAMA_NUM_CTX},
        }
        try:
            with requests.post(f"{OLLAMA_HOST}/api/chat", json=body, stream=True,
                               timeout=(10, CHAT_TIMEOUT)) as resp:
                if resp.status_code != 200:
                    yield json.dumps({"error": f"Ollama returned HTTP {resp.status_code}: {resp.text[:300]}"}) + "\n"
                    return
                for line in resp.iter_lines():
                    if not line:
                        continue
                    try:
                        js = json.loads(line)
                    except ValueError:
                        continue
                    if js.get("error"):
                        yield json.dumps({"error": f"Ollama error: {js['error']}"}) + "\n"
                        return
                    piece = (js.get("message") or {}).get("content") or ""
                    if piece:
                        collected.append(piece)
                        yield json.dumps({"content": piece}) + "\n"
                    if js.get("done"):
                        finished = True
                        yield json.dumps({
                            "done": True,
                            "eval_count": js.get("eval_count"),
                            "prompt_eval_count": js.get("prompt_eval_count"),
                            "total_duration": js.get("total_duration"),
                        }) + "\n"
                        return
        except requests.RequestException as e:
            yield json.dumps({"error": f"Could not reach Ollama at {OLLAMA_HOST}: {e}"}) + "\n"
        finally:
            text = "".join(collected).strip()
            if finished and text and on_complete:
                try:
                    on_complete(text)
                except Exception as e:
                    logger.warning(f"on_complete failed: {e}")

    return Response(
        stream_with_context(generate()),
        mimetype="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def clean_history(raw: Any) -> List[Dict[str, str]]:
    out = []
    for m in raw if isinstance(raw, list) else []:
        if not isinstance(m, dict):
            continue
        role, content = m.get("role"), m.get("content")
        if role in ("user", "assistant") and isinstance(content, str) and content.strip():
            out.append({"role": role, "content": content.strip()})
    return out[-MAX_HISTORY_MESSAGES:]