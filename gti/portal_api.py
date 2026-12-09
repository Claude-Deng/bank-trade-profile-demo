"""GEI customer-service API (phase 2).

Real customer accounts, sessions and requests stored in a dedicated SQLite
database (CS_DB_PATH). Nothing in this module reads or writes the GEI
intelligence database except the read-only data-dimension catalogue.
"""
from __future__ import annotations

import json
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import cs_catalog, cs_config, cs_db, cs_files, cs_mail, cs_security

router = APIRouter(prefix="/v1/portal", tags=["portal"])

STATUS_LABELS = {
    "submitted": {"zh": "已提交", "en": "Submitted", "vi": "Đã gửi"},
    "processing": {"zh": "处理中", "en": "Processing", "vi": "Đang xử lý"},
    "waiting_customer": {"zh": "等待客户补充", "en": "Waiting for customer", "vi": "Chờ khách bổ sung"},
    "completed": {"zh": "已完成", "en": "Completed", "vi": "Hoàn thành"},
    "closed": {"zh": "已关闭", "en": "Closed", "vi": "Đã đóng"},
}
CUSTOMER_STATUSES = ("submitted", "processing", "waiting_customer", "completed", "closed")


# --------------------------------------------------------------------- models
class RegisterIn(BaseModel):
    contact_name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=5, max_length=160)
    company_name: str = Field(min_length=1, max_length=160)
    phone: str = Field(default="", max_length=40)
    country: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=1, max_length=128)
    password_confirm: str = Field(min_length=1, max_length=128)


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=1, max_length=128)


class ProfileIn(BaseModel):
    contact_name: Optional[str] = Field(default=None, max_length=80)
    company_name: Optional[str] = Field(default=None, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=40)
    country: Optional[str] = Field(default=None, max_length=80)


class VerifyIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class ResendIn(BaseModel):
    email: str = Field(min_length=3, max_length=160)


class CompanyIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    reg_no: str = Field(default="", max_length=80)


class RequestIn(BaseModel):
    type: str
    title: str = Field(min_length=2, max_length=160)
    purpose: str = Field(default="", max_length=200)
    notes: str = Field(default="", max_length=3000)
    due_date: str = Field(default="", max_length=20)
    scope: Dict[str, Any]
    dimensions: Dict[str, Any]


class NoteIn(BaseModel):
    note: str = Field(min_length=1, max_length=3000)


# -------------------------------------------------------------------- helpers
def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _client_ip(request: Request) -> str:
    s = cs_config.settings()
    if s["trust_proxy"]:
        fwd = request.headers.get("x-forwarded-for", "")
        if fwd:
            return fwd.split(",")[0].strip()[:64]
    return request.client.host if request.client else ""


def _ua(request: Request) -> str:
    return request.headers.get("user-agent", "")[:300]


def _cookie_name() -> str:
    return cs_config.settings()["session_cookie"]


def _customer_payload(row, profile) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "email": row["email"],
        "status": row["status"],
        "email_verified": bool(row["email_verified_at"]),
        "email_verified_at": row["email_verified_at"],
        "contact_name": profile["contact_name"] if profile else "",
        "company_name": profile["company_name"] if profile else "",
        "phone": profile["phone"] if profile else "",
        "country": profile["country"] if profile else "",
        "created_at": row["created_at"],
        "last_login_at": row["last_login_at"],
    }


def _profile(con, customer_id: int):
    return con.execute("SELECT * FROM cs_customer_profiles WHERE customer_id = ?", (customer_id,)).fetchone()


def _identify(con, request: Request):
    token = request.cookies.get(_cookie_name())
    sess = cs_security.session_by_token(con, token)
    if not sess:
        raise HTTPException(status_code=401, detail="未登录或会话已过期")
    row = con.execute("SELECT * FROM cs_customers WHERE id = ?", (sess["customer_id"],)).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="账户不存在")
    if row["status"] == "disabled":
        raise HTTPException(status_code=403, detail="账户已停用")
    return row, sess


def auth_ctx(request: Request):
    cs_db.ensure_schema()
    con = cs_db.connect()
    try:
        row, sess = _identify(con, request)
        yield {"con": con, "customer": row, "session": sess}
    finally:
        con.close()


def _csrf(request: Request, sess) -> None:
    header = request.headers.get("x-csrf-token")
    if not cs_security.csrf_ok(sess, header):
        raise HTTPException(status_code=403, detail="CSRF 校验失败，请刷新页面后重试")


