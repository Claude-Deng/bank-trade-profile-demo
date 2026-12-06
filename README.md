# GEI — Global Enterprise Intelligence · 全球企业情报

**Global Enterprise Intelligence Platform**
发现企业 · 理解关系 · 识别风险 · 发现商机
*Discover companies. Understand relationships. Identify risks. Reveal business opportunities.*

GEI（Global Enterprise Intelligence，全球企业情报）面向全球企业、银行、投资机构与商业服务机构，把企业身份、股权、人员、集团关系、法律事件、知识产权、经营许可与贸易活动整合为一张可追溯的企业情报网络。

> A Global Enterprise Intelligence Platform. 发现企业 · 理解关系 · 识别风险 · 发现商机。

贸易数据是 GEI 的重要能力，但不代表产品整体定位。GTI（Global Trade Intelligence）为历史产品名称，仅保留在历史文档与内部标识中。

**这是演示数据，不是真实企业数据。** 企业名称、统一社会信用代码、报关记录、诉讼与知识产权条目全部由脚本合成，与任何真实主体无关；对外材料必须保留"演示数据 / synthetic"标注。

## 产品能力与实现状态

| 模块 | 能力 | 当前状态 |
|---|---|---|
| Global Enterprise Overview | 全球企业总览、市场与产品结构、数据覆盖 | 已实现 |
| Company Intelligence | 企业档案：简介、发展历程、工商、股东、人员、集团、许可证 | 已实现 |
| Ownership & Management | 股权结构、实际控制、高管任职 | 已实现（数据为合成） |
| Corporate Relationship Network | 股权 / 高管 / 集团 / 贸易四类关系图谱与二层查询 | 已实现（一层+二层） |
| Legal & Compliance Intelligence | 司法案件、行政处罚、经营异常、事件时间线 | 已实现（数据为合成） |
| Intellectual Property Intelligence | 专利、商标、软件著作权、外观设计 | 已实现（数据为合成） |
| Business & Trade Intelligence | 报关、提单、买家、供应商、市场与产品分析 | 已实现 |
| AI Intelligence Advisor | 事实 / 发现 / 假设 / 风险 / 建议 / 数据缺口六层输出 | 部分实现（规则引擎 + 可选 LLM 叙述，尚无多轮对话） |

生成脚本：`build_demo_data.py`（Python 3，仅标准库）。库文件：`demo.db`（SQLite 3）。

---

## 当前状态与演示数据

- 版本：**GEI 6.1**（信息架构与品牌统一完成）。
- 数据：`demo.db` 为**合成演示库**，1,138 家企业、5 万余条贸易记录、3,292 条知识产权、10,225 条风险事件；所有企业、单号、案件均为脚本生成，与真实主体无关。
- 定位：贸易数据是 GEI 的重要能力之一，但产品整体是"企业情报平台"，不是贸易工具。
- 已知限制：AI 情报顾问为规则引擎 + 可选 LLM 叙述（无多轮对话）；监控中心为历史事件汇总（非实时）；数据覆盖页仍为四维 + 身份分档。


## 快速开始

```bash
cd bank_demo_data
pip install -r requirements.txt      # 仅运行服务
pip install -r requirements-dev.txt  # 跑测试 / CI（含 pytest 与 httpx2）
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

浏览器打开 `http://127.0.0.1:8000/`。Windows 上也可以直接双击 `启动演示.cmd`（没起服务会自动起，然后开浏览器）。

不需要联网、不需要外部模型：`demo.db` 已经是生成好的演示库，`web/` 是原生 HTML/CSS/JS，没有前端构建步骤。

重新生成演示数据：

```bash
python build_demo_data.py      # 生成 demo.db 与各 CSV
python build_evidence.py       # 追加提单证据层（ports/buyers/bl_records）与英文标签
```

> 生成脚本会覆盖 `demo.db`，重跑后需要重启 uvicorn。

---

# 历史版本（GTI，仅存档）

> 以下内容属于 GTI（Global Trade Intelligence）时期的历史文档，仅作版本记录保留，不代表当前 GEI 产品的定位与能力。

## GTI Demo 1.3 — relationship network

Named suppliers (import side), named buyers (bills of lading), country aggregates, edge-level evidence.
See `GTI_DEMO_1_3.md`; screenshots in `docs/shots/demo13/`.


## 给下一轮提示词作者的说明（Agent notes）

- **English / for the prompt author:** `AGENT_NOTES.md` — what is real vs simulated, known weaknesses ranked by demo risk, traps that already cost time, three ready-to-use next briefs, and open questions.
- 中文一句话：这份文件是给"写提示词的人"看的交接记录，不是产品文档；改需求前先读它，能省一轮返工。

