from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app

def unique_name():
    return "Jarvis Test " + uuid4().hex[:10]

def test_health_and_home():
    with TestClient(app) as client:
        assert client.get("/health").json()["ok"] is True
        assert client.get("/").status_code == 200

def test_ledger_write_and_balance():
    name = unique_name()
    with TestClient(app) as client:
        created = client.post("/customers", json={"name": name, "village": "Test"})
        assert created.status_code == 200
        first = client.post("/ledger/entries", json={
            "customer_name": name, "amount_rupees": "100.00",
            "entry_type": "credit", "note": "test"
        })
        assert first.status_code == 200
        second = client.post("/ledger/entries", json={
            "customer_name": name, "amount_rupees": "25.00",
            "entry_type": "payment"
        })
        assert second.status_code == 200
        assert second.json()["balance_rupees"] == 75.0
        assert second.json()["total_credit_rupees"] == 100.0
        assert second.json()["total_paid_rupees"] == 25.0

def test_command_preview_does_not_write_until_confirmation():
    name = unique_name()
    with TestClient(app) as client:
        preview = client.post("/assistant/command", json={
            "text": f"{name} ke naam 200 rupaye udhaar likho"
        })
        assert preview.status_code == 200
        data = preview.json()
        assert data["intent"] == "ledger_preview"
        assert data["requires_confirmation"] is True
        # Preview stage is only an interpretation; it cannot mutate the ledger.
        assert client.get("/ledger/" + name).status_code == 404

def test_memory_create_list_delete():
    with TestClient(app) as client:
        created = client.post("/memory", json={"category": "preference", "content": "Test memory"})
        assert created.status_code == 200
        memory_id = created.json()["id"]
        assert any(x["id"] == memory_id for x in client.get("/memory").json())
        assert client.delete(f"/memory/{memory_id}").json()["deleted"] is True
