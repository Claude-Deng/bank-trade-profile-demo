"""Private storage for customer-uploaded attachments.

Files live outside the web root (CS_UPLOAD_DIR) under a per-customer folder and
are only reachable through an authenticated, ownership-checked download route.
"""
from __future__ import annotations

import hashlib
import os
import re
import uuid
from pathlib import Path
from typing import Any, Dict, Tuple

from fastapi import UploadFile

from . import cs_config
from .cs_db import now_iso

_UNSAFE = re.compile(r"[\x00-\x1f\x7f/\\:*?\"<>|]")


class UploadError(ValueError):
    pass


class UploadTooLarge(UploadError):
    pass


def safe_original_name(name: str) -> str:
    base = os.path.basename((name or "").replace("\\", "/"))
    base = _UNSAFE.sub("_", base).strip(" .")
    if not base:
        base = "attachment"
    return base[:160]


def extension_of(name: str) -> str:
    return Path(name).suffix.lower()


def _sniff_ok(ext: str, head: bytes) -> bool:
    if ext == ".pdf":
        return head.startswith(b"%PDF")
    if ext == ".png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in {".jpg", ".jpeg"}:
        return head.startswith(b"\xff\xd8\xff")
    if ext in {".docx", ".xlsx", ".pptx"}:
        return head.startswith(b"PK\x03\x04")
    if ext in {".doc", ".xls"}:
        return head.startswith(b"\xd0\xcf\x11\xe0")
    if ext in {".txt", ".csv"}:
        return b"\x00" not in head
    return False


def _dest(customer_id: int, ext: str) -> Tuple[Path, str]:
    s = cs_config.settings()
    folder = Path(s["upload_dir"]) / f"customer_{int(customer_id)}"
    folder.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}{ext}"
    return folder / stored, stored


def store_upload(upload: UploadFile, customer_id: int) -> Dict[str, Any]:
    """Stream the upload to disk. No database writes happen here.

    The caller owns the transaction: if the DB write fails it must call
    discard_file(meta) so a failed request never leaves a file behind.
    """
    s = cs_config.settings()
    original = safe_original_name(upload.filename or "")
    ext = extension_of(original)
    if ext not in s["allowed_ext"]:
        raise UploadError(f"不支持的文件类型: {ext or '未知'}（允许: {', '.join(s['allowed_ext'])}）")

    limit = int(s["max_upload_mb"]) * 1024 * 1024
    dest, stored = _dest(customer_id, ext)
    rel_name = f"customer_{int(customer_id)}/{stored}"
    digest = hashlib.sha256()
    size = 0
    head = b""
    tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        with open(tmp, "wb") as out:
            while True:
                chunk = upload.file.read(1024 * 1024)
                if not chunk:
                    break
                if not head:
                    head = chunk[:16]
                size += len(chunk)
                if size > limit:
                    raise UploadTooLarge(f"文件超过 {s['max_upload_mb']} MB 限制")
                digest.update(chunk)
                out.write(chunk)
        if size == 0:
            raise UploadError("文件为空")
        if not _sniff_ok(ext, head):
            raise UploadError("文件内容与扩展名不匹配")
        os.replace(tmp, dest)
    except Exception:
        for p in (tmp, dest):
            try:
                if p.exists():
                    p.unlink()
            except OSError:
                pass
        raise
    return {
        "stored_name": rel_name,
        "original_name": original,
        "size_bytes": size,
        "content_type": upload.content_type or "",
        "sha256": digest.hexdigest(),
    }


def insert_file(con, customer_id: int, request_id: int | None, meta: Dict[str, Any]) -> int:
    cur = con.execute(
        "INSERT INTO cs_files (customer_id, request_id, stored_name, original_name, content_type,"
        " size_bytes, sha256, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (customer_id, request_id, meta["stored_name"], meta["original_name"], meta["content_type"],
         meta["size_bytes"], meta["sha256"], now_iso()),
    )
    return int(cur.lastrowid)


def discard_file(meta: Dict[str, Any]) -> None:
    try:
        path = resolve_download(meta["stored_name"])
        if path.exists():
            path.unlink()
    except Exception:
        pass


def save_upload(con, upload: UploadFile, customer_id: int, request_id: int | None) -> Dict[str, Any]:
    meta = store_upload(upload, customer_id)
    meta["id"] = insert_file(con, customer_id, request_id, meta)
    con.commit()
    return {
        "id": meta["id"],
        "original_name": meta["original_name"],
        "size_bytes": meta["size_bytes"],
        "content_type": meta["content_type"],
        "sha256": meta["sha256"],
    }


def resolve_download(stored_name: str) -> Path:
    """Map a stored name to a path and guarantee it stays inside the root."""
    s = cs_config.settings()
    root = Path(s["upload_dir"]).resolve()
    candidate = (root / stored_name).resolve()
    if root not in candidate.parents:
        raise UploadError("非法文件路径")
    if not candidate.is_file():
        raise UploadError("文件不存在")
    return candidate