def _set_cookie(response: Response, token: str) -> None:
    kw = cs_security.cookie_kwargs()
    response.set_cookie(value=token, **kw)


def _clear_cookie(response: Response) -> None:
    kw = cs_security.cookie_kwargs()
    response.delete_cookie(key=kw["key"], path=kw["path"])


def _request_no() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    tail = "".join(secrets.choice(alphabet) for _ in range(6))
    return f"GEI-{stamp}-{tail}"


def _ensure_schema() -> None:
    cs_db.ensure_schema()


def _truthy(value: str) -> bool:
    return (value or "").lower() in {"1", "true", "yes", "on"}


# ------------------------------------------------------------------ meta/config
@router.get("/config")
def public_config():
    s = cs_config.settings()
    return {
        "environment": s["env"],
        "smtp": cs_mail.config_summary(),
        "max_upload_mb": s["max_upload_mb"],
        "allowed_ext": s["allowed_ext"],
        "dev_helpers": not s["production"],
    }


# ------------------------------------------------------------------- register
@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request):
    try:
        cs_config.settings()
    except RuntimeError:
        raise HTTPException(status_code=503, detail="生产配置不完整，注册暂不可用，请联系管理员")
    _ensure_schema()
    email = body.email.strip().lower()
    with cs_db.connect() as con:
        cs_security.rate_limit(con, "register_ip", _client_ip(request), _env_int("CS_RATE_REGISTER_IP", 10), 3600)
        cs_security.rate_limit(con, "register_email", email, _env_int("CS_RATE_REGISTER_EMAIL", 3), 3600)
        con.commit()
    email = (body.email or "").strip().lower()
    if not cs_security.valid_email(email):
        raise HTTPException(status_code=422, detail="邮箱格式不正确")
    if body.password != body.password_confirm:
        raise HTTPException(status_code=422, detail="两次输入的密码不一致")
    problem = cs_security.password_problem(body.password)
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    if not (body.country or "").strip():
        raise HTTPException(status_code=422, detail="请填写国家或地区")

    try:
        s = cs_config.settings()
    except RuntimeError:
        raise HTTPException(status_code=503, detail="生产配置不完整，注册暂不可用，请联系管理员")
    if s["production"] and not cs_config.smtp_configured(s):
        raise HTTPException(status_code=503, detail="邮件服务尚未配置，暂时无法完成注册，请联系管理员")
    con = cs_db.connect()
    try:
        exists = con.execute("SELECT id FROM cs_customers WHERE email = ?", (email,)).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="该邮箱已注册")
        stamp = cs_db.now_iso()
        auto = s["dev_auto_verify"]
        status = "active" if auto else "pending_verification"
        verified_at = stamp if auto else None
        cur = con.execute(
            "INSERT INTO cs_customers (email, password_hash, status, email_verified_at, created_at, updated_at)"
            " VALUES (?,?,?,?,?,?)",
            (email, cs_security.hash_password(body.password), status, verified_at, stamp, stamp),
        )
        cid = int(cur.lastrowid)
        con.execute(
            "INSERT INTO cs_customer_profiles (customer_id, contact_name, company_name, phone, country, created_at, updated_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (cid, body.contact_name.strip(), body.company_name.strip(), body.phone.strip(),
             body.country.strip(), stamp, stamp),
        )
        verification = "dev_auto"
        dev_link = ""
        if not auto:
            token = cs_security.new_token(32)
            con.execute(
                "INSERT INTO cs_email_tokens (customer_id, token_hash, purpose, expires_at, created_at)"
                " VALUES (?,?,?,?,?)",
                (cid, cs_security.token_digest(token), "verify_email",
                 cs_security.iso(cs_security.now() + timedelta(hours=24)), stamp),
            )
            con.commit()
            if cs_config.smtp_configured(s):
                try:
                    cs_mail.send_verification(email, token, body.contact_name)
                    verification = "sent"
                except cs_mail.MailDeliveryError:
                    verification = "failed"
            else:
                verification = "not_configured"
                if not s["production"]:
                    dev_link = cs_mail.verification_link(token)
        con.commit()
        cs_security.audit(con, "register", "customer", cid, "customer", cid, _client_ip(request),
                          f"verification={verification}")
        row = con.execute("SELECT * FROM cs_customers WHERE id = ?", (cid,)).fetchone()
        profile = _profile(con, cid)
        return {
            "customer": _customer_payload(row, profile),
            "verification": verification,
            "smtp": cs_mail.config_summary(),
            "dev_verification_link": dev_link,
            "message": {
                "sent": "验证邮件已发送，请查收后完成验证。",
                "not_configured": "邮件服务尚未配置，验证邮件未发送。账户已创建，但需配置 SMTP 后才能完成验证。",
                "failed": "验证邮件发送失败，请稍后在登录页重新发送。",
                "dev_auto": "开发模式已自动完成邮箱验证。",
            }[verification],
        }
    finally:
        con.close()


