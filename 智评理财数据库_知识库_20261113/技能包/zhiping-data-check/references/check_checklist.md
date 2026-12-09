# 检查 Skill 速查清单

> **用途**：zhiping-data-check skill 加载时的快速参考。运行时具体值以 `{KB_ROOT}/scripts/check_rules/` 运行时注册表为准。
> **路径基准**：本清单中"路径列"相对 `{KB_ROOT}/`。

---

## 1. 检查规则（数量与编号以运行时 `check_rules.list_rules()` 为准，禁止手写）

实现于 `{KB_ROOT}/scripts/check_rules/`。**模块数、规则总数与编号一律以运行时 `check_rules.list_rules()` 与目录实测为准，禁止手写**。

### 1.1 规则模块分布（快照，现行以运行时注册表为准）

| 模块 | 规则编号（快照） |
|---|---|
| `field_constraint_rules.py` | R001, R005, R012, `R_UNQ_NET_DIMENSION`, `R_UNQ_NET_COMPOSITE` |
| `value_range_rules.py` | R002, R011 |
| `format_rules.py` | R003, R004 |
| `completeness_rules.py` | R006, R007 |
| `consistency_rules.py` | R008, R009, R010 |
| `compliance_rules.py` | R013, R014, R015, R016, R017 |
| `yield_sufficiency_rule.py` | R018 |
| `additional_rules.py` | R019, R020, R021, R022, R087, R088 |
| `business_logic_rules.py` | R023, R024, R078, R093, R099 |
| `data_conflict_rules.py` | R025, R026 |
| `raising_type_rule.py` | R027 |
| `maturity_consistency_rule.py` | R028 |
| `issue_date_rules.py` | R029 |
| `shelf_and_distributor_rules.py` | R030-R065, R069-R075, R086, R091, R100 |
| `benchmark_rules.py` | R076, R077, R085, R089, R090 |
| `initial_share_rule.py` | R079 |
| `export_governance_rules.py` | R080, R081, R082, R083, R084, R095 |
| `new_share_rule.py` | R092, R094 |
| `temporal_consistency_rules.py` | R096, R097, R098 |
| `floating_fee_rules.py` | R102, R103, R104, R105, R106 |
| `specified_product_rules.py` | R107 |
| `non_standard_asset_rules.py` | `R_NON_001`~`R_NON_008` |
| `daily_evaluation_rules.py` | `R_DE_BEAT_RATE_RANGE`, `R_DE_BEAT_RATE_TYPE`, `R_DE_COLUMN_ORDER` |
| `base_rule.py` | （基类，不含规则） |

> **主编号段缺号**：R066-R068（历史预留、未注册）。`R018` 已由 **v2.6.0 恢复启用**（见上表 `yield_sufficiency_rule.py`）。新增主编号**从运行时注册表当前可用编号起**，勿在本文件写死。
>
> ⚠️ 上表为**快照**，仅用于快速定位模块；规则新增/停用/改编号后本表可能滞后，**判断现行规则一律以运行时注册表为准**。

### 1.2 规则注册机制

- 注册表：`{KB_ROOT}/scripts/check_rules/__init__.py::RULE_REGISTRY`
- 基类：`{KB_ROOT}/scripts/check_rules/base_rule.py`（`AnomalyRecord`/`CheckResult`/`CheckContext`/`CheckReport`）
- 编写新规则：继承 `base_rule.BaseRule`，在 `__init__.py` 中 `register(MyRule())`

---

## 2. 异常三级分级

| 等级 | 判定 | 处置 |
|---|---|---|
| **critical**（严重） | 阻断交付 | 必须闭环：修正→复检→结论 |
| **medium**（中等） | 告警 | 记录并纳入结论 |
| **minor**（轻微） | 记录 | 记录即可 |

**所有 severity 取值**：`('critical', 'medium', 'minor', 'low')`，未识别的 severity 归入 'minor' 兜底。

---

## 3. 三态判定（关键概念）

`run_data_check()` 对 `applicable_fields` 全部不在 df 列中的规则标记 `is_skipped=True` 并显示"不适用"。

| 状态 | 含义 |
|---|---|
| **不适用** | 规则注册表中有但未执行（字段不匹配） |
| **通过** | 规则执行了且无异常 |
| **未通过** | 规则执行了且有异常 |

> **AI 必须区分三态**，"不适用"≠"通过"。检查报告中要明确标注。

---

## 4. 豁免名单机制（v1.1 新增）

