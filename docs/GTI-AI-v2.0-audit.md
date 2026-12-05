# GTI AI V2.0 · Vietnam-first 技术审计报告

审计对象：`https://github.com/Claude-Deng/bank-trade-profile-demo`（本地 `D:\harnessspaces\bank_demo_data`）
审计时间：2026-12-05
审计范围：现有代码、数据库、API、前端、数据与多语言实现，对照《GTI AI V2.0》需求书。
审计结论有效期：在进入 Phase 1 前不做任何代码修改。

---

## 一、结论摘要

**一句话**：现有项目是一个**可运行的「单国（中国出口视角）+ 银行查询台」演示**，代码质量可用于继续演进，但它的**数据模型、企业身份、国家配置、语言默认值**都与 "Vietnam-first" 相反；不能直接改皮上线，也不能推倒重写。

三条判断：

1. **保留骨架**：FastAPI + SQLite + 原生前端 + 视图层分析（约 2,900 行）结构清晰、无框架债，适合作为 V2 的 `analytics` 与 UI 基础。
2. **必须换芯**：实体主键、企业标识、国家字段、币种口径、默认语言、演示数据，这 6 项是"中国出口工具"的基因，必须替换，不能靠配置绕开。
3. **最大风险不是技术**：是**先有数据还是先有产品**。当前 0 家越南企业、0 条越南贸易记录、无 VND；越南场景的任何演示都必须先解决数据，否则做出来的是"假越南"。

评级：

| 维度 | 现状 | 目标 | 差距 |
|---|---|---|---|
| 代码规模 | ~2,900 行、10 个 API | 平台级 | 中（可增量） |
| 数据模型 | 单国、单币种换算 | 多国多币种 | **大（需迁移）** |
| 企业身份 | USCC 单标识 | 多标识 + 可信度 | **大** |
| 多语言 | 3 语、122 键、默认中文 | 越南语默认、资源化 | 中 |
| 分析能力 | 6 卡 + 同组 + 假设 | 6 大情报中心 | 大 |
| AI 层 | 无 | 6 个分析师 + 报告 | 大（新增） |
| 商业化 | 无（无登录/租户） | 多租户 + 权限 | 大（新增，可延后） |

---

## 二、现状盘点（事实）

### 2.1 代码

| 文件 | 行数 | 作用 |
|---|---|---|
| `app.py` | 349 | FastAPI：10 个路由 + 静态托管 |
| `analytics.py` | 337 | 同组分位 + 7 条候选原因规则（确定性） |
| `web/index.html` | 208 | 单页：侧栏 + 六卡 + 四 tab + 抽屉 + 名录弹层 |
| `web/app.js` | 565 | 渲染、图表 SVG、i18n 应用、交互 |
| `web/i18n.js` | 373 | zh/en/vi 各 122 键 |
| `build_demo_data.py` | 463 | 合成数据生成 |
| `build_evidence.py` | 189 | 提单证据层 |
| `tools/*.py` | 3 个 | 异构 Excel 嗅探 / 字段映射 / 入库 |
| 测试 | **0** | 无 |
| 迁移 | **0** | 无 |

### 2.2 API（10 个）

`GET /`、`/api/meta`、`/api/entities`、`/api/resolve`、`/api/entity/{id}`、`/api/drilldown/{id}`、`/api/shipments/{id}`、`/api/bl/{no}`、`/api/peers/{id}`、`/api/hypotheses/{id}`

- 全部只读、无鉴权、无版本前缀（无 `/v1`）、无分页游标（`/api/entities` 为 page/size）。
- 返回体是"页面友好"结构，不是通用 API（例如 `profile` 里既有 `total_12m` 也有 `yoy_pct` 的文案语义）。

### 2.3 数据库（SQLite，8 表 + 10 视图）

关键表字段：

- `entities(entity_id, entity_name, uscc, province, city, industry, established_year, scale_factor, credit_rating_hint, status, note)`
- `trade_records(record_id, entity_id, month, direction, hs_code, hs_chapter, partner_country, currency, amount_original, amount_usd, quantity, unit, transit_flag, source)`
- `bl_records(bl_no, entity_id, importer_id, exporter_name, hs_code, product_desc, quantity, weight_kg, amount_usd, origin_country, dest_country, port_loading, port_discharge, declaration_date, data_type, source_platform)`
- `buyers`、`ports`、`countries`、`hs_chapters`、`industries`、`metric_catalog`、`entity_aliases`、`country_aliases`

