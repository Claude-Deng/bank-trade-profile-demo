# GTI W2 + W3 开发计划（企业情报深化）

> 状态：待确认。本文只是计划，确认后开工。
> 基线：`acdf382`。当前 W1 已完成（实体事件表 + 企业页三页签 + 概览 KPI 条）。
> 目标：把「工商/股权/人员/集团/资质/知产」从标签变成**可点开、可下钻、可追溯**的情报，而不是死数据。

---

## 一、产品原则（约束开发的四条硬规矩）

1. **每一项都能点开**：KPI、表格行、时间线、关系图中的节点，点击必须打开详情（抽屉或独立页），显示完整字段 + 来源 + 时间。
2. **每一层都能横向走**：企业 → 股东 → 股东控制的其他公司；企业 → 人员 → 该人员任职的其他公司；企业 → 集团 → 集团成员。跨实体跳转是核心，不是附件。
3. **每条数据带 provenance**：`source_id`、`provenance`（`demo_curated` / `synthetic_generated` / `synthetic_inferred`）、`as_of`。演示数据也要能说清"这是造的、怎么造的"。
4. **不做死标签**：页签计数只是入口，点进去必须有列表、筛选、分页、详情，且和贸易模块的交互规格一致。

---

## 二、数据模型（W2 + W3 合计 9 张新表 + 1 张关系表）

### W2：主体画像（工商与股权、人员与集团）

| 表 | 关键字段 | 说明 | 预估行数 |
|---|---|---|---|
| `entity_registration` | entity_id, reg_no, reg_authority, reg_date, entity_type, legal_form, capital_amount, capital_currency, paid_in_capital, business_scope, address, valid_from, valid_to, status, source_id, provenance, as_of | 工商登记主表，一企一行 | 1,138 |
| `entity_reg_changes` | change_id, entity_id, field, old_value, new_value, change_date, source_id, provenance | 变更沿革（与 W1 的 change 事件打通） | ~6,800 |
| `persons` | person_uid, name_zh, name_en, gender, birth_year, country_code, id_masked, bio, provenance | 自然人主体（演示数据，身份证号脱敏假号） | ~3,500 |
| `shareholders` | id, entity_id, holder_type(person/entity), holder_uid, holder_name, share_pct, capital_amount, since, until, source_id, provenance | 股东名册，支持法人/自然人、历史退出 | ~4,200 |
| `officers` | id, entity_id, person_uid, role(legal_rep/chair/supervisor/executive), since, until, source_id, provenance | 主要人员 | ~6,000 |
| `group_members` | group_id, group_name, parent_uid, member_uid, relation(parent/subsidiary/affiliate/branch), share_pct, since, source_id | 集团与关联企业 | ~1,600 |
| `licenses` | license_id, entity_id, license_type, license_no, authority, issued_at, expires_at, status, scope, source_id, provenance | 资质与许可（含进出口权、行业许可） | ~2,400 |

### W3：风险与知产（司法、行政、经营异常、知识产权）

| 表 | 关键字段 | 说明 | 预估行数 |
|---|---|---|---|
| `legal_cases` | case_id, entity_id, case_no, case_type(civil/criminal/admin), cause, court, filed_at, closed_at, amount, role(plaintiff/defendant), result, source_id | 司法案件主表（W1 的 judicial 事件指向它） | ~1,200 |
| `case_parties` | case_id, party_name, party_uid, role | 案件当事人，支持"共同被告"关系 | ~2,600 |
| `penalties` | penalty_id, entity_id, penalty_type(tax/customs/env/market/safety), doc_no, authority, decided_at, amount, basis, status, source_id | 行政处罚详情（W1 的 admin 事件指向它） | ~1,300 |
| `ip_assets` | ip_id, entity_id, ip_type(patent/trademark/copyright/software), title, reg_no, filed_at, granted_at, status, ipc_class, source_id | 知识产权 | ~3,800 |
| `entity_relations` | id, from_uid, to_uid, relation_type(shareholder/officer/group/case_party/supplier/buyer), weight, evidence_ref, provenance | 统一关系边表，供关系图谱与"关联方"查询 | ~12,000 |

