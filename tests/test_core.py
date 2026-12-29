import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import app.database as database
from app.main import JarvisHTTPServer, JarvisHandler

class JarvisApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.original_db_path = database.DB_PATH
        database.DB_PATH = Path(cls.temp_dir.name) / "tests.sqlite3"
        database.init_db()
        cls.server = JarvisHTTPServer(("127.0.0.1", 0), JarvisHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        database.DB_PATH = cls.original_db_path
        cls.temp_dir.cleanup()

    def request(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = Request(
            self.base + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"} if body is not None else {},
        )
        with urlopen(req, timeout=5) as response:
            raw = response.read()
            content_type = response.headers.get("Content-Type", "")
        return json.loads(raw.decode()) if "json" in content_type else raw.decode()

    def test_health_and_home(self):
        self.assertTrue(self.request("GET", "/health")["ok"])
        self.assertIn("JARVIS", self.request("GET", "/"))

    def test_ledger_credit_payment_and_balance(self):
        name = "Test Customer Ledger"
        self.request("POST", "/customers", {"name": name, "village": "Test"})
        self.request("POST", "/ledger/entries", {
            "customer_name": name, "amount_rupees": "100.00",
            "entry_type": "credit", "note": "test credit"
        })
        result = self.request("POST", "/ledger/entries", {
            "customer_name": name, "amount_rupees": "25.00",
            "entry_type": "payment", "note": "test payment"
        })
        self.assertEqual(result["balance_rupees"], 75.0)
        self.assertEqual(result["total_credit_rupees"], 100.0)
        self.assertEqual(result["total_paid_rupees"], 25.0)

    def test_command_preview_does_not_write_until_confirmation(self):
        name = "Preview Only Customer"
        preview = self.request("POST", "/assistant/command", {
            "text": f"{name} ke naam 200 rupaye udhaar likho"
        })
        self.assertEqual(preview["intent"], "ledger_preview")
        with self.assertRaises(HTTPError) as exc:
            urlopen(self.base + "/ledger/" + name.replace(" ", "%20"), timeout=5)
        self.assertEqual(exc.exception.code, 404)
        result = self.request("POST", "/assistant/confirm-ledger", {
            "customer_name": preview["customer_name"],
            "amount_rupees": preview["amount_rupees"],
            "entry_type": preview["entry_type"],
        })
        self.assertEqual(result["balance_rupees"], 200.0)

    def test_clear_conversation_context(self):
        result = self.request("POST", "/assistant/conversation/clear", {})
        self.assertTrue(result["cleared"])
        self.assertEqual(result["storage"], "memory_only")

    def test_memory_create_list_delete(self):
        created = self.request("POST", "/memory", {"category": "preference", "content": "Test memory"})
        memories = self.request("GET", "/memory")
        self.assertTrue(any(item["id"] == created["id"] for item in memories))
        deleted = self.request("DELETE", f"/memory/{created['id']}")
        self.assertTrue(deleted["deleted"])

    def test_phone_commands_route_to_native_device_actions(self):
        flashlight = self.request("POST", "/assistant/command", {
            "text": "phone ka flashlight on kar"
        })
        self.assertEqual(flashlight["intent"], "device_action")
        self.assertEqual(flashlight["action"], "set_flashlight")
        self.assertTrue(flashlight["arguments"]["enabled"])

        youtube = self.request("POST", "/assistant/command", {
            "text": "YouTube par cartoon laga"
        })
        self.assertEqual(youtube["action"], "play_youtube")
        self.assertEqual(youtube["arguments"]["query"], "cartoon")

    def test_banking_commands_are_blocked_before_ai(self):
        result = self.request("POST", "/assistant/command", {
            "text": "UPI balance check karo"
        })
        self.assertEqual(result["intent"], "chat")
        self.assertIn("Banking", result["message"])

if __name__ == "__main__":
    unittest.main()