数据量：300 家、30,122 条报关、2,625 条提单、21 个月（2025-01 ~ 2026-09）、合计约 66 亿美元。

事实性缺陷：

1. **无 `country_code`**：`entities` 没有国家字段，`province/city` 是中国省市；`uscc` 是中国特色统一社会信用代码，硬编码在模型里。
2. **主键是 `E0004` 这类顺序 ID**，不是 UUID，也没有"外部 ID / 内部 ID"分离。
3. **多币种只做了一半**：`trade_records` 有 `currency`（CNY/EUR/JPY/MYR/USD）与 `amount_usd`，但**没有汇率来源、汇率日期、汇率口径**；`bl_records` 直接只有 `amount_usd`。
4. **HS 无版本**：`hs_chapters` 只有 11 行 zh/en 标签，无 HS 2012/2017/2022 版本字段。
5. **无数据源登记表**：`source` 是一列文本（`synthetic`），没有 `source_id / 授权 / 更新时间 / 覆盖期` 的独立表。
6. **无越南实体**：0 家；无 VND 记录；`ports` 只有中国港口，无越南/东南亚港口。

### 2.4 企业搜索（关键缺口）

`/api/resolve` 的实现是（`app.py:86-125`）：

```python
q = q.strip().lower()
... q in r["name"].lower() or q in (r["id"] or "").lower()
... WHERE entity_name LIKE ? OR uscc LIKE ?
... SELECT entity_id FROM entity_aliases WHERE alias LIKE ?
```

即：**纯子串匹配，小写归一，仅覆盖中文名 + USCC + 别名**。

不具备：越南语声调折叠、英文名、简称/商号独立字段、模糊评分、多候选置信度、国家限定、税号类型区分。

### 2.5 前端与多语言

- 默认语言硬编码为**中文**（`i18n.js` 顺序 + `index.html` 的 `<html lang>`），越南语只是第三个选项。
- 122 个键 × 3 语言，覆盖率尚可；但 `index.html` 仍有 **50 行中文字面量**作 fallback（`data-i18n` 模式，可接受，但不利于"越南语为默认"）。
- `app.js` 内有 **45 行 CJK**，主要是中国省市/行业的翻译字典（`PROV_EN/PROV_VI/CITY_EN/INDUSTRY_VI`）。这类"数据字典"放在前端，新增国家就必须改前端——与"国家感知架构"冲突。
- 日期/数字/货币格式：**硬编码** `toLocaleString("en-US")`、`$3.68M`、`YYYY-MM` 月份；无 `Intl` 按国家/语言格式化。

---

## 三、逐条回答 A–K

### A. 现有代码是否支持越南企业身份查询？

**不支持。** 只支持中国统一社会信用代码（`uscc`）+ 中文名。越南 MST、企业登记号、越南语法定名、英文名、商号均无字段、无查询入口、无匹配逻辑。

### B. 是否支持 MST 搜索？

**不支持。** `uscc` 字段是固定 18 位中国编码；`/api/resolve` 对它做子串匹配，没有"税号类型"概念（MST vs ERN 的区分在需求书里明确要求"依据数据源实际字段保存，不得默认两者都必然存在"）。

### C. 能否识别越南语带声调 / 不带声调的企业名称？

**不能。** 现状是 `lower()` 后子串匹配，`Công ty TNHH ABC` 与 `Cong ty TNHH ABC` 视为不同字符串；`ABC Company Limited` / `ABC Co., Ltd.` 也匹配不到。缺少 Unicode NFD 去声调 + 标点/空白归一 + 别名词典 + 证据式合并（税号/地址）三层机制。

### D. 现有数据库是否适合扩展东南亚？

**不适合直接扩展，但可迁移。** 问题在模型层不是引擎层：缺 `country_code`、缺多标识表、缺数据源表、缺 HS 版本、缺汇率表、主键非 UUID。SQLite 本身在单机演示量级（<1000 万行）够用，且现有 10 个视图是干净的语义层，值得保留。

结论：**加表 + 迁移 + 保留视图**，不要重建库。

### E. 前端是否真正支持多语言？

**一半。** 文案层是真 i18n（122 键 × 3 语，覆盖导航/卡片/tab/表格/空状态/页脚）；但**默认语言、格式化、数据字典**三处没做成"国家/语言驱动"：日期用 `2025-01` 硬格式、金额写死 `$`、省市翻译写死在中国省市上、`<title>` 写死中文。

### F. 现有企业画像是否适合越南企业？

