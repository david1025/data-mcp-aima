# 业绩比较基准主题快速导航

> **主题**：业绩比较基准
> **版本**：v1.13（版本对齐主文档 [业绩比较基准导出底层逻辑.md](业绩比较基准导出底层逻辑.md)）
> **创建日期**：2026-08-13
> **核心原则**：常规业务场景仅使用汇总表 `lh_dc_wealth_benchmark_summary`；仅在明确特殊查询要求时才联合其他数据表
> **权威指南**：[AI导出任务执行流程指南](../../AI导出任务执行流程指南.md)（执行规范一律以该指南为准）
> **最后更新**：2026-10-13（版本对齐主文档 v1.13）

## 执行约束（以指南为准）

- 任务执行必须走 `dispatch()` 路由，经确认项门禁（通用必填确认项 + 本主题"统计时间类型"专项确认，必填项以 `MANDATORY_ITEMS` 为准）后放行
- AI 禁止绕过 `dispatch()` 直接调用导出函数；导出函数已内嵌 `check_mandatory_gate()` 兜底拦截
- 导出产物完整集：导出 xlsx + 概览 MD + 检查报告 MD + 检查附表 xlsx + 日志 + 任务代码（规范 37/38/39）
- 主题适配器 `scripts/batch/adapters/benchmark.py`（`_exec_benchmark`）已创建并注册（2026-09-07 落地：`TASK_CATEGORY_MAP['业绩比较基准']`→`_exec_benchmark`，`_ADAPTER_MODULE_MAP['_exec_benchmark']`→`'benchmark'`）

## 核心文档

| 文档 | 用途 |
|------|------|
| [业绩比较基准导出底层逻辑.md](业绩比较基准导出底层逻辑.md) | 完整的导出逻辑、数据源、字段规范、处理规则 |

## 相关代码

| 代码 | 用途 |
|------|------|
| [export_benchmark.py](../../scripts/export_benchmark.py) | 导出入口（汇总 / 数值型 / 指数型公式） |
| [benchmark_utils.py](../../scripts/benchmark_utils.py) | 共享工具（日期筛选、字典转义、公式解析、浮动还原） |
| [test_benchmark_utils.py](../../scripts/test_benchmark_utils.py) | 单元测试（以运行时测试为准） |

## 数据表体系

| 数据表 | 定位 | 启用条件 |
|--------|------|----------|
| `lh_dc_wealth_benchmark_summary` | 业绩比较基准汇总表（**核心**） | 常规业务场景查询仅需使用此表 |
| `lh_dc_wealth_benchmark_numeric` | 数值型业绩比较基准历史数据表 | 仅用户明确指定需单独查询数值型明细时 |
| `lh_dc_wealth_benchmark_index` | 指数型业绩比较基准历史数据表 | 仅结构化公式解析查询（如查询指数构成） |
| `lh_dc_wealth_benchmark_floating` | 指数型业绩比较基准浮动部分表 | 配合指数型上下限浮动调整 |

## 关键规则速览

### 日期筛选（按统计时间类型严格执行）

| 统计时间类型 | 筛选条件 |
|-------------|----------|
| 时点（point） | `benchmark_start_date ≤ 统计日期 ≤ benchmark_end_date` |
| 区间（interval） | `benchmark_start_date ≤ 统计周期结束日期 AND benchmark_end_date ≥ 统计周期开始日期` |

### 指数型业绩比较基准（lh_dc_wealth_benchmark_index）

- 按序号（`serial_number`）对结果**有序拼接**
- 按 `index_id × weight_value` 方式**求和运算**
- `is_range`：1=下限，2=上限
- `weight_value` 存储时**已×100**；为空默认取 **100**

### 浮动调整值（lh_dc_wealth_benchmark_floating）

- 存储指数型上下限需额外添加的浮动调整值
- 存储值**已×100**，使用时需注意还原计算（`restore_floating_value` ÷100 还原为小数）

### 导出统一规范

- **通用强制字段**：必须包含 `benchmark_form` 和 `official_benchmark_form`
- **汇总表必备字段**（`lh_dc_wealth_benchmark_summary` 导出）：必须包含生效日期 `benchmark_start_date`、结束日期 `benchmark_end_date`、下限 `benchmark_min`、中枢 `benchmark_middle`、上限 `benchmark_max`、公式 `conclusion`，并按**表结构顺序**导出（`reorder_summary_columns`）
- **转义要求**：`benchmark_form` / `official_benchmark_form` 按系统字典表 `lh_dc_wealth_constant_dict` 中文转义（`dict_type='benchmark_form'` / `'official_benchmark_form'`）

## 快速开始

```python
from export_benchmark import export_benchmark_summary

# 时点查询（常规场景）
df = export_benchmark_summary(
    stat_type='point',
    stat_date='2026-06-30',
    output_path='exports/业绩比较基准_导出_20260813.xlsx',
)
# 返回结果已含字典原地转义的中文列（benchmark_form / official_benchmark_form 已回填中文，不再保留英文标签列）
```

## 常见任务类型

| 场景 | 入口 |
|------|------|
| 常规业绩比较基准查询 | `export_benchmark_summary()`（仅汇总表） |
| 数值型业绩比较基准明细 | `export_benchmark_numeric()`（用户明确指定时） |
| 指数构成公式解析 | `export_index_benchmark()`（结构化公式解析查询时） |

## 维护责任人

- 主题负责人：业绩比较基准组
- 维护人：开发组
- 最后更新：2026-09-18