### 4.1 全局生效

豁免名单机制在检查引擎公共入口（`run_data_check()` Step 4.5）执行，**对所有业务主题自动生效**——基础信息、净值、货架、存续规模、底层资产、申赎、指标计算等任何主题的检查，只要规则发现异常且该规则配置了豁免名单，即自动应用豁免并调整判定结果。

### 4.2 存储与字段

- Excel 格式：`{KB_ROOT}/4、已有数据检查/豁免名单/{规则ID}_豁免名单.xlsx`
- 标准字段：产品ID、子产品ID、登记编码、发行机构销售代码
- 两个 Sheet："豁免名单"（+ 添加时间/操作人员/备注）与"维护记录"（版本控制）

### 4.3 判定逻辑

1. 规则发现异常 → 按需加载对应规则豁免名单（无豁免名单则跳过）
2. 仅统计当前导出数据中实际存在的豁免产品（豁免名单 ∩ 当前导出数据）
3. 排除豁免产品后剩余异常为 0 → 该规则判定通过；仍有异常 → 保留非豁免异常数据
4. 无论结果如何，只要应用了豁免名单，报告必须提示"排除了X个豁免名单中的产品后得到此结果"

### 4.4 报告输出

- **主报告**：异常章节"豁免名单应用情况"小节 + 附录状态标注
- **附表**：同步输出"豁免_{规则ID}_{规则名}"Sheet（仅含当前导出数据中实际存在的豁免产品，完整4字段）

### 4.5 初始配置

豁免名单以 `{KB_ROOT}/4、已有数据检查/豁免名单/` 目录实测为准（加载逻辑见 `{KB_ROOT}/scripts/check_exemption.py`），不在本文件硬编码具体规则与产品。

### 4.6 动态维护 API

| 函数 | 用途 |
|---|---|
| `add_exemption` | 新增豁免记录 |
| `update_exemption` | 修改豁免记录 |
| `delete_exemption` | 删除豁免记录 |
| `query_products_by_register_code` | 通过登记编码从 `lh_dc_wealth_sub_product` 查询补充完整产品信息（一个登记编码可对应多个子产品/销售代码，需完整补充） |

实现于 `{KB_ROOT}/scripts/check_exemption.py`。

---

## 5. 数据缺陷修正边界

| 规则 | 类型 | 是否需授权 |
|---|---|---|
| **R025/R026** | 底层数据自动修正（写库） | **是**——执行前需确认授权 |
| 其他规则异常 | 记录 | 否——只记录，不改库 |

**R025/R026 实现**：`{KB_ROOT}/scripts/data_corrector.py`

### 5.1 修正后处置（强制）

- 修正后必须复检，并在检查报告中记录修正记录
- 保留修正清单文件 `{export_name}_修正清单_{timestamp}.xlsx`
- 命中豁免名单的产品不参与自动修正，不进入修正清单
- 新增/更新契约测试冻结行为：`{KB_ROOT}/tests/test_cXXX_*.py`

---

## 6. 输出路径与文件命名（权威）

实现于 `{KB_ROOT}/scripts/path_manager.py`（规范 37/38/39），禁止手写拼接路径。

| 文件类型 | 命名格式 |
|---|---|
| 汇总检查报告 | `{export_name}_检查_{timestamp}.md` |
| 检查附表 | `{export_name}_检查附表_{timestamp}.xlsx` |
| 修正清单 | `{export_name}_修正清单_{timestamp}.xlsx` |
| 分项检查报告 | `{export_name}_{sheet_name}_{timestamp}.md` |

> 检查报告与数据文件**必须同一文件夹**，禁止放到独立子目录。

---

## 7. 数据完整性校验 IC-1~IC-5（联动）

导出阶段（`zhiping-data-export` skill）已应用的数据完整性校验，独立检查时仍需关注：

| 编号 | 检查项 | 说明 |
|---|---|---|
| IC-1 | 存续过滤校验 | 待查产品 SQL 是否应用 `survival_type` |
| IC-2 | 去重键校验 | 唯一性字段组合是否合理 |
| IC-3 | 字段命名校验 | 列名中文化、空值填充是否符合白名单 |
| IC-4 | 关键字段非空校验 | 必填字段是否有空值 |
| IC-5 | 表头元数据校验 | 必填表头是否存在 |

实现于 `{KB_ROOT}/scripts/data_integrity_checker.py`，由 `{KB_ROOT}/scripts/data_check_analyzer.py` 自动调用。