---

# 附录：演示数据包与数据字典（GEI 仍适用）

## 一、包里有什么

| 文件 | 内容 | 规模 |
|---|---|---|
| `demo.db` | 可查询的演示库（7 表 + 7 视图） | 30226 条报关记录 |
| `trade_records.csv` | 报关明细（清洗后规则见数据字典） | 30226 行 |
| `entities.csv` | 主体主表 | 300 行 |
| `entity_aliases.csv` | 简称/曾用名/分支表述 | 3 行 |
| `hs_chapters.csv` | HS 章节字典 | 11 行 |
| `countries.csv` | 伙伴国字典 | 26 行 |
| `demo_cases.csv` | 八个演示主体的预期答案 | 8 行 |
| `数据字典.md` | 表/视图/指标口径 | — |
| `采购数据接入说明.md` | 换成真实/采购数据的要求 | — |
| `字段映射模板.xlsx` | 客户字段 → 标准字段的映射表 | — |

覆盖期间 **2025-01 ~ 2026-09（21 个月）**，金额合计 **66.2 亿美元**，出口为主（约 72%）。

## 二、快速开始

```bash
# 命令行
sqlite3 demo.db "SELECT * FROM v_entity_profile WHERE entity_id='E0004';"

# 或用 DB Browser for SQLite 直接打开 demo.db
```

Python：

```python
import sqlite3
con = sqlite3.connect("demo.db")
con.execute("SELECT entity_id, entity_name, yoy_ytd_pct FROM v_entity_profile LIMIT 5").fetchall()
```

## 三、五个指标卡（与演示话术一一对应）

| 卡片 | metric_id | 口径一句话 | 视图 |
|---|---|---|---|
| 规模 | `trade_monthly` | 近 12 个月申报金额（美元，申报月） | `v_entity_month` / `v_entity_profile` |
| 趋势 | `trade_ytd_yoy` | 2026 年 1–9 月 vs 2025 年 1–9 月，等长窗口 | `v_entity_profile` |
| 品类 | `hs_structure` | 按 HS 两位章节的金额与占比 | `v_hs_structure` |
| 伙伴国 | `partner_mix` | 按伙伴国的金额与占比 | `v_partner_mix` |
| 覆盖度 | `data_coverage` | 有数据月数 / 应有月数 | `v_coverage` |

规则：只统计 `amount_usd > 0` 且 `transit_flag = 0`（不含转口、不含退货与零值）。所有回答必须带"截至 2026-09"。

## 四、八个演示主体与预期答案

| 主体 | 演示用途 | 预期答案 |
|---|---|---|
| **E0004 长江精密制造** | 断崖式下滑 | 2026-08 单月 149,061 美元，环比 −47.9%；HS 87 整车 7 月还有 13.4 万，8 月归零 |
| **E0031 海纳电子科技** | 高增长 | 今年 1–9 月 579 万，去年 323 万，同比 **+79.4%** |
| **E0041 嘉禾进出口贸易** | 持续下滑 | 同比 **−25.0%**（1,917 万 vs 2,556 万） |
| **E0051 广源供应链** | 新主体 | 首条记录 2026-03，只有 7 个月数据，同比无值 |
| **E0061 立本机械** | 数据缺口 | 缺 **2025-07 ~ 2025-09**，覆盖度 18/21 |
| **E0071 海纳服饰** | 零记录 | 库里没有任何记录，答"无数据"而不是"0" |
| **E0011 / E0012 三和塑料** | 同名不同主体 | 同名、不同信用代码、不同省份，必须让用户选 |
| **E0021 迅驰机械** | 别名 | 用简称或曾用名都能命中同一主体 |

这八个在 `demo_cases.csv` 里，可直接作为演示脚本的分镜。

## 五、故意埋的"脏"

| 类型 | 数量 | 位置 |
|---|---|---|
| HS 编码缺失 | 8 条 | `trade_records.source='synthetic_dirty_missing_hs'` |
| 金额为 0 | 5 条 | `..._dirty_zero_amount` |
| 负数（退货） | 3 条 | `..._dirty_return` |
| 国别写法混乱（MALAYSIA / jp / "VN " 等） | 10 条 | `..._dirty_country_text`，靠 `country_aliases` 归一 |
| 完全重复记录 | 2 组 | `v_duplicate_candidates` |

演示时把这几条调出来，比讲十句"我们重视数据质量"管用。

## Phase 1.1 — data integrity and Vietnam front-end

* New identity tier **`synthetic_exact_match`**: an identifier that matches the digits but comes from
  a synthetic source is no longer reported as `verified_exact`.