@router.post("/verify-email")
def verify_email(body: VerifyIn, request: Request):
    _ensure_schema()
    with cs_db.connect() as con:
        cs_security.rate_limit(con, "verify_ip", _client_ip(request), _env_int("CS_RATE_VERIFY_IP", 20), 3600)
        con.commit()
    con = cs_db.connect()
    try:
        row = con.execute(
            "SELECT * FROM cs_email_tokens WHERE token_hash = ? AND purpose = 'verify_email'",
            (cs_security.token_digest(body.token.strip()),),
        ).fetchone()
        if not row or row["used_at"]:
            raise HTTPException(status_code=400, detail="验证链接无效或已使用")
        exp = cs_security.parse_iso(row["expires_at"])
        if not exp or exp <= cs_security.now():
            raise HTTPException(status_code=400, detail="验证链接已过期，请重新发送")
        stamp = cs_db.now_iso()
        with con:
            con.execute("UPDATE cs_email_tokens SET used_at = ? WHERE id = ?", (stamp, row["id"]))
            con.execute(
                "UPDATE cs_customers SET email_verified_at = ?, status = 'active', updated_at = ?"
                " WHERE id = ? AND status != 'disabled'",
                (stamp, stamp, row["customer_id"]),
            )
        cs_security.audit(con, "verify_email", "customer", row["customer_id"], "customer",
                          row["customer_id"], _client_ip(request))
        return {"ok": True, "message": "邮箱验证完成，请登录。"}
    finally:
        con.close()


@router.post("/resend-verification")
def resend_verification(body: ResendIn, request: Request):
    _ensure_schema()
    email = body.email.strip().lower()
    with cs_db.connect() as con:
        cs_security.rate_limit(con, "resend_ip", _client_ip(request), _env_int("CS_RATE_RESEND_IP", 10), 3600)
        cs_security.rate_limit(con, "resend_email", email, _env_int("CS_RATE_RESEND_EMAIL", 3), 3600)
        con.commit()
    email = (body.email or "").strip().lower()
    s = cs_config.settings()
    con = cs_db.connect()
    try:
        row = con.execute("SELECT * FROM cs_customers WHERE email = ?", (email,)).fetchone()
        generic = {"ok": True, "message": "如果该邮箱存在且未验证，我们已重新生成验证链接。"}
        if not row or row["email_verified_at"] or row["status"] == "disabled":
            return generic
        # 60s cooldown: repeated clicks must not send repeated mail
        if cs_security.recent_token_issued(con, row["id"], 60):
            return generic
        if not cs_config.smtp_configured(s):
            raise HTTPException(status_code=503, detail="邮件服务尚未配置，无法发送验证邮件")
        token = cs_security.new_token(32)
        stamp = cs_db.now_iso()
        with con:
            cs_security.invalidate_unused_tokens(con, row["id"])
            con.execute(
                "INSERT INTO cs_email_tokens (customer_id, token_hash, purpose, expires_at, created_at)"
                " VALUES (?,?,?,?,?)",
                (row["id"], cs_security.token_digest(token), "verify_email",
                 cs_security.iso(cs_security.now() + timedelta(hours=24)), stamp),
            )
        profile = _profile(con, row["id"])
        try:
            cs_mail.send_verification(email, token, profile["contact_name"] if profile else "")
        except cs_mail.MailDeliveryError:
            raise HTTPException(status_code=502, detail="验证邮件发送失败，请稍后再试")
        return generic
    finally:
        con.close()