**结构可复用，内容不适合。** 六卡（规模/趋势/品类/伙伴/覆盖度/证据）对任何国家的"贸易画像"都成立，是好的信息架构；但：

- 缺"企业身份"块（法定名/本地名/英文名/税号/地址/状态/来源/更新时间/匹配可信度）；
- 缺"竞争对手"、"买家/供应商"作为独立中心（现在买家只在 tab 里）；
- 缺币种切换与 VND 展示；
- `credit_rating_hint` 这类字段是银行视角残留，企业客户场景要隐藏或改名。

### G. 当前数据能否支撑"越南企业出海"场景？

**完全不能。** 0 家越南企业、0 条越南贸易记录、无 VND、无越南港口、无越南买家。现有 300 家全部是中国企业、中国省市、人民币/美元口径为主。

这是 Phase 1 的**头号前置条件**：需要一份越南演示数据集（哪怕是合成），否则"越南企业出海报告"只能演示界面，讲不出内容。

### H. 哪些可以直接保留？

1. FastAPI 应用骨架与静态托管方式。
2. 10 个视图构成的语义层（`v_entity_month`、`v_entity_profile`、`v_hs_structure`、`v_partner_mix`、`v_coverage`、`v_anomaly` 等）。
3. `analytics.py` 的"确定性计算 + 同组分位"思路（这是防幻觉的地基）。
4. 六卡 + 证据抽屉 + 候选原因卡的交互范式（客户已认可）。
5. 三语 i18n 的键结构与 `data-i18n` 机制。
6. `tools/` 的异构 Excel 嗅探/映射/入库三件套（V2 的 CSV/Excel Provider 可直接复用）。
7. 演示手册/数据字典/采购接入说明的写作框架。

### I. 哪些必须修改？

1. **实体模型**：`entity_id` 改 UUID（对外保留 slug/短码），新增 `country_code`，`uscc` 降级为 `entity_identifiers` 的一种。
2. **多标识**：新增 `entity_identifiers`（类型/值/签发机构/有效期/核验状态/来源），越南先落 MST + ERN。
3. **多语言默认值**：默认 `vi`，语言资源改 JSON 文件按需加载；`<title>`、日期、数字、货币走 `Intl`。
4. **货币**：新增 `fx_rates(base, quote, rate, as_of, source)`；所有"跨币种汇总"必须显式经过换算并记录口径，禁止直接相加。
5. **数据源**：新增 `data_sources` 表（id/name/country/type/coverage/last_updated/permission_scope/reliability），`source` 列改为外键。
6. **搜索**：`/api/resolve` 重写为"归一化 + 多字段 + 评分 + 候选置信度"（见下）。
7. **前端国家感知**：省市/行业/港口字典从 `app.js` 移到后端 `reference` 接口，按 `country_code` 返回。
8. **API 版本化**：新增 `/v1/*`，旧路由保留一个版本周期。

### J. 哪些需要新增？

| 模块 | 说明 | 优先级 |
|---|---|---|
| Country Configuration | `countries/{iso}.json` + 加载器 + 校验 | P1 |
| Entity Resolution | 归一化（NFD 去声调/标点/大小写）+ 多标识 + 评分 + 置信度分级 | P1 |
| Company Search API | 名称/税号/国家/范围/分页 + 覆盖提示 | P1 |
| Global Company Profile | 12 个板块（身份/贸易/商品/市场/买家/供应商/竞争/关系/AI/来源/质量） | P2 |
| Buyer / Competitor / Opportunity | 三个情报中心（证据优先，无证据标"未验证"） | P3 |
| AI Tool Layer | 6 类分析器 + 报告生成 + 五级输出标注（事实/分析/假设/建议/缺口） | P4 |
| Data Coverage | 覆盖页 + 每个国家的"有/无/部分" | P2 |
| 多租户/权限/审计 | 组织/租户/角色/审计日志 | P6 |
| 测试体系 | 搜索/i18n/数据真实性/AI 四组用例（需求书 13 章） | 贯穿 |

### K. 如何以最低风险完成升级？

**六条原则**（按重要性排序）：

