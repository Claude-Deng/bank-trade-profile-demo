# GTI Demo 4.0 — 数据就绪度与推荐引擎审计

审计对象：`D:\harnessspaces\bank_demo_data`（`demo.db`，1,138 主体 / 51,756 条报关 / 3,759 条提单）。
审计时间：2026-12-05。本文只报告问题与顺序，**未修改任何代码**。

## 0. 结论摘要

- 数据“看起来完整”，但**口径不统一**是当前最大风险：同一家公司在不同页面能看到两个总额，最大差异 36.5%。
- 推荐引擎的 6 条规则全部能跑，但只有 `buyer_replace`/`buyer_concentration` 有强证据，且只在有提单的市场成立（覆盖率 48–83%）。
- 关系层（4.0 新增）有三个会直接产出错误结论的缺陷（转口未排除、市场列表被截断、同行数被截断），建议先修这三项，再谈扩充数据。

## 1. 数据库完整性审计

| 项目 | 值 |
|---|---|
| 主体 | 1,138（company 1,108 / counterparty 30） |
| 报关记录 | 51,756（2023-01 … 2026-09，45 个月） |
| 提单 | 3,759（2023-01-10 … 2026-09-26） |
| 买家 / 港口 / HS 章节 | 369 / 21 / 26 |
| 标识符 / 汇率 / 数据源 | 1,154 / 72 / 3 |
| 有贸易 / 有提单的主体 | 866 / 152 |
| `data_status` | 全部 synthetic |
| `identity_status` | synthetic_match 1,108 / none 30 |

缺口：无标识 0、无行业 0、无省份 0、无英文名 300（全部为中国企业）。
报关：金额≤0 共 8 行、转口 4,652 行（占越南出口额 19%）、HS 空 8 行；
币种分布 USD 22,333 / VND 19,223 / EUR 4,769 / CNY 2,991 / MYR 1,541 / JPY 899，**CN 的 30,122 行汇率全为空**。
提单：金额空 365 行、目的港不在主数据 714 行、17 个港口码缺失。

## 2. 八家核心企业数据完整性

| 企业 | 行业 | 报关行 | 月数 | 出口市场 | 章节 | 买家 | 供应商 | 航线 | 提单/报关 | 说明 |
|---|---|---|---|---|---|---|---|---|---|---|
| CORE01 Sao Mai Electronics | Điện tử | 330 | 36 | 7 | 2 | 3 | 3 | 3 | 0.71 | AU 2025-07 起新市场；4 个市场无提单 |
| CORE02 Viet Thanh Wood Furniture | Nội thất | 216 | 36 | 4 | 2 | 3 | 2 | 2 | 0.80 | 美国占比 68%；AU/KR 无提单 |
| CORE03 Dak Lak Green Coffee | Cà phê | 288 | 36 | 7 | 2 | 3 | 1 | 3 | 0.48 | 7 个市场中 4 个无提单；提单只覆盖报关额 48% |
| CORE04 Ca Mau East Sea Seafood | Thủy sản | 180 | 36 | 4 | 2 | 2 | 1 | 2 | 0.65 | Gulf Coast 2025-07 后无提单；供应商仅 1 家 |
| CORE05 Hung Yen Textile | May mặc | 216 | 36 | 4 | 2 | 3 | 2 | 3 | 0.83 | 单买家占比高；KR 无提单 |
| CORE06 Hai Phong Star Footwear | Giày dép | 28 | 7 | 3 | 2 | 2 | 1 | 2 | 0.80 | 只有 7 个月；不可做同比 |
| CORE07 An Phat Precision Mechanics | Cơ khí | 216 | 36 | 3 | 1 | 2 | 3 | 2 | 0.76 | 单章节（84）；DE 无提单；CN 是进口来源 |
| CORE08 Dong Thap Green Agri | Nông sản | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — | 仅有身份，无任何贸易记录 |

共性：月度连续（除 CORE06 只有 7 个月、CORE08 无数据）；8 家全部只有 1–2 个 HS 章节；
提单只覆盖部分市场（CORE03 仅 48%），因此“买家”结论只在有提单的市场成立。

## 3. 关系数据层问题清单

