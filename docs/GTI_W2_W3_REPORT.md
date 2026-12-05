# GTI W2 + W3 — 交付报告（Company Profile → Corporate Intelligence）

日期：2026-12-06
范围：W2（工商、股权、人员、集团、许可证）与 W3（司法案件、行政处罚、知识产权、企业关系图谱），以及 P4/P5 的自由演示打磨与全站点验。
基线：`7e7f072`（计划 v1.1）→ `7852c58`（W2）→ `5ac1ce4`（W3）→ 本次收尾提交。

---

## 一、交付内容

| 层 | 内容 | 位置 |
|---|---|---|
| 数据（W2） | 7 张表：`entity_registration`、`entity_reg_changes`、`persons`、`shareholders`、`officers`、`group_members`、`licenses` | `gti/migrations/0022_w2_profile.py` |
| 数据（W3） | 5 张表：`legal_cases`、`case_parties`、`penalties`、`ip_assets`、`entity_relations` | `gti/migrations/0023_w3_profile.py` |
| 生成器 | 确定性工商/人员/集团/许可证（`gen_w2.py`）与案件/处罚/知产/关系边（`gen_w3.py`） | `gti/`、`scripts/` |
| 接口 | 12 个：registration / shareholders / officers / group / licenses / persons / groups / search / legal-cases / penalties / ip-assets / corporate-graph | `gti/profile_api.py` |
| 页面 | 企业页 7 页签 + 抽屉 + 人员页 + 集团页 | `web/v2/profile.js`、`app.js` |
| 全局 | 顶部搜索统一（实体/人员/集团三类） | `web/v2/app.js`、`gti/profile_api.search` |
| 测试 | `test_w2_profile.py` 12、`test_w3_profile.py` 10，全量 19 套件 | `tests/` |

## 二、数据规模（demo.db）

- 企业 1,138（越南 808 / 中国 300 / 其他 30 个对手方）
- 工商登记 1,108、变更 6,609、股东 4,419、高管 5,504、人员 3,500、集团 123 组、成员 2,679、许可证 2,042
- 司法案件 724（当事人 1,448 行）、行政处罚 270、知识产权 3,292、企业关系边 6,782
- CORE 八家均有：固定案件（CORE01 原告知识产权、CORE04 被告买卖合同、CORE07 被告运输合同）、4 类许可证、5–8 件知产、所属集团

## 三、页面结构

企业页 7 页签：**概览 · 工商与股权 · 人员与集团 · 风险与事件 · 资质与知产 · 关系图谱 · 贸易与市场**

- 概览：8 格 KPI（出口/进口/市场数/风险事件/注册资本/股东/主要人员/资质与知产）+ 风险摘要 + 最近动态 + 主要市场
- 工商与股权：登记信息、变更历史、控制结构、股东表（点击打开抽屉）
- 人员与集团：高管/法人/股东任职、集团归属（点击进集团页 / 人员页）
- 风险与事件：事件时间线（分类筛选）+ 司法案件表 + 行政处罚表
- 资质与知产：许可证表 + 知识产权表（按类型过滤）
- 关系图谱：股东/子公司/高管三色关系图，节点可点击跳转，可切到贸易关系图
- 贸易与市场：原 4.8 的贸易 KPI、趋势、产品、伙伴、数据来源

## 四、P4 自由演示打磨

| 项 | 状态 |
|---|---|
| 实体 → 人员页 → 任职公司 → 实体 | 可跳转 |
| 实体 → 集团页 → 成员企业 → 实体 | 可跳转 |
| 股东/许可证行 → 抽屉 | 可用 |
| 图谱节点 → 实体页 | 可用 |
| 顶部搜索（实体/人员/集团） | 可用，前缀优先 |
| 空态（无贸易 CORE08） | 显示"暂无关系数据" |
| 404（未知 uid / person / group） | 显示未找到 |

## 五、P5 全站点验

- 19 套件全过（含 W2/W3 新套件）。
- 企业页 7 页签 × 中/英/越 三语实测通过；语言切换改为重载页面（保留 hash），`window.STATE` 与 `profile.js` 的 `T()` 已对齐。
- 资源版本统一 `?v=101`，修复此前 `?v=9x` 未替换导致的旧缓存问题。
- 控制台：企业页 7 页签切换、抽屉、图谱节点点击均无报错。

## 六、已知限制（诚实清单）

1. 全部为合成数据（`provenance=synthetic`），不可用于真实授信判断。
2. 案件/处罚为剧本化数据：26% 企业有案件，类型与金额按行业与规模生成，不代表真实司法记录。
3. 集团结构为构造关系（parent/subsidiary/affiliate），非工商登记的实际控制链。
4. 图谱仅展示一层关系（股东/子公司/高管），未做多跳展开；标签超长会截断。
5. 买家证据仍仅来自提单，覆盖率不足的市场只提示"缺买家证据"。
6. 越南企业英文名为音译（`legacy_unverified`/`transliterated`），CORE 为 `demo_curated`。

## 七、运行

```bash
cd D:\harnessspaces\bank_demo_data
python -m uvicorn app:app --host 127.0.0.1 --port 8000
# 打开 http://127.0.0.1:8000/v2/  （根路径已 307 到 /v2/，旧版在 /legacy）
```

重建数据（可重复执行）：

```bash
python scripts/gen_w2.py
python scripts/gen_w3.py
```

## 八、下一步（若继续）

1. 图谱多跳展开与路径高亮（供应链/股权穿透）。
2. 案件与贸易联动（涉诉企业的订单/市场变化）。
3. 集团视角聚合页（成员贸易合计、风险合计）。
4. 真实数据接入时的字段映射与 provenance 校验。
