from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from app.config import APP_NAME, API_TOKEN
from app.database import init_db, connection
from app.schemas import CustomerCreate, LedgerEntryCreate, CommandRequest, ConfirmEntryRequest, MemoryCreate
from app.ledger import create_customer, add_entry, get_ledger, daily_summary
from app.assistant import parse_command

app = FastAPI(title=f"{APP_NAME} API", version="0.2.0",
              description="Local-first JARVIS foundation. Financial writes require an explicit confirmation request.")

def require_auth(x_jarvis_token: str | None = Header(default=None)):
    if API_TOKEN and x_jarvis_token != API_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid or missing JARVIS token")
    return True

@app.on_event("startup")
def startup():
    init_db()

@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")

app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

@app.get("/health")
def health():
    return {"ok": True, "service": APP_NAME, "version": "0.2.0"}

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

@app.post("/assistant/confirm-ledger", dependencies=[Depends(require_auth)])
def confirm_ledger(payload: ConfirmEntryRequest):
    # This is a separate explicit endpoint: the UI must show the preview and ask the user first.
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
