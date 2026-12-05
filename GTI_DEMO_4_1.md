# GTI Demo 4.1 — Unified Intelligence Layer

日期：2026-12-05 ｜ 基线：`9cb8530`（Demo 3.3.1）
范围：只做数据口径与复用修复，不新增页面、不改视觉、不接 LLM、不动八家企业故事。

---

## 1. 修改文件清单

| 文件 | 改动 |
| --- | --- |
| `gti/relations.py` | 重写为唯一关系层：统一常量、六个查询原语、`buyer_evidence()` 三态、`peer_view()` 计数分离；`for_entity()` 由原语组装；删除死代码 |
| `gti/peers.py` | `latest_month()` 只取有效出口行，窗口不再被无效行推后 |
| `gti/repo.py` | `network()` 改为 relations 的投影，返回结构不变 |
| `gti/opportunity.py` | 市场/买家/供应商改走关系层；新增 `buyer_evidence_gap` 规则；候选供应商标 `verified: false` |
| `web/v2/app.js` | 企业页改用 `GET /v1/entities/{uid}/relations`，不再请求 `/network` |
| `web/v2/i18n.js` | 三语新增买家证据、空白市场窗口、候选供应商等文案 |
| `tests/test_unified_layer.py` | 新增 15 项 pytest（自建可控数据） |
| `tests/test_relations.py` | 修断言字段（`country_code`、`amount_usd`） |

---

## 2. P0 / P1 修复说明

### P0-1 统一转口排除口径

`relations.py` 里所有金额与计数查询统一走三个常量：

```python
EXPORT_SQL = "lower(t.direction) IN ('e','export')"
IMPORT_SQL = "lower(t.direction) IN ('i','import')"
VALID_SQL  = "t.amount_usd > 0 AND t.transit_flag = 0"
```

覆盖 `trade_totals`（出口/进口、记录数、覆盖月份）、`markets_all`、`market_chapters`、`named_suppliers`、`supplier_chapters`、`lanes_all`、`buyer_evidence`、`peer_view`、`_market_months`。份额的分子分母都来自同一函数，不再各自写 SQL。

### P0-2 关系数据层复用与 API 兼容

- 企业页：`/entities/{uid}` + `/entities/{uid}/relations`，伙伴数取 `coverage.markets`，首市场份额取 `markets[0].share_pct`。
- 关系网络页：保留 `/network`（节点/边/交互专用字段），但其数据已由 relations 投影而来，两者金额同源。
- `/entities/{uid}/relations` 保留 4.0 的字段名（`buyers[].amount_usd/shipments/last_date`、`suppliers[].amount_usd/records`、`markets[].first/last/share_pct`），新增字段只做增量。

### P0-3 同行口径统一

唯一入口 `gti/peers.py`：同国 + 行业及别名 + `entity_type='company'` + 排除自身 + 有效出口 + 18 个月窗口。`peer_view()` 同时返回 `total_count`（真实同行数）与 `returned_count`（展示样本数），不再把 `LIMIT 40` 当总数；`opportunity.py` 的同行市场也改调 `market_stats()`。

### P1-1 买家证据盲区

`buyer_evidence()` 给每个市场一个状态：

| 状态 | 含义 | 允许的结论 |
| --- | --- | --- |
| `bill_of_lading` | 有报关且有提单买家 | 买家集中度、买家流失 |
| `customs_only` | 有报关、无提单 | 只能报“缺买家级证据” |
| `none` | 无贸易 | 无贸易活动 |

新规则 `buyer_evidence_gap` 只在 `customs_only` 时出现，文案明确“不能判断具体买家是否流失”，不推算买家金额、不虚构买家。

### P1-2 供应商与替代供应商

供应商统计统一 `VALID_SQL`；候选对象一律输出 `verified: false`，文案统一为“潜在替代供应商 / potential alternative suppliers / nhà cung cấp tiềm năng”，并附 `gap.candidate_unverified`，不再出现“已可替代”的表述。

### P1-3 市场空白证据

`market_whitespace` 现在要求：企业未进入该市场（用完整市场集合判断，不用 Top 6）、该市场不是进口来源国、同行家数与金额达阈值、18 个月窗口、排除转口；证据里带 `ev.whitespace_window`（窗口、同行家数、同行金额）。

### P1-4 机会引擎数据来源

`Trade Records → relations（唯一口径） → opportunity（规则与文案） → API → 前端`。机会引擎不再自行实现市场/供应商统计；提单买家作为专属证据单独查询，并在输出里标注 `evidence`。

