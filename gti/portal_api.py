"""GEI customer-service portal — phase 1 skeleton API.

This module deliberately does NOT introduce a real authentication system.
It provides a clearly-labelled demo session so the three work entrances can be
exercised end to end while the production auth design is still being agreed.

No database tables are created and no existing data is touched. Sessions live in
process memory and disappear when the service restarts.
"""
from __future__ import annotations

import secrets
from typing import Dict, Optional

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/v1/portal", tags=["portal"])

ROLES = ("customer", "admin", "data", "sys")

# Demo accounts only. Passwords are intentionally simple and are not stored in
# the database; they exist so the UI can show a believable login flow.
DEMO_ACCOUNTS = {
    "customer": {"account": "customer@demo", "password": "demo1234", "name": "示例客户", "org": "Demo Trading Co."},
    "admin": {"account": "admin@demo", "password": "demo1234", "name": "客户经理", "org": "GEI 客户服务部"},
    "data": {"account": "data@demo", "password": "demo1234", "name": "数据专员", "org": "GEI 数据运营"},
    "sys": {"account": "sys@demo", "password": "demo1234", "name": "系统管理员", "org": "GEI 平台"},
}

SESSIONS: Dict[str, dict] = {}
REGISTERED: Dict[str, dict] = {}


class LoginIn(BaseModel):
    role: str
    account: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=120)


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=120)
    company: str = Field(default="", max_length=120)


def _token() -> str:
    return secrets.token_urlsafe(24)


def _session(token: str) -> dict:
    s = SESSIONS.get(token)
    if not s:
        raise HTTPException(status_code=401, detail="session expired")
    return s


def _bearer(authorization: Optional[str]) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing token")
    return authorization.split(" ", 1)[1].strip()


def _require(authorization: Optional[str], role: str) -> dict:
    s = _session(_bearer(authorization))
    if s["role"] != role:
        raise HTTPException(status_code=403, detail="role not allowed")
    return s


@router.post("/demo-login")
def demo_login(body: LoginIn):
    """Demo-only login. Replace with the real identity provider in phase 2."""
    role = (body.role or "").strip().lower()
    if role not in ROLES:
        raise HTTPException(status_code=400, detail="unknown role")
    acc = DEMO_ACCOUNTS.get(role)
    account = body.account.strip().lower()
    if role == "customer" and account in REGISTERED:
        rec = REGISTERED[account]
        if body.password != rec["password"]:
            raise HTTPException(status_code=401, detail="bad credentials")
        token = _token()
        SESSIONS[token] = {"role": "customer", "account": account, "name": rec["name"],
                           "org": rec.get("company") or "", "demo": True}
        return {"token": token, "session": SESSIONS[token]}
    if not acc or account != acc["account"] or body.password != acc["password"]:
        raise HTTPException(status_code=401, detail="bad credentials")
    token = _token()
    SESSIONS[token] = {"role": role, "account": acc["account"], "name": acc["name"],
                       "org": acc["org"], "demo": True}
    return {"token": token, "session": SESSIONS[token]}


@router.post("/demo-register")
def demo_register(body: RegisterIn):
    """Demo-only registration kept in memory; no customer record is written."""
    email = body.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=400, detail="invalid email")
    if email in REGISTERED or any(v["account"] == email for v in DEMO_ACCOUNTS.values()):
        raise HTTPException(status_code=409, detail="account exists")
    password = "demo1234"
    REGISTERED[email] = {"account": email, "password": password, "name": body.name.strip(),
                         "company": body.company.strip()}
    token = _token()
    SESSIONS[token] = {"role": "customer", "account": email, "name": body.name.strip(),
                       "org": body.company.strip(), "demo": True}
    return {"token": token, "session": SESSIONS[token], "demo_password": password}


@router.get("/session")
def session_info(authorization: Optional[str] = Header(default=None)):
    return _session(_bearer(authorization))


@router.post("/logout")
def logout(authorization: Optional[str] = Header(default=None)):
    token = _bearer(authorization)
    SESSIONS.pop(token, None)
    return {"ok": True}


@router.get("/customer/requests")
def customer_requests(authorization: Optional[str] = Header(default=None)):
    _require(authorization, "customer")
    return {"items": [], "total": 0, "note": "phase-1 placeholder: no request records yet"}


@router.get("/admin/summary")
def admin_summary(authorization: Optional[str] = Header(default=None)):
    _require(authorization, "admin")
    return {"customers": 0, "open_requests": 0, "pending_delivery": 0,
            "note": "phase-1 placeholder: customer and request modules are not connected"}


@router.get("/data/summary")
def data_summary(authorization: Optional[str] = Header(default=None)):
    _require(authorization, "data")
    return {"my_tasks": 0, "raw_sources": 0, "deliveries": 0,
            "note": "phase-1 placeholder: task pipeline is not connected"}
