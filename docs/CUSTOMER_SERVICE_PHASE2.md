# 客户服务系统 第二阶段：真实账户、登录、需求与文件

本阶段在现有 GEI 项目内新增一套**真实账户与需求受理**能力，不改动企业情报展示与数据。所有客户服务数据存放在独立 SQLite 库，默认 `var/customer_service.db`，附件默认 `var/customer_uploads/`。

## 1. 本阶段完成内容

### 1.1 真实客户账户
- 字段：邮箱、密码（Argon2id 哈希）、联系人、公司名称、电话、国家/地区、账户状态、邮箱验证时间、创建/更新时间。
- 邮箱唯一；注册后状态为 `pending_verification`，验证后为 `active`；可停用（`disabled`）。
- 不再有演示账户、固定密码或可跳过登录的入口。开发环境的自动验证必须显式设置 `CS_DEV_AUTO_VERIFY=1`，生产环境不提供该开关。
- 个人资料可查看与修改（联系人、公司、电话、国家），修改需 CSRF 令牌。

### 1.2 登录与会话
- 登录：`POST /v1/portal/login`；退出：`POST /v1/portal/logout`；会话查询：`GET /v1/portal/session`。
- 会话 Cookie：`cs_session`，`HttpOnly`，`SameSite=Lax`，HTTPS 下自动 `Secure`；数据库只存 `token_hash`（HMAC-SHA256），不存明文令牌。
- 会话有效期默认 12 小时（`CS_SESSION_HOURS`）；退出即撤销服务端会话。
- CSRF：登录/会话响应返回 `csrf`，所有写操作必须带 `X-CSRF-Token`，缺失或错误返回 403。
- 防暴力：连续失败达 `CS_LOGIN_MAX_FAILS`（默认 5）后临时锁定 `CS_LOGIN_LOCK_MINUTES`（默认 15 分钟），记录 `cs_login_attempts` 与审计日志。

### 1.3 需求
- 两种类型：
  - `enterprise`：指定企业列表（名称必填、注册号可选、最多 200 家，支持粘贴批量导入）。
  - `industry`：国家/地区与行业必填，可选子行业、筛选条件。
- 数据维度：来自 GEI 真实表结构的 8 个模块（企业基本资料、股权与控制人、人员与团队、集团与关联企业、司法与法律事件、监管与处罚、知识产权、经营许可），支持按模块选择字段或整模块；服务端校验未知模块/字段。
- 需求字段：标题、用途、补充说明、期望交付日期、附件、查询范围、数据维度；提交前有摘要页。
- 编号：`GEI-YYYYMMDD-XXXXXX`；状态：`submitted`（提交后），后续预留 `processing` / `waiting_customer` / `completed` / `cancelled`。
- 原始提交内容不可改写；客户后续补充通过 `CS_REQUEST_EVENTS` 追加记录。

### 1.4 文件
- 私有目录存储，路径不对外暴露；下载必须登录且校验 `customer_id` 归属。
- 扩展名白名单（txt/csv/pdf/png/jpg/jpeg/doc/docx/xls/xlsx/ppt/pptx），并做文件头魔数校验，伪装的可执行文件返回 422。
- 大小上限 `CS_MAX_UPLOAD_MB`（默认 20MB），超限返回 413；文件名清洗、路径穿越防护、UUID 存储名、失败清理。

### 1.5 页面
- `#/register` 注册
- `#/login` 登录
- `#/verify?token=…` 邮箱验证
- `#/customer` 工作台（状态统计、最近需求、快速入口）
- `#/customer/requests/new` 五步创建需求（类型 → 范围 → 维度 → 补充与附件 → 摘要提交）
- `#/customer/requests` 我的需求（分页、状态）
- `#/customer/requests/{no}` 需求详情（范围、维度、附件上传/下载、补充说明、时间线）
- `#/account` 账户资料

## 2. 登录机制可复用性（结论）

