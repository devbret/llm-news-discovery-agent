import os

from dashboard.config import DATA_DIR


def run_path(run_id: str) -> str:
    return os.path.join(DATA_DIR, f"news_agent_log_{run_id}.json")


def summary_path(run_id: str) -> str:
    return os.path.join(DATA_DIR, f"news_summary_{run_id}.json")