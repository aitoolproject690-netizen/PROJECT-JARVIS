from fastapi import FastAPI, HTTPException, Header, Depends, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from app.config import APP_NAME, API_TOKEN
from app.database import init_db, connection
from app.schemas import CustomerCreate, LedgerEntryCreate, CommandRequest, ConfirmEntryRequest, ChatRequest, MemoryCreate
from app.ledger import create_customer, add_entry, get_ledger, daily_summary
from app.assistant import parse_command
from app.llm import chat as llm_chat

app = FastAPI(title=f"{APP_NAME} API", version="0.3.1",
              description="Local-first JARVIS foundation. Financial writes require explicit confirmation.")

def require_auth(request: Request, x_jarvis_token: str | None = Header(default=None)):
    if API_TOKEN:
        if x_jarvis_token != API_TOKEN:
            raise HTTPException(status_code=401, detail="Invalid or missing JARVIS token")
        return True
    # Safe default: without a configured token, data and write APIs are local-only.
    host = request.client.host if request.client else None
    if host not in {"127.0.0.1", "::1", "testclient"}:
        raise HTTPException(status_code=403, detail="Set JARVIS_API_TOKEN before using this API over a network")
    return True

@app.on_event("startup")
def startup():
    init_db()

@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")

@app.get("/sw.js", include_in_schema=False)
def service_worker():
    return FileResponse(Path(__file__).parent / "static" / "sw.js", media_type="application/javascript")

app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

@app.get("/health")
def health():
    return {"ok": True, "service": APP_NAME, "version": "0.3.1"}

@app.post("/customers", dependencies=[Depends(require_auth)])
def post_customer(payload: CustomerCreate):
    return create_customer(payload.name, payload.village, payload.phone)

@app.get("/customers", dependencies=[Depends(require_auth)])
def list_customers():
    with connection() as db:
        rows = db.execute("SELECT id,name,village,phone,created_at FROM customers ORDER BY name COLLATE NOCASE").fetchall()
        return [dict(r) for r in rows]

@app.get("/ledger/{customer_name}", dependencies=[Depends(require_auth)])
def customer_ledger(customer_name: str):
    result = get_ledger(customer_name)
    if result is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return result

@app.post("/ledger/entries", dependencies=[Depends(require_auth)])
def post_ledger_entry(payload: LedgerEntryCreate):
    return add_entry(payload.customer_name, payload.amount_rupees, payload.entry_type, payload.note)

@app.get("/reports/daily", dependencies=[Depends(require_auth)])
def report_daily():
    return daily_summary()

@app.post("/assistant/command", dependencies=[Depends(require_auth)])
def command(payload: CommandRequest):
    return parse_command(payload.text)

@app.post("/assistant/chat", dependencies=[Depends(require_auth)])
async def assistant_chat(payload: ChatRequest):
    return {"reply": await llm_chat(payload.message)}

@app.post("/assistant/confirm-ledger", dependencies=[Depends(require_auth)])
def confirm_ledger(payload: ConfirmEntryRequest):
    return add_entry(payload.customer_name, payload.amount_rupees, payload.entry_type, payload.note)

@app.get("/memory", dependencies=[Depends(require_auth)])
def list_memory():
    with connection() as db:
        rows = db.execute("SELECT id,category,content,created_at FROM memories ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

@app.post("/memory", dependencies=[Depends(require_auth)])
def save_memory(payload: MemoryCreate):
    with connection() as db:
        cur = db.execute("INSERT INTO memories(category,content) VALUES(?,?)", (payload.category, payload.content.strip()))
        row = db.execute("SELECT id,category,content,created_at FROM memories WHERE id=?", (cur.lastrowid,)).fetchone()
        return dict(row)

@app.delete("/memory/{memory_id}", dependencies=[Depends(require_auth)])
def delete_memory(memory_id: int):
    with connection() as db:
        cur = db.execute("DELETE FROM memories WHERE id=?", (memory_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Memory not found")
    return {"deleted": True, "id": memory_id}
