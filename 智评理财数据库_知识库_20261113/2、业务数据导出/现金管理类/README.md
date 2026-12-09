# 现金管理类主题快速导航

> **主题**：现金管理确认项
> **版本**：v2.7
> **创建日期**：2026-07-26
> **最后更新**：2026-10-13（版本对齐主文档 v2.7）

## 核心文档

| 文档 | 用途 |
|------|------|
| [现金管理类导出底层逻辑.md](现金管理类导出底层逻辑.md) | 完整的现金管理类导出逻辑（含规模） |

## 相关代码

| 代码 | 用途 |
|------|------|
| `cash_mgmt_utils.py` | 现金管理类工具函数 |
| `test_cash_mgmt_utils.py` | 单元测试 |

## 数据源

| 表名 | 用途 |
|------|------|
| `lh_dc_wealth_product_net_worth_history_{年份}` | 万份收益 + 披露的近7日年化 |
| `lh_dc_wealth_annualized_compound_return_{年份}` | 复利计算的近7日年化 |
| `lh_dc_wealth_product_balance_{年份}` | 母产品规模 |
| `lh_dc_wealth_product_sub_balance_{年份}` | 子产品规模 |
| `lh_dc_wealth_sub_product` | 子产品基础信息（investment_type=5 筛选） |

## 确认流程

> 现金管理类为**叠加/派生主题**（基于 净值数据 / 存续规模），**不作为独立任务分类**路由
> （见 [AI导出任务执行流程指南.md](../../AI导出任务执行流程指南.md)）。因此：
> - **主题必填项**：只要涉及现金管理类主题，即确认「现金管理确认项」——近7日年化收益率数据源；
> - **条件项**：规模口径仅在**确实涉及规模数据**时确认（仅导出基本信息时**不**确认规模口径）。

```
[Step A] 现金管理类识别
  └─ investment_type=5 筛选

[Step B] 收益率数据源选择（披露值/复利计算值/用户输入）
  └─ 主题必填：涉及现金管理类主题即确认（现金管理确认项；"现金管理/万份收益/近7日年化"关键词触发）

[Step C] 规模口径（参见存续规模确认项联动）
  └─ 条件触发：仅当导出涉及规模数据（规模数据分类 或 "存续规模/披露规模"关键词）

[Step D] 数据导出
```

## 字段顺序

> 完整导出字段（列数与字段构成）以 `cash_mgmt_utils.CASH_MGMT_EXPORT_FIELDS` 运行时注册为准，本 README 不手写维护列数。

```
产品基本信息（21 字段）
  -> 万份收益统计日期
  -> 最新万份收益
  -> 收益率统计日期
  -> 近7日年化收益率（%）
  -> 存续规模统计日期        ← 规范30：统计日期在指标列之前
  -> 存续规模（万元）         ← 与存续规模主题联动
  -> 人民币计价规模（万元）
  -> 存续规模来源             ← asset_amount_source
```

## 排除字段

| 排除字段 | 原因 |
|---------|------|
| 最新单位净值 | 现金管理类产品不关注单位净值 |
| 最新累计净值 | 现金管理类产品不关注累计净值 |

## 近7日年化双数据源机制

| 对比项 | 披露值（disclosed） | 复利计算值（compound） |
|--------|-------------------|---------------------|
| 数据来源表 | net_worth_history | annualized_compound_return |
| 数据性质 | 产品官方披露 | 系统复利计算 |
| 适用场景 | 对账/监管报告 | 内部研究/分析 |
| 默认值 | ✅ 披露值（默认） | - |

## 快速开始

> 2026-08-21 修正：`cash_mgmt_utils.py` 中**确实存在** `export_cash_mgmt` 导出函数（已加入 `__all__`），此前"v2.1.7 修复声明"称该函数不存在系错误记录，现更正。`cash_mgmt_utils.py` 同时是**共享工具模块**，提供以下函数供业务脚本调用：

```python
from cash_mgmt_utils import (
    # 1. 万份收益查询（分年份表追溯 + 找到就停）
    query_latest_revenue_per_10k,
    # 2. 近7日年化收益率查询（双数据源：披露值/复利计算值）
    query_yield_7d,
    YIELD_7D_SOURCE_DISCLOSED,  # 披露值
    YIELD_7D_SOURCE_COMPOUND,   # 复利计算值
    # 3. 现金管理类产品筛选
    build_cash_mgmt_filter,
    is_cash_mgmt_product,
    # 4. 最短持有期限校验
    validate_min_holding_period,
    get_min_holding_period_violations,
    # 5. 收益率数据源解析
    resolve_yield_7d_source,
    should_trigger_yield_confirmation,
    # 6. 字段顺序与净值字段排除
    order_cash_mgmt_fields,
    exclude_net_worth_fields,
)

# 示例 1：查询现金管理类产品的最新万份收益
df_revenue = query_latest_revenue_per_10k(
    db, sub_ids, statistics_date='YYYY-MM-DD', lookback_mode='to_2019'
)

# 示例 2：查询 7 日年化收益率（显式指定复利计算值来源；默认为披露值）
df_yield = query_yield_7d(
    db, sub_ids, statistics_date='YYYY-MM-DD', source='compound'
)
```

## 相关规则

> 本主题相关检查规则以 `scripts/check_rules` 运行时注册为准，本 README 不手写维护完整清单；核心规则（R038 现金管理类识别、**R099** 现金管理类产品必须为公募产品、与存续规模联动的 R057/R058/R059 等）及豁免口径详见 [现金管理类导出底层逻辑.md](现金管理类导出底层逻辑.md) §8。

## 联动主题

- **存续规模确认项**：共享存续规模相关字段和规则
- **收益率算法确认项**：近7日年化收益率口径选择

## 维护责任人

- 主题负责人：现金管理类产品组
- 维护人：开发组
- 最后更新：2026-09-23

## 导出文件（v2.1.6 强制）

### 输出路径

```
exports/{项目名称}/
  ├── 现金管理类_导出_{timestamp}.xlsx        ← 导出数据
  ├── 现金管理类_导出_{timestamp}_概览.md     ← 导出概览
  ├── 现金管理类_检查_{timestamp}.md          ← 检查报告（与导出文件同目录）
  ├── 现金管理类_检查附表_{timestamp}.xlsx   ← 检查附表（与导出文件同目录）
  └── 分sheet页检查报告/                         ← 仅多 Sheet 时存在
```

### 文件命名示例

- 万份收益净值规模：`现金管理类产品_20260717_导出_20260721_235730.xlsx`
- 近7日年化收益率：`现金管理类_收益率_导出_20260725_232800.xlsx`

### 文件夹命名

- 允许字符：中文、英文、数字、下划线（_）、连字符（-）
- 长度限制：2-50 个字符
- 命名示例：`现金管理类_2026Q3`、`中银理财美元存续产品`

**实现位置**：`scripts/path_manager.py::resolve_export_path()`
