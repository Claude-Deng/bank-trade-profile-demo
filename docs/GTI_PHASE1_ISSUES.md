# GTI AI V2.0 — Phase 1 问题清单

**日期**：2026-12-05
**状态说明**：FIXED 已修复并通过测试；OPEN 本阶段不处理（附处理建议）；WONTFIX 明确不做（设计如此）。

| ID | 严重度 | 状态 | 问题 | 根因 | 处理 |
|---|---|---|---|---|---|
| P0-1 | P0 | FIXED | 全新空库无法初始化，迁移在 `0001_core` 报 `sqlite3.OperationalError: no such table: entities` | 仓库只有 `0001_core`（增量迁移），假设 `entities` 已存在；缺少从零建库的 baseline | 新增 `gti/migrations/0000_baseline.py`：v1 全部表/视图/索引（`IF NOT EXISTS`）。全新库验证 0000→0001→0002 成功，结构与本机库一致 |
| P0-2 | P0 | FIXED | 名称相似度 ≥0.97 直接返回 `exact`，等同"用名字确认身份"，违反"名称相似度不得作为身份核验结论" | `geo.match_type()` 只有名称分数一个输入 | 改为四档 `verified_exact / high_confidence / possible_match / unverified`；名称最高 `high_confidence`，`verified_exact` 必须 `identifier_hit` 且标识符已核验、国家一致 |
| P1-1 | P1 | FIXED | 10 位越南 MST 被别国标识符规则抢先匹配（印尼 NIB、马来 SSM、菲律宾 SEC 使用了过宽正则），MST 搜索返回 0 | 多国正则重叠，`identifier_match` 只取第一个命中 | ① 收紧 MY/TH/ID/PH/SG 正则；② `identifier_match()` 返回全部候选，逐项按"类型+值+国家+verified"核验；③ `_score_entity` 只接受与主体同国的候选 |
| P1-2 | P1 | FIXED | CN USCC 搜索不到：规则要求 18 位，V1 合成数据是 16 位 | 规则按真实 USCC 长度写死，未兼容历史合成数据 | `cn.json` 改为 `^[0-9A-HJ-NPQRTUWXY]{16,18}$`，并在配置里注明"真实 USCC 为 18 位" |
| P1-3 | P1 | FIXED | `?country=` 参数未校验：未知国家返回空列表、未启用国家行为不一致；`/v1/countries/{code}` 对未启用国家 500/404 混用 | 路由直接透传参数给读模型 | 新增 `_require_country()` → 404；`coverage`/`search` 校验；`countries/{code}` 允许未启用但返回 `enabled:false` 与 `data_status` |
| P1-4 | P1 | FIXED | V1 接口被 V2 数据污染：`/api/meta` 报 1100 家、50,282 条；V1 搜索能命中 V2 主体 | V2 数据写入同一 `demo.db`，V1 查询没有国家过滤 | `app.py` 增 `V1_COUNTRY="CN"`：`meta` 计数、名录、`resolve`（含别名 JOIN）全部限 CN；`peers`/`hypotheses` 对非 CN 实体 404 |
| P1-5 | P1 | FIXED | `/v1/countries` 只返回启用国，`/v1/countries/MY` 直接 404，无法展示"已配置未接入"的国家 | 复用 `enabled_countries()` 且 `get_country()` 默认要求 enabled | 列表含全部国家并带 `enabled`/`data_status`；详情允许未启用国家（200），查询类接口仍 404 |
| P2-1 | P2 | FIXED | 目标库不存在时迁移先生成空文件再备份，产生 12,288 字节空备份 | `connect()` 先建库，备份判断只看 `exists()` | 备份前检查 `exists && size>0`；已清理历史空备份 |
| P2-2 | P2 | FIXED | 无自动化测试，改动无回归保护 | 之前只有手工验证 | 新增 `tests/test_phase1_api.py`（33 项）与 `tests/test_identity_vi.py`（14 项），均可重跑 |
| P2-3 | P2 | WONTFIX | V1 `/api/entities` 没有国家参数 | V1 定位就是"中国出口视角"的演示 | 保持只服务 CN；V2 能力走 `/v1` |
| P2-4 | P2 | OPEN | 名称相似度阈值（0.62/0.97）未用真实语料校准 | Phase 1 无标注数据 | 建议接入真实数据后，用 200 家已知主体标注集测 precision/recall，再调阈值与词集 |
| P2-5 | P2 | OPEN | 无鉴权、无租户隔离，`org_id` 只有设计 | Phase 1 范围外 | 下一阶段加 OIDC 登录 + 行级隔离（`org_id` 已预留） |
| P2-6 | P2 | OPEN | 越南语 ERN 仅 44/800 家，MST/ERN 分列场景覆盖有限 | 合成数据只在小样本上模拟两号并存 | 接入真实工商数据源后按 MSC 实际字段重评 |
| P2-7 | P2 | OPEN | 汇率只有 USD/VND 与 EUR/VND 两条合成序列 | 演示需要 | 接入 SBV 真实序列时保持同表结构（`fx_rates`），补 `source` 与 `is_synthetic=0` |

## 修复涉及的文件

| 文件 | 变更 |
|---|---|
| `gti/migrations/0000_baseline.py` | 新增：v1 baseline（表/视图/索引） |
| `gti/geo.py` | 四档匹配；`identifier_match()` 返回全部候选并按模式长度排序 |
| `gti/repo.py` | `_score_entity` 标识符核验（同国 + verified）；`_patterns` 带国家；`search` 多候选预查与去重 |
| `gti/api.py` | `_require_country`；countries 列表/详情语义；search note |
| `gti/countries/{cn,my,th,id,ph,sg}.json` | 标识符正则收紧；CN 16–18 位并注明 |
| `app.py` | `V1_COUNTRY`、`v1_scope`、meta/名录/resolve 国家限定、`GTI_DB` 支持 |
| `scripts/migrate.py` | 空库不备份 |
| `tests/test_phase1_api.py`、`tests/test_identity_vi.py` | 新增 |
| `docs/GTI_PHASE1_*.md` | 新增（本报告三件套） |

## 建议的下一阶段（不进 Phase 2 代码）

1. 用真实越南工商/海关样本替换 10–20 家主体，验证 MST/ERN 合并规则与名称阈值。
2. 给 `/v1/entities/search` 增加 `limit` 分页与"为什么是它"的证据字段展示（当前已有 `evidence`，前端未消费）。
3. 补 CI：`tests/` 两个脚本 + `migrate.py --status` 作为流水线门禁。
4. 数据源接入前先落 `data_sources` 的许可字段，避免"能拿到就用"。
