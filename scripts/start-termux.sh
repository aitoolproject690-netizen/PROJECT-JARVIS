#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
cd "$HOME/PROJECT-JARVIS"
python -m pip install -r requirements.txt
if command -v termux-wake-lock >/dev/null 2>&1; then termux-wake-lock || true; fi
mkdir -p data
echo "Starting JARVIS at http://127.0.0.1:8000"
echo "Keep this Termux session running while using the Android app."
exec python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
