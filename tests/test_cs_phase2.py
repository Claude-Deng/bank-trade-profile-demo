import os
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db = tmp_path / "cs.db"
    up = tmp_path / "up"
    monkeypatch.setenv("CS_ENV", "dev")
    monkeypatch.setenv("CS_DB_PATH", str(db))
    monkeypatch.setenv("CS_UPLOAD_DIR", str(up))
    monkeypatch.setenv("CS_SECRET_KEY", "test-secret-key-0123456789abcdef")
    monkeypatch.setenv("CS_DEV_AUTO_VERIFY", "true")
    import app as appmod
    return TestClient(appmod.app)


def _csrf(c):
    return c.cookies.get("pt_csrf") or ""


def _register(c, email):
    c.get("/v1/portal/config")
    return c.post("/v1/portal/register", json={
        "contact_name": "T", "email": email, "company_name": "T Co",
        "phone": "", "country": "VN",
        "password": "Str0ng!Passw0rd", "password_confirm": "Str0ng!Passw0rd",
    }, headers={"X-CSRF-Token": _csrf(c)})


def test_config_has_no_secrets(client):
    c = client
    r = c.get("/v1/portal/config")
    assert r.status_code == 200
    body = r.json()
    text = str(body)
    for bad in ("smtp_host", "smtp_from", "secret", "password"):
        assert bad not in text.lower()
    assert body["smtp"]["status"] in ("not_configured", "starttls", "ssl", "none")


def test_register_rate_limit(client):
    c = client
    last = None
    for i in range(12):
        last = _register(c, "rl%d@example.com" % i)
    assert last.status_code == 429


def test_resend_cooldown(client, monkeypatch):
    c = client
    monkeypatch.setenv("CS_DEV_AUTO_VERIFY", "false")
    email = "cd@example.com"
    assert _register(c, email).status_code == 201
    r1 = c.post("/v1/portal/resend-verification", json={"email": email}, headers={"X-CSRF-Token": _csrf(c)})
    r2 = c.post("/v1/portal/resend-verification", json={"email": email}, headers={"X-CSRF-Token": _csrf(c)})
    # Enumeration-safe: both answers are the same 200; the second one must not mint a new token.
    assert r1.status_code == 200 and r2.status_code == 200
    import sqlite3, os
    con = sqlite3.connect(os.environ["CS_DB_PATH"])
    try:
        n = con.execute("SELECT COUNT(*) FROM cs_email_tokens WHERE purpose='verify_email'").fetchone()[0]
    finally:
        con.close()
    assert n == 1


def test_catalog_trilingual_and_coverage(client):
    body = client.get("/v1/portal/catalog").json()
    mods = body["modules"]
    assert len(mods) >= 6
    m = mods[0]
    assert m["label"]["zh"] and m["label"]["en"] and m["label"]["vi"]
    assert m["fields"] and m["fields"][0]["label"]["en"]
    assert sum(int(x.get("coverage") or 0) for x in mods) > 0


def test_error_message_translated(client):
    c = client
    r = c.post("/v1/portal/register", json={
        "contact_name": "T", "email": "bad", "company_name": "T",
        "phone": "", "country": "VN",
        "password": "Str0ng!Passw0rd", "password_confirm": "Str0ng!Passw0rd",
    }, headers={"X-CSRF-Token": _csrf(c), "Accept-Language": "en-US,en;q=0.9"})
    assert r.status_code == 422
    detail = r.json()["detail"]
    msg = detail if isinstance(detail, str) else str(detail)
    assert "email" in msg.lower()


def test_production_config_rejects_defaults(monkeypatch, tmp_path):
    from gti import cs_config
    monkeypatch.setenv("CS_ENV", "production")
    monkeypatch.setenv("CS_SECRET_KEY", "short")
    monkeypatch.setenv("CS_PUBLIC_BASE_URL", "http://localhost")
    monkeypatch.setenv("CS_DB_PATH", str(tmp_path / "x.db"))
    with pytest.raises(RuntimeError):
        cs_config.settings()


def test_request_rejects_unknown_dimension(client):
    c = client
    email = "dim%d@example.com" % int(time.time())
    assert _register(c, email).status_code == 201
    login = c.post("/v1/portal/login", json={"email": email, "password": "Str0ng!Passw0rd"}, headers={"X-CSRF-Token": _csrf(c)})
    assert login.status_code == 200
    r = c.post("/v1/portal/requests", json={
        "request_type": "industry", "title": "T", "country": "VN",
        "industry": "Electronics", "modules": [{"module": "nope", "fields": ["*"]}],
    }, headers={"X-CSRF-Token": _csrf(c)})
    assert r.status_code in (400, 422)
