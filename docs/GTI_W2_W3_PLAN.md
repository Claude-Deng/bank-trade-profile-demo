# GTI W2 + W3 开发计划 v1.1（执行规格）

> 状态：**待一次确认后连续执行 P1–P6，中途不再提问**。
> 基线 `cb59c02`。v1.1 相对 v1.0：字段级 schema、生成规则、接口响应体、UI 规格、下钻矩阵、测试用例逐条、默认决策表全部补齐。
> 变更方式：确认后我按 P1→P6 顺序开发，每阶段一个 commit 推送；除非遇到"数据无法自洽"或"需求冲突"，否则不停。

---

## 0. 已锁定决策（遇到歧义按此执行，不再询问）

| # | 议题 | 决策 | 理由 |
|---|---|---|---|
| D1 | 人员规模 | **3,500 人**，同一人最多任职 4 家 | 你要"维度多"，不是人多 |
| D2 | 集团 | **120 个**，成员 3–40 家，最大集团 40 家 | 够展示层级，不撑爆图谱 |
| D3 | 知识产权 | **做**：专利 45% / 商标 35% / 软著 20%，共约 3,800 件 | 你明确要求 |
| D4 | 详情容器 | **混合**：列表行→右侧抽屉；人员/集团/案件→独立页 | 你已确认 |
| D5 | 假数据边界 | 不生成身份证号、银行账号、手机号；出生年仅到年；许可证号规则化假号 | 避免虚假精确感 |
| D6 | 分页 | 默认 20/页，上限 100；所有列表统一 | 与贸易模块一致 |
| D7 | 语言 | 中/英/越 三语，键名 `tab.* / reg.* / sh.* / off.* / grp.* / lic.* / case.* / pen.* / ip.*` | 现有规范 |
| D8 | 事件与详情的关系 | W1 `entity_events` 存摘要，W3 详情表用 `ref_id` 指向事件；金额/日期必须一致 | 单一事实源 |
| D9 | 关系图谱 | 新增"工商关系"模式，边上限 60/企业，超出折叠并提示 | 防过密 |
| D10 | 导出 | 仅"当前页 CSV"，不做全量导出 | 演示够用，避免数据外流争议 |
| D11 | 权限 | 不做登录/权限，保持单机演示 | 与现有一致 |
| D12 | 数据来源标注 | 每张表每行都有 `provenance ∈ {demo_curated, synthetic_generated, synthetic_inferred}` 与 `as_of` | 4.3.x 已确立的口径 |

---

## 1. 范围与非目标

**做**：工商登记与变更、股东（自然人+法人）、主要人员、集团与关联、资质许可、司法案件、行政处罚、知识产权、统一关系边、统一搜索（企业/人员/集团）、工商关系图谱。

**不做**：真实抓取、用户上传、在线编辑、审批流、权限体系、全量导出、境外分支机构实地信息、财务三表（后续阶段）。

---

## 2. 数据模型（字段级）

### 2.1 `entity_registration`（1,138 行，一企一行）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| entity_id | TEXT | PK | 关联 entities |
| reg_no | TEXT | UNIQUE | 登记号（越南 MST / 中国 USCC，与标识符一致） |
| reg_authority | TEXT | | 登记机关（省/市市场监管局、计划投资厅） |
| reg_date | TEXT | | 成立日期 YYYY-MM-DD |
| entity_type | TEXT | | company / branch / representative_office |
| legal_form | TEXT | | 有限责任公司 / 股份公司 / 个人独资 / 合伙 |
| capital_amount | REAL | >0 | 注册资本（原币） |
| capital_currency | TEXT | | VND / CNY / USD / MYR / THB |
| capital_usd | REAL | >0 | 折算美元（按 2025-12 汇率） |
| paid_in_ratio | REAL | 0–1 | 实缴比例 |
| business_scope | TEXT | | 经营范围（长文本，按行业模板生成） |
| address | TEXT | | 注册地址 |
| status | TEXT | | active / revoked / cancelled / abnormal |
| status_date | TEXT | | 状态变更日 |
| source_id | TEXT | | 来源 |
| provenance | TEXT | | 见 D12 |
| as_of | TEXT | | 2025-12-31 |

索引：`(status)`、`(reg_date)`。

### 2.2 `entity_reg_changes`（约 6,800 行）

`change_id PK / entity_id / field / old_value / new_value / change_date / source_id / provenance / event_ref`（`event_ref` 指向 `entity_events.event_id`）。

