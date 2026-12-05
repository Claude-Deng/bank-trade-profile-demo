# GTI 4.4 — Market Intelligence Data Audit & Gap Analysis

审计对象：`github.com/Claude-Deng/bank-trade-profile-demo` @ `main` `2eedc44`
审计方式：只读检查代码、SQL、表结构、数据样本；临时脚本位于 `%TEMP%`，未修改业务数据、未改前端、未新增外部数据源。
数据库：`D:\harnessspaces\bank_demo_data\demo.db`（10.9 MB，16 个迁移已应用）

---

## 1. Executive Summary

**一句话结论：GTI 今天已经能可靠回答"这家企业自己做了什么贸易"，能部分回答"同行在做什么"，但还不能回答"目标市场真正需要什么"。**

三条硬结论：

1. **企业自身贸易数据是完整的、可计算的**（金额、数量、单位、月份、方向、目的国 100% 覆盖，HS 100% 六位但全部是模拟推断），足以支撑"企业画像 / 趋势 / 市场结构"。
2. **同行数据可以支撑"同国同行业"对标，也具备"同产品（6 位 HS）"对标的数据基础**，但**现有代码只按行业过滤，没有按 HS 过滤**；`peers.py::market_stats()` 的 SQL 里没有 HS 条件。
3. **目标国进口需求数据不存在**。系统里没有"某国从全球进口某 HS 的总量/趋势/来源结构"这类数据；`bl_records` 只是**买方级采购样本**（3,759 行，覆盖 152 家出口主体、368 个进口商），不能当国家进口统计用。

九个验收问题的直接回答：

| # | 问题 | 回答 |
|---|---|---|
| 1 | 掌握哪些企业贸易数据 | 1,108 家企业、51,756 条月度贸易记录（2023-01…2026-09）、3,759 条提单、369 个买家、38 个港口；字段覆盖见 §3 |
| 2 | 能否准确比较企业与同行 | **能**（同国 + 同行业 + 18 个月窗口 + 排除自身/转口/无效），但只能到"行业层"，不能到"产品层" |
| 3 | 能否知道同行进入哪些市场 | **能**（`relations.for_entity().peers.markets`、`peers.market_stats()`），但受 Top-N 与行业口径限制 |
| 4 | 能否知道目标国真正进口什么 | **不能**；只有越南/中国出口申报 + 买方级提单样本，没有目标国进口统计 |
| 5 | 能否识别未进入但值得考虑的市场 | **部分能**：能识别"同行已进入、本企业未进入"的国家（A/B 类），**不能**判断该国需求大小与增长（C/D 类） |
| 6 | 能否找到具体潜在买家 | **部分能**：能找"已经在从越南/中国采购同类产品"的具名买家（提单层），但无法证明"愿意换供应商" |
| 7 | 能否转化为可信商业建议 | **部分能**：5 条规则能给出"去哪里、找谁、为什么"，但缺需求侧证据，建议只能到"验证/询价"级，不能到"备货/定价"级 |
| 8 | 哪些已实现、哪些只是 Demo | 见 §9 能力矩阵：Available 6 项、Partial 4 项、Unavailable 2 项 |
| 9 | 下一阶段最该补的三类数据 | ①目标国进口统计（按 HS + 月 + 来源国）；②买家级采购明细与身份；③真实 HS 六位申报（现全为模拟） |

---

## 2. 当前数据架构

### 2.1 表

