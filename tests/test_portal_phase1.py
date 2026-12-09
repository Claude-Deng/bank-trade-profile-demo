"""Phase 1 portal shell — legacy demo behaviour removed in phase 2.

Phase 1 shipped a demo-role login (fixed accounts, in-memory sessions). Phase 2
replaced it with real customer accounts, so these tests now assert the removal
and the surviving shell, not the demo credentials.
"""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient

from gti import cs_db

API = "/v1/portal"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    base = tmp_path_factory.mktemp("portal-phase1")
    keys = ["CS_DB_PATH", "CS_UPLOAD_DIR", "CS_SECRET_KEY", "CS_APP_ENV", "CS_DEV_AUTO_VERIFY"]
    saved = {k: os.environ.get(k) for k in keys}
    os.environ.update({
        "CS_DB_PATH": str(base / "cs.db"),
        "CS_UPLOAD_DIR": str(base / "uploads"),
        "CS_SECRET_KEY": "phase1-test-secret",
        "CS_APP_ENV": "development",
        "CS_DEV_AUTO_VERIFY": "0",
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


def test_portal_shell_is_served(client):
    r = client.get("/portal/")
    assert r.status_code == 200
    assert "GEI" in r.text


def test_demo_login_endpoint_is_gone(client):
    for path in ("/demo-login", "/login/demo", "/demo/session"):
        assert client.post(API + path, json={}).status_code in (404, 405)


def test_account_session_requires_cookie(client):
    client.cookies.clear()
    r = client.get(API + "/session")
    assert r.status_code == 401


def test_registration_requires_a_valid_email(client):
    r = client.post(API + "/register", json={
        "contact_name": "A", "email": "not-an-email", "company_name": "A",
        "phone": "", "country": "中国",
        "password": "Str0ng-pass!", "password_confirm": "Str0ng-pass!",
    })
    assert r.status_code == 422


def test_no_fixed_demo_password(client):
    r = client.post(API + "/login", json={"email": "demo@example.com", "password": "demo123"})
    assert r.status_code == 401
