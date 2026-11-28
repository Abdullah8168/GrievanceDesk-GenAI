"""SQLite storage (PostgreSQL + pgvector planned for deployment in Assignment 4)."""
import json
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any

from . import config

_lock = threading.RLock()

JSON_FIELDS = {"secondary_categories", "required_missing", "asked_fields", "cc_departments", "draft_sources",
               "draft_flags", "extracted"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL, updated_at TEXT,
    source TEXT NOT NULL, sender_name TEXT, sender_email TEXT,
    text TEXT NOT NULL,                 -- original complaint
    full_text TEXT,                     -- original + information added later by the complainant
    tracking_token TEXT UNIQUE,
    status TEXT NOT NULL,
    -- AI triage
    language TEXT, category TEXT, secondary_categories TEXT, urgency TEXT, location TEXT, extracted TEXT,
    summary TEXT, sensitive INTEGER DEFAULT 0, sensitivity_reason TEXT, injection_flag INTEGER DEFAULT 0,
    llm_confidence REAL, keyword_category TEXT, confidence REAL,
    triage_method TEXT, triage_model TEXT, triage_latency_ms INTEGER,
    -- clarification
    required_missing TEXT, asked_fields TEXT, info_requests INTEGER DEFAULT 0,
    -- routing
    recommended_department TEXT, department TEXT, cc_departments TEXT, route_mode TEXT, review_reason TEXT,
    routing_method TEXT, issue_id INTEGER,
    -- SLA
    sla_calendar TEXT, sla_hours REAL, sla_start TEXT, sla_due TEXT, sla_level INTEGER DEFAULT 0,
    sla_paused_remaining REAL, dept_assigned_at TEXT, dept_response_due TEXT, first_response_at TEXT,
    -- resolution
    resolved_at TEXT, closed_at TEXT, reopen_count INTEGER DEFAULT 0,
    draft_reply TEXT, draft_sources TEXT, draft_flags TEXT, reference_approved INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, title TEXT, category TEXT, location TEXT,
    department TEXT, status TEXT DEFAULT 'OPEN'
);
CREATE TABLE IF NOT EXISTS links (
    id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, a_id INTEGER, b_id INTEGER,
    type TEXT, score REAL, reason TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, complaint_id INTEGER, ts TEXT, direction TEXT, channel TEXT,
    sender TEXT, recipient TEXT, subject TEXT, body TEXT, message_id TEXT, in_reply_to TEXT,
    public INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT, complaint_id INTEGER, ts TEXT NOT NULL, actor TEXT NOT NULL,
    action TEXT NOT NULL, detail TEXT, public INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS corrections (
    id INTEGER PRIMARY KEY AUTOINCREMENT, complaint_id INTEGER, ts TEXT, username TEXT, field TEXT,
    ai_value TEXT, new_value TEXT
);
CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY, pw_hash TEXT, role TEXT, department TEXT, email TEXT
);
CREATE TABLE IF NOT EXISTS attachments (
    id INTEGER PRIMARY KEY AUTOINCREMENT, complaint_id INTEGER, ts TEXT, filename TEXT, path TEXT,
    content_type TEXT, size INTEGER
);
CREATE TABLE IF NOT EXISTS embeddings (complaint_id INTEGER PRIMARY KEY, vector TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rate_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, key TEXT);
CREATE INDEX IF NOT EXISTS idx_c_status ON complaints(status);
CREATE INDEX IF NOT EXISTS idx_audit_c ON audit(complaint_id);
CREATE INDEX IF NOT EXISTS idx_msg_c ON messages(complaint_id);
CREATE INDEX IF NOT EXISTS idx_msg_mid ON messages(message_id);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


from contextlib import closing


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DB_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _lock, closing(connect()) as conn:
        conn.executescript(SCHEMA)
        conn.commit()


def execute(sql: str, params: tuple = ()) -> int:
    with _lock, closing(connect()) as conn:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid


def query(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    with closing(connect()) as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def one(sql: str, params: tuple = ()) -> dict[str, Any] | None:
    rows = query(sql, params)
    return rows[0] if rows else None


def _decode(c: dict) -> dict:
    for k in JSON_FIELDS:
        if k in c:
            try:
                c[k] = json.loads(c[k]) if c[k] else ([] if k != "extracted" else {})
            except (TypeError, json.JSONDecodeError):
                c[k] = [] if k != "extracted" else {}
    return c


def get_complaint(cid: int) -> dict[str, Any] | None:
    c = one("SELECT * FROM complaints WHERE id = ?", (cid,))
    return _decode(c) if c else None


def get_by_token(token: str) -> dict[str, Any] | None:
    c = one("SELECT * FROM complaints WHERE tracking_token = ?", (token,))
    return _decode(c) if c else None


def list_complaints(where: str = "1=1", params: tuple = (), order: str = "id DESC", limit: int = 500) -> list[dict]:
    return [_decode(c) for c in query(f"SELECT * FROM complaints WHERE {where} ORDER BY {order} LIMIT {limit}", params)]


def update_complaint(cid: int, **fields: Any) -> None:
    for k in list(fields):
        if k in JSON_FIELDS and not isinstance(fields[k], str) and fields[k] is not None:
            fields[k] = json.dumps(fields[k], ensure_ascii=False)
    fields["updated_at"] = now_iso()
    cols = ", ".join(f"{k} = ?" for k in fields)
    execute(f"UPDATE complaints SET {cols} WHERE id = ?", (*fields.values(), cid))


def create_complaint(text: str, source: str, sender_name: str = "", sender_email: str = "") -> int:
    import secrets
    ts = now_iso()
    cid = execute(
        "INSERT INTO complaints (created_at, updated_at, source, sender_name, sender_email, text, full_text, "
        "tracking_token, status) VALUES (?,?,?,?,?,?,?,?,?)",
        (ts, ts, source, sender_name, sender_email, text, text, secrets.token_urlsafe(16), "SUBMITTED"))
    audit(cid, "system", "submitted", f"source={source}", public=True)
    return cid


def audit(cid: int | None, actor: str, action: str, detail: str | dict = "", public: bool = False) -> None:
    if isinstance(detail, (dict, list)):
        detail = json.dumps(detail, ensure_ascii=False, default=str)
    execute("INSERT INTO audit (complaint_id, ts, actor, action, detail, public) VALUES (?,?,?,?,?,?)",
            (cid, now_iso(), actor, action, detail, int(public)))


def audit_for(cid: int, public_only: bool = False) -> list[dict[str, Any]]:
    extra = " AND public = 1" if public_only else ""
    return query(f"SELECT * FROM audit WHERE complaint_id = ?{extra} ORDER BY id", (cid,))


def add_message(cid: int, direction: str, channel: str, body: str, sender: str = "", recipient: str = "",
                subject: str = "", message_id: str = "", in_reply_to: str = "", public: bool = True) -> int:
    return execute("INSERT INTO messages (complaint_id, ts, direction, channel, sender, recipient, subject, body, "
                   "message_id, in_reply_to, public) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (cid, now_iso(), direction, channel, sender, recipient, subject, body, message_id, in_reply_to,
                    int(public)))


def messages_for(cid: int, public_only: bool = False) -> list[dict]:
    extra = " AND public = 1" if public_only else ""
    return query(f"SELECT * FROM messages WHERE complaint_id = ?{extra} ORDER BY id", (cid,))


def save_embedding(cid: int, vec: list[float]) -> None:
    execute("INSERT OR REPLACE INTO embeddings (complaint_id, vector) VALUES (?, ?)", (cid, json.dumps(vec)))


def rate_hit(key: str) -> None:
    execute("INSERT INTO rate_log (ts, key) VALUES (?, ?)", (now_iso(), key))


def rate_count(key: str, since_iso: str) -> int:
    return one("SELECT COUNT(*) n FROM rate_log WHERE key = ? AND ts >= ?", (key, since_iso))["n"]