| 表 | 行数 | 作用 | 关键字段 |
|---|---|---|---|
| `entities` | 1,138 | 主体（企业 / 对手方） | `uid`、`entity_id`、`entity_name`、`english_name`、`display_name_en`、`country_code`、`industry`、`province`、`entity_type`、`data_status`、`identity_status`、`name_translation_status` |
| `trade_records` | 51,756 | 月度贸易记录（出口/进口） | `record_id`、`entity_id`、`month`、`direction`、`hs_code`、`hs_chapter`、`partner_country`、`partner_entity_uid`、`currency`、`amount_original`、`amount_usd`、`quantity`、`unit`、`transit_flag`、`country_code`、`source_id`、`fx_rate`、`fx_rate_source`、`hs_code_status`、`original_hs_code` |
| `bl_records` | 3,759 | 提单（买方级） | `bl_no`、`entity_id`、`importer_id`、`hs_code`、`quantity`、`weight_kg`、`amount_usd`、`origin_country`、`dest_country`、`port_loading`、`port_discharge`、`declaration_date` |
| `buyers` | 369 | 具名进口商 | `buyer_id`、`name`、`country_code` |
| `entities`（对手方） | 30 | 供应商/买家实体 | `entity_type='counterparty'`，多国（DE/IT/JP/KR/MY/NL/SE/TH/TW/US） |
| `ports` | 38 | 港口字典 | `code`、`name`、`country_code` |
| `hs_chapters` | 26 | HS 章节字典 | `chapter`、`label`、`label_en`、`label_vi` |
| `entity_identifiers` | 1,154 | 身份标识 | `entity_uid`、`identifier_type`、`identifier_value`、`country_code`、`verification_status`、`synthetic` |
| `fx_rates` | 156 | 汇率 | `base_currency`、`quote_currency`、`rate`、`as_of`、`period_month`、`rate_source`、`rate_method`、`sample_count` |
| `data_sources` | 3 | 来源 | `source_id`、`name`、`trust_level`、`coverage_from/to` |

### 2.2 视图（`0006`/`0008`）

`v_entity_market`、`v_entity_market_chapter`、`v_buyer_activity`、`v_buyer_chapter`、`v_entity_supplier`、`v_lane_activity`、`v_market_chapter`、`v_industry_market`、`v_industry_chapter`，以及 v1 的 `v_entity_month`、`v_coverage`、`v_hs_structure` 等。
所有视图统一带 `amount_usd > 0 AND transit_flag = 0`（`0008` 修正），这是 4.0 修的 P0。

### 2.3 国家与口径

- 主体：中国 305（300 家企业 + 5 家对手方）、越南 808、其余 25 家对手方分布在 10 国。
- 贸易：CN 30,122 行（2025-01…2026-09）、VN 21,634 行（2023-01…2025-12）。
- 方向字段历史遗留 `e/i` 与 `export/import` 两种写法，代码统一用 `lower(direction) IN ('e','export')` 兼容。

---

## 3. Module 1 — 企业自身贸易数据能力

### 3.1 字段覆盖率（51,756 行）

| 字段 | 覆盖率 | 说明 |
|---|---|---|
| `hs_code` | 100% | 全部有值；51,752 行 6 位，4 行空码（`unknown`） |
| `partner_country` | 100% | 37 个伙伴国家/地区 |
| `month` | 100% | 2023-01…2026-09，45 个月 |
| `direction` | 100% | 出口为主，进口为辅 |
| `amount_original` / `amount_usd` | 100% | 无空值 |
| `quantity` / `unit` | 100% | 数量与单位齐全 |
| 单价（派生） | 100% 可算 | 无 `unit_price` 列，用 `amount_usd/quantity` 计算 |
| `fx_rate` | 99.7% | 181 行 `excluded_from_derivation`（转口/无效），USD 行 `unit_currency` |
| `source_id` | 100% | 三条来源（CN 合成、VN 合成、汇率） |
| `partner_entity_uid` | **1.3%** | 只有 662 行能落到具体对手方实体（CORE 的供应商/买家） |
| `transit_flag=1` | 9.0% | 4,652 行转口，占越南出口额约 19%，全部从统计中剔除 |

### 3.2 数据质量问题

| 问题 | 证据 | 影响 |
|---|---|---|
| HS 六位 **全部是模拟推断** | `hs_code_status`：51,752 `synthetic_inferred` + 4 `unknown`；`classification_confidence=0` | 商品级结论只能到"章节级可信、六位级演示" |
| 转口占比高 | 4,652 / 51,756 = 9.0% | 若漏排会虚增约 19% 出口额（4.0 已修） |
| 单价单位不统一 | `unit` 有 PIECES/CARTON/KG/BAG 等 | 跨品类单价不可直接比较，只能同品类内比 |
| 进口方向语义易误解 | `direction='i'` 表示"本国进口"，不是"目标国进口" | 不能拿来当目标市场需求 |
| 买家/供应商实体化不足 | `partner_entity_uid` 仅 1.3% | 关系网络只能展示少数具名关系 |
| 汇率是贸易行反推 | `rate_source='synthetic_derived'` | 不得当官方汇率，仅演示 |

