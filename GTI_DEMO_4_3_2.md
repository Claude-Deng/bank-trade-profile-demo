# GTI Demo 4.3.2 — Final Provenance Semantics

基线：`2d4d0df feat(demo4.3.1)`

本轮只做三处语义修复 + 迁移幂等测试，没有新增业务模块、没有改前端信息架构、没有改八家演示企业的故事。

---

## 1. 修改文件

| 文件 | 变更 |
| --- | --- |
| `gti/migrations/0015_provenance_semantics.py` | 新增。名称状态归位、汇率推导/写入同口径、`fx_rates.sample_count` |
| `gti/migrations/0014_provenance_repair.py` | 核心企业名称改 `demo_curated`；汇率回写限定有效行 |
| `gti/migrations/0012_provenance.py` | 汇率回写限定有效行（避免同月同币种无条件覆盖） |
| `gti/datasets/core_demo.py` | 重建核心企业时名称状态写 `demo_curated` |
| `gti/relations.py` | `provenance()` 改为按实际编码长度 + 分类状态判定粒度，补全统计 |
| `web/v2/app.js` | 溯源行按 `hs_granularity_key` 走三语，并显示名称来源状态 |
| `web/v2/i18n.js` | 新增 `prov.hs.*`（五态）、`prov.name*`（五态）三语键；补 `cov.identity.sub` 的 vi/zh |
| `tests/test_provenance_432.py` | 新增 18 项（见 §4） |
| `tests/test_provenance_431.py` / `tests/test_unified_layer.py` | 断言随新语义调整（`demo_curated`、排除行显式标记） |
| `scripts/run_tests.ps1` | 新增。逐文件运行脚本式与 pytest 式测试 |

## 2. 三个问题怎么修

### 2.1 演示企业英文名不再冒充"来源声明"

- 原逻辑（4.3.1）：`CORE_ENGLISH` 里人工整理的 8 个英文名写进 `english_name` 并标 `source_declared`。
- 现逻辑：统一标 `demo_curated`；`0015._names()` 会把任何残留的 `source_declared` / `source_verified` 降级 —— 8 家改 `demo_curated`，其余历史行落 `legacy_unverified`。
- 自动音译仍是 `transliterated`；真实外部来源状态保留；`english_name` 原值不覆盖、不删除，去重只动 `display_name_en`。

### 2.2 汇率：推导集合 = 写入集合

- 原逻辑：聚合时排除了转口/无效行，但 `UPDATE ... SET fx_rate_source='implied_monthly'` 只按 `country_code + currency + month` 覆盖，同月同币种的非有效行也被写成"推导汇率"。
- 现逻辑（`0015._fx()`）：
  1. 先把不满足 `VALID_SQL` 的 CN 外币行显式写 `fx_rate=NULL, fx_as_of=NULL, fx_rate_source='excluded_from_derivation'`；
  2. 再用**同一个** `VALID_SQL` 聚合 `SUM(amount_usd)/SUM(amount_original)`；
  3. 样本 < 3 的月份/币种直接跳过（不猜），并在 report 里列出；
  4. 写入回填仍用同一条件，`fx_rates.sample_count` 记录当月该币种有效样本数；
  5. USD 行保持 `unit_currency`；旧的人工序列保持 `synthetic_modeled`。
- 结果：`implied_monthly` 8,830 行、`excluded_from_derivation` 181 行、`unit_currency` 21,111 行，VN 21,634 行无 CNY 口径汇率（`fx_rate_source` 为空，属未参与推导）。

### 2.3 HS 粒度不再只看"有没有编码"

- 原逻辑：`provenance()` 只要 `trade_rows > 0` 就把粒度写成 `6-digit`。
- 现逻辑：统计实际长度（6/4/2/其它）与分类状态（verified / synthetic_inferred / unknown / transformed），再判定五态：
  - `no trade data`：无贸易行；
  - `mixed granularity`：存在两种以上长度；
  - `6-digit (verified)`：全部 6 位且全部 `source_verified`；
  - `6-digit (simulated)`：全部 6 位且全部 `synthetic_inferred`；
  - `unverified classification`：6 位但来源未知，或存在非 6 位。
- 同步返回：`hs_six_digit_rows`、`hs_verified_rows`、`hs_synthetic_rows`、`hs_unknown_rows`、`hs_with_original_code`、`hs_verified_share_pct`、`hs_synthetic_share_pct`、`hs_six_digit_share_pct`、`hs_original_share_pct`、`hs_evidence_coverage_pct`。
- 前端文案：`HS：6 位（模拟）· 330 行模拟 HS · 0 行月度推导汇率 · 名称：演示整理`（EN：「HS: 6-digit (simulated) · 90 simulated HS rows · 26 implied monthly FX rows · Name: legacy, unverified」）。

## 3. 迁移执行方式

```powershell
cd D:\harnessspaces\bank_demo_data
python scripts\migrate.py            # 本次应用 0015
python scripts\migrate.py --status   # 查看已应用版本
```

