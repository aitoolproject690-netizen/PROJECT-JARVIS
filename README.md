# PROJECT JARVIS

A local-first personal assistant foundation for Android and a Python backend.

## Implemented in this milestone
- FastAPI backend and OpenAPI docs.
- SQLite customer ledger; money is stored as integer paise.
- Customer records, credit entries, payments, balances, and daily totals.
- Conservative Hindi/Hinglish command previews; financial changes require a separate confirmation.
- User-managed memory endpoints.
- Optional OpenAI-compatible local model connection (llama.cpp / compatible local server).
- Mobile-friendly web interface with browser speech input where supported, text-to-speech, camera preview, WhatsApp share hand-off, and phone dialer hand-off.
- PWA manifest/service worker for installable mobile web shell.
- Pytest suite and GitHub Actions CI.

## Run locally (Python 3.11+)
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000 · API docs: http://127.0.0.1:8000/docs

## Connect a local model
Set `JARVIS_LLM_BASE_URL` to an OpenAI-compatible `/v1` endpoint, for example `http://127.0.0.1:18080/v1` for a local llama.cpp server, and set `JARVIS_LLM_MODEL` to the model's served name. Keep the model server on the same device/network you control. The small model previously used on a phone may answer simple prompts but is not equivalent to human-level general intelligence.

## Mobile/device limitations
- Browser speech recognition support and Hindi accuracy vary by browser/device.
- Camera control is a browser capture preview only; a vision model is not connected yet.
- WhatsApp opens a prefilled share flow; it does not silently read private chats or send unattended messages.
- Call opens the phone dialer. A web app cannot inject AI speech into a normal cellular call; that needs a separate native/telephony integration and explicit user consent.
- Direct Android settings/app control and true always-on hotword need a native Android app and device permissions.
- No cloud deployment has been enabled.

## Security
- Do not commit secrets, .env, or the live SQLite database.
- Keep the repo private before adding private records or keys; public demo must use fake data.
- Set `JARVIS_API_TOKEN` before exposing the API beyond localhost.
- Important actions require review and confirmation.
