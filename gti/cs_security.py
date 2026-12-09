"""Authentication and session primitives for the customer-service portal.

- Passwords: Argon2id (argon2-cffi), never stored in plaintext.
- Session tokens: random 32-byte URL-safe strings handed to the browser in an
  HttpOnly cookie; only an HMAC-SHA256 digest is stored in SQLite.
- CSRF: a per-session random token returned to the SPA in JSON and required in
  the X-CSRF-Token header for state-changing requests.
"""
from __future__ import annotations

from fastapi import HTTPException

import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from . import cs_config, cs_db

_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16)

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")

SESSION_COOKIE_MAX_AGE = lambda s: int(s["session_hours"]) * 3600  # noqa: E731


def now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(dt: datetime) -> str:
    return dt.isoformat()


def parseiso(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


# ---------------------------------------------------------------- passwords
def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        return False


def password_problem(password: str) -> Optional[str]:
    """Return a human-readable reason, or None when acceptable."""
    if len(password) < 10:
        return "密码至少 10 个字符"
    if len(password) > 128:
        return "密码不能超过 128 个字符"
    classes = 0
    for pattern in (r"[a-z]", r"[A-Z]", r"[0-9]", r"[^A-Za-z0-9]"):
        if re.search(pattern, password):
            classes += 1
    if classes < 3:
        return "密码需包含大写、小写、数字、符号中的至少三类"
    if password.lower() in {"password12", "1234567890", "qwertyuiop", "demo123456"}:
        return "密码过于常见"
    return None


def valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email or "")) and len(email) <= 160


# ------------------------------------------------------------------- tokens
def new_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def token_digest(token: str) -> str:
    key = cs_config.settings()["secret_key"].encode("utf-8")
    return hmac.new(key, token.encode("utf-8"), hashlib.sha256).hexdigest()


def constant_equal(a: str, b: str) -> bool:
    return hmac.compare_digest((a or "").encode("utf-8"), (b or "").encode("utf-8"))


# ----------------------------------------------------------------- sessions
def create_session(con, customer_id: int, ip: str, user_agent: str) -> Dict[str, Any]:
    s = cs_config.settings()
    token = new_token()
    csrf = new_token(24)
    created = now()
    expires = created + timedelta(hours=int(s["session_hours"]))
    with con:
        con.execute(
            "INSERT INTO cs_sessions (customer_id, token_hash, csrf_token, created_at, expires_at, ip, user_agent)"
            " VALUES (?,?,?,?,?,?,?)",
            (customer_id, token_digest(token), csrf, iso(created), iso(expires), ip, (user_agent or "")[:300]),
        )
    return {"token": token, "csrf": csrf, "expires_at": iso(expires)}


def session_by_token(con, token: Optional[str]):
    if not token:
        return None
    row = con.execute(
        "SELECT * FROM cs_sessions WHERE token_hash = ?", (token_digest(token),)
    ).fetchone()
    if not row:
        return None
    if row["revoked_at"]:
        return None
    exp = parseiso(row["expires_at"])
    if not exp or exp <= now():
        return None
    return row


def revoke_session(con, session_id: int) -> None:
    with con:
        con.execute("UPDATE cs_sessions SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL",
                    (iso(now()), session_id))


def revoke_all(con, customer_id: int) -> None:
    with con:
        con.execute("UPDATE cs_sessions SET revoked_at = ? WHERE customer_id = ? AND revoked_at IS NULL",
                    (iso(now()), customer_id))


# -------------------------------------------------------------------- CSRF
def csrf_ok(session_row, header_value: Optional[str]) -> bool:
    return bool(session_row) and bool(header_value) and constant_equal(
        session_row["csrf_token"], header_value or "")


# ------------------------------------------------------------------- audit
def audit(con, action: str, actor_type: str = "customer", actor_id: Optional[int] = None,
          object_type: str = "", object_id: Optional[str] = None, ip: str = "",
          detail: str = "") -> None:
    with con:
        con.execute(
            "INSERT INTO cs_audit_log (actor_type, actor_id, action, object_type, object_id, ip, detail, created_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (actor_type, actor_id, action, object_type or "", None if object_id is None else str(object_id),
             ip or "", detail or "", iso(now())),
        )


# -------------------------------------------------------------- rate limit
def recent_failures(con, email: str, minutes: int = 15) -> int:
    since = iso(now() - timedelta(minutes=minutes))
    row = con.execute(
        "SELECT COUNT(*) FROM cs_login_attempts WHERE email = ? AND ok = 0 AND created_at >= ?",
        (email.lower(), since),
    ).fetchone()
    return int(row[0])


def record_attempt(con, email: str, ip: str, ok: bool) -> None:
    with con:
        con.execute(
            "INSERT INTO cs_login_attempts (email, ip, ok, created_at) VALUES (?,?,?,?)",
            (email.lower(), ip or "", 1 if ok else 0, iso(now())),
        )


def cookie_kwargs() -> Dict[str, Any]:
    s = cs_config.settings()
    return {
        "key": s["session_cookie"],
        "httponly": True,
        "secure": bool(s["cookie_secure"]),
        "samesite": s["cookie_samesite"],
        "max_age": SESSION_COOKIE_MAX_AGE(s),
        "path": "/v1/portal",
    }

# ---------------------------------------------------------------- rate limits
def _rate_window(conn, scope: str, key: str, window_sec: int) -> int:
    since = iso(now() - timedelta(seconds=window_sec))
    row = conn.execute(
        "SELECT COUNT(*) FROM cs_rate_events WHERE scope=? AND key=? AND created_at>=?",
        (scope, key, since),
    ).fetchone()
    return int(row[0] if row else 0)


def rate_limit(conn, scope: str, key: str, limit: int, window_sec: int) -> None:
    """Record one attempt and raise 429 when the window is exhausted.

    The check and the write happen in the caller's transaction, so a burst of
    concurrent requests cannot all pass on the same count.
    """
    if _rate_window(conn, scope, key, window_sec) >= limit:
        raise HTTPException(status_code=429, detail="操作过于频繁，请稍后再试")
    conn.execute(
        "INSERT INTO cs_rate_events (scope, key, created_at) VALUES (?,?,?)",
        (scope, key, iso(now())),
    )


def rate_peek(conn, scope: str, key: str, limit: int, window_sec: int) -> bool:
    return _rate_window(conn, scope, key, window_sec) >= limit


def rate_clear(conn, scope: str, key: str) -> None:
    conn.execute("DELETE FROM cs_rate_events WHERE scope=? AND key=?", (scope, key))


def recent_token_issued(conn, customer_id: int, within_sec: int) -> bool:
    since = iso(now() - timedelta(seconds=within_sec))
    row = conn.execute(
        "SELECT COUNT(*) FROM cs_email_tokens WHERE customer_id=? AND created_at>=?",
        (customer_id, since),
    ).fetchone()
    return bool(row and row[0])


def invalidate_unused_tokens(conn, customer_id: int) -> int:
    cur = conn.execute(
        "UPDATE cs_email_tokens SET used_at=? WHERE customer_id=? AND used_at IS NULL",
        (iso(now()), customer_id),
    )
    return cur.rowcount or 0

def recent_failures_by_ip(conn, ip: str, minutes: int = 15) -> int:
    since = iso(now() - timedelta(minutes=minutes))
    row = conn.execute(
        "SELECT COUNT(*) FROM cs_login_attempts WHERE ip=? AND ok=0 AND created_at>=?",
        (ip, since),
    ).fetchone()
    return int(row[0] if row else 0)



parse_iso = parseiso