- 自动备份：`backups/demo-<stamp>.db`（本轮 `demo-20261205-190356.db`）。
- 依赖：`0015` 依赖 `0012/0013/0014` 引入的 `original_hs_code`、`hs_code_status`、`display_name_en` 等列；缺列会抛 `sqlite3.OperationalError`，不会静默跳过（`fx_rates.sample_count` 由 `0015` 自行补列）。
- 幂等：`0015` 的每步都是 `UPDATE ... WHERE 条件` 或 `ON CONFLICT DO UPDATE`，重复执行不产生新行、不改变已确认状态（`tests/test_provenance_432.py::test_migration_is_idempotent`）。

## 4. 新增测试清单（18 项，全部真跑）

`tests/test_provenance_432.py`

1. `test_core_names_are_demo_curated` — 8 家核心企业名称状态均为 `demo_curated`
2. `test_real_english_name_is_preserved` — 真实 `english_name` 不被清空、不被降级
3. `test_transliteration_is_not_upgraded` — 音译状态保持
4. `test_display_name_is_separate` — 展示名与原始字段分离
5. `test_migration_is_idempotent` — 连跑两次：名称、汇率行数与汇率和、`implied_monthly` 行数完全一致
6. `test_transit_rows_do_not_drive_fx` — 转口行被标 `excluded_from_derivation` 且 `fx_rate IS NULL`
7. `test_invalid_amount_rows_do_not_drive_fx` — 零原币/零美元行同上
8. `test_wrong_direction_rows_do_not_drive_fx` — 非进出口方向行同上
9. `test_fx_write_scope_matches_calculation` — `implied_monthly` 行数 == `VALID_SQL` 行数
10. `test_fx_rate_is_weighted_monthly_average` — 写入汇率 == `SUM(usd)/SUM(orig)`（误差 < 1e-4）
11. `test_insufficient_samples_are_skipped` — 2 行样本的月份不生成 `fx_rates`，也不回写
12. `test_sample_count_matches_rows` — `sample_count` == 当月该币种有效行数
13. `test_granularity_no_trade` — `vn-core-08` → `no_trade`
14. `test_granularity_simulated` — `vn-core-01` → `simulated` 且 6 位行数 == 贸易行数
15. `test_granularity_mixed` — 混入 4 位码 → `mixed`
16. `test_granularity_unverified` — 状态置 `unknown` → `unverified`
17. `test_granularity_verified_requires_evidence` — 状态置 `source_verified` → `verified`，证据覆盖率 100%
18. `test_ids_and_links_survive` — 主体数、uid 去重数、贸易关联行数不变

## 5. 实际执行结果

命令：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_tests.ps1
```

结果（逐文件真实执行，脚本式测试用 `python` 跑、pytest 测试用 `pytest -q` 跑）：

| 套件 | 结果 |
| --- | --- |
| test_core_consistency.py | 31 passed, 0 failed |
| test_demo10.py | 24 passed, 0 failed |
| test_demo11.py | 18 passed, 0 failed |
| test_demo13.py | network checks passed |
| test_demo14.py | 23 passed |
| test_identity_vi.py | 15 cases, 0 failed |
| test_phase1_1.py | 17 passed, 0 failed, 2 not tested |
| test_phase1_api.py | 33 checks, 0 failed |
| test_provenance.py | 20 passed |
| test_provenance_431.py | 22 passed |
| test_provenance_432.py | 18 passed |
| test_relations.py | 12 passed |
| test_unified_layer.py | 20 passed |

合计 **261 项检查通过，0 失败**（demo13 为交互校验，单列）。

## 6. 历史数据是否已修

是，已在 `demo.db` 上应用 `0015`：

- 名称：8 家 `demo_curated`，1,130 家 `legacy_unverified`，0 家 `source_declared` / `source_verified`。
- 汇率：`implied_monthly` 8,830 行（4 币种 × 21 个月，样本 119–181 行/月），`excluded_from_derivation` 181 行，`unit_currency` 21,111 行。
- HS：51,752 行均为 6 位，`synthetic_inferred`（核心 1,474 行由 `0013` 补齐后同样标记），`unknown` 4 行保留。
- 空库验证：`GTI_DB=<new>` 从 `0000` 起到 `0015` 共 16 个迁移全部应用成功。

## 7. 未解决问题

1. 汇率仍为**从贸易行反推**的推导值，`synthetic_derived` 不得当作官方汇率；接真实 SBV 序列后需重跑 `0015` 覆盖。
2. `fx_excluded_rows` 只统计被排除的外币行，不含"本来就无汇率"的 USD 行与 VN 行。
3. 名称 `legacy_unverified` 仅代表"未核验"，不代表错误；真实客户接入时应由数据源提供 `source_declared` 并走独立核验。
4. HS 证据覆盖率目前全库为 0%（没有任何真实六位申报证据），这是演示数据的客观限制，已在 `GTI_DEMO_4_0_AUDIT.md` 与本文档标注。

## 8. Git

- commit：见本次提交（`fix(demo4.3.2): final provenance semantics`）
- 分支：`main`，已推送
