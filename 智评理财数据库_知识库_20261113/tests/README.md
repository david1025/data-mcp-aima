# tests/ - 智评理财数据库单元测试

> **版本**：v4.12
> **创建日期**：2026-07-03
> **最后更新**：2026-11-13（代码区计数同步：复核根目录 `test_*.py` **47**、`scripts/batch/tests/` **21** 与实测一致；补登 2026-11-09 新增「胜率计算」主题（第 20 类）的 `scripts/test_win_rate.py`（胜率共享工具与 R110-R114 检查规则单测），该文件位于 `scripts/` 而非本目录，不计入根目录 47 个计数）
> **测试框架**：unittest（Python 标准库）+ pytest 兼容
> **文件规模**：`tests/` 根目录 47 个 `test_*.py`（功能契约 21 + 治理契约 8 + 常规主题 18；2026-11-13 实测复核）；`scripts/` 下主题单元测试 50 个（含胜率计算 `test_win_rate.py`，见 [scripts/README.md](../scripts/README.md) §主题单元测试）

---

## 一、测试体系构成

### 1.1 功能契约测试（`test_c*.py`，21 个文件）

对 C-002 至 C-100 代码治理对象的**冻结测试**，防止治理成果回退（共享概览/检查运行时/路径权威/字段元数据/规则注册表等行为契约断言）。

- 覆盖编号：C-002、C-003、C-004、C-005、C-005A、C-006、C-007、C-051、C-053、C-078、C-079、C-080、C-081、C-082、C-083、C-092、C-093、C-094、C-095、C-096、C-100
- 新增（2026-09-07 补登）：`test_c078_metric_block_window_col.py`（指标块时间窗口覆盖率列查找，冻结 v2.6.1 修复）、`test_c079_check_report_section_number.py`（检查报告章节编号动态跟随，冻结 v2.6.2 修复）、`test_c080_basic_info_adapter_os_import.py`（basic_info 适配器顶层 `import os` 契约）、`test_c081_integrity_reminder_fixes.py`（数据完整性提醒误报修复冻结）
- 新增（2026-09-18 补登）：`test_c082_underlying_dedup_theme_key.py`（底层资产去重主题键冻结）、`test_c083_asset_amount_proportion_zero_consistency.py`（底层资产分类金额与占比零值一致性，R091）、`test_c092_new_share_establish_date_consistency.py`（新增份额成立日期一致性，R092）、`test_c093_min_holding_one_demand_type.py`（最短持有期限为1天须为活期类，R093）、`test_c094_new_share_initial_share_mutex.py`（新增份额与初始份额互斥，R094）、`test_c095_source_table_whitelist.py`（导出源表表白名单合规，R095）、`test_c096_temporal_consistency_rules.py`（时间口径一致性，R096/R097/R098）
- 新增（2026-09-23 补登）：`test_c100_shelf_hierarchy_rules.py`（货架层级非空与父级完整性，R100）
- 各文件锁定对应治理对象的关键接口契约，可与主题测试（`scripts/` 下 `test_*.py`）互为补充

> **2026-08-03 分类清理（C-078）说明**：`tests/` 原 89 个测试文件中的 66 个纯引导回归契约测试已删除（AST 分类 69 个引导契约，强制保留 3 个治理契约，实际删除 66 个）。删除对象仅冻结"统一引导写法"，对新增任务无行为价值，相关行为已由生产实现与主题测试锁定；当前仅保留对新增任务起作用的契约与功能测试。

### 1.2 治理契约测试（8 个文件）

| 文件 | 冻结对象 |
|------|---------|
| `test_c077_standard_flow_publish.py` | `AI导出任务执行流程指南.md` 标准流程发布契约（A1 声明 + 唯一流程入口） |
| `test_e001_historical_assert_cleanup.py` | E-001 历史业务断言清理冻结 |
| `test_e002_temp_script_archive.py` | E-002 临时脚本迁移/归档冻结（含 `tests/` 根目录禁止残留诊断产物断言） |
| `test_p002_data_check_flow_guide.py` | [4、已有数据检查/AI数据检查执行流程指南.md](../4、已有数据检查/AI数据检查执行流程指南.md) 的 12 项契约断言（A1 声明、8 步流程、文档/代码/异常/结论要素） |
| `test_r100_task_code_location.py` | 任务专属代码存放位置规范（规范 37.1）冻结 |
| `test_export_governance_rules.py` | 导出治理规则（R080-R084 / R095）冻结 |
| `test_source_sqls_wiring.py` | 导出 SQL 采集接线（R080 源侧）配置冻结 |
| `test_no_syspath_insert_in_production.py` | 生产代码统一引导（禁 `sys.path.insert`）AST 静态门禁冻结 |

### 1.3 常规主题测试（18 个文件）

