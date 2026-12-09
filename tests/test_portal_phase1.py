"""Phase 1 customer-service portal: shell, demo identities, role guards.

These tests do not touch demo.db; the portal's demo sessions are in-memory.
"""
import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as appmod  # noqa: E402


@pytest.fixture(scope="module")
def client():
    return TestClient(appmod.app)


def login(client, role, account=None, password="demo1234"):
    return client.post("/v1/portal/demo-login", json={
        "role": role,
        "account": account or (role + "@demo"),
        "password": password,
    })


def test_shell_is_served(client):
    r = client.get("/portal/")
    assert r.status_code == 200
    body = r.text
    assert "GEI 客户服务" in body
    assert "portal.js" in body
    # the intelligence app is untouched
    assert client.get("/v2/").status_code == 200


@pytest.mark.parametrize("role,label", [
    ("customer", "示例客户"),
    ("admin", "客户经理"),
    ("data", "数据专员"),
])
def test_demo_login_roles(client, role, label):
    r = login(client, role)
    assert r.status_code == 200, r.text
    js = r.json()
    assert js["session"]["role"] == role
    assert js["session"]["name"] == label
    assert len(js["token"]) >= 16
    # session lookup with the token works
    s = client.get("/v1/portal/session", headers={"Authorization": "Bearer " + js["token"]})
    assert s.status_code == 200
    assert s.json()["role"] == role


def test_demo_login_rejects_bad_password_and_role(client):
    assert login(client, "customer", password="wrong").status_code == 401
    assert client.post("/v1/portal/demo-login", json={
        "role": "root", "account": "root@demo", "password": "demo1234"}).status_code == 400


def test_session_requires_token_and_logout_invalidates(client):
    assert client.get("/v1/portal/session").status_code == 401
    tok = login(client, "admin").json()["token"]
    h = {"Authorization": "Bearer " + tok}
    assert client.post("/v1/portal/logout", headers=h).status_code == 200
    assert client.get("/v1/portal/session", headers=h).status_code == 401


def test_role_guards(client):
    admin = login(client, "admin").json()["token"]
    customer = login(client, "customer").json()["token"]
    data = login(client, "data").json()["token"]

    assert client.get("/v1/portal/customer/requests").status_code == 401
    assert client.get("/v1/portal/customer/requests",
                      headers={"Authorization": "Bearer " + admin}).status_code == 403
    assert client.get("/v1/portal/customer/requests",
                      headers={"Authorization": "Bearer " + customer}).status_code == 200

    assert client.get("/v1/portal/admin/summary",
                      headers={"Authorization": "Bearer " + customer}).status_code == 403
    assert client.get("/v1/portal/admin/summary",
                      headers={"Authorization": "Bearer " + admin}).status_code == 200

    assert client.get("/v1/portal/data/summary",
                      headers={"Authorization": "Bearer " + data}).status_code == 200
    assert client.get("/v1/portal/data/summary",
                      headers={"Authorization": "Bearer " + admin}).status_code == 403


def test_demo_registration_is_isolated_and_duplicate_safe(client):
    payload = {"name": "测试客户", "email": "phase1-test@example.com", "company": "Phase One Co."}
    r = client.post("/v1/portal/demo-register", json=payload)
    assert r.status_code == 200, r.text
    js = r.json()
    assert js["session"]["role"] == "customer"
    assert js["session"]["org"] == "Phase One Co."
    again = client.post("/v1/portal/demo-register", json=payload)
    assert again.status_code == 409
