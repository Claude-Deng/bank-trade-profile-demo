# GTI Demo 1.4 — Opportunity Discovery

目标：在现有 GTI Demo 上增加一层轻量、可交互的「AI 商业机会发现」。规则负责发现，模板负责解释，人负责判断。所有数字来自 `demo.db`，所有机会分五层展示，缺证据的地方写缺证据。

- 页面：`/v2/#/opportunities/<uid>`，侧栏「机会发现」入口，企业画像页右上「机会发现」按钮直达。
- 接口：`GET /v1/entities/{uid}/opportunities`
- 语言：EN / VI / 中文，跟随全局语言切换
- 数据：`demo.db`（合成演示数据集，界面与文档均标注 Synthetic）

---

## 一、改动的文件

| 文件 | 改动 |
| --- | --- |
| `gti/opportunity.py` | 新增。信号发现、阈值、机会组装（约 380 行） |
| `gti/api.py` | 新增 `GET /v1/entities/{entity_uid}/opportunities` |
| `gti/repo.py` | `dashboard()` 的 featured 增补 `entity_id`（供企业选择器显示短码） |
| `web/v2/app.js` | 新增路由、页面渲染、五层展示、企业选择器、数值格式化 |
| `web/v2/i18n.js` | 新增约 76 个键（`nav.opp`、`opp.*`、`ev.*`、`finding.*`、`hyp.*`、`action.*`、`gap.*`），三语齐备 |
| `web/v2/app.css` | 新增 `.opp-*`、`.layers`、`.tag.action` 等样式 |
| `web/v2/index.html` | 资源版本 `?v=15` |
| `tests/test_demo14.py` | 新增，21 项断言 |
| `docs/shots/demo14/` | 6 张截图 |

未改动：`app.py` 的 v1 路由、数据库结构、既有四个页面、图表与流程引擎。

---

## 二、机会是怎么被发现的（规则，不是大模型）

`gti/opportunity.py` 先算出企业的「该企业自身时间窗」（不是全库最大月，否则越南企业只算到 3 个月），再跑六条规则：

| 信号 | 触发条件 | 指向 |
| --- | --- | --- |
| `market_scale` | 某市场首次记录 ≤ 9 个月，且已有 ≥ 2 个月记录 | 新市场在起量，值得追加投入 |
| `market_growth` | 该市场近 12 个月同比 ≥ 25%，且占出口 ≥ 8% | 市场在长，需要跟上 |
| `buyer_replace` | 具名买家最后提单 ≥ 120 天前，而该国海关出口仍在继续 | 丢的是一个客户，不是市场 |
| `buyer_concentration` | 单一买家占具名金额 ≥ 45% | 客户集中风险 |
| `supplier_substitution` | 单一供应商占进口 ≥ 45% | 供应集中，记录中可能有替代来源 |
| `market_whitespace` | 同行业 ≥ 4 家越南同行已对该市场出口、金额 ≥ 150 万，而本公司无记录 | 可能是覆盖缺口，也可能是不需要 |

阈值集中在文件顶部：`TOP_PEER_MARKETS=6`、`MIN_PEER_VALUE=1_500_000`、`MIN_PEER_COUNT=4`、`YOUNG_MARKET_MONTHS=9`、`BUYER_IDLE_DAYS=120`、`CONCENTRATION_SHARE=0.45`、`SUPPLIER_SHARE=0.45`、`MAX_OPPORTUNITIES=4`。

排序：按 `market_scale 0 > market_growth 1 > buyer_replace 2 > supplier_substitution 3 > buyer_concentration 4 > market_whitespace 5`，并做类型去重（同类只留一条），最多四条。若企业已有 `buyer_replace`，则不再输出 `buyer_concentration`，避免同一件事说两遍。

**AI 的位置**：不参与取数与计算。它（或模板）只负责把 `[key, params]` 变成一句话，再把五层串成可读的建议。接口返回的是 key 和参数，不是自然语言——这样三语一致、可测试、不会编数字。

---

## 三、三个完整案例

### 案例 1 · CORE01 电子（Sao Mai Electronics）— 新市场在起量