### 3.3 可用于商业分析的字段

- **可用**：`month` + `amount_usd` + `partner_country` + `direction` → 市场结构、趋势、集中度、YoY。
- **可用（限品类内）**：`quantity`/`unit`/派生单价 → 同类产品价格带对比。
- **只可用于展示**：`hs_code` 六位（模拟）、`partner_entity_uid`（稀疏）、`fx_rate`（推导）。
- **不可作为判断依据**：任何"目标国需求""买家意向""竞争对手份额"——数据源里没有。

---

## 4. Module 2 — 同行企业数据能力

### 4.1 现有定义（`gti/peers.py`）

```sql
-- peers.market_stats() 核心条件
WHERE e.country_code = :country          -- 同国
  AND e.entity_type = 'company'
  AND e.industry = :industry             -- 同行业（含别名映射）
  AND t.entity_id <> :exclude_eid        -- 排除自身
  AND lower(t.direction) IN ('e','export')
  AND t.amount_usd > 0 AND t.transit_flag = 0
  AND t.month >= :window_start           -- 默认 18 个月
```

- 同国：✅ 固定 `country_code='VN'`。
- 同行业：✅ 有 `INDUSTRY_ALIAS`（`Nội thất→Gỗ và nội thất`、`May mặc→Dệt may`、`Nông sản→Gạo`）。
- **同产品：❌ 没有 HS 条件** —— 这是当前最大的能力缺口之一。
- 排除自身：✅ `entity_id <> exclude`。
- 转口/无效：✅ 已排除。
- 窗口：✅ 18 个月（`DEFAULT_WINDOW`）。
- Top-N 失真：✅ 计数用 `COUNT(DISTINCT entity_id)`，不受 `LIMIT` 影响（`peer_count()`，4.0 修）。

### 4.2 数据是否支持"同产品同行"

**支持，但代码没用。** 实测（只读 SQL）：

```
以 CORE01 的 6 位 HS 为条件，越南同产品出口企业 = 84 家，覆盖 8 个市场
US 134,715,477（84 家）｜JP 80,007,630（83）｜CN 67,226,622（82）
DE 55,771,869（78）｜KR 48,597,744（78）｜AU 27,557,367（40）
```

而 `peers.market_stats()` 只按行业返回 7 个市场（US 43 家 3,471 万…），两者差距说明：
**"生产或出口相似产品的越南企业正在向哪些国家出口"这个问题，数据能答、代码答不了。**

### 4.3 行业样本量

- 越南 808 家企业，567 家有出口；15 个行业，单行业 47–67 家。
- 行业级对比样本充足（≥30 家），HS 级也不弱（CORE01 84 家）。
- 隐患：行业名混有 3 个未归一的历史值（`Nội thất` 1 家、`Nông sản` 1 家、`May mặc` 1 家），已在别名表覆盖，但统计时需确保走别名。

---

## 5. Module 3 — 目标国家市场需求数据（最关键）

### 5.1 明确结论：**系统中没有目标国进口需求数据**

| 数据种类 | 是否存在 | 证据 |
|---|---|---|
| 越南企业对外出口 | ✅ 有 | `trade_records`（VN 21,634 行） |
| 中国出口 | ✅ 有（演示） | `trade_records`（CN 30,122 行） |
| 目标国从全球进口（按 HS/月/来源国） | ❌ **没有** | 无任何表存 `country × hs × month × origin` 的进口统计 |
| 目标国从越南进口 | ❌ 没有独立统计 | 只能用"越南企业出口到该国"近似，且只是样本企业 |
| 目标国从第三国进口 | ❌ 没有 | 同上 |
| 买方级采购记录 | ⚠️ 部分 | `bl_records` 3,759 行，368 个进口商，覆盖 10 个目的国 |

### 5.2 `bl_records` 的真实定位

- 目的国分布：US 2,994、JP 274、DE 147、KR 54、NL 52、CN 51、IT 43、SE 36、AU 24、ID 16。
- 原产国：CN 2,625、VN 1,134。
- 金额缺失 36 行；进口商缺失 0；目的港缺失 0。
- **它是"某些买家的采购样本"，不是"某国进口全量"**：以美国为例，2,994 条提单对应 298 个买家，但美国从越南/中国的实际进口远大于此。

