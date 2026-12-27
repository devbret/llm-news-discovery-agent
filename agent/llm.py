import json
from typing import Any, Dict, List

import requests

from agent.config import OLLAMA_HOST, OLLAMA_MODEL, OLLAMA_NUM_CTX, OLLAMA_TIMEOUT, logger
from agent.utils import extract_json_object, normalize_keyword


def ollama_generate(prompt: str) -> str:
    url = f"{OLLAMA_HOST.rstrip('/')}/api/generate"

    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"num_ctx": OLLAMA_NUM_CTX},
    }

    try:
        resp = requests.post(url, json=payload, timeout=OLLAMA_TIMEOUT)
    except Exception as e:
        raise RuntimeError(f"Ollama request failed: {e}")

    if resp.status_code != 200:
        raise RuntimeError(f"Ollama returned HTTP {resp.status_code}: {resp.text[:500]}")

    js = resp.json()
    return (js.get("response") or "").strip()


def ask_local_llm_for_next_keywords(keyword: str, articles: List[Dict[str, Any]]) -> Dict[str, Any]:
    logger.info(f"Sending {len(articles)} articles to local LLM for keyword '{keyword}'")

    articles_json = json.dumps(articles, indent=2)

    prompt = f"""
You are a news-discovery agent. You receive batches of articles from NewsAPI.

ROOT SEARCH: "{keyword}"

ARTICLES (JSON follows, zero-based indexing):
{articles_json}

TASK:
1. Analyze whether this keyword is producing new, interesting, or emerging stories.
2. Suggest 0-3 related keywords worth searching next, if and only if they appear to be hot or emerging topics.
3. Keep suggestions short (1-3 words each).
4. From THIS batch of articles, identify 0-5 stories that are "hot hot hot" (super important) relative to the others:
- Especially time-sensitive, central to the trend, or high-impact.
- Use the ZERO-BASED index into the ARTICLES list.

IMPORTANT OUTPUT RULES:
- Respond with ONLY a valid JSON object.
- Do NOT include backticks, markdown, or explanatory text outside JSON.
- Use EXACTLY these top-level keys and no others:
  "is_hot"
  "reason"
  "related_keywords"
  "super_hot_articles"

The JSON MUST have this shape:

{{
  "is_hot": true,
  "reason": "short analysis of this keyword's batch",
  "related_keywords": ["kw1", "kw2"],
  "super_hot_articles": [
    {{
      "index": 0,
      "reason": "why this story is super hot"
    }}
  ]
}}
"""

    try:
        content_text = ollama_generate(prompt)
    except Exception as e:
        logger.error(f"Local LLM call failed for '{keyword}': {e}")
        return {
            "is_hot": False,
            "reason": f"Local LLM error: {e}",
            "related_keywords": [],
            "super_hot_articles": []
        }

    logger.info(f"Local LLM raw response preview for '{keyword}': {repr(content_text[:300])}")

    parsed = extract_json_object(content_text)
    if not parsed or not isinstance(parsed, dict):
        logger.error(f"Local LLM returned invalid JSON for '{keyword}'")
        return {
            "is_hot": False,
            "reason": "Local LLM returned invalid JSON.",
            "related_keywords": [],
            "super_hot_articles": []
        }

    related_keywords: List[str] = []

    raw_related = parsed.get("related_keywords")
    if isinstance(raw_related, list):
        related_keywords.extend(raw_related)

    suggested_keywords = parsed.get("suggested_keywords")
    if isinstance(suggested_keywords, list):
        related_keywords.extend(suggested_keywords)

    suggested_keyword = parsed.get("suggested_keyword")
    if isinstance(suggested_keyword, str) and suggested_keyword.strip():
        related_keywords.append(suggested_keyword)

    cleaned_related: List[str] = []
    seen_related: set[str] = set()

    for kw in related_keywords:
        if not isinstance(kw, str):
            continue
        cleaned = kw.strip()
        cleaned_norm = normalize_keyword(cleaned)
        if not cleaned or not cleaned_norm:
            continue
        if cleaned_norm in seen_related:
            continue
        seen_related.add(cleaned_norm)
        cleaned_related.append(cleaned)
        if len(cleaned_related) >= 3:
            break

    super_hot_articles = parsed.get("super_hot_articles")
    if not isinstance(super_hot_articles, list):
        super_hot_articles = []

    parsed["is_hot"] = bool(parsed.get("is_hot", False))
    parsed["reason"] = str(
        parsed.get("reason")
        or parsed.get("analysis")
        or ""
    ).strip()
    parsed["related_keywords"] = cleaned_related
    parsed["super_hot_articles"] = super_hot_articles

    logger.info(f"Local LLM decision for '{keyword}': {parsed}")
    return parsed