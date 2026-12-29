#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
REPO="https://github.com/aitoolproject690-netizen/PROJECT-JARVIS.git"
DEST="$HOME/PROJECT-JARVIS"
pkg update -y
pkg install -y git python
if [ -d "$DEST/.git" ]; then
  git -C "$DEST" pull --ff-only
else
  git clone "$REPO" "$DEST"
fi
cd "$DEST"
if [ ! -f .env ]; then
  cat > .env <<'EOF'
JARVIS_APP_NAME=JARVIS
JARVIS_DATA_DIR=./data
JARVIS_LLM_BASE_URL=http://127.0.0.1:18080/v1
JARVIS_LLM_MODEL=local-model
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.8-flash
EOF
fi
# Existing installations may already have an older .env; append safe defaults once.
grep -q '^GEMINI_API_KEY=' .env || echo 'GEMINI_API_KEY=' >> .env
grep -q '^GEMINI_MODEL=' .env || echo 'GEMINI_MODEL=gemini-3.8-flash' >> .env
chmod +x scripts/start-termux.sh scripts/stop-termux.sh
echo
echo "JARVIS installed. Start it with:"
echo "bash ~/PROJECT-JARVIS/scripts/start-termux.sh"
