# PROJECT JARVIS

A local-first personal assistant foundation for Android and a Python backend.

## Implemented
- FastAPI backend and OpenAPI docs.
- SQLite customer ledger; money is stored as integer paise.
- Customer records, credit entries, payments, balances, and daily totals.
- Conservative Hindi/Hinglish command previews; financial changes require a separate confirmation.
- User-managed persistent notes; saved notes are supplied as context to the connected model.
- Optional OpenAI-compatible local model connection (llama.cpp / compatible local server).
- Mobile-friendly web interface with browser speech input where supported, text-to-speech, camera preview, WhatsApp share hand-off, and phone dialer hand-off.
- PWA manifest/service worker for an installable mobile web shell.
- Python tests and GitHub Actions CI, including JavaScript syntax checks.

## Run locally (Python 3.11+)
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000 · API docs: http://127.0.0.1:8000/docs

The app loads environment values from the local `.env` file. Do not upload that file.

## Connect a local model
Set `JARVIS_LLM_BASE_URL` to an OpenAI-compatible `/v1` endpoint, for example `http://127.0.0.1:18080/v1` for a local llama.cpp server, and set `JARVIS_LLM_MODEL` to the served model name. Keep the model server on a device/network you control. A small phone model may handle simple prompts but is not human-level general intelligence. Saved memory notes are passed to the configured model, so only store notes you are comfortable sharing with that local inference endpoint.

## Mobile/device limitations
- Browser speech recognition support and Hindi accuracy vary by browser/device and may rely on network speech services.
- Camera control is a browser capture preview only; image understanding is not connected yet.
- WhatsApp opens a prefilled share flow; it does not silently read private chats or send unattended messages.
- Call opens the phone dialer. A web app cannot inject AI speech into a normal cellular call; this requires a separate native/telephony integration and explicit user consent.
- Direct Android settings/app control and true always-on hotword require a native Android app and device permissions.
- No cloud deployment has been enabled.

## Security
- Do not commit secrets, `.env`, or the live SQLite database.
- Keep the repo private before adding private records or keys; public demo must use fake data.
- Set `JARVIS_API_TOKEN` before exposing the API beyond localhost. With no token, write/data endpoints accept only loopback/test clients.
- Important ledger writes require a preview and separate confirmation.