第一阶段的门禁是**演示角色**（固定密码、内存会话），只适合做页面框架，不能满足真实账户要求。本阶段将其替换为独立的客户账户与会话体系：

- 认证原语可复用：Cookie 会话、CSRF、审计、角色判断。
- 不适合直接复用的部分：演示账号、明文/固定口令、内存会话、无邮箱验证。
- 当前实现已为内部员工与数据人员预留 `require_roles("admin" | "data" | "sys")`，下一阶段只需新增 `cs_staff` 与员工会话，不需要推翻现有客户认证。

## 3. 权限与隔离

- 所有客户接口都从服务端会话解析 `customer_id`，不信任前端传入的身份。
- 需求、附件查询一律带 `customer_id` 条件；跨客户访问返回 404。
- 未登录访问客户接口返回 401；写操作缺 CSRF 返回 403。
- 管理员/数据人员接口尚未开放，仅保留角色依赖；第三阶段实现时按“最小权限 + 服务端校验”扩展。

## 4. 数据库与配置

- 独立库：`CS_DB_PATH`（默认 `var/customer_service.db`），不写 `demo.db`。
- 迁移：`cs_schema_version` + 追加式 `MIGRATIONS`，`ensure_schema()` 幂等；重复执行不破坏数据。
- 配置：环境变量或 `.env`，示例见 `.env.example`；生产必须配置 `CS_SECRET_KEY`，否则启动即报错；生产未配置 SMTP 时注册返回 503，不静默创建不可验证账户。
- 备份：停止写入后复制 `var/customer_service.db` 与 `var/customer_uploads/` 即可；恢复时放回原路径并重启。

## 5. 邮件验证

- `CS_SMTP_*` 配置后发送验证邮件。传输方式以 `CS_SMTP_MODE` 为准：
  `starttls`（587，先 EHLO 再 STARTTLS）、`ssl`（465，隐式 TLS）、`none`（仅开发）。
  仅当 `CS_SMTP_MODE` 未设置时才读取旧变量：`CS_SMTP_TLS=starttls|true` 表示 STARTTLS，
  `CS_SMTP_SSL=true` 表示隐式 TLS；两者同时设置会直接报错。
  生产环境 `none` 或缺少主机/发件人时拒绝启动与注册，绝不静默降级为明文 SMTP。
- 未配置时：开发环境明确提示“邮件服务尚未配置”，并提供带过期时间的开发验证链接；生产环境直接拒绝注册（503）。
- 发送失败会落到 `verification=failed`，客户可在登录页重新发送；不会静默标记为成功。

## 6. 测试

`tests/test_customer_service.py` 共 27 项，全部通过：

- 账户：弱密码、确认不一致、待验证状态、重复邮箱、验证前禁止登录、验证激活、错误密码、HttpOnly Cookie、会话返回、退出撤销、资料更新与 CSRF、无演示账号。
- 隔离：未登录 401、跨客户需求 404、跨客户附件 404。
- 需求：目录来自真实字段、编号生成、范围持久化、未知维度 422、行业缺国家/行业 422、列表隔离、补充说明进入时间线、工作台统计。
- 文件：上传下载回环、伪装可执行 422、超限 413、跨客户下载 404。
- 回归：门户静态页 200、`/v1/entities/vn-core-01` 仍 200。

运行：

```powershell
$env:PYTHONPATH='D:\harnessspaces\bank_demo_data'
python -m pytest tests/test_customer_service.py -q
```

## 7. 下一阶段建议

1. 员工账户与角色（admin / data / sys），员工登录与审计。
2. 需求受理工作流：分配、状态流转、内部备注、交付物上传与客户确认。
3. 数据人员任务台：任务队列、原始资料归档、交付件校验。
4. 通知：站内通知 + 邮件（需求状态、交付完成）。
5. 运维：备份脚本、日志轮转、生产部署清单（HTTPS、反向代理、SMTP 健康检查）。

## 8. 明确未做