# ----------------------------------------------------------------------- login
@router.post("/login")
def login(body: LoginIn, request: Request, response: Response):
    _ensure_schema()
    email = (body.email or "").strip().lower()
    s = cs_config.settings()
    con = cs_db.connect()
    try:
        row = con.execute("SELECT * FROM cs_customers WHERE email = ?", (email,)).fetchone()
        ip = _client_ip(request)
        if cs_security.recent_failures_by_ip(con, ip, minutes=15) >= 30:
            raise HTTPException(status_code=423, detail="尝试次数过多，请稍后再试")
        locked = cs_security.parse_iso(row["locked_until"]) if row else None
        if locked and locked > cs_security.now():
            raise HTTPException(status_code=423, detail="尝试次数过多，账户暂时锁定，请稍后再试")
        if not row:
            cs_security.record_attempt(con, email, ip, False)
            raise HTTPException(status_code=401, detail="邮箱或密码不正确")
        if row["status"] == "disabled":
            raise HTTPException(status_code=403, detail="账户已停用，请联系客户服务")
        if not cs_security.verify_password(row["password_hash"], body.password):
            failures = cs_security.recent_failures(con, email, minutes=s["login_lock_minutes"]) + 1
            cs_security.record_attempt(con, email, ip, False)
            if failures >= s["login_max_fails"]:
                until = cs_security.iso(cs_security.now() + timedelta(minutes=s["login_lock_minutes"]))
                with con:
                    con.execute("UPDATE cs_customers SET locked_until = ?, failed_login_count = ? WHERE id = ?",
                                (until, failures, row["id"]))
                cs_security.audit(con, "login_locked", "customer", row["id"], "customer", row["id"], ip,
                                  f"failures={failures}")
                raise HTTPException(status_code=423, detail="尝试次数过多，账户已临时锁定")
            with con:
                con.execute("UPDATE cs_customers SET failed_login_count = ? WHERE id = ?", (failures, row["id"]))
            cs_security.audit(con, "login_failed", "customer", row["id"], "customer", row["id"], ip)
            raise HTTPException(status_code=401, detail="邮箱或密码不正确")
        if not row["email_verified_at"]:
            raise HTTPException(status_code=403, detail="邮箱尚未验证，请先完成邮箱验证")

        session = cs_security.create_session(con, row["id"], ip, _ua(request))
        stamp = cs_db.now_iso()
        with con:
            con.execute("UPDATE cs_customers SET failed_login_count = 0, locked_until = NULL,"
                        " last_login_at = ?, updated_at = ? WHERE id = ?", (stamp, stamp, row["id"]))
        cs_security.record_attempt(con, email, ip, True)
        cs_security.audit(con, "login", "customer", row["id"], "customer", row["id"], ip)
        _set_cookie(response, session["token"])
        fresh = con.execute("SELECT * FROM cs_customers WHERE id = ?", (row["id"],)).fetchone()
        return {
            "customer": _customer_payload(fresh, _profile(con, row["id"])),
            "csrf": session["csrf"],
            "expires_at": session["expires_at"],
        }
    finally:
        con.close()


@router.post("/logout")
def logout(request: Request, response: Response, ctx=Depends(auth_ctx)):
    _csrf(request, ctx["session"])
    con = ctx["con"]
    cs_security.revoke_session(con, ctx["session"]["id"])
    cs_security.audit(con, "logout", "customer", ctx["customer"]["id"], "session",
                      ctx["session"]["id"], _client_ip(request))
    _clear_cookie(response)
    return {"ok": True}


@router.get("/session")
def session_info(request: Request, ctx=Depends(auth_ctx)):
    con = ctx["con"]
    return {
        "customer": _customer_payload(ctx["customer"], _profile(con, ctx["customer"]["id"])),
        "csrf": ctx["session"]["csrf_token"],
        "expires_at": ctx["session"]["expires_at"],
    }


# ----------------------------------------------------------------------- me
@router.get("/me")
def get_me(ctx=Depends(auth_ctx)):
    con = ctx["con"]
    return {"customer": _customer_payload(ctx["customer"], _profile(con, ctx["customer"]["id"]))}


@router.patch("/me")
def patch_me(body: ProfileIn, request: Request, ctx=Depends(auth_ctx)):
    _csrf(request, ctx["session"])
    con, cid = ctx["con"], ctx["customer"]["id"]
    fields = {}
    for key in ("contact_name", "company_name", "phone", "country"):
        value = getattr(body, key)
        if value is not None:
            if key in {"contact_name", "company_name", "country"} and not value.strip():
                raise HTTPException(status_code=422, detail=f"{key} 不能为空")
            fields[key] = value.strip()
    if fields:
        sets = ", ".join(f"{k} = ?" for k in fields)
        with con:
            con.execute(f"UPDATE cs_customer_profiles SET {sets}, updated_at = ? WHERE customer_id = ?",
                        (*fields.values(), cs_db.now_iso(), cid))
        cs_security.audit(con, "profile_update", "customer", cid, "customer", cid, _client_ip(request),
                          ",".join(fields))
    row = con.execute("SELECT * FROM cs_customers WHERE id = ?", (cid,)).fetchone()
    return {"customer": _customer_payload(row, _profile(con, cid))}


