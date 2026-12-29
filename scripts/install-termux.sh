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
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if [ ! -f .env ]; then
  cat > .env <<'EOF'
JARVIS_APP_NAME=JARVIS
JARVIS_DATA_DIR=./data
JARVIS_LLM_BASE_URL=http://127.0.0.1:18080/v1
JARVIS_LLM_MODEL=local-model
EOF
fi
chmod +x scripts/start-termux.sh scripts/stop-termux.sh
echo
echo "JARVIS installed. Start it with:"
echo "bash ~/PROJECT-JARVIS/scripts/start-termux.sh"
