import os
import time
from typing import Any, Dict, List

from agent.config import ARTICLES_CHAR_BUDGET, DATA_DIR, DAILY_QUOTA, OLLAMA_NUM_CTX, logger
from agent.llm import ask_local_llm_for_next_keywords
from agent.newsapi import newsapi_search
from agent.storage import (
    save_all_stories_text,
    save_all_stories_timeline,
    save_log,
    save_super_hot_timeline,
)
from agent.utils import fit_articles_to_budget, normalize_keyword


def run_daily_news_agent(root_keyword: str, quota: int = DAILY_QUOTA):
    logger.info(f"Starting agent run with root keyword: {root_keyword}")

    search_queue = [root_keyword]
    visited: set[str] = set()

    log: Dict[str, Any] = {
        "root_keyword": root_keyword,
        "searches": [],
        "timestamp": time.time(),
        "quota_used": 0,
        "super_hot_articles": []
    }

    while search_queue and log["quota_used"] < quota:
        keyword = search_queue.pop(0)
        normalized_current = normalize_keyword(keyword)

        logger.info(f"Processing keyword: {keyword}")

        if normalized_current in visited:
            logger.info(f"Skipping '{keyword}' (already visited)")
            continue
        visited.add(normalized_current)

        result = newsapi_search(keyword)
        articles = result.get("articles", [])
        logger.info(f"Retrieved {len(articles)} articles for '{keyword}'")

        prompt_articles = fit_articles_to_budget(articles, ARTICLES_CHAR_BUDGET)
        if len(prompt_articles) < len(articles):
            logger.warning(
                f"Only {len(prompt_articles)} of {len(articles)} articles for '{keyword}' fit in "
                f"num_ctx={OLLAMA_NUM_CTX}; raise OLLAMA_NUM_CTX to send more to the LLM"
            )

        decision = ask_local_llm_for_next_keywords(keyword, prompt_articles)

        super_hot_specs = decision.get("super_hot_articles", []) or []
        batch_super_hot: List[Dict[str, Any]] = []

        for idx, spec in enumerate(super_hot_specs):
            art_index = spec.get("index")
            reason = spec.get("reason", "")

            if not isinstance(art_index, int):
                logger.warning(f"Super-hot spec has non-int index for '{keyword}': {spec}")
                continue

            if art_index < 0 or art_index >= len(prompt_articles):
                logger.warning(
                    f"Super-hot index out of range for '{keyword}': {art_index} (len={len(prompt_articles)})"
                )
                continue

            base_article = articles[art_index].copy()

            enriched = {
                **base_article,
                "source_keyword": keyword,
                "super_hot_reason": reason,
                "super_hot_rank": idx,
            }

            batch_super_hot.append(enriched)
            log["super_hot_articles"].append(enriched)

        log_entry = {
            "keyword": keyword,
            "article_count": len(articles),
            "articles": articles,
            "llm_decision": decision,
            "super_hot_articles": batch_super_hot,
        }
        log["searches"].append(log_entry)
        log["quota_used"] += 1

        logger.info(f"Quota used: {log['quota_used']}/{quota}")

        next_keywords = decision.get("related_keywords", [])
        logger.info(f"LLM suggests next keywords: {next_keywords}")

        for kw in next_keywords:
            if not isinstance(kw, str):
                continue

            kw_clean = kw.strip()
            kw_normalized = normalize_keyword(kw_clean)

            if not kw_clean:
                continue

            if kw_normalized in visited:
                logger.info(f"Skipping '{kw_clean}' (already visited)")
                continue

            already_queued = any(normalize_keyword(existing) == kw_normalized for existing in search_queue)
            if already_queued:
                logger.info(f"Skipping '{kw_clean}' (already queued)")
                continue

            logger.info(f"Adding '{kw_clean}' to search queue")
            search_queue.append(kw_clean)

        if len(search_queue) > 100:
            logger.warning("Search queue grew too large. Stopping early.")
            break

    ts = int(time.time())

    log_filename = os.path.join(DATA_DIR, f"news_agent_log_{ts}.json")
    save_log(log, log_filename)
    logger.info(f"=== Agent run complete. Log saved to {log_filename} ===")

    seen_urls: set[str] = set()
    timeline_stories: List[Dict[str, Any]] = []

    for art in log.get("super_hot_articles", []):
        url = art.get("url")
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)

        timeline_stories.append(
            {
                "title": art.get("title"),
                "source": art.get("source"),
                "story": art.get("content") or art.get("description") or "",
                "timestamp": art.get("publishedAt"),
                "url": url,
            }
        )

    super_hot_filename = os.path.join(DATA_DIR, f"news_super_hot_{ts}.json")
    save_super_hot_timeline(timeline_stories, super_hot_filename)
    logger.info(f"Super hot timeline saved to {super_hot_filename}")

    all_seen_urls: set[str] = set()
    all_timeline_stories: List[Dict[str, Any]] = []

    for search in log.get("searches", []):
        for art in search.get("articles", []):
            url = art.get("url")
            if not url or url in all_seen_urls:
                continue
            all_seen_urls.add(url)

            all_timeline_stories.append(
                {
                    "title": art.get("title"),
                    "source": art.get("source"),
                    "story": art.get("content") or art.get("description") or "",
                    "timestamp": art.get("publishedAt"),
                    "url": url,
                }
            )

    all_stories_filename = os.path.join(DATA_DIR, f"news_all_stories_{ts}.json")
    save_all_stories_timeline(all_timeline_stories, all_stories_filename)
    logger.info(f"All stories timeline saved to {all_stories_filename}")

    all_stories_text_filename = os.path.join(DATA_DIR, f"news_all_stories_{ts}.txt")
    save_all_stories_text(all_timeline_stories, all_stories_text_filename)
    logger.info(f"All stories text saved to {all_stories_text_filename}")

    logger.info(
        f"=== Agent run complete. "
        f"log={log_filename}, super_hot={super_hot_filename}, "
        f"all_stories={all_stories_filename}, all_stories_text={all_stories_text_filename} ==="
    )

    return log_filename, super_hot_filename, all_stories_filename, all_stories_text_filename