#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
cd "$HOME/PROJECT-JARVIS"
[ -f .env ] || touch .env
printf "Gemini API key (input hidden): "
IFS= read -r -s GEMINI_KEY
printf "\n"
if [ -z "$GEMINI_KEY" ]; then
  echo "No key entered; existing configuration was not changed."
  exit 1
fi
export GEMINI_KEY
python - <<'PY'
import os
import pathlib
import shlex

path = pathlib.Path(".env")
lines = path.read_text().splitlines() if path.exists() else []
values = {
    "GEMINI_API_KEY": os.environ["GEMINI_KEY"],
    "GEMINI_MODEL": "gemini-3.8-flash",
}
written = set()
out = []
for line in lines:
    name = line.split("=", 1)[0] if "=" in line else ""
    if name in values:
        if name not in written:
            out.append(f"{name}={shlex.quote(values[name])}")
            written.add(name)
    else:
        out.append(line)
for name, value in values.items():
    if name not in written:
        out.append(f"{name}={shlex.quote(value)}")
path.write_text("\n".join(out).rstrip() + "\n")
path.chmod(0o600)
PY
unset GEMINI_KEY
echo "Gemini key saved locally in .env. Restart JARVIS to use it."
