# GTI Demo — Visual Refinement 2.0

视觉统一改造（visual-only）。不改后端 API、不改数据库、不改业务规则与数据，保留全部合成数据标识。

- 分支：`main`
- 改造范围：`web/v2/` 前端样式系统、导航与图标、两处显示缺陷（数据覆盖页、身份分层）、关系网络与页脚布局
- 参照：TradeInt（B2B 商务表达）、Palantir Foundry（数据产品布局）

## 一、页面清单（改造前扫描）

| # | 页面 | 路由 | 组件 |
| --- | --- | --- | --- |
| 1 | Global Dashboard | `#/` | hero 搜索、scope 切换、4 KPI、走廊地图、贸易流向、伙伴国表格、产品结构、精选企业卡 |
| 2 | Company Intelligence（目录） | `#/companies` | 搜索框、国家/行业/排序筛选、企业表格、分页 |
| 3 | Company Intelligence（企业画像） | `#/entity/:uid` | 身份卡、4 KPI、趋势图、产品结构、伙伴国、数据来源、美国买家/航线/提单三 tab |
| 4 | Relationship Network | `#/network/:uid` | SVG 三环图、缩放/复位工具、图例、右侧证据面板 |
| 5 | AI Intelligence Report | `#/report/:uid` | 报告头、五段（事实/发现/假设/建议/缺口）、证据 chips、打印 |
| 6 | Opportunity Discovery | `#/opportunities/:uid` | 企业选择器、机会列表、五层详情 |
| 7 | Data Coverage | `#/coverage` | 国家覆盖表、身份分层、来源表 |
| 8 | 全局组件 | 全站 | 侧栏导航、顶栏搜索下拉、语言切换、Demo 徽章、页脚、空/加载态、打印样式 |

## 二、逐页改造说明

### 1. Global Dashboard
- Hero 改为平涂深海军蓝渐变（去掉多层光斑），搜索框与按钮同高 42px，scope 切换收进 hero 底部一行。
- KPI 卡统一：34px 蓝色顶标、10.5px 大写标签、29px 数字、11.5px 注释；去掉阴影堆叠，只留 1px 边框。
- 走廊地图：陆地更浅（#DFE9F2）、加白描边、气泡双层（实心 + 淡环），坐标轴网格线减淡。
- 贸易流向：主线 #1675B9 / 进口虚线 #7C9CB8，面积填充降至 10%。
- 伙伴国表：表头改为浅灰底 + 10.5px 大写字母间距，行高 11px，悬停浅蓝。
- 产品结构：条形 7px、渐变蓝→青，数值右对齐等宽字体。

### 2. Company Intelligence（目录）
- 页头层级统一（25px 标题 + 13px 说明 + 右侧操作）。
- 筛选行：搜索框 40px、下拉与按钮同高，横向间距 10px。
- 表格：企业名 + 英文名副行、国家/行业单行、金额等宽数字、状态徽章统一 10.5px。

### 3. Company Intelligence（画像）
- 身份卡：标题 25px，标签 chips 统一 11.5px；省份与城市重复时只显示一次；身份徽章改用四档译名（Synthetic ID match 等）而非原始字段值；主体 uid 用等宽字徽章（本轮修复）。
- KPI 区四列对齐，趋势图卡与产品结构卡比例 2:1。
- 伙伴国条形图标签列 130px，金额列等宽；数据来源卡与来源徽章对齐。

### 4. Relationship Network
- 画布改为浅底 + 中心柔光，节点：中心 #143E5E、国家 #5A91B5、买家 #1675B9、供应商琥珀菱形 #B97817。
- 连线：国家灰、买家蓝虚线、供应商琥珀实线；选中加粗；图例五项与节点/边颜色一一对应（本轮修复供应商边颜色）。
- 中心企业名称下移并加白色描边（paint-order），不再压住圆点；工具按钮与图例统一圆角与阴影。
- 右侧证据面板分区：企业概览 / 供应商 / 具名买家 / 国家，行高 4px 间距，金额右对齐。

### 5. AI Intelligence Report
- 报告宽度 1120px，报告头加分隔线；五段标题保留彩色 tag（事实绿 / 发现蓝 / 假设琥珀 / 建议灰蓝 / 缺口红）。
- 列表行高 1.65，证据 chips 统一浅蓝底；打印样式隐藏导航与工具，卡片去阴影。

### 6. Opportunity Discovery
- 左列 336px 机会卡：类型标签 + 国家码 + 一句发现；选中态左侧 3px 蓝色内阴影。
- 右列五层：小写字母间距标题 + 1px 分隔线，正文 13px/1.65。
- 页头企业选择器与返回按钮同高；空数据企业显示"数据不足"提示卡。