### 5.3 因此哪些判断不能做

- ❌ 不能说"澳大利亚市场 1,000 万美元" —— 只能说"本数据集里，越南同行向澳大利亚出口了 2,755 万美元（40 家企业）"。
- ❌ 不能说"越南在德国市场份额 12%" —— 没有德国进口总量。
- ❌ 不能说"该市场需求增长 20%" —— 只有出口方样本，没有需求方统计。
- ✅ 可以说"该市场已有 N 家同业在供货，且本企业尚未进入"。

### 5.4 拥有"出口侧证据"的国家（前 12）

US 10,090 行 / 817 家 / 22.8 亿；DE 4,701 / 769 / 10.8 亿；JP 3,758 / 650 / 8.7 亿；KR 2,789 / 636 / 6.2 亿；CN 2,250 / 334 / 4.7 亿；AU 1,765 / 405 / 4.1 亿；MY 1,673 / 305 / 3.3 亿；IN 1,545 / 279 / 3.1 亿；NL 1,516 / 400 / 3.2 亿；ID 1,310 / 257 / 2.5 亿；VN 1,295 / 198 / 2.7 亿（CN 对越出口）；GB 1,041 / 243 / 2.3 亿。

**这 12 个国家的数字全部是"出口方申报口径"，不是"进口方统计口径"。**

---

## 6. Module 4 — 市场空白识别能力

| 类型 | 是否有实现 | 依赖 | 现状判断 |
|---|---|---|---|
| A 企业自身市场空白（已出口某产品，未进入其他国家） | ✅ `market_whitespace` | `peers.market_stats()` + 企业自身市场集合 | **能识别"同行已进入、自己没进"的国家**，但把"没出口"直接当"机会"，缺需求侧证据 |
| B 同行验证的市场机会 | ✅ 同上（本质是同一规则） | 同行出口记录 | 可给出同行家数、金额，但不能证明"该市场需要更多供应商" |
| C 增长型市场机会（目标国需求增长） | ❌ 无 | 需目标国进口时间序列 | **数据不存在**，现有 `market_growth` 是企业自身出口增长，不是市场需求增长 |
| D 竞争供应替代（供应集中/某国份额下降） | ❌ 无 | 需目标国进口来源结构 | **数据不存在**；现有 `supplier_substitution` 是"本企业进口供应商集中"，不是"目标市场竞争格局" |
| E 现有市场扩张（已进入，金额/品类/买家有空间） | ⚠️ 部分 | 企业月度 + 品类 + 买家覆盖 | `market_growth`、`buyer_concentration` 可近似，但没有"该市场还能吃多少"的判断 |

### 6.1 容易产生错误推荐的地方

1. **把"未出口"当"机会"**：`market_whitespace` 的核心证据是"同行在出口 + 本企业没有"，这在逻辑上只是"存在同业活动"，不等于"存在未满足需求"。
2. **行业口径 ≠ 产品口径**：同行按行业取，可能把"同行业但不同产品"的企业算进来（如电子行业里做家电与做元器件的）。
3. **类型去重会压掉更好的机会**：`discover()` 每种 `type` 只保留一条（`_unique`），CORE01 的 `market_whitespace` 被 `market_scale` 挤掉（同为 `market_expansion`）。
4. **国家一律平等**：没有人口/GDP/关税/物流成本，任何"空白国家"看起来都一样大。

---

## 7. Module 5 — 买家与商业关系数据

### 7.1 现状

| 项 | 数值 | 说明 |
|---|---|---|
| 具名买家 | 369 | `buyers` 表 |
| 有提单的买家 | 368 | 仅 1 个买家无交易记录 |
| 买家国别为空 | 60 | 其中国别为空的 59 个仍出现在提单里（549 条），仅 1 个无提单 |
| 提单覆盖主体 | 152 / 1,108 | 13.7% 的企业有买家级证据 |
| 提单原产国 | CN 2,625 / VN 1,134 | 说明买家既买中国货也买越南货 |
| 买家国别缺失 | 60 | 生成时未写 `country_code`（`vn_demo` 的 B/L 分支），其中 59 个仍有提单 |
| 买家国别与目的国冲突 | 0 | 一致性 OK |
| 买家 HS 覆盖 | 1–17 个 HS/买家 | 多数买家只买 1 个品类 |