规则：注册资本、股东、法定代表人、地址、经营范围五类；每家企业 3–9 条；与 W1 的 change 事件**一一对应**（one-to-one，靠 `event_ref`）。

### 2.3 `persons`（3,500 行）

`person_uid PK / name_zh / name_en / gender / birth_year / country_code / province / bio / provenance / as_of`

- `person_uid` 形如 `p-vn-0001`。
- 姓名：越南语（有/无音调两版）、中文、马来/泰语各按语料库生成；同名不同人靠 uid 区分。
- `bio` 一句模板文案（行业经验年限 + 任职家数），不写具体履历。

### 2.4 `shareholders`（约 4,200 行）

`id PK / entity_id / holder_type(person|entity) / holder_uid / holder_name / share_pct / capital_usd / since / until / source_id / provenance`

约束：同一企业 `sum(share_pct)=100.00 ±0.01`；`holder_type=person` 时 `holder_uid` 必须是 `persons.person_uid`，`entity` 时必须指向库内企业（允许 3 层嵌套，禁止自持股与环）。

### 2.5 `officers`（约 6,000 行）

`id PK / entity_id / person_uid / role / since / until / source_id / provenance`

`role ∈ {legal_rep, chair, director, supervisor, gm, cfo}`；每家企业 3–7 人；`legal_rep` 恰好 1 人且在职。

### 2.6 `group_members`（约 1,600 行）

`group_id / group_name / parent_uid / member_uid / relation / share_pct / since / source_id`

`relation ∈ {parent, subsidiary, affiliate, branch}`；一个成员只属于一个集团；集团内贸易额可汇总。

### 2.7 `licenses`（约 2,400 行）

`license_id PK / entity_id / license_type / license_no / authority / issued_at / expires_at / status / scope / source_id / provenance`

`license_type ∈ {import_export, aeo, iso9001, iso14001, industry_specific, food_safety, drug, hazardous}`；5% 已过期（`status=expired`），用于风险提示。

### 2.8 `legal_cases`（1,200 行）

`case_id PK / entity_id / case_no / case_type / cause / court / filed_at / closed_at / amount_usd / role / result / status / source_id / provenance`

同企业既是原告又是被告时生成两条（不同 case_id）。

### 2.9 `case_parties`（约 2,600 行）

`case_id / party_type(person|entity) / party_uid / party_name / role`

用于"共同被告"关系：同一案件出现 ≥2 家企业即为关联。

### 2.10 `penalties`（1,300 行）

`penalty_id PK / entity_id / penalty_type / doc_no / authority / decided_at / amount_usd / basis / status / event_ref / source_id`

与 `entity_events(admin)` 一一对应，金额与日期必须相等（校验脚本 assert）。

### 2.11 `ip_assets`（3,800 行）

`ip_id PK / entity_id / ip_type / title / reg_no / filed_at / granted_at / status / ipc_class / source_id`

`ip_type ∈ {patent, trademark, copyright, software}`；专利用 IPC 主分类（与行业匹配），商标用尼斯分类（1–45），软著用版本号。

### 2.12 `entity_relations`（约 12,000 行）

`id / from_uid / to_uid / relation_type / weight / evidence_ref / since / provenance`

`relation_type ∈ {shareholder, officer, group, case_party, supplier, buyer}`；`weight` 为股权比例或任职权重；`evidence_ref` 指向来源表主键。**这张表是关系图谱与"关联方"查询的唯一来源**。

---

## 3. 数据生成规则（可复现，固定随机种子 2026）

1. **顺序**：persons → registration → shareholders → officers → groups → licenses → cases → penalties → ip → relations → 回填 `entity_events.ref_id`。
2. **人员分配**：先给每家企业 1 名法人代表（不重复使用，优先），再分配董事/监事/经理；允许同一人跨 1–4 家（自然人股东兼任高管的概率 35%）。
3. **股权结构**：60% 企业为"1 名大股东 35–70% + 2–4 名小股东"；30% 为"2 名大股东 30–45% 各一 + 余下分散"；10% 为"法人 100% 全资"（指向集团母公司）。
4. **集团**：先选 120 家规模最大的企业作为母公司，再分配 3–40 家成员（同行业优先、同省优先），成员股权 51–100%。
5. **许可证**：按行业映射类型（电子→ISO9001+进出口权；食品→食品安全生产许可；化工→危险品经营许可），有效期 1–5 年，5% 过期。
6. **案件**：金额对数正态（中位数 8 万美元，长尾至 2,000 万）；30% 案件有 2–4 名共同被告（从同行业企业中选）。
7. **处罚**：与 W1 的 admin 事件同源；类型按行业分布（化工多环保、电子多海关、食品多市场监管）。
8. **知产**：专利标题 = 行业词 + 技术词组合；商标名 = 企业品牌名 + 类别；软著 = 企业名 + 系统名。
9. **一致性回写**：生成完成后统一回写 `entity_events.ref_id`、`entity_relations`，并跑第 4 节校验。

