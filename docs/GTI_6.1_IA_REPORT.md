# GTI 6.1 — 企业中心化信息架构重构报告

生成时间：2026-12-06 · 本报告随 6.1 功能提交一起入库（提交号见文末）

## 1. 修改概况

- 信息架构由"贸易仪表盘 + 企业页七页签"改为**以企业为中心的七项一级导航**：
  全球情报总览 / 企业情报（4 个二级）/ 企业关系网络 / 风险与合规（5 个二级）/
  AI 情报分析 / 监控中心（4 个二级）/ 数据覆盖。
- 企业档案由 7 个页签拆并重组为 **8 个分类**：企业基本资料、股权与控制人、管理团队、
  集团与关联企业、司法与合规、知识产权、经营许可、经营与贸易情报。
- 贸易能力下沉为「企业情报 → 经营与贸易」下的**七个三级模块**，原贸易页面的数据、
  图表、筛选与分析逻辑全部保留。
- 新增三组跨企业 API（人员、集团、风险、贸易），前端新增 5 个独立页面。
- 所有改动均基于既有表、既有接口与既有前端组件；未重建数据库、未删除任何模拟数据或测试。

## 2. 新旧导航映射

| 旧 | 新 |
| --- | --- |
| Global Dashboard (#/) | 全球情报总览 (#/) |
| Company Intelligence (#/companies) | 企业情报 → 企业查询 (#/enterprises) |
| Company Profile（企业页七页签） | 企业档案（动态路由 #/entity/{uid}/{tab}，8 分类） |
| Registration & Ownership | 企业基本资料 + 股权与控制人 |
| People & Group | 管理团队 + 集团与关联企业 + 人员查询 (#/people) + 集团查询 (#/groups) |
| Risk & Events | 司法与合规（企业内）+ 风险与合规（全局，#/risk/*） |
| Licences & IP | 知识产权 + 经营许可 |
| Trade & Markets | 经营与贸易情报（企业内）+ 经营与贸易（全局七模块，#/trade/*） |
| Report / Opportunities | AI 情报分析 (#/advisor) |
| Watchlist | 监控中心 → 我的关注 (#/monitor/watchlist) |
| Data Coverage | 数据覆盖 (#/coverage) |

## 3. 企业档案分类调整

身份区保留（名称/英文名/国家/行业/成立/注册号/可信度/UID）；核心指标保留（出口、进口、
有数据月份、伙伴国家）并增加第二排（注册资本、股东数、高管数、资质数）。
八个分类独立 pane、独立 tab、可深链、刷新后保持：`#/entity/vn-core-01/ownership` 等。
股权与控制人、知识产权、经营许可三处拆分后各自有独立数据源与计数（5 / 7 / 5）。

## 4. 资产保留证据

- 数据：`demo.db` 未重建；迁移新增 0034（IP 标题回填）仅 UPDATE `ip_assets.title`，行数 3,292 不变。
- 接口：原有 `/v1/*`、`/api/*` 全部保留；新增 `/v1/persons`、`/v1/groups`、
  `/v1/risk/*`（overview / events / legal-cases / penalties / relationships）、
  `/v1/trade/*`（overview / records / products / partners / buyers / suppliers / markets / trends）。
- 前端：chart/graph/map/kpi 组件复用；企业页 8 个 pane 复用原渲染函数（registrationPane 拆为
  profilePane + ownershipPane，licences/IP 拆分）。
- 测试：既有 287 项全部保留并通过，新增 8 项 IA 测试。

## 5. 修改文件清单

新增：
- `gti/directory_api.py`（人员/集团目录）
- `gti/risk_api.py`（风险总览与四类子页）
- `gti/trade_api.py`（贸易七模块）
- `gti/migrations/0034_ip_titles_v2.py`（IP 标题可读化）
- `tests/test_ia_61.py`（8 项 IA 断言）

修改：
- `web/v2/app.js`（NAV 树、路由、renderPeople/Groups/Trade/Risk/Monitor/Advisor、KPI 工具）
- `web/v2/profile.js`（8 pane、applyTab 深链、股权/团队/集团拆分）
- `web/v2/i18n.js`（+116 键 × 3 语言，追加于各语言块尾部以覆盖旧键）
- `web/v2/app.css`（导航三级缩进、subtabs、rowlink、.kpis 网格）
- `web/v2/index.html`（资源版本 ?v=143）
- `app.py`（注册三个 router）

## 6. 路由变更与兼容

- 新增：`#/enterprises`、`#/people`、`#/groups`、`#/trade/{overview|records|products|partners|buyers|markets|trends}`、
  `#/risk/{overview|legal|regulatory|business|relation}`、`#/monitor/{watchlist|updates|alerts|changes}`、
  `#/advisor`、`#/entity/{uid}/{8 tabs}`。
- 兼容：`#/companies → #/enterprises`、`#/watchlist → #/monitor/watchlist`、
  `#/report/{uid}`、`#/opportunities/{uid}` 仍可打开（映射到 AI 情报分析页），前进后退正常。
- 未处理：企业页内的"关系图谱"页签已移入「集团与关联企业」的入口链接，原 `tab-graph`
  DOM 保留但不在 8 个 tab 内（全局 `#/network/{uid}` 仍独立可用）。

## 7. 测试结果

- `python -m pytest -q` → **295 passed**（287 既有 + 8 新增）。
- 新增 `tests/test_ia_61.py`：七项一级导航与二级结构、8 个 pane 顺序、旧路由映射、
  人员/集团/风险端点、贸易七端点与方向归一化、风险三类聚合、i18n 三语键、企业深链。
- ego 实测（1600×1100）：7 个一级菜单正确；企业情报/风险/监控二级展开正确；
  企业页 8 个页签；`/trade/7` 与 `/risk/5` 与 `/monitor/4` 子页均渲染数据（rows > 0）；
  旧路由 `#/companies`、`#/watchlist`、`#/report/{uid}` 正常。
- GitHub Actions：`gti-ci` 在 6.1 主提交（f9b450b）上绿；本轮 UI 文案/监控接口的补充提交推送后再次验证。

## 8. 未完成事项

1. 关系图谱在企业页内不再独占页签，仅通过「集团与关联企业」链接进入全局图谱（有意取舍）。
2. 企业档案的「核心指标」第二排为标签页级别的汇总视图，未做成可下钻卡片。
3. 监控中心的预警/变化为"基于历史事件的汇总"，不是实时推送（页面已声明）。
4. 覆盖页维度未按八类数据重做（仍为四维 + 身份分档），列为后续项。

## 9. 提交与验收状态

- 本次提交：见 `git log -1`（提交信息 `feat(gti-6.1): enterprise-centric information architecture`）。
- Actions：推送后观察，绿/红结果将在对话中报告；本地全量测试 295 passed。
