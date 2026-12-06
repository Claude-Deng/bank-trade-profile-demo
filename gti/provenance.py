"""Provenance descriptors shared by API and UI."""
from __future__ import annotations

LABELS = {
    "official_verified": {"en": "Official verified", "zh": "官方已核验", "vi": "Đã xác minh chính thức", "tone": "ok"},
    "public_source": {"en": "Public source", "zh": "公开来源", "vi": "Nguồn công khai", "tone": "ok"},
    "synthetic_generated": {"en": "Synthetic generated", "zh": "合成生成", "vi": "Tổng hợp tự sinh", "tone": "warn"},
    "synthetic_curated": {"en": "Synthetic curated", "zh": "合成精编", "vi": "Tổng hợp biên soạn", "tone": "warn"},
    "synthetic_inferred": {"en": "Synthetic inferred", "zh": "合成推断", "vi": "Tổng hợp suy luận", "tone": "warn"},
    "unknown": {"en": "Unknown", "zh": "未知", "vi": "Không rõ", "tone": "muted"},
}

STATUS = {
    "verified": {"en": "Verified", "zh": "已核验", "vi": "Đã xác minh", "tone": "ok"},
    "unverified": {"en": "Unverified", "zh": "未核验", "vi": "Chưa xác minh", "tone": "muted"},
    "inferred": {"en": "Inferred", "zh": "推断", "vi": "Suy luận", "tone": "warn"},
    "synthetic": {"en": "Synthetic", "zh": "合成", "vi": "Tổng hợp", "tone": "warn"},
}


def describe(row) -> dict:
    """Build a provenance block from a row dict (sqlite3.Row or dict)."""
    def g(k, d=None):
        try:
            return row[k] if row[k] is not None else d
        except (IndexError, KeyError):
            return d

    st = g("source_type", "unknown")
    vs = g("verification_status", "unverified")
    return {
        "source_id": g("source_id"),
        "source_type": st,
        "source_type_label": LABELS.get(st, LABELS["unknown"]),
        "verification_status": vs,
        "verification_label": STATUS.get(vs, STATUS["unverified"]),
        "confidence": round(float(g("confidence", 0) or 0), 2),
        "as_of": g("as_of"),
        "evidence_description": g("evidence_description"),
    }


def summary(conn) -> dict:
    tables = ("entities", "trade_records", "entity_events", "ip_assets", "legal_cases",
              "penalties", "licenses", "shareholders", "officers")
    out = {"tables": {}, "source_types": {}, "verification": {}, "total_rows": 0}
    for t in tables:
        try:
            rows = conn.execute(
                "SELECT source_type, verification_status, COUNT(*) n, AVG(confidence) c "
                "FROM %s GROUP BY 1,2" % t).fetchall()
        except Exception:
            continue
        n = sum(r[2] for r in rows)
        out["total_rows"] += n
        out["tables"][t] = {"rows": n, "classes": [
            {"source_type": r[0], "verification_status": r[1], "rows": r[2],
             "confidence": round(r[3] or 0, 2)} for r in rows]}
        for r in rows:
            out["source_types"][r[0]] = out["source_types"].get(r[0], 0) + r[2]
            out["verification"][r[1]] = out["verification"].get(r[1], 0) + r[2]
    return out