---

## 4. 数据一致性校验（脚本 `scripts/data_quality_w23.py`，25 条断言）

1. 每家企业 `sum(share_pct) = 100 ± 0.01`
2. 无自持股、无股权环（DFS 检测）
3. 法人股东必存在于 entities
4. 每家企业 `legal_rep` 恰好 1 人且 `until IS NULL`
5. 人员任职企业数 ≤ 4
6. 集团成员数 = `group_members` 计数；每成员仅 1 个集团
7. 集团母公司存在且 `relation=parent`
8. 许可证 `expires_at > issued_at`；过期比例 4%–6%
9. 案件 `closed_at >= filed_at`；未结案 `closed_at IS NULL`
10. 案件金额 > 0；处罚金额 > 0
11. `penalties.amount_usd = entity_events.amount_usd`（按 event_ref 对齐）
12. `entity_reg_changes.change_date = entity_events.event_date`（按 event_ref 对齐）
13. 司法事件数 = `legal_cases` 计数（按企业聚合）
14. 行政事件数 = `penalties` 计数
15. 知产 `granted_at >= filed_at`
16. 专利 IPC 主分类 ∈ 行业允许集合
17. 商标尼斯分类 ∈ 1–45
18. `entity_relations` 无重复边（from,to,type）
19. 关系边两端必须存在于 entities 或 persons
20. 图谱每企业边数 ≤ 60（截断标记）
21. 全部表 `provenance` 非空
22. 全部表 `as_of` 非空
23. 三语字段（如 `business_scope` 仅中文时）允许单语，但页面必须有英文兜底
24. `reg_no` 唯一且与 `entity_identifiers` 一致
25. 总行数与估算偏差 ≤ 15%

---

## 5. 接口规格（12 个）

统一响应：`{ "items": [...], "total": n, "page": 1, "size": 20, "counts": {...}, "sources": [...] }`。
统一错误：`404 {"error":"not_found"}`、`400 {"error":"bad_request","detail":...}`。

### 5.1 `GET /v1/entities/{uid}/registration`
返回 `{registration: {...}, changes: [...], counts: {changes: n}}`；`registration` 含 `capital_usd`、`status`、`as_of`。

### 5.2 `GET /v1/entities/{uid}/shareholders?type=&page=&size=`
`items[] = {holder_uid, holder_name, holder_type, share_pct, capital_usd, since, until, is_current, profile_url}`；`profile_url` 为 `#/entity/{uid}` 或 `#/person/{uid}`。

### 5.3 `GET /v1/entities/{uid}/officers?role=&page=`
`items[] = {person_uid, name, role, since, until, is_current, profile_url}`。

### 5.4 `GET /v1/entities/{uid}/group`
`{group: {group_id, group_name, member_count, total_capital_usd, total_trade_usd}, members: [...], parent: {...}}`；无集团返回 `{group: null}`。

### 5.5 `GET /v1/entities/{uid}/licenses?type=&status=&page=`
`items[] = {license_id, license_type, license_no, authority, issued_at, expires_at, status, days_to_expiry}`。

### 5.6 `GET /v1/entities/{uid}/legal-cases?role=&page=`
`items[] = {case_id, case_no, case_type, cause, court, filed_at, closed_at, amount_usd, role, status, parties:[{name,type,uid}]}`。

### 5.7 `GET /v1/entities/{uid}/penalties?type=&page=`
`items[] = {penalty_id, penalty_type, doc_no, authority, decided_at, amount_usd, basis, status, event_id}`。

### 5.8 `GET /v1/entities/{uid}/ip?type=&page=`
`items[] = {ip_id, ip_type, title, reg_no, filed_at, granted_at, status, ipc_class, nice_class}`。

### 5.9 `GET /v1/persons/{person_uid}`
`{person:{...}, positions:[{entity_uid, entity_name, role, since, until}], holdings:[{entity_uid, entity_name, share_pct}], cases:[{case_id, case_no, role, filed_at}]}`。

