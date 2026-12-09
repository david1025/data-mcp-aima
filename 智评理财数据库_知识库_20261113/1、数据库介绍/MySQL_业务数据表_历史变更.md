# MySQL_业务数据表 - 历史变更记录

> **本文件由主文档自动分离**
> **主文档**：[MySQL_业务数据表.md](MySQL_业务数据表.md)
> **分离时间**：2026-07-26
> **目的**：保留历史变更记录，避免主文档臃肿

---

## 第 1 部分：📝 修订历史

> 原文档位置：第 412 - 504 行

## 📝 修订历史

### v1.4（2026-08-21）-- 当前最新版本

**真实库核验修正**（原正文内联标注迁移登记）：

- `lh_dc_wealth_product_net_worth_history_2019~2027`（产品历史净值表_年份分表）：按 [MySQL_表清单.md](MySQL_表清单.md) / [其他_字典.md](数据库字典/其他_字典.md) 归属"其他"库，真实库为按年单表
- `lh_dc_wealth_floating_commision_charge`（产品浮动管理费率表）：数据库实际拼写为 commision，详见 [基础数据库_字典.md](数据库字典/基础数据库_字典.md) 拼写说明

### v1.3（2026-07-22）-- 历史版本

**表名与字典全面对齐**（共修正 25 处不一致表名 + 17 处数据库归属标注）：

| 字典真实表名 | 原错误表名 | 中文名 | 数据库归属修正 |
|-------------|-----------|--------|--------------|
| `lh_dc_wealth_asset_details` | `lh_dc_wealth_underlying_top10_penetrate` | 前十大底层资产（穿透投资）表 | - |
| `lh_dc_wealth_asset_direct_prop` | `lh_dc_wealth_underlying_portfolio_direct` | 底层投资组合占比（直接投资）表 | - |
| `lh_dc_wealth_asset_penetrating_prop` | `lh_dc_wealth_underlying_portfolio_penetrate` | 底层投资组合占比（穿透投资）表 | - |
| `lh_dc_wealth_asset_details_non` | `lh_dc_wealth_non_standard_invest` | 非标资产投资记录表 | - |
| `lh_dc_wealth_inv_related_underwriting` | `lh_dc_wealth_related_party_underwrite` | 投资关联方承销证券情况表 | - |
| `lh_dc_wealth_inv_related_issue` | `lh_dc_wealth_related_party_issue` | 投资关联方发行证券情况表 | - |
| `lh_dc_wealth_inv_related_other` | `lh_dc_wealth_other_related_transaction` | 其他重大关联交易表 | - |
| `lh_dc_wealth_product_investment_scope` | `lh_dc_wealth_product_current_invest_scope` | 产品当前投资范围表 | - |
| `lh_dc_wealth_product_investment_scope_his` | `lh_dc_wealth_product_history_invest_scope` | 产品历史投资范围表 | - |
| `lh_cal_wealth_classification` | `lh_dc_wealth_current_invest_property` | 当前投资性质分类表 | - |
| `lh_cal_wealth_classification_history` | `lh_dc_wealth_history_invest_property` | 历史投资性质分类表 | - |
| `lh_dc_wealth_classification_official` | `lh_dc_wealth_current_invest_category` | 当前投资分类（监管规则）表 | - |
| `lh_dc_wealth_classification_official_history` | `lh_dc_wealth_history_invest_category` | 历史投资分类（监管规则）表 | - |
| `lh_dc_wealth_leverage_ratio` | `lh_dc_wealth_product_leverage` | 产品运作杠杆表 | - |
| `lh_dc_wealth_benchmark_index` | `lh_dc_wealth_perf_comp_history_index` | 指数型业绩比较基准历史数据表 | - |
| `lh_dc_wealth_initial_net_worth` | `lh_dc_wealth_product_initial_nav` | 产品初始净值表 | - |
| `lh_dc_wealth_product_disclosure_style` | `lh_dc_wealth_product_nav_disclosure` | 产品净值披露形式表 | - |
| `lh_wealth_area` | `lh_dc_wealth_area_code` | 区域编码表 | - |
| `lh_dc_wealth_payment_history` | `lh_dc_wealth_disclosure_redeem` | 披露兑付情况表 | - |
| `lh_dc_wealth_payment_summary` | `lh_dc_wealth_redeem_summary` | 兑付情况汇总表 | - |
| `lh_dc_wealth_tag_product_code` | `lh_dc_wealth_product_label_mother` | 母产品维度标签表 | - |
| `lh_dc_wealth_tag_sale_code` | `lh_dc_wealth_product_label_sub` | 子产品维度标签表 | - |
| `lh_dc_wealth_product_amount_total` | `lh_dc_wealth_outstanding_period_mother` | 母产品维度存续期情况表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_product_amount` | `lh_dc_wealth_outstanding_period_sub` | 子产品维度存续期情况表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_capital_guard` | `lh_dc_wealth_idle_funds` | 理财产品资金站岗信息表 | 基础数据库→基础文件数据库 |

