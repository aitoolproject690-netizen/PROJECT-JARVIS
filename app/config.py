import os
from pathlib import Path

APP_NAME = os.getenv("JARVIS_APP_NAME", "JARVIS")
DATA_DIR = Path(os.getenv("JARVIS_DATA_DIR", "./data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "jarvis.sqlite3"
API_TOKEN = os.getenv("JARVIS_API_TOKEN", "").strip()
LLM_BASE_URL = os.getenv("JARVIS_LLM_BASE_URL", "").strip().rstrip("/")
LLM_MODEL = os.getenv("JARVIS_LLM_MODEL", "local-model").strip()
LLM_API_KEY = os.getenv("JARVIS_LLM_API_KEY", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()
HOST = os.getenv("JARVIS_HOST", "127.0.0.1").strip()
PORT = int(os.getenv("JARVIS_PORT", "8000"))
