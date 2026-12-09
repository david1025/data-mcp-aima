# 联信智评数据库 - 性能基准表

> **版本**：v1.0
> **创建日期**：2026-06-26
> **最后更新**：2026-10-13（补齐版本头三元组；CHG-20261013-009）
>
> 自动生成于 2026-06-26 11:41:24
>
> **数据源实况校正（2026-09-22）**：本表按「业务逻辑库」分组，但「APP数据库」等逻辑域的**物理 schema 与连接 key 均为 `lh_dc_wealth_investment`**（不存在 `lh_dc_wealth_app` 连接）；下节「APP数据库」的实际采样连接即 `lh_dc_wealth_investment`。**全部业务逻辑库（含「指标计算」域）同理**——业务取数一律使用连接 key `lh_dc_wealth_investment`；`calculation_metric` 仅为计算产物副本库（2026-09-28 用户裁定）。

## 📊 基准说明

| 维度 | 说明 |
|------|------|
| 采样方法 | `SELECT COUNT(*) FROM table_name` |
| 推荐策略 | 基于行数自动推荐 |
| 阈值（小） | < 10万行 |
| 阈值（中） | 10万 - 100万行 |
| 阈值（大） | > 100万行 |
| 年份分表 | 自动识别（表名含"年份分表"） |

## 🎯 读取策略速查

| 行数 | 推荐策略 | 备注 |
|------|---------|------|
| < 100,000 | ✅ 全量读取 | 直接 Get_DataBase_Data |
| 100,000 - 1,000,000 | ⚡ 分块读取 | 10万/块，用 Save_Multi_Csv |
| > 1,000,000 | 🔥 分块 + 考虑分年份 | 调用方指定年份范围 |
| 年份分表 | 按年读取 | `SELECT * FROM table_2024` |

## 📈 各数据库汇总

| 数据库 | 表数 | 总行数（可访问） | 大表 | 中表 | 小表 |
|--------|------|----------------|------|------|------|
| APP数据库 | 7 | 0 | 0 | 0 | 0 |
| 基础数据库 | 58 | 0 | 0 | 0 | 0 |
| 基础文件数据库 | 23 | 0 | 0 | 0 | 0 |
| 指标计算数据库 | 12 | 0 | 0 | 0 | 0 |
| 深度统计数据库 | 18 | 0 | 0 | 0 | 0 |
| 特色数据库 | 5 | 0 | 0 | 0 | 0 |
| 评价数据库 | 17 | 0 | 0 | 0 | 0 |

## 📋 详细数据

### APP数据库

> **实况（2026-09-22）**：本组表物理位于 `lh_dc_wealth_investment`；下表「无法访问」为占位模式遗留。

| 表名 | 行数 | 年份分表 | 读取策略 |
|------|------|----------|----------|
| `lh_dc_wealth_app_daily_product_data` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_app_data_parse` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_app_product_data` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_app_shelf_label_data` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_app_shelf_label_source` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_cash_tool` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_cash_tool_detail` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |

### 基础数据库

| 表名 | 行数 | 年份分表 | 读取策略 |
|------|------|----------|----------|
| `lh_cal_wealth_classification` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_cal_wealth_classification_history` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_chinawealth_product_data` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_affiliate_agencies` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_asset_details` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_asset_details_non` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_asset_direct_details` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_asset_direct_prop` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_asset_penetrating_prop` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_benchmark_floating` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_benchmark_index` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_benchmark_numeric` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_calculating_factors` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_chinawealth_affiliate_agencies` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_chinawealth_code_change_history` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_chinawealth_product` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_classification_official` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_classification_official_history` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_code_change_history` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_commision_charge` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_constant_dict` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_contract_agency` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_exchange_rate` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_floating_commision_charge` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_index_data` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_index_info` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_initial_net_worth` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_inner_code_change_history` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_inv_related_issue` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_inv_related_other` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_inv_related_underwriting` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_leverage_ratio` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_payment_history` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_payment_summary` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_performance_benchmark` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_disclosure_style` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_investment_scope` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_investment_scope_his` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_name` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_net_worth_chinawealth` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_open_date` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_risk_adjust` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_series` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_series_relation` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_val_method` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_wide_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_progressive_commission_charge` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_purchase` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_redemption` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_redemption_date` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_series` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_struct_benchmark` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_sub_product` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_sub_product_scale` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_sub_product_wide_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_sub_series` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_wealth_area` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |

