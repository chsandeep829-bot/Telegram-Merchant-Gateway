"""TMG sandbox API. No real payments or money movement are supported."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

DB_PATH = os.getenv("TMG_DB_PATH", "tmg_sandbox.db")
app = FastAPI(
    title="Telegram Merchant Gateway — Sandbox",
    version="0.1.0",
    description="Sandbox-only merchant API. Simulated statuses never represent money movement.",
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True) if Path(DB_PATH).parent != Path(".") else None
    with connect() as db:
        db.executescript("""
        PRAGMA foreign_keys = ON;
        CREATE TABLE IF NOT EXISTS merchants (
            id TEXT PRIMARY KEY,
            telegram_user_id TEXT UNIQUE NOT NULL,
            display_name TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS credentials (
            id TEXT PRIMARY KEY,
            merchant_id TEXT NOT NULL REFERENCES merchants(id),
            api_key TEXT UNIQUE NOT NULL,
            secret_hash TEXT NOT NULL,
            revoked_at TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY,
            merchant_id TEXT NOT NULL REFERENCES merchants(id),
            merchant_order_id TEXT NOT NULL,
            amount_minor INTEGER NOT NULL,
            currency TEXT NOT NULL,
            description TEXT,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(merchant_id, merchant_order_id)
        );
        CREATE TABLE IF NOT EXISTS events (
            id TEXT PRIMARY KEY,
            merchant_id TEXT NOT NULL REFERENCES merchants(id),
            order_id TEXT NOT NULL REFERENCES orders(id),
            event_type TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_events_merchant_created
            ON events(merchant_id, created_at DESC);
        """)


def register_merchant(telegram_user_id: str, display_name: str) -> str:
    init_db()
    merchant_id = "mer_" + uuid.uuid4().hex[:20]
    with connect() as db:
        db.execute(
            "INSERT OR IGNORE INTO merchants(id, telegram_user_id, display_name, created_at) VALUES(?,?,?,?)",
            (merchant_id, str(telegram_user_id), display_name[:100], now_iso()),
        )
        row = db.execute(
            "SELECT id FROM merchants WHERE telegram_user_id=?", (str(telegram_user_id),)
        ).fetchone()
        return str(row["id"])


def merchant_for_telegram(telegram_user_id: str):
    init_db()
    with connect() as db:
        return db.execute(
            "SELECT * FROM merchants WHERE telegram_user_id=?", (str(telegram_user_id),)
        ).fetchone()


def issue_credentials(merchant_id: str) -> tuple[str, str]:
    """Create a sandbox credential pair. The secret is returned only once."""
    init_db()
    api_key = "tmg_test_" + secrets.token_urlsafe(18)
    api_secret = "tmg_secret_test_" + secrets.token_urlsafe(32)
    secret_hash = hashlib.sha256(api_secret.encode()).hexdigest()
    with connect() as db:
        db.execute(
            "UPDATE credentials SET revoked_at=? WHERE merchant_id=? AND revoked_at IS NULL",
            (now_iso(), merchant_id),
        )
        db.execute(
            "INSERT INTO credentials(id, merchant_id, api_key, secret_hash, created_at) VALUES(?,?,?,?,?)",
            ("cred_" + uuid.uuid4().hex, merchant_id, api_key, secret_hash, now_iso()),
        )
    return api_key, api_secret


def revoke_credentials(merchant_id: str) -> None:
    init_db()
    with connect() as db:
        db.execute(
            "UPDATE credentials SET revoked_at=? WHERE merchant_id=? AND revoked_at IS NULL",
            (now_iso(), merchant_id),
        )


def authenticate(api_key: str | None, api_secret: str | None):
    if not api_key or not api_secret:
        raise HTTPException(status_code=401, detail="Missing sandbox credentials")
    supplied_hash = hashlib.sha256(api_secret.encode()).hexdigest()
    init_db()
    with connect() as db:
        row = db.execute(
            """SELECT c.*, m.display_name FROM credentials c
               JOIN merchants m ON m.id=c.merchant_id
               WHERE c.api_key=? AND c.revoked_at IS NULL""",
            (api_key,),
        ).fetchone()
    if row is None or not hmac.compare_digest(row["secret_hash"], supplied_hash):
        raise HTTPException(status_code=401, detail="Invalid sandbox credentials")
    return row


def merchant_auth(
    x_tmg_api_key: str | None = Header(default=None),
    x_tmg_api_secret: str | None = Header(default=None),
):
    return authenticate(x_tmg_api_key, x_tmg_api_secret)


class CreateOrder(BaseModel):
    amount_minor: int = Field(gt=0, le=100_000_000)
    currency: str = Field(default="INR", min_length=3, max_length=3, pattern="^[A-Z]{3}$")
    merchant_order_id: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=200)


def order_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {key: row[key] for key in row.keys()}


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/")
def root():
    return {"name": "Telegram Merchant Gateway", "mode": "sandbox", "status": "running"}


@app.get("/health")
def health():
    return {"ok": True, "mode": "sandbox"}


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    page = Path(__file__).with_name("dashboard.html")
    return HTMLResponse(page.read_text(encoding="utf-8"))


@app.post("/v1/orders", status_code=201)
def create_order(payload: CreateOrder, merchant=Depends(merchant_auth)):
    order_id = "ord_test_" + uuid.uuid4().hex[:20]
    timestamp = now_iso()
    try:
        with connect() as db:
            db.execute(
                """INSERT INTO orders
                (id, merchant_id, merchant_order_id, amount_minor, currency, description, status, created_at, updated_at)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (order_id, merchant["merchant_id"], payload.merchant_order_id,
                 payload.amount_minor, payload.currency, payload.description,
                 "pending", timestamp, timestamp),
            )
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="merchant_order_id already exists")
    return {
        "id": order_id,
        "merchant_order_id": payload.merchant_order_id,
        "amount_minor": payload.amount_minor,
        "currency": payload.currency,
        "status": "pending",
        "mode": "sandbox",
        "created_at": timestamp,
    }


