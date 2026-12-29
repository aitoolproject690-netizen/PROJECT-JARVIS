import json
import mimetypes
import secrets
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from app.config import APP_NAME, API_TOKEN, HOST, PORT, GEMINI_API_KEY
from app.database import init_db, connection
from app.ledger import create_customer, add_entry, get_ledger, daily_summary
from app.assistant import parse_command
from app.llm import chat as llm_chat, clear_conversation
from app.gemini import interpret_command, clear_history as clear_gemini_history
from app.planner import make_plan
from app.device_commands import detect_device_command

STATIC_DIR = Path(__file__).parent / "static"

class JarvisHandler(BaseHTTPRequestHandler):
    server_version = "JARVIS/0.5"

    def log_message(self, fmt, *args):
        # Keep the local Termux console readable; request errors are returned as JSON.
        if args and str(args[1] if len(args) > 1 else "").startswith("5"):
            super().log_message(fmt, *args)

    def _send(self, status, body, content_type="application/json; charset=utf-8"):
        payload = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(payload)

    def _json(self, status, value):
        self._send(status, json.dumps(value, ensure_ascii=False, default=str))

    def _read_json(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1_000_000:
                raise ValueError("Invalid request body size")
            value = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(value, dict):
                raise ValueError("JSON body must be an object")
            return value
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid JSON request") from exc

    def _authorized(self):
        if API_TOKEN:
            supplied = self.headers.get("X-JARVIS-Token", "")
            return secrets.compare_digest(supplied, API_TOKEN)
        return self.client_address[0] in {"127.0.0.1", "::1"}

    def _require_auth(self):
        if not self._authorized():
            self._json(401 if API_TOKEN else 403, {
                "detail": "Invalid/missing JARVIS token" if API_TOKEN
                else "Local-only API. Set JARVIS_API_TOKEN before network access."
            })
            return False
        return True

    def _serve_file(self, path, content_type=None):
        try:
            payload = path.read_bytes()
        except OSError:
            self._json(404, {"detail": "File not found"})
            return
        kind = content_type or mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        if kind.startswith("text/") or kind in {"application/javascript", "application/manifest+json"}:
            kind += "; charset=utf-8"
        self._send(200, payload, kind)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in {"/", "/index.html"}:
            return self._serve_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
        if path == "/sw.js":
            return self._serve_file(STATIC_DIR / "sw.js", "application/javascript; charset=utf-8")
        if path.startswith("/static/"):
            relative = unquote(path[len("/static/"):])
            target = (STATIC_DIR / relative).resolve()
            if STATIC_DIR.resolve() not in target.parents:
                return self._json(400, {"detail": "Invalid static path"})
            return self._serve_file(target)
        if path == "/health":
            return self._json(200, {"ok": True, "service": APP_NAME, "version": "0.6.0", "gemini_configured": bool(GEMINI_API_KEY)})
        if not self._require_auth():
            return
        if path == "/customers":
            with connection() as db:
                rows = db.execute(
                    "SELECT id,name,village,phone,created_at FROM customers ORDER BY name COLLATE NOCASE"
                ).fetchall()
            return self._json(200, [dict(row) for row in rows])
        if path.startswith("/ledger/"):
            name = unquote(path[len("/ledger/"):])
            result = get_ledger(name)
            return self._json(200, result) if result is not None else self._json(404, {"detail": "Customer not found"})
        if path == "/reports/daily":
            return self._json(200, daily_summary())
        if path == "/memory":
            with connection() as db:
                rows = db.execute(
                    "SELECT id,category,content,created_at FROM memories ORDER BY id DESC"
                ).fetchall()
            return self._json(200, [dict(row) for row in rows])
        return self._json(404, {"detail": "Route not found"})

    def do_POST(self):
        path = urlsplit(self.path).path
        if not self._require_auth():
            return
        try:
            body = self._read_json()
            if path == "/assistant/conversation/clear":
                clear_conversation()
                clear_gemini_history()
                return self._json(200, {"cleared": True, "storage": "memory_only"})
            if path == "/customers":
                name = str(body.get("name", "")).strip()
                if not name or len(name) > 100:
                    raise ValueError("Customer name is required (max 100 characters)")
                result = create_customer(
                    name, str(body.get("village", ""))[:100], str(body.get("phone", ""))[:20]
                )
                return self._json(200, result)

            if path in {"/ledger/entries", "/assistant/confirm-ledger"}:
                name = str(body.get("customer_name", "")).strip()
                if not name or len(name) > 100:
                    raise ValueError("Customer name is required (max 100 characters)")
                amount = Decimal(str(body.get("amount_rupees", "0")))
                if amount <= 0 or amount > Decimal("1000000") or amount.as_tuple().exponent < -2:
                    raise ValueError("Amount must be between ₹0.01 and ₹10,00,000 with max 2 decimals")
                entry_type = str(body.get("entry_type", ""))
                if entry_type not in {"credit", "payment"}:
                    raise ValueError("entry_type must be credit or payment")
                note = str(body.get("note", ""))[:250]
                return self._json(200, add_entry(name, amount, entry_type, note))

            if path == "/assistant/command":
                text = str(body.get("text", "")).strip()
                if not text or len(text) > 500:
                    raise ValueError("Command must be between 1 and 500 characters")

                # Explicit app-launch and YouTube search requests must work even
                # when Gemini is unavailable or its function-calling response fails.
                device_command = detect_device_command(text)
                if device_command:
                    return self._json(200, device_command)

                legacy = parse_command(text)
                # Preserve deterministic shop-ledger safeguards. Other commands and
                # conversation go through Gemini when a key is configured.
                if legacy.get("intent") in {"show_ledger", "ledger_preview"}:
                    return self._json(200, legacy)
                if GEMINI_API_KEY:
                    plan = make_plan(text)
                    local_tools = {
                        "calculator", "calculation_unrecognized", "shop_feeling",
                        "general_feeling", "shop_advice", "live_search_unavailable",
                        "knowledge",
                    }
                    if plan.get("tool") in local_tools:
                        return self._json(200, {
                            "intent": "chat", "source": "local",
                            "message": llm_chat(text),
                        })
                    return self._json(200, interpret_command(text))
                return self._json(200, legacy)

            if path == "/assistant/chat":
                message = str(body.get("message", "")).strip()
                if not message or len(message) > 4000:
                    raise ValueError("Message must be between 1 and 4000 characters")
                return self._json(200, {"reply": llm_chat(message)})

            if path == "/memory":
                category = str(body.get("category", "note"))[:40]
                content = str(body.get("content", "")).strip()
                if not content or len(content) > 2000:
                    raise ValueError("Memory content is required (max 2000 characters)")
                with connection() as db:
                    cur = db.execute(
                        "INSERT INTO memories(category,content) VALUES(?,?)", (category, content)
                    )
                    row = db.execute(
                        "SELECT id,category,content,created_at FROM memories WHERE id=?", (cur.lastrowid,)
                    ).fetchone()
                return self._json(200, dict(row))

            return self._json(404, {"detail": "Route not found"})
        except (ValueError, InvalidOperation, TypeError) as exc:
            return self._json(400, {"detail": str(exc)})
        except Exception:
            return self._json(500, {"detail": "Internal server error"})

    def do_DELETE(self):
        path = urlsplit(self.path).path
        if not self._require_auth():
            return
        if path.startswith("/memory/"):
            raw_id = path[len("/memory/"):]
            try:
                memory_id = int(raw_id)
            except ValueError:
                return self._json(400, {"detail": "Invalid memory id"})
            with connection() as db:
                cur = db.execute("DELETE FROM memories WHERE id=?", (memory_id,))
                if cur.rowcount == 0:
                    return self._json(404, {"detail": "Memory not found"})
            return self._json(200, {"deleted": True, "id": memory_id})
        return self._json(404, {"detail": "Route not found"})

class JarvisHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

def serve(host=HOST, port=PORT):
    if host not in {"127.0.0.1", "localhost", "::1"} and not API_TOKEN:
        raise RuntimeError("Refusing network bind without JARVIS_API_TOKEN")
    init_db()
    server = JarvisHTTPServer((host, port), JarvisHandler)
    print(f"{APP_NAME} is online at http://{host}:{port}")
    print("Keep this Termux session active while using the JARVIS Android app. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nJARVIS is shutting down...")
    finally:
        server.server_close()

if __name__ == "__main__":
    serve()
