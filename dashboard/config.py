import logging
import os
import re

from dotenv import load_dotenv

load_dotenv()

DATA_DIR = os.path.abspath(os.getenv("DATA_DIR", "data"))
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
CHAT_TIMEOUT = int(os.getenv("CHAT_TIMEOUT", "300"))
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "8192"))
CHAT_CONTEXT_CHARS = int(os.getenv("CHAT_CONTEXT_CHARS", "20000"))
DASHBOARD_HOST = os.getenv("DASHBOARD_HOST", "127.0.0.1")
DASHBOARD_PORT = int(os.getenv("DASHBOARD_PORT", "5000"))

RUN_FILE_RE = re.compile(r"^news_agent_log_(\d+)\.json$")
RUN_ID_RE = re.compile(r"^\d{1,20}$")
MAX_HISTORY_MESSAGES = 30
MAX_SUPER_HOT_IN_CONTEXT = 40
MAX_FOCUS_ARTICLES = 5
MAX_HOURLY_SPAN_DAYS = 21
TOP_SOURCES = 12

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("dashboard")