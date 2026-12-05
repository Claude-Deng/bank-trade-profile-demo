# GTI 4.3.3 — Data Integrity & Provenance Consistency

基线：`2eedc4484eeffc80355fc7abe3e1b6be58783723` · 迁移：`0016_data_integrity`
所有数字均来自实际执行（迁移输出 + SQL 复算 + 测试运行），不是静态推断。

---

## 1. 修复问题清单

| # | 问题 | 原逻辑（错误） | 现逻辑 |
|---|---|---|---|
| P0-1 | 名称 provenance 被误降级 | `0015._names()` 把所有非 CORE 的 `source_declared/source_verified` 无条件改成 `legacy_unverified` | 只补 `NULL/''`，CORE 归 `demo_curated`，已有有效状态不再改动 |
| P0-2 | FX 历史残留 | `0015._fx()` 对样本不足的月份 `continue`，但此前写入的 `fx_rates` 行保留 | 先算合格集合，再删除"本管线所有但已不合格"的 `synthetic_derived/implied_trade_record_rate` 行，并把对应贸易行标 `excluded_from_derivation` |
| P0-3 | HS 粒度用"有记录"判断 | `provenance()` 只要 `trade_rows>0` 就报 `6-digit`，且只有两个比率 | 按实际长度 + `hs_code_status` 判五态；输出四组互相独立的比率 |
| P0-4 | `v_market_chapter.entities` 混入进口企业 | 视图 `GROUP BY` 含进口方向，`COUNT(DISTINCT entity_id)` 把进口企业也算成出口企业 | 视图 `WHERE` 限定出口 + 有效金额 + 非转口 |
| P1-1 | B/L 金额可超报关 | `core_demo._bl_rows()` 每个买家 `total*share*U(0.96,1.04)`，单买家时为 1.04× 报关额 | 权重先抖动再归一化（Σ=1），拆分金额合计恒等于当月该市场报关额；并对历史超额组做等比回缩 |
| P1-2 | 测试脚本不可移植 | `run_tests.ps1` 写死 `D:\harnessspaces\bank_demo_data`，且不检查子进程退出码 | 用 `$PSScriptRoot` 推导根目录、可配 `GTI_DB`、逐项检查 `$LASTEXITCODE`、失败即 `exit 1` |

## 2. 代码修改

| 文件 | 改动 |
|---|---|
| `gti/migrations/0016_data_integrity.py`（新增） | `_names()`、`_fx()`、`_market_chapter()`、`_bl_cap()` 四项，`up()` 汇总统计 |
| `gti/datasets/core_demo.py` | `_bl_rows()` 权重归一化，保证 ΣB/L ≤ 当月报关额，仍保留 ±4% 波动 |
| `gti/relations.py` | `provenance()` 新增 `hs_field_coverage_pct`、`hs_granularity_coverage_pct`、`hs_source_traceable_pct`、`hs_verified_pct_of_coded` |
| `scripts/run_tests.ps1` | 重写：根目录相对、13 个套件、退出码传播、汇总失败清单 |
| `tests/test_data_integrity_433.py`（新增） | 14 项，全部对真实库/临时库做 SQL 复算 |

## 3. 数据迁移结果

- 备份：`backups/demo-20261205-192606.db`
- `0016_data_integrity` 应用成功，`database is up to date (17 migrations)`
- 迁移幂等：`_fx()` 改为"先清空本管线所有的 `synthetic_derived/implied_trade_record_rate` 行再重建"，连续执行两次 `fx_rates` 均为 84 行、`implied_monthly` 均为 8,830 行（`test_rerun_is_idempotent` 实测）
- 迁移执行的统计：`rate_rows=84, deleted_stale=0, skipped_months=0`；`groups_scaled=0`（历史 8 组超额已在首次执行时回缩）

## 4. Provenance 分布

| 名称状态 | 数量 |
|---|---|
| `demo_curated` | 8（CORE01–CORE08） |
| `legacy_unverified` | 1,130 |
| 其他 | 0 |

> 说明：`0015` 已把历史非核心企业统一降级，**原值未留存、无法自动还原**，因此 `0016` 只能保证"不再继续降级"。这一点列为遗留问题（§9）。

## 5. FX 数据统计