# ------------------------------------------------------------------ catalogue
@router.get("/catalog")
def catalog():
    return cs_catalog.catalogue()


# ---------------------------------------------------------------- dashboard
@router.get("/dashboard")
def dashboard(ctx=Depends(auth_ctx)):
    con, cid = ctx["con"], ctx["customer"]["id"]
    rows = con.execute(
        "SELECT status, COUNT(*) AS n FROM cs_requests WHERE customer_id = ? GROUP BY status", (cid,)
    ).fetchall()
    by = {r["status"]: int(r["n"]) for r in rows}
    total = sum(by.values())
    files = con.execute("SELECT COUNT(*) FROM cs_files WHERE customer_id = ?", (cid,)).fetchone()[0]
    return {
        "total": total,
        "by_status": {k: by.get(k, 0) for k in CUSTOMER_STATUSES},
        "files": int(files),
        "status_labels": STATUS_LABELS,
    }


# ------------------------------------------------------------------ requests
def _scope_validate(body: RequestIn) -> Dict[str, Any]:
    if body.type not in {"enterprise", "industry"}:
        raise HTTPException(status_code=422, detail="查询类型必须是 enterprise 或 industry")
    scope = body.scope or {}
    if body.type == "enterprise":
        raw = scope.get("companies")
        if not isinstance(raw, list) or not raw:
            raise HTTPException(status_code=422, detail="请至少添加一家企业")
        if len(raw) > 200:
            raise HTTPException(status_code=422, detail="单次需求最多 200 家企业")
        companies: List[Dict[str, str]] = []
        for item in raw:
            if not isinstance(item, dict):
                raise HTTPException(status_code=422, detail="企业列表格式不正确")
            name = str(item.get("name") or "").strip()
            reg = str(item.get("reg_no") or "").strip()
            if not name:
                raise HTTPException(status_code=422, detail="企业名称不能为空")
            if len(name) > 200 or len(reg) > 80:
                raise HTTPException(status_code=422, detail="企业名称或注册号过长")
            companies.append({"name": name, "reg_no": reg})
        return {"type": "enterprise", "companies": companies}
    country = str(scope.get("country") or "").strip()
    if not country:
        raise HTTPException(status_code=422, detail="请选择国家或地区")
    industry = str(scope.get("industry") or "").strip()
    if not industry:
        raise HTTPException(status_code=422, detail="请选择行业")
    filters = scope.get("filters") or {}
    if not isinstance(filters, dict):
        raise HTTPException(status_code=422, detail="筛选条件格式不正确")
    clean_filters = {}
    for k, v in list(filters.items())[:20]:
        key = str(k)[:40]
        val = str(v)[:120]
        if val:
            clean_filters[key] = val
    return {
        "type": "industry",
        "country": country[:80],
        "industry": industry[:120],
        "sub_industry": str(scope.get("sub_industry") or "")[:120],
        "filters": clean_filters,
    }


def _request_row(con, cid: int, no: str):
    row = con.execute("SELECT * FROM cs_requests WHERE request_no = ? AND customer_id = ?",
                      (no, cid)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="需求不存在")
    return row


