# GTI AI V2.0 — Phase 1 技术审计报告

**范围**：`bank-trade-profile-demo` 仓库（V1 企业画像 Demo + V2 country-aware 增量）
**日期**：2026-12-05
**结论**：V2 架构可以运行，但审计发现 **2 个 P0**（全新库无法初始化、名称相似度被当成身份核验）与 **5 个 P1**，均已修复；越南企业身份识别按四档输出，`verified_exact` 仅由已核验标识符产生。**没有重写架构，V1 未删除，原始 demo.db 未被破坏**（迁移前已备份）。

> Executive summary (EN): The V2 layer runs, but the audit found two P0 defects — a fresh database could not be initialised (baseline migration missing) and name similarity could be reported as an exact identity match. Both are fixed, together with five P1 defects (identifier-format collisions across countries, an over-strict USCC pattern, unvalidated country parameters, V1 endpoints polluted by V2 rows, disabled countries hidden from the config API). Migration is idempotent and verified on two paths; 33 API checks and 14 identity checks pass.

---

## 1. 当前目录结构

```
bank_demo_data/
├─ app.py                     V1 API + 静态页（10 个 /api/* 路由）
├─ analytics.py               V1 分析层：同组对比、候选原因（规则化）
├─ web/                       V1 前端：index.html / app.js / app.css / i18n.js（中·英·越）
├─ demo.db                    V1 演示库 + V2 增量（10.85 MB）
├─ build_demo_data.py         V1 合成数据生成
├─ build_evidence.py          V1 提单证据层生成
├─ tools/                     异构数据接入：sniff.py（结构嗅探）/ ingest.py（入标准层）
├─ scripts/
│   ├─ migrate.py             迁移执行器（--status / --dry-run / --target）
│   └─ build_docs.py          三语文档生成（数据字典）
├─ gti/
│   ├─ config.py              国家配置加载与校验
│   ├─ countries/             vn, cn, my, th, id, ph, sg（后 5 个为模板）
│   ├─ db.py                  连接、列探测、幂等 ADD COLUMN、迁移记录
│   ├─ geo.py                 名称归一化、相似度、四档匹配、标识符匹配
│   ├─ repo.py                读模型：meta/coverage/search/entity/fx
│   ├─ api.py                 /v1 路由（country-aware）
│   ├─ migrations/            0000_baseline → 0001_core → 0002_reference
│   └─ datasets/vn_demo.py    越南合成数据生成器
└─ docs/                      审计、测试报告、问题清单、三语数据字典
```

## 2. 新旧数据库模型差异

| 维度 | V1（原始 demo） | V2 增量 |
|---|---|---|
| 主体主键 | `entity_id`（E0004 形式） | 新增 `uid`（`cn-e0004` / `vn-0001`），对外仍用 `entity_id` |
| 国家 | 隐含中国 | `country_code`（CN/VN…），并进入 `trade_records` |
| 企业名称 | `entity_name` 单列 | `legal_name` / `native_name` / `english_name` / `short_name` / `trading_name` |
| 标识符 | `entities.uscc` | `entity_identifiers`（类型、国家、核验状态、来源、有效期），原 `uscc` 保留兼容 |
| 来源与授权 | 无 | `data_sources`（类型、覆盖期、权限范围、许可说明）+ `source_id` 贯穿主表 |
| 汇率 | 无 | `fx_rates`（base/quote/rate/as_of/source/is_synthetic） |
| 贸易记录 | amount、currency | 追加 `country_code`、`source_id`、`fx_rate`、`fx_as_of`、`hs_version`、`partner_entity_uid` |
| 参考数据 | 中文字典表 | 字典表追加 `label_vi`；`ports`/`industries` 追加 `country_code`；新增越南省/港/行业 |
| 视图 | 10 个中文口径视图 | 未改动（V1 依赖它们），V2 复用 |

数据库实测规模：`entities` 1100（CN 300 / VN 800）；`trade_records` 50,282（CN 30,122、2025-01~2026-09；VN 20,160、2023-01~2025-12）；`bl_records` 2,625；`entity_identifiers` USCC 300 / MST 800 / ERN 44（全部 verified）；`fx_rates` 2 组 × 36 期。

