"""Peer comparison and hypothesis checks for the trade-profile demo.

Everything here is deterministic SQL plus fixed rules: the demo has to survive
the question "how do you know?" without a model in the number path.
"""
import sqlite3
from statistics import median

CLEAN = "transit_flag = 0 AND amount_usd > 0"


def _rows(con, sql, args=()):
    return [dict(r) for r in con.execute(sql, args).fetchall()]


def _pct_rank(value, values):
    if value is None:
        return None
    values = [v for v in values if v is not None]
    if not values:
        return None
    below = sum(1 for v in values if v < value)
    return round(below * 100.0 / len(values), 1)


_STATS = None
_PEERS = {}
_HYPS = {}


def _stats(con):
    """One pass over the three tables; the demo data is static, so cache it."""
    global _STATS
    if _STATS is not None:
        return _STATS
    stats = {}
    for r in con.execute("""SELECT entity_id, total_12m, yoy_ytd_pct, months_present
                            FROM v_entity_profile"""):
        stats[r["entity_id"]] = {
            "entity_id": r["entity_id"],
            "total_12m": round(r["total_12m"] or 0, 2),
            "yoy": None if r["yoy_ytd_pct"] is None else round(r["yoy_ytd_pct"], 1),
            "hhi": None,
            "buyers": 0,
            "months": r["months_present"] or 0,
        }
    by_entity = {}
    for r in con.execute("""SELECT entity_id, hs_chapter, SUM(amount_usd) AS usd
                            FROM trade_records WHERE %s GROUP BY entity_id, hs_chapter""" % CLEAN):
        by_entity.setdefault(r["entity_id"], []).append(r["usd"])
    for eid, values in by_entity.items():
        total = sum(values) or 1.0
        if eid in stats:
            stats[eid]["hhi"] = round(sum((v / total) ** 2 for v in values) * 10000)
    for r in con.execute("""SELECT entity_id, COUNT(DISTINCT importer_id) AS buyers
                            FROM bl_records GROUP BY entity_id"""):
        if r["entity_id"] in stats:
            stats[r["entity_id"]]["buyers"] = r["buyers"] or 0
    _STATS = stats
    return stats


def _entity_metrics(con, eid):
    return dict(_stats(con).get(eid) or {
        "entity_id": eid, "total_12m": 0, "yoy": None, "hhi": None, "buyers": 0, "months": 0})

def _group(con, eid):
    ent = con.execute("SELECT industry, province FROM entities WHERE entity_id=?", (eid,)).fetchone()
    if not ent:
        return None, []
    ind, prov = ent["industry"], ent["province"]
    members = [r[0] for r in con.execute(
        "SELECT entity_id FROM entities WHERE industry=? AND province=? AND entity_id<>? ORDER BY entity_id",
        (ind, prov, eid)).fetchall()]
    group = {"industry": ind, "province": prov, "basis": "province", "members": members}
    if len(members) < 4:
        wider = [r[0] for r in con.execute(
            "SELECT entity_id FROM entities WHERE industry=? AND entity_id<>? ORDER BY entity_id",
            (ind, eid)).fetchall()]
        if len(wider) >= 4:
            group = {"industry": ind, "province": None, "basis": "industry", "members": wider}
    return group, group["members"] if group else []