- **数据记录证据**：首次发往 AU 为 2025-07，此后 6 个月有记录；近 12 个月对 AU 出口 548,706 美元（占出口 3%）；近 12 个月出口合计 17,226,570 美元。
- **分析发现**：AU 走廊真实但年轻（6 个月、3%），不是偶发单票。
- **机会假设**：可能只是单一买家在试单；没有第二个客户时，量未必持续。
- **建议行动**：在 AU 再确认一个买家，再决定产能与认证投入。
- **数据缺口**：数据集无 AU 的合同、订单或价格；全部数字为合成演示数据。

另三条（同一企业）：CN 供应商占进口 46%（Shenzhen Micro Parts），记录中其他企业从另外 3 家供应商采购同一章节；US 单一买家占具名金额 47%（Northstar Devices）；同行已向 CN 出货而本公司 0 记录（覆盖缺口，不等于需求）。

### 案例 2 · CORE04 水产（Ca Mau East Sea Seafood）— 丢了一个客户，不是丢了市场

- **数据记录证据**：Gulf Coast Seafood LLC 最后一票提单 2025-07-15（31 票，合计 16,528,312 美元）；美国海关出口仍在继续（近 6 个月 3,207,679 美元）；记录中还有 2 家具名买家。
- **分析发现**：该买家停单而美国走廊仍在，缺的是一个客户，不是市场。
- **机会假设**：买家可能换了供应商、暂时停采，或只是提单覆盖到此为止。
- **建议行动**：先核实关系，再在美国找替代买家。
- **数据缺口**：没有买家联系人或订单状态；停单原因不在数据里。

### 案例 3 · CORE07 机械（An Phat Precision Mechanics）— 需求在长，但供应只有一家

该企业四条机会，首条为日本市场增长，第二条为供应商集中。下面合并展示两条的要点。

- **数据记录证据（首条 JP 增长）**：对日出口 249.7 万 → 375.7 万美元（同比 +50.4%），占出口 44%（近 12 个月 860.4 万美元）。
- **数据记录证据（第二条 供应链）**：Shenzhen Precision Parts 占进口 61%（6,984,660 美元）；记录中其他企业从另外 3 家供应商采购同一 HS 章节（Guangdong Timber Trading、Jiangsu Fabric Mill、Malaysia Wood Works Sdn Bhd）；进口合计 11,437,413 美元。
- **分析发现**：日本需求在长且已占 44%，增长可能来自单一买家或单条产品线（买家集中 57%），增长结构与供应结构都偏集中。
- **机会假设**：记录中的替代供应商未必满足本公司的价格与规格；日本增长也未验证是否可持续。
- **建议行动**：先确认 JP 增长是否集中在单一买家，再对 3 家候选供应商逐一询价。
- **数据缺口**：没有供应商合同、报价与质量记录。

### 其余五家（摘要，不展开）

| 企业 | 首条机会 | 说明 |
| --- | --- | --- |
| CORE02 家具 | 供应商集中（CN） | 另有 DE 覆盖缺口 |
| CORE03 咖啡 | 德国市场增长（+56%） | 另有 DE 供应商集中、DE 买家集中、ES 空白市场 |
| CORE05 纺织 | CN 供应商集中 | 另有 US 买家集中、CA 空白市场 |
| CORE06 鞋类 | 美国新市场 | 另有 CN 供应商、US 买家集中、KR 空白市场 |
| CORE08 农产品 | **数据不足** | 无任何贸易记录，接口返回 `insufficient: true`，页面明确显示「贸易数据不足，无法形成机会」 |

---

## 四、页面的五层结构

每条机会统一按五层展示，缺一层就写「—」，绝不省略：

1. **数据记录证据**（RECORDED EVIDENCE）— 数据库里能点开核对的数字与日期，不代表已与合同或登记信息交叉验证
2. **分析发现**（ANALYTICAL FINDING）— 规则计算出的判断（可复算）
3. **机会假设**（OPPORTUNITY HYPOTHESIS）— 需要人去验证的可能解释，明确写「可能」
4. **建议行动**（RECOMMENDED ACTION）— 下一步做什么，不承诺结果
5. **数据缺口**（DATA GAPS）— 要下结论还缺什么

