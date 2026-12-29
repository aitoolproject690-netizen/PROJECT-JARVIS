# PROJECT JARVIS

A modular, privacy-first personal assistant foundation.

## Current milestone
A safe local-first backend foundation:
- FastAPI health endpoint
- SQLite customer ledger with rupee amounts stored as paise
- Voice-ready command intake (speech recognition and speech output are future adapters)
- Financial changes require explicit confirmation in the future command layer
- No banking, payment, OTP, or password access

## Run locally (Python 3.11+)
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000/docs

## Safety
Never commit API keys, passwords, tokens, personal customer data, or database files.
This repository currently appears Public. Change it to Private in GitHub Settings before adding any private data or secrets.

## Roadmap
1. Core API and ledger
2. User-controlled long-term memory
3. Hindi/Hinglish intent parsing with confirmation
4. Android voice interface
5. WhatsApp integration through permitted official mechanisms
6. Smart-home integrations with explicit approvals
7. Optional cloud deployment after cost and security review
