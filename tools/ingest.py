"""Apply a sniffed profile to a messy workbook and write canonical records.

Deliberately boring: read the confirmed profile, pull the mapped columns, apply
the few transforms a human would apply by hand, drop rows that cannot be used,
and print a quality report. Every dropped row keeps its reason.

Usage:
    python ingest.py samples/A_标题单位万元.xlsx --profile profiles/client_a.json --out out/A.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

TOTAL = re.compile(r"(合计|小计|总计|total|subtotal)", re.I)
REQUIRED = ["entity_name", "month", "amount"]
OUT_FIELDS = ["entity_name", "uscc", "month", "direction", "hs_code",
              "partner_country", "currency", "amount", "quantity", "weight"]

COUNTRY_ALIASES = {
    "us": "美国", "usa": "美国", "united states": "美国", "美国": "美国",
    "jp": "日本", "japan": "日本", "日本": "日本",
    "sg": "新加坡", "singapore": "新加坡", "新加坡": "新加坡",
    "my": "马来西亚", "malaysia": "马来西亚", "马来西亚": "马来西亚",
    "th": "泰国", "thailand": "泰国", "泰国": "泰国",
    "vn": "越南", "vietnam": "越南", "việt nam": "越南", "越南": "越南",
    "de": "德国", "germany": "德国", "德国": "德国",
    "in": "印度", "india": "印度", "印度": "印度",
    "id": "印度尼西亚", "indonesia": "印度尼西亚", "印度尼西亚": "印度尼西亚",
    "ru": "俄罗斯", "russia": "俄罗斯", "俄罗斯": "俄罗斯",
    "br": "巴西", "brazil": "巴西", "巴西": "巴西",
    "mx": "墨西哥", "mexico": "墨西哥", "墨西哥": "墨西哥",
    "kr": "韩国", "korea": "韩国", "韩国": "韩国",
}


def _text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d")
    return str(v).strip()


def _num(v, scale=1):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v) * scale
    t = str(v).replace(",", "").replace(" ", "")
    t = t.replace("$", "").replace("¥", "").replace("€", "").replace("￥", "")
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    try:
        return (float(t)) * scale
    except ValueError:
        return None


def _month(v):
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.strftime("%Y-%m")
    t = str(v).strip()
    m = re.match(r"(\d{4})[-/年.]?\s*(\d{1,2})", t)
    if m:
        return "%04d-%02d" % (int(m.group(1)), int(m.group(2)))
    return None


def _country(v):
    t = _text(v).lower().strip()
    return COUNTRY_ALIASES.get(t, _text(v))


def ingest(path: str, profile_path: str, out_path: str) -> dict:
    prof = json.loads(Path(profile_path).read_text(encoding="utf-8"))
    by_sheet: dict[str, list[dict]] = {}
    for col in prof["columns"]:
        by_sheet.setdefault(col["sheet"], []).append(col)

    wb = load_workbook(path, data_only=True)
    kept, rejected = [], []
    blocks: dict[tuple, list[dict]] = {}
    for col in prof["columns"]:
        blocks.setdefault((col["sheet"], col["header_row"]), []).append(col)

    for (sheet, header_row), cols in blocks.items():
        ws = wb[sheet]
        scale = max((c.get("unit_scale") or 1 for c in cols), default=1)
        mapped = [c for c in cols if c["field"]]
        r = min(c.get("data_start") or header_row + 1 for c in cols)
        blank_run = 0
        while r <= ws.max_row:
            values = {c["field"]: ws.cell(row=r, column=_col_index(c["column"])).value for c in mapped}
            flat = [_text(v) for v in values.values()]
            if all(v == "" for v in flat):
                blank_run += 1
                if blank_run >= 1:
                    break
                r += 1
                continue
            blank_run = 0
            if any(TOTAL.search(v) for v in flat if v):
                r += 1
                continue
            rec = {
                "entity_name": _text(values.get("entity_name")),
                "uscc": _text(values.get("uscc")),
                "month": _month(values.get("month") or values.get("date")),
                "direction": _text(values.get("direction")),
                "hs_code": re.sub(r"\D", "", _text(values.get("hs_code"))) or "",
                "partner_country": _country(values.get("partner_country")),
                "currency": _text(values.get("currency")).upper(),
                "amount": _num(values.get("amount"), scale),
                "quantity": _num(values.get("quantity")),
                "weight": _num(values.get("weight")),
            }
            missing = [f for f in REQUIRED if not rec.get(f)]
            if missing:
                rejected.append({"row": r, "sheet": sheet, "reason": "缺 " + "/".join(missing), "raw": flat})
            else:
                kept.append(rec)
            r += 1

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=OUT_FIELDS)
        w.writeheader()
        w.writerows(kept)

    unmapped = [f"{c['column']}:{c['header']}" for c in prof["columns"] if not c["field"]]
    report = {
        "source": Path(path).name,
        "rows_in": len(kept) + len(rejected),
        "rows_out": len(kept),
        "rejected": len(rejected),
        "unmapped_columns": unmapped,
        "rejected_samples": rejected[:5],
        "null_rate": {f: round(sum(1 for x in kept if not x[f]) / max(1, len(kept)) * 100, 1) for f in OUT_FIELDS},
    }
    return report


def _col_index(letter: str) -> int:
    n = 0
    for ch in letter:
        n = n * 26 + (ord(ch) - 64)
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--profile", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rep = ingest(args.path, args.profile, args.out)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
