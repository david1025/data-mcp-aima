# export_overview 模块历史变更记录

> 本文档记录 `scripts/export_overview.py` 模块的历史变更，与主文件头部的修订历史同步维护。

---

## v2.6.1（2026-09-25）

### 新增无独立指标日期标签

- `FIELD_LABELS['date_method']` 新增 `not_applicable（基础信息无独立指标日期）`。
- 用于指定产品基础信息导出，避免概览把无指标日期任务误写为 `exact_date` 或未知方式。
- 配套指定产品适配器显式传递 `survival_type='no_filter'`，不改变其他主题默认行为。
- 2026-09-28 补充：`__version__` 常量由 `'2.6.0'` 对齐为 `'2.6.1'`（源文件头部 docstring 与本记录此前已记 v2.6.1，`__version__` 常量此前遗漏未同步）。依据来源：2026-09-28 代码/README 一致性修复任务。

## v2.6（2026-08-28）

### generate_shelf_export_overview 新增 date_method 参数（指标日期方式可配置）

**变更背景**：货架概览 sheet「指标日期方式」被 `config` 硬编码为 `exact_date`（取统计日当天），与用户确认的 `latest_before`（统计日前最近一条）不一致，导致概览与检查报告「指标日期方式」互相矛盾。

**修改函数**：

| 函数 | 变更内容 |
|------|---------|
| `generate_shelf_export_overview()` | 新增 `date_method: str = 'exact_date'` 参数，`config['date_method']` 由硬编码 `'exact_date'` 改为取值 `date_method` |
| `export_app_daily_products.build_overview_sheet()` | 调用概览生成器时传 `date_method='latest_before'` |

**兼容性**：✅ 向后兼容。默认值 `'exact_date'` 与旧行为完全一致；仅显式传入 `date_method` 的调用方（如本次每日货架导出）会改显示 `latest_before`。

**生效版本**：`export_overview.py` v2.6.0（配合 `export_app_daily_products.py`）

---

## v2.5（2026-08-13）

### 用户原始需求"所有主题全覆盖"（root-cause 修复）

**变更背景**：2026-08-12 v2.4 上线"提示词缺失告警"后，用户反馈货架主题导出概览出现"提示词缺失告警：本导出概览未记录用户输入的提示词内容"。根因核查发现：货架概览包装器 `generate_shelf_export_overview()` 未透传 `user_requirement`/`task`，任何调用方（含标准 dispatch 路径）都无法把用户需求文字传入概览，告警必然触发。2026-08-13 用户要求**从根源上完善——所有业务主题都必须记录"用户原始需求"**。

**修改内容**：

| 模块 | 变更内容 |
|------|---------|
| `scripts/confirmation_status.py` | 新增进程级"当前任务需求描述"注册表：`register_task_requirement(text)` / `get_task_requirement()`；`clear_all()` 联动清空（任务隔离 §15） |
| `scripts/batch/task_router.py::dispatch()` | 入口自动注册 `task['任务内容']` 为当前任务需求描述（标准路径全覆盖） |
| `export_overview.build_user_requirement()` | 新增 v2.5 兜底：`task`/`user_requirement` 均未提供需求文字时，从 `get_task_requirement()` 拉取；仍为空才落入 v2.4 缺失告警 |
| `export_overview.generate_shelf_export_overview()` | 新增 `user_requirement` / `task` 透传参数（与 `generate_and_save_overview` 能力对齐） |

**数据来源优先级（v2.5 修订）**：

| 优先级 | 需求描述来源 |
|--------|-------------|
| 1 | 显式传入的 `user_requirement['需求描述']`（或别名 `原始需求`） |
| 2 | `task['任务内容']` 推导 |
| 3 | **进程级注册表 `get_task_requirement()`（v2.5 新增）** |
| 4 | v2.4 缺失告警占位（仅以上均无时） |

**兼容性**：✅ 向后兼容。显式传参行为不变；未传参的货架类导出从"必然告警"改善为"自动记录 dispatch 任务内容/单任务脚本注册的需求文字"。

**生效版本**：`export_overview.py` v2.5.0（联动 `confirmation_status.py`、`task_router.py`）

---

## v2.2（2026-08-03）

### 新增任务计时三字段（任务开始时间 / 任务结束时间 / 任务用时）

**变更背景**：导出概览 sheet"三、核心信息"需新增时间相关字段，用于追溯导出任务的实际执行时间。

**修改函数**：

| 函数 | 变更内容 |
|------|---------|
| `generate_overview()` | 从 `task_timing.get_current()` 注入三个时间字段（任务开始时间/任务结束时间/任务用时）到概览 dict，自动展示在 Excel 概览 sheet"三、核心信息" |
| `generate_overview_md()` | "三、核心信息"核心字段列表新增任务开始时间/任务结束时间/任务用时 |

**格式约定**：
- 任务开始时间 / 任务结束时间：`YYYY-MM-DD HH:MM:SS`
- 任务用时：任务结束时间 - 任务开始时间，剔除用户确认等待时间；不足一小时仅显示分钟和秒，不足一分钟仅显示秒数

**兼容性**：✅ 向后兼容，仅新增字段，原概览字段顺序与内容不变。

**生效版本**：`export_overview.py` v2.2.0（联动 `scripts/task_timing.py`）

---

## v2.1（2026-08-02）

### 确认记录兜底（DeepSeek 问题 1 共享层修复）

**变更背景**：`export_balance.py` 已实现"优先消费 confirmation_status 注册表"，但共享层 `build_confirmation_log()` 在调用方未显式传入 `confirmation_log` / `confirmation_records` 时（如固定费率、净值等主题调用 `generate_and_save_overview` 仅传 `task`），概览"需求确认记录"为空，未覆盖全部确认项（含最终确认）。