### 7.2 能否找"尚未合作、但已在买同类产品的买家"

**部分能。** 可行路径：

```sql
-- 1) 目标企业出口的 6 位 HS
-- 2) 在 bl_records 里找 origin_country IN ('VN','CN')、hs_code 相同、但 importer 不在该企业买家列表
-- 3) 输出买家名、国家、采购金额、笔数、首末日期
```

数据支持这个查询（有 `importer_id`、`hs_code`、`origin_country`、`dest_country`、`amount_usd`），但**当前没有实现这条链路**（`relations.named_buyers()` 只返回"本企业自己的买家"）。

**不能做的**：把国家级统计节点当买家、把"同行买家"直接当"目标企业潜在客户"（缺"愿意换供应商"的证据）。

---

## 8. Module 6 — Opportunity Engine 规则审计

代码：`gti/opportunity.py`（595 行）、`gti/peers.py`、`gti/relations.py`、`gti/api.py::/v1/entities/{uid}/opportunities`

### 8.1 规则逐条

| 规则 | 触发条件 | 数据来源 | 输出 | 置信度 | 问题 | 商业价值 |
|---|---|---|---|---|---|---|
| `market_scale` | 某市场出口月份 ≤9 且起始距最新 <9 个月 | `trade_records`（自身） | 市场、首月、金额、占比 | base 0.72 ×HS 0.86 | 只说明"新"，不说明"大" | 中：可作"新市场跟踪" |
| `market_growth` | 近 12 月 vs 前 12 月 ≥25% 且占比 ≥8% | 自身 | 同比、金额、占比 | 0.84 ×HS | 是**企业自身**增长，不是市场需求 | 中高：可作"加投"信号 |
| `market_whitespace` | 同行已出口、本企业未进入、同行 ≥4 家且金额 ≥150 万 | `peers.market_stats`（行业） | 市场、同行家数、金额 | 0.62 ×HS ×身份 | 行业口径、无需求侧证据、被类型去重挤掉 | 中：只能作"待验证清单" |
| `buyer_replace` | 具名买家最后提单 ≥120 天，且该国海关出口仍在 | `bl_records` + `trade_records` | 买家、末票、金额 | 0.82 ×HS | 只覆盖有提单的 3 个市场；停单原因未知 | 高（在覆盖范围内） |
| `buyer_concentration` | 最大具名买家占具名金额 ≥45% | `bl_records` | 买家、占比 | 0.78 ×HS ×买家覆盖 | 分母只算"有提单的买家"，非全量 | 中高：风控视角 |
| `supplier_substitution` | 最大供应商占进口 ≥45% | `trade_records`（进口）+ 对手方 | 供应商、占比、候选 | 0.80 ×HS ×供应商覆盖 | 身份覆盖不足时降级；候选未核验 | 中高：采购降本 |
| `buyer_evidence_gap` | 有出口但该市场无提单 | 两者 | 市场、覆盖 0% | 0.74 ×HS | 只能说明"没证据"，不能说明"没买家" | 中：数据质量提示 |

### 8.2 总体判断

- **是"规则化机会提示系统"，不是"商业机会识别系统"。**
- 能回答：去哪（国家）、找谁（具名买家/供应商）、为什么（金额/占比/趋势）。
- 不能回答：这个国家要不要、能卖多少、价格多少、竞争多激烈、该备多少货。
- 最"实"的两条是 `buyer_replace` 与 `supplier_substitution`（有具体对象、有金额、有日期）；最"虚"的是 `market_whitespace`（只有同行存在性）。

---

## 9. 数据能力矩阵

