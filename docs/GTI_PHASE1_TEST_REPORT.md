# GTI AI V2.0 — Phase 1 测试报告

**执行日期**：2026-12-05
**被测版本**：`main` @ 工作区（V1 demo + V2 增量，Phase 1 修复后）
**环境**：Windows 11 · Python 3.13 · SQLite 3 · FastAPI 0.115+ / uvicorn · 服务 `http://127.0.0.1:8000`
**被测数据库**：`D:\harnessspaces\bank_demo_data\demo.db`（10.85 MB，合成数据）
**测试方式**：真实启动服务 + HTTP 调用；身份识别直接调用读模型；两项测试均有可重跑脚本。

| 脚本 | 覆盖 | 用例数 | 结果 |
|---|---|---|---|
| `tests/test_phase1_api.py` | V1 兼容 + V2 接口 + 错误路径 | 33 | **33 PASS / 0 FAIL** |
| `tests/test_identity_vi.py` | 越南身份识别十类 + 归一化 + 跨国隔离 | 14 | **14 PASS / 0 FAIL** |

复现命令：

```powershell
cd D:\harnessspaces\bank_demo_data
python -m uvicorn app:app --host 127.0.0.1 --port 8000
python tests/test_phase1_api.py
python tests/test_identity_vi.py
```

---

## 1. 数据库迁移验证

| 用例 | 命令 | 预期 | 结果 |
|---|---|---|---|
| 全新空库初始化 | `GTI_DB=...\fresh.db python scripts/migrate.py` | 依次应用 0000/0001/0002 | **PASS**（3 条迁移，无报错） |
| 迁移后状态 | `python scripts/migrate.py --status` | 三条 applied | **PASS** |
| 现有库补迁移 | `python scripts/migrate.py`（demo.db） | 自动备份后应用缺失的 0000 | **PASS**（备份 10.85 MB） |
| 重复执行（幂等） | 再次 `migrate.py` | `database is up to date (3 migrations)` | **PASS**（两库均如此） |
| 空库不产生空备份 | 全新库执行 | backups 目录不新增文件 | **PASS**（修复前曾产生 12,288 字节空文件） |
| 结构一致性 | 对比 fresh.db 与 demo.db | 表/视图/索引/列完全一致 | **PASS**（16 表、10 视图、6 索引、entities 24 列、trade_records 20 列） |

## 2. API 测试（33 项，全部 PASS）

### 2.1 V1 兼容（`/api/*`）

| # | 用例 | 结果 |
|---|---|---|
| 1 | `GET /api/meta` 只报 CN 数据集（300 家 / 30,122 条） | PASS |
| 2 | `GET /api/resolve?q=长江` 命中 E0004 | PASS |
| 3 | `GET /api/entity/E0004` 画像含 `profile.total_12m` | PASS |
| 4 | `GET /api/entity/E0071` 返回 `no_data` 标记 | PASS |
| 5 | `GET /api/entities` 名录 300 家、每页 25 | PASS |
| 6 | `GET /api/peers/E0004` 同组 ≥4 家 | PASS |
| 7 | `GET /api/hypotheses/E0004` ≥3 条候选原因 | PASS |
| 8 | `GET /api/drilldown/E0004?month=2026-08` 有明细 | PASS |
| 9 | `GET /api/shipments/E0004` 有提单 | PASS |
| 10 | `GET /api/entity/vn-0001` 拒绝（V2 主体） | PASS 404 |
| 11 | `GET /api/peers/vn-0001` 拒绝 | PASS 404 |

### 2.2 V2 国家感知（`/v1/*`）

| # | 用例 | 结果 |
|---|---|---|
| 12 | `GET /v1/meta` 1100 主体 | PASS |
| 13 | `GET /v1/countries` 默认仅 enabled（CN/VN） | PASS |
| 14 | `GET /v1/countries?enabled_only=false` 返回 7 国 | PASS |
| 15 | `GET /v1/countries/VN` vi / VND / Asia/Ho_Chi_Minh | PASS |
| 16 | `GET /v1/countries/MY` 200 但 `enabled=false` | PASS |
| 17 | `GET /v1/countries/XX` 未知国家 | PASS 404 |
| 18 | `GET /v1/countries/TH` 200 但未启用 | PASS |
| 19 | `GET /v1/coverage` 两个国家条目 | PASS |
| 20 | `GET /v1/coverage?country=VN` 800 主体 / 560 有贸易 | PASS |
| 21 | `GET /v1/coverage?country=ZZ` | PASS 404 |
| 22 | 用 MST 搜索 → `verified_exact` 且唯一命中 | PASS |
| 23 | 同一 MST 限定 `country=CN` → 无串号 | PASS |
| 24 | 带声调名称搜索有结果 | PASS |
| 25 | 去声调名称搜索有结果 | PASS |
| 26 | 两种写法排序到同一主体 | PASS |
| 27 | 空查询 `q=` 被拒 | PASS 422 |
| 28 | 不存在的名称 → 0 结果 | PASS |
| 29 | 用 CN USCC 限定 `country=VN` 搜索 → 0 | PASS |
| 30 | `GET /v1/entities/vn-0001` 覆盖 36 个月 | PASS |
| 31 | `GET /v1/entities/nope` | PASS 404 |
| 32 | `GET /v1/fx?base=USD&quote=VND` 36 期 | PASS |
| 33 | `GET /v1/fx?base=XXX` | PASS 404 |

