"""SQLite storage for claims and the audit trail."""
import json
import sqlite3
from datetime import datetime, date
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "claims.db"

COLUMNS = ["id", "employee", "submitted_at", "receipt_file", "receipt_hash", "merchant", "receipt_date",
           "amount", "currency", "fx_rate", "amount_sgd", "category", "purpose", "attendees", "has_alcohol",
           "extraction_source", "findings", "status", "approver", "approved_at", "second_approver",
           "second_approved_at", "decision_comment", "paid_at"]


def conn():
    DB_PATH.parent.mkdir(exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute(f"CREATE TABLE IF NOT EXISTS claims ({', '.join(col + (' PRIMARY KEY' if col == 'id' else '') for col in COLUMNS)})")
    c.execute("CREATE TABLE IF NOT EXISTS audit (ts TEXT, claim_id TEXT, actor TEXT, action TEXT, detail TEXT)")
    return c


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(c, claim_id, actor, action, detail="", ts=None):
    c.execute("INSERT INTO audit VALUES (?,?,?,?,?)", (ts or now(), claim_id, actor, action, detail))


def next_id(c):
    n = c.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
    return f"EC-{n + 1:04d}"


def insert_claim(c, claim, ts=None):
    claim = dict(claim)
    claim["findings"] = json.dumps(claim.get("findings", []))
    for k in ("receipt_date",):
        if isinstance(claim.get(k), date):
            claim[k] = claim[k].isoformat()
    claim.setdefault("submitted_at", ts or now())
    cols = [k for k in COLUMNS if k in claim]
    c.execute(f"INSERT INTO claims ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", [claim[k] for k in cols])


def update(c, claim_id, **fields):
    sets = ", ".join(f"{k}=?" for k in fields)
    c.execute(f"UPDATE claims SET {sets} WHERE id=?", [*fields.values(), claim_id])


def all_claims(c):
    rows = [dict(r) for r in c.execute("SELECT * FROM claims ORDER BY id")]
    for r in rows:
        r["findings"] = json.loads(r["findings"] or "[]")
    return rows


def audit_rows(c):
    return [dict(r) for r in c.execute("SELECT * FROM audit ORDER BY ts DESC, rowid DESC")]


def reset(c):
    c.execute("DELETE FROM claims")
    c.execute("DELETE FROM audit")