## 3. 数据库迁移执行方式

```powershell
# 查看状态（不写入）
python scripts/migrate.py --status

# 应用全部待执行迁移（自动备份到 backups/）
python scripts/migrate.py

# 指定目标版本 / 试运行 / 跳过备份
python scripts/migrate.py --target 0002_reference
python scripts/migrate.py --dry-run
python scripts/migrate.py --no-backup

# 指向别的库（隔离测试、全新初始化）
$env:GTI_DB = "D:\Dev\temp\gti_fresh\fresh.db"
python scripts/migrate.py
```

- 版本记录在 `schema_migrations`，重复执行是 no-op。
- 备份只在"库文件存在且非空"时发生；空库不再产生 0 字节备份。
- 迁移全部写成可重复执行（`CREATE TABLE/VIEW/INDEX IF NOT EXISTS`、`ADD COLUMN` 前查 `PRAGMA`、seed 用 `INSERT OR IGNORE`）。

## 4. API 实际状态（服务实测，非代码阅读）

| 端点 | 状态 | 备注 |
|---|---|---|
| `GET /v1/meta` | PASS 200 | 1100 主体、2023-01~2026-09、50,282 条 |
| `GET /v1/countries` | PASS 200 | 默认仅 enabled（CN/VN）；`?enabled_only=false` 返回 7 国 |
| `GET /v1/countries/VN` | PASS 200 | vi / VND / Asia/Ho_Chi_Minh |
| `GET /v1/countries/MY` | PASS 200 | enabled=false、MYR、data_status="no data connected" |
| `GET /v1/countries/XX` | PASS 404 | 未知国家 |
| `GET /v1/coverage` | PASS 200 | 2 个国家条目 |
| `GET /v1/coverage?country=VN` | PASS 200 | 800 主体 / 560 有贸易 |
| `GET /v1/coverage?country=ZZ` | PASS 404 | 未配置国家不得静默返回空列表 |
| `GET /v1/entities/search?q=<MST>` | PASS 200 | `verified_exact`，证据带标识符与来源 |
| `GET /v1/entities/search?q=<name>` | PASS 200 | `high_confidence` / `possible_match`，不合并主体 |
| `GET /v1/entities/search?q=` | PASS 422 | 空查询拒绝 |
| `GET /v1/entities/vn-0001` | PASS 200 | 含标识符、覆盖期（36 个月）、月度序列 |
| `GET /v1/entities/nope` | PASS 404 | — |
| `GET /v1/fx?base=USD&quote=VND` | PASS 200 | 36 期，`source="SBV (synthetic)"` |
| `GET /v1/fx?base=XXX` | PASS 404 | 无该汇率序列 |

V1 兼容（`/api/*`）：`meta` 只报 CN（300 / 30,122 / 2,625）、`resolve`/`entity`/`entities`/`peers`/`hypotheses`/`drilldown`/`shipments` 全部 PASS；V2 主体（如 `vn-0001`）在 V1 端点返回 404，避免两套数据混算。

## 5. 国家配置加载情况

- `gti/config.py` 启动即校验：ISO2、`default_language ∈ supported_languages`、`default_currency ∈ supported_currencies`、标识符条目必须含 `code`/`label_en`/`pattern`；失败直接抛 `CountryConfigError`。
- 7 国配置齐备：CN、VN 为 enabled；MY、TH、ID、PH、SG 为模板（`enabled=false`，`data_coverage` 明确写 `none`）。
- **配置存在 ≠ 有数据**：`/v1/countries` 每项带 `data_status`；只有 CN/VN 写 `synthetic demo data`，其余 `no data connected`；`/v1/coverage` 只列真实有主体的国家。
- 默认国家为 VN（`default_country()`），符合 Vietnam-first。

## 6. 越南企业身份识别情况

四档结果（`gti/geo.py::MATCH_TIERS`）：

