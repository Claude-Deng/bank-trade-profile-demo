# GEI 6.3 — Global Intelligence Overview 实施报告

日期：2026-12-06 · 版本 `GEI 6.3` · 首页 `#/` 从贸易驾驶舱改为企业情报总览。

## 1. 修改概况

| 文件 | 变更 |
|---|---|
| `gti/overview_api.py`（新增） | `GET /v1/intelligence/overview` 聚合接口：coverage / intelligence / geography / industries / featured_enterprises / featured_groups / relationship_highlights / risk_highlights / recent_enterprise_events / ai_highlights / data_quality |
| `app.py` | 注册 `overview_router`，并置于 `v1_router` 之前，避免 `/v1/intelligence/{uid}` 抢占 `/overview` |
| `web/v2/app.js` | 重写 `renderDashboard`：九模块布局；移除贸易 scope 与贸易图表调用；国家点选摘要；行业/企业/集团/关系/风险/动态/AI 卡片 |
| `web/v2/i18n.js` | 追加 `ov3.*` 约 45 键 × 三语（含 `ev.cat.*`、`ov3.sev.*`、`ov3.f.dims`、`ov3.note`） |
| `web/v2/app.css` | 新增 `.ov-*` 样式（6 列 KPI、4 列企业卡、3 列 AI、1100/640 断点）；`.band-kpis` 6 列 |
| `web/v2/index.html` | 资源版本 `?v=164`；页脚 `GEI 6.3` |
| `tests/test_overview_63.py`（新增） | 8 项：覆盖计数、情报分类、地理/行业、重点企业按维度排序、集团/关系/风险/动态/AI、数据质量标记、前端九模块不含 `trade_flow`/`by_country`、三语键 |

## 2. 九个模块与数据来源

1. **全球企业情报搜索**：类型下拉（企业/人员/集团）→ `#/search?q=`；提示输入企业名、注册号、人员或集团名。
2. **全球情报快照**：企业 1,138 · 国家 12 · 股权与控制 4,419 · 人员 3,500 · 风险 2,744（司法 1,161 + 行政 1,583）· 知识产权 3,292。均可点击进入对应列表。
3. **全球企业版图**：`geography`（12 国、label 三语、with_trade），点国家显示「N 家企业 · M 家有贸易」。
4. **行业情报**：`industries` Top10（机械 69、Thực phẩm chế biến 67、服饰 64…），条形显示企业数（不做货币格式）。
5. **企业与集团情报**：重点企业按 6 维情报完整度排序（非贸易额），卡片显示人员/IP/事件/维度；重点集团按成员数（41/41/40/40…）。
6. **企业关系情报**：`entity_relations` 股东边，显示 A → B、关系类型、跨境标记。
7. **风险与法律情报**：`entity_events` 中 category ∈ {judicial, admin} 且 severity ≥ 2，按严重度、日期排序。
8. **最新企业情报**：所有类别事件最近 8 条，含企业与严重度。
9. **AI 情报要点**：3 张规则卡片（覆盖、关系、画像），点击进入 `#/report/{uid}` 的六层报告。

## 3. 资产保留

- 贸易七个子页（`#/trade/overview|records|products|partners|buyers|markplaces|trends`）与 `/v1/trade/*` 全部保留，仅从首页移走；`/v1/dashboard` 接口未删除（供兼容），首页不再调用。
- 企业档案十窗口、风险/监控/搜索/覆盖页面未改；`#/report/{uid}` 六层报告未改。
- 所有旧路由（`#/companies`、`#/report/{uid}`、`#/opportunities/{uid}`、`#/watchlist`）仍可用。

## 4. 修正的缺陷（本轮）

| 缺陷 | 原因 | 修正 |
|---|---|---|
| 首页 500 / 返回 `{"detail":"entity not found"}` | `/v1/intelligence/{uid}` 先注册，`/overview` 被当作 uid | `app.py` 调整 include 顺序 |
| 事件计数为 0 | 误以为 `category` 是 legal/regulatory | 实际枚举 `judicial/admin/change/tender/operation`，改按 judicial/admin |
| 行业值显示 `$69` | `Charts.bars` 默认货币格式 | 传 `{count:true}` |
| 首页脚本语法错误（整页空白） | 替换函数时 `const POS` 遗留在函数外、多一个 `}` | POS 移回 `renderDashboard` 内并修正括号 |
| 国家/行业点击无反馈 | 首版未绑定 | 地图国家点选显示覆盖摘要；行业/企业卡跳转对应列表/档案 |
| 版本号不生效 | `index.html` 引用 `?v=160/161` 与截图 URL 不一致 | 统一 `?v=164` |

## 5. 测试结果

- 新增 `tests/test_overview_63.py`：**8 passed**。
- 全量 `python -m pytest -q`：**319 passed**（另 2 项品牌测试因版本号从 6.1 升到 6.3 失败，已改为正则匹配 `GEI 6.\d`，复跑 **8 passed**）。
- 服务端冒烟：`/v1/intelligence/overview` 200；`/v1/dashboard` 仍 200；`#/` 三语渲染 6 KPI、10 行业条、8 企业卡、3 AI 卡，无 console 错误。
- GitHub Actions：待本轮推送后确认（上一轮 6.2-A 为 run 47606649600 success）。

## 6. 未完成事项

1. 国家/行业筛选跳转只到列表首页，未把 `country`/`industry` 作为查询参数带入并持久化。
2. AI 要点是规则摘要，不是新的模型分析；未接实时 LLM。
3. 首页没有风险事件抽屉，点击行跳企业档案而非事件详情。
4. 没有实时数据流；"最新"以快照日期为准。
5. 主页移动端（390px）未做逐页走查，仅沿用 6.x 断点。
6. 行业名称中越混排，英文标签依赖 `industries.label_en`，缺失时回落原文。

## 7. 截图

`docs/shots/gei63/01-overview-zh.png`、`02-overview-en.png`、`03-overview-vi.png`（fullPage，1600×1100）。
