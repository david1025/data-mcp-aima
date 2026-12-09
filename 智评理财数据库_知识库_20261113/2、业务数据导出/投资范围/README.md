# 投资范围主题快速导航

> **主题**：投资范围
> **版本**：v1.0.5
> **创建日期**：2026-08-12
> **最后更新**：2026-10-13（版本对齐主文档 v1.0.5）
> **数据源**：`lh_dc_wealth_product_investment_scope`（产品当前投资范围表）

## 核心文档

| 文档 | 用途 |
|------|------|
| [投资范围导出底层逻辑.md](投资范围导出底层逻辑.md) | 完整的导出逻辑、数据源、字段规范、确认机制、处理规则 |

## 相关代码

| 代码 | 用途 |
|------|------|
| `investment_scope_utils.py` | 工具模块：11 类导出字段分组、中英文列名映射、是否类值转换、最新生效记录选择 |
| `export_investment_scope.py` | 主模块：product_id 关联查询、字段处理、DataFrame 组装 |
| `scripts/batch/adapters/investment_scope.py` | 业务适配器：`_exec_investment_scope`（任务路由入口） |
| `export_confirmation.py` | 确认函数：`confirm_investment_scope_fields` 等 |

## 数据源表

| 表名 | 用途 |
|------|------|
| `lh_dc_wealth_product_investment_scope` | 产品当前投资范围表（业务主键 product_id，母产品维度） |
| `lh_dc_wealth_product` | 母产品基本信息表（通过 product_id 关联获取产品信息） |
| `lh_dc_wealth_org` | 发行机构表（发行机构类型/名称） |
| `lh_cal_wealth_classification` | 当前投资性质分类表（投资性质/二级） |

## 核心机制

| 机制 | 说明 |
|------|------|
| **数据关联** | 与母产品维度 product_id 关联查询，一行对应一个母产品 |
| **触发方式** | 任务分类选择"投资范围"时经 `TASK_CATEGORY_MAP` 路由到适配器 |
| **导出字段确认（强制）** | 导出前必须按 11 类多选确认导出字段（`投资范围导出字段` 确认项） |
| **中文列名** | 所有字段名转换为中文列名 |
| **比例类字段（%）** | 数据库存 ×100 结果，中文列名加"（%）"后缀 |
| **是否类字段** | 值转换为 是/否 中文显示 |
| **数据选择规则** | product_id 匹配多条时按 execute_date 倒序取第一条；空值记录排最后 |

## 11 类导出字段

| # | 分类 | 字段 |
|---|------|------|
| 1 | 货币类 | monetary_asset_min / monetary_asset_max / monetary_asset_remark |
| 2 | 固定收益类 | fixed_income_asset_min / fixed_income_asset_max / fixed_income_asset_remark |
| 3 | 标债类 | std_debt_asset_min / std_debt_asset_max / std_debt_asset_remark |
| 4 | 非标类 | non_std_debt_asset_min / non_std_debt_asset_max / non_std_debt_asset_remark |
| 5 | 权益类 | equity_asset_min / equity_asset_max / equity_asset_remark |
| 6 | 商品类 | fin_dderivative_asset_min / fin_dderivative_asset_max / fin_dderivative_asset_remark |
| 7 | 其他类 | other_asset_min / other_asset_max / other_asset_remark |
| 8 | 是否类 | is_non_std_debt / is_preference / is_other_equity / is_hedging_instrument / is_other_derivative_asset |
| 9 | 优先股类 | preference_stock_min / preference_stock_max / preference_stock_remark / other_equity_min / other_equity_max / other_equity_remark |
| 10 | 国债期货类 | hedging_instrument_min / hedging_instrument_max / hedging_instrument_remark / other_derivative_asset_min / other_derivative_asset_max / other_derivative_asset_remark |
| 11 | 其他字段 | execute_date / investment_type / is_hook_target / hook_rate_max / hook_rate_min |

## 确认流程

```
[Step 1] 投资范围导出字段（11 类多选，强制，未选阻止导出）
[Step 2] 投资范围产品维度（固定母产品维度，product_id 关联）
[Step 3] 通用必填确认（产品维度/排序/唯一性/存续模式等，以 `MANDATORY_ITEMS` 为准；字段范围固定为基础信息+特定信息，不再确认）
[Step 4] 机构范围确认
[Step 5] 最终确认（CONFIRM / CANCEL）
```

## 快速开始

```python
from task_router import dispatch

task = {
    '序号': 48,
    '任务分类': '投资范围',
    '任务主题': '全市场理财产品投资范围查询',
    '任务内容': '导出全市场理财产品的当前投资范围',
    '导出文件路径': '6、批量测试/测试数据/投资范围/48、全市场理财产品投资范围查询',
}
result = dispatch(task)
```

## 联动机制

| 联动维度 | 关联内容 |
|---------|---------|
| 互动确认项 | 投资范围导出字段（11 类多选）、投资范围产品维度 |
| 检查规则 | 以 `check_rules` 运行时注册为准（关联通用规则随注册表变化，本 README 不手写枚举） |
| 联动注册表 | 已登记到 `theme_linkage_registry.py` |
| 确认清单 | 已登记到 `confirmation_checklist.py`（业务主题数以注册表为准） |

## 输出路径

```
exports/{项目名称}/
  ├── {export_name}_导出_{timestamp}.xlsx        ← 导出数据
  ├── {export_name}_导出_{timestamp}_概览.md     ← 导出概览
  ├── {export_name}_检查_{timestamp}.md          ← 检查报告（与导出文件同目录）
  ├── {export_name}_检查附表_{timestamp}.xlsx   ← 检查附表（与导出文件同目录）
  └── 分sheet页检查报告/                       ← 仅多 Sheet 时存在
```

## 维护责任人

- 主题负责人：投资范围组
- 维护人：开发组
- 最后更新：2026-09-20
