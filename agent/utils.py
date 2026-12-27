import json
from typing import Any, Dict, List, Optional


def normalize_keyword(keyword: str) -> str:
    return (keyword or "").strip().lower()


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None

    stripped = text.strip()

    try:
        return json.loads(stripped)
    except Exception:
        pass

    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = stripped[start:end + 1]
        try:
            return json.loads(candidate)
        except Exception:
            return None

    return None


def fit_articles_to_budget(articles: List[Dict[str, Any]], budget: int) -> List[Dict[str, Any]]:
    kept: List[Dict[str, Any]] = []
    used = 0
    for article in articles:
        size = len(json.dumps([article], indent=2))
        if used + size > budget:
            break
        kept.append(article)
        used += size
    return kept