# GTI Demo 4.3 — Data Provenance & Intelligence Consistency

> 迁移式改造，不新增模块、不改前端结构、不换架构。目标：任何数字都能回答"来源是哪一层、可不可信、是否同一口径"。

## 1. 改动文件

| 文件 | 变更 |
|---|---|
| `gti/migrations/0012_provenance.py` | 新增：`trade_records` 五个溯源列、`entities` 两个名称列、`fx_rates` 三个汇率溯源列；HS 六位码标注、月度推导汇率、名称分离与去重 |
| `gti/migrations/0013_core_hs_provenance.py` | 新增：八家核心企业重建后 HS 回到 2 位，按章节补 6 位并标记 `synthetic_inferred` |
| `gti/relations.py` | 新增 `monthly()`、`provenance()`、`_chapter_block()`（出口/进口双向）、`sourcing_chapters`；`for_entity()` 统一返回 monthly/provenance |
| `gti/repo.py` | `entity()` 改为"身份来自实体行、贸易数字全部来自 relations"；`coverage` 增 `months`/`export_markets`/`buyer_evidence`；产品按主导方向取章节并带 `synthetic_hs_share_pct`；新增 `provenance`、`english_name` 回落 `display_name_en` |
| `gti/opportunity.py` | `own_last`/`_months_with_data` 只看有效行；供应商集中度分母改为全部有效进口额并输出两种 share 与覆盖率；新增 `_confidence()`（来源/身份/提单覆盖）与 `gap.hs_simulated`、`gap.identity_simulated`；`market_whitespace` 排除进口来源国 |
| `gti/datasets/core_demo.py` | 重建核心数据时直接写 6 位 HS 与四个溯源字段（避免重建后再污染） |
| `gti/migrations/0009_data_completion.py` | `pypinyin` 缺失时抛错，不再静默跳过 |
| `requirements.txt` | 增 `pypinyin>=0.53` |
| `web/v2/app.js` | 企业页改用 `/relations` 的 coverage/monthly/chapters/sourcing_chapters；产品卡显示"演示模拟归类"与 HS 溯源；机会卡与详情显示置信度徽章 |
| `web/v2/i18n.js` / `app.css` | 新增 15 个三语键与 `.conf` 徽章样式 |
| `tests/test_provenance.py` | 新增 20 项 |
| `tests/test_unified_layer.py` / `test_identity_vi.py` / `test_phase1_api.py` | 按新契约修正（`display_name_en`、`months_with_data == months`、6 位容差） |

## 2. 五态来源

| 状态 | 含义 | 本库实例 |
|---|---|---|
| `source_verified` | 客户提供并具名来源、可追溯 | 演示库无（真实接入后才会有） |
| `transformed` | 真实数据经换算/映射，可回原值 | 演示库无 |
| `synthetic_derived` | 由规则从合成数据推导（汇率） | `fx_rates.rate_source='synthetic_derived'` 84 行 |
| `synthetic_inferred` | 合成推断（HS 六位码、名称音译） | 51,752 行 HS、1,138 个 `display_name_en` |
| `unknown` | 源数据缺失 | HS 空码 4 行 |

规则：**字段完整不等于真实**；`synthetic_*` 一律不计入真实覆盖率，也不作为商品级证据。

## 3. HS 来源

- 新增列：`original_hs_code`、`hs_code_status`、`classification_method`、`classification_confidence`。
- 分布：`synthetic_inferred` 51,752 行（`deterministic_allocation_from_chapter` / `..._from_heading`，confidence 0）、`unknown` 4 行。
- 前端：产品卡固定提示"演示模拟归类——HS 编码为推断值，非申报值。"，机会页数据缺口列出"HS 编码为模拟值，因此商品结论只到章节级"。
- 测试：`test_short_codes_are_flagged`、`test_every_simulated_row_keeps_its_source_code`、`test_no_row_claims_verified_classification`。

## 4. 汇率

- 新增列：`rate_source`、`rate_method`、`period_month`；`trade_records.fx_rate_source`。
- 做法：按 `currency + month` 用 `SUM(amount_usd)/SUM(amount_original)` 推导月均价，写 84 条 `synthetic_derived` / `implied_trade_record_rate` 行；CN 30,118 行回写 `fx_rate`、`fx_as_of`、`fx_rate_source='implied_monthly'`；USD 行标 `unit_currency`；原有 72 条标 `synthetic_modeled` / `sbv_monthly_model`。
- 测试：`test_fx_rows_carry_provenance`、`test_cn_rows_have_implied_monthly_rate`。

## 5. 名称

- `english_name` 只放真实英文名；生成名放 `display_name_en`，`name_translation_status='transliterated'`；全库去重 0 冲突；`pypinyin` 缺失直接报错。
- 测试：`test_generated_names_are_separated`。

## 6. Profile 与 Relations 同源

- `repo.entity()` 的覆盖度、月度序列、产品构成、伙伴国家全部改由 `relations.for_entity()` 提供；SQL 只保留身份字段。
- 一致性：CORE01–08 的 `export_usd`/`import_usd`/`months_with_data`/月度序列逐月比对完全一致（`test_profile_matches_relations`，8 个参数化用例）。
- 实例（CORE04）：出口 36,781,313.13、进口 3,735,050.90、36 个月、4 个出口市场、提单覆盖 50%。

## 7. 时间窗口

- `own_last` 与 `_months_with_data` 只统计有效行（`amount_usd>0`、`transit_flag=0`、方向为 export/import）。
- 效果：CORE07 窗口回到自身 2025-12，不再被全库 2026-09 拉长；`market_whitespace` 的同行对比使用 18 个月窗口。
- 测试：`test_opportunity_windows_are_entity_local`。

## 8. 供应商集中度

- 分母从"具名供应商合计"改为"全部有效进口额"，同时输出 `share_of_import`、`share_of_named`、`coverage` 与 `n`。
- CORE07 实例：Shenzhen Precision Parts 61.1%（占全部进口）＝61.1%（占具名供应商），覆盖率 100%。
- 测试：`test_supplier_share_uses_import_total`。

## 9. 置信度

- 规则基线（0.48–0.84） × HS 全模拟（×0.86）× 身份非登记（×0.93）× 提单覆盖 <50%（×0.88，仅买家类）。
- 分级：≥0.66 高 / ≥0.50 中 / 其余低。CORE07 实例：市场扩张 JP 高（0.67）、供应链 CN 中（0.64）、买家集中 JP 中（0.62）、空白市场 AU 低（0.50）。
- 测试：`test_confidence_is_bounded`。

## 10. 测试结果

| 套件 | 结果 |
|---|---|
| `test_core_consistency.py` | 31 passed |
| `test_demo10.py` | 24 passed |
| `test_demo11.py` | 18 passed |
| `test_demo13.py` | 26 checks passed |
| `test_demo14.py` | 23 passed |
| `test_identity_vi.py` | 15 passed |
| `test_phase1_api.py` | 33 passed |
| `test_phase1_1.py` | 17 passed（2 未测：需外部 HTTP 与 V1 实例） |
| `test_relations.py` | 12 passed |
| `test_unified_layer.py` | 20 passed |
| `test_provenance.py` | 20 passed |

## 11. 已知限制

- 演示库仍全部为合成数据，`source_verified`/`transformed` 两条通路要等真实接入才会出现。
- HS 六位码是确定性的章节内分配，不代表真实归类；商品级结论只到章节。
- 汇率是"交易记录反推"的演示序列，不是 SBV 官方牌价。
- 五家 `counterparty` 的 `display_name_en` 留空（它们本身已是拉丁名）。
- 置信度是规则打分，不是概率校准。