**修改函数**：

| 函数 | 变更内容 |
|------|---------|
| `build_confirmation_log()` | 新增优先级 3 兜底：`confirmation_log` / `confirmation_records` 均未传入时，自动从 `confirmation_status.get_records()` 拉取，保证所有导出主题概览确认记录覆盖全部确认项（含最终确认） |

**数据来源优先级（v2.1 修订）**：

| 模块 | 优先级 1 | 优先级 2 | 优先级 3 |
|------|---------|---------|---------|
| 需求确认记录 | 显式传入的 `confirmation_log` 列表 | 显式传入的 `confirmation_records` 注册表 | **自动从 `confirmation_status.get_records()` 拉取（v2.1 新增）** |

**兼容性**：
- ✅ 向后兼容：仅新增兜底分支，显式传参行为不变
- ✅ 不传参时行为从"概览确认记录为空"改善为"自动覆盖全部已注册确认项"

**生效版本**：`export_overview.py` v2.1.0

---

## v2.0（2026-07-29）

### 新增"用户原始需求"和"需求确认记录"模块

**变更背景**：原概览仅包含核心导出信息（机构范围、统计日期、存续定义、维度等），缺乏对用户原始需求和需求确认过程的记录。需要完整呈现用户提交的需求内容（包括背景信息和特殊要求）以及 AI 通过 AskUserQuestion 与用户的完整交互过程，提升文档的可读性和参考价值。

**新增函数**：

| 函数 | 用途 |
|------|------|
| `build_user_requirement(task, user_requirement)` | 构建"用户原始需求"模块数据 |
| `build_confirmation_log(confirmation_records, confirmation_log, task_no)` | 构建"需求确认记录"模块数据 |

**修改函数**：

| 函数 | 变更内容 |
|------|---------|
| `generate_overview()` | 新增 `user_requirement` / `confirmation_log` / `task` / `confirmation_records` 参数；生成 `_user_requirement` 和 `_confirmation_log` 内部字段 |
| `add_overview_sheet()` | 新增"一、用户原始需求"和"二、需求确认记录"两个分区，核心信息调整为"三、核心信息"，字段列表调整为"四、字段列表" |
| `generate_overview_md()` | 新增"一、用户原始需求"和"二、需求确认记录"两个章节，核心信息调整为"三、核心信息" |
| `generate_and_save_overview()` | 新增 `user_requirement` / `confirmation_log` / `task` / `confirmation_records` 透传参数 |

**用户原始需求模块字段**：

| 字段 | 说明 |
|------|------|
| 任务序号 | 任务在任务管理表中的序号 |
| 任务分类 | 11 类业务模块之一 |
| 任务主题 | 任务的主题描述 |
| 任务内容 | 任务的完整内容描述 |
| 导出文件路径 | 用户指定的导出文件路径 |
| 需求描述 | 用户提交的完整需求文字 |
| 背景信息 | 相关背景信息 |
| 特殊要求 | 特殊要求列表 |
| 提交时间 | 需求提交时间戳 |
| 提交方式 | AskUserQuestion / 批量任务表 / 命令行参数 |

**需求确认记录模块字段**：

| 字段 | 说明 |
|------|------|
| 序号 | 问答序号 |
| 主题 | 确认项主题（如"通用确认项"、"底层资产确认项"等） |
| 确认项 | 确认项名称（如"产品维度"、"存续产品模式"等） |
| 问题 | AI 提出的确认问题（仅显式传入时有值） |
| 回答 | 用户的具体回答内容 |
| 来源 | 👤 user / 🔧 default / 📦 batch |
| 时间戳 | 确认时间 |

**数据来源优先级**：

| 模块 | 优先级 1 | 优先级 2 |
|------|---------|---------|
| 用户原始需求 | 显式传入的 `user_requirement` 字典 | 从 `task` 字典推导（批量执行模式） |
| 需求确认记录 | 显式传入的 `confirmation_log` 列表 | 从 `confirmation_status.get_records()` 推导 |

**调用方变更**：

| 调用方 | 变更内容 |
|--------|---------|
| `scripts/query_engine.py::export_unified_excel()` | 在调用 `generate_and_save_overview()` 时透传 `task_context` 和 `confirmation_records`（从 `confirmation_status.get_records()` 获取） |

**规范变更**：
- [数据提取规范.md](../../2、业务数据导出/数据提取规范.md) 规范 33 升级为 v2.0，概览内容新增"用户原始需求"和"需求确认记录"两个模块

**兼容性**：
- ✅ 向后兼容：新增参数均为可选参数（默认 None），不传参时行为与 v1.2 一致
- ✅ 当 `user_requirement` / `confirmation_log` / `task` / `confirmation_records` 均未提供时，概览不展示这两个新模块，仅展示核心信息（与 v1.2 行为一致）

---

## v1.2（2026-07-22）

### 现金管理类产品导出专用字段解释

- 新增 `yield_7d_source` / `scale_dimension` / `scale_caliber` / `scale_lookback_mode` 四个字段的中文解释
- 应用于现金管理类产品导出场景的概览生成

---

## v1.1（2026-07-20）

### 字段中文解释注册表机制

- 新增 `register_label()` 函数，支持动态注册字段中文解释
- 新增 `_report_unknown_label()` 函数，遇到未知枚举值时自动报警并写入待补充清单文件
- 未知枚举值报警输出文件：`exports/_pending_field_labels.md`

---

## v1.0（2026-07-18）

### 模块创建

- 初版：实现导出概览生成功能
- `generate_overview()`：生成概览数据字典
- `add_overview_sheet()`：向 Excel Workbook 添加概览 sheet
- `generate_overview_md()`：生成独立的 MD 概览文档
- `generate_and_save_overview()`：一键生成（Excel sheet + MD 文档）
