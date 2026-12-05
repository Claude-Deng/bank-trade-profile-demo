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