* Every fact row carries `data_status` (`synthetic` / `imported_unverified` / `source_verified` /
  `identity_verified` / `license_restricted`); every source carries `trust_level`, `is_synthetic`
  and `license_scope`.
* Search gained `country`, `query_type`, `match_type`, `limit` and `offset`; each hit carries
  `explain_match` and its primary identifier.
* Profile gained `data_status`, `identity_status`, `products`, `partners` and `sources`.
* New Vietnam-first prototype at **`/v2/`** (Vietnamese by default, EN/中文 switch, `/v2/#/coverage`).

Migrations: `0003_trust`, `0004_identity_backfill`, `0005_reference_fill` (all additive, runner backs
up automatically).

```bash
python scripts/migrate.py
python -m uvicorn app:app --host 127.0.0.1 --port 8000
# http://127.0.0.1:8000/v2/
```

Docs: `docs/GTI_PHASE1_1_AUDIT.md`, `docs/GTI_PHASE1_1_IMPLEMENTATION.md`,
`docs/GTI_PHASE1_1_TEST_REPORT.md`, `docs/GTI_PHASE1_1_ISSUES.md`.

## 六、演示界面与分析层

```bash
python -m uvicorn app:app --host 127.0.0.1 --port 8000   # 打开 http://127.0.0.1:8000
```

- 前端在 `web/`：原生 JS，无框架无 CDN，断网可用；右上角中英切换。
- 界面语言：中文 / English / Tiếng Việt（右上角切换，`web/i18n.js` 三套键各 122 条）。
- 接口：`/api/entities?q=&industry=&province=&sort=&page=`、`/api/meta`、`/api/resolve?q=`、`/api/entity/{id}`、`/api/drilldown/{id}`、`/api/shipments/{id}`、`/api/bl/{no}`、`/api/peers/{id}`、`/api/hypotheses/{id}`。
- `analytics.py` 是分析层：同组对比 + 六条固定假设规则（主力品类中断、申报缺口、买家集中、无提单证据、转口剔除、规模分位；无数据单独处理）。
  规则只给"成立 / 排除 / 证据不足"，不给概率；所有数字来自 SQL，模型不参与计算。
- 同组口径：同省同行业，成员不足 4 家时退化到同行业；`品类集中度` 即 HHI×10000。
- 证据层由 `build_evidence.py` 生成：`ports`、`buyers`、`bl_records`，视图 `v_buyer_mix`、`v_lane_mix`、`v_bl_detail`。

## 七、重新生成

```bash
python build_demo_data.py
```

会覆盖同目录的 CSV 与 `demo.db`。规模、占比等参数在脚本顶部的 `MONTHS`、`INDUSTRY_HS`、`INDUSTRY_COUNTRY`、`SPECIAL` 里调。
## 八、客户文档（三语）

客户可见文档统一用 `scripts/build_docs.py` 生成，中文 / English / Tiếng Việt 三份，内容同源、结构一致：

```bash
python scripts/build_docs.py --list              # 已收录的文档
python scripts/build_docs.py --doc data_dictionary --lang all
```

输出到 `docs/dist/<doc>-<lang>.docx`，再用办公工具转 PDF。现有：`data_dictionary`（GTI 数据字典 v2，8 节）。新增文档只需在 `DOCS` 里加一个 key，三语内容写在同一处。

---

## Phase 1 验证状态（2026-12-05）

V2 架构已通过 Phase 1 技术验证：迁移双路径（全新库 / 现有库）通过且幂等，33 项接口用例与 14 项越南身份用例全部通过，V1 页面与口径未被破坏。

```powershell
python scripts/migrate.py --status      # 迁移状态（0000/0001/0002）
python scripts/migrate.py               # 应用待执行迁移（自动备份到 backups/）
python tests/test_phase1_api.py         # 33 项接口测试（需先启动服务）
python tests/test_identity_vi.py        # 14 项越南身份测试（直连 demo.db）
```

指向另一个库做隔离验证：

```powershell
$env:GTI_DB = "D:\temp\fresh.db"
python scripts/migrate.py
```

报告：`docs/GTI_PHASE1_AUDIT.md`（审计）、`docs/GTI_PHASE1_TEST_REPORT.md`（测试结果）、`docs/GTI_PHASE1_ISSUES.md`（问题清单）。

关键约定：`verified_exact` 只由已核验标识符（MST / USCC）产生；名称相似度最高只到 `high_confidence`，只用于候选，不合并主体。国家配置启用 ≠ 有数据，`/v1/coverage` 才代表真实覆盖。