def peers(con, eid):
    if eid in _PEERS:
        return _PEERS[eid]
    group, members = _group(con, eid)
    if not group:
        return None
    mine = _entity_metrics(con, eid)
    others = [_entity_metrics(con, m) for m in members[:24]]

    def col(key):
        return [o[key] for o in others if o[key] is not None]

    buyer_vals = [b for b in col("buyers") if b]
    med = {
        "total_12m": round(median(col("total_12m")), 2) if col("total_12m") else None,
        "yoy": round(median(col("yoy")), 1) if col("yoy") else None,
        "hhi": round(median([v for v in col("hhi") if v is not None])) if [v for v in col("hhi") if v is not None] else None,
        "buyers": round(median(buyer_vals)) if len(buyer_vals) >= 3 else None,
        "months": round(median(col("months"))) if col("months") else None,
    }
    rank = {
        "total_12m": _pct_rank(mine["total_12m"], col("total_12m")),
        "yoy": _pct_rank(mine["yoy"], col("yoy")) if mine["yoy"] is not None else None,
        "hhi": _pct_rank(mine["hhi"], col("hhi")),
        "buyers": _pct_rank(mine["buyers"], buyer_vals) if len(buyer_vals) >= 3 else None,
    }
    table = []
    for row in [mine] + others:
        name = con.execute("SELECT entity_name FROM entities WHERE entity_id=?", (row["entity_id"],)).fetchone()[0]
        table.append({**row, "name": name, "self": row["entity_id"] == eid})
    result = {"group": {**group, "n": len(members) + 1}, "self": mine, "median": med,
              "pctile": rank, "table": table}
    _PEERS[eid] = result
    return result


def _ev(label, label_en, value, label_vi=None):
    return {"label": label, "label_en": label_en, "label_vi": label_vi or label_en, "value": value}


def _h(hid, status, weight, title, title_en, title_vi, claim, claim_en, claim_vi, evidence, drill):
    return {"id": hid, "status": status, "weight": weight,
            "title": title, "title_en": title_en, "title_vi": title_vi,
            "claim": claim, "claim_en": claim_en, "claim_vi": claim_vi,
            "evidence": evidence, "drill": drill}


