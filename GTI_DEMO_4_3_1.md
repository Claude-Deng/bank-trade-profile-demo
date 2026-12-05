# GTI Demo 4.3.1 — Provenance Integrity & Confidence Calibration

基线 `520b02c739de7db7c8a075db44f49c61cb5beb57`。只修 4.3 留下的五个问题，未新增业务模块、未改前端结构。

## 1. 修改文件

| 文件 | 变更 |
|---|---|
| `gti/migrations/0012_provenance.py` | HS 状态不再按国家推断；名称迁移不再清空原值；汇率只取有效行 |
| `gti/migrations/0014_provenance_repair.py` | 新增：修复已损坏的库，可重复执行 |
| `gti/relations.py` | `provenance()` 分列真实/模拟/未知/转换数量与覆盖率；`markets` 不再截断到 6 个 |
| `gti/opportunity.py` | 供应商覆盖率进入置信度（阈值集中定义）、覆盖缺口、上限约束 |
| `gti/datasets/core_demo.py` | 重建核心企业时保留 `display_name_en` 与 `name_translation_status` |
| `web/v2/app.js`、`web/v2/i18n.js` | 企业页去掉 `e.products/e.partners/e.monthly/e.coverage` 回退；补 `company.kpi.no_rel` |
| `tests/test_provenance_431.py` | 新增 22 项 |
| `tests/test_core_consistency.py` | 改为在临时副本上重建，避免改动真实库 |
| `tests/test_unified_layer.py` | 名称断言改为新契约 |

## 2. 原来的错误逻辑

1. **HS**：`_hs()` 对 2/4 位编码写 `source_verified if country_code != 'VN'`，并给 `classification_confidence = 1.0`。国家代码、编码长度都不构成来源证据。
2. **名称**：`_names()` 把 `english_name` 整体搬到 `display_name_en`、统一标 `transliterated`，再 `english_name = NULL`。真实英文名被当成音译并清空。
3. **汇率**：`_fx()` 只按 `country_code='CN'` 聚合，未排除 `transit_flag = 1`，也未限定币种与方向；转口大额记录会直接改变月度汇率。
4. **置信度**：`_confidence()` 只接收 HS、身份、提单覆盖三个参数，供应商覆盖率算出来但从未使用；无论供应链识别得多差，供应商集中风险都可能报高置信度。
5. **企业页**：`renderCompany()` 在 `rel` 缺失时回退 `e.coverage / e.monthly / e.products / e.partners`，等于保留第二套数据源。

## 3. 修改后的实现

- **HS**：只有存在来源记录才允许 `source_verified`；本库没有任何来源记录，因此 6 位码一律 `synthetic_inferred`（VN 记 `deterministic_allocation_from_chapter`、CN 记 `..._from_heading`，confidence 0），保留的历史 2/4 位码记 `unknown` + `chapter_as_published` / `heading_as_published`，confidence 为 NULL。`provenance()` 输出 `hs_verified_rows / hs_synthetic_rows / hs_unknown_rows / hs_transformed_rows` 与三个 share，`hs_evidence_coverage_pct = (verified + transformed) / total`。
- **名称**：`english_name` 永不置空；迁移只补 `display_name_en` 并标 `legacy_unverified`；只有生成器明确声明的 8 家核心企业标 `source_declared`；去重只改 `display_name_en`，且跳过 `source_declared`；重复执行结果不变。
- **汇率**：`amount_usd > 0 AND amount_original > 0 AND transit_flag = 0 AND month IS NOT NULL AND direction ∈ {e,export,i,import} AND currency ∈ {CNY,EUR,JPY,MYR}`，按 `SUM(usd)/SUM(orig)` 加权；写入 `rate_source='synthetic_derived'`、`rate_method='implied_trade_record_rate'`，并注明是交易反推序列而非官方牌价。
- **置信度**：`SUPPLIER_COVERAGE_TIERS` 集中定义 90/60/30 三档（1.00 / 0.90 / 0.78 / 0.60）；覆盖 <60% 时强制上限 0.62，并追加 `conf.supplier_coverage_low` 因子；机会缺口新增 `gap.supplier_coverage`（含未分配进口额）。`share_of_import` 与 `share_of_named` 两种口径都保留。
- **企业页**：`hasRel = coverage.months > 0`；无关系数据时四个 KPI 显示 "—" + `暂无关系数据`，趋势、商品、伙伴、溯源行全部为空态，不再读取 `e.*`。商品方向按主导方向取 `chapters` / `sourcing_chapters`，不会把进口来源国当出口市场。