---

## 3. 修改前后的口径差异（实测）

| 指标 | 修改前 | 修改后 |
| --- | --- | --- |
| CORE01 伙伴国家 | 9（含进口来源，Top 6 截断） | 9（全量；出口市场 7） |
| CORE04 伙伴国家 | 4 | 5（US/JP/CN/KR/TH；出口市场 4） |
| CORE07 伙伴国家 | 3 | 5（含 CN、KR 进口来源） |
| CORE01 同行数 | 40（被 LIMIT 截断） | 43（18 个月窗口内真实数） |
| CORE01 空白市场 | CN 被当作机会 | CN 为进口来源，已排除；候选为 AU |
| CORE04 US 买家 | 只能看到 Gulf Coast 停单 | 状态 `bill_of_lading`，可判断停单；CN/KR 标为 `customs_only` |
| 供应商表述 | “可替代供应商” | “潜在替代供应商（未验证）” |

---

## 4. 关键企业一致性验证

| 企业 | 出口 USD | 进口 USD | 伙伴国 | 出口市场 | 买家证据（市场） |
| --- | --- | --- | --- | --- | --- |
| CORE01 | 35,207,610.20 | 7,767,049.76 | 9 | 7 | US/JP/DE 有提单；MY/KR/NL 仅报关 |
| CORE04 | 36,781,313.13 | 3,735,050.90 | 5 | 4 | US/JP 有提单；CN/KR 仅报关 |
| CORE07 | 18,519,292.02 | 11,437,412.90 | 5 | 3 | JP/US 有提单；DE 仅报关 |
| CORE08 | 0 | 0 | 0 | 0 | 无贸易，机会引擎返回 `insufficient` |

`/network` 与 `/entities/{uid}/relations` 对同一企业的 `export_usd` / `import_usd` 完全一致（`tests/test_unified_layer.py::test_network_matches_relations`）。

---

## 5. 自动化测试结果

| 套件 | 结果 |
| --- | --- |
| `tests/test_core_consistency.py` | 31 passed, 0 failed |
| `tests/test_demo10.py` | 24 passed, 0 failed |
| `tests/test_demo11.py` | 18 passed, 0 failed |
| `tests/test_demo13.py` | network checks passed |
| `tests/test_demo14.py` | 23 passed, 0 failed |
| `tests/test_identity_vi.py` | 15 cases, 0 failed |
| `tests/test_phase1_api.py` | 33 checks, 0 failed |
| `tests/test_phase1_1.py` | 17 passed, 0 failed, 2 not tested |
| `tests/test_relations.py` | 12 passed（pytest） |
| `tests/test_unified_layer.py` | 15 passed（pytest，新增） |

新增套件用自建数据验证：转口不进金额、份额分子分母一致、同行计数不受 LIMIT 影响、18 个月窗口、第 7 个市场不算空白、进口来源国不算空白、无提单不判流失、候选供应商未验证、层与引擎一致、空态、新旧接口一致。

---

## 6. API 兼容性

- `GET /v1/entities/{uid}/relations`：4.0 字段全部保留（buyers/suppliers/markets/coverage/peers/gaps），新增 `coverage.export_markets`、`coverage.buyer_evidence`、`markets[].buyer_evidence`、`peers.total_count/returned_count`。
- `GET /v1/entities/{uid}/network`：键集合不变（center/partners/suppliers/buyers/edges/summary/note），金额与 relations 同源。
- `/api/*`（v1 旧接口）未改动，`/api/meta` 仍按 CN 统计。

---

## 7. 未解决项（4.2 已补数据）

> 第 1–3 条数据缺口已在 4.2 补全，详见 `GTI_DATA_COMPLETION_4_2.md`；本节保留当时的原始记录。

## 7. 未解决项

1. **CN 侧无汇率**：30,122 行 `fx_rate` 为空，跨币种只能按原币合计，暂不做折算。
2. **港口缺失**：714 行提单目的港不在 `ports` 表（17 个码），航线统计会漏这些行。
3. **HS 精度**：越南 20,160 行只有 2 位 HS，无法做 8 位级产品分析。
4. **英文名缺失**：300 家 CN 企业没有 `english_name`，英文界面搜索只能靠中文名或税号。
5. **买家级证据仅来自提单**：无提单市场只能给“缺证据”，这是数据现状，不是逻辑缺陷。

---

## 8. 提交

```
git log -1 --oneline
```

见下方回复中的 SHA。分支 `main`，已推送 GitHub。
