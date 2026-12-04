"""TMG sandbox API. No real payments or money movement are supported."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import uuid
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

import boto3
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

DATABASE_URL = os.getenv("TURSO_DATABASE_URL", "").strip()
DATABASE_AUTH_TOKEN = os.getenv("TURSO_AUTH_TOKEN", "").strip()
DB_PATH = os.getenv("TMG_DB_PATH", "tmg_sandbox.db")
MAX_SANDBOX_FILE_BYTES = 5 * 1024 * 1024
ALLOWED_FILE_TYPES = {"application/pdf", "image/png", "image/jpeg", "text/plain"}

app = FastAPI(
    title="Telegram Merchant Gateway — Sandbox",
    version="0.2.0",
    description="Sandbox-only merchant API. Simulated statuses never represent money movement.",
)


class ResultCursor:
    """Normalize SQLite/libSQL tuple rows into mapping-like dictionaries."""
    def __init__(self, cursor):
        self.cursor = cursor
        self.columns = [item[0] for item in (cursor.description or [])]

    def _row(self, row):
        return dict(zip(self.columns, tuple(row))) if row is not None else None

    def fetchone(self):
        return self._row(self.cursor.fetchone())

    def fetchall(self):
        return [self._row(row) for row in self.cursor.fetchall()]


class DatabaseConnection:
    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql, params=()):
        return ResultCursor(self.raw.execute(sql, params))

    def executescript(self, script):
        for statement in script.split(";"):
            if statement.strip():
                self.raw.execute(statement)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is None:
                self.raw.commit()
            else:
                self.raw.rollback()
        finally:
            close = getattr(self.raw, "close", None)
            if close:
                close()
        return False


def connect() -> DatabaseConnection:
    if DATABASE_URL:
        if not DATABASE_AUTH_TOKEN:
            raise RuntimeError("TURSO_AUTH_TOKEN is required when TURSO_DATABASE_URL is set")
        import libsql
        raw = libsql.connect(database=DATABASE_URL, auth_token=DATABASE_AUTH_TOKEN)
    else:
        raw = sqlite3.connect(DB_PATH)
    return DatabaseConnection(raw)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_db() -> None:
    if not DATABASE_URL and Path(DB_PATH).parent != Path("."):
        Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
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
        CREATE TABLE IF NOT EXISTS sandbox_files (
            id TEXT PRIMARY KEY,
            merchant_id TEXT NOT NULL REFERENCES merchants(id),
            object_key TEXT UNIQUE NOT NULL,
            filename TEXT NOT NULL,
            content_type TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_sandbox_files_merchant_created
            ON sandbox_files(merchant_id, created_at DESC);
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


def order_dict(row: dict[str, Any]) -> dict[str, Any]:
    return dict(row)


def b2_client():
    required = ("B2_ENDPOINT", "B2_REGION", "B2_BUCKET_NAME", "B2_KEY_ID", "B2_APPLICATION_KEY")
    if not all(os.getenv(name, "").strip() for name in required):
        raise HTTPException(status_code=503, detail="Sandbox file storage is not configured")
    return boto3.client(
        "s3",
        endpoint_url=os.environ["B2_ENDPOINT"],
        aws_access_key_id=os.environ["B2_KEY_ID"],
        aws_secret_access_key=os.environ["B2_APPLICATION_KEY"],
        region_name=os.environ["B2_REGION"],
    )


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/")
def root():
    return {"name": "Telegram Merchant Gateway", "mode": "sandbox", "status": "running",
            "database": "turso" if DATABASE_URL else "local-sqlite"}


@app.get("/health")
def health():
    return {"ok": True, "mode": "sandbox", "database": "turso" if DATABASE_URL else "local-sqlite"}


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
    except Exception as exc:
        if "unique constraint" in str(exc).lower():
            raise HTTPException(status_code=409, detail="merchant_order_id already exists")
        raise
    return {
        "id": order_id, "merchant_order_id": payload.merchant_order_id,
        "amount_minor": payload.amount_minor, "currency": payload.currency,
        "status": "pending", "mode": "sandbox", "created_at": timestamp,
    }


@app.get("/v1/orders")
def list_orders(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    merchant=Depends(merchant_auth),
):
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM orders WHERE merchant_id=? ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (merchant["merchant_id"], limit, offset),
        ).fetchall()
        total = db.execute(
            "SELECT COUNT(*) AS count FROM orders WHERE merchant_id=?",
            (merchant["merchant_id"],),
        ).fetchone()["count"]
    return {"items": [{**order_dict(row), "mode": "sandbox"} for row in rows],
            "total": total, "limit": limit, "offset": offset, "mode": "sandbox"}


@app.get("/v1/orders/{order_id}")
def get_order(order_id: str, merchant=Depends(merchant_auth)):
    with connect() as db:
        row = db.execute(
            "SELECT * FROM orders WHERE id=? AND merchant_id=?",
            (order_id, merchant["merchant_id"]),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return {**order_dict(row), "mode": "sandbox"}


@app.post("/sandbox/orders/{order_id}/simulate")
def simulate_order(order_id: str, status: str, merchant=Depends(merchant_auth)):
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
        db.execute("UPDATE orders SET status=?, updated_at=? WHERE id=?",
                   (status, now_iso(), order_id))
        event = {
            "id": "evt_test_" + uuid.uuid4().hex[:20], "type": "order." + status,
            "created_at": now_iso(), "mode": "sandbox",
            "data": {"order_id": order_id, "merchant_order_id": row["merchant_order_id"],
                     "status": status, "amount_minor": row["amount_minor"],
                     "currency": row["currency"]},
        }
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
    with connect() as db:
        rows = db.execute(
            """SELECT id, order_id, event_type, payload_json, created_at
               FROM events WHERE merchant_id=?
               ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?""",
            (merchant["merchant_id"], limit, offset),
        ).fetchall()
        total = db.execute("SELECT COUNT(*) AS count FROM events WHERE merchant_id=?",
                           (merchant["merchant_id"],)).fetchone()["count"]
    return {
        "items": [{"id": row["id"], "order_id": row["order_id"], "type": row["event_type"],
                   "event": json.loads(row["payload_json"]), "created_at": row["created_at"],
                   "signature": None, "mode": "sandbox"} for row in rows],
        "total": total, "limit": limit, "offset": offset, "mode": "sandbox",
        "note": "Events are simulated, unsigned, and not delivered to webhook URLs.",
    }


@app.post("/v1/sandbox/files", status_code=201)
def upload_sandbox_file(file: UploadFile = File(...), merchant=Depends(merchant_auth)):
    """Upload a small non-payment test asset to the merchant's private B2 bucket."""
    content_type = (file.content_type or "application/octet-stream").lower()
    if content_type not in ALLOWED_FILE_TYPES:
        raise HTTPException(status_code=415, detail="Only PDF, PNG, JPEG, and plain-text test files are allowed")
    content = file.file.read(MAX_SANDBOX_FILE_BYTES + 1)
    if not content or len(content) > MAX_SANDBOX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="File must be between 1 byte and 5 MB")
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(file.filename or "upload.bin").name)[:100]
    file_id = "file_test_" + uuid.uuid4().hex[:20]
    object_key = f"sandbox/{merchant['merchant_id']}/{file_id}-{safe_name}"
    client = b2_client()
    try:
        client.upload_fileobj(BytesIO(content), os.environ["B2_BUCKET_NAME"], object_key,
                              ExtraArgs={"ContentType": content_type})
    except Exception:
        raise HTTPException(status_code=502, detail="Could not store the test file in B2")
    created_at = now_iso()
    with connect() as db:
        db.execute(
            """INSERT INTO sandbox_files(id, merchant_id, object_key, filename, content_type, size_bytes, created_at)
               VALUES(?,?,?,?,?,?,?)""",
            (file_id, merchant["merchant_id"], object_key, safe_name, content_type, len(content), created_at),
        )
    return {"id": file_id, "filename": safe_name, "content_type": content_type,
            "size_bytes": len(content), "mode": "sandbox", "created_at": created_at}


@app.get("/v1/sandbox/files")
def list_sandbox_files(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    merchant=Depends(merchant_auth),
):
    with connect() as db:
        rows = db.execute(
            """SELECT id, filename, content_type, size_bytes, created_at
               FROM sandbox_files WHERE merchant_id=?
               ORDER BY created_at DESC LIMIT ? OFFSET ?""",
            (merchant["merchant_id"], limit, offset),
        ).fetchall()
        total = db.execute("SELECT COUNT(*) AS count FROM sandbox_files WHERE merchant_id=?",
                           (merchant["merchant_id"],)).fetchone()["count"]
    return {"items": rows, "total": total, "limit": limit, "offset": offset, "mode": "sandbox"}