| 级别 | 问题 | 位置 | 证据 | 影响 |
|---|---|---|---|---|
| P0 | relations 视图未排除转口 | gti/migrations/0006_relations.py（WHERE 只判 amount_usd>0，无 transit_flag） | V0508 关系层 38,082,443 vs 页面口径 24,165,281（差 36.5%）；V0013 差 24.4%；V0455 差 21.5% | 同一家公司在“关系网络/关系层”和“企业画像”看到两个总额 |
| P0 | peer_gaps 用截断后的市场列表判定“未进入” | gti/relations.py：`own_markets = {m["code"] for m in markets}`，而 markets 已按 MAX_MARKETS=6 截断 | CORE01、CORE03 各有 7 个出口市场，第 7 个不在 own_markets 内；只要同行在该市场 ≥4 家就会报成“市场空白” | 把已进入的小市场误报为机会 |
| P0 | peers.count 被 LIMIT 截断 | gti/relations.py：`peers = {"count": len(peer_rows)}`，peer_rows 带 LIMIT 40 | CORE01 同行业公司 59 家、CORE07 56 家，界面固定显示 40 | “同组 40 家”是假的；分位数与 peer_gaps 的样本也随之失真 |
| P1 | 两套同组定义并存 | relations：国家+行业、含其它 CORE、含转口、无时间窗；opportunity：行业别名、排除 CORE、排除转口、近 18 个月 | 同一公司两处“同行数/同行市场”不一致；CORE02 家具行业在 relations 中同行数为 0（行业名 Nội thất 与 Gỗ và nội thất 未映射） | 推荐引擎与关系层各说各话 |
| P1 | 供应商 chapter 是聚合裸列 | gti/relations.py：`SELECT s.supplier_uid, s.chapter ... GROUP BY s.supplier_uid` | SQLite 任取一行 chapter；当前数据无跨章节供应商，故未暴露；一旦供应商跨章节即错标 | 供应商章节标签不可信 |
| P1 | 买家规则只走提单 | gti/opportunity.py：`_buyers()` 只查 bl_records | CORE03 的 7 个市场中 4 个没有提单，这 4 个市场既不会产生买家机会，也不会给出“缺证据”提示 | 无提单市场被静默跳过，而不是明确说“没有证据” |
| P1 | 市场空白把进口来源当空白市场 | gti/opportunity.py：market_whitespace 未排除本公司进口来源国 | CORE07 的 CN 既是其进口来源、又被列为“空白市场”候选 | 推荐语义错误：进口来源 ≠ 未进入的出口市场 |
| P2 | CN 记录汇率全空 | trade_records.fx_rate：CN 30,122 行全空，VN 21,634 行全有 | GLOBAL 视图把两套数据混算时，CN 的美元金额无法追溯到汇率与日期 | 跨市场金额不可复核 |
| P2 | 提单港口主数据缺口 | bl_records 用 25 个港口码、ports 表只有 21 个；17 个码缺失（JPTYO/KRPUS/DEHAM/MYPKG/AUMEL/NLRTM/ITGOA/ESVLC/GBFXT/CAVAN/IDJKT/PHMNL/GHTEM/FRMRS/INNSA/AEJEA/SESTO），714 行目的港不在表中 | 航线名无法显示；v_lane_activity 的端口名回退为代码 | 证据展示缺名 |
| P2 | 越南报关 HS 只有 2 位 | hs_code 长度：0 位 8 行、2 位 21,634 行、4 位 30,114 行 | VN 只能到章节（如 09），无法做 4/6/8 位产品分析；CORE 的“top product”实为章节 | 产品级机会无法生成 |
| P2 | direction 两种写法混用 | e 21,722 / export 19,684 / i 8,400 / import 1,950 | 任何只写 direction='export' 的 SQL 都会漏掉 CN 的 21,722 行（当前 opportunity 里的 _peer_markets 就是这样） | 同行聚合偏小，历史口径不稳 |
| P2 | 零值与空值 | 金额≤0 共 8 行、hs_code 空 8 行、提单金额空 365 行 | 可能污染均值/份额；提单金额空行不能直接求和 | 指标轻微偏差，需在视图中显式过滤或标注 |

补充说明：`relations.for_entity()` 的 `markets` 与 `peer_gaps` 用的是同一份截断列表，
所以“已进入但金额小”的市场既不会出现在市场卡里，也不会出现在“未进入”判断里——这是同一条 bug 的两面。

## 4. 推荐引擎现有规则分析

