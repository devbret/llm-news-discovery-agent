import json
import os
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from dashboard.config import DATA_DIR, RUN_FILE_RE, RUN_ID_RE, logger
from dashboard.paths import run_path, summary_path
from dashboard.payload import build_payload

_cache_lock = threading.Lock()
_payload_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}


def discover_runs() -> List[str]:
    if not os.path.isdir(DATA_DIR):
        return []
    try:
        names = os.listdir(DATA_DIR)
    except OSError as e:
        logger.warning(f"Cannot list DATA_DIR {DATA_DIR}: {e}")
        return []
    ids = [m.group(1) for n in names if (m := RUN_FILE_RE.match(n))]
    return sorted(ids, key=int, reverse=True)


def load_summary(run_id: str) -> Optional[Dict[str, Any]]:
    try:
        with open(summary_path(run_id), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not data.get("text"):
        return None
    return data


def save_summary(run_id: str, model: str, text: str) -> None:
    payload = {"model": model, "created_at": datetime.now(timezone.utc).isoformat(), "text": text}
    with open(summary_path(run_id), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    logger.info(f"Saved run summary for {run_id}")


def parse_view_id(view_id: str) -> List[str]:
    ids: List[str] = []
    for part in str(view_id or "").split("+"):
        part = part.strip()
        if part and RUN_ID_RE.match(part) and part not in ids:
            ids.append(part)
    return sorted(ids, key=int)


def load_payload(view_id: str) -> Optional[Dict[str, Any]]:
    ids = parse_view_id(view_id)
    if not ids:
        return None
    view_key = "+".join(ids)
    stamps: List[Tuple[str, float]] = []
    for run_id in ids:
        try:
            stamps.append((run_id, os.path.getmtime(run_path(run_id))))
        except OSError:
            logger.warning(f"Run file missing for {run_id}")
    if not stamps:
        return None
    signature = tuple(stamps)

    with _cache_lock:
        cached = _payload_cache.get(view_key)
        if cached and cached[0] == signature:
            return cached[1]

    loaded: List[Tuple[str, Dict[str, Any]]] = []
    for run_id, _ in stamps:
        try:
            with open(run_path(run_id), encoding="utf-8") as f:
                log = json.load(f)
        except (OSError, ValueError) as e:
            logger.warning(f"Skipping unreadable run file {run_path(run_id)}: {e}")
            continue
        if isinstance(log, dict):
            loaded.append((run_id, log))
    if not loaded:
        return None

    payload = build_payload(view_key, loaded)
    with _cache_lock:
        _payload_cache[view_key] = (signature, payload)
    return payload


def run_listing_entry(run_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    t = payload["totals"]
    return {
        "run_id": run_id,
        "file": payload["runs"][0]["file"],
        "root_keyword": payload["root_keyword"],
        "started_at": payload["started_at"],
        "searches": t["searches"],
        "unique_articles": t["unique_articles"],
        "super_hot": t["super_hot_unique"],
        "has_summary": load_summary(run_id) is not None,
    }