报价、支付、合同、自动采集/ETL、自动报告、完整内部工单系统、正式权限矩阵、Docker/Kubernetes。以上留待后续阶段。


## 部署前修复（2026-12-09）

### SMTP 配置优先级
1. `CS_SMTP_MODE=starttls|ssl|none`（推荐，语义明确）。
2. 未设置时回退旧变量：`CS_SMTP_TLS=starttls/true` → STARTTLS；`CS_SMTP_SSL=true` → SSL。
3. 非法值、两个旧变量冲突、生产环境 `none` 均直接报错（503/启动失败），不会降级为明文。

示例（587 + STARTTLS）：
```
CS_ENV=production
CS_PUBLIC_BASE_URL=https://portal.example.com
CS_COOKIE_SECURE=true
CS_SMTP_MODE=starttls
CS_SMTP_HOST=smtp.example.com
CS_SMTP_PORT=587
CS_SMTP_USER=noreply@example.com
CS_SMTP_PASSWORD=********
CS_SMTP_FROM=noreply@example.com
```

### 附件失败后的客户流程
1. 需求创建成功后，页面立即显示服务端返回的需求编号，并进入需求详情页。
2. 附件逐个上传；某个附件失败只标记该附件，需求本身仍为“已提交”。
3. 详情页列出失败附件，可重新选择并上传；已成功的附件服务端按 SHA-256 去重，不会重复。
4. 重新提交不会再次创建需求（前端保留已创建编号，后端需求不可重复创建）。
5. 服务端始终校验归属、类型、大小与私有存储，前端状态不作为安全依据。

### 退出登录
`POST /v1/portal/logout` 现在要求 `X-CSRF-Token`；缺失或错误返回 403，只有正确令牌才撤销当前会话并清 Cookie。


### 附件重试状态（刷新后仍准确）

- 服务端文件记录是“已上传”的唯一依据；浏览器只在 `localStorage` 的
  `gei_cs_pending:<需求编号>` 中保存尚未成功的文件名与大小。
- 每个附件独立结算：成功即从待传列表移除并持久化；失败保留，绝不在结束时无条件清空。
- 只有待传列表为空且服务端有文件时，页面才显示“全部附件已上传”。
- 刷新后：已上传文件以服务端为准继续显示；未上传文件仍以“待补传”提示，
  并明确告知原始选择无法恢复、需要重新选择（不会伪造为已上传）。
- 重试只上传选中的缺失文件；服务端按 `(request_id, customer_id, sha256)` 去重，
  重复选择相同内容不会产生第二条文件记录。
- 同一文件在选择/上传过程中有 in-flight 标记，重复点击不会重复提交。


### 附件身份与状态（按内容 SHA-256，2026-12-09 修订）

- 附件身份是文件内容的 SHA-256，不是文件名或大小。同名同大小但内容不同的两个文件是两份附件；
  内容相同的文件（即使文件名不同）是同一份，服务端按 `(request_id, customer_id, sha256)` 去重。
- 详情接口返回每个文件行的 `sha256`；浏览器的待传列表也只保存 `{name, size, sha256}`，
  两者按哈希匹配，文件名仅用于显示。
- 浏览器在上传前计算 SHA-256（WebCrypto）并先落盘待传列表，再逐个个别上传；每个文件独立结算，
  成功移除其哈希，失败保留，任何路径都不会无条件清空。
- 存储不可用/容量不足/数据损坏时，页面明确显示“无法确认是否全部上传”，并以服务端文件列表为准；
  这种状态下**不会**显示“全部附件已上传”。
- 刷新后：服务端已有文件按哈希继续显示为已上传；无哈希的旧记录显示“无法确认（缺少内容指纹）”，
  需要重新选择核对；原始文件选择无法恢复时会明确提示重新选择。
- 普通上传按钮、向导提交、失败重试共用同一 `uploadFiles()` 路径；逐个文件请求（接口仅接受单文件），
  按钮在请求期间禁用，同一哈希有 in-flight 去重，失败不会重复创建需求。