| 档位 | 触发条件 | 是否可视为同一主体 |
|---|---|---|
| `verified_exact` | 标识符命中 `entity_identifiers` 且 `verification_status='verified'`，且标识符国家 = 主体国家 | 是 |
| `high_confidence` | 名称相似度 ≥ 0.97（去声调、去法人后缀、词集包含） | 否，候选 |
| `possible_match` | 相似度 0.62–0.97 | 否，候选 |
| `unverified` | 其余 | 否 |

- 名称只用于"找候选"，不写回、不合并、不落库；`verified_exact` 的唯一入口是标识符。
- MST 与 ERN：越南 2015 年起两者合一，默认同一字段存 MST；只有当数据源同时给出两个不同号码时才拆 ERN（演示数据里 44/800 家如此）。
- 跨国家：同一串数字可能同时满足多国格式（曾出现 10 位 MST 被印尼 NIB 规则先命中）。现在 `identifier_match()` 返回**全部**命中项，逐项到标识符表核验（类型 + 值 + 国家 + 状态），并已收紧 MY/TH/ID/PH/SG 的正则，消除裸数字误配。

## 7. 前端与后端兼容

- V1 前端未改动，仍读 `/api/*`；页面实测：搜索"长江精密"→ 选中 → 六卡 + 候选原因正常，名录 300 家。
- V1 端点已限定 `country_code='CN'`（含别名查询的 JOIN），V2 数据不会进入 V1 的计数与检索。
- V1 前端的中/英/越切换依赖 `web/i18n.js`，未受 V2 影响。

## 8. 已发现问题

| ID | 严重度 | 状态 | 问题 | 位置 |
|---|---|---|---|---|
| P0-1 | P0 | 已修复 | 全新空库执行迁移失败：`no such table: entities` | `gti/migrations/`（缺 baseline） |
| P0-2 | P0 | 已修复 | 名称相似度可达 `exact`，等于用名字确认身份 | `gti/geo.py::match_type` |
| P1-1 | P1 | 已修复 | 跨国标识符正则重叠，10 位 MST 被别国规则抢答 | `gti/countries/*.json`、`gti/repo.py` |
| P1-2 | P1 | 已修复 | CN USCC 规则写死 18 位，但 V1 合成数据是 16 位，导致 USCC 搜不到 | `gti/countries/cn.json` |
| P1-3 | P1 | 已修复 | `?country=` 未校验：未知/未启用国家返回空列表或 500 | `gti/api.py` |
| P1-4 | P1 | 已修复 | V1 接口被 V2 数据污染（`/api/meta` 报 1100 家） | `app.py` |
| P1-5 | P1 | 已修复 | `/v1/countries` 隐藏未启用国家，`/v1/countries/MY` 直接 404 | `gti/api.py` |
| P2-1 | P2 | 已修复 | 目标库不存在时会生成 0 字节备份 | `scripts/migrate.py` |
| P2-2 | P2 | 已修复 | 无自动化测试 | `tests/` |
| P2-3 | P2 | 未处理（设计如此） | V1 `/api/entities` 无国家参数 | `app.py` |
| P2-4 | P2 | 未处理 | 名称相似度阈值未用真实数据校准 | `gti/geo.py` |
| P2-5 | P2 | 未处理 | 无鉴权/租户隔离（Phase 1 范围外，仅预留 `org_id` 设计） | — |

## 9. 修复优先级与本次处理

- **P0 已全部修复并验证**：新增 `0000_baseline` 迁移；匹配档位改为"名称不可确认身份"。
- **P1 已修复**：正则收紧 + 多候选核验、USCC 16–18 位、国家参数 404、V1 数据隔离、国家配置可见但标注未启用。
- **P2 中**：备份保护与测试已补；V1 国家参数、阈值校准、鉴权按计划留给后续阶段。

## 10. 未做与边界

- 未接入任何真实越南数据；VN 800 家、36 个月全部为合成，页面与接口均标注 synthetic。
- 未做 AI Agent、未做自然语言入口（Phase 1 明确不开发）。
- 未改 V1 页面与 V1 分析逻辑（只加了国家过滤）。
- 未做多租户与鉴权。