## 3. 越南企业身份识别（14 项，全部 PASS）

| # | 用例 | 期望档位 | 实际 |
|---|---|---|---|
| 0 | `Đặng Văn Đông` → `dang van dong` | 归一化正确 | PASS |
| 1 | `Công ty TNHH May mặc Hà Nội`（带声调） | high_confidence | PASS（vn-0179） |
| 2 | `cong ty tnhh may mac ha noi`（无声调） | 同一主体 | PASS（vn-0179） |
| 3 | `May mặc Hà Nội`（去法人形式） | 同一主体 | PASS（vn-0179） |
| 4 | `Hà Nội Garment Co., Ltd`（英文名） | 同一主体 | PASS（vn-0179） |
| 5 | `Hà Nội Garment`（简称） | 候选 | PASS（high_confidence） |
| 6 | MST `9772327883` | verified_exact | PASS（vn-0001，证据 type=MST） |
| 7 | `May mặc Hà`（相似名） | 多个候选、互不合并、无 verified | PASS（7 命中 / 7 uid） |
| 8 | 同名不同 MST（`Cao su An Bình`） | 分开、各自 MST | PASS（7 uid / 7 MST） |
| 9 | 同一企业中/英名称 | 同一 uid | PASS（vn-0179） |
| 10 | 不存在的公司 | 空结果 | PASS |
| 11a | CN USCC 在 VN 查询 | 0 结果 | PASS |
| 11b | VN MST 在 CN 查询 | 0 结果 | PASS |
| 12 | 名称搜索永不出 `verified_exact` | 0 例 | PASS |

## 4. 国家配置验证

| 检查项 | 期望 | 结果 |
|---|---|---|
| 默认国家 | VN | PASS（`default_country()`） |
| VN 语言/币种/时区 | vi / VND / Asia/Ho_Chi_Minh | PASS |
| MY 币种 | MYR | PASS |
| MY 启用状态 | false，且 `data_status="no data connected"` | PASS |
| 未启用国家查询限制 | `/v1/coverage?country=MY` → 404 | PASS |
| 未启用国家配置可读 | `/v1/countries/MY` → 200 | PASS |
| 配置校验 | 缺字段/非法币种启动即失败 | PASS（`CountryConfigError`） |

## 5. V1 前端兼容（手工验收，1600×1000）

| 步骤 | 结果 |
|---|---|
| 打开首页（默认中文） | PASS，六卡 + 候选原因正常 |
| 搜索"长江精密"→ 选中 | PASS，显示长江精密制造有限公司 |
| 同组对比 tab | PASS，25 行、本企业高亮 |
| 浏览全部企业 | PASS，300 家、12 页、提示"共 300 家" |
| 语言切换（中/EN/VI） | PASS，仅文案变化，数据不变 |
| `/api/meta` 页面内取值 | PASS：300 家 / 30,122 条 / 2,625 提单 |

## 6. 已知未覆盖（NOT TESTED）

| 项 | 原因 |
|---|---|
| 真实越南数据接入 | 本阶段无真实数据源，全部合成 |
| 名称相似度阈值在真实语料上的准确率 | 需人工标注集，Phase 1 无样本 |
| 并发/大规模性能 | 用户明确 Phase 1 不做压测 |
| 多租户与鉴权 | 设计预留，未实现 |
| 越南语母语文案审校 | 用户确认演示阶段暂不审校 |
| ERN 与 MST 分列的完整场景 | 演示数据仅 44/800 家分列 |

## 7. 结论

- 迁移双路径（全新库 / 现有库）均通过，幂等且结构一致。
- 33 项接口用例、14 项身份用例全部 PASS，包含错误路径与跨国家隔离。
- V1 功能与页面未受影响，V2 数据不进入 V1 口径。
- 未发现新的 P0；剩余 P1 均已修复并有对应用例；P2 详见 `GTI_PHASE1_ISSUES.md`。
