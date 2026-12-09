"""Phase 2 — customer service accounts, isolation, requests and files.

These tests run against the same FastAPI app, but point the customer-service
storage at a throwaway directory. The GEI intelligence database is never
touched.
"""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient

from gti import cs_db, cs_files

API = "/v1/portal"
CS_KEYS = [
    "CS_DB_PATH", "CS_UPLOAD_DIR", "CS_SECRET_KEY", "CS_APP_ENV",
    "CS_DEV_AUTO_VERIFY", "CS_MAX_UPLOAD_MB", "CS_SMTP_HOST", "CS_SMTP_PORT",
    "CS_SMTP_USER", "CS_SMTP_PASSWORD", "CS_SMTP_FROM", "CS_SMTP_TLS",
    "CS_RATE_REGISTER_IP", "CS_RATE_REGISTER_EMAIL", "CS_RATE_RESEND_IP", "CS_RATE_VERIFY_IP", "CS_RATE_RESEND_EMAIL",
]


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    base = tmp_path_factory.mktemp("customer-service")
    saved = {k: os.environ.get(k) for k in CS_KEYS}
    os.environ.update({
        "CS_DB_PATH": str(base / "cs.db"),
        "CS_UPLOAD_DIR": str(base / "uploads"),
        "CS_SECRET_KEY": "test-secret-not-for-production",
        "CS_APP_ENV": "development",
        "CS_DEV_AUTO_VERIFY": "0",
        "CS_MAX_UPLOAD_MB": "2",
        "CS_SMTP_HOST": "",
        "CS_SMTP_FROM": "",
        "CS_RATE_REGISTER_IP": "10000",
        "CS_RATE_REGISTER_EMAIL": "10000",
        "CS_RATE_RESEND_IP": "10000",
        "CS_RATE_VERIFY_IP": "10000",
        "CS_RATE_RESEND_EMAIL": "10000",
    })
    cs_db.reset_ready_cache()
    from app import app as gei_app
    with TestClient(gei_app) as c:
        yield c
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    cs_db.reset_ready_cache()


def _register(client, email=None, password="Str0ng-pass!", name="测试客户"):
    email = email or f"u{uuid.uuid4().hex[:10]}@example.com"
    r = client.post(f"{API}/register", json={
        "contact_name": name, "email": email, "company_name": name + "公司",
        "phone": "+86 138 0000 0000", "country": "中国",
        "password": password, "password_confirm": password,
    })
    return r, email


def _verified(client, email=None, password="Str0ng-pass!"):
    r, email = _register(client, email=email, password=password)
    assert r.status_code == 201, r.text
    link = r.json().get("dev_verification_link") or ""
    assert link, "development verification link missing"
    token = link.split("token=")[-1]
    v = client.post(f"{API}/verify-email", json={"token": token})
    assert v.status_code == 200, v.text
    return email, password


