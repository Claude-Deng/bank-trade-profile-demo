"""Sniff a messy spreadsheet: find the header, split stacked tables, guess fields.

The point is not to be clever for every client. It is to turn "one client, one
parser" into "one profile file per client", where the profile is small enough
for a human to read and confirm.

Usage:
    python sniff.py samples/A_标题单位万元.xlsx
    python sniff.py samples/A_标题单位万元.xlsx --profile profiles/client_a.json
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

# ---------------------------------------------------------------- canonical fields
FIELDS = {
    "entity_name": {
        "label": "企业名称",
        "headers": ["企业名称", "公司名称", "客户名称", "名称", "entity", "company", "name", "企业"],
    },
    "uscc": {
        "label": "统一社会信用代码",
        "headers": ["统一社会信用代码", "信用代码", "社会信用代码", "uscc", "credit code", "代码", "税号"],
    },
    "month": {"label": "申报月", "headers": ["月份", "申报月", "申报月份", "所属期", "期间", "month", "period"]},
    "date": {"label": "申报日期", "headers": ["日期", "出口日期", "进口日期", "报关日期", "date"]},
    "direction": {"label": "进出口方向", "headers": ["进出口", "方向", "贸易方式", "进出口别", "direction", "trade type"]},
    "hs_code": {"label": "HS 编码", "headers": ["hs编码", "hs", "商品编码", "编码", "税则号", "hs code", "商品编号"]},
    "partner_country": {"label": "伙伴国", "headers": ["目的国", "国别", "国家", "贸易国", "伙伴国", "country", "destination"]},
    "currency": {"label": "币种", "headers": ["币种", "币别", "货币", "currency", "ccy"]},
    "amount": {"label": "金额", "headers": ["金额", "金额(万元)", "总价", "成交金额", "美元金额", "amount", "value", "price"]},
    "quantity": {"label": "数量", "headers": ["数量", "件数", "quantity", "qty"]},
    "weight": {"label": "重量", "headers": ["重量", "重量(kg)", "毛重", "净重", "weight"]},
    "importer": {"label": "进口商", "headers": ["进口商", "收货人", "importer", "consignee"]},
    "exporter": {"label": "出口商", "headers": ["出口商", "发货人", "exporter", "shipper"]},
    "bl_no": {"label": "提单号", "headers": ["提单号", "提单", "b/l", "bl no", "bill of lading"]},
}

REQUIRED = ["entity_name", "month", "hs_code", "amount", "partner_country"]

HEADER_NOISE = re.compile(r"^(序号|no\.?|no|备注|remark|行号)$", re.I)
TOTALS = re.compile(r"(合计|小计|总计|total|subtotal)", re.I)

# ---------------------------------------------------------------- value evidence
COUNTRY_HINTS = {
    "us", "usa", "united states", "美国", "jp", "japan", "日本", "sg", "singapore", "新加坡",
    "my", "malaysia", "马来西亚", "th", "thailand", "泰国", "vn", "vietnam", "việt nam", "越南",
    "de", "germany", "德国", "in", "india", "印度", "id", "indonesia", "印度尼西亚",
    "ru", "russia", "俄罗斯", "br", "brazil", "巴西", "mx", "mexico", "墨西哥", "kr", "korea", "韩国",
}
CURRENCIES = {"usd", "cny", "rmb", "eur", "myr", "jpy", "gbp", "sgd", "thb", "vnd"}


def _s(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d")
    return str(v).strip()


def _num(text: str) -> float | None:
    t = text.replace(",", "").replace(" ", "")
    t = t.replace("$", "").replace("¥", "").replace("€", "").replace("￥", "")
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    try:
        val = float(t)
    except ValueError:
        return None
    return -val if neg else val


def guess_value_type(samples: list[str]) -> tuple[str, float]:
    """Return (type, confidence) from a list of non-empty string samples."""
    vals = [s for s in samples if s]
    if not vals:
        return "empty", 0.0
    n = len(vals)

    def share(fn) -> float:
        return sum(1 for v in vals if fn(v)) / n

    tests = {
        "uscc": lambda v: bool(re.fullmatch(r"[0-9A-Z]{18}", v.upper())),
        "hs": lambda v: bool(re.fullmatch(r"\d{4,10}", re.sub(r"[.\s]", "", v))),
        "month": lambda v: bool(re.fullmatch(r"\d{4}[-/年]\d{1,2}(月)?", v)),
        "date": lambda v: bool(re.fullmatch(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}", v)),
        "number": lambda v: _num(v) is not None,
        "country": lambda v: v.lower() in COUNTRY_HINTS,
        "currency": lambda v: v.lower() in CURRENCIES,
        "direction": lambda v: v in {"出口", "进口", "E", "I"} or v.lower() in {"export", "import"},
        "name": lambda v: any(k in v for k in ("公司", "厂", "Ltd", "LTD", "Co", "CO", "Inc", "LLC")),
    }
    scored = [(t, share(fn)) for t, fn in tests.items()]
    scored.sort(key=lambda x: -x[1])
    best, score = scored[0]
    if score < 0.6:
        return "text", round(score, 2)
    return best, round(score, 2)


TYPE_TO_FIELDS = {
    "uscc": ["uscc"], "hs": ["hs_code"], "month": ["month"], "date": ["date"],
    "number": ["amount", "quantity", "weight"], "country": ["partner_country"],
    "currency": ["currency"], "direction": ["direction"], "name": ["entity_name", "importer", "exporter"],
}


def header_score(header: str, field: str) -> float:
    if not header:
        return 0.0
    h = header.lower().replace(" ", "").replace("（", "(").replace("）", ")")
    best = 0.0
    for syn in FIELDS[field]["headers"]:
        s = syn.lower().replace(" ", "")
        if h == s:
            best = max(best, 1.0)
        elif s in h or h in s:
            best = max(best, 0.75)
    return best


def field_candidates(header: str, vtype: str) -> list[dict]:
    out = []
    for field in FIELDS:
        hs = header_score(header, field)
        vs = 0.0
        if field in TYPE_TO_FIELDS.get(vtype, []):
            vs = 1.0 if len(TYPE_TO_FIELDS[vtype]) == 1 else 0.7
        score = round(0.55 * hs + 0.45 * vs, 2)
        if score >= 0.45:
            out.append({"field": field, "score": score})
    out.sort(key=lambda x: -x["score"])
    return out[:3]


# ---------------------------------------------------------------- sheet reading
def fill_merged(ws) -> list[list]:
    """Return a rectangular copy of the sheet with merged cells unmerged downward."""
    max_r, max_c = ws.max_row, ws.max_column
    grid = [[ws.cell(row=r, column=c).value for c in range(1, max_c + 1)] for r in range(1, max_r + 1)]
    for rng in ws.merged_cells.ranges:
        v = ws.cell(row=rng.min_row, column=rng.min_col).value
        for r in range(rng.min_row, rng.max_row + 1):
            for c in range(rng.min_col, rng.max_col + 1):
                grid[r - 1][c - 1] = v
    return grid


def split_blocks(grid: list[list]) -> list[tuple[int, int]]:
    """Split rows into blocks separated by >=1 fully blank row (title blocks too)."""
    blocks, start = [], None
    blank_run = 0
    for i, row in enumerate(grid):
        empty = all(_s(v) == "" for v in row)
        if empty:
            blank_run += 1
            if start is not None and blank_run >= 1:
                blocks.append((start, i - blank_run))
                start = None
        else:
            blank_run = 0
            if start is None:
                start = i
    if start is not None:
        blocks.append((start, len(grid) - 1))
    # a block with a single row is a title, fold it into the following block
    merged: list[tuple[int, int]] = []
    for b in blocks:
        if merged and b[0] - merged[-1][1] <= 2 and (b[1] - b[0]) <= 1:
            merged[-1] = (merged[-1][0], b[1])
        else:
            merged.append(b)
    return merged


def find_header_row(grid: list[list], start: int, end: int) -> int | None:
    """Pick the row that behaves most like a header inside the block."""
    best, best_score = None, 0.0
    for i in range(start, min(end, start + 14) + 1):
        row = [_s(v) for v in grid[i]]
        cells = [v for v in row if v]
        if len(cells) < 3 or len(set(cells)) < 2:
            continue
        text = sum(1 for v in cells if not _num(v) and not re.fullmatch(r"\d{4}[-/]\d{1,2}.*", v))
        filler = sum(1 for v in cells if HEADER_NOISE.match(v))
        below = grid[i + 1] if i + 1 < len(grid) else []
        below_cells = [v for v in below if _s(v)]
        density = len(cells) / max(1, len(row))
        score = (text / len(cells)) * 2 + density + (0.6 if len(below_cells) >= len(cells) * 0.6 else 0) - filler
        if TOTALS.search(" ".join(cells)):
            score -= 1.5
        if score > best_score:
            best, best_score = i, score
    return best


def sniff_sheet(ws, sheet_name: str) -> list[dict]:
    grid = fill_merged(ws)
    results = []
    for (start, end) in split_blocks(grid):
        if end - start < 1:
            continue
        flat = [_s(v) for r in grid[start:end + 1] for v in r if _s(v)]
        if len(set(flat)) <= 3:
            continue
        hdr = find_header_row(grid, start, end)
        if hdr is None:
            continue
        header = [_s(v) for v in grid[hdr]]
        # a second header row (sub header) is used to disambiguate duplicate names
        sub = None
        if hdr + 1 <= end:
            nxt = [_s(v) for v in grid[hdr + 1]]
            if sum(1 for v in nxt if v) >= max(2, len([h for h in header if h]) * 0.5):
                if all((not v) or (not _num(v)) for v in nxt if v):
                    sub = nxt
        cols, mapped = [], set()
        for idx, h in enumerate(header):
            if not h:
                continue
            data = []
            for r in range(hdr + (2 if sub else 1), min(end, hdr + 61) + 1):
                v = _s(grid[r][idx])
                if v and not TOTALS.match(v):
                    data.append(v)
            vtype, vconf = guess_value_type(data)
            name = h if not (sub and sub[idx] and sub[idx] != h) else h + "|" + sub[idx]
            cands = [c for c in field_candidates(name, vtype) if c["field"] not in mapped]
            proposals = []
            for c in cands[:2]:
                proposals.append({
                    "field": c["field"],
                    "label": FIELDS[c["field"]]["label"],
                    "score": c["score"],
                    "why": "值型 %s(%.2f) + 表头命中" % (vtype, vconf),
                })
            unit_scale = 1
            if "万元" in name or "万" in name:
                unit_scale = 10000
            elif "千元" in name:
                unit_scale = 1000
            top_score = cands[0]["score"] if cands else 0
            results.append({
                "sheet": sheet_name,
                "block": [start + 1, end + 1],
                "header_row": hdr + 1,
                "column": get_column_letter(idx + 1),
                "header": name,
                "samples": data[:3],
                "value_type": vtype,
                "value_conf": vconf,
                "candidates": proposals,
                "unit_scale": unit_scale,
                "needs_confirm": top_score < 0.75,
                "data_start": hdr + (2 if sub else 1) + 1,
            })
            if proposals:
                mapped.add(proposals[0]["field"])
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--sheet", default=None)
    ap.add_argument("--profile", default=None)
    args = ap.parse_args()

    wb = load_workbook(args.path, data_only=True, read_only=False)
    sheets = [args.sheet] if args.sheet else wb.sheetnames
    report = []
    for name in sheets:
        report.extend(sniff_sheet(wb[name], name))

    for row in report:
        top = row["candidates"][0] if row["candidates"] else None
        target = "%-22s %.2f" % (top["label"], top["score"]) if top else "—"
        print("%-6s r%-3d %-14s %-22s %-16s %s" % (
            row["column"], row["header_row"], row["header"][:14], target, row["value_type"], row["samples"][:1]))

    if args.profile:
        prof = {"source": str(Path(args.path).name), "columns": [
            {"sheet": r["sheet"], "header_row": r["header_row"], "column": r["column"],
             "header": r["header"], "field": (r["candidates"][0]["field"] if r["candidates"] else None),
             "confidence": (r["candidates"][0]["score"] if r["candidates"] else 0),
             "unit_scale": r.get("unit_scale") or 1,
             "needs_confirm": bool(r.get("needs_confirm")),
             "data_start": r.get("data_start")}
            for r in report]}
        Path(args.profile).parent.mkdir(parents=True, exist_ok=True)
        Path(args.profile).write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\nprofile ->", args.profile)


if __name__ == "__main__":
    main()
