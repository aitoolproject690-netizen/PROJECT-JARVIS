# PROJECT JARVIS

A local-first personal assistant foundation for Android and a Python backend.

## Start on your Android phone (Termux)
1. Install Termux from its official F-Droid or GitHub source, then open it.
2. Paste this one command:
```bash
pkg update -y && pkg install -y curl bash && bash -c "$(curl -fsSL https://raw.githubusercontent.com/aitoolproject690-netizen/PROJECT-JARVIS/main/scripts/install-termux.sh)"
```
3. Start the backend:
```bash
bash ~/PROJECT-JARVIS/scripts/start-termux.sh
```
4. Install the JARVIS Android debug APK from the latest successful **Build JARVIS Android APK** GitHub Actions run. Keep Termux running while using the app.

The backend binds only to `127.0.0.1:8000`. It does not expose the shop database to the Wi-Fi network.

## Implemented
- FastAPI backend and OpenAPI docs.
- SQLite customer ledger; money is stored as integer paise.
- Customer records, credit entries, payments, balances, and daily totals.
- Conservative Hindi/Hinglish command previews; financial changes require a separate confirmation.
- User-managed persistent notes; saved notes are provided as context to the configured model.
- Optional OpenAI-compatible local model connection (llama.cpp / compatible local server).
- Mobile-friendly web UI with native Android speech input where supported, Android speech output, image picker, WhatsApp share hand-off, and phone dialer hand-off.
- Native Android wrapper with microphone permission, Hindi speech recognition, Android text-to-speech, dialer and WhatsApp share intents.
- PWA shell, Python tests, JavaScript syntax checks, and Android APK build workflow.

## Local model
The Termux installer creates a local `.env` that points to `http://127.0.0.1:18080/v1` using model name `local-model`. This assumes a compatible llama.cpp server is running on that port. If it is not running, chat reports that the model is unavailable; ledger and local functions still work. A small phone model is not human-level general intelligence.

## Honest device limitations
- Speech recognition availability and Hindi accuracy depend on Android's speech service and language packs.
- Image picker is available; image understanding needs a vision model and is not connected yet.
- WhatsApp opens a prefilled share screen; JARVIS does not silently read private chats or send unattended messages.
- Calls open the phone dialer. Speaking as AI inside an ordinary cellular call requires a separate telephony integration and consent.
- Direct control of arbitrary Android apps, always-on hotword, and smart-home devices need further native integrations and device setup.

## Security
- Do not commit secrets, `.env`, or the live SQLite database.
- This repository is currently public; use fake demo data only until private access is verified.
- Backend data routes are loopback-only when no `JARVIS_API_TOKEN` is set.
- Important ledger writes require explicit confirmation.
