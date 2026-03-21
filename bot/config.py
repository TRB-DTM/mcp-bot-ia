import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
ALLOWED_CHAT_IDS = {
    int(x) for x in os.environ.get("ALLOWED_CHAT_IDS", "").split(",") if x.strip()
}
BRIDGE_URL = os.environ.get("BRIDGE_URL", "http://localhost:8000")  # legacy
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:8b")

# Thinking mode: si True, el modelo razona antes de responder (mas lento pero mejor)
DEFAULT_THINKING_MODE = os.environ.get("DEFAULT_THINKING_MODE", "false").lower() in ("true", "1", "yes")

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
DB_NAME = os.environ.get("DB_NAME", "mcp_bot")
DB_USER = os.environ.get("DB_USER", "mcp_bot")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "changeme")