| 指标 | 值 |
|---|---|
| `implied_trade_record_rate` 行数 | 84（CNY/EUR/JPY/MYR × 21 个月） |
| `sample_count` 区间 | 30 – 181（全部 ≥ 3） |
| 贸易行 `fx_rate_source='implied_monthly'` | 8,830 |
| `excluded_from_derivation` | 181（金额≤0 / 转口 / 空月等） |
| `unit_currency`（USD 计价） | 21,111 |
| 被删除的失效推导行 | 0（本次无残留；测试中人为插入 `2019-01` 后被正确删除） |

## 6. HS 来源与粒度

| 指标 | 值 |
|---|---|
| 6 位编码行 | 51,752（`synthetic_inferred`） |
| 空码行 | 4（`unknown`） |
| `source_verified` 行 | 0 |
| CORE01 `hs_field_coverage_pct` | 100.0 |
| CORE01 `hs_granularity_coverage_pct` | 100.0（长度 6 位） |
| CORE01 `hs_source_traceable_pct` | 100.0（来源可追溯=模拟） |
| CORE01 `hs_verified_pct_of_coded` | **0.0**（真实分类验证率） |
| `hs_granularity_key` | `simulated` |

> 四组比率刻意分开：字段填满 ≠ 粒度可信 ≠ 来源可追溯 ≠ 真实核验。

## 7. B/L 一致性

- 4.4 审计发现的 8 个"提单额 > 同市场同月报关额"分组，`_bl_cap()` 等比回缩后复算为 **0 个超额分组**。
- 生成器已改为归一化分配，后续重建不会再产生超额。
- 保留波动：同一市场多月、多买家的金额不相同（非固定值）。

## 8. 测试结果

`pwsh -NoProfile -File scripts/run_tests.ps1` 实际执行，输出末尾为 `suites run: 14 / all suites passed`：

| 套件 | 类型 | 实际结果 |
|---|---|---|
| `test_core_consistency.py` | 脚本 | 31 passed |
| `test_demo10.py` | 脚本 | 24 passed |
| `test_demo11.py` | 脚本 | 18 passed |
| `test_demo13.py` | 脚本 | 26 checks passed |
| `test_demo14.py` | 脚本 | 23 passed |
| `test_identity_vi.py` | 脚本 | 15 cases, 0 failed |
| `test_phase1_api.py` | 脚本 | 33 checks, 0 failed |
| `test_phase1_1.py` | 脚本 | 17 passed, 0 failed, **2 not tested**（需 `GTI_BASE` 起服务） |
| `test_unified_layer.py` | pytest | 20 passed |
| `test_provenance.py` | pytest | 20 passed |
| `test_provenance_431.py` | pytest | 22 passed |
| `test_provenance_432.py` | pytest | 18 passed |
| `test_data_integrity_433.py` | pytest | **14 passed（本次新增）** |
| `test_relations.py` | pytest | 12 passed |

合计 **293 项通过、0 项失败、2 项未执行**（`P1.1-17/18` 需要运行中的 HTTP 服务，脚本中显式标 NOT TESTED，不计入通过）。

本次新增 14 项覆盖：名称状态无空值、8 家 `demo_curated`、迁移不降级、汇率可复算、样本下限、贸易行只指向已发布汇率、excluded 无汇率、失效汇率被删除、重复执行幂等、四组 HS 比率、模拟 6 位不显示 verified、视图只计出口企业、B/L 不超报关、脚本可移植性与退出码。

同时对既有测试做了三处**口径对齐**（不是放宽断言）：
- `test_provenance_431/432` 的汇率方向统一为 `base_currency=<币种>, quote_currency='USD', rate=USD/单位`（与 `trade_records.fx_rate` 同义）；
- 转口汇率测试改为调用 `0016._fx`（原调用 0015，会把新口径行删掉）；
- `test_demo14.py` 改为按脚本方式执行（它没有 pytest 用例，之前 `pytest` 会以 exit 5 静默"没跑"——这正是 P1-2 要防的情况）。

## 9. 遗留问题（未处理，已记录）

1. **`0015` 造成的名称降级不可逆**：历史 `source_declared/source_verified` 原值未保存，1,130 家现为 `legacy_unverified`。若要恢复，需外部清单。
2. 4 行空 HS 码仍为 `unknown`（数据源本身无编码），属预期。
3. `v_market_chapter` 未按 `hs_code_status` 过滤，模拟分类仍参与该视图；本次未改（超出 4.3.3 范围）。
4. `run_tests.ps1` 需要本机有 `pytest`；未安装时该组会失败而非跳过（这是刻意选择，避免"没跑=通过"）。
5. 供应商覆盖率置信度、市场空白规则等属于 4.3.1/4.3.2 范围，本次未触碰。
