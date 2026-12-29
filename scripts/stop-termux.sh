#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
pkill -f "uvicorn app.main:app" || true
if command -v termux-wake-unlock >/dev/null 2>&1; then termux-wake-unlock || true; fi
echo "JARVIS backend stopped."