def _login(client, email, password="Str0ng-pass!"):
    r = client.post(f"{API}/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["csrf"]


def _csrf(client):
    r = client.get(f"{API}/session")
    assert r.status_code == 200, r.text
    return r.json()["csrf"]


def _create_request(client, csrf, companies=None, dims=None):
    body = {
        "type": "enterprise",
        "title": "测试需求 " + uuid.uuid4().hex[:4],
        "purpose": "客户开发",
        "notes": "",
        "due_date": "2026-12-31",
        "scope": {"companies": companies or [{"name": "Sao Mai Electronics JSC", "reg_no": "0101234501"}]},
        "dimensions": dims or {"company_basic": ["company_name", "city"], "legal": ["case_no", "cause"]},
    }
    return client.post(f"{API}/requests", json=body, headers={"X-CSRF-Token": csrf})


# ------------------------------------------------------------------ accounts
def test_register_rejects_weak_password(client):
    r, _ = _register(client, password="password")
    assert r.status_code == 422


def test_register_rejects_mismatched_confirm(client):
    r = client.post(f"{API}/register", json={
        "contact_name": "A", "email": "mismatch@example.com", "company_name": "A",
        "phone": "", "country": "中国", "password": "Str0ng-pass!", "password_confirm": "Other1-pass!",
    })
    assert r.status_code == 422


def test_register_creates_pending_account_and_is_explicit_about_email(client):
    r, email = _register(client)
    assert r.status_code == 201
    data = r.json()
    assert data["customer"]["status"] == "pending_verification"
    assert data["verification"] == "not_configured"
    assert "尚未配置" in data["message"]
    assert data["dev_verification_link"]


def test_register_rejects_duplicate_email(client):
    r, email = _register(client)
    assert r.status_code == 201
    r2, _ = _register(client, email=email)
    assert r2.status_code == 409


def test_login_blocked_until_verified(client):
    r, email = _register(client)
    assert r.status_code == 201
    login = client.post(f"{API}/login", json={"email": email, "password": "Str0ng-pass!"})
    assert login.status_code == 403
    assert "验证" in login.json()["detail"]


def test_verify_email_activates_account(client):
    email, _ = _verified(client)
    csrf = _login(client, email)
    assert csrf


def test_login_rejects_wrong_password(client):
    email, _ = _verified(client)
    r = client.post(f"{API}/login", json={"email": email, "password": "Wrong-pass1!"})
    assert r.status_code == 401


def test_login_sets_httponly_cookie(client):
    email, _ = _verified(client)
    r = client.post(f"{API}/login", json={"email": email, "password": "Str0ng-pass!"})
    assert r.status_code == 200
    cookie = r.headers.get("set-cookie", "")
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie or "SameSite=Lax" in cookie


def test_session_reports_customer_and_csrf(client):
    email, _ = _verified(client)
    _login(client, email)
    r = client.get(f"{API}/session")
    assert r.status_code == 200
    assert r.json()["customer"]["email"] == email
    assert r.json()["csrf"]


def test_logout_revokes_session(client):
    email, _ = _verified(client)
    csrf = _login(client, email)
    r = client.post(f"{API}/logout", headers={"X-CSRF-Token": csrf})
    assert r.status_code == 200
    assert client.get(f"{API}/session").status_code == 401


def test_profile_update_requires_csrf(client):
    email, _ = _verified(client)
    _login(client, email)
    r = client.patch(f"{API}/me", json={"contact_name": "新名字"})
    assert r.status_code == 403
    ok = client.patch(f"{API}/me", json={"contact_name": "新名字"}, headers={"X-CSRF-Token": _csrf(client)})
    assert ok.status_code == 200
    assert ok.json()["customer"]["contact_name"] == "新名字"


def test_no_demo_account_is_accepted(client):
    r = client.post(f"{API}/login", json={"email": "demo@example.com", "password": "demo123"})
    assert r.status_code == 401


# ---------------------------------------------------------------- isolation
def test_unauthenticated_access_is_rejected(client):
    client.cookies.clear()
    for path in ("/dashboard", "/requests", "/session"):
        assert client.get(API + path).status_code == 401


def test_customer_cannot_read_another_customers_request(client):
    a_email, _ = _verified(client)
    csrf = _login(client, a_email)
    created = _create_request(client, csrf)
    assert created.status_code == 201, created.text
    number = created.json()["request_no"]

    b_email, _ = _verified(client)
    _login(client, b_email)
    r = client.get(f"{API}/requests/{number}")
    assert r.status_code == 404
    assert client.get(f"{API}/files/1").status_code in (403, 404)


# ----------------------------------------------------------------- requests
def test_catalog_exposes_real_gei_fields(client):
    email, _ = _verified(client)
    _login(client, email)
    r = client.get(f"{API}/catalog")
    assert r.status_code == 200
    modules = {m["key"]: m for m in r.json()["modules"]}
    assert {"company_basic", "ownership", "legal", "ip"} <= set(modules)
    names = [f["key"] for f in modules["company_basic"]["fields"]]
    assert "company_name" in names and len(names) > 5


def test_create_request_generates_number_and_persists_scope(client):
    email, _ = _verified(client)
    csrf = _login(client, email)
    r = _create_request(client, csrf)
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["request_no"].startswith("GEI-")
    assert data["status"] == "submitted"
    detail = client.get(f"{API}/requests/{data['request_no']}")
    assert detail.status_code == 200
    d = detail.json()
    assert d["scope"]["companies"][0]["name"] == "Sao Mai Electronics JSC"
    assert "company_basic" in d["dimensions"]


def test_create_request_rejects_unknown_dimensions(client):
    email, _ = _verified(client)
    csrf = _login(client, email)
    r = _create_request(client, csrf, dims={"not_a_module": ["x"]})
    assert r.status_code == 422


def test_industry_request_requires_country_and_industry(client):
    email, _ = _verified(client)
    csrf = _login(client, email)
    r = client.post(f"{API}/requests", json={
        "type": "industry", "title": "行业需求", "purpose": "",
        "notes": "", "due_date": "", "scope": {"country": "VN"},
        "dimensions": {"company_basic": ["company_name"]},
    }, headers={"X-CSRF-Token": csrf})
    assert r.status_code == 422


def test_request_list_only_returns_own_items(client):
    a_email, _ = _verified(client)
    csrf = _login(client, a_email)
    assert _create_request(client, csrf).status_code == 201

    b_email, _ = _verified(client)
    _login(client, b_email)
    listing = client.get(f"{API}/requests").json()
    assert listing["total"] == 0
    assert listing["items"] == []


def test_notes_are_appended_to_the_timeline(client):
    email, _ = _verified(client)
    csrf = _login(client, email)
    number = _create_request(client, csrf).json()["request_no"]
    r = client.post(f"{API}/requests/{number}/notes", json={"note": "请补充 2025 年数据"},
                    headers={"X-CSRF-Token": csrf})
    assert r.status_code == 201
    d = client.get(f"{API}/requests/{number}").json()
    kinds = [e["kind"] for e in d["events"]]
    assert "note_added" in kinds
    assert any("2025" in (e["note"] or "") for e in d["events"])


def test_dashboard_counts_match_requests(client):
    email, _ = _verified(client)
    csrf = _login(client, email)
    _create_request(client, csrf)
    dash = client.get(f"{API}/dashboard").json()
    assert dash["total"] >= 1
    assert dash["by_status"]["submitted"] >= 1


# -------------------------------------------------------------------- files
def test_upload_and_download_roundtrip(client):
    email, _ = _verified(client)
    csrf = _login(client, email)
    number = _create_request(client, csrf).json()["request_no"]
    up = client.post(f"{API}/requests/{number}/files",
                     files={"file": ("sample.txt", b"hello gei", "text/plain")},
                     headers={"X-CSRF-Token": csrf})
    assert up.status_code == 201, up.text
    fid = up.json()["id"]
    down = client.get(f"{API}/files/{fid}")
    assert down.status_code == 200
    assert down.content == b"hello gei"
    assert "attachment" in down.headers.get("content-disposition", "")


def test_upload_rejects_executable_disguised_as_text(client):
    email, _ = _verified(client)
    csrf = _login(client, email)
    number = _create_request(client, csrf).json()["request_no"]
    up = client.post(f"{API}/requests/{number}/files",
                     files={"file": ("evil.txt", b"MZ\x90\x00\x03\x00\x00\x00", "text/plain")},
                     headers={"X-CSRF-Token": csrf})
    assert up.status_code == 422


def test_upload_respects_size_limit(client):
    email, _ = _verified(client)
    csrf = _login(client, email)
    number = _create_request(client, csrf).json()["request_no"]
    big = b"a" * (3 * 1024 * 1024)
    up = client.post(f"{API}/requests/{number}/files",
                     files={"file": ("big.txt", big, "text/plain")},
                     headers={"X-CSRF-Token": csrf})
    assert up.status_code == 413


def test_file_download_is_scoped_to_owner(client):
    a_email, _ = _verified(client)
    csrf = _login(client, a_email)
    number = _create_request(client, csrf).json()["request_no"]
    fid = client.post(f"{API}/requests/{number}/files",
                      files={"file": ("a.txt", b"owner a", "text/plain")},
                      headers={"X-CSRF-Token": csrf}).json()["id"]

    b_email, _ = _verified(client)
    _login(client, b_email)
    assert client.get(f"{API}/files/{fid}").status_code == 404


# ---------------------------------------------------------------- regression
def test_portal_shell_is_served(client):
    r = client.get("/portal/")
    assert r.status_code == 200
    assert "GEI" in r.text


def test_gei_intelligence_api_is_unchanged(client):
    r = client.get("/v1/entities/vn-core-01")
    assert r.status_code == 200
    assert r.json()["legal_name"]


def test_production_refuses_registration_without_smtp(client, monkeypatch):
    monkeypatch.setenv("CS_APP_ENV", "production")
    monkeypatch.setenv("CS_SECRET_KEY", "x" * 32)
    r = client.post(f"{API}/register", json={
        "contact_name": "P", "email": f"prod{uuid.uuid4().hex[:6]}@example.com",
        "company_name": "P", "phone": "", "country": "中国",
        "password": "Str0ng-pass!", "password_confirm": "Str0ng-pass!",
    })
    assert r.status_code == 503


# ------------------------------------------------------- deployment hardening
def test_logout_requires_csrf(client):
    email, _ = _verified(client)
    csrf = _login(client, email)
    assert client.post(f"{API}/logout").status_code == 403
    assert client.post(f"{API}/logout", headers={"X-CSRF-Token": "wrong"}).status_code == 403
    assert client.get(f"{API}/me").status_code == 200
    assert client.post(f"{API}/logout", headers={"X-CSRF-Token": csrf}).status_code == 200
    assert client.get(f"{API}/me").status_code == 401


def _count_requests(client):
    return client.get(f"{API}/requests").json()["total"]


def _upload(client, csrf, number, name="a.txt", data=b"attachment"):
    return client.post(f"{API}/requests/{number}/files",
                       files={"file": (name, data, "text/plain")},
                       headers={"X-CSRF-Token": csrf})


def test_request_is_not_duplicated_when_upload_fails(client, monkeypatch):
    email, _ = _verified(client)
    csrf = _login(client, email)
    before = _count_requests(client)
    real = cs_files.store_upload
    calls = {"n": 0}

    def flaky(file, customer_id):
        calls["n"] += 1
        if calls["n"] == 1:
            raise cs_files.UploadError("simulated upload failure")
        return real(file, customer_id)

    monkeypatch.setattr(cs_files, "store_upload", flaky)
    r = _create_request(client, csrf)
    assert r.status_code == 201
    no = r.json()["request_no"]
    assert _upload(client, csrf, no).status_code == 422
    assert _count_requests(client) == before + 1

    up = _upload(client, csrf, no)
    assert up.status_code == 201
    d = client.get(f"{API}/requests/{no}").json()
    assert len(d["files"]) == 1
    assert _count_requests(client) == before + 1


def test_partial_upload_keeps_successful_file(client, monkeypatch):
    email, _ = _verified(client)
    csrf = _login(client, email)
    no = _create_request(client, csrf).json()["request_no"]
    real = cs_files.store_upload
    calls = {"n": 0}

    def fail_second(file, customer_id):
        calls["n"] += 1
        if calls["n"] == 2:
            raise cs_files.UploadError("simulated second attachment failure")
        return real(file, customer_id)

    monkeypatch.setattr(cs_files, "store_upload", fail_second)
    assert _upload(client, csrf, no, "ok.txt", b"first").status_code == 201
    assert _upload(client, csrf, no, "bad.txt", b"second").status_code == 422
    d = client.get(f"{API}/requests/{no}").json()
    assert [f["original_name"] for f in d["files"]] == ["ok.txt"]

    assert _upload(client, csrf, no, "bad.txt", b"second").status_code == 201
    d = client.get(f"{API}/requests/{no}").json()
    assert len(d["files"]) == 2


def test_reupload_same_bytes_is_deduplicated(client):
    email, _ = _verified(client)
    csrf = _login(client, email)
    no = _create_request(client, csrf).json()["request_no"]
    first = _upload(client, csrf, no, "same.txt", b"identical-bytes")
    assert first.status_code == 201
    again = _upload(client, csrf, no, "same-again.txt", b"identical-bytes")
    assert again.status_code == 201
    assert again.json().get("duplicate") is True
    d = client.get(f"{API}/requests/{no}").json()
    assert len(d["files"]) == 1


def test_cross_customer_upload_is_rejected(client):
    a_email, _ = _verified(client)
    csrf_a = _login(client, a_email)
    no = _create_request(client, csrf_a).json()["request_no"]
    fid = _upload(client, csrf_a, no, "a.txt", b"owner a").json()["id"]

    b_email, _ = _verified(client)
    csrf_b = _login(client, b_email)
    assert _upload(client, csrf_b, no, "steal.txt", b"x").status_code == 404
    assert client.get(f"{API}/files/{fid}").status_code == 404
