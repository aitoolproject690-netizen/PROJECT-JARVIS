from decimal import Decimal, ROUND_HALF_UP
from app.database import connection

def rupees_to_paise(amount: Decimal) -> int:
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

def create_customer(name: str, village: str = "", phone: str = ""):
    clean = name.strip()
    with connection() as db:
        db.execute(
            "INSERT INTO customers(name,village,phone) VALUES(?,?,?) "
            "ON CONFLICT(name) DO UPDATE SET village=excluded.village, phone=excluded.phone",
            (clean, village.strip(), phone.strip()),
        )
        row = db.execute("SELECT id,name,village,phone FROM customers WHERE name=?", (clean,)).fetchone()
        return dict(row)

def add_entry(customer_name: str, amount_rupees: Decimal, entry_type: str, note: str = ""):
    clean = customer_name.strip()
    paise = rupees_to_paise(amount_rupees)
    if paise <= 0:
        raise ValueError("Amount must be at least ₹0.01")
    with connection() as db:
        row = db.execute("SELECT id FROM customers WHERE name=?", (clean,)).fetchone()
        if row is None:
            db.execute("INSERT INTO customers(name) VALUES(?)", (clean,))
            row = db.execute("SELECT id FROM customers WHERE name=?", (clean,)).fetchone()
        db.execute(
            "INSERT INTO ledger_entries(customer_id,amount_paise,entry_type,note) VALUES(?,?,?,?)",
            (row["id"], paise, entry_type, note.strip()),
        )
    return get_ledger(clean)

def get_ledger(customer_name: str):
    with connection() as db:
        customer = db.execute(
            "SELECT id,name,village,phone FROM customers WHERE name=?", (customer_name.strip(),)
        ).fetchone()
        if customer is None:
            return None
        rows = db.execute(
            "SELECT id,amount_paise,entry_type,note,created_at FROM ledger_entries "
            "WHERE customer_id=? ORDER BY id", (customer["id"],)
        ).fetchall()
        balance = sum(r["amount_paise"] if r["entry_type"] == "credit" else -r["amount_paise"] for r in rows)
        return {
            "customer": dict(customer),
            "entries": [dict(r) for r in rows],
            "total_credit_rupees": round(sum(r["amount_paise"] for r in rows if r["entry_type"] == "credit") / 100, 2),
            "total_paid_rupees": round(sum(r["amount_paise"] for r in rows if r["entry_type"] == "payment") / 100, 2),
            "balance_rupees": round(balance / 100, 2),
        }

def daily_summary():
    with connection() as db:
        rows = db.execute("""
          SELECT date(created_at) AS day,
          SUM(CASE WHEN entry_type='credit' THEN amount_paise ELSE 0 END) AS credit,
          SUM(CASE WHEN entry_type='payment' THEN amount_paise ELSE 0 END) AS paid
          FROM ledger_entries GROUP BY date(created_at) ORDER BY day DESC LIMIT 30
        """).fetchall()
        return [{"date": r["day"], "credit_rupees": round(r["credit"] / 100, 2),
                 "paid_rupees": round(r["paid"] / 100, 2)} for r in rows]
