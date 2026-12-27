from typing import Any, Dict

import requests

from agent.config import NEWS_API_KEY, NEWS_BASE_URL, PAGE_SIZE, logger


def newsapi_search(keyword: str) -> Dict[str, Any]:
    logger.info(f"Searching NewsAPI for: {keyword}")

    params = {
        "q": keyword,
        "apiKey": NEWS_API_KEY,
        "language": "en",
        "pageSize": PAGE_SIZE,
        "page": 1,
        "sortBy": "publishedAt",
    }

    logger.debug(f"NewsAPI request params: {params}")

    try:
        resp = requests.get(NEWS_BASE_URL, params=params, timeout=15)
    except Exception as e:
        logger.error(f"NewsAPI request failed for '{keyword}': {e}")
        return {"keyword": keyword, "error": str(e), "articles": []}

    if resp.status_code != 200:
        logger.error(f"NewsAPI returned HTTP {resp.status_code} for keyword '{keyword}'")
        return {"keyword": keyword, "error": f"HTTP {resp.status_code}", "articles": []}

    js = resp.json()
    articles = js.get("articles", [])
    logger.info(f"NewsAPI returned {len(articles)} articles for '{keyword}'")

    normalized = []
    for a in articles:
        normalized.append({
            "title": a.get("title"),
            "source": (a.get("source") or {}).get("name"),
            "author": a.get("author"),
            "description": a.get("description"),
            "content": a.get("content"),
            "url": a.get("url"),
            "publishedAt": a.get("publishedAt"),
        })

    return {
        "keyword": keyword,
        "articles": normalized,
        "count": len(normalized)
    }