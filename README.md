# PROJECT JARVIS

A local-first personal assistant foundation for Android and a Python backend.

## What works in this milestone
- FastAPI backend with health and API documentation endpoints.
- SQLite customer ledger; money is stored as integer paise to avoid floating-point account errors.
- Customer records, credit entries, payments, balances, and daily totals.
- Conservative Hindi/Hinglish command parsing that creates a preview only.
- Financial changes require a separate explicit confirmation API call.
- User-managed notes/memory endpoints.
- Mobile-friendly web interface with browser speech input (where supported), text-to-speech, camera permission preview, and WhatsApp/share/dialer hand-off links.
- Automated tests and GitHub Actions CI.

## Run locally (Python 3.11+)
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000

API documentation: http://127.0.0.1:8000/docs

## Mobile use
Open the web app on the Android phone while the backend is reachable. Browser speech recognition varies by browser and language. Camera preview requires HTTPS or localhost and a user tap.

## Important limitations
- The web interface can open WhatsApp sharing and the phone dialer; it cannot silently read private WhatsApp chats or inject an AI voice into a normal cellular call. Those require separate Android app integration, user-granted permissions, and platform/provider support.
- Camera capture is a preview only; image understanding needs a configured vision model.
- This repository does not include a trained general-purpose AI model. The assistant uses a safe command parser now; a pluggable reasoning model can be added later.
- Cloud deployment is intentionally not configured until authentication, backups, data residency, and costs are reviewed.

## Security
- Keep the repository private before adding real keys or customer data.
- Never commit .env files, API keys, passwords, OTPs, tokens, or the live SQLite database.
- Set JARVIS_API_TOKEN before exposing the API beyond localhost.
- The first public demo must use dummy customer records only.