def hypotheses(con, eid):
    """Fixed candidate causes, each checked against the data. No model involved."""
    if eid in _HYPS:
        return _HYPS[eid]
    out = []
    prof = con.execute("""SELECT total_12m, yoy_ytd_pct, months_present, first_month, last_month
                          FROM v_entity_profile WHERE entity_id=?""", (eid,)).fetchone()
    months_present = prof["months_present"] or 0
    series = _rows(con, """SELECT month, ROUND(SUM(amount_usd),2) AS usd FROM trade_records
                           WHERE entity_id=? AND %s GROUP BY month ORDER BY month""" % CLEAN, (eid,))
    if not series:
        return [{
            "id": "no_data", "status": "insufficient", "weight": 1000,
            "title": "没有可分析的记录",
            "title_en": "Nothing to analyse",
            "title_vi": "Không có dữ liệu để phân tích",
            "claim": "该主体在数据集中没有报关记录，任何同比、结构、归因都不成立。",
            "claim_en": "This entity has no customs records in the dataset: no YoY, no mix, no attribution.",
            "claim_vi": "Doanh nghiệp này không có bản ghi khai báo hải quan trong tập dữ liệu: không thể tính tăng trưởng, cơ cấu hay quy kết nguyên nhân.",
            "evidence": [_ev("记录数", "Records", "0", "Số bản ghi"),
                         _ev("覆盖月份", "Months covered", "0/21", "Số tháng có dữ liệu")],
            "drill": None,
        }]

    present = {r["month"] for r in series}
    missing = [m for m in _all_months() if m not in present]
    chapters = _rows(con, """SELECT hs_chapter, SUM(amount_usd) AS usd FROM trade_records
                             WHERE entity_id=? AND %s GROUP BY hs_chapter ORDER BY usd DESC""" % CLEAN, (eid,))
    top = chapters[0] if chapters else None

    # 1. main chapter interrupted in the most recent sharp fall
    if top and top["usd"] and len(series) >= 2:
        worst, worst_drop = series[-1]["month"], 0.0
        pairs = []
        prev_usd = None
        for r in series:
            if prev_usd:
                drop = (r["usd"] - prev_usd) / prev_usd * 100
                pairs.append((r["month"], drop))
                if drop < worst_drop:
                    worst_drop, worst = drop, r["month"]
            prev_usd = r["usd"]
        for month, drop in reversed(pairs):
            if drop < -15:
                worst, worst_drop = month, drop
                break
        last = worst
        row = con.execute("""SELECT COALESCE(SUM(amount_usd),0) FROM trade_records
                             WHERE entity_id=? AND month=? AND hs_chapter=? AND %s""" % CLEAN,
                          (eid, last, top["hs_chapter"])).fetchone()[0]
        month_usd = con.execute("""SELECT COALESCE(SUM(amount_usd),0) FROM trade_records
                                   WHERE entity_id=? AND month=? AND %s""" % CLEAN, (eid, last)).fetchone()[0]
        share_12m = top["usd"] / sum(c["usd"] for c in chapters) * 100
        share_last = row / (month_usd or 1) * 100
        hit = share_12m >= 25 and share_last < share_12m * 0.35 and worst_drop < -15
        out.append({
            "id": "chapter_break", "status": "supported" if hit else "refuted", "weight": 90 if hit else 30,
            "title": "主力品类中断" if hit else "主力品类仍然在场",
            "title_en": "Top chapter dropped out" if hit else "Top chapter still present",
            "title_vi": "Ngành hàng chủ lực bị gián đoạn" if hit else "Ngành hàng chủ lực vẫn hiện diện",
            "claim": ("%s，占 %s%% 的主力品类 HS%s 只剩 %s%%，当月环比 %s%%，下滑是结构性的。"
                      % (last, round(share_12m), top["hs_chapter"], round(share_last), round(worst_drop))) if hit else
                     ("%s 环比 %s%% 时，主力品类 HS%s 仍占 %s%%（近 12 个月 %s%%），不是品类中断。"
                      % (last, round(worst_drop), top["hs_chapter"], round(share_last), round(share_12m))),
            "claim_en": ("In %s, HS%s (%.0f%% of the last 12 months) fell to %.0f%%; the month was down %.0f%%: structural."
                         % (last, top["hs_chapter"], share_12m, share_last, abs(worst_drop))) if hit else
                        ("%s fell %.0f%%, but HS%s still held %.0f%% (12-month share %.0f%%): not a chapter break."
                         % (last, abs(worst_drop), top["hs_chapter"], share_last, share_12m)),
            "claim_vi": ("%s: HS%s, ngành hàng chiếm %s%% trong 12 tháng, chỉ còn %s%%; tháng đó giảm %s%% so với tháng trước — thay đổi mang tính cơ cấu."
                         % (last, top["hs_chapter"], round(share_12m), round(share_last), round(abs(worst_drop)))) if hit else
                        ("%s giảm %s%% so với tháng trước, nhưng HS%s vẫn chiếm %s%% (12 tháng: %s%%): không phải gián đoạn ngành hàng."
                         % (last, round(abs(worst_drop)), top["hs_chapter"], round(share_last), round(share_12m))),
            "evidence": [_ev("当月", "Month", last, "Tháng"),
                         _ev("当月环比", "MoM change", "%.1f%%" % worst_drop, "So với tháng trước"),
                         _ev("近 12 个月占比", "12-month share", "%.1f%%" % share_12m, "Tỷ trọng 12 tháng"),
                         _ev("当月该品类占比", "Share in month", "%.1f%%" % share_last, "Tỷ trọng trong tháng")],
            "drill": {"kind": "month", "month": last},
        })

    # 2. coverage gap
    if missing:
        out.append({
            "id": "coverage_gap", "status": "supported", "weight": 80,
            "title": "存在申报缺口",
            "title_en": "Filing gap",
            "title_vi": "Có tháng thiếu khai báo",
            "claim": "缺 %d 个月（%s 起连续 %d 个月）。任何同比都要先问：是没生意，还是没报？"
                     % (len(missing), missing[0], len(missing)),
            "claim_en": "%d months missing (%s onward). Before reading any YoY, ask whether business stopped or filing stopped."
                        % (len(missing), missing[0]),
            "claim_vi": "Thiếu %d tháng (từ %s, liên tục %d tháng). Trước khi đọc bất kỳ số tăng trưởng nào, cần hỏi: doanh nghiệp ngừng kinh doanh hay ngừng khai báo?"
                        % (len(missing), missing[0], len(missing)),
            "evidence": [_ev("覆盖月份", "Months covered", "%d/21" % months_present, "Số tháng có dữ liệu"),
                         _ev("缺口", "Gap", "%s – %s" % (missing[0], missing[-1]), "Khoảng thiếu")],
            "drill": {"kind": "coverage"},
        })

    # 3. buyer concentration (evidence layer)
    bl = con.execute("""SELECT COUNT(*) AS n, COUNT(DISTINCT importer_id) AS buyers,
                               ROUND(SUM(CASE WHEN amount_usd IS NULL THEN 1 ELSE 0 END)*100.0/COUNT(*),1) AS null_pct
                        FROM bl_records WHERE entity_id=?""", (eid,)).fetchone()
    if bl["n"]:
        top_buyer = con.execute("""SELECT b.name AS name, SUM(x.amount_usd) AS usd
                                   FROM bl_records x JOIN buyers b ON b.buyer_id=x.importer_id
                                   WHERE x.entity_id=? GROUP BY x.importer_id ORDER BY usd DESC LIMIT 1""",
                                (eid,)).fetchone()
        total_usd = con.execute("SELECT SUM(COALESCE(amount_usd,0)) FROM bl_records WHERE entity_id=?",
                                (eid,)).fetchone()[0] or 1
        share = (top_buyer["usd"] or 0) / total_usd * 100 if top_buyer else 0
        hit = bl["buyers"] <= 3 or share >= 50
        out.append({
            "id": "buyer_concentration", "status": "supported" if hit else "refuted", "weight": 60 if hit else 20,
            "title": "买家集中" if hit else "买家分散",
            "title_en": "Buyer concentration" if hit else "Buyers spread out",
            "title_vi": "Tập trung nhà nhập khẩu" if hit else "Nhà nhập khẩu phân tán",
            "claim": ("最大买家 %s 占提单金额 %s%%，共 %d 个买家：客户流失一次就是一次断崖。"
                      % (top_buyer["name"], round(share), bl["buyers"])) if hit else
                     ("%d 个买家，最大一家占 %s%%，买家结构不构成单点风险。"
                      % (bl["buyers"], round(share))),
            "claim_en": ("Top buyer %s is %s%% of B/L value across %d buyers: losing one is a cliff."
                         % (top_buyer["name"], round(share), bl["buyers"])) if hit else
                        ("%d buyers, largest at %s%%: no single-buyer exposure." % (bl["buyers"], round(share))),
            "claim_vi": ("Nhà nhập khẩu lớn nhất %s chiếm %s%% giá trị vận đơn trong tổng %d nhà nhập khẩu: mất một khách là một cú sụt mạnh."
                         % (top_buyer["name"], round(share), bl["buyers"])) if hit else
                        ("%d nhà nhập khẩu, lớn nhất chiếm %s%%: không có rủi ro phụ thuộc một khách."
                         % (bl["buyers"], round(share))),
            "evidence": [_ev("买家数", "Buyers", str(bl["buyers"]), "Số nhà nhập khẩu"),
                         _ev("最大买家占比", "Top buyer share", "%d%%" % round(share), "Tỷ trọng nhà nhập khẩu lớn nhất"),
                         _ev("提单金额缺失", "Amount missing", "%.1f%%" % (bl["null_pct"] or 0), "Giá trị vận đơn thiếu")],
            "drill": {"kind": "evidence"},
        })
    else:
        out.append({
            "id": "no_evidence", "status": "insufficient", "weight": 50,
            "title": "缺少提单证据",
            "title_en": "No B/L evidence",
            "title_vi": "Thiếu chứng từ vận đơn",
            "claim": "该主体没有提单记录，无法从买家与航线侧验证报关金额的变化。",
            "claim_en": "No B/L records for this entity: the buyer and lane side cannot corroborate customs figures.",
            "claim_vi": "Doanh nghiệp này không có bản ghi vận đơn: không thể đối chiếu biến động kim ngạch khai báo từ phía nhà nhập khẩu và tuyến vận chuyển.",
            "evidence": [_ev("提单单据", "B/L records", "0", "Số vận đơn")],
            "drill": None,
        })

    # 4. transit exclusion
    transit = con.execute("""SELECT COALESCE(SUM(CASE WHEN transit_flag=1 THEN amount_usd ELSE 0 END),0) AS t,
                                    COALESCE(SUM(amount_usd),0) AS all_usd
                             FROM trade_records WHERE entity_id=? AND amount_usd>0""", (eid,)).fetchone()
    share_t = transit["t"] / (transit["all_usd"] or 1) * 100
    hit = share_t >= 3
    out.append({
        "id": "transit", "status": "supported" if hit else "refuted", "weight": 40 if hit else 15,
        "title": "转口记录被剔除" if hit else "转口影响可忽略",
        "title_en": "Transit records excluded" if hit else "Transit is immaterial",
        "title_vi": "Đã loại bản ghi trung chuyển" if hit else "Trung chuyển không đáng kể",
        "claim": ("被标记为转口的金额占 %s%%，剔除后口径与海关口径可能不一致，需与客户对齐。" % round(share_t, 1))
                 if hit else ("转口金额占 %s%%，剔除与否不改变结论。" % round(share_t, 1)),
        "claim_en": ("Transit-flagged value is %s%%: excluding it may diverge from the customs basis — align with the client."
                     % round(share_t, 1)) if hit else
                    ("Transit is %s%% of value: including or excluding it does not change the conclusion."
                     % round(share_t, 1)),
        "claim_vi": ("Giá trị được đánh dấu trung chuyển chiếm %s%%: sau khi loại bỏ, cơ sở số liệu có thể khác cơ sở hải quan, cần thống nhất với khách hàng."
                     % round(share_t, 1)) if hit else
                    ("Giá trị trung chuyển chiếm %s%%: loại bỏ hay giữ lại đều không đổi kết luận."
                     % round(share_t, 1)),
        "evidence": [_ev("转口金额占比", "Transit share", "%.1f%%" % share_t, "Tỷ trọng trung chuyển")],
        "drill": None,
    })

    # 5. scale percentile
    p = peers(con, eid)
    if p and p["pctile"]["total_12m"] is not None:
        pct = p["pctile"]["total_12m"]
        hit = pct <= 25
        out.append({
            "id": "scale", "status": "supported" if hit else "refuted", "weight": 35 if hit else 10,
            "title": "规模在同组偏低" if hit else "规模在同组不低",
            "title_en": "Small against peers" if hit else "Size not unusual",
            "title_vi": "Quy mô thấp so với nhóm" if hit else "Quy mô không bất thường",
            "claim": ("近 12 个月规模处于同组第 %s 百分位，单票波动就能改变整体读数。" % round(pct)) if hit else
                     ("近 12 个月规模处于同组第 %s 百分位，样本波动不主导结论。" % round(pct)),
            "claim_en": ("Size sits at P%s of the peer group: a single shipment can move the reading." % round(pct)) if hit else
                        ("Size sits at P%s of the peer group: sampling noise does not drive the conclusion." % round(pct)),
            "claim_vi": ("Quy mô 12 tháng nằm ở phân vị thứ %s của nhóm: một lô hàng có thể làm thay đổi toàn bộ chỉ số." % round(pct)) if hit else
                        ("Quy mô 12 tháng nằm ở phân vị thứ %s của nhóm: dao động mẫu không chi phối kết luận." % round(pct)),
            "evidence": [_ev("同组分位", "Peer percentile", "P%s" % round(pct), "Phân vị trong nhóm"),
                         _ev("同组中位", "Peer median", "%.2fM" % (p["median"]["total_12m"] / 1e6), "Trung vị nhóm")],
            "drill": None,
        })

    order = {"supported": 0, "insufficient": 1, "refuted": 2}
    out.sort(key=lambda h: (order[h["status"]], -h["weight"]))
    keep = [h for h in out if h["status"] != "refuted"][:3]
    keep += [h for h in out if h["status"] == "refuted"][:2]
    _HYPS[eid] = keep
    return keep


def _all_months():
    months, y, m = [], 2025, 1
    while (y, m) <= (2026, 9):
        months.append("%04d-%02d" % (y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return months
