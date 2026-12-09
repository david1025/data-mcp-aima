# AI 导出任务执行流程指南

> **版本**：v3.32
> **创建日期**：2026-07-29
> **最后更新**：2026-11-09（§3 路由表新增「胜率计算（第 20 类）」；§7.1 规则模块表补登 `win_rate_rules.py` R110-R111；CHG-20261109-001）
> **文档目的**：为 AI 执行智评理财数据库导出任务及数据检查工作提供标准化必读指南
> **适用范围**：所有通过 `task_router.dispatch()` 或 `batch_runner.py` 执行的数据导出任务
> **文档分级**：A1 标准流程文档（由 B1 辅助入口转正）
> **定位**：AI 执行数据导出任务的唯一流程入口

## 本机连接选择与首次使用（2026-10-10）

连接优先级：有效环境变量 `DB_CONNECT_MODE` > 根目录 `.db_connection.json` > 已知机器 `.pc_name` 默认规则。世轩的电脑/世轩电脑、旧电脑/崔彦达的电脑用白名单 `IP`；中电脑和服务器用 `OPENVPN`。环境变量仅临时覆盖，不改写保存选择。

智能体在数据库操作前先运行 `python tools/setup_connection.py --show`，该命令不访问数据库。已有本机选择或已知机器身份时直接使用，不测试另一种网络。未知新用户必须先由智能体询问“使用白名单还是 VPN？”：白名单须确认公网 IP 已获授权；VPN 须先建立 VPN 连接。根据回答运行 `python tools/setup_connection.py --mode IP` 或 `--mode OPENVPN` 保存。终端首次配置也可运行 `--init`；已有配置保留，未知用户没有默认选项。

`.pc_name` 与 `.db_connection.json` 不随 Git 同步、不入交付 ZIP。已有用户覆盖升级保留这两个本机文件；新用户交付包不带它们。配置损坏或非法时提示修复，不自动退回其他方式。连接失败只排查当前方式的网络、授权和凭据；只有用户明确要求切换才保存新方式，禁止反复试探两种连接。

`--mode` 只修改本机配置，不修改 `scripts/Param_Data.py`。保存后新进程生效。账号密码继续使用现有环境变量，不写入本机连接配置。

---

## 1. 概述

本文档是 AI 执行智评理财数据库导出任务的**总入口指南**，回答三个核心问题：执行步骤是什么、哪些文档/代码必读、已知不一致有哪些（见第 11 节）。

### 1.1 两种执行模式

| 模式          | 入口                                | 适用场景               |
| ----------- | --------------------------------- | ------------------ |
| **批量执行模式**  | `scripts/batch/batch_runner.py`   | 多个待执行任务，多 Agent 并行 |
| **单任务交互模式** | AI 接收需求 →`task_router.dispatch()` | 用户临时提出单个导出需求       |

### 1.2 核心原则

