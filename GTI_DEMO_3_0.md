# GTI Demo — Visual 3.0（情报带 / 真实地图 / 动效系统）

本文件记录 3.0 视觉改造：结构性布局变化 + CSS3 动效。不改后端 API、不改数据库、不改业务规则。

- 提交：见 `git log`（`feat(demo3.0)` 与 `feat(demo3.1)`）
- 影响文件：`web/v2/{index.html, app.css, app.js, charts.js, world.js}`

## 一、结构性变化

| 变化 | 说明 |
| --- | --- |
| 首页情报带 | 深海军蓝整幅横带（`#0D2438 → #15496E`），34px 标题、46px 搜索框、scope 胶囊，四个 KPI 以 33px 白色等宽数字压在同一条带上，用 1px 半透明竖线分隔 |
| 真实海岸线地图 | Natural Earth 110m 简化烘焙为 237 个多边形（`world.js`，59KB，1000×500 等距圆柱投影，裁掉南极）；大陆填充 `#1C3F60`，白描边 |
| 贸易弧线 | 以越南（或中国）为起点，用二次贝塞尔把伙伴国连起来，线宽与不透明度按金额加权；橙色 `#F2914F` |
| 企业页头部带 | 公司名、英文名、标签芯片、操作按钮全部放进深色带，30px 标题 + 半透明芯片 |
| 表格表头 | 全站表头改深蓝底白字（`#102A43`），首行左右圆角 |

## 二、动效清单（CSS3 为主）

| 位置 | 效果 | 实现 |
| --- | --- | --- |
| KPI 数字 | 从 0 滚动到目标值，同时扫光 | JS `requestAnimationFrame` 缓动 + `background-clip:text` 渐变扫光 keyframes |
| KPI 卡 | 悬停轻微提亮 | `.bk:hover` 背景 4% 白 |
| 地图航线 | 橙色虚线沿弧线流动 | `.arc-flow{stroke-dasharray:4 96;animation:gti-flow 3.6s linear infinite}` + 每条错开 0.45s |
| 地图起点 | 雷达脉冲两圈 | `.origin-pulse` 缩放 0.55→2.4 + 淡出，两圈错开 1.6s |
| 伙伴国端点 | 呼吸脉冲 | `.dot-ping` 同款脉冲，按索引错开 0.35s |
| 端点悬浮 | 原生 tooltip 显示国家与金额 | SVG `<title>` |
| 折线图 | 描边自左向右绘入 | `pathLength="100"` + `stroke-dashoffset` 动画，进口线延后 0.22s |
| 面积图 | 淡入上浮 | `.area-in` |
| 条形图 | 从左向右生长 | `.bar-track i{transform-origin:left;animation:gti-grow}`，逐条错开 0.05s |
| 卡片进场 | 上浮淡入，按序错开 | `.card{animation:gti-rise}` + `nth-child` 延迟 |
| 导航激活 | 左侧 3px 渐变光条 + 外发光 | `.nav-item.on::after` |
| 表格行 | 悬停浅蓝底 | `tbody tr:hover td` |
| 骨架屏 | 扫光 | `.skel` 渐变位移 |
| 顶部光斑 | 22s 缓慢漂移 | `.band-glow` |

全部动画包在 `@media (prefers-reduced-motion: no-preference)` 内；`reduce` 时关闭航线流动、光斑漂移与 KPI 扫光，数字直接显示终值。另为不支持 `background-clip:text` 的浏览器提供纯白回退。

## 三、验证

- 6 个路由（dashboard / companies / entity / network / opportunities / coverage）控制台 0 错误。
- 移动 390×844：情报带 KPI 由 4 列变 1 列，扫光与数字滚动保留。
- 数据不变：VN 808 家 / 21,634 条 / $3,572,208,019 / 21 个伙伴国。
- 截图：`docs/shots/demo30/01-dashboard-band-map.png`、`02-entity-band.png`、`04-map-closeup.png`；动效帧 `fx2-sheen.png`（KPI 滚动中）。

## 四、已知限制

- 动效为一次性进场 + 持续循环（地图航线），无滚动触发动画。
- 地图为等距圆柱投影，高纬度形状有拉伸；不含南极。
- 数字滚动只在首页 KPI 上，其他页面数字为静态。


## 3.2 地图下钻（2026-12-05 追加）

- 点击地图上的伙伴国圆点：高亮该走廊（弧线加粗、端点描边环），伙伴国表筛选为该一行，并在下方出现「出口到 XX 的企业」卡片（按该市场出口额排序，最多 6 家，点击进入企业画像）。
- 再次点击同一国家，或点「已筛选：XX · 清除」，恢复全量视图。
- 后端：`/v1/entities` 新增 `market` 参数（`entity_id IN (SELECT ... WHERE partner_country=? AND direction IN ('e','export'))`），并按 `market_usd` 排序；`repo.list_entities` 增加对应子查询列。返回 `total` 为该国出口企业总数（越南视角对美 = 518）。
- 三语：`dash.market.*` 五键（标题、副标题、计数、清空、空态）。
- 已知限制：GLOBAL 范围没有起点，弧线不绘制；地图仅绘制金额前 10 的伙伴国，其余国家不出现；HS 章节 30 缺少中文/越南语标签，回退显示章节号。


### 3.2.1 市场视图 KPI（同日追加）