### 5.10 `GET /v1/groups/{group_id}`
`{group:{...}, members:[{uid, name, country, industry, share_pct, relation}], totals:{capital_usd, trade_usd, entities}}`。

### 5.11 `GET /v1/search?q=&type=entity|person|group&limit=20`
统一搜索：企业走现有 `search`，人员按姓名，集团按名称；返回 `{items:[{type, uid, name, subtitle, score}], total}`。

### 5.12 `GET /v1/entities/{uid}/related?relation=`
`items[] = {uid, name, relation_type, weight, evidence_ref, href}`；供图谱与"关联方"列表共用。

---

## 6. 前端规格

### 6.1 页签结构（7 个，计数来自接口）

`概览 / 工商与股权 N / 人员与集团 N / 风险与事件 N / 资质与知产 N / 贸易与市场 N / 关系图谱`

- 计数加载中显示 `—`，失败显示 `!`。
- 页签状态写入 hash（`#/entity/{uid}/shareholders`），刷新保持。

### 6.2 各页签内容

**工商与股权**：登记摘要卡（4×3 字段网格）+ 变更沿革时间线 + 股东表（类型/名称/持股/认缴/起止/状态）+ 实际控制人推断卡（最大股东链，标注"推断"）。
**人员与集团**：主要人员表（姓名/职务/任职起止）+ 集团卡（集团名/成员数/合计资本）+ 关联企业表（母公司/子公司/兄弟公司）。
**风险与事件**：保留 W1 时间线，新增"案件""处罚"两个子筛选（与事件表联动）；点击事件 → 若 `ref_id` 存在则开详情抽屉，否则显示事件详情。
**资质与知产**：许可证表（类型/证号/机关/有效期/剩余天数，过期标红）+ 知产表（类型/名称/注册号/申请日/状态），按类型分组。
**贸易与市场**：保持现状。
**关系图谱**：模式切换「贸易 / 工商」；工商模式节点=企业/人员/集团，边=股东/任职/集团/共同当事人。

### 6.3 详情抽屉（宽 520，`Esc` 关闭）

统一头部（标题 + 类型徽章 + 关闭）、字段区（label/value 两列）、来源区（来源名 + `as_of` + provenance 徽章）、底部动作（复制编号 / 打开关联实体 / 查看来源）。

### 6.4 人员页 `#/person/{uid}`

头部（姓名/英文名/性别/出生年/国家）+ 四段：基本信息、任职（表格，可跳企业）、持股（表格，可跳企业）、关联案件（表格，可开抽屉）。

### 6.5 集团页 `#/group/{id}`

头部（集团名/成员数/合计资本/合计贸易额）+ 成员表（企业/国家/行业/持股/关系，可跳企业）+ 简易集团树（父→子两层，超出折叠）。

### 6.6 状态与错误

骨架屏（列表 6 行）、空态（"暂无股东记录" + 说明）、错误态（"加载失败，重试"按钮）、三语齐全、控制台零报错。

---

## 7. 下钻矩阵（必须全部可点）

| 起点 | 目标 | 容器 |
|---|---|---|
| 概览 KPI「股东 12」 | 工商与股权页签（筛选自然人） | 页签 |
| 股东行 | 股东详情 | 抽屉 |
| 抽屉「控制的其他公司」 | 企业列表筛选页 | 列表 |
| 人员行 | 人员页 | 独立页 |
| 人员页「任职企业」行 | 企业页 | 独立页 |
| 集团卡 | 集团页 | 独立页 |
| 集团页成员行 | 企业页 | 独立页 |
| 资质行 | 资质详情 | 抽屉 |
| 案件行 | 案件详情（含当事人） | 抽屉 |
| 抽屉当事人 | 人员页/企业页 | 独立页 |
| 处罚行 | 处罚详情 | 抽屉 |
| 知产行 | 知产详情 | 抽屉 |
| 图谱节点 | 企业/人员/集团页 | 独立页 |
| 顶栏搜索 | 企业/人员/集团结果 | 列表 |

---

## 8. 实施阶段（任务级）