**数据库归属标注修正**（原标注为基础数据库，实际属于基础文件数据库）：

| 表名 | 中文名 | 修正 |
|------|--------|------|
| `lh_dc_wealth_product_strategy` | 母产品投资策略表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_org` | 机构基本信息表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_org_balance_sheet` | 机构资产负债表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_org_income_statement` | 机构利润表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_org_cash_flow_statement` | 机构现金流量表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_org_finance_indicators` | 机构财务指标表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_org_custody_indicators` | 机构理财业务指标表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_org_financial_issue` | 机构理财发行情况表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_org_financial_existence` | 机构理财存续情况表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_org_financial_invest_asset_direct` | 机构理财投资情况(直接投资)表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_org_financial_invest_asset` | 机构理财投资情况(穿透底层)表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_inv_manager_basic_info` | 投资经理基本信息表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_product_manager_relation` | 理财产品与投资经理关联关系表 | 基础数据库→基础文件数据库 |
| `lh_dc_wealth_product_extension` | 产品延期情况表 | 基础数据库→基础文件数据库 |

**另修正**：

| 字典真实表名 | 原错误表名 | 中文名 |
|-------------|-----------|--------|
| `lh_dc_wealth_code_change_history` | `lh_dc_wealth_product_code_change_history` | 母产品登记编码变更记录表 |

**说明**：
- 表清单中每处更正均标注"（原表名 xxx 已更正）"
- ER 图、速查表、SQL 中的表名同步更新为字典真实表名
- 机构域全部 10 张表的数据库归属从"基础数据库"修正为"基础文件数据库"
- 投资策略、投资经理、产品延期、存续期、资金站岗等表的数据库归属同步修正
- 数据来源：[数据库字典/基础数据库_字典.md](数据库字典/基础数据库_字典.md) + [数据库字典/基础文件数据库_字典.md](数据库字典/基础文件数据库_字典.md) + [数据库字典/特色数据库_字典.md](数据库字典/特色数据库_字典.md)

### v1.2（2026-07-20）

**表名与字典对齐**（共修正 5 处不一致表名，涉及 13 处引用）：

| 字典真实表名 | 原错误表名 | 中文名 | 涉及位置 |
|-------------|-----------|--------|---------|
| `lh_dc_wealth_asset_direct_details` | `lh_dc_wealth_underlying_top10_direct` | 前十大底层资产（直接投资）表 | 表清单、ER图、速查表、SQL |
| `lh_dc_wealth_performance_benchmark` | `lh_dc_wealth_product_current_perf_comp` | 产品当前业绩比较基准表 | 表清单、ER图、速查表、SQL |
| `lh_dc_wealth_benchmark_numeric` | `lh_dc_wealth_perf_comp_history_value` | 数值型业绩比较基准历史数据表 | 表清单、速查表 |
| `lh_dc_wealth_inv_manager_basic_info` | `lh_dc_wealth_invest_manager` | 投资经理基本信息表 | 表清单、ER图 |
| `lh_dc_wealth_product_manager_relation` | `lh_dc_wealth_product_invest_manager` | 理财产品与投资经理关联关系表 | 表清单、ER图 |

**说明**：
- 表清单中每处更正均标注"（原表名 xxx 已更正）"
- ER 图、速查表、SQL 中的表名同步更新为字典真实表名
- 数据来源：[数据库字典/基础数据库_字典.md](数据库字典/基础数据库_字典.md) + [数据库字典/基础文件数据库_字典.md](数据库字典/基础文件数据库_字典.md)

### v1.1（历史版本）

- 新增字段命名约定、层面标识、main_flag 排序说明

### v1.0（2026-06-26）

- 初始版本：核心业务表清单 + 业务关系 ER 图 + 场景速查

---

---

## 汇总信息

- **分离章节数**：1
- **总行数**：93
- **分离时间**：2026-07-26

## 章节列表

1. **📝 修订历史** (第 412-504 行)