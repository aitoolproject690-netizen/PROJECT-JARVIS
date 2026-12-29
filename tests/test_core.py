from decimal import Decimal
from fastapi.testclient import TestClient
from app.main import app
from app.database import init_db

def test_health():
    with TestClient(app) as client:
        assert client.get("/health").json()["ok"] is True

def test_ledger_write_and_balance():
    with TestClient(app) as client:
        init_db()
        name = "Test Customer Pytest"
        client.post("/customers", json={"name": name})
        first = client.post("/ledger/entries", json={"customer_name": name, "amount_rupees": "100.00", "entry_type": "credit", "note": "test"})
        assert first.status_code == 200
        second = client.post("/ledger/entries", json={"customer_name": name, "amount_rupees": "25.00", "entry_type": "payment"})
        assert second.json()["balance_rupees"] == 75.0

def test_command_is_preview_not_write():
    with TestClient(app) as client:
        r = client.post("/assistant/command", json={"text": "Narayan ke naam 200 rupaye udhaar likho"})
        assert r.status_code == 200
        assert r.json()["intent"] == "ledger_preview"
        assert r.json()["requires_confirmation"] is True