def _request_detail(con, row) -> Dict[str, Any]:
    companies = con.execute(
        "SELECT name, reg_no, position FROM cs_request_companies WHERE request_id = ? ORDER BY position, id",
        (row["id"],),
    ).fetchall()
    files = con.execute(
        "SELECT id, original_name, size_bytes, content_type, sha256, created_at FROM cs_files"
        " WHERE request_id = ? AND customer_id = ? ORDER BY id", (row["id"], row["customer_id"]),
    ).fetchall()
    events = con.execute(
        "SELECT kind, note, created_at FROM cs_request_events WHERE request_id = ? ORDER BY id",
        (row["id"],),
    ).fetchall()
    dimensions = json.loads(row["dimensions_json"] or "{}")
    return {
        "request_no": row["request_no"],
        "type": row["type"],
        "title": row["title"],
        "purpose": row["purpose"],
        "notes": row["notes"],
        "due_date": row["due_date"],
        "status": row["status"],
        "status_label": STATUS_LABELS.get(row["status"], STATUS_LABELS["submitted"]),
        "submitted_at": row["submitted_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "scope": json.loads(row["scope_json"] or "{}"),
        "companies": [dict(c) for c in companies],
        "dimensions": dimensions,
        "dimension_summary": cs_catalog.dimension_summary(dimensions),
        "files": [dict(f) for f in files],
        "events": [dict(e) for e in events],
    }


@router.post("/requests", status_code=201)
def create_request(body: RequestIn, request: Request, ctx=Depends(auth_ctx)):
    _csrf(request, ctx["session"])
    con, cid = ctx["con"], ctx["customer"]["id"]
    scope = _scope_validate(body)
    dimensions, err = cs_catalog.validate_dimensions(body.dimensions)
    if err:
        raise HTTPException(status_code=422, detail=err)
    due = (body.due_date or "").strip()
    if due:
        try:
            datetime.strptime(due, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=422, detail="期望交付日期格式应为 YYYY-MM-DD")

    stamp = cs_db.now_iso()
    rid = None
    for _ in range(5):
        candidate = _request_no()
        try:
            with con:
                cur = con.execute(
                    "INSERT INTO cs_requests (request_no, customer_id, type, title, purpose, notes, due_date,"
                    " scope_json, dimensions_json, status, submitted_at, created_at, updated_at)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (candidate, cid, body.type, body.title.strip(), body.purpose.strip(), body.notes.strip(), due,
                     json.dumps(scope, ensure_ascii=False), json.dumps(dimensions, ensure_ascii=False),
                     "submitted", stamp, stamp, stamp),
                )
                rid = int(cur.lastrowid)
                for i, c in enumerate(scope.get("companies", [])):
                    con.execute(
                        "INSERT INTO cs_request_companies (request_id, name, reg_no, position) VALUES (?,?,?,?)",
                        (rid, c["name"], c["reg_no"], i),
                    )
                con.execute(
                    "INSERT INTO cs_request_events (request_id, actor_type, actor_id, kind, note, created_at)"
                    " VALUES (?,?,?,?,?,?)", (rid, "customer", cid, "submitted", "", stamp),
                )
                cs_security.audit(con, "request_create", "customer", cid, "request", candidate,
                                  _client_ip(request), f"type={body.type} modules={','.join(dimensions)}")
            no = candidate
            break
        except sqlite3.IntegrityError:
            rid = None
            continue
    if rid is None:
        raise HTTPException(status_code=500, detail="需求编号生成失败，请重试")

    row = con.execute("SELECT * FROM cs_requests WHERE id = ?", (rid,)).fetchone()
    return _request_detail(con, row)