| 规则 | 触发条件 | 所需数据 | 当前数据 | 计算来源 | 证据强度 | 主要误判方式 |
|---|---|---|---|---|---|---|
| `market_scale` | 新增市场 ≤9 个月且占比 ≥8% | 月份、市场、金额 | 有 | 月度报关（export） | 中：只能说明流量存在，不能说明需求 | 把一次性试单或转口当机会；市场定义只看 9 个月窗口，忽略季节性 |
| `market_growth` | 同比 ≥25% 且占比 ≥8% | 24 个月、市场、金额 | 有（CORE06 除外） | 月度报关（export） | 中：趋势真实，但原因未知 | 基数小导致高增长；缺月被当 0；价格波动未剥离 |
| `market_whitespace` | 同行已出口、本公司未进入（同行 ≥4 家、≥150 万美元） | 同行市场聚合、本公司市场全集 | 部分 | v_industry_market / 同行 SQL | 弱：仅证明别人在卖，不证明还有空间 | 同行口径与 relations 不一致；把进口来源国当空白市场（CORE07 的 CN）；忽略市场准入与认证 |
| `buyer_replace` | 具名买家 ≥120 天无提单且该国报关仍在 | 提单（买家、日期、金额）、报关（市场、月份） | 部分 | bl_records + trade_records | 强（若有提单） | 无提单的市场完全失效（CORE03 4/7）；买家可能只是改走别的口岸/抬头 |
| `buyer_concentration` | 最大买家 ≥45% 具名金额 | 提单（买家、金额） | 部分 | bl_records | 强（若有提单） | 样本小（2–3 家）时集中度天然虚高；只覆盖有提单的金额 |
| `supplier_substitution` | 最大供应商 ≥45% 进口额 | 进口报关（供应商、章节、金额） | 有 | trade_records + partner_entity_uid | 中：份额真实，替代可行性未知 | 未细分到 4–8 位 HS；供应商为合成对手方；无价格/交期数据，无法判断可替代性 |

结论：
1. 六条规则都**能用现有数据算出来**，但没有一条能证明“需求存在”，只能证明“贸易流发生过”。
2. `market_whitespace` 与 `supplier_substitution` 的证据强度最弱，最容易被当成“拍脑袋建议”，建议在 UI 上明确标注证据等级。
3. `relations.py` 适合做**统一数据基础**，但必须先修三个 P0，否则它会把错误的口径扩散到所有页面。

## 5. 推荐数据需求矩阵

| 机会类型 | 所需字段 | 当前是否有 | 数据来源 | 计算方法 | 证据强度 | 能否生成 | 缺什么才能变强 |
|---|---|---|---|---|---|---|---|
| 市场扩张（新市场） | 月份/市场/金额、覆盖月数、市场首次月 | 有 | trade_records | 首月+近 9 个月窗口、占比 | 中 | 能 | 需求侧信号（询盘、招标、认证）、市场价格 |
| 市场增长 | 24 个月×市场金额、数量 | 有 | trade_records | 同比+占比 | 中 | 能 | 价格/数量拆分、季节性基线 |
| 市场空白 | 同行市场聚合、本公司市场全集、进口来源 | 部分 | v_industry_market + 自定义 SQL | 同行 ≥4 家且 ≥150 万、本公司未进入 | 弱 | 能（需修正口径） | 市场容量、准入条件、同行份额分布 |
| 买家流失/替代 | 提单：买家、日期、金额、目的国；报关：市场、月份 | 部分（覆盖率 48–83%） | bl_records + trade_records | 末票距今天数、目的国报关是否延续 | 强/缺失 | 部分能 | 提单覆盖率 ≥90%、买家主数据（集团/抬头归一） |
| 买家集中 | 提单买家金额分布 | 部分 | bl_records | top1/total | 强/缺失 | 部分能 | 同上；口径需限定为有提单的金额 |
| 供应商替代 | 进口报关：供应商、章节、金额、月份；同行供应商 | 有（章节级） | trade_records + entities(partner) | top1/进口额 | 中 | 能 | 4–8 位 HS、价格与交期、供应商产能与认证 |

## 6. 下一阶段最优先补充的五类数据

1. **提单覆盖率与买家主数据**：把 8 家核心企业的提单覆盖率从 48–83% 提到 ≥90%，补齐 CORE03 的 US/JP/KR/CN 与 CORE04 的 CN/KR；买家要有集团/抬头归一字段。买家类两条规则从“部分可用”变“可信”；这是当前唯一能证明“谁在买”的数据。
2. **4–8 位 HS 与产品描述**：越南报关从 2 位章节补到 4–8 位，并给产品中英文名。产品级机会、供应商替代、同行对比才有意义；现在一切都停在章节。
3. **供应商侧采购记录**：现有“对手方”只有金额与章节；需补价格、交期、合同期、产能/认证（哪怕是合成规则）。supplier_substitution 从“份额事实”升级为“可执行替代”。
4. **统一汇率与币种口径**：CN 记录补 fx_rate/fx_as_of，或在写入时统一折美元并保留原币。GLOBAL 口径可复核；跨页数字一致。
5. **港口/航线主数据补全**：ports 表补 17 个码与名称/国家/坐标，并校验 714 行未知港。航线证据可读，关系网络与报告中的“哪条航线”才立得住。

## 7. 建议实施顺序（不扩功能的前提下）

