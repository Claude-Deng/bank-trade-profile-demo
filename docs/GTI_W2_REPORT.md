# GTI W2 — 企业画像数据层与七页签（P1 + P2）

基线：`ccc3d1f`（W1 事件层）。本轮完成 P1（数据）与 P2（接口 + 页面）。

## 1. 交付内容

| 层 | 文件 | 说明 |
|---|---|---|
| 迁移 | `gti/migrations/0022_w2_profile.py` | 7 张表：`entity_registration`、`entity_reg_changes`、`persons`、`shareholders`、`officers`、`group_members`、`licenses` |
| 生成 | `gti/gen_w2.py` + `scripts/gen_w2.py` | 确定性生成（`_h(seed)`），逐国汇率换算，可重复执行 |
| 接口 | `gti/profile_api.py` | 8 个端点，统一分页与 `counts/sources` 结构 |
| 前端 | `web/v2/profile.js` | 六页签（概览 / 工商与股权 / 人员与集团 / 风险与事件 / 资质与知产 / 贸易与市场）、股东与许可证抽屉、人员页与集团页跳转 |
| 页面 | `web/v2/app.js` | 新增 `#/person/{uid}`、`#/group/{gid}` 路由与渲染 |
| 文案 | `web/v2/i18n.js` | 三语 68 键（`tab.*`、`reg.*`、`sh.*`、`off.*`、`grp.*`、`lic.*`、`person.*`、`ov.*`） |

## 2. 数据规模

| 表 | 行数 |
|---|---|
| `entity_registration` | 1,108 |
| `entity_reg_changes` | 6,609 |
| `persons` | 3,500 |
| `shareholders` | 4,419 |
| `officers` | 5,504 |
| `group_members` | 2,679（123 组，含 3 个核心集团） |
| `licenses` | 2,042 |

关键约束：每家企业股权合计 100%（0 家偏差 > 0.6pp）；无自持；每家企业恰好 1 名法定代表人；8 家 CORE 全部落在集团内且有法定代表人；许可证状态按到期日推导（984 张过期）。

## 3. 接口

```
GET /v1/entities/{uid}/registration
GET /v1/entities/{uid}/shareholders?page=&size=&sort=
GET /v1/entities/{uid}/officers?role=
GET /v1/entities/{uid}/group
GET /v1/entities/{uid}/licenses?type=
GET /v1/persons/{person_uid}
GET /v1/groups/{group_id}
GET /v1/search?q=&limit=
```

统一返回 `{items,total,page,size,counts,sources}`；实体不存在返回 404。

## 4. 测试

- `scripts/data_quality_w2.py`：**20/20** 通过（股权合计、自持、法代唯一、集团解析、许可证状态语义等）。
- `tests/test_w2_profile.py`：**12/12** 通过（8 接口、分页、计数一致、404、集团页一致性）。
- 全量回归：见 `scripts/run_tests.ps1`。

## 5. 已知限制（进入 W3 前）

1. 人员 `bio` 为模板句，不含履历明细；
2. 股东仅两级（自然人或企业直持），无穿透计算；
3. 集团为人工构造的三组，未从股权反推；
4. 许可证仅 7 类，知识产权（专利/商标/软著）待 W3；
5. 页签内图表未做（W2 只做表格与抽屉）。