## 4. 新增测试与实际结果

`tests/test_provenance_431.py`（22 项，全部实际执行）：

- HS：`test_no_row_claims_a_verified_hs_without_evidence`、`test_six_digit_codes_are_simulated`、`test_unknown_codes_carry_no_confidence`、`test_original_code_is_kept`、`test_provenance_reports_verified_and_synthetic`
- 名称：`test_real_names_are_not_cleared`（0 条空值）、`test_unknown_names_are_not_called_transliterated`（0 条 transliterated）、`test_curated_names_stay_declared`、`test_generated_display_names_are_separate`、`test_repair_is_idempotent`、`test_display_names_are_unique`
- 汇率：`test_monthly_rate_matches_valid_rows_only`（与重算值误差 <1e-4）、`test_transit_rows_do_not_move_the_rate`（插入 9,000 万转口记录后汇率不变）、`test_fx_rows_are_marked_synthetic`
- 置信度：`test_supplier_coverage_tiers_are_monotonic`、`test_confidence_falls_with_coverage`（100% > 30% > 5% ≥ 0%）、`test_no_import_records_means_no_high_confidence`
- 同源：`test_profile_matches_relations`（CORE01/04/07 的出口、章节、月度、市场四项合计完全相等）、`test_import_chapters_are_a_separate_list`
- 前端：`test_company_page_has_no_legacy_fallbacks`（在 `renderCompany` 源码内断言四个 `e.*` 均不出现）

全套结果（均实际运行）：

| 套件 | 结果 |
|---|---|
| `test_provenance_431.py` | 22 passed |
| `test_core_consistency.py` | 31 passed |
| `test_demo10.py` / `test_demo11.py` | 24 / 18 passed |
| `test_demo13.py` | 26 checks passed |
| `test_demo14.py` | 23 passed |
| `test_identity_vi.py` | 15 passed |
| `test_phase1_api.py` | 33 passed |
| `test_phase1_1.py` | 17 passed，2 not tested（需 `GTI_BASE` 的 HTTP/V1 用例） |
| `test_relations.py` / `test_unified_layer.py` / `test_provenance.py` | 12 / 20 / 20 passed |

## 5. 迁移兼容性

- **空库**：`GTI_DB=<new>.db python scripts/migrate.py` 从 0000 到 0014 全部应用，15 个迁移通过。
- **旧库**：`0014_provenance_repair` 幂等；连续执行两次，`entities` 的名称三元组与状态完全一致（`test_repair_is_idempotent`）。
- **回滚点**：执行前自动备份 `backups/demo-20261205-182854.db`。
- **0012 修正后**：新库直接得到正确状态；旧库靠 0014 修正，无需重建数据。

## 6. 未解决问题

- `source_verified` / `transformed` 两条通路仍无真实数据可验证，只能等接入客户数据源。
- HS 六位码仍是章节内确定性分配，商品级结论只到章节。
- 汇率是交易反推序列，不是 SBV 官方牌价。
- 30 家 counterparty 没有 `display_name_en`（本身已是拉丁名）。
- `test_phase1_1` 的 2 个 HTTP/V1 用例未执行（无外部实例）。
- 置信度是规则打分，未做概率校准。

## 7. Git commit

见提交 `feat(demo4.3.1): provenance integrity and coverage-aware confidence`（本文件随该提交入库）。