| 阶段 | 任务 | 产出 | 验收 |
|---|---|---|---|
| P1a | 迁移 0022：W2 七表 + 索引 | `0022_w2_profile.py` | 空库迁移通过 |
| P1b | 生成器 `gti/gen_w2.py`（persons/registration/shareholders/officers/groups/licenses） | 数据落库 | 行数达标、校验 1–9 通过 |
| P1c | 回写 `entity_events.ref_id`（change 类） | 关联 | 事件与变更一一对应 |
| P1d | `scripts/data_quality_w23.py` 前 12 条断言 | 报告 | 全绿 |
| P2a | `gti/profile_api.py` 5 个接口 | 路由 | 200/404/分页正确 |
| P2b | 前端：两页签 + 抽屉 + 人员页 + 集团页 | `tabs2.js` | 点击可下钻 |
| P2c | 三语 + 空态 + 骨架 | i18n | 三语无缺失 |
| P3a | 迁移 0023：W3 五表 | `0023_w3_risk_ip.py` | 空库通过 |
| P3b | 生成器 `gti/gen_w3.py`（cases/parties/penalties/ip） | 数据 | 校验 9–17 通过 |
| P3c | 与 W1 打通：`ref_id`、`entity_relations` | 关联 | 事件↔案件/处罚一致 |
| P4a | `gti/risk_api.py` 4 个接口 | 路由 | 200/404 |
| P4b | 前端：风险/资质与知产两页签 + 三个抽屉 | `tabs3.js` | 可下钻 |
| P5a | 工商关系图谱模式 | `graph.js` 扩展 | 模式切换、边折叠 |
| P5b | 统一搜索（企业/人员/集团） | 顶栏 | 三类型结果 |
| P6a | 新增测试 40 项 | `tests/test_w23.py` | 全过 |
| P6b | 全量回归 18 套件 | 报告 | 全绿 |
| P6c | 三语截图 + 文档 + 演示脚本 | `docs/GTI_W2_W3_REPORT.md` | 可演示 |

---

## 9. 测试用例清单（40 条，逐条断言）

**数据一致性（12）**：股权合计=100；无环；法人股东存在；法代唯一；任职≤4；集团成员唯一归属；许可证有效期；案件日期顺序；处罚金额=事件金额；案件数=司法事件数；知产日期顺序；IPC 与行业匹配。

**接口（12）**：registration 200；shareholders 分页 total 正确；officers 角色筛选；group 无集团返回 null；licenses 过期筛选；cases 角色筛选；penalties 类型筛选；ip 类型筛选；person 404/200；group 404/200；search 三类型；related 边去重。

**前端（10）**：7 页签计数；点股东开抽屉；抽屉字段 6 项齐全；点人员跳人员页；人员页任职数=接口；集团页成员数=接口；案件抽屉显示当事人；空态文案；三语键齐全；控制台零错误。

**回归（6）**：现有 18 套件；贸易页签不受影响；图谱贸易模式不受影响；首页 KPI 不变；搜索企业仍可用；`/legacy` 仍可访问。

---

## 10. 演示验收脚本（10 分钟）

1. 首页 → 搜索"长江" → 进入企业 → 概览 8 格 KPI
2. 点「股东 12」→ 股东列表 → 点最大股东 → 抽屉 → 点"控制的其他公司" → 进入另一家企业
3. 回企业页 → 人员与集团 → 点法人代表 → 人员页 → 看他任职的 3 家公司
4. 集团卡 → 集团页 → 40 家成员 → 点一家
5. 风险与事件 → 筛选"司法" → 点案件 → 抽屉显示当事人 → 点当事人进企业
6. 资质与知产 → 过期许可证标红 → 点开抽屉
7. 关系图谱 → 切"工商" → 看到股东/任职/集团边

---

## 11. 风险与回滚

- 每个迁移独立、可空库执行、重复执行幂等；失败即 `git reset --hard` 到上一 commit 并保留备份 `backups/demo-*.db`。
- 生成器写库前 `cp demo.db backups/demo-<ts>.db`。
- 前端新页签通过 `tabs2.js/tabs3.js` 增量注入，不改旧 DOM 结构；旧版页面保留 `/legacy`。

---

## 12. 交付物

代码：迁移 0022/0023、`gti/gen_w2.py`、`gti/gen_w3.py`、`gti/profile_api.py`、`gti/risk_api.py`、`web/v2/tabs2.js`、`tabs3.js`、`graph.js` 扩展、i18n 追加。
文档：`docs/GTI_W2_W3_REPORT.md`（字段、规则、接口、测试、截图、已知限制）、`scripts/data_quality_w23.py` 输出。
提交：P1–P6 共 6 个 commit，逐个推送。
