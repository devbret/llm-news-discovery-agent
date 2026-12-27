from dashboard.api import app
from dashboard.config import (
    DATA_DIR,
    DASHBOARD_HOST,
    DASHBOARD_PORT,
    OLLAMA_HOST,
    OLLAMA_MODEL,
    OLLAMA_NUM_CTX,
    logger,
)
from dashboard.runs import discover_runs


if __name__ == "__main__":
    logger.info(f"Data directory: {DATA_DIR} ({len(discover_runs())} run file(s) found)")
    logger.info(f"Ollama: {OLLAMA_HOST} (default model: {OLLAMA_MODEL}, num_ctx: {OLLAMA_NUM_CTX})")
    logger.info(f"Dashboard: http://{DASHBOARD_HOST}:{DASHBOARD_PORT}")
    app.run(host=DASHBOARD_HOST, port=DASHBOARD_PORT, debug=False, threaded=True)