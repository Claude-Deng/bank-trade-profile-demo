# GEI 6.1 — 产品品牌名称统一报告

日期：2026-12-06 · 基线：GTI 6.1（`33ade16`）· 本次仅改对外品牌，不改信息架构与业务功能。

## 一、修改文件清单

| 文件 | 修改内容 |
| --- | --- |
| `web/v2/index.html` | `<title>` → `GEI — Global Enterprise Intelligence`；Logo `GTI` → `GEI`；左侧版本 `GEI 6.1`；页脚默认文案 `GEI 6.1 · …`；meta description 改为 GEI 定位语；rail 副标题改用 `app.platform` |
| `web/v2/i18n.js` | `app.title` 三语加 `GEI — ` 前缀；`app.sub` 三语改为正式定位语；新增 `app.platform`（平台一句话）；`foot.note` 三语 `GTI 6.1` → `GEI 6.1` |
| `web/v2/profile.js` | 企业关系图谱中心节点文字 `GTI` → `GEI` |
| `web/v2/app.js` | 未改可见品牌（仅内部注释/存储键） |
| `README.md` | 顶部标题与介绍改为 GEI；补定位语与"GTI 为历史名称"说明 |
| `app.py` | FastAPI `title` → `GEI — Global Enterprise Intelligence`（`/docs` 可见） |
| `tests/test_brand_gei.py` | 新增 5 项品牌断言 |
| `docs/GEI_6.1_BRAND_REPORT.md` | 本报告 |

## 二、当前对外品牌检查结果（三语实测）

| 检查项 | 英文 | 中文 | 越南语 |
| --- | --- | --- | --- |
| 浏览器标题 | GEI — Global Enterprise Intelligence | 同左 | 同左 |
| 左侧 Logo | GEI | GEI | GEI |
| 左侧产品名 | GEI — Global Enterprise Intelligence | GEI — 全球企业情报 | GEI — Tình báo doanh nghiệp toàn cầu |
| 左侧平台说明 | A Global Enterprise Intelligence Platform. | 全球企业情报平台。 | Nền tảng tình báo doanh nghiệp toàn cầu. |
| 左侧版本 | GEI 6.1 | GEI 6.1 | GEI 6.1 |
| 页脚 | GEI 6.1 · synthetic dataset · for demonstration only | GEI 6.1 · 合成数据 · 仅用于演示 | GEI 6.1 · dữ liệu tổng hợp · chỉ để trình diễn |
| 图谱中心节点 | GEI | GEI | GEI |

自动化证据：`tests/test_brand_gei.py`（标题/Logo/版本/页脚/三语定位语/无旧品牌残留/兼容标识/API）。

## 三、保留的历史内部标识（未替换，保证兼容）

- localStorage：`gti.lang`、`gti.uid`、`gti.navopen`、`gti.recent`、`gti.watchlist` —— 保持原键，**未引入** `gei.*` 键，因此旧用户设置无需迁移即可继续生效。
- JS 全局对象：`window.GTIProfile`、`window.GTIViewer`、`window.GTI_API`（若存在）保留原名。
- 路由与 API：`#/…` 全部不变；`/v1/*`、`/api/*` 不变。
- 数据库：`demo.db` 表名、字段名、`schema_migrations` 迁移标识（`0001_core` … `0034_ip_titles_v2`）不变。
- Python 包与模块：`gti/`、`gti.api`、`gti.profile_api` 等不变；环境变量 `GTI_DB` 不变。
- 历史文档与版本记录：`docs/GTI_*.md`、`GTI_DEMO_*`、旧版 `web/v2.js`（legacy，未被 v2/index.html 引用）保留原名与原文，作为历史记录。
- CSS：`@keyframes gti-*` 与 `.gti-*` 选择器保留，避免无意义重命名引入回归。

## 四、测试结果

- `python -m pytest -q` → **300 passed**（原 295 + 5 项品牌测试）。
- 三语 ego 实测（1600×1000）：标题、Logo、产品名、平台说明、版本、页脚全部为 GEI；无 JS 报错；路由与 API 正常。
- GitHub Actions：见本次推送后的 `gti-ci` 运行结果。

## 五、6.1.1 收尾（本次）

- `meta description` 改为 `GEI — Global Enterprise Intelligence Platform. Discover companies, understand relationships, identify risks and reveal opportunities.`，不再出现旧品牌。
- 新增 Open Graph（`og:type/title/description/site_name`）与 Twitter Card（`twitter:card/title/description`），统一为 GEI。
- 内部注释：`app.js` 头 `GTI Demo 1.0` → `GEI 6.1`；`i18n.js` 头 `GTI 6.0` → `GEI 6.1`。
- `README.md` 重排：GEI 正式介绍 → 产品能力 → 当前状态与演示数据 → 快速开始 → 「历史版本（GTI，仅存档）」→ 附录（演示数据包与数据字典），历史 GTI 1.3 与 Agent notes 归入历史段。
- 测试：`test_brand_gei.py` 扩到 8 项（meta/OG/Twitter、文件头、README 顺序）；全量 **303 passed**。

## 六、说明

- 产品定位统一为 "A Global Enterprise Intelligence Platform." 及四句价值陈述；贸易数据仍是重要能力，但不再作为产品整体定位。
- 未做底层全面重命名，避免破坏 localStorage、路由、接口、数据库与测试引用。