| 分析能力 | 所需数据 | 是否具备 | 可信度 | 覆盖情况 | 主要缺口 |
|---|---|---|---|---|---|
| 企业出口画像 | 企业贸易记录 | **Available** | 高（金额/月份/方向完整） | 866/1,108 家有贸易 | 无 |
| 企业产品画像 | HS 产品数据 | **Simulated** | 低（六位全模拟） | 100% 有码，0% 真实 | 真实 HS 申报 |
| 同行出口对标（行业） | 同行贸易记录 | **Available** | 中高 | VN 15 行业、47–67 家/行业 | 行业口径粗 |
| 同行市场覆盖 | 同行目的国 | **Available** | 中高 | 37 国 | Top-N、18 个月窗口 |
| 同产品同行对标（6 位 HS） | 同行 HS 级记录 | **Partial** | 中（数据有、代码无） | 2,604 个企业×HS 组合 | 缺 HS 过滤逻辑 |
| 目标国进口需求 | 目标国进口统计 | **Unavailable** | — | 0 国 | 整类数据缺失 |
| 市场增长分析（需求侧） | 多期进口数据 | **Unavailable** | — | 0 | 同上 |
| 竞争供应分析（目标国来源结构） | 进口来源国数据 | **Unavailable** | — | 0 | 同上 |
| 越南供应份额 | 目标国进口 + 越南出口 | **Unavailable** | — | 0 | 同上 |
| 买家识别（自有） | 具名买家 + 提单 | **Available** | 中高 | 152/1,108 主体 | 60 个买家缺国别 |
| 潜在买家匹配（未合作） | 买家采购 + HS 匹配 | **Partial** | 中 | 3,759 提单可查 | 未实现查询链路 |
| 市场机会评分 | 上述综合 | **Simulated** | 低 | 规则分 0.5–0.85 | 缺需求/竞争权重 |
| AI 商业建议 | 结构化证据 | **Partial** | 中 | 模板化 5 层输出 | 缺行动成本/优先级 |

---

## 10. 三家企业机会分析示例（真实数据，非编造）

> 所有数字来自 `demo.db` 只读查询；`data_status='synthetic'`，仅用于演示。

### 10.1 CORE01 ｜Sao Mai Electronics（电子）— 场景①：同行进入更多市场

| 项 | 值 |
|---|---|
| 企业出口 | 35,207,610 美元（36 个月，2023-01…2025-12） |
| 主要产品 | HS 85 电机电气（100% 出口额） |
| 自有市场 | US 33.5%、DE 21.7%、JP 15.8%、MY 9.8%、KR 9.8%、NL 7.9%、AU 1.6% |
| 买家证据 | US/JP/DE 有提单（覆盖 99.7%/99.9%/99.8%）；MY/KR/NL/AU 只有海关记录 |
| 行业同行 | 43 家（18 个月窗口），市场 US 3,471 万/JP 1,397 万/CN 1,694 万/KR 1,006 万/DE 992 万 |
| **同产品同行** | **84 家，8 个市场**：US 134.7M/84 家、JP 80.0M/83、CN 67.2M/82、DE 55.8M/78、KR 48.6M/78、AU 27.6M/40、NL 14.6M/37、IN 9.5M/32 |
| 未进入市场 | CN（82 家同行，6,722 万）、IN（32 家，952 万） |
| 识别机会 | `market_scale AU`（0.58 中）、`market_growth US`（0.67 高）、`supplier_substitution CN`（0.64 中）、`buyer_concentration US`（0.55 中） |
| 可行动 | ①AU 新市场：先确认 1 个本地买家再投产能；②US 增长：核对是否单买家驱动；③CN 采购：3 家候选供应商询价 |
| **不能得出** | 澳大利亚市场总需求、越南在澳份额、CN 市场是否仍有空间（缺进口数据） |
| 缺的关键证据 | 澳大利亚进口统计（HS 85，按月、按来源国）、CN 进口统计、AU 买家名单 |

### 10.2 CORE04 ｜Ca Mau East Sea Seafood（水产）— 场景②：现有市场下降、其他市场有增长