选中市场后，顶部四个 KPI 从"范围总量"切换为"该市场视图"：出口至该国金额 / 占范围出口比重 / 该市场月度记录数 / 对该市场出口的企业数（异步补数），并在 scope 行显示 `Market view: US · scope Vietnam`；清除后恢复总量。这样点击地图的反馈不只是一行表格变化。


---

## 3.2.2 市场模式 KPI 修复

问题：市场模式下 `kpis2` 没有 `n`/`f` 字段，`countUp()` 仍被无条件调用；企业数又是异步回填，容易被动画覆盖。

修复：

1. `countUp()` 只处理 `data-anim="1"` 且 `data-n` 是有效数字的元素（`app.js`）。
2. 市场模式下四项 KPI 全部 `anim:0`、直接显示 `money/pct/num` 结果，不再进入动画流程。
3. 企业数由 `loadMarketEntities()` 回填时，先校验 `state.dashMarket === code`，再写文本并同步 `dataset.n`，避免竞态。
4. 清除筛选后走原有分支：`kpis` 带 `anim:1`，恢复四项总量与数字滚动。
5. 市场名改为本地化标签（`label(mrow)`），补 VI 的 `dash.market.*` 14 个键。
6. 地图端点补 `data-code`，便于定位与自动化验收。

验证（1600×1000，`?v=49`）：

| 场景 | 结果 |
| --- | --- |
| VN 范围总量 | 808 / $3,572,208,019 / 21,634 / 21，动画 139 → 808 |
| VN + US | 出口至美国 $1,011,090,198 / 28.3% / 4,648 / 518 |
| 清除筛选 | 恢复四项总量并重新动画 |
| GLOBAL 总量 | 1,138 / $10,208,866,694 / 51,756 / 37 |
| GLOBAL + CN | 出口至中国 $405,227,563 / 4.0% / 2,085 / 334 |
| ZH + US | 出口至 美国 / 出口占比 28.3% / 4,648 / 518 |
| VI + JP | Xuất khẩu sang Nhật Bản $485,551,579 / 13.6% / 2,362 / 496 |
| 空状态（stub 返回 0） | 企业数 0 + “该范围内没有企业向此市场出口的记录” |
| 7 个路由 Console | 0 错误 |


---

## 4. 关系数据层（relations）

目标：把已有数据真正连起来，让前端可以画"企业 → 市场 → 品类 → 买家 → 供应商 → 航线 → 同行"的完整链路，而不是各页各算一遍。

### 4.1 新增视图（迁移 `0006_relations.py`）

| 视图 | 粒度 | 用途 |
| --- | --- | --- |
| `v_entity_market` | 企业 × 市场 | 市场金额、覆盖月数、首末月 |
| `v_entity_market_chapter` | 企业 × 市场 × HS 章节 | 市场里的品类结构 |
| `v_buyer_activity` | 企业 × 买家 | 首末提单、票数、金额、航线数、章节数 |
| `v_buyer_chapter` | 企业 × 买家 × 章节 | 买家买的是什么 |
| `v_entity_supplier` | 企业 × 供应商 × 章节 | 进口集中度与替代来源 |
| `v_lane_activity` | 企业 × 起运港 × 目的港 | 走廊与港口 |
| `v_market_chapter` | 范围 × 市场 × 章节 | 全局热力矩阵 |
| `v_industry_market` | 行业 × 市场 | 行业出口结构 |
| `v_industry_chapter` | 行业 × 章节 | 行业品类结构 |

补 `0007_hs_labels.py`：补 16 / 20 / 30 三个章节的中英越标签（原先只在数据里有、字典里没有）。

### 4.2 接口

- `GET /v1/entities/{uid}/relations`：一次返回 markets（含各市场的品类 top3、买家 top3、航线 top2）、sourcing（进口来源国）、chapters（含 top 市场）、buyers（含首末票、状态 active/new/idle、品类）、suppliers（含份额）、lanes、peers（同省同行业家数与市场覆盖）、peer_gaps（同行已进入而本公司未进入的市场）、gaps。
- `GET /v1/matrix/market-chapter?country=VN&limit=6`：市场 × 章节矩阵，返回 `usd`（市场总额）与 `usd_in_view`（受章节裁剪后的口径）。

### 4.3 实测

CORE07（机械）：JP 43.4% / US 33% / DE 23.5%，买家 Nippon 7.97M、Midwest 6.12M，供应商 cp-32(CN,6.98M)、cp-33(JP,2.51M)、cp-34(KR,1.94M)，航线 VNSGN→JPTYO / USLAX，同行 40 家、`peer_gaps` 3 个市场。
CORE04（水产）：买家 Gulf Coast 状态 `idle`（末票 2025-07）、Tokyo Fresh `active`；市场 US 52.1% / JP 19.8%。
矩阵（VN，前 6 市场）：US 612.3M、DE 346M、JP 335M、CN 295.3M、KR 254M、AU 51.8M。

### 4.4 测试

`tests/test_relations.py` 12 项：市场合计等于 `trade_records` 出口合计、份额边界、买家金额不超过所属市场、供应商份额 ≤100、sourcing 合计等于进口合计、peer_gaps 不含本公司已进入市场、CORE08 无贸易、未知 uid 抛 `LookupError`、矩阵单元与视图一致、矩阵章节都在字典内。

全量：core_consistency 31、demo10 24、demo11 18、demo13 通过、demo14 29、identity 15、phase1_api 33、phase1_1 17（2 未测）、relations 12。
