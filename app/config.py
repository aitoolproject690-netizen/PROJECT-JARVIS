import os
from pathlib import Path

APP_NAME = os.getenv("JARVIS_APP_NAME", "JARVIS")
DATA_DIR = Path(os.getenv("JARVIS_DATA_DIR", "./data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "jarvis.sqlite3"
API_TOKEN = os.getenv("JARVIS_API_TOKEN", "").strip()