| 文件 | 测试内容 |
|------|---------|
| [test_query_engine.py](test_query_engine.py) | query_engine + es_client 核心函数 |
| [test_norms_33_34.py](test_norms_33_34.py) | 规范 34（日期字段）+ 规范 35（排序确认） |
| [test_optimization_v2.py](test_optimization_v2.py) | field_value_maps / export_confirmation / export_overview / dedupe_by_key |
| [test_check_rules.py](test_check_rules.py) | check_rules 规则（R001-R022 回归） |
| [test_cross_db_join.py](test_cross_db_join.py) | 跨库关联抽象与 APP 货架兼容性 |
| [test_extract_yield.py](test_extract_yield.py) | 展示收益率提取（extract_yield_range / extract_yield_value） |
| [test_auto_batch_confirm.py](test_auto_batch_confirm.py) | 自动多批次确认 |
| [test_es_dynamic_mapping.py](test_es_dynamic_mapping.py) | ES 动态映射 |
| [test_theme_linkage_registry.py](test_theme_linkage_registry.py) | 主题联动注册表 |
| [test_check_exemption.py](test_check_exemption.py) | 豁免名单管理（有效性验证/数据比对/异常匹配/记录级复合键（非标、底层资产）/判定/动态维护/R026 集成） |
| [test_confirmation_conditional_batching.py](test_confirmation_conditional_batching.py) | 确认项条件依赖/互斥与分批（`CONDITIONAL_ITEMS` 判定、`get_applicable_items` 维度去重、`get_conditional_batches` 触发项先于条件项、`get_effective_mandatory_items` 门禁豁免、`get_batches` 向后兼容） |
| [test_batch_conditional_confirmation.py](test_batch_conditional_confirmation.py) | 批量预置接入条件分批（`build_checklist_batches`/`load_checklist` 先触发项后条件项、`infer_unconfirmed_confirmations`/`build_confirmation_checklist_text` 条件过滤与"未提问"标注） |
| [test_confirmation_specified_product.py](test_confirmation_specified_product.py) | 「指定产品导出确认项」主题注册（确认项清单与联动注册表登记，2026-09-24 新增） |
| [test_specified_product_rule_r107.py](test_specified_product_rule_r107.py) | R107 指定产品匹配结果提醒（匹配失败/匹配重复/匹配募集失败 三类提醒，2026-09-24 新增） |
| [test_export_unified_disabled_rules.py](test_export_unified_disabled_rules.py) | export_unified_excel 支持 disabled_rules 透传（向后兼容，2026-09-24 新增） |
| [test_connection_config.py](test_connection_config.py) | 连接配置解析契约（`connection_config` 机器身份 → 连接模式 OPENVPN/IP、`.pc_name` 读取与兜底，2026-10-13 补登） |
| [test_product_org_utils.py](test_product_org_utils.py) | 产品机构共享模块（发行/代销/托管三类机构归并、关系口径范围过滤，11 用例，2026-11-02 新增） |
| [test_product_org_scope_utils.py](test_product_org_scope_utils.py) | 产品机构「机构关系口径」解析工具（关系识别/银行与理财子公司/查询范围解析，17 用例，2026-11-02 新增） |

> 注：`scripts/batch/tests/` 下另有 21 个批量主题测试（test_batch_runner、test_merge_engine、test_task_router_category_alias、test_v2110_fixes、test_balance_adapter_fixes、test_maturity_adapter_scope_yield 等），属批量测试体系，详见 [6、批量测试/README.md](../6、批量测试/README.md)。

> 注：`scripts/` 根目录下另有主题单元测试 50 个（不属本目录），其中 2026-11-09 新增「胜率计算」主题（第 20 类）的 `scripts/test_win_rate.py`（胜率共享工具 + R110-R114 检查规则单测），登记见 [scripts/README.md](../scripts/README.md) §主题单元测试。

---

## 🚀 运行测试

### 方式 1：直接运行单个测试文件

```bash
cd career/职业经验/数据库架构/智评理财数据库/
python tests/test_query_engine.py
python tests/test_check_rules.py
```

### 方式 2：unittest discover（运行所有测试）

```bash
cd career/职业经验/数据库架构/智评理财数据库/
python -m unittest discover -s tests -p "test_*.py" -v
```

### 方式 3：pytest（推荐，支持更详细的输出）

```bash
cd career/职业经验/数据库架构/智评理财数据库/
python -m pytest tests/ -v
python -m pytest tests/test_check_rules.py -v --tb=short
```

### 方式 4：在 IDE 中运行

在 PyCharm/VSCode 中打开测试文件，右键 -> Run

> **离线运行说明**：c0xx 功能契约、e0xx/p0xx/r100 治理冻结测试可离线独立运行；涉及数据库访问的主题测试需经 `scripts/kb_path.py` 引导连接 MySQL/ES，请在具备数据库环境时运行。

---

## 📊 测试总量（据 2026-08-03 治理记录）

| 类别 | 数量 | 说明 |
|------|------|------|
| tests/ 单元测试 | 239 passed | 23 个测试文件全绿（C-078 分类清理后） |
| 批量主题测试 | 145 passed | `scripts/batch/tests/` 13 个文件（另 11 项为治理文档已记载的历史断言失败） |
| 主题测试 | 701 passed | `scripts/` 下主题测试（当前全绿） |
| 纵向索引测试 | 52 passed | `scripts/vertical/` 测试（v3.0 迁移基线） |
| compileall | 全绿 | 全仓语法编译检查 |

---

## 📈 测试覆盖范围

| 体系 | 覆盖对象 | 状态 |
|------|----------|------|
| 功能契约（21 文件） | 代码归并清单 C-002~C-100 关键行为契约冻结 | ✅ 239 passed（与治理/常规合计） |
| 治理契约（8 文件） | C-077 标准流程发布 / E-001 / E-002 / P-002 / R-100 / 导出治理 / 源表SQL接线 / 统一引导门禁 | ✅ |
| 常规主题（18 文件） | query_engine / check_rules / cross_db_join / extract_yield / product_org 等核心模块 | ✅ |
| 批量主题测试（21 文件，scripts/batch/tests/） | 任务路由、批量执行、版本修复回归 | ✅ |

---

## 历史变更引用

> 本文档的历史变更记录已分离到独立文档：[README_历史变更.md](README_历史变更.md)
>
> 包含所有修订历史、版本历史、版本变更、修改记录等内容。
