import logging
import os

from dotenv import load_dotenv

load_dotenv()

DATA_DIR = os.path.abspath(os.getenv("DATA_DIR", "data"))
os.makedirs(DATA_DIR, exist_ok=True)

logging.basicConfig(
    filename=os.path.join(DATA_DIR, "agent_runtime.log"),
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

logger = logging.getLogger(__name__)
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logger.addHandler(console_handler)

NEWS_API_KEY = os.getenv("NEWSAPI_KEY", "")
NEWS_BASE_URL = "https://newsapi.org/v2/everything"
DAILY_QUOTA = int(os.getenv("DAILY_QUOTA", "50"))
ROOT_KEYWORD = os.getenv("ROOT_KEYWORD", "")
PAGE_SIZE = int(os.getenv("PAGE_SIZE", "100"))

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "60"))
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "8192"))

PROMPT_RESERVED_TOKENS = 1024
PROMPT_CHARS_PER_TOKEN = 3
ARTICLES_CHAR_BUDGET = max(0, (OLLAMA_NUM_CTX - PROMPT_RESERVED_TOKENS) * PROMPT_CHARS_PER_TOKEN)

logger.info(f"Loaded config: ROOT_KEYWORD={ROOT_KEYWORD}, PAGE_SIZE={PAGE_SIZE}, DAILY_QUOTA={DAILY_QUOTA}, DATA_DIR={DATA_DIR}")
logger.info(f"Ollama model: {OLLAMA_MODEL} @ {OLLAMA_HOST} (num_ctx={OLLAMA_NUM_CTX})")