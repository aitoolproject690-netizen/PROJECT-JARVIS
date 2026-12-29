# JARVIS Android wrapper

This is a small native Android shell around the local Termux-hosted JARVIS backend.

- Android app opens only the local backend at `http://127.0.0.1:8000`.
- Native speech recognition returns Hindi transcription to the web UI.
- Native Android TextToSpeech speaks assistant replies.
- Phone dialer and WhatsApp share actions are user-triggered hand-offs.
- Images are selected using the Android document picker.

The Python backend must be started in Termux first. This wrapper does not silently read WhatsApp messages, take calls, or perform account/payment operations.