@router.get("/requests")
def list_requests(page: int = Query(default=1, ge=1), page_size: int = Query(default=10, ge=1, le=50),
                  ctx=Depends(auth_ctx)):
    con, cid = ctx["con"], ctx["customer"]["id"]
    total = con.execute("SELECT COUNT(*) FROM cs_requests WHERE customer_id = ?", (cid,)).fetchone()[0]
    rows = con.execute(
        "SELECT request_no, type, title, status, submitted_at, updated_at FROM cs_requests"
        " WHERE customer_id = ? ORDER BY id DESC LIMIT ? OFFSET ?",
        (cid, page_size, (page - 1) * page_size),
    ).fetchall()
    items = []
    for r in rows:
        item = dict(r)
        item["status_label"] = STATUS_LABELS.get(r["status"], STATUS_LABELS["submitted"])
        item["file_count"] = con.execute(
            "SELECT COUNT(*) FROM cs_files f JOIN cs_requests q ON q.id = f.request_id"
            " WHERE q.request_no = ? AND q.customer_id = ?", (r["request_no"], cid)
        ).fetchone()[0]
        items.append(item)
    return {"items": items, "total": int(total), "page": page, "page_size": page_size,
            "pages": max(1, (int(total) + page_size - 1) // page_size)}


@router.get("/requests/{request_no}")
def get_request(request_no: str, ctx=Depends(auth_ctx)):
    con, cid = ctx["con"], ctx["customer"]["id"]
    return _request_detail(con, _request_row(con, cid, request_no))


@router.post("/requests/{request_no}/notes", status_code=201)
def add_note(request_no: str, body: NoteIn, request: Request, ctx=Depends(auth_ctx)):
    _csrf(request, ctx["session"])
    con, cid = ctx["con"], ctx["customer"]["id"]
    row = _request_row(con, cid, request_no)
    stamp = cs_db.now_iso()
    with con:
        con.execute(
            "INSERT INTO cs_request_events (request_id, actor_type, actor_id, kind, note, created_at)"
            " VALUES (?,?,?,?,?,?)", (row["id"], "customer", cid, "note_added", body.note.strip(), stamp),
        )
        con.execute("UPDATE cs_requests SET updated_at = ? WHERE id = ?", (stamp, row["id"]))
    cs_security.audit(con, "request_note", "customer", cid, "request", request_no, _client_ip(request))
    fresh = con.execute("SELECT * FROM cs_requests WHERE id = ?", (row["id"],)).fetchone()
    return _request_detail(con, fresh)


@router.post("/requests/{request_no}/files", status_code=201)
def upload_request_file(request_no: str, request: Request, file: UploadFile = File(...),
                        ctx=Depends(auth_ctx)):
    _csrf(request, ctx["session"])
    con, cid = ctx["con"], ctx["customer"]["id"]
    row = _request_row(con, cid, request_no)
    try:
        meta = cs_files.store_upload(file, cid)
    except cs_files.UploadTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc))
    except cs_files.UploadError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    duplicate = con.execute(
        "SELECT * FROM cs_files WHERE request_id = ? AND customer_id = ? AND sha256 = ?",
        (row["id"], cid, meta["sha256"]),
    ).fetchone()
    if duplicate:
        cs_files.discard_file(meta)
        return {
            "id": duplicate["id"],
            "original_name": duplicate["original_name"],
            "size_bytes": duplicate["size_bytes"],
            "content_type": duplicate["content_type"],
            "sha256": duplicate["sha256"],
            "duplicate": True,
        }
    stamp = cs_db.now_iso()
    try:
        with con:
            file_id = cs_files.insert_file(con, cid, row["id"], meta)
            con.execute(
                "INSERT INTO cs_request_events (request_id, actor_type, actor_id, kind, note, created_at)"
                " VALUES (?,?,?,?,?,?)", (row["id"], "customer", cid, "file_uploaded", meta["original_name"], stamp),
            )
            con.execute("UPDATE cs_requests SET updated_at = ? WHERE id = ?", (stamp, row["id"]))
            cs_security.audit(con, "file_upload", "customer", cid, "request", request_no, _client_ip(request),
                              meta["original_name"])
    except Exception:
        cs_files.discard_file(meta)
        raise
    return {
        "id": file_id,
        "original_name": meta["original_name"],
        "size_bytes": meta["size_bytes"],
        "content_type": meta["content_type"],
        "sha256": meta["sha256"],
    }


@router.get("/files/{file_id}")
def download_file(file_id: int, ctx=Depends(auth_ctx)):
    con, cid = ctx["con"], ctx["customer"]["id"]
    row = con.execute("SELECT * FROM cs_files WHERE id = ? AND customer_id = ?", (file_id, cid)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="文件不存在")
    try:
        path = cs_files.resolve_download(row["stored_name"])
    except cs_files.UploadError:
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(
        path,
        media_type=row["content_type"] or "application/octet-stream",
        filename=row["original_name"],
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )


# ------------------------------------------------------------- dev utilities
@router.get("/dev/verification-link")
def dev_verification_link(email: str = Query(min_length=3)):
    s = cs_config.settings()
    if s["production"]:
        raise HTTPException(status_code=404, detail="Not found")
    con = cs_db.connect()
    try:
        row = con.execute("SELECT id, email FROM cs_customers WHERE email = ?",
                          ((email or "").strip().lower(),)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="账户不存在")
        token = cs_security.new_token(32)
        stamp = cs_db.now_iso()
        with con:
            cs_security.invalidate_unused_tokens(con, row["id"])
            con.execute(
                "INSERT INTO cs_email_tokens (customer_id, token_hash, purpose, expires_at, created_at)"
                " VALUES (?,?,?,?,?)",
                (row["id"], cs_security.token_digest(token), "verify_email",
                 cs_security.iso(cs_security.now() + timedelta(hours=24)), stamp),
            )
        return {"link": cs_mail.verification_link(token), "token": token,
                "note": "开发模式辅助接口，生产环境不可用。"}
    finally:
        con.close()