### 基础文件数据库

| 表名 | 行数 | 年份分表 | 读取策略 |
|------|------|----------|----------|
| `lh_dc_wealth_capital_guard` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_inv_manager_basic_info` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_org` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_org_balance_sheet` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_org_cash_flow_statement` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_org_custody_indicators` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_org_finance_indicators` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_org_financial_existence` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_org_financial_expire` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_org_financial_invest_asset` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_org_financial_invest_asset_direct` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_org_financial_issue` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_org_income_statement` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_amount` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_amount_total` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_extension` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_manager_relation` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_org_relation` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_strategy` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_strategy_description` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_product_text_content` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_sub_text_content` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_underlying_attachment` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |

### 指标计算数据库

| 表名 | 行数 | 年份分表 | 读取策略 |
|------|------|----------|----------|
| `lh_dc_wealth_annualized_simple_return_latest` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_max_drawdown_latest` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_open_period_before_fixed_fee_return` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_open_period_index` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_open_period_index2` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_open_period_information_ratio` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_open_period_net_worth_break_rate` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_open_period_overcome_benchmark_ratio` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_open_period_return` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_open_period_risk` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_open_period_risk_adjust_return` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_positive_open_period_return` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |

### 深度统计数据库

| 表名 | 行数 | 年份分表 | 读取策略 |
|------|------|----------|----------|
| `lh_dc_wealth_basic_info_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_calmar_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_calmar_weighted_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_compliance_beyond_lower_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_compliance_beyond_middle_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_max_drawdown_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_max_drawdown_weighted_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_negative_yield_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_sharpe_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_sharpe_weighted_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_volatility_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_volatility_weighted_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_yield_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_yield_beyond_lower_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_yield_beyond_lower_weighted_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_yield_beyond_middle_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_yield_beyond_middle_weighted_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_yield_weighted_average_table` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |

### 特色数据库

| 表名 | 行数 | 年份分表 | 读取策略 |
|------|------|----------|----------|
| `lh_dc_wealth_innovation_case` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_tag_product_code` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_tag_sale_code` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_zp_index` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_zp_index_detail` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |

### 评价数据库

| 表名 | 行数 | 年份分表 | 读取策略 |
|------|------|----------|----------|
| `lh_dc_wealth_comprehesive_evaluation_data` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_comprehesive_evaluation_score1` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_comprehesive_evaluation_score2` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_comprehesive_evaluation_score3` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_qualitative_evaluation_data` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_return_evaluation_data` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_return_evaluation_score1` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_return_evaluation_score2` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_return_evaluation_score3` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_risk_evaluation_data` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_risk_evaluation_score1` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_risk_evaluation_score2` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_risk_evaluation_score3` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_sp_evaluation_avg` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_sp_evaluation_median` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_spp_evaluation_avg` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |
| `lh_dc_wealth_spp_evaluation_median` | ⚠️ 无法访问 | ❌ | ⚠️ 无法访问（占位模式） |

## 🤖 AI 使用提示

当用户要求导出某张表时：

1. **先查本表**看推荐策略
2. **根据策略**选择对应的 mydb_module 函数：
   - 全量：`Get_DataBase_Data`
   - 分块：`read_data` + `Save_Multi_Csv`
   - 年份分表：循环 `Get_DataBase_Data` 多次
3. **处理特殊字段**：
   - 参考 [MySQL_数据类型映射参考.md](MySQL_数据类型映射参考.md)
   - 注意 2099-12-31 特殊值
4. **业务查询**参考 [MySQL_业务数据表.md](MySQL_业务数据表.md)