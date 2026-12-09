"""Configuration for the GEI customer-service portal (phase 2).

All values come from environment variables so the same code runs in development
and production. Nothing here touches the GEI intelligence database.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Any, Dict

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_VAR = BASE_DIR / "var"

_TRUE = {"1", "true", "yes", "on"}


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def _env_int(name: str, default: int) -> int:
    raw = _env(name, str(default))
    try:
        return int(raw)
    except ValueError:
        return default


def _env_bool(name: str, default: bool = False) -> bool:
    raw = _env(name, "1" if default else "0").lower()
    return raw in _TRUE


def _secret_key() -> str:
    """Session/CSRF secret.

    Development gets a per-process random secret when none is configured (which
    invalidates sessions on restart, acceptable for local work). Production must
    configure CS_SECRET_KEY explicitly; settings() raises otherwise.
    """
    configured = _env("CS_SECRET_KEY")
    if configured:
        return configured
    if is_production():
        raise RuntimeError("CS_SECRET_KEY must be configured in production")
    return _DEV_SECRET


_DEV_SECRET = secrets.token_urlsafe(48)


def is_production() -> bool:
    raw = _env("CS_APP_ENV") or _env("APP_ENV", "development")
    return raw.lower() in {"production", "prod"}


def settings() -> Dict[str, Any]:
    production = is_production()
    secure_cookie = _env_bool("CS_COOKIE_SECURE", production)
    db_path = Path(_env("CS_DB_PATH", str(DEFAULT_VAR / "customer_service.db")))
    upload_dir = Path(_env("CS_UPLOAD_DIR", str(DEFAULT_VAR / "customer_uploads")))
    return {
        "env": "production" if production else "development",
        "production": production,
        "db_path": db_path,
        "upload_dir": upload_dir,
        "secret_key": _secret_key(),
        "session_cookie": _env("CS_SESSION_COOKIE", "gei_cs_session"),
        "session_hours": _env_int("CS_SESSION_HOURS", 72),
        "cookie_secure": secure_cookie,
        "cookie_samesite": _env("CS_COOKIE_SAMESITE", "lax"),
        "public_base_url": _env("CS_PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/"),
        "max_upload_mb": _env_int("CS_MAX_UPLOAD_MB", 20),
        "allowed_ext": [
            e if e.startswith(".") else "." + e
            for e in [
                x.strip().lower()
                for x in _env("CS_ALLOWED_EXT", ".pdf,.doc,.docx,.xls,.xlsx,.png,.jpg,.jpeg,.txt,.csv").split(",")
                if x.strip()
            ]
        ],
        "smtp_host": _env("CS_SMTP_HOST"),
        "smtp_port": _env_int("CS_SMTP_PORT", 587),
        "smtp_user": _env("CS_SMTP_USER"),
        "smtp_password": _env("CS_SMTP_PASSWORD"),
        "smtp_from": _env("CS_SMTP_FROM", _env("CS_SMTP_USER")),
        "smtp_tls": _env_bool("CS_SMTP_TLS", True),
        "smtp_ssl": _env_bool("CS_SMTP_SSL", False),
        "login_max_fails": _env_int("CS_LOGIN_MAX_FAILS", 5),
        "login_lock_minutes": _env_int("CS_LOGIN_LOCK_MINUTES", 15),
        "dev_auto_verify": _env_bool("CS_DEV_AUTO_VERIFY", False) and not production,
        "trust_proxy": _env_bool("CS_TRUST_PROXY", False),
    }


def smtp_configured(s: Dict[str, Any] | None = None) -> bool:
    s = s or settings()
    return bool(s["smtp_host"] and s["smtp_from"])


def ensure_dirs() -> None:
    s = settings()
    s["db_path"].parent.mkdir(parents=True, exist_ok=True)
    s["upload_dir"].mkdir(parents=True, exist_ok=True)