| 原则                         | 说明                                                                                                                                                                                 |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **文档先于代码**                 | 操作前必须先读取底层逻辑文档                                                                                                                                                                     |
| **代码复用优先**                 | 操作前必须查阅共享代码模块                                                                                                                                                                      |
| **独立执行（硬性规定）**             | 操作过程不受历史任务影响，详见[§15 历史任务隔离机制](#15-历史任务隔离机制硬性规定)                                                                                                                                    |
| **自动多批次**                  | 确认问题超过 15 个时自动分批                                                                                                                                                                   |
| **矛盾判断**                   | 当文档与代码不一致时，以文档为准                                                                                                                                                                   |
| **标准化资源管理**                | `scripts/` 为仓库唯一代码目录（通用框架、批量框架、主题标准模块）；任务专属单次代码存放至对应任务导出结果同级目录，严禁入 `scripts/`（规范 37.1）                                                                                             |
| **版本兼容（v2.9 新增）**          | 共享代码必须同时兼容 pandas 1.x/2.x/3.x；所有 dtype 判断走 `version_compat.is_string_like_dtype()`，禁止散落 `dtype == 'object'`（详见 [数据提取规范 §E](2、业务数据导出/数据提取规范.md#e-pythonpandas-版本动态适配规范deepseek-修复)） |
| **数据完整性（v2.9 新增，v3.2 修订）** | 数据查询/字段处理/Excel 落盘三节点强制执行完整性校验（IC-1~IC-5），校验失败必须在检查报告中显式呈现；"未成立"不属于存续过滤范畴，且未成立产品带日期/规模属正常数据形态（不构成矛盾，详见 [数据提取规范 §F](2、业务数据导出/数据提取规范.md#f-数据完整性校验机制规范glm-修复)）                        |
| **路径标准（v2.9 新增）**          | 多主题任务必须采用"路径2（先限制后导出）"；路径1（全量后筛选）仅限全市场/数据复用/迭代筛选场景（详见 [数据提取规范 §G](2、业务数据导出/数据提取规范.md#g-任务执行路径标准规范三智能体路径优化)）                                                                        |
| **范围下沉（v3.0 新增）**          | 所有可用过滤条件（org_ids/survival_type/field_filters/bank_classification）必须统一下沉到待查集合 SQL，禁止全量加载后 Python 层过滤（详见 [数据提取规范 §I](2、业务数据导出/数据提取规范.md#i-待查集合-sql-范围下沉规范强制)）                        |
| **筛选字段必须导出（v3.3 新增）**      | 一次导出中对某字段有筛选或限制（如销售对象 customer_type、风险等级、投资性质、机构范围等），**导出结果必须包含该字段**，不得只用作筛选条件而不输出；多值字段（销售对象/代销渠道）顿号连接单单元格、字典中文翻译、产品级合并（详见 [数据提取规范 规范 40.2](2、业务数据导出/数据提取规范.md#规范-40代销机构与销售对象的-sub_id-全量读取与合并)） |

---

## 2. 标准执行流程（10 步）

```
[Step 1] 任务接收与参数解析
  ├─ 解析任务分类（以 TASK_CATEGORY_MAP 为准）
  ├─ 从自然语言解析参数（机构名/类型、日期、口径等）
  └─ 机构名/类型 → org_id 列表解析
  ↓
[Step 2] 确认项门禁检查
  ├─ 通用必填确认项（数量见运行时模块与 MANDATORY_ITEMS）
  ├─ 业务专项确认项（主题数见运行时模块与 TOPIC_ORDER）
  ├─ 路径与文件命名确认
  ├─ 门禁未通过 → 标记"待确认"并退出
  └─ （交互式·Step 2 后置）参数全部确认（最终确认）后 → 样例数据检查（§8.5）：
       询问"是否导出样例数据检查"；选"是"先导出前 30 条（_样例_ 产物）供核对，
       核对无误方可全量导出，有误则暂停等待用户调整/中断
  ↓
[Step 3] 任务路由
  ├─ TASK_CATEGORY_MAP 路由到注册的适配器函数
  └─ 路径占位符自动解析（【序号】、【业务主题】）
  ↓
[Step 4] 数据查询
  ├─ MySQL 查询（query_engine.py 或专用查询引擎）
  ├─ ES 查询（es_client.py，评价数据）
  ├─ 跨库关联（cross_db_join.py）
  └─ 年份分表追溯（year_table_lookback.py）
  ↓
[Step 5] 字段处理
  ├─ 字段重命名（英文 → 中文）/ 字典翻译 / 布尔转义 / 金额单位转换（元 → 万元）
  └─ 空值填充（仅白名单字段填充 "--"，详见导出空值填充规则规范.md）
  ↓
[Step 6] Excel 导出
  ├─ 必须使用 export_unified_excel() 统一导出入口（禁止自行 pd.ExcelWriter）
  ├─ 主题导出模块（如 export_balance）若走自身权威函数，也必须内嵌门禁并应用固定样式
  ├─ 多 Sheet 导出（按业务主题规范）+ 导出概览页（export_overview.py）
  ├─ 文件命名规范（{export_name}_导出_{timestamp}.xlsx）
  └─ 固定样式（全局强制，见通用导出文件要求模板.md）：
       ├─ 表头行：蓝底 #4472C4 + 白色加粗字体（与 export_unified_excel 一致）
       ├─ 金额列数字格式 '0.00'、日期列 'yyyy-mm-dd'、整数列 '0'
       └─ 任何主题不得自行变更样式
  ↓
[Step 7] 数据检查（默认不可跳过，auto_check=True）
  ├─ 已注册检查规则（数量见运行时注册表）
  ├─ 唯一性检查（uniqueness_checker.py）
  ├─ 规则适用性自动判定（applicable_fields 不匹配时标记"不适用"）
  ├─ 数据完整性校验（v2.9 新增，v3.2 修订，data_integrity_checker.py，IC-1~IC-5）
  └─ 检查结果分级（critical/medium/minor）
  ↓
[Step 8] 检查报告生成
  ├─ Markdown 检查报告（check_report_generator.py）
  ├─ Excel 检查附表（check_appendix_generator.py）
  ├─ 数据完整性提醒模块（v2.9 新增，自动注入检查报告末尾）
  └─ 多 Sheet 分项报告（仅多 Sheet 时）
  ↓
[Step 9] 文件落盘
  ├─ 导出文件：exports/{项目名称}/{export_name}_导出_{timestamp}.xlsx
  ├─ 概览文件：exports/{项目名称}/{export_name}_导出_{timestamp}_概览.md
  ├─ 检查报告：exports/{项目名称}/{export_name}_检查_{timestamp}.md
  ├─ 检查附表：exports/{项目名称}/{export_name}_检查附表_{timestamp}.xlsx
  ├─ 任务日志：exports/{项目名称}/{YYYYMMDD_HHMMSS}.txt（规范 37，dispatch 自动定向到 output_dir）
  └─ 任务计时（§16 强制）：任务开始时间/任务结束时间/任务用时自动写入
       ├─ 导出概览 sheet"三、核心信息"（export_overview.py 自动注入）
       └─ 检查报告头部"报告版本信息之后"（check_report_generator.py 自动注入）
  └─ 任务专属代码落盘（规范 37.1，**强制门禁**）：
       ├─ 批量测试任务 → 6、批量测试/测试数据/<主题>/<任务N、任务名称>/
       └─ 单次独立任务 → exports/{项目名称}/
       ⚠ **严禁**将任务专属单次代码（run_task*、_tmp_*、_diag*、diagnose*、_smoke_*）放入 scripts/、仓库根目录、tests/ 根目录
       ⚠ 违反规范 37.1 将被契约测试 `tests/test_r100_task_code_location.py` 拦截
  ↓
[Step 10] 异常处置与代码修正（闭环，默认执行）
  ├─ 依据检查报告分级（critical/medium/minor）与修正清单定位异常根因
  ├─ 分类处置：
  │    ├─ 数据缺陷（底层数据错误）→ data_corrector.py（R025/R026 自动修正）
  │    ├─ 规则误报/过时断言 → 修正 check_rules 注册规则或主题测试断言
  │    └─ 代码缺陷（字段映射/字典翻译/顺序等）→ 修正对应主题导出代码或共享代码
  ├─ 定向重导（v4.0 精细化管理，优先路径）：仅受影响产品/字段重导，不整体重导
  │    ├─ 共性列数据问题 → 仅定向补导受影响列（受影响产品 + 受影响字段）
  │    ├─ 特定产品数据问题 → 按子产品ID/产品ID 精确重导受影响产品
  │    ├─ 产品范围问题 → 重叠产品直接复用原导出结果，仅补差重导
  │    └─ 工具：targeted_reexport.py（定位→分析→计划→重导→合并闭环）
  ├─ 修正后重导复核：仅重跑受影响主题/产品，验证异常清零且不引入新回归
  ├─ 补契约测试：新增/更新 tests/test_cXXX_*.py 冻结修正行为
  └─ 更新进度记录，归档过程稿
```

> **闭环原则**：Step 10 不得跳过。数据侧异常须在检查报告中记录修正记录并保留修正清单；代码侧异常须完成代码修正、测试冻结与进度同步三件事后才算闭环。

---

## 3. 业务模块路由表

任务通过 `TASK_CATEGORY_MAP`（定义于 [task_router.py](scripts/batch/task_router.py)）路由到对应业务适配器。

> **v2.4 架构**：业务适配器（清单以 TASK_CATEGORY_MAP 与目录实况为准）已迁移至 [scripts/batch/adapters/](scripts/batch/adapters/)（按主题分模块）。
> task_router 仅保留路由注册、门禁、导出格式规范、导出概览、参数解析、输出路径、dispatch 等共性核心；
> 业务执行逻辑（含各主题的 overview 配置、SQL 拼接、检查报告触发）全部在适配器模块中。
> 新增业务适配器时**严禁修改 task_router 核心**——在 `scripts/batch/adapters/` 独立存放并在
> `TASK_CATEGORY_MAP` / `_ADAPTER_MODULE_MAP` 注册即可（详见 [新任务开发规范](2、业务数据导出/新任务开发规范.md)）。

| 任务分类 | 适配器（scripts/batch/adapters/）                             | 主要调用的模块/脚本                                                                                        | 底层逻辑文档                                             |
| ---- | -------------------------------------------------------- | ------------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| 基础信息 | `basic_info.py` → `_exec_basic_info`                     | [query_engine.py](scripts/query_engine.py)（内部调用）                                                  | [基础产品信息导出底层逻辑.md](2、业务数据导出/基础产品信息/基础产品信息导出底层逻辑.md) |
| 发行情况 | `issue_info.py` → `_exec_issue_info`                     | [query_engine.py](scripts/query_engine.py) + [issue_info_utils.py](scripts/issue_info_utils.py)   | [发行信息导出底层逻辑.md](2、业务数据导出/发行信息/发行信息导出底层逻辑.md)       |
| 成立情况 | `establishment.py` → `_exec_establishment`               | [export_establishment_situation.py](scripts/export_establishment_situation.py)                    | [成立情况导出底层逻辑.md](2、业务数据导出/成立情况/成立情况导出底层逻辑.md)       |
| 底层资产 | `underlying_asset.py` → `_exec_underlying_asset`         | [export_underlying_asset_v2.py](scripts/export_underlying_asset_v2.py)                            | [底层资产导出底层逻辑.md](2、业务数据导出/底层资产/底层资产导出底层逻辑.md)       |
| 固定费率 | `fixed_fee.py` → `_exec_fixed_fee`                       | [export_fixed_fee_info.py](scripts/export_fixed_fee_info.py)                                      | [固定费率信息导出底层逻辑.md](2、业务数据导出/固定费率信息/固定费率信息导出底层逻辑.md) |
| 到期表现 | `maturity_performance.py` → `_exec_maturity_performance` | [export_maturity_performance.py](scripts/export_maturity_performance.py)                          | [到期表现导出底层逻辑.md](2、业务数据导出/到期表现/到期表现导出底层逻辑.md)       |
| 货架数据 | `shelf_data.py` → `_exec_shelf_data`                     | [export_shelf_data.py](scripts/export_shelf_data.py) 等多脚本分流                                       | [货架数据导出底层逻辑.md](2、业务数据导出/货架数据/货架数据导出底层逻辑.md)       |
| 净值数据 | `net_value.py` → `_exec_net_value`                       | [export_net_value.py](scripts/export_net_value.py)                                                | [净值数据导出底层逻辑.md](2、业务数据导出/净值数据/净值数据导出底层逻辑.md)       |
| 规模数据 | `balance.py` → `_exec_balance`                           | [export_balance.py](scripts/export_balance.py) + [cash_mgmt_utils.py](scripts/cash_mgmt_utils.py) | [存续规模导出底层逻辑.md](2、业务数据导出/存续规模/存续规模导出底层逻辑.md)       |
| 申赎情况 | `purchase.py` → `_exec_purchase`                         | 内联 SQL +[purchase_utils.py](scripts/purchase_utils.py)                                            | [申赎情况导出底层逻辑.md](2、业务数据导出/申赎情况/申赎情况导出底层逻辑.md)       |
| 指标计算 | `net_value_metric.py` → `_exec_net_value_metric`         | [export_net_value_metric.py](scripts/export_net_value_metric.py)                                  | [净值计算指标导出底层逻辑.md](2、业务数据导出/净值指标计算/净值计算指标导出底层逻辑.md) |
| 每日评价结果 | `daily_evaluation.py` → `_exec_daily_evaluation`         | [export_daily_evaluation.py](scripts/export_daily_evaluation.py) + [daily_evaluation_fields.py](scripts/daily_evaluation_fields.py) / [daily_evaluation_utils.py](scripts/daily_evaluation_utils.py) | [每日评价结果导出底层逻辑.md](2、业务数据导出/每日评价结果/每日评价结果导出底层逻辑.md) |
| 投资范围 | `investment_scope.py` → `_exec_investment_scope`         | [export_investment_scope.py](scripts/export_investment_scope.py) + [investment_scope_utils.py](scripts/investment_scope_utils.py) | [投资范围导出底层逻辑.md](2、业务数据导出/投资范围/投资范围导出底层逻辑.md)       |
| 非标资产（第 14 类） | `non_standard_asset.py` → `_exec_non_standard_asset` | [export_non_standard_asset.py](scripts/export_non_standard_asset.py) | [非标资产导出底层逻辑.md](2、业务数据导出/非标资产/非标资产导出底层逻辑.md)       |
| 业绩比较基准（第 15 类，2026-09-07 落地） | `benchmark.py` → `_exec_benchmark` | [export_benchmark.py](scripts/export_benchmark.py) 的 `export_benchmark_summary` | [业绩比较基准导出底层逻辑.md](2、业务数据导出/业绩比较基准/业绩比较基准导出底层逻辑.md) |
| 逐日序列展示（第 16 类，2026-09-17 落地） | `daily_series.py` → `_exec_daily_series` | [daily_series_export_utils.py](scripts/daily_series_export_utils.py)（v1.0.0：逐日宽表构建 / 成立日截断 / 两段式检查） | [逐日序列展示导出底层逻辑.md](2、业务数据导出/逐日序列展示/逐日序列展示导出底层逻辑.md) |
| 浮动费率（第 17 类，2026-09-23 落地） | `floating_fee.py` → `_exec_floating_fee` | [export_floating_fee_info.py](scripts/export_floating_fee_info.py) | [浮动费率导出底层逻辑.md](2、业务数据导出/浮动费率/浮动费率导出底层逻辑.md) |
| 指定产品导出（第 18 类，2026-09-24 落地） | `specified_product.py` → `_exec_specified_product` | [specified_product_utils.py](scripts/specified_product_utils.py) | [指定产品导出底层逻辑.md](2、业务数据导出/指定产品导出/指定产品导出底层逻辑.md) |
| 产品机构（第 19 类，2026-11-02 落地） | `product_org.py` → `_exec_product_org` | [product_org_utils.py](scripts/product_org_utils.py)（发行机构复用基础信息口径 / 代销机构复用申赎口径 / 托管机构 org_role=12） | [产品机构导出底层逻辑.md](2、业务数据导出/产品机构/产品机构导出底层逻辑.md) |
| 胜率计算（第 20 类，2026-11-09 落地） | `win_rate.py` → `_exec_win_rate` | [export_win_rate.py](scripts/export_win_rate.py) → [win_rate_utils.py](scripts/win_rate_utils.py)（成立以来至统计日期的日频观测；现金管理类复利/其他单利；基准下限逐日匹配） | [胜率计算导出底层逻辑.md](2、业务数据导出/胜率计算/胜率计算导出底层逻辑.md) |

> **现金管理类**：有独立的[底层逻辑文档](2、业务数据导出/现金管理类/现金管理类导出底层逻辑.md)和工具模块 [cash_mgmt_utils.py](scripts/cash_mgmt_utils.py)，但**不作为独立任务分类**路由，而是作为其他主题（如净值数据、基础信息）中 `investment_type=5` 时的特殊处理分支。

> **每日评价结果**：ES 评价数据库主题（`daily_evaluation.py` → `_exec_daily_evaluation`），详见 [每日评价结果导出底层逻辑.md](2、业务数据导出/每日评价结果/每日评价结果导出底层逻辑.md)。

> **逐日序列展示**：展示形态主题（`daily_series.py` → `_exec_daily_series`）——把指定字段按「每个产品一行 × 展示区间内每天一列」铺成逐日宽表，规划口径与取值填充见 [逐日序列展示导出底层逻辑.md](2、业务数据导出/逐日序列展示/逐日序列展示导出底层逻辑.md)；检查报告采用**两段式**（前半段产品数据沿用既有规则与报告样式，后半段日期序列走 R096/R097/R098 并由 `CheckReport.extra_reports` 注入）。

---

## 4. 必须读取的文档

### 4.1 全局规范文档（6 份）

| 序号  | 文档路径                                          | 用途                                                                               |
| --- | --------------------------------------------- | -------------------------------------------------------------------------------- |
| 1   | [数据提取规范.md](2、业务数据导出/数据提取规范.md)               | **最高层级指导文件**（规范数量见运行时模块）                                                         |
| 2   | [业务数据导出总览.md](2、业务数据导出/业务数据导出总览.md)           | 导出流程与文件命名规范                                                                      |
| 3   | [操作流程规范文档.md](2、业务数据导出/操作流程规范文档.md)           | 操作流程强制规范（文档读取检查清单、共享代码查阅规范、自动多批次确认）                                              |
| 4   | [新任务开发规范.md](2、业务数据导出/新任务开发规范.md)             | **新增任务/适配器开发强制规范**（架构原则、五步流程、复用边界、共享代码入库机制、红线；task_router 核心不可被主题逻辑污染）           |
| 5   | [多业务主题任务拼接底层逻辑.md](2、业务数据导出/多业务主题任务拼接底层逻辑.md) | **多业务主题任务拼接强制规范**（统一条件 + 子产品ID拼接 + 5 条合并规则 + MA/MB/MC/MG 差异解释检查项；任务涉及多主题时必须按此执行） |
| 6   | [数据库连接异常处理机制.md](1、数据库介绍/数据库连接异常处理机制.md) | **数据库连接异常处理强制规范**（连接超时阈值、错误原因分析、用户提示模板、失败日志、AI 终止与诊断流程；所有涉及数据库连接的任务必须遵守） |

### 4.2 主题底层逻辑文档 + 主题 README（各 1 份，按任务分类选取）

根据任务分类，读取对应主题的导出底层逻辑文档（见第 3 节路由表第 4 列）和业务主题文件夹下的 `README.md`。底层逻辑文档通常包含：数据来源与表选择规则、SQL 查询模板、字段规范与排序、特殊字段处理规则、确认机制、检查规则、多工作表导出规范（如适用）。

---

## 5. 根据情况追加读取的文档

| 类别    | 文档路径                                               | 追加读取条件                                   |
| ----- | -------------------------------------------------- | ---------------------------------------- |
| 数据库字典 | [基础数据库_字典.md](1、数据库介绍/数据库字典/基础数据库_字典.md)           | 涉及`lh_dc_wealth_*` 基础表                   |
| 数据库字典 | [指标计算数据库_字典.md](1、数据库介绍/数据库字典/指标计算数据库_字典.md)       | 涉及`lh_dc_wealth_annualized_*` 收益率表、风险指标表 |
| 数据库字典 | [评价数据库_字典.md](1、数据库介绍/数据库字典/评价数据库_字典.md)           | 涉及评价数据（排名、评分等）                           |
| 数据库字典 | [其他_字典.md](1、数据库介绍/数据库字典/其他_字典.md)                 | 涉及年份分表（净值历史、存续规模）                        |
| 数据库字典 | [APP数据库_字典.md](1、数据库介绍/数据库字典/APP数据库_字典.md)         | 涉及货架数据导出                                 |
| 数据库字典 | [ES评价数据库_字典.md](1、数据库介绍/数据库字典/ES评价数据库_字典.md)       | 涉及 Elasticsearch 评价数据查询                  |
| 数据库字典 | [字典_中英文字段映射.md](1、数据库介绍/数据库字典/字典_中英文字段映射.md)       | 需要 SQL 英文字段名与中文别名双向查询                    |
| 数据库字典 | [字典_外键关系_人类可读版.md](1、数据库介绍/数据库字典/字典_外键关系_人类可读版.md) | 需要表间外键关系梳理                               |
| 架构文档  | [MySQL_表清单.md](1、数据库介绍/MySQL_表清单.md)               | 需要查看全部表清单和分类                             |
| 架构文档  | [MySQL_表关系图.md](1、数据库介绍/MySQL_表关系图.md)             | 需要查看表间 ER 关系图                            |
| 架构文档  | [MySQL_业务数据表.md](1、数据库介绍/MySQL_业务数据表.md)           | 需要查看业务数据表详细结构                            |
| 架构文档  | [MySQL_常用查询示例.md](1、数据库介绍/MySQL_常用查询示例.md)         | 需要参考常用 SQL 查询示例                          |
| 架构文档  | [MySQL_索引参考.md](1、数据库介绍/MySQL_索引参考.md)             | 需要查询性能优化                                 |
| 专项规范  | [导出空值填充规则规范.md](2、业务数据导出/导出空值填充规则规范.md)            | 涉及空值填充处理                                 |
| 专项规范  | [近7日年化收益率数据来源说明.md](2、业务数据导出/近7日年化收益率数据来源说明.md)    | 涉及现金管理类产品收益率                             |
| 专项规范  | [需求与实现映射矩阵.md](2、业务数据导出/需求与实现映射矩阵.md)              | 需要需求到实现的追溯                               |
| 专项规范  | [通用导出文件要求模板.md](2、业务数据导出/通用导出文件要求模板.md)            | 需要导出文件格式模板                               |
| 专项规范  | [数据库连接异常处理机制.md](1、数据库介绍/数据库连接异常处理机制.md)            | 涉及数据库连接 / 连接失败 / 超时 / 重试诊断时（**必读**）      |
| 纵向索引  | [横纵交叉索引总览.md](5、纵向专项索引/横纵交叉索引总览.md)                | 需要跨主题横向 + 纵向查询                           |
| 纵向索引  | [数据源与查询引擎_纵向索引.md](5、纵向专项索引/数据源与查询引擎_纵向索引.md)      | 需要查询引擎纵向追溯                               |
| 纵向索引  | [字段映射与翻译_纵向索引.md](5、纵向专项索引/字段映射与翻译_纵向索引.md)        | 需要字段翻译纵向追溯                               |
| 纵向索引  | [检查规则体系_纵向索引.md](5、纵向专项索引/检查规则体系_纵向索引.md)          | 需要检查规则纵向追溯                               |
| 纵向索引  | [互动确认项_纵向索引.md](5、纵向专项索引/互动确认项_纵向索引.md)            | 需要确认项纵向追溯                                |
| 纵向索引  | [分年份表追溯方式专项底层逻辑.md](5、纵向专项索引/分年份表追溯方式专项底层逻辑.md)    | 涉及年份分表跨年追溯                               |
| 纵向索引  | [调整前后变更_纵向索引.md](5、纵向专项索引/调整前后变更_纵向索引.md)          | 涉及调整前后对比导出                               |
| 数据检查  | [第四部分_已有数据验证.md](4、已有数据检查/第四部分_已有数据验证.md)          | 需要了解数据检查整体规范                             |
| 数据检查  | [数据检查总览.md](4、已有数据检查/数据检查总览.md)                    | 需要查看检查规则总览                               |
| 数据检查  | [AI数据检查执行流程指南.md](4、已有数据检查/AI数据检查执行流程指南.md)        | 独立数据检查场景（已存在导出数据）                        |
| 数据检查  | [审计报告_20260716.md](4、已有数据检查/审计报告_20260716.md)      | 需要查看历史审计报告                               |
| 历史变更  | 各文档的`_历史变更.md` 文件                                  | 需要了解版本演变历史、排查兼容性问题                       |

---

## 6. 必须读取的代码

| 序号  | 代码路径                                                           | 用途                           | 关键内容                                                                                                                                                                            |
| --- | -------------------------------------------------------------- | ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | [task_router.py](scripts/batch/task_router.py)                 | **任务路由主入口**                  | `TASK_CATEGORY_MAP`（分类以运行时注册表为准）、`dispatch()`、参数解析函数（`parse_org_scope`、`parse_date_info`、`resolve_org_ids`）、`ORG_TYPE_KEYWORDS`（机构类型关键词以运行时定义为准）、`BANK_CLASSIFICATION_DICT`（机构类型字典以运行时定义为准） |
| 1b  | [scripts/batch/adapters/](scripts/batch/adapters/)             | **业务适配器包（v2.4）**             | 主题适配器（数量以目录实况为准；`basic_info.py`、`balance.py`、`investment_scope.py`、`daily_series.py`、`floating_fee.py`、`specified_product.py` 等）；业务执行逻辑在此独立存放，task_router 仅注册路由                                                                                                        |
| 1c  | [scripts/batch/merge_engine.py](scripts/batch/merge_engine.py) | **多主题合并引擎（v1.0）**            | `merge_by_product_id()`（按子产品ID拼接，5 条合并规则 + 差异解释检查项）；多业务主题任务必读                                                                                                                   |
| 2   | [agent.py](scripts/batch/agent.py)                             | Agent 执行循环                   | `TaskAgent` 类，任务领取 → 路由执行 → 结果回填                                                                                                                                                |
| 3   | [confirmation_checklist.py](scripts/confirmation_checklist.py) | **确认项清单唯一权威数据源**             | 数量见运行时模块；运行时以`_ITEMS`、`TOPIC_ORDER`、`MANDATORY_ITEMS` 为准                                                                                                                        |
| 4   | [export_confirmation.py](scripts/export_confirmation.py)       | 确认函数实现                       | 确认函数（清单以运行时模块为准；`confirm_before_export`、`confirm_asset_export_type`、`confirm_investment_scope_fields` 等）                                                                                                                 |
| 5   | [confirmation_inference.py](scripts/confirmation_inference.py) | 存续模式推断                       | `SURVIVAL_MODES`（6 种存续模式定义）、关键词触发规则                                                                                                                                             |
| 6   | [query_engine.py](scripts/query_engine.py)                     | **统一查询引擎（推荐入口）**             | `mysql_query_basic_info()`（支持 7 种 survival_type）、`export_unified_excel()`、`DEFAULT_BASIC_FIELDS_ORDER`（21 字段顺序）                                                                 |
| 7   | [data_extraction_utils.py](scripts/data_extraction_utils.py)   | 数据提取规范工具库                    | `apply_dict_labels_batch()`、`apply_yes_no_columns()`、`query_by_sub_ids()`、空值填充工具                                                                                                |
| 8   | [path_manager.py](scripts/path_manager.py)                     | 路径管理（规范 37/38/39）            | `resolve_export_path()`、`resolve_check_path()`、`confirm_project_name()`、`sanitize_folder_name()`                                                                                |
| 9   | [mydb_module.py](scripts/mydb_module.py)                       | MySQL 数据库连接模块                | `CMyDb` 类                                                                                                                                                                       |
| 10  | [version_compat.py](scripts/version_compat.py)                 | **pandas 版本兼容层（v2.9 新增）**    | `get_pandas_version()`、`is_string_like_dtype()`（兼容 pandas 1.x/2.x/3.x 字符串 dtype 差异）                                                                                             |
| 11  | [data_integrity_checker.py](scripts/data_integrity_checker.py) | **数据完整性校验（v2.9 新增，v3.2 修订）** | `run_integrity_checks()`（IC-1~IC-5：存续过滤/去重键/字段命名/关键字段非空/表头元数据）                                                                                                                  |
| 12  | [batch/task_path_config.py](scripts/batch/task_path_config.py) | **任务执行路径配置（v2.9 新增）**        | `PathType`、`recommend_path()`、`TaskPathConfig`（多主题任务强制路径2）                                                                                                                      |
| 13  | [scoped_query_builder.py](scripts/scoped_query_builder.py)     | **待查集合 SQL 构建器（v3.0 新增）**    | `build_product_scope_sql()`、`build_org_scope_sql()`（将 org_ids/survival_type/field_filters 全部下沉到 SQL，避免全量加载）                                                                     |

按任务分类，还需读取对应主题的导出脚本（见第 3 节路由表第 3 列）。

---

## 7. 根据情况追加读取的代码

### 7.1 检查规则（按业务主题追加）

检查规则位于 [scripts/check_rules/](scripts/check_rules/) 子包（文件清单以目录实况为准），规则数量以运行时注册表 `check_rules.list_rules()` 为准；规则编号范围以运行时为准（缺 R066-R068，另含特殊命名规则 R_DE_*/R_NON_*/R_UNQ_*）；R018 已于 v2.6.0 恢复启用；未来新增主编号从 R110 开始编号。

| 代码路径                                                                                             | 追加读取条件                | 规则编号                 |
| ------------------------------------------------------------------------------------------------ | --------------------- | -------------------- |
| [check_rules/\_\_init\_\_.py](scripts/check_rules/__init__.py)                                   | 需要了解规则注册机制            | -                    |
| [check_rules/base_rule.py](scripts/check_rules/base_rule.py)                                     | 需要编写新检查规则             | -                    |
| [check_rules/field_constraint_rules.py](scripts/check_rules/field_constraint_rules.py)           | 字段约束检查                | R001, R005, R012, R_UNQ_NET_DIMENSION, R_UNQ_NET_COMPOSITE  |
| [check_rules/value_range_rules.py](scripts/check_rules/value_range_rules.py)                     | 值域检查                  | R002, R011           |
| [check_rules/format_rules.py](scripts/check_rules/format_rules.py)                               | 格式校验                  | R003, R004           |
| [check_rules/completeness_rules.py](scripts/check_rules/completeness_rules.py)                   | 完整性检查                 | R006, R007, R101           |
| [check_rules/consistency_rules.py](scripts/check_rules/consistency_rules.py)                     | 一致性检查                 | R008, R009, R010     |
| [check_rules/compliance_rules.py](scripts/check_rules/compliance_rules.py)                       | 合规性检查                 | R013-R017            |
| [check_rules/additional_rules.py](scripts/check_rules/additional_rules.py)                       | 补充规则                  | R019-R022, R087-R088    |
| [check_rules/business_logic_rules.py](scripts/check_rules/business_logic_rules.py)               | 业务逻辑检查                | R023, R024, R078, R093, R099    |
| [check_rules/data_conflict_rules.py](scripts/check_rules/data_conflict_rules.py)                 | 数据冲突检查                | R025, R026           |
| [check_rules/raising_type_rule.py](scripts/check_rules/raising_type_rule.py)                     | 募集方式检查                | R027                 |
| [check_rules/maturity_consistency_rule.py](scripts/check_rules/maturity_consistency_rule.py)     | 到期一致性检查               | R028                 |
| [check_rules/issue_date_rules.py](scripts/check_rules/issue_date_rules.py)                       | 发行日期检查                | R029                 |
| [check_rules/shelf_and_distributor_rules.py](scripts/check_rules/shelf_and_distributor_rules.py) | 货架与代销机构检查             | R030-R065, R069-R075, R086, R091, R100 |
| [check_rules/benchmark_rules.py](scripts/check_rules/benchmark_rules.py)                         | 业绩比较基准检查（类型与上下限空值约束 / 生效日期合理性 / 每产品唯一生效 / 中枢兜底 / 打包价计算一致性） | R076-R077, R085, R089-R090 |
| [check_rules/initial_share_rule.py](scripts/check_rules/initial_share_rule.py) | 母产品维度代表性子产品初始份额检查 | R079 |
| [check_rules/daily_evaluation_rules.py](scripts/check_rules/daily_evaluation_rules.py) | ES 每日评价结果检查 | R_DE_*（3 条特殊命名） |
| [check_rules/non_standard_asset_rules.py](scripts/check_rules/non_standard_asset_rules.py) | 非标资产投资管理检查 | R_NON_001~R_NON_008 |
| [check_rules/yield_sufficiency_rule.py](scripts/check_rules/yield_sufficiency_rule.py)           | 收益率计算充足率（v2.6.0 恢复启用） | R018                 |
| [check_rules/export_governance_rules.py](scripts/check_rules/export_governance_rules.py)         | 导出治理检查（源表有效数据限制 / 确认来源 / 字段序 / 在架代销起止日期空值处理，2026-09-10 新增；导出源表表白名单合规，2026-09-16 新增） | R080-R084, R095 |
| [check_rules/new_share_rule.py](scripts/check_rules/new_share_rule.py)                           | 新增份额成立日期一致性检查（2026-09-14 新增，v1.0） | R092, R094                 |
| [check_rules/temporal_consistency_rules.py](scripts/check_rules/temporal_consistency_rules.py)   | 时间口径一致性检查（数据日期早于产品实际成立日期 / 逐日宽表首日空值与序列连续性 / 逐日宽表存续右边界「到期日后仍有值」，2026-09-17 新增，v1.2.0） | R096-R098            |
| [check_rules/floating_fee_rules.py](scripts/check_rules/floating_fee_rules.py)                 | 浮动费率主题检查（比例合理范围 / 费率上限合理性 / 浮动费率日期与到期日一致性 / 来源值域 / 序号组内连续性，2026-09-23 起新增） | R102-R106            |
| [check_rules/specified_product_rules.py](scripts/check_rules/specified_product_rules.py)       | 指定产品导出主题检查（匹配失败 / 匹配重复 / 匹配募集失败 统一提醒，2026-09-24 新增） | R107                 |
| [check_rules/product_org_rules.py](scripts/check_rules/product_org_rules.py)                   | 产品机构主题检查（多机构合并字段对齐 / 机构ID与名称成对完整性，2026-11-02 新增） | R108-R109            |
| [check_rules/win_rate_rules.py](scripts/check_rules/win_rate_rules.py)                         | 胜率计算主题检查（胜率值域与分母完备性 / 胜率分子分母一致性，2026-11-09 新增） | R110-R111            |

> **导出治理类规则（R080-R084，2026-09-10 新增）**：
> - **R080 导出源表有效数据限制检查**（critical / compliance）：依据本次导出链路实际执行过的 SQL（`context.source_sqls`）逐条提取 `FROM`/`JOIN` 后的 `lh_*` 底层表，若该条 SQL 全文不含 `valid` 则判异常；触发条件＝存在导出 SQL 上下文且命中 `lh_*` 表，无 `source_sqls` 时标记"不适用"。失败动作：提示"须按规范 8 修正导出代码后重新生成数据"。
>   导出 SQL 由底层自动采集：`scripts/mydb_module.py` 提供线程本地 SQL 采集（默认开启），`export_unified_excel` 进入时快照本次任务查询阶段的 SQL 并经 `requirement_spec.source_sqls` 透传；直接调用 `run_data_check` 的场景由分析器兜底注入。故正常情况下 R080 会真实执行，仅当确实未采集到任何 SQL 时才标记"不适用"。
> - **R081 导出内容用户确认来源检查**（critical / compliance）：读取 `confirmation_status.get_records()` 判定确认项来源，`user`（用户经 AskUserQuestion 主动确认）/`default`（用户显式选择采用默认值）为合规，`batch`（批量任务表/脚本预置）与 `programmatic`（程序化裸注册）为异常；`batch` 在 `product_scope['export_source']` 含 `batch` 的批量任务表场景下豁免为提示；无确认记录时标记"不适用"。失败动作：提示"需用户确认后重新执行导出"。
> - **R082 统计日期与统计指标字段序检查**（critical / format）：适用主题白名单＝{每日评价结果, 指标计算, 规模数据, 净值数据}；对每个统计指标列，若存在统计日期列位于其之后（列序更靠后）则判异常；非适用主题或无日期/指标列时标记"不适用"。失败动作：提示"须强制重新排序后重新导出结果"。
> - **R083 在架代销起止日期空值处理检查**（critical / compliance，2026-09-10 新增）：依据导出链路实际执行 SQL（`source_sqls`）定位代销表 `lh_dc_wealth_affiliate_agencies` 查询；若对 `consignment_start_date`/`consignment_end_date` 施加日期比较（`<`/`<=`/`>`/`>=`/`=`/`<>`/`!=`）但未配套 `IS NULL` 保护则判异常（NULL＝无起止日期＝长期有效，会被 SQL 三值逻辑丢弃）；不含代销表或无 `source_sqls` 时标记"不适用"。失败动作：改用 `purchase_utils.build_consignment_effective_condition(as_of)` 生成条件后重新生成数据（规范 40.3）。

> - **R084 在架证据来源统一门禁一致性检查**（critical / compliance，2026-09-10 新增）：在架判定统一以用户确认的证据来源为准（`purchase_utils.require_on_shelf_source`，source='user'），导出链路不得自行推断在架状态（规范 40.4）。失败动作：提示"需用户确认在架证据来源后重新执行导出"。

### 7.2 其他共享模块

| 类别      | 代码路径                                                                | 追加读取条件                    |
| ------- | ------------------------------------------------------------------- | ------------------------- |
| 检查报告与修正 | [data_check_analyzer.py](scripts/data_check_analyzer.py)            | 需要了解数据检查分析主引擎             |
| 检查报告与修正 | [check_report_generator.py](scripts/check_report_generator.py)      | 需要生成 Markdown 检查报告        |
| 检查报告与修正 | [check_appendix_generator.py](scripts/check_appendix_generator.py)  | 需要生成 Excel 检查附表           |
| 检查报告与修正 | [uniqueness_checker.py](scripts/uniqueness_checker.py)              | 需要执行唯一性检查                 |
| 检查报告与修正 | [data_corrector.py](scripts/data_corrector.py)                      | 需要底层数据自动修正（R025/R026）     |
| 检查报告与修正 | [targeted_reexport.py](scripts/targeted_reexport.py)                | 检查未通过需定向重导/选择性导出（v4.0 精细化管理，Step 10 联动） |
| 字段映射与翻译 | [field_maps.py](scripts/field_maps.py)                              | 涉及 ES 字段映射常量              |
| 字段映射与翻译 | [field_value_maps.py](scripts/field_value_maps.py)                  | 涉及字段值转换映射表                |
| 字段映射与翻译 | [base_db_field_registry.py](scripts/base_db_field_registry.py)      | 需要基础数据库字段注册表              |
| 主题联动与工具 | [theme_linkage_registry.py](scripts/theme_linkage_registry.py)      | 需要查询主题 → 确认函数 / 检查规则的联动关系 |
| 主题联动与工具 | [export_overview.py](scripts/export_overview.py)                    | 需要构建导出概览页                 |
| 主题联动与工具 | [export_task_initializer.py](scripts/export_task_initializer.py)    | 需要导出任务初始化                 |
| 主题联动与工具 | [cross_db_join.py](scripts/cross_db_join.py)                        | 需要跨库关联查询                  |
| 主题联动与工具 | [year_table_lookback.py](scripts/year_table_lookback.py)            | 涉及年份分表跨年追溯                |
| 主题联动与工具 | [auto_batch_confirm.py](scripts/auto_batch_confirm.py)              | 自动多批次拆分确认（每项须用户显式回答）      |
| 主题联动与工具 | [confirmation_status.py](scripts/confirmation_status.py)            | 需要确认状态管理与默认值推导            |
| 主题联动与工具 | [adjustment_calculator.py](scripts/adjustment_calculator.py)        | 涉及调整幅度计算                  |
| 主题联动与工具 | [fee_calculator.py](scripts/fee_calculator.py)                      | 涉及费率合计计算                  |
| 主题联动与工具 | [universal_query_engine.py](scripts/universal_query_engine.py)      | 涉及通用表查询导出                 |
| 主题专用工具  | [basic_info_fields.py](scripts/basic_info_fields.py)                | 基础信息导出（字段定义、维度筛选规则）       |
| 主题专用工具  | [net_value_utils.py](scripts/net_value_utils.py)                    | 净值数据导出                    |
| 主题专用工具  | [net_value_metric_utils.py](scripts/net_value_metric_utils.py)      | 净值指标计算                    |
| 主题专用工具  | [cash_mgmt_utils.py](scripts/cash_mgmt_utils.py)                    | 现金管理类产品导出                 |
| 主题专用工具  | [shelf_data_utils.py](scripts/shelf_data_utils.py)                  | 货架数据导出                    |
| 主题专用工具  | [app_shelf_query_engine.py](scripts/app_shelf_query_engine.py)      | APP 货架数据库整合引擎             |
| 主题专用工具  | [purchase_utils.py](scripts/purchase_utils.py)                      | 申赎情况导出                    |
| ES 客户端  | [es_client.py](scripts/es_client.py)                                | 涉及 Elasticsearch 评价数据查询   |
| 批量测试    | [batch_runner.py](scripts/batch/batch_runner.py)                    | 批量执行模式入口                  |
| 批量测试    | [task_manager.py](scripts/batch/task_manager.py)                    | 任务管理表读写（Excel）            |
| 批量测试    | [cross_index_registry.py](scripts/vertical/cross_index_registry.py) | 纵向交叉索引注册表                 |

---

## 8. 确认项门禁机制

### 8.1 通用必填确认项（10 项，动态数量见运行时模块）

定义于 [confirmation_checklist.py](scripts/confirmation_checklist.py) 的 `MANDATORY_ITEMS`，任何导出任务执行前**必须全部确认**：

| 序号  | 确认项名称            | 说明                                                                                    |
| --- | ---------------- | ------------------------------------------------------------------------------------- |
| 1   | 产品维度             | 子产品维度 / 母产品维度                                                                         |
| 2   | 基础排序方式           | 登记编码升序 + 销售代码升序（默认）/ 含特定日期 / 自定义                                                      |
| 3   | 唯一性检查字段组合        | 用于数据唯一性校验的字段组合（5 选 1）                                                                 |
| 4   | 唯一性检查统计日期类型      | 时点 / 区间                                                                               |
| 5   | 导出项目名称           | 2-50 字符，用于生成输出目录                                                                      |
| 6   | 导出项目路径           | 默认`./exports/{导出项目名称}/`                                                               |
| 7   | 导出文件和检查文件名称      | 默认`{导出项目名称}_导出_{时间戳}`                                                                 |
| 8   | 存续产品模式           | 7 选 1：point / point_today / range / no_date_founded / no_date_established / no_filter / new_issue（新发） |
| 9   | 是否需要新发、到期、成立区间确认 | 与 survival_type 解耦的区间筛选                                                               |
| 10  | 最终确认             | 汇总展示所有参数后最终确认                                                                         |

> **字段范围固定（2026-11-12 起）**：通用确认项「字段范围」已移除，所有导出统一为「基础信息 + 特定信息」（净值主题的特定信息即净值字段），不再向用户提问；固定口径见 `confirmation_checklist.FIXED_FIELD_SCOPE`。

> **条件必填（多业务主题任务）**：当任务含多个业务主题（`is_multi_theme_task()` 判定，task 含 `主题清单`/`多主题`）时，动态追加确认项 **"主题间字段顺序"**——用户确认合并结果表中不同业务主题字段区块的排列顺序（3 选 1：①按主题清单顺序 ②主主题列置前 ③用户自行输入）；主题**内部**字段顺序保持各主题默认输出，无需确认。未确认时 `check_mandatory_gate(task)` 阻断导出。详见 [互动确认项_纵向索引.md §6.6](5、纵向专项索引/互动确认项_纵向索引.md#66-主题间字段顺序多业务主题任务条件必填) 与 [多业务主题任务拼接底层逻辑.md §3.3](2、业务数据导出/多业务主题任务拼接底层逻辑.md#33-主题间字段顺序确认规则-6-落地)。

### 8.2 业务专项确认项

根据任务分类触发，定义于 [confirmation_checklist.py](scripts/confirmation_checklist.py) 的 `_ITEMS` 元组；当前主题总数见运行时模块。通过 [theme_linkage_registry.py](scripts/theme_linkage_registry.py) 查询：

- 每个业务主题关联的所有用户确认函数（`THEME_TO_CONFIRM_FUNCS`）
- 每个业务主题关联的所有检查规则（`THEME_TO_CHECK_RULES`）

### 8.3 门禁检查流程

```
dispatch(task)
  ↓
pre_execute_confirmation_check(task)
  ├─ 检查 MANDATORY_ITEMS 是否全部由用户显式确认
  ├─ 全部确认 → 继续执行
  └─ 未全部确认 → 抛出 ConfirmationGateError（任务标记为「待确认」）
```

> v2.1.38 安全加固：已移除 `auto_register_defaults`/`--yes` 自动确认通道。
> 所有必填确认项必须由用户通过 AskUserQuestion 显式确认后，
> 调用 `register_confirmed_with_value` 注册方可放行；未确认项不会自动采用默认值。
> 
> **v2.2 加固（问题 6：门禁不可绕过）**：
> 
> - AI **禁止**绕过 `dispatch()` 在任务脚本中直接调用主题导出函数（如 `export_balance()`）。
> - 主题权威导出函数已内嵌 `check_mandatory_gate()` 强制门禁：必填项未全部确认时直接抛出异常，杜绝门禁失效。

### 8.4 存续产品模式（survival_type）

`query_engine.py` 支持 7 种模式（`confirmation_inference.py::SURVIVAL_MODES` 定义 6 种 + `new_issue` 新发模式）：

| 模式                  | 触发关键词    | 判定逻辑                                              |
| ------------------- | -------- | ------------------------------------------------- |
| point               | "存续"     | 成立日 <= 统计日期 AND (结束日为空 OR > 统计日期) AND != 募集失败     |
| point_today         | "当前/最新"  | 同 point，A = CURRENT_DATE                          |
| range               | "区间/期间"  | 成立日 <= B AND (结束日为空 OR > A) AND != 募集失败           |
| no_date_founded     | "已成立"    | 仅 != 募集失败                                         |
| no_date_established | "截至X已成立" | 成立日 <= 统计日期 AND != 募集失败                           |
| no_filter           | "全部/所有"  | 无 WHERE 条件                                        |
| new_issue           | "新发"     | 募集开始日期属于 [A, B]（不限定 end_date 和 raising_statement） |

---

### 8.5 样例数据检查门禁（导出前置环节，v3.24 新增）

> **定位**：参数全部确认（最终确认 CONFIRM）之后、全量导出之前。**仅交互式单任务**触发；批量/脚本按"不启用"处理（向后兼容）。
> **实现**：`scripts/sample_data_check.py`；门禁由 `task_router.dispatch()` 自动执行。

**流程**

```
[最终确认 CONFIRM]
  ↓ 询问（AskUserQuestion）：是否需要导出样例数据检查？
      ① 是 → dispatch(task, sample_mode=True, sample_rows=30)   # 仅导出前 30 条（_样例_ 产物；不生成检查报告）
              ↓ 询问：样例数据是否正确？
                   ① 正确 → dispatch(task)  全量导出
                   ② 有误 → 暂停：不产出全量；提示用户调整描述 或 中断任务，等待会话重新发起
      ② 否 → dispatch(task)  全量导出
```

**确认留痕（动态确认记录，不新增 `_ITEMS` 项）**

| 环节 | 记录项名 | 取值 | 登记入口 |
|------|---------|------|---------|
| 决策 | `样例数据检查` | `yes` / `no` | `sample_data_check.record_decision('yes'/'no')` |
| 结论 | `样例数据检查结果` | `approved` / `rejected` | `sample_data_check.record_verdict(True/False, note=...)` |

**门禁（`sample_data_check.check_sample_gate` / `assert_sample_gate`）**

- 样例导出阶段（task 带 `__sample_rows__` 标记）→ 放行（样例自身不被拦）。
- 未登记决策：交互式（`require_user_source=True`）→ **阻断**（必须先问用户）；批量/脚本 → 放行。
- 决策=否 → 放行；决策=是 → **须结论=无误**才放行，否则抛 `SampleNotVerifiedError`（暂停）。

**输出与口径**

- 样例产物：`{export_name}_导出_{timestamp}_样例.xlsx`（`export_unified_excel` 在样例模式自动重命名并**关闭数据检查与参考 sheet**），**不覆盖**全量产物。
- 样例与全量走**同一取数与字段处理管线**（样例=真实输出前 N 条前缀），故其价值在于**在错误参数下不产出全量产物与检查报告**，提前暴露口径/字段问题。

---

## 9. 输出路径与文件命名规范

### 9.1 输出路径结构（规范 37）

```
exports/{项目名称}/
  ├── {export_name}_导出_{timestamp}.xlsx        ← 导出数据文件
  ├── {export_name}_导出_{timestamp}_概览.md     ← 导出概览
  ├── {export_name}_检查_{timestamp}.md          ← 汇总检查报告（与导出文件同目录）
  ├── {export_name}_检查附表_{timestamp}.xlsx   ← 检查附表（与导出文件同目录）
  ├── {export_name}_修正清单_{timestamp}.xlsx   ← 修正清单（如有）
  ├── {YYYYMMDD_HHMMSS}.txt                      ← 任务执行日志（dispatch 自动定向）
  ├── run_task*.py / _tmp_*.py / _diag*.py       ← 任务专属代码（规范 37.1 强制）
  └── 分sheet页检查报告/                          ← 仅多 Sheet 时存在
```

> 检查报告与导出文件**必须同一文件夹**，禁止放到独立子目录。
> 
> **规范 37.1 强制要求**：`scripts/` 为仓库唯一代码目录（通用框架 + 批量框架 + 主题标准模块），任务专属单次代码（`run_task*`、`_tmp_*`、`_diag*`、`diagnose*`、`_smoke_*`）必须存入 `output_dir`（与导出结果同级），**严禁放入 `scripts/`**。违反者由契约测试 `tests/test_r100_task_code_location.py` 拦截。

### 9.2 文件命名规范

| 文件类型   | 命名格式                                        |
| ------ | ------------------------------------------- |
| 导出文件   | `{export_name}_导出_{timestamp}.xlsx`         |
| 概览 MD  | `{export_name}_导出_{timestamp}_概览.md`        |
| 汇总检查报告 | `{export_name}_检查_{timestamp}.md`           |
| 检查附表   | `{export_name}_检查附表_{timestamp}.xlsx`       |
| 修正清单   | `{export_name}_修正清单_{timestamp}.xlsx`       |
| 分项检查报告 | `{export_name}_{sheet_name}_{timestamp}.md` |

### 9.3 文件夹命名规范（规范 38）

允许中文/英文/数字/下划线/连字符，长度 2-50 字符，自动移除 `\/:*?"<\|>` 等路径非法字符。

---

## 10. 机构类型与关键词映射

机构类型解析定义于 [task_router.py](scripts/batch/task_router.py) 的 `ORG_TYPE_KEYWORDS`（关键词清单以运行时定义为准）。

### 10.1 含"理财"的机构类型（专指理财子）

| 关键词                              | bank_classification | 说明        |
| -------------------------------- | ------------------- | --------- |
| 国有理财公司 / 国有理财 / 国有行理财子           | 1                   | 国有行理财子    |
| 股份理财公司 / 股份制理财公司 / 股份理财 / 股份行理财子 | 2                   | 股份行理财子    |
| 城商理财公司 / 城商理财 / 城商行理财子           | 3                   | 城商行理财子    |
| 农商理财公司 / 农商理财 / 农商行理财子           | 4                   | 农商行理财子    |
| 合资理财公司 / 合资理财 / 合资行理财子           | 5                   | 合资行理财子    |
| 理财公司（泛指）                         | 1-5                 | 全部 5 类理财子 |

### 10.2 含"银行/行"的机构类型（专指银行本体）

| 关键词    | bank_classification | 说明     |
| ------ | ------------------- | ------ |
| 国有银行   | 6                   | 国有银行   |
| 股份制银行  | 7                   | 股份制银行  |
| 城商行    | 8                   | 城商行    |
| 农商行    | 9                   | 农商行    |
| 外资银行   | 10                  | 外资银行   |
| 农村合作联社 | 11                  | 农村合作联社 |
| 银行 / 全部银行（泛指） | 6-11                | 全部银行本体（不含理财子），v2.1.17 起支持 |

### 10.3 全市场

| 关键词            | 说明                                    |
| -------------- | ------------------------------------- |
| 全市场 / 所有 / 全部 | `valid=1` 全部（不过滤 bank_classification） |

> **关键规则**：含"理财"的关键词专指理财子（不含母行）；含"银行/行"的关键词专指银行本体（不含理财子）——其中**泛指「银行」/「全部银行」= 银行本体 6 类（bc=6-11，不含理财子），≠ 全市场**；仅「全市场 / 所有 / 全部」才回落 `valid=1` 全市场。SQL 中 bank_classification 必须用数字 IN，不能用字符串 IN。

---

## 11. 快速开始示例

### 11.1 单任务交互模式

```python
import os
import sys
import importlib.util

# 统一引导（scripts/README.md §统一引导规范）：经 kb_path 载入 scripts/，严禁手写 sys.path.insert()
_KB_PATH_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts', 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)

# 推荐入口：任务路由 dispatch()（task_router 位于 scripts/batch/）
from scripts.batch.task_router import dispatch

task = {
    '序号': 1,
    '任务分类': '底层资产',
    '任务主题': '光大理财底层资产分布',
    '任务内容': '导出光大理财2026年3月31日的底层资产分布数据',
    '导出文件路径': 'exports/光大理财底层资产/底层资产_导出_20260729.xlsx',
}

result = dispatch(task)
print(f'导出文件: {result.export_file}')
print(f'检查报告: {result.check_file}')
print(f'产品数量: {result.product_count}')
```

### 11.2 批量执行模式

```bash
python scripts/batch/batch_runner.py                    # 默认 3 Agent 并行
python scripts/batch/batch_runner.py --agents 5         # 指定 5 Agent
python scripts/batch/batch_runner.py --task-no 1        # 仅执行指定序号
python scripts/batch/batch_runner.py --dry-run          # 预览参数（不执行）
python scripts/batch/batch_runner.py --check-confirmations  # 预览确认项清单
```

> v2.1.38 安全加固：`--yes` 自动确认参数已移除。批量执行时若存在未确认必填项，
> 任务将被标记为「待确认」，必须在 Excel 或 AskUserQuestion 中显式确认后重跑。

---

## 12. 文档读取检查清单

### 必读文档

- [ ] [数据提取规范.md](2、业务数据导出/数据提取规范.md)
- [ ] [业务数据导出总览.md](2、业务数据导出/业务数据导出总览.md)
- [ ] [操作流程规范文档.md](2、业务数据导出/操作流程规范文档.md)
- [ ] [新任务开发规范.md](2、业务数据导出/新任务开发规范.md)
- [ ] [多业务主题任务拼接底层逻辑.md](2、业务数据导出/多业务主题任务拼接底层逻辑.md)
- [ ] 对应主题的导出底层逻辑.md
- [ ] 对应主题的 README.md

### 必读代码

- [ ] [task_router.py](scripts/batch/task_router.py)（路由表、参数解析）
- [ ] [confirmation_checklist.py](scripts/confirmation_checklist.py)（确认项清单）
- [ ] [export_confirmation.py](scripts/export_confirmation.py)（确认函数）
- [ ] [query_engine.py](scripts/query_engine.py)（查询引擎）
- [ ] [data_extraction_utils.py](scripts/data_extraction_utils.py)（数据提取工具）
- [ ] [path_manager.py](scripts/path_manager.py)（路径管理）
- [ ] 对应主题的导出脚本

### 按需追加读取

- [ ] 涉及数据表对应数据库字典
- [ ] 涉及检查规则对应 check_rules/ 模块
- [ ] 涉及纵向专项索引
- [ ] 涉及主题专用工具模块
- [ ] 涉及评价数据时 ES 客户端代码

---

## 13. 代码与文档一致性检查清单

> **说明**：以下为系统性检查发现的底层代码与底层逻辑文档之间的历史不一致之处。**运行时行为以代码为准**，文档差异已大部分完成同步。

| 维度                         | 代码运行时口径                                                                            | 文档历史口径                        | 当前状态                                    |
| -------------------------- | ---------------------------------------------------------------------------------- | ----------------------------- | --------------------------------------- |
| 确认项总数                      | 以 `confirmation_checklist._ITEMS` 运行时统计为准                                                                     | 48 项                          | 文档已切换为引用运行时模块                           |
| 主题总数                       | 以 `confirmation_checklist.TOPIC_ORDER` 为准                                                                 | 18 个（历史写法）                          | 文档已切换为引用运行时模块                           |
| 必填项数                       | 以 `confirmation_checklist.MANDATORY_ITEMS` 为准                                                            | 10 项（规范 36.2）                 | "是否需要新发、到期、成立区间确认"已纳入                   |
| confirm_* 函数总数             | 以 `export_confirmation.py` 运行时 `confirm_*` 函数清单为准 | 49 个                          | 文档已切换为引用运行时                             |
| 已注册检查规则总数                  | 以 `check_rules.list_rules()` 为准                                              | 22 条 / 21 条 / 18 条（历史写法）     | 文档已切换为引用运行时注册表                          |
| check_rules .py 文件数        | 以 `scripts/check_rules/` 目录实况为准 | 14 个（历史写法）                          | 已补列 yield_sufficiency_rule.py、benchmark_rules.py、daily_evaluation_rules.py、non_standard_asset_rules.py、initial_share_rule.py、export_governance_rules.py、new_share_rule.py、temporal_consistency_rules.py、floating_fee_rules.py、specified_product_rules.py、product_org_rules.py 与 win_rate_rules.py |
| DEFAULT_BASIC_FIELDS_ORDER | 21 个（含"实际募集情况说明"）                                                                  | 20 个（规范 12）                   | 文档已补充字段                                 |
| SURVIVAL_MODES             | 7 种（含 new_issue）                                                                   | 数据提取规范 D.3 称 7 种（含 new_issue） | 已与 survival_type 统一为 7 种                   |
| survival_type 参数           | 7 种（含 new_issue）                                                                   | -                             | 代码内部支持并同步确认项定义                          |
| MySQL 表总数                  | 229 张（`MySQL_表清单.md` 唯一事实源）                                                     | 部分 README 写 210               | 已统一为 229（7 库分组）                          |
| "其他"库表数                    | 无独立"其他"库（229 表并入 7 库分组）                                                         | 部分文档写 3/4 张                  | 已统一为 7 库分组                                |
| 数据提取规范总数                   | 以《数据提取规范》头部与 `runtime_stats_check.py` 为准                                                             | 历史文档存在 39/44/45/46/48 项多种写法                | 统一引用现行规范及运行时统计                               |
| 文件夹路径                      | `4、已有数据检查/`                                                                        | 旧版指南写`4、已有数据验证/`              | 本文档已修正                                  |
| ES 索引数量                    | 13 个（evaluates_* 家族 11 个 + 2 个 wealth_* 索引）                                        | 部分纵向索引写 5 个、部分入口写 11 个        | 已统一为 13 个                               |
| 适配器与脚本对应                   | `_exec_basic_info` 内部调 query_engine；`_exec_balance` 内联 SQL；`_exec_purchase` 内联 SQL | 旧版指南直接列为独立导出脚本                | 本文档已修正路由表                               |

---

## 14. 相关文档索引

| 文档             | 路径                                                       | 用途                                  |
| -------------- | -------------------------------------------------------- | ----------------------------------- |
| 知识体系总框架        | [1、数据库介绍/知识体系总框架.md](1、数据库介绍/知识体系总框架.md)                 | 知识库整体架构（四部分闭环）                      |
| 数据库介绍总览        | [1、数据库介绍/数据库介绍总览.md](1、数据库介绍/数据库介绍总览.md)                 | 数据库基本信息                             |
| 数据库连接异常处理机制 | [1、数据库介绍/数据库连接异常处理机制.md](1、数据库介绍/数据库连接异常处理机制.md)     | 数据库连接失败/超时/重试的统一处理规范（连接超时阈值、错误分析、用户提示、失败日志） |
| 第一部分_数据库基本信息   | [1、数据库介绍/第一部分_数据库基本信息.md](1、数据库介绍/第一部分_数据库基本信息.md)       | 数据源全景与表结构                           |
| 第二部分_数据库导出基本要求 | [2、业务数据导出/第二部分_数据库导出基本要求.md](2、业务数据导出/第二部分_数据库导出基本要求.md) | 导出基本要求概述                            |
| 第三部分_导出数据统计    | [3、导出数据统计/第三部分_导出数据统计.md](3、导出数据统计/第三部分_导出数据统计.md)       | 统计模块（预留）                            |
| 独立数据检查流程       | [4、已有数据检查/AI数据检查执行流程指南.md](4、已有数据检查/AI数据检查执行流程指南.md)     | 独立数据检查（已存在导出数据）专项流程                 |
| 文档版本管理规范       | [1、数据库介绍/知识库_文档版本管理规范.md](1、数据库介绍/知识库_文档版本管理规范.md)       | 文档版本号规范                             |
| 文档摘要机制         | [1、数据库介绍/文档摘要机制与分层索引.md](1、数据库介绍/文档摘要机制与分层索引.md)         | 文档摘要与索引机制                           |
| README 复用指南    | [1、数据库介绍/README_复用指南.md](1、数据库介绍/README_复用指南.md)         | 知识库复用规范                             |
| 新任务开发规范        | [2、业务数据导出/新任务开发规范.md](2、业务数据导出/新任务开发规范.md)               | 新增导出任务/适配器开发细则（配套主流程指南，§4.1 全局必读）   |
| 多主题拼接底层逻辑      | [2、业务数据导出/多业务主题任务拼接底层逻辑.md](2、业务数据导出/多业务主题任务拼接底层逻辑.md)   | 多业务主题任务拼接（统一条件 + 子产品ID合并 + 差异解释检查项） |
| 批量测试 README    | [6、批量测试/README.md](6、批量测试/README.md)                     | 批量测试说明                              |

---

## 15. 历史任务隔离机制（硬性规定）

> **版本**：v2.4 新增（2026-08-02）
> **适用范围**：整个知识库维度——所有通过 `task_router.dispatch()`、`batch_runner.py` 或单任务交互模式执行的数据导出任务，**各主题底层逻辑文档均引用本节**（如存续规模文档"统一章节：历史任务隔离机制"）。

### 15.1 硬性规定（强制）

1. **默认全新独立执行**：所有新建导出任务在默认情况下（除非用户通过特定参数或选项**显式指定**参考历史）必须作为**全新项目独立执行**，不得继承、复用或参考任何历史任务状态。
2. **完全隔离范围**：新建任务必须完全不受以下历史内容影响：
   - **历史任务的确认注册项**：`_confirmed_registry`（`confirmation_checklist.py`）中残留的确认项记录
   - **历史任务生成的代码**：`run_task*`、`_tmp_*`、`_diag*`、`diagnose*`、`_smoke_*` 等任务专属脚本
   - **历史任务相关的文档**：历史导出概览、历史检查报告、历史执行脚本、历史变更记录
   - **历史任务的执行结果**：历史导出 Excel、历史确认记录、历史修正清单
3. **唯一依赖**：新建任务仅允许依赖**当前版本**的底层逻辑文档与 `scripts/` 共享代码模块；处理规则一律以当前文档/代码为准。
4. **显式例外**：仅当用户明确要求"参考历史样例 / 复用历史参数 / 基于历史结果"时，才允许读取对应历史内容，且必须在任务概览（confirmation_log / user_requirement）中**记录引用来源**。

### 15.2 技术方案（实现层面）

| 隔离对象   | 技术实现                                                                               | 实现位置                                                                    |
| ------ | ---------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| 确认注册项  | `clear_confirmed_registry()` 每次任务初始化时清空注册表                                         | `scripts/export_task_initializer.py::init_export_task()`（§2 Step 前强制调用） |
| 历史确认复用 | v2.1.39 起 Agent 不再调用`load_confirmations()` 从 Excel 加载历史确认记录，每次运行必须逐项显式确认           | `agent.py`（已移除 `_load_persistent_confirmations`）                        |
| 历史样例   | `reference_historical=False` 默认不读取历史样例（规范 36）                                      | `init_export_task()`                                                    |
| 任务专属代码 | 与导出结果同目录落盘，严禁进入`scripts/`（规范 37.1，契约测试 `tests/test_r100_task_code_location.py` 拦截） | `scripts/path_manager.py`                                               |
| 执行上下文  | 任务级日志定向到当前任务`output_dir`（`{YYYYMMDD_HHMMSS}.txt`），不读取历史任务日志                        | `task_router` / `batch_runner`                                          |
| 输出隔离   | 导出产物写入`exports/{项目名称}/` 独立目录，按时间戳命名，不覆盖历史文件                                        | `path_manager.py`                                                       |

### 15.3 验证方法（强制）

1. **注册表清空验证**：新建任务初始化后执行 `get_confirmed_registry()` 必须返回空集；未确认门禁（`validate_all_mandatory()` / `check_mandatory_gate()`）必须阻断导出。
2. **无历史代码依赖验证**：任务执行仅允许 import `scripts/` 共享模块与当前主题模块；禁止对历史 `run_task*` 脚本的 import 或调用（通过代码审查 + 契约测试拦截）。
3. **输出隔离验证**：导出产物必须写入当前任务独立目录，文件名含当前时间戳；不得覆盖/追加历史任务的导出文件或检查报告。
4. **契约测试**：`tests/test_r100_task_code_location.py`（任务专属代码位置）、`tests/test_e002_temp_script_archive.py`（临时脚本归档）持续拦截违规；主题回归套件（如 `test_balance.py`）作为行为冻结依据。

### 15.4 与既有规范的关系

| 既有条款                    | 关系                                        |
| ----------------------- | ----------------------------------------- |
| §1.2 核心原则"独立执行"         | 升级为本节的**硬性规定**（从原则上升为强制条款）                |
| 操作流程规范文档 §2.2.2"独立执行"   | 一致，本节补充技术方案与验证方法                          |
| 数据提取规范 规范 36"默认不参考历史样例" | 一致，本节扩展隔离范围（含确认注册项/代码/文档/结果）              |
| 互动确认项_纵向索引"任务隔离"        | 一致，本节给出实现入口（`clear_confirmed_registry()`） |

---

## 16. 任务计时规范（强制）

> **版本**：v2.8 新增（2026-08-03）
> **适用范围**：所有导出任务（`dispatch()` / `batch_runner.py` / 单任务交互模式）
> **实现**：`scripts/task_timing.py`（任务计时共享模块）

### 16.1 三个时间字段定义

| 字段     | 定义                             | 格式                    |
| ------ | ------------------------------ | --------------------- |
| 任务开始时间 | 系统接到导出任务的起始时间                  | `YYYY-MM-DD HH:MM:SS` |
| 任务结束时间 | 系统完成导出任务的时间                    | `YYYY-MM-DD HH:MM:SS` |
| 任务用时   | 任务结束时间 - 任务开始时间，**剔除用户确认等待时间** | 时分秒形式                 |

**任务用时格式规则**（严格）：

- 不足一小时：仅显示分钟和秒（如 `5分3秒`）
- 不足一分钟：仅显示秒数（如 `3秒`）
- 一小时及以上：时分秒（如 `1小时2分3秒`）

### 16.2 展示位置（强制）

1. **导出概览 sheet"三、核心信息"**：必须包含上述三个时间字段（`export_overview.py::generate_overview()` 自动注入，`task_timing.finalize_artifacts()` 收尾回填最终值）。
2. **检查报告头部**（报告版本信息之后）：必须包含上述三个时间字段（`check_report_generator.py::_build_header()` 自动注入，格式与概览 sheet 完全一致）。
3. **AI 对话回复**：**AI 完成导出任务后，必须在对话回复中明确包含任务开始时间、任务结束时间和任务用时三个值**，格式与上述要求完全统一（读取 `task_timing.get_current()` 获取最终值）。

### 16.3 实现机制

| 环节          | 实现                                                                       |
| ----------- | ------------------------------------------------------------------------ |
| 任务开始时间      | `task_router.dispatch()` 入口自动调用 `mark_task_start()`（幂等）                  |
| 用户确认等待时间    | AI 通过 `begin_confirmation_wait()` / `end_confirmation_wait()` 累计；批量模式无等待 |
| 任务结束时间 + 用时 | 导出管线收尾自动调用 `mark_task_end()` 并计算（剔除确认等待）                                 |
| 产物回填        | `task_timing.finalize_artifacts()` 回填概览 sheet / 概览 MD / 检查报告 MD          |
| AI 对话回复     | 导出完成后 AI 调用 `task_timing.get_current()` 获取三字段并展示                         |

### 16.4 AI 交互模式强制行为

AI 在单任务交互模式（用户临时提出导出需求）下必须：

1. **接到导出需求后、开始 AskUserQuestion 确认前**，调用
   `task_timing.mark_task_start()`（若未调用，`dispatch()` 入口会自动标记兜底）。
2. **每次 AskUserQuestion 提问前**调用 `task_timing.begin_confirmation_wait()`；
   **用户回答并调用 `register_confirmed_with_value()` 注册后**调用 `task_timing.end_confirmation_wait()`。
   系统据此把用户确认等待时长从任务用时中剔除。
3. **导出完成后**调用 `task_timing.get_current()` 获取任务开始时间、任务结束时间、任务用时，
   并在对话回复中明确展示（格式见 §16.1）。
4. 任务失败或门禁阻断后重试前，调用 `task_timing.clear()` 清空计时（`dispatch()` 异常路径会自动清空）。

### 16.5 与 §15 历史任务隔离机制的关系

`task_timing` 状态为进程级单例；批量模式下 `agent.py` 在每执行一个任务前调用
`task_timing.clear()`，确保任务计时不跨任务污染，与 §15"完全隔离范围"一致。

---

## 17. 智能体适配与执行路径规范（v2.9 新增，2026-08-04 三智能体报错修复）

> 本章为 v2.9 新增，落地三智能体（DeepSeek / GLM / Minimax）报错修复后的跨智能体通用规范。
> 详细规范条款见 [数据提取规范 §E/F/G/H](2、业务数据导出/数据提取规范.md#智能体适配与执行路径规范v54-新增2026-08-04-三智能体报错修复)。

### 17.1 Python/pandas 版本动态适配（DeepSeek 修复）

**问题根因**：DeepSeek 智能体执行环境为 pandas 3.0+，字符串列默认 dtype 由 `object` 改为 `str`，
导致 `data_extraction_utils.py::dedupe_sub_product_by_main_flag` 中 `df_temp[main_flag_col].dtype == 'object'`
判断失败，中文"是/否"场景未走 map 分支，去重逻辑误删记录。

**修复方案**：

- 新增 [scripts/version_compat.py](scripts/version_compat.py)：
  - `get_pandas_version()`：检测当前 pandas 版本
  - `is_string_like_dtype(series)`：统一字符串 dtype 判定（兼容 `object` / `str` / `string` 三种写法）
- 强制使用范围：所有 dtype 判断逻辑必须通过 `is_string_like_dtype()`，禁止散落 `dtype == 'object'`

**AI 执行要求**：

- 编写新代码涉及 dtype 判断时，**必须**调用 `version_compat.is_string_like_dtype()`
- 涉及 `main_flag` 中文"是/否"转换时，**必须**先判定 dtype 再选择 map 分支
- 详见 [数据提取规范 §E](2、业务数据导出/数据提取规范.md#e-pythonpandas-版本动态适配规范deepseek-修复)

### 17.2 数据完整性校验机制（GLM 修复）

**问题根因**：GLM 智能体导出"城商理财公司现金管理类产品"任务时，待查产品 SQL 未应用 `survival_type`
过滤，导致 79% 已到期产品 + 募集失败产品被包含；检查报告未提示数据缺失风险。

**修复方案**：

- 新增 [scripts/data_integrity_checker.py](scripts/data_integrity_checker.py)：完整性校验函数
  - IC-1 存续过滤校验、IC-2 去重键校验、IC-3 字段命名校验、IC-4 关键字段非空校验、IC-5 表头元数据校验
  - v1.4.0：新增**到期表现主题专用「到期日区间校验」**（`DI-EXPIRY-001`）——按**到期含义**判定「到期日 ∈ [A,B]（**两端包含**）」：产品到期=「产品实际结束日期」、投资周期到期=「投资周期结束日期」；该主题**不套用 IC-1 存续过滤校验**（存续口径"结束日期 > 区间起点"会把"区间起点当天正常到期"误报为 critical）；到期含义经检查上下文 `product_scope.maturity_caliber` 传入（来自强制确认项「到期含义」），并保留募集失败核查（独立校验项「募集失败校验」，`DI-SURVIVAL-002`）
  - v1.1.0 曾新增募集情况一致性校验（DI-CONSISTENCY-001）；v3.2（v1.3.0）**已移除**——"未成立"仅是募集情况说明的状态标签，未成立产品带日期/规模属正常数据形态，不构成矛盾
- 集成到 [scripts/data_check_analyzer.py](scripts/data_check_analyzer.py)：导出后自动调用
- 检查报告模板新增"数据完整性提醒"模块：通过 `check_report_generator.py::_build_integrity_reminder_section()` 自动注入

**AI 执行要求**：

- Step 7 数据检查阶段，**必须**触发 `run_integrity_checks(df, context, excel_path)`
- 检查报告中**必须**包含"数据完整性提醒"模块（自动注入，无需手动添加）
- 待查产品 SQL **必须**按 `survival_type` 应用存续过滤（point/range/no_filter 例外）
- **"未成立"（=1）不属于存续过滤范畴**（存续判定仅排除募集失败=5）：未成立产品带成立日期/规模属**正常数据形态**，**不得**判定为"存续过滤未应用"，也**不得**提示任何数据矛盾（v3.2，理财公司存续产品导出复盘，详见 [数据提取规范 §F](2、业务数据导出/数据提取规范.md#f-数据完整性校验机制规范glm-修复)）
- 详见 [数据提取规范 §F](2、业务数据导出/数据提取规范.md#f-数据完整性校验机制规范glm-修复)

### 17.3 任务执行路径标准（三智能体路径优化）

**问题根因**：多主题任务采用路径1（全量导出后筛选）导致查询成本高、内存占用大、跨主题数据拼接易错。

**修复方案**：

- 新增 [scripts/batch/task_path_config.py](scripts/batch/task_path_config.py)：
  - `PathType` 枚举（路径1 / 路径2）
  - `recommend_path(...)`：根据任务分类、机构、主题数等自动推荐路径
  - 多主题任务**强制返回路径2**
- 在 [多业务主题任务拼接底层逻辑.md §9](2、业务数据导出/多业务主题任务拼接底层逻辑.md#9-任务执行路径标准v12-新增2026-08-04-智能体路径优化) 文档化两种路径定义与标准规定

**AI 执行要求**：

- 多主题任务**必须**采用路径2（先限制后导出）
- 路径1 仅在以下场景允许：全市场导出 / 用户明确要求数据复用 / 迭代筛选
- 编排多主题任务前，**必须**调用 `recommend_path(...)` 确认路径
- 详见 [数据提取规范 §G](2、业务数据导出/数据提取规范.md#g-任务执行路径标准规范三智能体路径优化)

### 17.4 Minimax 底层逻辑修复（Minimax 问题 1/3/4/5 修复）

**问题根因**：

- 问题1：概览 sheet 同名冲突，openpyxl 自动加后缀"1"导致概览位置错乱
- 问题3：`generate_and_save_overview` 接收到的 `df_summary` 为概览 sheet 读回而非主汇总表，字段列表为空
- 问题4：`dedupe_sub_product_by_main_flag` 同 `(product_code, sale_code)` 下多条 main_flag=0 记录被静默丢弃
- 问题5：`export_balance.py::rename_map` 中 `asset_amount` → `存续规模（元）` 与白名单 `EXPORT_AMOUNT_COLS` 冲突

**修复方案**：

- [scripts/export_overview.py](scripts/export_overview.py)：写入前先删除同名 sheet；新增 `df_summary` 形状校验
- [scripts/export_balance.py](scripts/export_balance.py)：`rename_map` 统一使用"（万元）"后缀
- [scripts/data_extraction_utils.py](scripts/data_extraction_utils.py)：`dedupe_sub_product_by_main_flag` 新增 main_flag=0 重复告警

**AI 执行要求**：

- 调用 `generate_and_save_overview` 时，`df_summary` 参数**必须**传入主汇总表 DataFrame（非概览 sheet 读回）
- 字段映射 `rename_map` 中规模字段**必须**统一使用"（万元）"后缀
- 详见 [数据提取规范 §H](2、业务数据导出/数据提取规范.md#h-minimax-底层逻辑修复规范minimax-问题-135-修复)

---

## 18. 范围下沉规范（v3.0 新增，2026-08-04 全市场基础表全量加载瓶颈修复）

> 本章为 v3.0 新增，针对"全市场基础表全量加载"性能瓶颈，规定所有导出任务必须将范围限制下沉到待查集合 SQL。
> 详细规范条款见 [数据提取规范 §I](2、业务数据导出/数据提取规范.md#i-待查集合-sql-范围下沉规范强制)。

### 18.1 问题根因

**瓶颈**：部分导出脚本的"待查产品集合 SQL"仅下沉了 `org_ids` 和 `survival_type`，未下沉 `field_filters`（风险等级/投资性质等），导致：

- 待查集合包含大量将被 Python 层过滤掉的产品
- 年份分表查询批次增多（1000/批 → 100+ 批次/年表）
- 基础信息表加载量增大（`_query_scoped` 按全量 sub_id 加载）
- 内存占用高、执行时间长

**影响范围**：

- `export_balance.py`：`all_products_sql` 缺 `field_filters` 下沉
- `export_net_value.py`：`sql_sub` 缺 `field_filters` 下沉
- `export_underlying_asset_v2.py`：`sql_sub` 缺 `survival_type` 下沉

### 18.2 修复方案

**统一构建器**：新增 [scripts/scoped_query_builder.py](scripts/scoped_query_builder.py)

- `build_product_scope_sql(org_ids, survival_type, target_date, date_range, field_filters, ...)`：统一构建待查集合 SQL
- `build_org_scope_sql(org_ids, bank_classification)`：统一构建机构表查询 SQL
- 所有过滤条件在 SQL 层 AND 组合，不分步加载

**已更新的导出脚本**：

- [export_balance.py](scripts/export_balance.py)：`all_products_sql` 改用统一构建器，新增 `field_filters` 参数
- [export_net_value.py](scripts/export_net_value.py)：`sql_sub` 改用统一构建器，新增 `field_filters` + `survival_type` 参数
- [export_underlying_asset_v2.py](scripts/export_underlying_asset_v2.py)：`sql_sub` 改用统一构建器，新增 `survival_type` 参数

### 18.3 AI 执行要求

- 编写新的导出脚本时，待查集合 SQL **必须**通过 `build_product_scope_sql()` 构建
- 禁止 `SELECT * FROM lh_dc_wealth_sub_product WHERE valid=1` 全量加载
- 禁止"先全量加载再 Python 层过滤"的反模式
- 所有用户确认的过滤条件（机构/存续/风险等级/投资性质等）**必须**全部下沉到 SQL
- 详见 [数据提取规范 §I](2、业务数据导出/数据提取规范.md#i-待查集合-sql-范围下沉规范强制)

### 18.4 效率提升预估

| 场景                | 优化前                   | 优化后                 | 提升倍数  |
| ----------------- | --------------------- | ------------------- | ----- |
| 城商理财公司 + 时点存续     | 10万+ sub_id → 100+ 批次 | ~3000 sub_id → 3 批次 | ~30x  |
| 全市场 + 风险等级 3      | 10万+ sub_id → 100+ 批次 | ~2万 sub_id → 20 批次  | ~5x   |
| 指定机构 + 投资性质=现金管理类 | 10万+ sub_id → 100+ 批次 | ~500 sub_id → 1 批次  | ~100x |

---

## 19. 定向重导与精细化管理优化（v4.0 新增，2026-08-17 检查未通过重导成本优化）

> **问题背景**：检查规则未通过时，旧流程需整体重新导出，导致时间与 token 资源大量浪费。
> 本章建立"问题定位 → 影响范围分析 → 定向重导计划 → 定向覆盖合并"闭环机制，
> 实现定向修复与选择性导出，显著降低重导成本。

### 19.1 三种问题处理机制

| 机制 | 触发场景 | 处理方式 | 计划类型 |
|---|---|---|---|
| 共性列数据问题 | 检查发现某一列存在系统性共性问题（如某字段覆盖率 ≥ 50% 且单字段主导） | 仅定向补导受影响产品的受影响字段，其余列/产品原样保留 | `column_patch` |
| 特定产品数据问题 | 检查发现部分产品的特定数据存在问题 | 按子产品ID/产品ID 精确重导受影响产品，未涉及产品直接复用 | `product_patch` |
| 产品范围问题 | 检查发现产品范围界定有误（合规性规则，如发行机构/存续状态/维度/统计日期） | 重界定产品范围，重叠产品直接复用已有导出结果，仅补差重导 | `scope_rebuild` |

### 19.2 核心模块

`scripts/targeted_reexport.py`（独立模块，不依赖数据库连接，可独立测试）：

| 函数 | 职责 |
|---|---|
| `localize_problems_from_appendix()` | 问题定位：解析检查附表，聚合受影响产品（子产品ID/产品ID/登记编码）与异常字段 |
| `analyze_impact()` / `classify_issue_type()` | 影响范围分析：按覆盖率与规则类别分类三类问题 |
| `build_reexport_plan()` | 定向重导计划：生成最小重导范围 + 可复用（重叠）产品范围 |
| `merge_patch()` | 定向覆盖合并：以原导出为基底，仅覆盖受影响行/字段，重叠产品直接复用 |
| `query_basic_info_subset()` | 参考执行器：基础信息主题子集查询（仅受影响产品 + 受影响字段） |
| `run_targeted_reexport()` | Step 10 联动主入口：定位→分析→计划→重导→合并闭环 |

### 19.3 AI 执行要求（强制）

1. **优先定向重导**：检查未通过需要重导时，**优先**走定向重导机制（仅受影响产品/字段），
   **严禁**无条件整体重新导出。
2. **定位来源**：以检查附表（`{export_name}_检查附表_{timestamp}.xlsx`）为准，
   `localize_problems_from_appendix()` 自动聚合受影响产品与字段。
3. **范围复用**：原导出中未涉及的产品与字段**必须**直接复用（`merge_patch` 定向覆盖），
   避免重复查询与导出。
4. **主题适配**：基础信息主题可用默认 `query_basic_info_subset()`；
   其他主题需注入主题定向查询函数（`query_fn`，签名与 `run_targeted_reexport.query_fn` 一致）。
5. **产物落盘**：与原导出同目录生成
   `{export_name}_定向重导计划_{timestamp}.md`（计划书）与
   `{export_name}_定向重导_{timestamp}.xlsx`（合并后文件）。
6. **复检闭环**：合并后需对受影响规则定向复检，验证异常清零且不引入新回归。
7. **CLI 入口**：`python scripts/targeted_reexport.py --appendix <附表路径> --original <原导出路径>`
   （`--plan-only` 仅生成计划书）。

### 19.4 效率提升预估

| 场景 | 旧流程 | 新机制 | 提升 |
|---|---|---|---|
| 某字段共性异常（100 个产品） | 整体重导全部产品+字段 | 仅重导 100 个产品 + 该字段 | 重导数据量显著下降 |
| 少数产品数据异常（10 个） | 整体重导 | 按子产品ID 重导 10 个 | 数据量 ↓99%+ |
| 产品范围界定有误 | 整体重导 | 重叠产品直接复用，仅补差 | 数据量 ↓ 至差集 |

> **契约测试**：`scripts/batch/tests/test_targeted_reexport.py`（27 条用例）冻结三类机制与合并行为（含 2026-09-15 新增 2 条 `dtype=str` 基底覆盖/追加用例）。
> **pandas ≥3.0 兼容（2026-09-15，`targeted_reexport.py` v1.0.1）**：原导出底稿以 `dtype=str` 读入，
> pandas ≥3.0 下为**严格** `str`（Arrow 字符串）dtype，`merge_patch()` 写入数值补丁会抛
> `TypeError: Invalid value ... for dtype 'str'`；v1.0.1 对"基底字符串列 + 数值补丁"的列放宽为
> object（恢复 pandas 2.x 既有混合承载行为），其余列 dtype 不变，不改变合并语义。
> **与既有规范关系**：本机制不改变"检查未通过须闭环"原则（Step 10 不可跳过），
> 仅优化"重导复核"的执行粒度；与 §15 历史任务隔离机制兼容（定向重导产物独立落盘）。

---

## 20. 样例数据检查（导出前置环节，v3.24 新增）

> **版本**：v3.24 新增（2026-09-23）
> **适用范围**：**交互式单任务**导出（AI 对话驱动）；批量/脚本模式不启用（无人在环，按"不启用"处理）。
> **定位**：参数**全部确认（最终确认 CONFIRM）之后**、全量导出之前，追加的"是否需要样例数据检查"环节。
> **实现**：`scripts/sample_data_check.py`（共享模块）+ `scripts/query_engine.py::export_unified_excel(sample_rows=...)` + `scripts/batch/task_router.py::dispatch(sample_mode=...)`。
> **编码**：`sample_data_check.py`（v1.0.0）、`query_engine.py`（v3.4，新增 `sample_rows`）、`task_router.py`（v1.2，新增 `sample_mode`/`sample_rows`）。
> **门禁细节**见 §8.5；Skill 侧见 `zhiping-data-export` SKILL §2.1.3 [Phase 4]/[Phase 5]、`references/export_checklist.md` §1.4。

### 20.1 目标

在错误的参数（口径/机构/日期/字段）下**不产出全量产物与检查报告**，通过"先导出前 30 条样例供用户目视核对"提前暴露问题，
避免用户拿到错误的全量数据后才返工（减少无效重导与 token 消耗）。

### 20.2 流程

```
[最终确认 CONFIRM]
  ↓ 询问：是否需要导出样例数据检查？
      ① 是 → dispatch(task, sample_mode=True, sample_rows=30)
              ↓ 询问：样例数据是否正确？
                   ① 正确 → dispatch(task)  全量导出（正常 Steps 3-10）
                   ② 有误 → 暂停：不产出全量；提示用户调整描述 或 中断任务，等待会话重新发起
      ② 否 → dispatch(task)  全量导出
```

### 20.3 口径与产物

| 维度 | 说明 |
|------|------|
| 样例条数 | 默认 **30** 条（`sample_data_check.SAMPLE_ROWS_DEFAULT`），经 `sample_rows` 可调 |
| 样例产物 | `{export_name}_导出_{timestamp}_样例.xlsx`（`export_unified_excel` 样例模式自动重命名），**不覆盖**全量产物 |
| 取数口径 | 与全量**同一取数与字段处理管线**（样例 = 真实输出前 N 条前缀）；样例模式**关闭数据检查与参考 sheet** |
| 底稿标注 | 数据底稿 A2 行标注"（样例）：…前 N 条（全量共 M 条）" |
| 查询成本 | 样例阶段查询范围与全量一致（保证前缀一致性）；价值在"提前暴露问题、不产出全量产物"，非缩短单次查询 |

### 20.4 确认留痕与门禁（强制）

- **决策/结论**以**动态确认记录**写入 `confirmation_status`（与 `歧义词_*_筛选逻辑` 同类）：`样例数据检查`＝`yes`/`no`、`样例数据检查结果`＝`approved`/`rejected`。
  **不新增** `confirmation_checklist._ITEMS` 确认项（故确认项总数/必填项数等运行时计数不变）。
- **登记必须经 AskUserQuestion**（`source='user'`）；批量/脚本预置走 `source='batch'`。**严禁**脚本伪造 `source='user'`。
- **门禁**（`dispatch()` 自动执行）：交互式（`require_user_source=True`）未登记决策即**阻断**（必须先问用户）；
  决策=是但结论非"无误"时抛 `SampleNotVerifiedError`（暂停）；决策=否或样例导出阶段放行。

### 20.5 批量/脚本兼容

- 批量（`batch_runner.py`）与脚本预置不启用样例环节：未登记决策时门禁按"不启用"放行（向后兼容，`require_user_source=False`）。
- 全量导出前 `dispatch` 会**清除**任务上的样例标记（`sample_data_check.clear_sample_mode`），防止同一 task 字典复用导致全量被截断。

### 20.6 契约测试

- `scripts/test_sample_data_check.py`（23 用例）：取值归一 / 路径派生 / 样例标记 / 门禁组合 / `dispatch`·`export_unified_excel` 参数签名。

> **与既有规范关系**：不改变任何取数口径、字段定义、单位与检查规则；不改变 10 步主干（样例为 Step 2 后置子环节）；与 §15 历史任务隔离机制兼容（决策/结论随任务清空）。