1. **先加后改，不删旧路**：新增 `/v1` 与新表，旧路由/旧表保留，前端按开关切换；任何一步都能回滚（Git tag + 迁移脚本 up/down）。
2. **数据先于界面**：Phase 1 先出"越南演示数据集 + 迁移后的实体模型"，再动 UI；否则界面改完没数据可演。
3. **国家感知落在配置，不落在 if/else**：`country_code` 贯穿请求上下文；国家差异只允许出现在 `config/countries/*.json` 与 Provider 适配器里。
4. **身份可解释**：企业匹配一律输出 `match_type`（exact/high/possible/unverified）+ 依据字段，UI 必须展示；宁可让用户确认，不自动合并。
5. **金额只认口径**：库里存原始币种 + 原始金额 + 换算金额（含 fx 依据），分析层只读视图，禁止在 SQL 里 `sum(amount_usd)` 混币种。
6. **AI 只做表达**：AI 不产生数字；所有数字来自工具返回；报告每条结论挂 `kind`（fact/analysis/hypothesis/recommendation/gap）。

**建议的落地顺序**（大约 6 个可交付切片，每个切片都能独立演示）：

| 切片 | 内容 | 产出 |
|---|---|---|
| S1 | 模型迁移（UUID、country_code、identifiers、data_sources、fx_rates）+ 迁移脚本 | 库可迁移、旧 API 不变 |
| S2 | Country Config + i18n 资源化（默认 vi）+ Intl 格式化 | 越南语默认、多国可配 |
| S3 | Entity Resolution + Company Search（含声调/别名/置信度） | 能查越南企业、能解释匹配 |
| S4 | Global Company Profile（12 板块，先接现有视图） | 越南企业画像可演 |
| S5 | 越南合成数据集（VN 企业/贸易/买家/港口/VND） | 越南场景有内容 |
| S6 | AI Tool Layer + 出海报告（五级标注） | 端到端演示 |

---

## 四、主要风险

| 风险 | 表现 | 缓解 |
|---|---|---|
| **R1 数据空转** | 越南无数据，做出来的界面"看着对、点开空" | S5 提前到 S3 之前；先用合成数据跑通，再接真实源 |
| **R2 重写冲动** | 需求书覆盖 15 个部分，容易推翻重做 | 坚持"加表不删表、加路由不删路由"，用开关控制 |
| **R3 币种污染** | 现有 `amount_usd` 直接求和，接 VND 后必然出错 | 先建 `fx_rates` 与 `amount_base` 视图，禁止裸求和 |
| **R4 身份误合并** | 越南语近似名（ABC / Công ty ABC）被当同一家 | 只做候选+置信度，合并需人确认或税号一致 |
| **R5 语言伪国际化** | 切到越南语但日期/数字/货币仍是中文格式 | 用 `Intl.DateTimeFormat/NumberFormat` 统一出格式 |
| **R6 公开仓库泄露** | 仓库已公开，未来接真实数据/客户资料 | 真实数据永不进 Git；`data/` 与 `secrets.env` 进 `.gitignore` |

---

## 五、需要你确认的 8 件事（决定 Phase 1 的形态）

1. **越南数据源**：Phase 1 用合成数据，还是已有 TradeInt/TradeData 的越南样本？有样本的话，字段清单和授权范围决定模型细节。
2. **MST 与 ERN**：你手上的数据源里，两者是否同时存在、是否同号？（需求书要求"依据实际字段保存"，这直接影响 `entity_identifiers` 的主数据）
3. **企业主键**：确认采用 UUID 内部主键 + 外部短码（如 `VN-000123`），旧 `E0004` 作为兼容别名保留，可以吗？
4. **演示客户**：第一个演示对象是越南企业（出海场景）还是越南银行（风控场景）？两者首页与叙事不同，只能先做一个。
5. **币种策略**：默认展示 VND，还是"原币 + 折算 USD"双列？折算汇率用哪家（越南 SBV / 央行中间价 / 供应商汇率）？
6. **部署形态**：继续单机 uvicorn 演示，还是 Phase 5 前就要能部署到 VPS/容器（决定是否引入 Postgres 与反向代理）？
7. **多租户**：Phase 1 是否需要登录与客户隔离？还是先单租户演示、Phase 6 再补？
8. **越南语内容质量**：越南语界面文案与报告，是否需要母语审校？我可以先出"待审校清单"。

---

## 六、下一步

按你的要求，**现在停在审计**，不改代码。

你确认上述 8 项后，我按 S1→S6 推进，每个切片交付：迁移脚本 + 接口 + 前端 + 测试 + 更新后的 README/API 文档，并保持 `git` 可回滚。

如果只想先看效果，建议顺序：**S1（模型）→ S5（越南数据）→ S3（搜索）→ S4（画像）**，这样最快得到一个"能查越南企业、能看画像"的可演示版本。
