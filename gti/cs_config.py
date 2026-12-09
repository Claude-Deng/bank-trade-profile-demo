"""Configuration for the GEI customer-service portal.

All values come from environment variables so the same code runs in development
and production. Nothing here touches the GEI intelligence database.

Production is strict: settings() raises RuntimeError when a security-critical
value is missing or unsafe, so the app refuses to start in a half-configured
state.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_VAR = BASE_DIR / "var"

_TRUE = {"1", "true", "yes", "on"}
_SMTP_MODES = {"starttls", "ssl", "none"}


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


def is_production() -> bool:
    raw = _env("CS_ENV") or _env("CS_APP_ENV") or _env("APP_ENV", "development")
    return raw.lower() in {"production", "prod"}


_DEV_SECRET = secrets.token_urlsafe(48)


def _secret_key() -> str:
    configured = _env("CS_SECRET_KEY")
    if configured:
        return configured
    if is_production():
        raise RuntimeError("CS_SECRET_KEY must be configured in production")
    return _DEV_SECRET


def _legacy_smtp_flag(name: str, mode: str) -> str:
    """Read a legacy boolean-ish flag, but keep starttls/ssl semantics.

    CS_SMTP_TLS=starttls must mean STARTTLS, not "truthy boolean that we do not
    recognise" — the old code treated the string as false and silently fell
    back to plaintext.
    """
    raw = _env(name).lower()
    if raw in {"", "0", "false", "no", "off", "none"}:
        return ""
    if raw in {"starttls", "tls"}:
        return "starttls"
    if raw in {"ssl", "smtps", "implicit"}:
        return "ssl"
    if raw in _TRUE:
        return mode
    raise RuntimeError(
        f"{name}={raw!r} is invalid; use true/false or CS_SMTP_MODE=starttls|ssl|none"
    )


def _smtp_mode() -> str:
    """Explicit transport mode: starttls | ssl | none.

    Legacy CS_SMTP_SSL / CS_SMTP_TLS are still understood when CS_SMTP_MODE is
    absent, but a malformed explicit mode is always an error — never a silent
    downgrade to plaintext.
    """
    raw = _env("CS_SMTP_MODE").lower()
    if raw:
        if raw not in _SMTP_MODES:
            raise RuntimeError(
                f"CS_SMTP_MODE={raw!r} is invalid; expected one of starttls, ssl, none"
            )
        return raw
    legacy_ssl = _legacy_smtp_flag("CS_SMTP_SSL", "ssl")
    legacy_tls = _legacy_smtp_flag("CS_SMTP_TLS", "starttls")
    if legacy_ssl and legacy_tls:
        raise RuntimeError(
            "CS_SMTP_SSL and CS_SMTP_TLS are both set; use CS_SMTP_MODE=ssl or starttls"
        )
    if legacy_ssl:
        return legacy_ssl
    if legacy_tls:
        return legacy_tls
    return "none"


def _public_base_url() -> str:
    return _env("CS_PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def _is_local_host(host: str) -> bool:
    host = (host or "").lower()
    return (
        host in {"localhost", "127.0.0.1", "::1", "0.0.0.0"}
        or host.startswith("127.")
        or host.endswith(".localhost")
    )


def production_problems(s: Dict[str, Any]) -> List[str]:
    """Return every blocking problem for production, in human-readable form."""
    problems: List[str] = []
    if len(s["secret_key"] or "") < 32:
        problems.append("CS_SECRET_KEY 至少需要 32 个字符")
    if not s["cookie_secure"]:
        problems.append("生产环境必须设置 CS_COOKIE_SECURE=true")
    parsed = urlparse(s["public_base_url"])
    if parsed.scheme != "https":
        problems.append("CS_PUBLIC_BASE_URL 必须是 HTTPS 地址")
    if not parsed.hostname or _is_local_host(parsed.hostname):
        problems.append("CS_PUBLIC_BASE_URL 不能使用 localhost / 127.0.0.1 等本机地址")
    if parsed.username or parsed.password:
        problems.append("CS_PUBLIC_BASE_URL 不能包含用户名或密码")
    if not s["smtp_host"] or not s["smtp_from"]:
        problems.append("生产环境必须配置 CS_SMTP_HOST 与 CS_SMTP_FROM")
    if s["smtp_mode"] == "none":
        problems.append("生产环境禁止 CS_SMTP_MODE=none，必须使用 starttls 或 ssl")
    return problems


def settings() -> Dict[str, Any]:
    production = is_production()
    secure_cookie = _env_bool("CS_COOKIE_SECURE", production)
    db_path = Path(_env("CS_DB_PATH", str(DEFAULT_VAR / "customer_service.db")))
    upload_dir = Path(_env("CS_UPLOAD_DIR", str(DEFAULT_VAR / "customer_uploads")))
    base_url = _public_base_url()
    result: Dict[str, Any] = {
        "env": "production" if production else "development",
        "production": production,
        "db_path": db_path,
        "upload_dir": upload_dir,
        "secret_key": _secret_key(),
        "session_cookie": _env("CS_SESSION_COOKIE", "gei_cs_session"),
        "session_hours": _env_int("CS_SESSION_HOURS", 72),
        "cookie_secure": secure_cookie,
        "cookie_samesite": _env("CS_COOKIE_SAMESITE", "lax"),
        "public_base_url": base_url,
        "max_upload_mb": _env_int("CS_MAX_UPLOAD_MB", 20),
        "allowed_ext": [
            e if e.startswith(".") else "." + e
            for e in [
                x.strip().lower()
                for x in _env(
                    "CS_ALLOWED_EXT",
                    ".pdf,.doc,.docx,.xls,.xlsx,.png,.jpg,.jpeg,.txt,.csv",
                ).split(",")
                if x.strip()
            ]
        ],
        "smtp_host": _env("CS_SMTP_HOST"),
        "smtp_port": _env_int("CS_SMTP_PORT", 587),
        "smtp_user": _env("CS_SMTP_USER"),
        "smtp_password": _env("CS_SMTP_PASSWORD"),
        "smtp_from": _env("CS_SMTP_FROM", _env("CS_SMTP_USER")),
        "smtp_mode": _smtp_mode(),
        "login_max_fails": _env_int("CS_LOGIN_MAX_FAILS", 5),
        "login_lock_minutes": _env_int("CS_LOGIN_LOCK_MINUTES", 15),
        "dev_auto_verify": _env_bool("CS_DEV_AUTO_VERIFY", False) and not production,
        "trust_proxy": _env_bool("CS_TRUST_PROXY", False),
    }
    if production:
        problems = production_problems(result)
        if problems:
            raise RuntimeError("生产环境配置不安全，已阻止启动：\n- " + "\n- ".join(problems))
    return result


def smtp_configured(s: Dict[str, Any] | None = None) -> bool:
    s = s or settings()
    return bool(s["smtp_host"] and s["smtp_from"])


def ensure_dirs() -> None:
    s = settings()
    s["db_path"].parent.mkdir(parents=True, exist_ok=True)
    s["upload_dir"].mkdir(parents=True, exist_ok=True)