| 项 | 值 |
|---|---|
| 企业出口 | 36,781,313 美元（36 个月） |
| 主要产品 | HS 03 鱼及水产制品 |
| 自有市场 | US 52.1%、JP 19.8%、CN 14.1%、KR 14.0% |
| 买家证据 | US 有 1 个买家（Gulf Coast Seafood，31 票，1,652 万美元，末票 2025-07-15，覆盖 86.3%）；JP 有 1 个（覆盖 99.8%）；CN/KR 无提单 |
| 行业同行 | 33 家，市场 US 2,610 万/JP 1,954 万/CN 1,209 万/KR 1,089 万/AU 1,015 万/DE 735 万 |
| 识别机会 | `buyer_replace US`（0.66 中）、`supplier_substitution TH`（0.64）、`market_whitespace AU`（0.50 低）、`buyer_evidence_gap CN`（0.59） |
| 可行动 | ①US：优先补位 Gulf Coast 的缺口（该国海关出口仍在，6 个月 320 万美元）；②AU：同行 27 家在供货，可先做买家验证；③CN/KR：先补提单证据再谈流失 |
| **不能得出** | 美国水产进口总量与越南份额、Gulf Coast 为何停单（价格/合规/换供应商未知） |
| 缺的关键证据 | 美国进口统计（HS 03）、Gulf Coast 采购联系人/订单状态、AU 买家名单 |

### 10.3 CORE07 ｜An Phat Precision Mechanics（机械）— 场景③：有能力但缺市场/买家证据

| 项 | 值 |
|---|---|
| 企业出口 | 18,519,292 美元；进口 11,437,413 美元 |
| 主要产品 | HS 84 机械器具（100% 出口） |
| 自有市场 | JP 43.4%、US 33.0%、DE 23.5% |
| 买家证据 | JP/US 有提单（99.0%/100.1%）；**DE 无提单**（customs_only，0%） |
| 供应商 | Shenzhen Precision Parts（CN，61%）、Osaka Bearing（JP，22%）、Busan Metal Works（KR，17%） |
| 行业同行 | 40 家，市场 US 3,188 万/JP 2,246 万/CN 1,933 万/DE 1,419 万/AU 1,407 万/KR 1,061 万 |
| 识别机会 | `market_growth JP`（0.67 高）、`supplier_substitution CN`（0.64）、`buyer_concentration JP`（0.62）、`market_whitespace AU`（0.50 低） |
| 可行动 | ①DE：先补齐买家证据（现只有海关层）；②AU：35 家同行在供货，值得一次买家验证；③CN 供应商：3 家候选，但均未核验（`verified:False`） |
| **不能得出** | 德国市场规模、AU 是否有采购意愿、候选供应商是否真实可替代 |
| 缺的关键证据 | DE/AU 进口统计、AU 买家、候选供应商资质 |

---

## 11. P0 / P1 / P2 数据缺口

### P0 — 影响分析正确性

| # | 问题 | 证据 | 最小可行修复 |
|---|---|---|---|
| P0-1 | 没有目标国进口需求数据 | 全库无 `country×hs×month×origin` 进口表 | 接 1–2 国海关进口统计（如 AU/DE），按 HS6+月+来源国入表 |
| P0-2 | HS 六位全为模拟推断 | `hs_code_status='synthetic_inferred'` 51,752 行 | 真实数据接入后重算；演示态继续标 `simulated` |
| P0-3 | 同行只按行业、不按产品 | `peers.market_stats()` SQL 无 HS 条件 | 加 `hs_prefix` 参数（数据已支持，84 家/8 市场） |
| P0-4 | 买家国别缺失 60 个（其中 59 个有提单） | `buyers.country_code IS NULL` | 生成器补 `country_code`，迁移回填 |

### P1 — 影响机会发现

| # | 问题 | 证据 | 最小可行修复 |
|---|---|---|---|
| P1-1 | `market_whitespace` 缺需求侧证据 | 规则只用同行存在性 | 引入进口统计后再判"空白" |
| P1-2 | 类型去重压掉更好机会 | CORE01 whitespace 被 market_scale 挤掉 | 每类保留 2 条，或按分数全局排序 |
| P1-3 | 买家覆盖仅 3 个市场/企业 | CORE04 只有 US/JP 有提单 | 扩大提单覆盖，或明确标注"证据仅限 X 国" |
| P1-4 | 无竞争供应结构 | 无目标国来源国数据 | 进口统计落地后加"来源国份额变化" |

### P2 — 影响建议可执行性

| # | 问题 | 最小可行修复 |
|---|---|---|
| P2-1 | 无买家联系人/订单状态 | 买家表加 `contact`、`last_order_status`（演示可留空并标注） |
| P2-2 | 无企业产能/认证信息 | 加 `capacity`、`certifications` 字段（演示数据） |
| P2-3 | 无市场进入成本（关税/物流/合规） | 接静态关税表 + 港口距离 |
| P2-4 | 无行动优先级 | 用"证据强度 × 金额 × 覆盖"算排序分 |

