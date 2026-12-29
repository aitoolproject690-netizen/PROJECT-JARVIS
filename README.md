# PROJECT JARVIS

A local-first personal assistant for Android with a Python backend designed to run in Termux without installing third-party Python packages.

## Start on your Android phone
1. Install Termux from its official F-Droid or GitHub source.
2. Open Termux and paste:
\`\`\`bash
pkg update -y && pkg install -y curl bash && bash -c "$(curl -fsSL https://raw.githubusercontent.com/aitoolproject690-netizen/PROJECT-JARVIS/main/scripts/install-termux.sh)"
\`\`\`
3. Start the local backend:
\`\`\`bash
bash ~/PROJECT-JARVIS/scripts/start-termux.sh
\`\`\`
4. Install the JARVIS APK from the link in this chat and open it. Keep Termux running while using JARVIS.

The backend listens only on \`127.0.0.1:8000\`; it is not exposed to your Wi-Fi network.

## Included features
- Android app shell with native speech recognition and Android text-to-speech; supported Android 14+ speech services can detect Hindi and English, and recognition errors are not sent to the AI as user messages.
- Shop ledger for customer udhaar, payments, balances and daily totals.
- Conservative Hindi/Hinglish command preview. Ledger changes require a separate confirmation.
- Intent router for arithmetic, explicit general-knowledge questions, and ordinary conversation.
- Safe deterministic calculator for basic arithmetic and percentages, including common Roman Hindi and Devanagari multiplication wording.
- Up to four recent chat turns kept in RAM, with a bounded prompt budget and visible clear-context control.
- Explicit "yaad rakhna / remember this" facts stored locally in SQLite as a separate persistent memory category.
- Saved explicit facts remain available after the short-term chat context is cleared; clearing chat does not delete saved facts.
- Privacy-gated Wikipedia introductions for explicit general-knowledge questions; personal questions and shop messages are not sent to Wikipedia.
- Persistent user-managed notes; ordinary user-managed notes are not automatically sent to the AI.
- Optional connection to an OpenAI-compatible local model server.
- Voice-first phone controls through an optional Gemini function-calling brain, including flashlight on/off, media volume, Wi-Fi settings panel and Bluetooth settings.
- WhatsApp draft hand-off, Instagram DM draft hand-off, YouTube search/open, and contact-based phone dialer hand-off.
- Image picker preview.
- Python standard-library backend and SQLite database; no pip packages required on Termux.
- GitHub Actions tests and Android APK build.

## Gemini voice-and-action brain

Run `bash scripts/configure-gemini.sh` in Termux and enter your Google AI Studio API key when prompted. This writes `GEMINI_API_KEY` into the private Termux `.env` file to enable Gemini intent understanding and allow-listed Android actions. The key stays on the phone-side backend and is never put in the APK or browser storage. The model defaults to `gemini-3.8-flash`; `GEMINI_MODEL` can override it. Without a key, the existing local Qwen route remains available.

Voice actions include opening YouTube/WhatsApp/Instagram, searching YouTube, preparing a WhatsApp message for review and send, opening an Instagram DM and copying a draft for manual paste/send, and opening the phone dialer after contact lookup. JARVIS does not silently send messages or place calls. Speaking to a caller inside an ordinary SIM call is not included in this release.

## Local model
The Termux installer writes a local \`.env\` pointing to \`http://127.0.0.1:18080/v1\` with model name \`local-model\`. This works only if a compatible local model server is already running on that port. If it is not running, normal assistant chat will report that the model is unavailable; the ledger and local functions still work. The small phone model is not equivalent to human-level general intelligence. Deterministic tools handle selected tasks, but free-form reasoning remains limited by the chosen model.

## Limitations
- Hindi speech accuracy depends on Android's speech recognition service and installed language packs. Garbled arithmetic speech is clarified rather than guessed.
- Camera image picker is available, but image understanding is not yet connected to a vision model.
- WhatsApp message drafts open in the selected chat and require the user to tap Send. Instagram opens the selected DM and copies the message for manual paste/send. JARVIS does not silently read private chats or send messages unattended.
- Calls open the phone dialer and require the user to place the call. Ordinary SIM-call audio capture/transcription is not supported; JARVIS will not secretly record calls or promise post-call transcripts.
- Wi-Fi and Bluetooth open Android system settings; current Android versions do not allow ordinary third-party apps to silently toggle every connectivity control.
- Flashlight control requires Camera permission and a phone flash. Media-volume control changes one step at a time.
- Always-on hotword and direct control of arbitrary apps/smart-home devices need further native integrations.

## Security
- Never commit \`.env\`, API keys, passwords, OTPs, or the SQLite database.
- The repository is currently public; only fake demo data belongs in GitHub.
- Without a configured API token, backend data endpoints accept only loopback requests.
- Important ledger changes must be reviewed and confirmed.
