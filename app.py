import requests

from agent.config import DAILY_QUOTA, NEWS_API_KEY, OLLAMA_HOST, ROOT_KEYWORD, logger
from agent.pipeline import run_daily_news_agent


if __name__ == "__main__":
    logger.info("=== Starting News Discovery Agent (Ollama) ===")
    logger.info("=== Executing agent script (Ollama) ===")

    if not ROOT_KEYWORD:
        logger.error("ROOT_KEYWORD is missing. Please set it in your .env file.")
        raise SystemExit(1)

    if not NEWS_API_KEY:
        logger.error("NEWSAPI_KEY is missing. Please set it in your .env file.")
        raise SystemExit(1)

    try:
        tags = requests.get(f"{OLLAMA_HOST.rstrip('/')}/api/tags", timeout=10)
        if tags.status_code != 200:
            raise RuntimeError(f"/api/tags returned HTTP {tags.status_code}")
        logger.info("Ollama is reachable.")
    except Exception as e:
        logger.error(f"Ollama is not reachable at {OLLAMA_HOST}: {e}")
        raise SystemExit(1)

    try:
        logger.info(f"Starting daily agent run with root keyword: '{ROOT_KEYWORD}'")
        log_file, super_hot_file, all_stories_file, all_stories_text_file = run_daily_news_agent(
            ROOT_KEYWORD,
            DAILY_QUOTA
        )
        logger.info(
            f"Agent run complete. "
            f"log={log_file}, super_hot={super_hot_file}, "
            f"all_stories={all_stories_file}, all_stories_text={all_stories_text_file}"
        )
    except Exception as e:
        logger.exception(f"Agent encountered an unhandled error: {e}")
        raise