---

## 12. 下一阶段建议开发顺序

1. **数据层（1–2 周）**：接 1 个目标国进口统计（建议澳大利亚或德国，HS6 + 月 + 来源国），落 `import_records` 表；同时补 60 个买家的国别。
2. **口径层（3–5 天）**：`peers.market_stats(hs_prefix=...)`、`relations.market_demand()`、`opportunity` 的 C/D 类规则改吃进口数据；把"未出口 ≠ 机会"写进规则注释与测试。
3. **证据层（3–5 天）**：潜在买家匹配链路（未合作买家 + 同 HS + 从越南/竞争国采购），输出"候选买家清单 + 证据 + 缺口"。
4. **展示层（2–3 天）**：企业页加"市场证据等级"（有需求数据/仅同行证据/仅自身出口），机会卡区分"可行动/待验证/数据不足"。
5. **不建议现在做**：市场机会评分模型、AI 自动建议、多国扩展——在需求数据缺失前做这些只会把假设包装成结论。

---

## 13. 数据来源与模拟边界

- 全部贸易/提单/买家/汇率数据均为**合成演示数据**：`data_status='synthetic'`、`data_sources.trust_level='synthetic'`、`entity_identifiers.synthetic=1`。
- 企业名称：8 家核心为 `demo_curated`，其余 `legacy_unverified`；无一是工商核验名称。
- HS：全部 `synthetic_inferred`，`classification_confidence=0`；不得作为真实商品归类证据。
- 汇率：`synthetic_derived`（贸易行反推）或 `synthetic_modeled`（人工序列），非官方汇率。
- 买家：提单中的进口商为合成主体；`BL` 编号、港口、金额均为生成值。
- 任何对外材料必须标注 "Synthetic demo dataset — not real market data"。

---

## 附录 A：本次审计用到的只读查询（可复现）

```sql
-- 字段覆盖
SELECT COUNT(*) FROM trade_records WHERE quantity > 0;               -- 51,756
SELECT COUNT(*) FROM trade_records WHERE fx_rate IS NOT NULL;        -- 51,575
SELECT COUNT(*) FROM trade_records WHERE partner_entity_uid <> '';   -- 662
-- 转口
SELECT COUNT(*) FROM trade_records WHERE transit_flag = 1;           -- 4,652
-- 同产品同行（CORE01）
WITH mine AS (SELECT DISTINCT substr(hs_code,1,6) h FROM trade_records
              WHERE entity_id='CORE01' AND LENGTH(hs_code)=6)
SELECT t.partner_country, COUNT(DISTINCT t.entity_id), SUM(t.amount_usd)
FROM trade_records t JOIN entities e ON e.entity_id=t.entity_id
WHERE e.country_code='VN' AND e.entity_type='company' AND t.entity_id<>'CORE01'
  AND substr(t.hs_code,1,6) IN (SELECT h FROM mine)
  AND lower(t.direction) IN ('e','export') AND t.amount_usd>0 AND t.transit_flag=0
GROUP BY 1 ORDER BY 3 DESC;
-- 买家国别缺失
SELECT COUNT(*) FROM buyers WHERE country_code IS NULL;              -- 60
```

## 附录 B：审计中发现的、但不属于本次修复范围的问题

1. `relations.buyer_evidence()` 对 CORE02 的 JP 市场算出 100.6% 覆盖率（提单金额 > 报关金额 8 处，最大 101.3%），根因是 `core_demo.py` 给 B/L 金额加了 0.96–1.04 抖动。属生成器口径问题，记录在此，未改。
2. 行业字段存在 3 个未归一历史值（各 1 家），依赖 `INDUSTRY_ALIAS` 才能正确分组。
3. `opportunity.discover()` 每种类型只保留一条，导致同类中更优的机会可能被压掉。
4. CORE06 只有 7 个月数据、CORE08 无数据，属设计内"数据缺口"演示样本，不是缺陷。

---

*报告完成时间：2026-12-05 · 审计基线 `2eedc44` · 未修改任何业务数据*
