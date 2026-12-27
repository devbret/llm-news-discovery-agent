import json
from typing import Any, Dict, List

from agent.config import logger


def save_log(log_data: Dict[str, Any], filename: str):
    logger.info(f"Saving log file: {filename}")
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(log_data, f, indent=2)


def save_super_hot_timeline(stories: List[Dict[str, Any]], filename: str):
    logger.info(f"Saving super hot timeline file: {filename}")
    payload = {"stories": stories}
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def save_all_stories_timeline(stories: List[Dict[str, Any]], filename: str):
    logger.info(f"Saving all stories timeline file: {filename}")
    payload = {"stories": stories}
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def save_all_stories_text(stories: List[Dict[str, Any]], filename: str):
    logger.info(f"Saving all stories text file: {filename}")

    blocks: List[str] = []

    for story in stories:
        title = (story.get("title") or "").strip()
        content = (story.get("story") or "").strip()

        pieces = [piece for piece in [title, content] if piece]
        if not pieces:
            continue

        blocks.append("\n\n".join(pieces))

    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n\n\n".join(blocks))