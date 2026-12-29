#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
cd "$HOME/PROJECT-JARVIS"
if [ -f .env ]; then
  set -a
  # Local .env is created by the installer; do not put secrets in the Git repository.
  source .env
  set +a
fi
mkdir -p data
if command -v termux-wake-lock >/dev/null 2>&1; then termux-wake-lock || true; fi
echo "Starting JARVIS at http://127.0.0.1:8000"
echo "Keep this Termux session running while using the Android app."
exec python -m app.main