> 口径：金额统一 USD + 原币；日期统一 `YYYY-MM-DD`；所有"人"有独立 `person_uid`，可跨企业复用；所有表带 `source_id/provenance/as_of`。

---

## 三、可点开的交互设计（与贸易模块同规格）

### 1. 企业页页签扩展（7 个）

概览 · 工商与股权 N · 人员与集团 N · 风险与事件 N · 资质与知产 N · 贸易与市场 N · 关系图谱

- 每个页签内都是「筛选条 + 表格 + 分页」，行可点。
- 页签计数来自接口，加载中显示 `—`，不写死。

### 2. 三类详情容器

| 容器 | 用途 | 交互 |
|---|---|---|
| 右侧抽屉（宽 520） | 单条记录详情：股东、人员、许可、案件、处罚、知产 | 点击行打开；`Esc`/遮罩关闭；底部"复制编号""查看来源" |
| 独立页面 `#/person/{person_uid}` | 自然人：基本信息 + 任职列表 + 关联企业 + 关联案件 | 从股东/人员/案件当事人跳入 |
| 独立页面 `#/group/{group_id}` | 集团：集团树 + 成员列表 + 合计规模 | 从企业页"所属集团"进入 |

### 3. 下钻链路（必须全部打通）

- 概览 KPI「股东 12」→ 工商与股权页签，已筛选"自然人股东"
- 股东行 → 抽屉（持股比例、认缴额、起止）→「该股东控制的其他公司」→ 企业列表（可再点进）
- 人员行 → 人员页 → 任职的 3 家公司 → 任一家企业页
- 资质行 → 抽屉（证书号、发证机关、有效期、范围）→「同发证机关的其它企业」
- 案件行 → 抽屉（案号、法院、案由、金额、结果、当事人）→ 当事人 → 人员/企业
- 集团卡 → 集团页 → 成员企业 → 企业页
- 关系图谱：新增「工商关系」模式（股东/任职/集团/共同当事人），与「贸易关系」模式切换

### 4. 列表能力（每个页签统一）

关键字筛选、类型筛选、时间范围、金额区间（案件/处罚）、排序、分页 20 条/页、空态文案、加载骨架、导出当前页 CSV。

---

## 四、接口设计（新增 12 个，全部只读）

```
GET /v1/entities/{uid}/registration           工商登记 + 变更沿革
GET /v1/entities/{uid}/shareholders?type=&page=   股东（分页）
GET /v1/entities/{uid}/officers?role=&page=       主要人员
GET /v1/entities/{uid}/group                      所属集团 + 成员
GET /v1/entities/{uid}/licenses?type=&status=     资质
GET /v1/entities/{uid}/legal-cases?role=&page=    司法案件
GET /v1/entities/{uid}/penalties?type=&page=      行政处罚
GET /v1/entities/{uid}/ip?type=&page=             知识产权
GET /v1/persons/{person_uid}                      人员详情 + 任职 + 关联
GET /v1/groups/{group_id}                         集团详情 + 成员
GET /v1/search?q=&type=entity|person|group        统一搜索（顶栏搜索扩展）
GET /v1/entities/{uid}/related?relation=          关联方（供图谱与列表）
```

约定：所有列表返回 `{items, total, page, size, counts}`；所有详情带 `sources: [{name, type, as_of}]`；未知 uid 404；分页上限 100。

---

## 五、数据生成方案（演示规模，保持与现有 1,138 家一致）