@app.get("/v1/orders")
def list_orders(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    merchant=Depends(merchant_auth),
):
    """List only the authenticated merchant's sandbox orders."""
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM orders WHERE merchant_id=? ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (merchant["merchant_id"], limit, offset),
        ).fetchall()
        total = db.execute(
            "SELECT COUNT(*) AS count FROM orders WHERE merchant_id=?",
            (merchant["merchant_id"],),
        ).fetchone()["count"]
    return {
        "items": [{**order_dict(row), "mode": "sandbox"} for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
        "mode": "sandbox",
    }


@app.get("/v1/orders/{order_id}")
def get_order(order_id: str, merchant=Depends(merchant_auth)):
    with connect() as db:
        row = db.execute(
            "SELECT * FROM orders WHERE id=? AND merchant_id=?",
            (order_id, merchant["merchant_id"]),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Order not found")
    result = order_dict(row)
    result["mode"] = "sandbox"
    return result


@app.post("/sandbox/orders/{order_id}/simulate")
def simulate_order(
    order_id: str,
    status: str,
    request: Request,
    merchant=Depends(merchant_auth),
):
    """Development-only state simulator. No payment is attempted."""
    if os.getenv("TMG_ENABLE_SIMULATOR", "true").lower() != "true":
        raise HTTPException(status_code=404, detail="Not found")
    if status not in {"succeeded", "failed", "pending"}:
        raise HTTPException(status_code=400, detail="status must be succeeded, failed, or pending")
    with connect() as db:
        row = db.execute(
            "SELECT * FROM orders WHERE id=? AND merchant_id=?",
            (order_id, merchant["merchant_id"]),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Order not found")
        db.execute(
            "UPDATE orders SET status=?, updated_at=? WHERE id=?",
            (status, now_iso(), order_id),
        )
    event = {
        "id": "evt_test_" + uuid.uuid4().hex[:20],
        "type": "order." + status,
        "created_at": now_iso(),
        "mode": "sandbox",
        "data": {
            "order_id": order_id,
            "merchant_order_id": row["merchant_order_id"],
            "status": status,
            "amount_minor": row["amount_minor"],
            "currency": row["currency"],
        },
    }
    # Persist only a sandbox event. It remains unsigned and is never delivered.
    with connect() as db:
        db.execute(
            """INSERT INTO events(id, merchant_id, order_id, event_type, payload_json, created_at)
               VALUES(?,?,?,?,?,?)""",
            (event["id"], merchant["merchant_id"], order_id, event["type"],
             json.dumps(event, separators=(",", ":")), event["created_at"]),
        )
    return {"event": event, "signature": None,
            "note": "Simulated test event only; no webhook was sent and no money moved."}


@app.get("/v1/events")
def list_events(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    merchant=Depends(merchant_auth),
):
    """List only the authenticated merchant's unsigned sandbox events."""
    with connect() as db:
        rows = db.execute(
            """SELECT id, order_id, event_type, payload_json, created_at
               FROM events WHERE merchant_id=?
               ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?""",
            (merchant["merchant_id"], limit, offset),
        ).fetchall()
        total = db.execute(
            "SELECT COUNT(*) AS count FROM events WHERE merchant_id=?",
            (merchant["merchant_id"],),
        ).fetchone()["count"]
    return {
        "items": [
            {"id": row["id"], "order_id": row["order_id"],
             "type": row["event_type"], "event": json.loads(row["payload_json"]),
             "created_at": row["created_at"], "signature": None,
             "mode": "sandbox"}
            for row in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
        "mode": "sandbox",
        "note": "Events are simulated, unsigned, and not delivered to webhook URLs.",
    }