---

## 8. 唯一性检查

实现于 `{KB_ROOT}/scripts/uniqueness_checker.py`。

唯一性检查字段组合与统计日期类型的可选项以 `{KB_ROOT}/scripts/confirmation_checklist.py` 为准；按"时点 / 区间"日期类型执行。

---

## 9. 修正后复检闭环（强制）

```
critical 异常 → 进入修正流程
  ├─ 数据缺陷（R025/R026）→ 确认授权 → data_corrector.py 自动修正 → 复检
  ├─ 规则误报/过时断言 → 修正 check_rules → 补契约测试
  └─ 代码缺陷（字段映射/字典翻译）→ 修正主题导出代码 → 重导 → 复检
                ↓
         复检通过 → 更新结论 → 检查报告落盘
```

---

## 10. 检查报告关键字段（CheckReport）

| 字段 | 含义 |
|---|---|
| `report_path` | Markdown 主报告路径 |
| `appendix_paths` | Excel 附表路径列表 |
| `compliance_results` | 合规性检查结果（category='compliance'） |
| `anomaly_results` | 异常检查结果（category != 'compliance'） |
| `field_quality_results` | 字段质量分析结果 |
| `summary['rules_passed']` | 通过规则数 |
| `summary['rules_failed']` | 未通过规则数 |
| `summary['executed_rule_ids']` | 实际执行规则 ID 集合（区分"不适用"） |
| `summary['planned_rule_ids']` | 计划执行规则 ID 集合 |

---

## 11. AI 执行前自查清单

- [ ] 已确认场景为"独立检查"（不重新导出）
- [ ] 已读取 §0 前置条件（skill_index.md 必读清单）
- [ ] 已查阅 `{KB_ROOT}/4、已有数据检查/AI数据检查执行流程指南.md`
- [ ] 已确认数据要求说明与检查规则对齐
- [ ] 已确认输出路径与命名走 path_manager 权威
- [ ] 已区分"不适用/通过/未通过"三态
- [ ] 已确认豁免名单机制：应用豁免的规则已在报告中提示豁免数量
- [ ] critical 异常已闭环（修正→复检→结论）
- [ ] 已同步治理台账（如涉及规则/代码修正）

---

## 12. 表白名单合规（R095，规范 48）

**规则**：`R095 导出源表表白名单合规检查`（critical，实现于 `{KB_ROOT}/scripts/check_rules/export_governance_rules.py`）。

| 项 | 说明 |
|---|---|
| 检查对象 | `context.source_sqls`（本次导出实际执行过的 SQL） |
| 白名单来源 | `{KB_ROOT}/1、数据库介绍/MySQL_表清单.md`（运行时 `scripts/table_whitelist.py`） |
| 判定 | SQL 中 FROM/JOIN/UPDATE/INTO 引用的表若不在白名单内（年份分表按具体年份展开判定）→ 异常 |
| 豁免 | 系统库 `information_schema` 等；`product_scope['approved_out_of_scope_tables']` 中已逐次确认的范围外表 |
| 无 SQL 上下文 | 不适用（不适用 ≠ 通过） |
| 处置 | critical：须替换为标准表后重新导出，或补做用户逐次确认并留痕 |

**典型反例**：误取库内中间表 `middle_latest_max_drawdown`（不在表清单内），
正确表为 `lh_dc_wealth_max_drawdown_{年份}`。

---

## 13. 修订记录

| 日期 | 版本 | 变更 |
|---|---|---|
| 2026-08-09 | v1.0 | 新建速查清单（基于 AI 数据检查执行流程指南 v1.1） |
| 2026-09-16 | v1.1 | §1 规则数量改为指针式并补登 `export_governance_rules.py`（R080-R084, R095）；新增 §12 表白名单合规（R095，规范 48） |
| 2026-09-20 | v1.2 | §1 模块数与规则编号去硬编码（16→以运行时为准）；§1.1 表按 2026-09-20 运行时注册表重新生成并标注快照；修正 R018 自相矛盾（v2.3 移除 vs v2.6.0 恢复）与"未来从 R076 编号"过时表述 |
| 2026-09-23 | v1.3 | §1.1 快照补 R099（`business_logic_rules.py`）与 R100（`shelf_and_distributor_rules.py`，该模块 45→46 条）；§4.5 初始配置去硬编码改为指针式；§8 唯一性检查去硬编码（"5 选 1"/"确认项 #4/#5"改为以 `confirmation_checklist.py` 为准） |