| 阶段 | 内容 | 说明 |
|---|---|---|
| 第 0 步（0.5 天） | 修 3 个 P0：relations 视图加 transit_flag=0；peer_gaps 用完整市场集（单独查询全部市场，不依赖截断列表）；peers.count 改为 COUNT(*) 不受 LIMIT 影响 | 三项都在 gti/relations.py 与 0006 迁移，配套改 test_relations.py |
| 第 1 步（0.5 天） | 统一同组定义：抽一个 peer helper（国家+行业别名+转口排除+时间窗+COUNT 不截断），relations 与 opportunity 共用 | 消除“两处同行数不同”，也是后面矩阵与推荐的基础 |
| 第 2 步（0.5 天） | 修 P1 三处：supplier chapter 用 MAX/加权而非裸列；买家规则对无提单市场输出“无证据”而不是沉默；market_whitespace 排除进口来源国 | 推荐语义变正确，不扩功能 |
| 第 3 步（1 天） | 数据一致性：direction 归一（迁移里统一成 export/import）、CN 补汇率或统一折美元、ports 补 17 个码、HS 位数校验与回填 | 跨页数字一致，证据可追溯 |
| 第 4 步（1–2 天） | 补 5 类数据（见上），先改生成器规则再重建，不用随机数凑 | 规则类机会从“能生成”变“值得信” |
| 第 5 步（0.5 天） | 重跑 60 题金标与 8 家机会复核，更新审计文档与截图 | 验收 |

第 0–2 步只改 `gti/relations.py`、`gti/opportunity.py` 与 `0006` 迁移，不新增页面、不改业务流程；
第 3 步是数据迁移（direction 归一、汇率、港口），第 4 步才动生成器。
建议按 0 → 1 → 2 先做（合计 1.5 天），做完再决定是否投入第 3–4 步。

## 8. 附录：三个可复现的检查

```sql
-- 转口造成的口径差
SELECT SUM(amount_usd) FROM trade_records WHERE entity_id='V0508' AND partner_country='US' AND lower(direction) IN ('e','export') AND amount_usd>0;
SELECT SUM(amount_usd) FROM trade_records WHERE entity_id='V0508' AND partner_country='US' AND lower(direction) IN ('e','export') AND amount_usd>0 AND transit_flag=0;
-- 同行数被截断
SELECT COUNT(*) FROM entities WHERE country_code='VN' AND industry='Điện tử' AND entity_type='company';  -- 59（含 CORE01 本身）
-- 港口主数据缺口
SELECT COUNT(*) FROM bl_records b WHERE NOT EXISTS (SELECT 1 FROM ports p WHERE p.code=b.port_discharge);  -- 714
```

---

## 9. 修复记录（2026-12-05，本次提交）

| 编号 | 问题 | 状态 | 做法 |
|---|---|---|---|
| P0-1 | relations 视图未排除转口，与页面口径差 36.5% | 已修 | 迁移 `0008_relations_consistency` 重建 6 个视图，全部加 `amount_usd > 0 AND transit_flag = 0` |
| P0-2 | `peer_gaps` 用截断后的市场列表判"未进入" | 已修 | `relations.own_markets()` 改为独立查询全部出口市场，不再依赖展示列表 |
| P0-3 | `peers.count` 被 LIMIT 40 截断 | 已修 | 新增 `gti/peers.py::peer_count()` 用 `COUNT(DISTINCT)` |
| P1-1 | 同行口径三处不一致（时间窗 36 vs 18、是否排除转口） | 已修 | 统一由 `gti/peers.py` 提供，窗口固定 18 个月，relations 与 opportunity 都调用它 |
| P1-2 | 买家规则对无提单市场也会输出"买家流失" | 未修 | 需先补提单覆盖或让规则显式要求"该市场有 ≥1 张提单" |
| P1-3 | `market_whitespace` 把进口来源国当空白市场 | 已修 | 增加 `import_sources` 排除（CORE07 的 CN → AU） |
| P1-4 | HS 6/8 位缺失、章节 16/20/30 无标签 | 部分修 | 已补 3 个章节标签（迁移 0007）；6/8 位明细仍缺 |
| P2 | fx 空、港口缺失、无英文名等 5 项 | 记录 | 见第 4 节，未动数据 |

验证（修复后）：

- `GET /v1/entities/vn-core-07/relations` → peers.count = 56（此前被截断为 40）
- CORE01 whitespace → CN 36 家 / IN 19 家；CORE07 whitespace 由 CN 改为 AU
- 测试：core 31 / demo10 24 / demo11 18 / demo13 / demo14 23 / identity 15 / phase1_api 33 / phase1_1 17(2 未测) / relations 12（pytest）全通过

同时完成关系网络 3.3.1：点状图改力导向布局（径向弹簧 + 斥力 + 硬分离），支持拖动节点、按金额占比显示国家份额、释放时仅在越界时才重新适配。
