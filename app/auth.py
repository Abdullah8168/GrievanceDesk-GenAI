"""Staff authentication (signed session cookie) and role-based visibility rules.

Roles:
  admin              - system administrator, sees everything
  complaint_office   - triage/review queue, all NON-sensitive complaints, reassignment, corrections
  dept_handler       - only complaints of their own department (or where they are CC'd)
  sensitive_officer  - only sensitive (confidential) complaints
"""
import base64
import hashlib
import hmac
import os
import time

from fastapi import HTTPException, Request

from . import config, db

COOKIE = "gd_session"
SESSION_SECONDS = 12 * 3600


def hash_pw(pw: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 120_000)
    return base64.b64encode(salt).decode() + "$" + base64.b64encode(dk).decode()


def check_pw(pw: str, stored: str) -> bool:
    try:
        salt_b64, _ = stored.split("$", 1)
        return hmac.compare_digest(hash_pw(pw, base64.b64decode(salt_b64)), stored)
    except ValueError:
        return False


def demo_password(username: str) -> str:
    """Password of a seeded demo account: DEMO_PASSWORD when set, otherwise "<username>123" (local use only)."""
    return config.DEMO_PASSWORD or f"{username}123"


def seed_users() -> None:
    """Demo accounts. Set DEMO_PASSWORD for any publicly reachable deployment."""
    if db.one("SELECT COUNT(*) n FROM users")["n"]:
        return
    users = [("admin", "admin", None), ("office", "complaint_office", None),
             ("officer", "sensitive_officer", config.SENSITIVE_DEPARTMENT)]
    users += [(k, "dept_handler", k) for k in config.departments() if k != config.SENSITIVE_DEPARTMENT]
    for u, role, dept in users:
        db.execute("INSERT INTO users (username, pw_hash, role, department, email) VALUES (?,?,?,?,?)",
                   (u, hash_pw(demo_password(u)), role, dept, ""))


def _sign(payload: str) -> str:
    return hmac.new(config.SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()


def make_cookie(username: str) -> str:
    payload = f"{username}|{int(time.time()) + SESSION_SECONDS}"
    return base64.urlsafe_b64encode(f"{payload}|{_sign(payload)}".encode()).decode()


def login(username: str, password: str) -> str | None:
    u = db.one("SELECT * FROM users WHERE username = ?", (username,))
    return make_cookie(username) if u and check_pw(password, u["pw_hash"]) else None


def current_user(request: Request) -> dict | None:
    raw = request.cookies.get(COOKIE)
    if not raw:
        return None
    try:
        username, exp, sig = base64.urlsafe_b64decode(raw.encode()).decode().rsplit("|", 2)
    except (ValueError, UnicodeDecodeError):
        return None
    if not hmac.compare_digest(sig, _sign(f"{username}|{exp}")) or int(exp) < time.time():
        return None
    u = db.one("SELECT username, role, department, email FROM users WHERE username = ?", (username,))
    return u


def require_user(request: Request) -> dict:
    u = current_user(request)
    if not u:
        raise HTTPException(status_code=303, headers={"Location": "/login"})
    return u


# ---------------------------------------------------------------- visibility
def visibility_sql(user: dict) -> tuple[str, tuple]:
    """SQL WHERE clause restricting which complaints a user may see."""
    role = user["role"]
    if role == "admin":
        return "1=1", ()
    if role == "sensitive_officer":
        return "sensitive = 1", ()
    if role == "complaint_office":
        return "sensitive = 0", ()
    if role == "dept_handler":
        return ("sensitive = 0 AND (department = ? OR cc_departments LIKE ?)",
                (user["department"], f'%"{user["department"]}"%'))
    return "0=1", ()


def can_view(user: dict, c: dict) -> bool:
    role = user["role"]
    if role == "admin":
        return True
    if c["sensitive"]:
        return role == "sensitive_officer"
    if role == "complaint_office":
        return True
    if role == "dept_handler":
        return c["department"] == user["department"] or user["department"] in (c["cc_departments"] or [])
    return False