页面同时标注 `Synthetic` 徽章、数据截止月份、覆盖月数。CORE08 这类没有数据的公司不生成任何机会，直接显示不足——空结果本身是结论，不是错误。

---

## 五、测试

```
python tests/test_demo14.py     # 21 passed
python tests/test_demo13.py     # network checks passed
python tests/test_demo11.py     # 18 passed
python tests/test_demo10.py     # 24 passed
python tests/test_core_consistency.py   # 31 passed
python tests/test_identity_vi.py        # 15 cases, 0 failed
python tests/test_phase1_api.py         # 33 checks, 0 failed
python tests/test_phase1_1.py           # 17 passed, 2 not tested
```

`test_demo14.py` 的关键断言：CORE01 恰四条且首条为 AU 新市场；每条机会五层齐全；AU 金额与数据库 `SUM(amount_usd)` 一致（548,706.29）；CORE04 首条为买家流失且不再重复买家集中；CORE04 证据带买家名与最后日期 2025-07-15；CORE07 主供应商占比 55–66%；CORE08 `insufficient=true` 且 0 条；未知实体 404；八家核心机会字段形状合法。

---

## 六、已知限制

- 只有 8 家核心企业有完整故事；其余 800 家越南企业的机会多为「数据不足」或单条弱信号，演示时建议从八家进入。
- 「同行业同行」按行业名精确匹配（`Nội thất → Gỗ và nội thất` 之类做了别名），行业标签不规范时可能查不到同行。
- B/L 只覆盖部分出口，所以买家维度永远比海关维度少；页面已把两者分开列。
- 机会是规则输出，没有做收益测算与优先级排序（score 只用于展示顺序）。
- 页面不能导出 PDF/Excel；印刷需求需另做。

## 6.1 1.4.1 小范围修复（2026-12-05）

- **修复 `_peer_markets()` 参数顺序**：SQL 占位符顺序为「排除企业 → 行业 → 行业别名 → 起始月份」，原代码按「行业 → 别名 → 排除企业 → 月份」传入，导致排除的是行业名、行业过滤命中 0 行或误含本企业。修复后 CORE01 的 CN 空白市场同行口径由 21 家/650.8 万美元变为 24 家/762.9 万美元（可用数据库直接复算）。
- **新增 8 项 `market_whitespace` 测试**：同行证据存在、同行家数 ≥ 4、金额 ≥ 150 万、证据含"本公司缺席"与"其他候选市场"、同行聚合值与数据库重算一致、八家核心企业都不会被推荐已进入的市场。
- **文案调整**：五层第一层由「已核验证据 / Verified Evidence / Bằng chứng đã kiểm chứng」改为「数据记录证据 / Recorded Evidence / Bằng chứng từ dữ liệu ghi nhận」，因为数据是合成的，用"已核验"会夸大证据强度。

### 记录但未修（不扩大范围）

1. CORE02 的进口集中在 HS 84（机械），与"家具"主体的行业画像不完全吻合，根源在 `vn_demo.py` 的行业→HS 规则，不在机会模块。
2. 供应商替代按"主导 HS 章节"近似匹配，未细到 8 位 HS；同名不同章的供应商仍可能出现在候选里。
3. `_peer_markets()` 用 `t.direction = 'export'` 精确匹配，若将来导入的数据使用 `E/export` 混写，需改为 `lower(direction) IN ('e','export')`。

## 七、运行

```powershell
cd D:\harnessspaces\bank_demo_data
python -m uvicorn app:app --host 127.0.0.1 --port 8000
# 打开 http://127.0.0.1:8000/v2/#/opportunities/vn-core-01
```

## 八、截图

`docs/shots/demo14/`

| 文件 | 内容 |
| --- | --- |
| `01-core01-zh.png` | CORE01 机会页（中文，四条机会 + 五层详情） |
| `02-core01-en.png` | 同上英文 |
| `03-core01-vi.png` | 同上越南语 |
| `04-core04-zh.png` | CORE04 买家流失案例 |
| `05-core07-en.png` | CORE07 供应商替代案例 |
| `06-core08-zh.png` | CORE08 数据不足状态 |