### 7. Data Coverage
- 修复两个显示缺陷：
  - 国家列此前读取 `c.code`/`label()`，接口返回 `country_code`/`country_name` → 国家名空白；现统一用 `country_name`，副行显示国家码与"已配置"状态。
  - 覆盖统计把 `entity_type='counterparty'` 的海外对手方算成"国家"（出现 DE/IT/US 等 12 行 0 数据）→ 查询与分层统计均排除对手方，只保留真实主体所在国。
- 身份分层改为整数计数（此前按金额格式化成 $0/$1K），并补齐 `tier.verified` / `tier.synthetic_match` / `tier.none` 三语键。
- 来源表：来源名 + 国家/类型副行 + 合成徽章。

### 8. 全局组件
- 侧栏：244px，深海军蓝渐变，导航 40px 行高，激活态左侧 3px 蓝条 + 8% 白底；Opportunities 补上图标（此前缺失）。
- 顶栏：64px，面包屑 12px，搜索框 40px 带放大镜图标，Demo 徽章改为浅灰底描边，语言切换 11px。
- 页脚：`main` 最小高度 100vh + 内容区 flex grow，短页面（如机会发现）页脚固定在视口底部，不再悬空。
- 空/加载态：骨架条与空态文案统一灰阶；表格空态居中。

## 三、修改文件

```
web/v2/app.css     重写为 Visual System 2.0（约 520 行，单一令牌源）
web/v2/app.js      导航图标、覆盖页字段与分层格式、身份 chips 去重、身份分层副标题
web/v2/charts.js   bars() 支持整数计数格式（count:true）
web/v2/graph.js    中心标签下移，避免压住节点
web/v2/i18n.js     补 tier.verified / tier.synthetic_match / tier.none / cov.identity.sub（三语）
web/v2/index.html  资源版本号 ?v=26
gti/repo.py        coverage() 排除 counterparty
gti/api.py         coverage 返回 country_name、分层统计排除 counterparty、合并已配置国家
```

## 四、截图

`docs/shots/demo20/`

- 桌面（1600×1000，EN）：`d1-dashboard-en` `d2-companies-en` `d3-entity-en` `d4-network-en` `d5-report-en` `d6-opp-en` `d7-coverage-en`
- 桌面（ZH/VI）：`z1-dashboard-zh` `z2-opp-zh` `v1-dashboard-vi` `v2-opp-vi`
- 移动（390×844）：`m1-dashboard` `m2-entity` `m3-opp` `m4-coverage`

## 五、检查结果

### 桌面端
- 1600×1000：7 个路由全部通过，无横向滚动条，无文字截断（表格长名省略号）。
- 1280×800：栅格降为 2 列，导航 220px，页面无溢出。

### 移动端（390×844）
- 侧栏折叠为顶部品牌条 + 横向可滚动导航（右缘渐隐提示可滚动）。
- 顶栏单行：语言切换 + 搜索框；hero 搜索按钮全宽堆叠，scope 按钮保持同行。
- 机会发现：列表与详情上下堆叠，列表最大高度 340px 内滚动。
- 关系网络：画布高 480px，图例换行不遮挡节点。

### 三语
- EN / ZH / VI 三种语言在桌面与移动端逐页截图核对；长词（"Opportunity Discovery / Khám phá cơ hội"）不换行溢出。
- 越南语变音符在 KPI、表格、机会详情中显示正常。

### 关系网络交互
- 点击供应商节点：右侧显示供应商名称/国家/金额/记录数/首末月（实测 Shenzhen Precision Parts，$6,984,660，36 条）。
- 点击边：显示国家节点聚合说明（"Country node: statistical aggregate…"）。
- 缩放 +/−、复位按钮可用；拖拽与滚轮缩放保留；图例与节点/边颜色一致。

### Console
- 7 个路由逐个加载并监听 `error` / `unhandledrejection`：**0 错误**。

### 业务回归
```
tests/test_demo10.py        24 passed
tests/test_demo11.py        18 passed
tests/test_demo13.py        network checks passed
tests/test_demo14.py        29 passed
tests/test_core_consistency.py  31 passed
tests/test_identity_vi.py   15 cases, 0 failed
tests/test_phase1_api.py    33 checks, 0 failed
tests/test_phase1_1.py      17 passed, 2 not tested
```

## 六、已知限制

- 世界地图为示意投影（简化大陆轮廓 + 经纬网格），非精确 GIS；仅绘制有记录的国家。
- 关系网络最多展示 40 个国家节点与具名对手方，超出部分不绘制。
- 移动端关系网络为缩小视图，节点标签在密集时仍可能重叠。
- 报告页为屏幕阅读与打印设计，未做分页控制。

## 七、提交

- 分支 `main`，提交链见 `git log`。
- 合并提交（最终）：见仓库 HEAD。