1. **人员**：3,500 人，姓名按国别语料生成（越南/中国/马来/泰国），同一人可任职 1–4 家企业；法人代表与董事长默认同一人。
2. **股权**：每家企业 2–6 名股东，自然人 60% / 法人 40%；法人股东优先指向库内其他企业，形成 3–4 层集团；单一大股东 35–70%，其余分散。
3. **集团**：约 120 个集团，最大 40 家成员，最小 3 家；集团内贸易额合计口径可直接对账。
4. **资质**：进出口权、行业许可、ISO、海关 AEO 等 8 类，有效期 1–5 年，5% 已过期（用于风险提示）。
5. **司法**：1,200 件，民事 70% / 行政 20% / 刑事 10%；金额分布长尾；30% 有共同被告。
6. **处罚**：1,300 条，与 W1 的 admin 事件一一对应（事件表存摘要，处罚表存详情，用 `ref_id` 关联）。
7. **知产**：3,800 件，专利 45% / 商标 35% / 软著 20%；专利与行业匹配（电子企业多通信类 IPC）。
8. **一致性校验脚本**：股东比例合计 = 100%（允许 0.01 误差）；集团成员数 = 集团表计数；处罚金额合计 = 事件表金额合计；案件数与司法事件数一致。

---

## 六、实施顺序与交付物

| 阶段 | 内容 | 交付 | 预估 |
|---|---|---|---|
| P0 | 计划确认 + 表结构评审 | 本文档定稿 | 0.5 天 |
| P1 | 迁移 0022（W2 七表）+ 生成器 + 一致性校验 | 数据 + `docs/GTI_W2_DATA.md` | 1.5 天 |
| P2 | W2 接口 5 个 + 前端两页签（工商与股权、人员与集团）+ 抽屉 + 人员页 + 集团页 | 可点开可下钻 | 2 天 |
| P3 | 迁移 0023（W3 五表）+ 生成器 + 与 W1 事件打通 | 数据 + `docs/GTI_W3_DATA.md` | 1.5 天 |
| P4 | W3 接口 4 个 + 前端两页签（风险与事件升级、资质与知产）+ 案件/处罚/知产抽屉 | 可点开可下钻 | 2 天 |
| P5 | 关系图谱"工商关系"模式 + 统一搜索（企业/人员/集团） | 图谱 + 搜索 | 1.5 天 |
| P6 | 回归：18 套件 + 新增 W2/W3 测试 40 项 + 三语 + 截图 + 文档 | 测试报告 + 演示脚本 | 1 天 |

合计约 10 个工作日（我按连续执行估算，实际以你确认的范围为准）。

---

## 七、测试计划（新增 40 项）

- 数据一致性 10 项：股权合计、集团成员、处罚金额对账、案件与事件一致、人员任职唯一性、许可证有效期规则。
- 接口 12 项：分页、筛选、404、空态、计数与列表一致、详情来源字段。
- 前端 10 项：页签计数、行点击开抽屉、抽屉字段完整、人员页跳转、集团页跳转、图谱模式切换、空态、三语键齐全、无控制台错误、无旧接口回退。
- 回归 8 项：现有 18 套件全部通过 + 新增 4 类断言。

---

## 八、风险与取舍

1. **数据量 vs 演示流畅**：人员/股东/知产总量约 2 万行，SQLite 无压力；列表全部走分页，禁止前端全量渲染。
2. **虚假精确感**：身份证号、银行账号一律不生成；人员出生年仅到年；许可证号用规则化假号并标 `synthetic`。
3. **图谱过密**：工商关系边上限 60 条/企业，超出按权重截断并提示"已折叠 N 条"。
4. **不做的事**：不做真实抓取、不做用户上传、不做编辑、不做权限、不做导出全量（仅当前页 CSV）。

---

## 九、需要你确认的 4 个点

1. **人员规模**：3,500 人是否够"显得多"？可加到 6,000（成本是多 0.5 天生成与校验）。
2. **集团**：120 个集团、最大 40 家成员，是否符合演示预期？
3. **知产**：是否必须（专利/商标/软著），还是先只做"资质与许可"？
4. **详情容器**：统一用右侧抽屉（快），还是重要对象（人员/集团/案件）用独立页（更像情报产品）？我建议混合：列表用抽屉，人员/集团/案件用独立页。

确认后我按 P1 → P6 连续执行，每个阶段单独提交并推送。
