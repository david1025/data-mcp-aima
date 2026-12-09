# 智评理财数据库 · 数据字典（MySQL 业务表 229 张）

> **版本**：v1.0
> **创建日期**：2026-09-22
> **组织口径**：**按实际物理库（MySQL schema）分章**，不使用任何“业务逻辑库/商务库”标签。
> **数据来源**：① 实库结构＝连库实核（`information_schema`，2026-09-22）；② 业务解释与关联＝`联合智评_理财产品数据库字典（外发版IT表）-20260826.xlsx`。
> **口径**：表/字段/类型以**连库实核**为准；与源 xlsx 的差异在「结构核验」列逐一标注。
>
> **白名单声明**：本套内容为**导出表白名单**（《数据提取规范》规范 48；白名单唯一权威数据源为[MySQL_表清单.md](../MySQL_表清单.md)）。**访问白名单内对象无需确认**；访问白名单外的表/索引/字段，须**逐次**经用户确认后方可放行。

## 目录

- [一、物理库总览](#一物理库总览)
- [二、库间关联关系](#二库间关联关系)
- [三、主库 `lh_dc_wealth_investment` 表字典](#三主库-lh_dc_wealth_investment-表字典)
  - [3.1 表索引（229 张）](#31-表索引229-张)
  - [3.2 表字段明细](#32-表字段明细)
- [四、其它物理库（副本 / 录入库 / 其它）](#四其它物理库副本--录入库--其它)
- [五、字典常量表 `lh_dc_wealth_constant_dict`](#五字典常量表-lh_dc_wealth_constant_dict)
- [六、连库实核差异清单](#六连库实核差异清单)

---

## 一、物理库总览

> 连库实核（2026-09-22）：实例可见 schema 共 5 个。**229 张业务字典表全部物理落于 `lh_dc_wealth_investment`**，该库即本字典主库；`calculation_metric` 的同名表为计算产物副本；`apidata2` 为录入库。

| 物理库（schema） | 角色 | 物理表数（实核） | 其中业务字典表 | 说明 |
|---|---|---|---|---|
| `lh_dc_wealth_investment` | **主库** | 985（BASE；另 14 VIEW） | **229** | 业务数据/APP/基础文件/特色/指标/评价等的物理落点 |
| `calculation_metric` | 计算产物库 | 127（BASE） | 0（同名副本） | 部分深度统计/评价/排行表在此存在同名副本（评价类副本为空） |
| `apidata2` | 录入库 | 747（BASE；另 4 VIEW） | 0（少量陈旧副本） | 数据采集/录入层，非业务字典口径 |
| `lxzp_wm_disclosure_db` | 其它 | 12 | 0 | 信息披露相关 |
| `social_entity_database` | 其它 | 7 | 0 | 社会实体相关 |

> **与旧“业务逻辑库”的关系**：此前字典按“基础数据库 / 指标计算数据库 / 深度统计数据库 / 评价数据库 / 基础文件数据库 / APP 数据库 / 特色数据库 / 其他”8 个**业务域标签**分册。连库实核确认：这些名称**不是**物理库、**不是**连接 key（`Param_Data.DataBaseParam` 仅 10 个 key），其表物理上均在 `lh_dc_wealth_investment`。本字典按物理库组织，**不再沿用**该业务域划分。

---

## 二、库间关联关系

### 2.1 主库内核心关联键

| 键 | 含义 | 典型关联 |
|---|---|---|
| `product_id` | 母产品 id | 母产品维度表主键 |
| `product_code` | 登记编码（理财信息登记系统） | 母产品对外编码 |
| `sub_id` | 子产品 id | 子产品维度表主键 |
| `sale_code` | 销售代码 | 子产品在销售渠道的编码 |
| `org_id` | 机构 id | 关联 `lh_dc_wealth_org.id` |
| `dict_type`+`dict_value` | 枚举字典键 | 关联 `lh_dc_wealth_constant_dict` |

### 2.2 主库与其它物理库

```
lh_dc_wealth_investment  (主库，业务字典 229 表)
        │  同名副本
        ├──→ calculation_metric  (深度统计/评价/排行 类表副本)
        └──→ apidata2           (录入库，数据采集层)
```

### 2.3 字段级关联（由字典“备注”解析）

| 被引用对象 | 引用字段数（约） |
|---|---|
| `lh_dc_wealth_constant_dict`（字典常量表） | 101 |
| `lh_dc_wealth_sub_product` | 113 |
| `lh_dc_wealth_product` | 69 |
| `lh_dc_wealth_org` | 35 |
| `lh_dc_wealth_app_product_data` | 2 |
| `lh_dc_wealth_series` | 2 |
| `lh_wealth_area` | 2 |
| `lh_dc_wealth_index_info` | 2 |
| `lh_dc_wealth_index_data` | 2 |
| `lh_dc_wealth_app_shelf_label_source` | 1 |
| `lh_dc_wealth_app_shelf_label_data` | 1 |
| `lh_dc_wealth_cash_tool` | 1 |
| `lh_dc_wealth_sub_series` | 1 |
| `lh_dc_wealth_inv_manager_basic_info` | 1 |
| `lh_dc_wealth_zp_index_detail` | 1 |
| `lh_dc_wealth_zp_index` | 1 |

---

## 三、主库 `lh_dc_wealth_investment` 表字典

### 3.1 表索引（229 张）

| 序号 | 表名 | 中文表名 | 业务主键 | 字段数 | 同名副本 |
|---|---|---|---|---|---|
| 1 | `lh_dc_wealth_app_shelf_label_data` | APP货架数据表 | org_id,shelf_label,order_number,data_capture_time | 23 | — |
| 2 | `lh_dc_wealth_app_shelf_label_source` | APP货架体系表 | org_id,app_name,login_type,shelf_label_mark,start_time,end_time | 22 | — |
| 3 | `lh_dc_wealth_app_daily_product_data` | APP每日产品表 | capture_date,app_product_id | 24 | — |
| 4 | `lh_dc_wealth_app_product_data` | APP产品汇总表 | app_product_id | 17 | — |
| 5 | `lh_dc_wealth_cash_tool` | APP现金宝组合表 | sale_org,management_tool_name | 12 | — |
| 6 | `lh_dc_wealth_cash_tool_detail` | APP现金宝组合详情表 | cash_id,issue_org,underlying_product_code,underlying_sale_code | 12 | — |
| 7 | `lh_dc_wealth_app_data_parse` | APP剩余额度数据表 | org_id,bank_inner_code,product_name,data_capture_time | 16 | — |
| 8 | `lh_dc_wealth_app_ranking_list` | APP榜单数据表 | app_product_id,data_capture_time | 18 | apidata2.lh_dc_wealth_app_ranking_list |
| 9 | `lh_dc_wealth_app_product_label` | APP产品标签表 | app_name,app_product_id,data_capture_time | 13 | — |
| 10 | `lh_dc_wealth_product` | 母产品基本信息表 | product_id | 59 | — |
| 11 | `lh_dc_wealth_product_wide_table` | 母产品信息宽表 | product_id | 113 | — |
| 12 | `lh_dc_wealth_code_change_history` | 母产品登记编码变更记录表 | product_id,change_date | 14 | — |
| 13 | `lh_dc_wealth_sub_product` | 子产品基本信息表 | product_id，sub_id | 46 | — |
| 14 | `lh_dc_wealth_sub_product_scale` | 子产品募集规模信息表 | sub_id | 9 | — |
| 15 | `lh_dc_wealth_sub_product_wide_table` | 子产品信息宽表 | sub_id | 120 | — |
| 16 | `lh_dc_wealth_inner_code_change_history` | 子产品销售代码变更记录表 | sub_id,change_date | 8 | — |
| 17 | `lh_dc_wealth_product_series` | 理财产品所属系列信息表 | product_id | 7 | — |
| 18 | `lh_dc_wealth_series` | 理财公司产品系列信息表 | series_id,series_date | 8 | — |
| 19 | `lh_dc_wealth_sub_series` | 理财公司产品子系列（二级系列）信息表 | series_id,sub_series_id,series_date | 12 | — |
| 20 | `lh_dc_wealth_product_series_relation` | 理财产品与系列信息表 | product_id | 6 | — |
| 21 | `lh_dc_wealth_affiliate_agencies` | 产品代销机构信息表 | sub_id,org_id,sale_code,consignment_start_date,consignment_end_date | 10 | — |
| 22 | `lh_dc_wealth_product_risk_adjust` | 代销机构风险等级调整表 | product_code,risk_level_org,risk_start_date | 11 | apidata2.lh_dc_wealth_product_risk_adjust |
| 23 | `lh_dc_wealth_chinawealth_affiliate_agencies` | 理财网产品代销机构信息表 | product_code,sales_agency | 7 | — |
| 24 | `lh_dc_wealth_contract_agency` | 发行机构签约代销机构表 | bank_id,sales_agency_id,contract_start_date,contract_end_date | 8 | — |
| 25 | `lh_dc_wealth_product_open_date` | 产品开放日期信息表 | sub_id,revenue_start_date,revenue_end_date | 13 | — |
| 26 | `lh_dc_wealth_purchase` | 产品购买规则表 | sub_id | 28 | — |
| 27 | `lh_dc_wealth_redemption` | 产品赎回规则表 | sub_id | 27 | — |
| 28 | `lh_dc_wealth_redemption_date` | 产品分批赎回规则表 | sub_id,redemption_date | 9 | — |
| 29 | `lh_dc_wealth_commision_charge` | 产品固定费率表 | sub_id,source_type,fee_date | 19 | — |
| 30 | `lh_dc_wealth_progressive_commission_charge` | 产品累进费率表 | sub_id,fee_type,order_number | 15 | — |
| 31 | `lh_dc_wealth_floating_commision_charge` | 产品浮动管理费率表 | sub_id,serial_number,floating_charge_date,floating_commision_source | 15 | — |
| 32 | `lh_dc_wealth_performance_benchmark` | 产品当前业绩比较基准表 | sub_id | 12 | — |
| 33 | `lh_dc_wealth_benchmark_numeric` | 数值型业绩比较基准历史数据表 | sub_id,execution_date,purchase_amount_min,purchase_amount_max,holding_period_min,holding_period_max,open_ended_type | 13 | — |
| 34 | `lh_dc_wealth_benchmark_index` | 指数型业绩比较基准历史数据表 | sub_id,execution_date,is_range,serial_number | 11 | — |
| 35 | `lh_dc_wealth_benchmark_floating` | 指数型业绩比较基准浮动部分表 | sub_id | 8 | — |
| 36 | `lh_dc_wealth_struct_benchmark` | 条件型业绩比较基准历史数据表 | sub_id,execution_date | 25 | — |
| 37 | `lh_dc_wealth_index_info` | 业绩比较基准参考指数基本信息表 | id | 9 | — |
| 38 | `lh_dc_wealth_index_data` | 业绩比较基准参考指数历史数据表 | index_id,index_date | 8 | — |
| 39 | `lh_dc_wealth_benchmark_summary` | 业绩比较基准汇总表 | sub_id,benchmark_start_date,benchmark_end_date | 14 | — |
| 40 | `lh_dc_wealth_product_investment_scope` | 产品当前投资范围表 | product_id | 54 | — |
| 41 | `lh_dc_wealth_product_investment_scope_his` | 产品历史投资范围表 | product_id,execute_date | 54 | — |
| 42 | `lh_cal_wealth_classification` | 当前投资性质分类表 | product_id | 10 | — |
| 43 | `lh_cal_wealth_classification_history` | 历史投资性质分类表 | product_id, execution_date | 11 | — |
| 44 | `lh_dc_wealth_classification_official` | 当前投资分类（监管规则）表 | product_id | 11 | apidata2.lh_dc_wealth_classification_official |
| 45 | `lh_dc_wealth_classification_official_history` | 历史投资分类（监管规则）表 | product_id, execution_date | 12 | — |
| 46 | `lh_dc_wealth_asset_direct_details` | 前十大底层资产（直接投资）表 | product_id, asset_date,serial_number | 20 | — |
| 47 | `lh_dc_wealth_asset_details` | 前十大底层资产（穿透投资）表 | product_id, asset_date,serial_number | 20 | — |
| 48 | `lh_dc_wealth_asset_direct_prop` | 底层投资组合占比（直接投资）表 | product_id, asset_date,serial_number | 16 | — |
| 49 | `lh_dc_wealth_asset_penetrating_prop` | 底层投资组合占比（穿透投资）表 | product_id, asset_date,serial_number | 16 | — |
| 50 | `lh_dc_wealth_asset_details_non` | 非标资产投资记录表 | product_id, change_date,change_type,serial_number | 19 | — |
| 51 | `lh_dc_wealth_inv_related_issue` | 投资关联方发行证券情况表 | product_id, serial_number,publish_date | 14 | — |
| 52 | `lh_dc_wealth_inv_related_underwriting` | 投资关联方承销证券情况表 | product_id, serial_number,publish_date | 14 | — |
| 53 | `lh_dc_wealth_inv_related_other` | 其他重大关联交易表 | product_id, serial_number,publish_date | 14 | — |
| 54 | `lh_dc_wealth_leverage_ratio` | 产品运作杠杆表 | product_id, leverage_date | 8 | — |
| 55 | `lh_dc_wealth_product_balance_2019~2027` | 母产品测算规模表_年份分表 | product_code,asset_date | 11 | — |
| 56 | `lh_dc_wealth_product_sub_balance_2019~2027` | 子产品测算规模表_年份分表 | sub_id,asset_date | 14 | — |
| 57 | `lh_dc_wealth_payment_history` | 披露兑付情况表 | sub_id,revenue_start_date,revenue_end_date,purchase_amount_min,purchase_amount_max,holding_period_min,holding_period_max,open_ended_type | 23 | — |
| 58 | `lh_dc_wealth_payment_summary` | 兑付情况汇总表 | sub_id,revenue_start_date,revenue_end_date | 33 | — |
| 59 | `lh_dc_wealth_initial_net_worth` | 产品初始净值表 | sub_id | 12 | — |
| 60 | `lh_dc_wealth_product_net_worth_history_2019~2027` | 产品历史净值表_年份分表 | sub_id,net_worth_date,is_initial | 12 | — |
| 61 | `lh_dc_wealth_product_disclosure_style` | 产品净值披露形式表 | sub_id | 6 | — |
| 62 | `lh_dc_wealth_product_val_method` | 产品估值方法表 | product_id,primary_asset_classify,secondary_asset_classify,remarks | 9 | — |
| 63 | `lh_dc_wealth_calculating_factors` | 结构性理财产品测算要素表 | product_id | 16 | — |
| 64 | `lh_dc_wealth_product_name` | 理财产品名称汇总表 | sub_id,org_id,product_all_name_source,product_all_name | 8 | — |
| 65 | `lh_dc_wealth_chinawealth_product` | 理财网产品基本信息表 | product_code | 36 | — |
| 66 | `lh_dc_chinawealth_product_data` | 理财网产品状态信息表 | product_code,product_status,status_date | 7 | — |
| 67 | `lh_dc_wealth_product_net_worth_chinawealth` | 理财网产品净值表 | product_code,net_worth_date | 8 | — |
| 68 | `lh_dc_wealth_chinawealth_code_change_history` | 理财网产品登记编码变更记录表 | product_code_new,product_code_old | 7 | — |
| 69 | `lh_dc_wealth_constant_dict` | 字典常量表 | dict_type,dict_value | 11 | — |
| 70 | `lh_wealth_area` | 区域编码表 | area_code | 26 | — |
| 71 | `lh_dc_wealth_exchange_rate` | 汇率信息表 | ex_type,date | 5 | — |
| 72 | `lh_dc_wealth_product_org_relation` | 理财产品与机构关系表 | product_id,sub_id,org_id,org_role,effective_date,expiration_date | 13 | — |
| 73 | `lh_dc_wealth_capital_guard` | 理财产品资金站岗信息表 | sub_id | 14 | — |
| 74 | `lh_dc_wealth_product_extension` | 产品延期情况表 | sub_id,end_date_origin,end_date_delay | 9 | — |
| 75 | `lh_dc_wealth_product_amount_total` | 母产品维度存续期情况表 | product_id,report_date | 15 | — |
| 76 | `lh_dc_wealth_product_amount` | 子产品维度存续期情况表 | sub_id,report_date | 15 | — |
| 77 | `lh_dc_wealth_inv_manager_basic_info` | 投资经理基本信息表 | manager_id | 26 | — |
| 78 | `lh_dc_wealth_product_manager_relation` | 理财产品与投资经理关联关系表 | product_id,manager_id,start_date | 8 | — |
| 79 | `lh_dc_wealth_product_strategy` | 母产品投资策略表 | product_id,strategy_date,id | 13 | — |
| 80 | `lh_dc_wealth_product_strategy_description` | 母产品投资策略描述表 | product_id,strategy_date | 8 | — |
| 81 | `lh_dc_wealth_org` | 机构基本信息表 | id | 27 | — |
| 82 | `lh_dc_wealth_org_balance_sheet` | 机构资产负债表 | org_id,balance_sheet_date,balance_sheet_type | 72 | — |
| 83 | `lh_dc_wealth_org_income_statement` | 机构利润表 | org_id,income_statement_date,income_statement_type | 59 | — |
| 84 | `lh_dc_wealth_org_cash_flow_statement` | 机构现金流量表 | org_id,cash_flow_statement_date,cash_flow_statement_type | 68 | — |
| 85 | `lh_dc_wealth_org_finance_indicators` | 机构财务指标表 | org_id,financial_date | 19 | — |
| 86 | `lh_dc_wealth_org_custody_indicators` | 机构理财业务指标表 | org_id,report_date | 35 | — |
| 87 | `lh_dc_wealth_org_financial_issue` | 机构理财发行情况表 | org_id,issuance_date | 32 | — |
| 88 | `lh_dc_wealth_org_financial_existence` | 机构理财存续情况表 | org_id,existence_date | 32 | — |
| 89 | `lh_dc_wealth_org_financial_expire` | 机构理财到期情况表 | org_id,expire_date | 32 | — |
| 90 | `lh_dc_wealth_org_financial_invest_asset_direct` | 机构理财投资情况(直接投资)表 | org_id,asset_date,asset_category | 9 | — |
| 91 | `lh_dc_wealth_org_financial_invest_asset` | 机构理财投资情况(穿透底层)表 | org_id,asset_date,asset_category | 9 | — |
| 92 | `lh_dc_wealth_underlying_attachment` | 理财产品相关附件表 | sub_id,file_name,release_date,attachment_type,attachment_url | 12 | — |
| 93 | `lh_dc_wealth_product_text_content` | 母产品相关说明文字内容表 | product_id,data_type,release_date | 9 | — |
| 94 | `lh_dc_wealth_sub_text_content` | 子产品相关说明文字内容表 | sub_id,data_type,release_date | 9 | — |
| 95 | `lh_dc_wealth_basic_info_table` | 机构统计基本信息 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | — |
| 96 | `lh_dc_wealth_compliance_beyond_lower_average_table` | 理财产品达基下限统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 26 | calculation_metric.lh_dc_wealth_compliance_beyond_lower_average_table |
| 97 | `lh_dc_wealth_compliance_beyond_middle_average_table` | 理财产品达基中枢统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 26 | calculation_metric.lh_dc_wealth_compliance_beyond_middle_average_table |
| 98 | `lh_dc_wealth_max_drawdown_average_table` | 理财产品最大回撤统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | calculation_metric.lh_dc_wealth_max_drawdown_average_table |
| 99 | `lh_dc_wealth_max_drawdown_weighted_average_table` | 理财产品最大回撤加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | calculation_metric.lh_dc_wealth_max_drawdown_weighted_average_table |
| 100 | `lh_dc_wealth_negative_yield_table` | 理财产品负收益统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 26 | calculation_metric.lh_dc_wealth_negative_yield_table |
| 101 | `lh_dc_wealth_volatility_average_table` | 理财产品波动率统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | calculation_metric.lh_dc_wealth_volatility_average_table |
| 102 | `lh_dc_wealth_volatility_weighted_average_table` | 理财产品波动率加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | calculation_metric.lh_dc_wealth_volatility_weighted_average_table |
| 103 | `lh_dc_wealth_yield_average_table` | 理财产品收益率统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | calculation_metric.lh_dc_wealth_yield_average_table |
| 104 | `lh_dc_wealth_yield_beyond_lower_average_table` | 理财产品收益率未达下限统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | calculation_metric.lh_dc_wealth_yield_beyond_lower_average_table |
| 105 | `lh_dc_wealth_yield_beyond_lower_weighted_average_table` | 理财产品收益率未达下限加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | calculation_metric.lh_dc_wealth_yield_beyond_lower_weighted_average_table |
| 106 | `lh_dc_wealth_yield_beyond_middle_average_table` | 理财产品收益率未达中枢统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | calculation_metric.lh_dc_wealth_yield_beyond_middle_average_table |
| 107 | `lh_dc_wealth_yield_beyond_middle_weighted_average_table` | 理财产品收益率未达中枢加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | calculation_metric.lh_dc_wealth_yield_beyond_middle_weighted_average_table |
| 108 | `lh_dc_wealth_yield_weighted_average_table` | 理财产品收益率加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | calculation_metric.lh_dc_wealth_yield_weighted_average_table |
| 109 | `lh_dc_wealth_sharpe_average_table` | 理财产品夏普比率统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | calculation_metric.lh_dc_wealth_sharpe_average_table |
| 110 | `lh_dc_wealth_sharpe_weighted_average_table` | 理财产品夏普比率加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | calculation_metric.lh_dc_wealth_sharpe_weighted_average_table |
| 111 | `lh_dc_wealth_calmar_average_table` | 理财产品卡玛比率统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | — |
| 112 | `lh_dc_wealth_calmar_weighted_average_table` | 理财产品卡玛比率加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension | 18 | — |
| 113 | `lh_dc_wealth_monthly_total_prod_count` | 月度全部产品数量统计表 | calculate_date,issue_org_type,issue_org,classifer_name,dimension_name | 11 | — |
| 114 | `lh_dc_wealth_monthly_new_issue_prod_count` | 月度新发产品数量统计表 | calculate_date,issue_org_type,issue_org,raising_type,is_test,classifer_name,dimension_name | 19 | — |
| 115 | `lh_dc_wealth_monthly_new_issue_prod_benchmark` | 月度新发产品业绩比较基准统计表 | calculate_date,issue_org_type,issue_org,raising_type,raising_currency,classifer_name,dimension_name | 20 | — |
| 116 | `lh_dc_wealth_monthly_new_issue_prod_fixed_fee` | 月度新发产品固定费率统计表 | calculate_date,issue_org_type,issue_org,raising_type,raising_currency,classifer_name,dimension_name | 23 | — |
| 117 | `lh_dc_wealth_monthly_new_establish_prod_stat` | 月度新成立产品数量规模统计表 | calculate_date,issue_org_type,issue_org,raising_type,raising_currency,classifer_name,dimension_name | 27 | — |
| 118 | `lh_dc_wealth_monthly_existing_prod_stat` | 月度存续产品数量规模统计表 | calculate_date,issue_org_type,issue_org,raising_type,raising_currency,classifer_name,dimension_name | 27 | — |
| 119 | `lh_dc_wealth_monthly_existing_cash_prod_avg_return` | 月度现金产品收益统计表 | calculate_date,issue_org_type,issue_org,raising_type | 11 | — |
| 120 | `lh_dc_wealth_monthly_existing_prod_avg_return` | 月度存续产品收益统计表 | calculate_date,issue_org_type,issue_org,raising_type,stat_product_type,classifer_name,dimension_name | 32 | — |
| 121 | `lh_dc_wealth_monthly_existing_prod_avg_drawdown` | 月度存续产品回撤统计表 | calculate_date,issue_org_type,issue_org,raising_type,stat_product_type,classifer_name,dimension_name | 29 | — |
| 122 | `lh_dc_wealth_monthly_expired_prod_stat` | 月度到期产品数量规模统计表 | calculate_date,issue_org_type,issue_org,raising_type,return_type,classifer_name,dimension_name | 27 | — |
| 123 | `lh_dc_wealth_monthly_expired_prod_avg_return` | 月度到期产品收益统计表 | calculate_date,issue_org_type,issue_org,raising_type,return_type,classifer_name,dimension_name | 15 | — |
| 124 | `lh_dc_wealth_monthly_open_prod_stat` | 月度定开产品数量规模统计表 | calculate_date,issue_org_type,issue_org,raising_type,return_type,classifer_name,dimension_name | 27 | — |
| 125 | `lh_dc_wealth_monthly_below1_prod_stat` | 月度破净产品数量与规模统计 | calculate_date,issue_org_type,issue_org,raising_type,classifer_name,dimension_name | 19 | — |
| 126 | `lh_dc_wealth_asset_details_non_scale` | 非标资产存续统计表 | calculate_date,product_code | 19 | — |
| 127 | `lh_dc_wealth_innovation_case` | 创新案例数据表 | innovation_code,innovation_type1_id,innovation_type2_id | 12 | — |
| 128 | `lh_dc_wealth_tag_product_code` | 母产品维度标签表 | product_code,tag_code | 8 | — |
| 129 | `lh_dc_wealth_tag_sale_code` | 子产品维度标签表 | product_code,sale_code,tag_code | 9 | — |
| 130 | `lh_dc_wealth_zp_index` | 智评指数基本信息表 | id | 16 | — |
| 131 | `lh_dc_wealth_zp_index_detail` | 智评指数历史数据表 | zp_index_id,index_date | 15 | — |
| 132 | `lh_dc_wealth_simple_return_ranking_2023-2027` | 理财产品年化单利收益率排名表_年份分表 | product_code,rank_date | 21 | calculation_metric（2 张年份分表） |
| 133 | `lh_dc_wealth_compound_return_ranking_2023-2027` | 理财产品年化复利收益率排名表_年份分表 | product_code,rank_date | 21 | — |
| 134 | `lh_dc_wealth_max_drawdown_ranking_2023-2027` | 理财产品最大回撤排名表_年份分表 | product_code,rank_date | 19 | calculation_metric（2 张年份分表） |
| 135 | `lh_dc_wealth_volatility_ranking_2023-2027` | 理财产品波动率排名表_年份分表 | product_code,rank_date | 19 | calculation_metric（2 张年份分表） |
| 136 | `lh_dc_wealth_downward_volatility_ranking_2023-2027` | 理财产品下行波动率排名表_年份分表 | product_code,rank_date | 19 | calculation_metric（2 张年份分表） |
| 137 | `lh_dc_wealth_sharpe_ranking_2023-2027` | 理财产品夏普比率排名表_年份分表 | product_code,rank_date | 19 | calculation_metric（2 张年份分表） |
| 138 | `lh_dc_wealth_calmar_ranking_2023-2027` | 理财产品卡玛比率排名表_年份分表 | product_code,rank_date | 19 | calculation_metric（2 张年份分表） |
| 139 | `lh_dc_wealth_sortino_ranking_2023-2027` | 理财产品索提诺比率排名表_年份分表 | product_code,rank_date | 19 | calculation_metric（2 张年份分表） |
| 140 | `lh_dc_wealth_information_ratio_ranking_2023-2027` | 理财产品信息比率排名表_年份分表 | product_code,rank_date | 19 | calculation_metric（4 张年份分表） |
| 141 | `lh_dc_wealth_open_period_index_ranking_2023-2027` | 理财产品开放周期指标排名表_年份分表 | product_code,rank_date | 23 | calculation_metric（2 张年份分表） |
| 142 | `lh_dc_wealth_qualitative_evaluation_data` | 联合智评理财产品评价定性指标表 | product_code,calculate_date | 19 | calculation_metric.lh_dc_wealth_qualitative_evaluation_data |
| 143 | `lh_dc_wealth_return_evaluation_data` | 联合智评理财产品收益评价定量指标表 | product_code,calculate_date | 62 | calculation_metric.lh_dc_wealth_return_evaluation_data |
| 144 | `lh_dc_wealth_return_evaluation_score1` | 联合智评理财产品收益评价一级指标评分表 | product_code,calculate_date | 18 | calculation_metric.lh_dc_wealth_return_evaluation_score1 |
| 145 | `lh_dc_wealth_return_evaluation_score2` | 联合智评理财产品收益评价二级指标评分表 | product_code,calculate_date | 19 | calculation_metric.lh_dc_wealth_return_evaluation_score2 |
| 146 | `lh_dc_wealth_return_evaluation_score3` | 联合智评理财产品收益评价三级指标评分表 | product_code,calculate_date | 51 | calculation_metric.lh_dc_wealth_return_evaluation_score3 |
| 147 | `lh_dc_wealth_risk_evaluation_data` | 联合智评理财产品风险评价定量指标表 | product_code,calculate_date | 124 | calculation_metric.lh_dc_wealth_risk_evaluation_data |
| 148 | `lh_dc_wealth_risk_evaluation_score1` | 联合智评理财产品风险评价一级指标评分表 | product_code,calculate_date | 18 | calculation_metric.lh_dc_wealth_risk_evaluation_score1 |
| 149 | `lh_dc_wealth_risk_evaluation_score2` | 联合智评理财产品风险评价二级指标评分表 | product_code,calculate_date | 28 | calculation_metric.lh_dc_wealth_risk_evaluation_score2 |
| 150 | `lh_dc_wealth_risk_evaluation_score3` | 联合智评理财产品风险评价三级指标评分表 | product_code,calculate_date | 87 | calculation_metric.lh_dc_wealth_risk_evaluation_score3 |
| 151 | `lh_dc_wealth_comprehesive_evaluation_data` | 联合智评理财产品综合评价定量指标表 | product_code,calculate_date | 106 | calculation_metric.lh_dc_wealth_comprehesive_evaluation_data |
| 152 | `lh_dc_wealth_comprehesive_evaluation_score1` | 联合智评理财产品综合评价一级指标评分表 | product_code,calculate_date | 18 | calculation_metric.lh_dc_wealth_comprehesive_evaluation_score1 |
| 153 | `lh_dc_wealth_comprehesive_evaluation_score2` | 联合智评理财产品综合评价二级指标评分表 | product_code,calculate_date | 25 | calculation_metric.lh_dc_wealth_comprehesive_evaluation_score2 |
| 154 | `lh_dc_wealth_comprehesive_evaluation_score3` | 联合智评理财产品综合评价三级指标评分表 | product_code,calculate_date | 58 | calculation_metric.lh_dc_wealth_comprehesive_evaluation_score3 |
| 155 | `lh_dc_wealth_sp_evaluation_avg` | 理财产品评价定量指标同类平均值表 | same_prod_type,calculate_date | 74 | calculation_metric.lh_dc_wealth_sp_evaluation_avg |
| 156 | `lh_dc_wealth_sp_evaluation_median` | 理财产品评价定量指标同类中位数表 | same_prod_type,calculate_date | 74 | calculation_metric.lh_dc_wealth_sp_evaluation_median |
| 157 | `lh_dc_wealth_spp_evaluation_avg` | 理财产品评价定量指标同类同期限平均值表 | same_product_type_and_period,calculate_date | 74 | calculation_metric.lh_dc_wealth_spp_evaluation_avg |
| 158 | `lh_dc_wealth_spp_evaluation_median` | 理财产品评价定量指标同类同期限中位数表 | same_product_type_and_period,calculate_date | 74 | calculation_metric.lh_dc_wealth_spp_evaluation_median |
| 159 | `lh_dc_wealth_annualized_simple_return_2019-2027` | 理财产品年化单利收益率表_年份分表 | sub_id,calculate_date | 66 | apidata2（7 张年份分表） |
| 160 | `lh_dc_wealth_annualized_simple_return2_2019-2027` | 理财产品年化单利收益率表2_年份分表 | sub_id,calculate_date | 50 | — |
| 161 | `lh_dc_wealth_annualized_simple_return_latest` | 理财产品年化单利收益率表_最新计算日期 | sub_id | 66 | — |
| 162 | `lh_dc_wealth_annualized_compound_return_2019-2027` | 理财产品年化复利收益率表_年份分表 | sub_id,calculate_date | 66 | apidata2（7 张年份分表） |
| 163 | `lh_dc_wealth_annualized_compound_return2_2019-2027` | 理财产品年化复利收益率表2_年份分表 | sub_id,calculate_date | 50 | — |
| 164 | `lh_dc_wealth_accumulated_return_2019-2027` | 理财产品累计收益率表_年份分表 | sub_id,calculate_date | 66 | apidata2（7 张年份分表） |
| 165 | `lh_dc_wealth_accumulated_return2_2019-2027` | 理财产品累计收益率表2_年份分表 | sub_id,calculate_date | 50 | — |
| 166 | `lh_dc_wealth_bff_accumulated_return_2019-2027` | 理财产品固定费前累计收益率表_年份分表 | sub_id,calculate_date | 66 | apidata2（7 张年份分表） |
| 167 | `lh_dc_wealth_bff_accumulated_return2_2019-2027` | 理财产品固定费前累计收益率表2_年份分表 | sub_id,calculate_date | 50 | — |
| 168 | `lh_dc_wealth_bff_annualized_simple_return_2019-2027` | 理财产品固定费前年化单利收益率表_年份分表 | sub_id,calculate_date | 66 | apidata2（7 张年份分表） |
| 169 | `lh_dc_wealth_bff_annualized_simple_return2_2019-2027` | 理财产品固定费前年化单利收益率表2_年份分表 | sub_id,calculate_date | 50 | — |
| 170 | `lh_dc_wealth_bff_annualized_compound_return_2019-2027` | 理财产品固定费前年化复利收益率表_年份分表 | sub_id,calculate_date | 67 | apidata2（7 张年份分表） |
| 171 | `lh_dc_wealth_bff_annualized_compound_return2_2019-2027` | 理财产品固定费前年化复利收益率表2_年份分表 | sub_id,calculate_date | 50 | — |
| 172 | `lh_dc_wealth_annualized_daily_return_2019-2027` | 理财产品每日年化收益率表_年份分表 | sub_id,calculate_date | 26 | — |
| 173 | `lh_dc_wealth_bff_annualized_daily_return_2019-2027` | 理财产品固定费前每日年化收益率表_年份分表 | sub_id,calculate_date | 26 | — |
| 174 | `lh_dc_wealth_daily_growth_2019-2027` | 理财产品每日增长率表_年份分表 | sub_id,calculate_date | 9 | apidata2（7 张年份分表） |
| 175 | `lh_dc_wealth_max_drawdown_2019-2027` | 理财产品最大回撤表_年份分表 | sub_id,calculate_date | 66 | apidata2（7 张年份分表） |
| 176 | `lh_dc_wealth_max_drawdown2_2019-2027` | 理财产品最大回撤表2_年份分表 | sub_id,calculate_date | 50 | — |
| 177 | `lh_dc_wealth_max_drawdown_latest` | 理财产品最大回撤表_最新计算日期 | sub_id | 66 | — |
| 178 | `lh_dc_wealth_max_drawdown_time_2019-2027` | 理财产品最大回撤时间表_年份分表 | sub_id,calculate_date | 50 | — |
| 179 | `lh_dc_wealth_volatility_seven_day_basis_2019-2027` | 理财产品波动率表_年份分表 | sub_id,calculate_date | 60 | apidata2（7 张年份分表） |
| 180 | `lh_dc_wealth_volatility_seven_day_basis2_2019-2027` | 理财产品波动率表2_年份分表 | sub_id,calculate_date | 50 | — |
| 181 | `lh_dc_wealth_calmar1_2019-2027` | 理财产品卡玛比率表1_年份分表 | sub_id,calculate_date | 24 | apidata2（7 张年份分表） |
| 182 | `lh_dc_wealth_calmar2_2019-2027` | 理财产品卡玛比率表2_年份分表 | sub_id,calculate_date | 24 | apidata2（7 张年份分表） |
| 183 | `lh_dc_wealth_calmar3_2019-2027` | 理财产品卡玛比率表3_年份分表 | sub_id,calculate_date | 24 | apidata2（7 张年份分表） |
| 184 | `lh_dc_wealth_jensen_seven_day_basis1_2019-2027` | 理财产品詹森比率计算表1_年份分表 | sub_id,calculate_date | 30 | — |
| 185 | `lh_dc_wealth_jensen_seven_day_basis2_2019-2027` | 理财产品詹森比率计算表2_年份分表 | sub_id,calculate_date | 24 | — |
| 186 | `lh_dc_wealth_jensen_seven_day_basis3_2019-2027` | 理财产品詹森比率计算表3_年份分表 | sub_id,calculate_date | 30 | — |
| 187 | `lh_dc_wealth_information_ratio_seven_day_basis1_2019-2027` | 理财产品信息比率计算表1_年份分表 | sub_id,calculate_date | 30 | — |
| 188 | `lh_dc_wealth_information_ratio_seven_day_basis2_2019-2027` | 理财产品信息比率计算表2_年份分表 | sub_id,calculate_date | 24 | — |
| 189 | `lh_dc_wealth_information_ratio_seven_day_basis3_2019-2027` | 理财产品信息比率计算表3_年份分表 | sub_id,calculate_date | 30 | — |
| 190 | `lh_dc_wealth_beta_seven_day_basis1_2019-2027` | 理财产品beta计算表1_年份分表 | sub_id,calculate_date | 30 | — |
| 191 | `lh_dc_wealth_beta_seven_day_basis2_2019-2027` | 理财产品beta计算表2_年份分表 | sub_id,calculate_date | 24 | — |
| 192 | `lh_dc_wealth_beta_seven_day_basis3_2019-2027` | 理财产品beta计算表3_年份分表 | sub_id,calculate_date | 30 | — |
| 193 | `lh_dc_wealth_kurtosis1_2019-2027` | 理财产品峰度表1_年份分表 | sub_id,calculate_date | 30 | apidata2（7 张年份分表） |
| 194 | `lh_dc_wealth_kurtosis2_2019-2027` | 理财产品峰度表2_年份分表 | sub_id,calculate_date | 24 | apidata2（7 张年份分表） |
| 195 | `lh_dc_wealth_kurtosis3_2019-2027` | 理财产品峰度表3_年份分表 | sub_id,calculate_date | 24 | apidata2（7 张年份分表） |
| 196 | `lh_dc_wealth_skewness1_2019-2027` | 理财产品偏度计算表1_年份分表 | sub_id,calculate_date | 30 | apidata2（7 张年份分表） |
| 197 | `lh_dc_wealth_skewness2_2019-2027` | 理财产品偏度计算表2_年份分表 | sub_id,calculate_date | 24 | apidata2（7 张年份分表） |
| 198 | `lh_dc_wealth_skewness3_2019-2027` | 理财产品偏度计算表3_年份分表 | sub_id,calculate_date | 24 | apidata2（7 张年份分表） |
| 199 | `lh_dc_wealth_overcome_benchmark_ratio1_2019-2027` | 理财产品战胜业绩比较基准的比例表1_年份分表 | sub_id,calculate_date | 18 | — |
| 200 | `lh_dc_wealth_overcome_benchmark_ratio2_2019-2027` | 理财产品战胜业绩比较基准的比例表2_年份分表 | sub_id,calculate_date | 15 | — |
| 201 | `lh_dc_wealth_overcome_benchmark_ratio3_2019-2027` | 理财产品战胜业绩比较基准的比例表3_年份分表 | sub_id,calculate_date | 18 | — |
| 202 | `lh_dc_wealth_downward_volatility_seven_day_basis_2019-2027` | 理财产品下行波动率表_年份分表 | sub_id,calculate_date | 60 | apidata2（7 张年份分表） |
| 203 | `lh_dc_wealth_downward_volatility_seven_day_basis2_2019-2027` | 理财产品下行波动率表2_年份分表 | sub_id,calculate_date | 50 | — |
| 204 | `lh_dc_wealth_this_month_supplement_return_2019-2027` | 理财产品本月以来收益率补充表_年份分表 | sub_id,calculate_date | 24 | — |
| 205 | `lh_dc_wealth_this_month_supplement_before_fixed_fee_return_2019-2027` | 理财产品本月以来固定费前收益率补充表_年份分表 | sub_id,calculate_date | 24 | — |
| 206 | `lh_dc_wealth_this_month_supplement_risk_2019-2027` | 理财产品的本月以来风险指标补充表_年份分表 | sub_id,calculate_date | 36 | — |
| 207 | `lh_dc_wealth_this_month_supplement_risk_adjust_return_2019-2027` | 理财产品本月以来风险调整后收益指标计算表_年份分表 | sub_id,calculate_date | 24 | — |
| 208 | `lh_dc_wealth_tracking_error_seven_day_basis1_2019-2027` | 理财产品跟踪误差计算表1_年份分表 | sub_id,calculate_date | 30 | — |
| 209 | `lh_dc_wealth_tracking_error_seven_day_basis2_2019-2027` | 理财产品跟踪误差计算表2_年份分表 | sub_id,calculate_date | 24 | — |
| 210 | `lh_dc_wealth_tracking_error_seven_day_basis3_2019-2027` | 理财产品跟踪误差计算表3_年份分表 | sub_id,calculate_date | 30 | — |
| 211 | `lh_dc_wealth_net_worth_break_rate1_2019-2027` | 理财产品单位净值破净比率表1_年份分表 | sub_id,calculate_date | 14 | — |
| 212 | `lh_dc_wealth_net_worth_break_rate2_2019-2027` | 理财产品单位净值破净比率表2_年份分表 | sub_id,calculate_date | 12 | — |
| 213 | `lh_dc_wealth_net_worth_break_rate3_2019-2027` | 理财产品单位净值破净比率表3_年份分表 | sub_id,calculate_date | 14 | — |
| 214 | `lh_dc_wealth_sortino_seven_day_basis_2019-2027` | 理财产品索提诺比率计算表_年份分表 | sub_id,calculate_date | 60 | apidata2（7 张年份分表） |
| 215 | `lh_dc_wealth_sharpe_seven_day_basis_2019-2027` | 理财产品夏普比率计算表_年份分表 | sub_id,calculate_date | 60 | apidata2（7 张年份分表） |
| 216 | `lh_dc_wealth_seven_day_supplement_2019-2027` | 理财产品近7日指标补充表_年份分表 | sub_id,calculate_date | 36 | — |
| 217 | `lh_dc_wealth_excess_return_2019-2027` | 理财产品超额收益率表_年份分表 | sub_id,calculate_date | 15 | — |
| 218 | `lh_dc_wealth_interpolate_value_2019-2027` | 理财产品净值插值表_年份分表 | sub_id,calculate_date | 12 | — |
| 219 | `lh_dc_wealth_open_period_index` | 理财产品开放周期指标计算表 | sub_id,	period_start_date,period_end_date | 71 | apidata2.lh_dc_wealth_open_period_index |
| 220 | `lh_dc_wealth_open_period_index2` | 理财产品开放周期指标计算表2 | sub_id,	period_start_date,period_end_date | 26 | apidata2.lh_dc_wealth_open_period_index2 |
| 221 | `lh_dc_wealth_open_period_return` | 理财产品开放周期收益指标计算表 | sub_id,	period_start_date,period_end_date | 38 | — |
| 222 | `lh_dc_wealth_open_period_risk` | 理财产品开放周期风险指标计算表 | sub_id,	period_start_date,period_end_date | 58 | — |
| 223 | `lh_dc_wealth_open_period_risk_adjust_return` | 理财产品开放周期风险调整后收益指标计算表 | sub_id,	period_start_date,period_end_date | 26 | — |
| 224 | `lh_dc_wealth_open_period_before_fixed_fee_return` | 理财产品开放周期固定费前收益指标计算表 | sub_id,	period_start_date,period_end_date | 38 | — |
| 225 | `lh_dc_wealth_open_period_information_ratio` | 理财产品开放周期信息比率指标计算表 | sub_id,	period_start_date,period_end_date | 32 | — |
| 226 | `lh_dc_wealth_open_period_net_worth_break_rate` | 理财产品开放周期净值破净比率表 | sub_id,	period_start_date,period_end_date | 10 | — |
| 227 | `lh_dc_wealth_open_period_overcome_benchmark_ratio` | 理财产品开放周期战胜业绩比较基准的比例表 | sub_id,	period_start_date,period_end_date | 11 | — |
| 228 | `lh_dc_wealth_positive_open_period_return` | 理财产品开放周期理财产品开放周期正收益率表 | sub_id,	period_start_date,period_end_date | 12 | — |
| 229 | `lh_dc_wealth_open_period_max_drawdown` | 理财产品开放周期最大回撤时间表 | sub_id,	period_start_date,period_end_date | 12 | — |

### 3.2 表字段明细

#### 1. APP货架数据表（`lh_dc_wealth_app_shelf_label_data`）

- **业务主键**：`org_id,shelf_label,order_number,data_capture_time`
- **表说明**：该表主要包含各销售银行的手机银行APP渠道上展示的理财产品货架位置数据。货架位置是指在手机银行APP渠道上展示的不同板块、不同筛选条件下，理财产品在结果列表中所处的位置。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) |  | PRI |  |  |
| 2 | `org_id` | int(11) | 银行id | MUL | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `md5` | varchar(32) | 索引 | UNI |  |  |
| 4 | `sale_agency` | varchar(30) | 销售机构 |  |  |  |
| 5 | `product_code` | varchar(50) | 产品登记编码 |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 6 | `product_name` | varchar(50) | 产品名称 |  |  |  |
| 7 | `sale_code` | varchar(50) | 销售代码 |  |  |  |
| 8 | `shelf_label` | varchar(20) | 货架标签 |  | 关联lh_dc_wealth_app_shelf_label_source表的shelf_label_mark（筛选org_id相同，valid=1，start_time<=data_capture_time，end_time为空或>=data_capture_time），获取货架标签信息。 |  |
| 9 | `order_number` | varchar(10) | 产品排序 |  |  |  |
| 10 | `sale_status` | varchar(30) | 销售状态 |  |  |  |
| 11 | `shelf_yield` | varchar(255) | 收益率取值 |  |  |  |
| 12 | `shelf_yield_type` | varchar(30) | 收益率类型 |  |  |  |
| 13 | `issuer_agency` | varchar(50) | 发行机构 |  |  |  |
| 14 | `num_of_purchase` | varchar(20) | 申购人数 |  |  |  |
| 15 | `over_status` | int(11) | 同步状态位 |  |  |  |
| 16 | `data_capture_time` | datetime | 原始数据更新日期 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |
| 19 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 17 | `spider_order` | varchar(10) | 每天第几次采集数据 |  |  | 实库新增 |
| 18 | `shelf_yield_type_std` | varchar(30) | 收益率类型标准值 |  |  | 实库新增 |
| 19 | `sale_status_std` | varchar(30) | 销售状态-标准化 |  |  | 实库新增 |
| 20 | `app_product_id` | varchar(40) | app产品id(bank_id+sale_code+sale_name+app_name组成的md5) |  |  | 实库新增 |

#### 2. APP货架体系表（`lh_dc_wealth_app_shelf_label_source`）

- **业务主键**：`org_id,app_name,login_type,shelf_label_mark,start_time,end_time`
- **表说明**：该表主要包含各销售银行的手机银行APP渠道上展示的货架体系数据。货架体系是指在手机银行APP渠道上展示的页面板块、筛选条件等设置。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) |  | PRI |  |  |
| 2 | `org_id` | int(11) | 机构id |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `app_name` | varchar(50) | 货架数据来源APP名称 |  |  |  |
| 4 | `shelf_label_mark` | varchar(20) | 排序渠道来源标记 |  | 关联lh_dc_wealth_app_shelf_label_data表的shelf_label（筛选org_id相同，valid=1，start_time<=data_capture_time，end_time为空或>=data_capture_time）。 |  |
| 5 | `shelf_label_source` | varchar(100) | 排序渠道来源 |  |  |  |
| 6 | `start_time` | varchar(10) | 分类栏目的起始日 |  |  |  |
| 7 | `end_time` | varchar(10) | 分类栏目的终止日 |  |  |  |
| 8 | `status` | tinyint(4) | 启用状态，0为启用，其他为未启用 |  |  |  |
| 9 | `login_type` | varchar(255) | 登录类型 |  |  |  |
| 10 | `l1shelf` | varchar(80) | 一级货架 |  |  |  |
| 11 | `l2shelf` | varchar(80) | 二级货架 |  |  |  |
| 12 | `l3shelf` | varchar(80) | 三级货架 |  |  |  |
| 13 | `l4shelf` | varchar(80) | 四级货架 |  |  |  |
| 14 | `note_text` | varchar(255) | 备注 |  |  |  |
| 15 | `app_version` | varchar(40) | App版本 |  |  |  |
| 16 | `os_type` | varchar(40) | 系统版本：iOS、Android |  |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 18 | `create_time` | datetime |  |  |  |  |
| 19 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 17 | `main_flag` | tinyint(4) | 货架标签主标识，1=是，0=否 |  |  | 实库新增 |
| 18 | `shelf_type` | tinyint(4) | 货架类型，1=一般货架，2=私行，3=页面推荐，4=个人养老金 |  |  | 实库新增 |
| 19 | `shelf_label_id` | varchar(32) | 货架标签id（org_id+app_name+login_type+shelf_label_mark组成的md5） |  |  | 实库新增 |

#### 3. APP每日产品表（`lh_dc_wealth_app_daily_product_data`）

- **业务主键**：`capture_date,app_product_id`
- **表说明**：该表主要包含各销售银行的手机银行APP渠道上每日展示的理财产品数据，包含在售产品和展示出来的不在售产品。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(11) | 自增id | PRI |  |  |
| 2 | `capture_date` | date | 数据日期 | MUL |  |  |
| 3 | `app_product_id` | varchar(40) | 营销数据库产品id | MUL |  |  |
| 4 | `app_name` | varchar(50) | 销售渠道 | MUL |  |  |
| 5 | `sale_org_id` | int(11) | 销售机构id | MUL | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 6 | `sale_agency` | varchar(30) | 销售机构 |  |  |  |
| 7 | `sale_name` | varchar(50) | 销售名称 |  |  |  |
| 8 | `sale_org_sale_code` | varchar(50) | 销售机构销售代码 |  |  |  |
| 9 | `sale_status` | varchar(30) | 销售状态 |  |  |  |
| 10 | `sale_status_std` | varchar(30) | 销售状态-标准化 |  |  |  |
| 11 | `shelf_yield` | varchar(255) | 收益率取值 |  |  |  |
| 12 | `shelf_yield_type` | varchar(30) | 收益率类型 |  |  |  |
| 13 | `num_of_purchase` | varchar(20) | 申购人数 |  |  |  |
| 14 | `issue_org_id` | varchar(50) | 发行机构id |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 15 | `issue_agency` | varchar(50) | 发行机构 |  |  |  |
| 16 | `sub_id` | varchar(40) | 子产品id | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 17 | `issue_org_sale_code` | varchar(50) | 发行机构销售代码 |  |  |  |
| 18 | `product_code` | varchar(64) | 登记编码 | MUL |  |  |
| 19 | `valid` | tinyint(4) | 是否有效(0无效，1有效) |  |  |  |
| 20 | `create_time` | datetime | 创建日期 |  |  |  |
| 21 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 22 | `is_hot` | tinyint(4) | 主推/热销（此字段标记为1的即为主推热销产品） |  |  | 实库新增 |
| 23 | `highlight` | longtext | 亮点内容 |  |  | 实库新增 |
| 24 | `app_label` | longtext | 产品标签 |  |  | 实库新增 |

#### 4. APP产品汇总表（`lh_dc_wealth_app_product_data`）

- **业务主键**：`app_product_id`
- **表说明**：该表主要包含各销售银行的手机银行APP渠道上展示过的所有理财产品。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增id | PRI |  |  |
| 2 | `app_product_id` | varchar(40) | 营销数据库产品id | MUL |  |  |
| 3 | `app_name` | varchar(100) | 销售渠道 | MUL |  |  |
| 4 | `sale_org_id` | int(11) | 销售机构id | MUL | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 5 | `sale_agency` | varchar(30) | 销售机构 |  |  |  |
| 6 | `sale_name` | varchar(50) | 销售名称 |  |  |  |
| 7 | `sale_org_sale_code` | varchar(50) | 销售机构销售代码 |  |  |  |
| 8 | `first_capture_time` | datetime | 首次获取时间 |  |  |  |
| 9 | `issue_agency` | varchar(50) | 发行机构 |  |  |  |
| 10 | `issue_org_id` | int(11) | 发行机构id |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 11 | `sub_id` | varchar(40) | 子产品id | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 12 | `issue_org_sale_code` | varchar(50) | 发行机构销售代码 |  |  |  |
| 13 | `product_code` | varchar(64) | 登记编码 | MUL |  |  |
| 14 | `match_type` | tinyint(4) | 匹配类型 |  | 0=待匹配，1=匹配成功 |  |
| 15 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 16 | `create_time` | datetime | 创建日期 |  |  |  |
| 17 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 5. APP现金宝组合表（`lh_dc_wealth_cash_tool`）

- **业务主键**：`sale_org,management_tool_name`
- **表说明**：该表主要包含销售银行手机银行APP渠道销售的现金管理类理财产品组合数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | ID | PRI |  |  |
| 2 | `cash_id` | int(11) | CASH_ID |  |  |  |
| 3 | `sale_org` | int(11) | 销售机构 |  |  |  |
| 4 | `management_tool_name` | varchar(128) | 现金管理工具组合名称 |  |  |  |
| 5 | `comb_daily_quick_redemption_amount` | double | 组合每日快速赎回金额（元） |  |  |  |
| 6 | `combination_product_amount` | double | 组合产品总额度 |  |  |  |
| 7 | `combination_product_count` | int(11) | 组合产品总数 |  |  |  |
| 8 | `combination_product_type` | varchar(128) | 组合产品类型 |  |  |  |
| 9 | `risk_level` | varchar(128) | 风险等级 |  |  |  |
| 10 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 11 | `create_time` | datetime | 创建日期 |  |  |  |
| 12 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 6. APP现金宝组合详情表（`lh_dc_wealth_cash_tool_detail`）

- **业务主键**：`cash_id,issue_org,underlying_product_code,underlying_sale_code`
- **表说明**：该表主要包含销售机构手机银行APP渠道现金管理类产品组合的底层产品详情数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | ID | PRI |  |  |
| 2 | `cash_id` | varchar(23) | 现金管理工具表id |  | 关联lh_dc_wealth_cash_tool表的cash_id，获取现金宝组合基本信息 |  |
| 3 | `release_org` | int(11) | 发行机构 |  |  |  |
| 4 | `daily_quick_redemption_amount` | double | 每日快速赎回金额（元） |  |  |  |
| 5 | `underlying_product_type` | varchar(128) | 底层产品类型 |  |  |  |
| 6 | `issue_org` | int(11) | 底层产品发行机构 |  |  |  |
| 7 | `underlying_product_name` | varchar(128) | 底层产品名称 |  |  |  |
| 8 | `underlying_product_code` | varchar(64) | 底层产品登记编码 |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 9 | `underlying_sale_code` | varchar(64) | 底层产品销售代码 |  | 关联lh_dc_wealth_sub_product的product_code+sale_code，获取子产品信息 |  |
| 10 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 11 | `create_time` | datetime | 创建日期 |  |  |  |
| 12 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 7. APP剩余额度数据表（`lh_dc_wealth_app_data_parse`）

- **业务主键**：`org_id,bank_inner_code,product_name,data_capture_time`
- **表说明**：该表主要包含销售银行手机银行APP渠道上展示的理财产品剩余额度数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `md5` | varchar(32) | 唯一索引 | MUL |  |  |
| 3 | `product_name` | varchar(100) | 产品名称 |  |  |  |
| 4 | `org_id` | int(11) | 销售机构代码 |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 5 | `product_code` | varchar(40) | 产品登记编码 |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 6 | `bank_inner_code` | varchar(40) | 内部识别码 |  | 关联lh_dc_wealth_sub_product表的sale_code，获取子产品基本信息 |  |
| 7 | `sales_agency` | varchar(100) | 销售机构名称 |  |  |  |
| 8 | `issuer_org_name` | varchar(100) | 发行机构名称 |  |  |  |
| 9 | `remainquota` | varchar(40) | 剩余金额 |  |  |  |
| 10 | `remainquota_ch` | varchar(40) | 剩余金额文字 |  |  |  |
| 11 | `remainquota_rate` | varchar(40) | 剩余比例 |  |  |  |
| 12 | `totalquota` | varchar(40) | 产品总额度 |  |  |  |
| 13 | `valid` | tinyint(2) | 是否有效(0无效，1有效) |  |  |  |
| 14 | `create_time` | datetime | 创建日期 |  |  |  |
| 15 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 16 | `data_capture_time` | datetime | 数据采集时间 |  |  |  |

#### 8. APP榜单数据表（`lh_dc_wealth_app_ranking_list`）

- **业务主键**：`app_product_id,data_capture_time`
- **表说明**：该表主要包含销售银行手机银行APP渠道上展示的产品榜单。
- **同名副本**：apidata2.lh_dc_wealth_app_ranking_list

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `app_product_id` | varchar(40) | 营销数据库产品id | MUL | 关联lh_dc_wealth_app_product_data（关联字段为该表的app_product_id），获取子产品信息表的sub_id |  |
| 3 | `data_capture_time` | datetime | 数据日期 | MUL |  |  |
| 4 | `app_name` | varchar(50) | 销售渠道 |  |  |  |
| 5 | `sale_org_id` | int(11) | 销售机构id |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 6 | `sale_agency` | varchar(30) | 销售机构 |  |  |  |
| 7 | `rank_list_name` | varchar(255) | 榜单名称 |  |  |  |
| 8 | `rank_num` | int(11) | 榜单位置 |  |  |  |
| 9 | `product_type` | tinyint(4) | 产品类型(1:理财,2:基金,3:其他) |  |  |  |
| 10 | `list_prod_name` | varchar(255) | 榜单产品名称 |  |  |  |
| 11 | `list_yield_type` | varchar(64) | 榜单收益类型 |  |  |  |
| 12 | `list_yield` | varchar(64) | 榜单收益数值 |  |  |  |
| 13 | `list_prod_label1` | varchar(255) | 榜单产品标签1 |  |  |  |
| 14 | `list_prod_label2` | varchar(255) | 榜单产品标签2 |  |  |  |
| 15 | `shelf_num` | int(11) | 出现货架总数 |  |  |  |
| 16 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 17 | `create_time` | datetime | 创建时间 |  |  |  |
| 18 | `update_time` | datetime | 更新时间(按此列做 UT 增量) | MUL |  |  |

#### 9. APP产品标签表（`lh_dc_wealth_app_product_label`）

- **业务主键**：`app_name,app_product_id,data_capture_time`
- **表说明**：该表主要包含销售银行手机银行APP渠道上展示的理财产品标签。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `app_product_id` | varchar(40) | 营销数据库产品id | MUL | 关联lh_dc_wealth_app_product_data（关联字段为该表的app_product_id），获取子产品信息表的sub_id |  |
| 3 | `app_name` | varchar(40) | APP名称 | MUL |  |  |
| 4 | `sale_agency` | varchar(64) | 销售机构 |  |  |  |
| 5 | `sale_org_id` | int(11) | 销售机构ID |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 6 | `data_capture_time` | datetime | 数据日期 | MUL |  |  |
| 7 | `sale_name` | varchar(255) | 销售名称 |  |  |  |
| 8 | `sale_org_sale_code` | varchar(50) | 销售机构销售代码 |  |  |  |
| 9 | `app_label` | varchar(1000) | 页面展示标签 |  |  |  |
| 10 | `app_detail_label` | varchar(1000) | 详情页展示标签 |  |  |  |
| 11 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 12 | `create_time` | datetime | 创建时间 |  |  |  |
| 13 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 10. 母产品基本信息表（`lh_dc_wealth_product`）

- **业务主键**：`product_id`
- **表说明**：该表为理财产品母产品维度的基本信息表，保存理财产品的登记编码、产品名称、募集方式、募集币种、运作模式、募集日期、成立日期等基本信息，以理财网登记编码角度对产品进行统计和介绍。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL |  |  |
| 3 | `product_code` | varchar(64) | 理财信息登记系统登记编码 | MUL |  |  |
| 4 | `is_cw` | tinyint(4) | 是否与中国理财网一致(1是0否) |  |  |  |
| 5 | `product_name` | varchar(255) | 理财产品名称 |  |  |  |
| 6 | `raising_type` | tinyint(4) | 募集方式（1:公募,2:私募） |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='raising_type'，获取字典值 |  |
| 7 | `raising_currency` | tinyint(4) | 募集币种（数据字典1：币种） |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='currency'，获取字典值 |  |
| 8 | `principal_currency` | tinyint(4) | 本金兑付币种（数据字典1：币种） |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='currency'，获取字典值 |  |
| 9 | `revenue_currency` | tinyint(4) | 收益兑付币种（数据字典1：币种） |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='currency'，获取字典值 |  |
| 10 | `is_structured_graded_product` | tinyint(4) | 是否为结构化（分级）产品(1是0否) |  |  |  |
| 11 | `is_net_worth_type` | tinyint(4) | 是否净值型(1是0否) |  |  |  |
| 12 | `is_net_worth_include_expenses` | tinyint(4) | 净值是否包含费用(1是0否) |  |  |  |
| 13 | `annual_interest_days` | int(11) | 每年计息天数 |  |  |  |
| 14 | `is_qdii` | tinyint(4) | 是否QDII(1是0否) |  |  |  |
| 15 | `is_apply_new_shares` | tinyint(4) | 是否新股申购(1是0否) |  |  |  |
| 16 | `invest_object` | varchar(64) | 投资中间标的（1:信托计划,2:公募基金,3:基金公司资产管理计划,4:券商资产管理计划,5:保险投资计划,6:有限合伙企业,7:结构性票据,8:理财直接融资工具） |  |  |  |
| 17 | `is_credit_enhancement_measures` | tinyint(4) | 产品有无增信措施(1是0否) |  |  |  |
| 18 | `credit_enhancement_org_type` | tinyint(4) | 产品增信机构类型（1:广义政府机构,2:非金融性公司,3:金融性公司,4:住户部门,5:国外部门） |  |  |  |
| 19 | `credit_enhancement_form` | varchar(100) | 产品增信形式（1:内部增级,2:外部增级,3:内外部增级） |  |  |  |
| 20 | `first_raising_start_date` | date | 首次募集开始日期 |  |  |  |
| 21 | `first_raising_end_date` | date | 首次募集结束日期 |  |  |  |
| 22 | `actual_raising_amount` | decimal(32,2) | 实际募集规模（元） |  |  |  |
| 23 | `actual_raising_share` | decimal(32,2) | 实际募集份额（份） |  |  |  |
| 24 | `actual_raising_statement` | varchar(100) | 实际募集情况披露说明（1:未成立,2:有公告有数据,3:有公告无数据,4:未找到成立公告,5:募集失败） |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='actual_raising_statement'，获取字典值 |  |
| 25 | `product_start_date` | date | 产品成立日期 |  |  |  |
| 26 | `product_start_date_latest` | date | 产品成立最晚日期 |  |  |  |
| 27 | `product_end_date_earliest` | date | 产品最早结束日期 |  |  |  |
| 28 | `product_end_date` | date | 产品结束日期 |  |  |  |
| 29 | `actual_start_date` | date | 实际成立日期 | MUL |  |  |
| 30 | `actual_start_date_latest` | date | 实际成立最晚日期 |  |  |  |
| 31 | `actual_end_date_earliest` | date | 实际最早结束日期 |  |  |  |
| 32 | `actual_end_date` | date | 实际结束日期 |  |  |  |
| 33 | `is_fixed_term` | tinyint(4) | 是否有固定期限(1是0否) |  |  |  |
| 34 | `closure_period_start_date` | date | 封闭期开始日期 |  |  |  |
| 35 | `closure_period_end_date` | date | 封闭期结束日期 |  |  |  |
| 36 | `min_holding_period` | int(11) | 最短持有期限(天) |  |  |  |
| 37 | `delays_number` | int(11) | 延期次数 |  |  |  |
| 38 | `is_early_termination` | tinyint(4) | 是否提前终止(1是0否) |  |  |  |
| 39 | `early_termination_date` | date | 提前终止日期 |  |  |  |
| 40 | `is_free_redemption` | int(11) | 最短持有期后是否自由赎回(1是0否) |  |  |  |
| 41 | `oper_pattern` | tinyint(4) | 运作模式（1:开放式，2:封闭式） |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='oper_pattern'，获取字典值 |  |
| 42 | `open_type` | tinyint(4) | 开放方式 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='open_type'，获取字典值 |  |
| 43 | `open_type2` | tinyint(4) | 开放方式-二级类型 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='open_type2'，获取字典值 |  |
| 44 | `is_multi_share` | tinyint(4) | 是否是多份额(1是0否) |  | 用于判断母产品是否有2个以上的子份额 |  |
| 45 | `product_status` | tinyint(4) | 产品状态 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_status'，获取字典值 |  |
| 46 | `is_struct` | tinyint(4) | 是否结构产品(1是0否) |  |  |  |
| 47 | `auto_redemption_type` | tinyint(4) | 自动赎回(1是0否) |  |  |  |
| 48 | `is_split_schedule` | tinyint(4) | 是否按期拆分(1是0否) |  |  |  |
| 49 | `is_embedded_type` | tinyint(4) | 结构性产品嵌入的衍生品结构类型 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='struct_type'，获取字典值 |  |
| 50 | `is_upper_limit` | tinyint(4) | 是否收益上限(1是0否) |  |  |  |
| 51 | `org_id` | int(11) | 发行机构id | MUL | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 52 | `issuer_code` | varchar(100) | 产品代码 |  |  |  |
| 53 | `raising_max` | decimal(18,2) | 募集上限(元) |  |  |  |
| 54 | `raising_min` | decimal(18,2) | 募集下限(元) |  |  |  |
| 55 | `is_test` | tinyint(4) | 是否测试(1是0否) |  |  |  |
| 56 | `is_direct_selling` | tinyint(4) | 是否直销(1是0否) | MUL |  |  |
| 57 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） | MUL |  |  |
| 58 | `create_time` | datetime | 创建日期 |  |  |  |
| 59 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 11. 母产品信息宽表（`lh_dc_wealth_product_wide_table`）

- **业务主键**：`product_id`
- **表说明**：该表为理财产品母产品维度的基本信息宽表，保存理财产品的常用信息。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `product_id` | varchar(64) | 产品ID | MUL |  |  |
| 3 | `product_code` | varchar(64) | 登记编码 | MUL |  |  |
| 4 | `product_name` | varchar(255) | 理财产品名称 |  |  |  |
| 5 | `issuer_org_name` | varchar(64) | 发行机构 |  |  |  |
| 6 | `issuer_org_type` | varchar(64) | 发行机构性质 |  |  |  |
| 7 | `series` | varchar(64) | 产品系列 |  |  |  |
| 8 | `sale_code` | text | 发行机构销售代码 |  |  |  |
| 9 | `product_status` | varchar(8) | 产品状态 |  |  |  |
| 10 | `oper_pattern` | varchar(32) | 运作模式 |  |  |  |
| 11 | `open_type` | varchar(32) | 开放类型 |  |  |  |
| 12 | `internal_rating` | varchar(32) | 风险等级 |  |  |  |
| 13 | `investment_type` | varchar(32) | 投资性质 |  |  |  |
| 14 | `lh_secondary_classification1` | varchar(64) | 投资性质二级 |  |  |  |
| 15 | `is_apply_new_shares` | varchar(8) | 是否新股申购 |  |  |  |
| 16 | `raising_type` | varchar(32) | 募集方式 |  |  |  |
| 17 | `investment_manager` | varchar(128) | 投资管理人 |  |  |  |
| 18 | `custodian_bank` | varchar(128) | 资金托管行 |  |  |  |
| 19 | `customer_type` | varchar(128) | 销售对象 |  |  |  |
| 20 | `sales_area` | text | 销售地区 |  |  |  |
| 21 | `sales_channel` | varchar(255) | 销售渠道 |  |  |  |
| 22 | `is_direct_selling` | varchar(2) | 是否直销产品 |  |  |  |
| 23 | `raising_currency` | varchar(64) | 募集币种 |  |  |  |
| 24 | `revenue_currency` | varchar(64) | 收益兑付币种 |  |  |  |
| 25 | `is_code_change` | varchar(64) | 是否迁移产品 |  |  |  |
| 26 | `change_date` | varchar(64) | 迁移时间 |  |  |  |
| 27 | `product_code_old` | varchar(64) | 迁移前产品登记编码 |  |  |  |
| 28 | `issuer_org_old` | varchar(64) | 迁移前投资管理人 |  |  |  |
| 29 | `is_struct` | varchar(8) | 是否结构性产品 |  |  |  |
| 30 | `first_raising_start_date` | date | 首次募集开始日期 |  |  |  |
| 31 | `first_raising_end_date` | date | 首次募集结束日期 |  |  |  |
| 32 | `product_start_date` | date | 产品最早成立日期 |  |  |  |
| 33 | `product_start_date_latest` | date | 产品最晚成立日期 |  |  |  |
| 34 | `product_end_date_earliest` | date | 产品最早结束日期 |  |  |  |
| 35 | `product_end_date` | date | 产品最晚结束日期 |  |  |  |
| 36 | `actual_start_date` | date | 最早实际成立日期 |  |  |  |
| 37 | `actual_start_date_latest` | date | 最晚实际成立日期 |  |  |  |
| 38 | `actual_end_date_earliest` | date | 最早实际结束日期 |  |  |  |
| 39 | `actual_end_date` | date | 最晚实际结束日期 |  |  |  |
| 40 | `min_holding_period` | varchar(64) | 投资周期（天） |  |  |  |
| 41 | `period_type` | varchar(64) | 投资周期（区间） |  |  |  |
| 42 | `principal_arrival_date` | varchar(64) | 投资本金到账日 |  |  |  |
| 43 | `revenue_arrival_date` | varchar(64) | 投资收益到账日 |  |  |  |
| 44 | `is_early_termination` | varchar(8) | 是否提前终止 |  |  |  |
| 45 | `is_delay` | varchar(8) | 产品是否延期 |  |  |  |
| 46 | `delays_number` | int(11) | 延期次数 |  |  |  |
| 47 | `init_subscription_start_amount` | varchar(255) | 认购起点（元） |  |  |  |
| 48 | `subscription_start_amount` | varchar(255) | 申购起点（元） |  |  |  |
| 49 | `init_subscription_inc_amount` | varchar(255) | 认购递增金额（元） |  |  |  |
| 50 | `subscription_inc_amount` | varchar(255) | 申购递增金额（元） |  |  |  |
| 51 | `subscription_frequency` | varchar(64) | 申购频率 |  |  |  |
| 52 | `subscription_confirm_date` | varchar(64) | 申购确认日期 |  |  |  |
| 53 | `min_holding_share` | varchar(64) | 最低持有份额（份） |  |  |  |
| 54 | `redemption_frequency` | varchar(64) | 赎回频率 |  |  |  |
| 55 | `redemption_confirm_date` | varchar(64) | 赎回确认日期 |  |  |  |
| 56 | `benchmark_conclusion` | text | 业绩比较基准说明 |  |  |  |
| 57 | `benchmark_form` | varchar(64) | 业绩比较基准形式 |  |  |  |
| 58 | `benchmark_result` | text | 业绩比较基准（%） |  |  |  |
| 59 | `benchmark_min` | varchar(255) | 当前业绩比较基准下限（%） |  |  |  |
| 60 | `benchmark_max` | varchar(255) | 当前业绩比较基准上限（%） |  |  |  |
| 61 | `monetary_asset_min` | varchar(255) | 货币类资产比例下限(%) |  |  |  |
| 62 | `monetary_asset_max` | varchar(255) | 货币类资产比例上限(%) |  |  |  |
| 63 | `fixed_income_asset_min` | varchar(255) | 固定收益类资产比例下限(%) |  |  |  |
| 64 | `fixed_income_asset_max` | varchar(255) | 固定收益类资产比例上限(%) |  |  |  |
| 65 | `non_std_debt_asset_min` | varchar(255) | 非标准化债权类资产比例下限(%) |  |  |  |
| 66 | `non_std_debt_asset_max` | varchar(255) | 非标准化债权类资产比例上限(%) |  |  |  |
| 67 | `equity_asset_min` | varchar(255) | 权益类资产比例下限(%) |  |  |  |
| 68 | `equity_asset_max` | varchar(255) | 权益类资产比例上限(%) |  |  |  |
| 69 | `fin_dderivative_asset_min` | varchar(255) | 商品及金融衍生品类资产比例下限(%) |  |  |  |
| 70 | `fin_dderivative_asset_max` | varchar(255) | 商品及金融衍生品类资产比例上限(%) |  |  |  |
| 71 | `sale_orgs` | text | 代销机构 |  |  |  |
| 72 | `third_sale_orgs` | text | 第三方代销机构 |  |  |  |
| 73 | `sale_model` | varchar(64) | 代销模式 |  |  |  |
| 74 | `sales_fee_ins` | varchar(255) | 说明书销售费（%） |  |  |  |
| 75 | `custody_fee_ins` | varchar(255) | 说明书托管费（%） |  |  |  |
| 76 | `fixed_management_fee_ins` | varchar(255) | 说明书固定管理费（%） |  |  |  |
| 77 | `other_fee_ins` | varchar(255) | 说明书其他费用（%） |  |  |  |
| 78 | `init_subscription_fee_ins` | varchar(255) | 说明书认购费（%） |  |  |  |
| 79 | `subscription_fee_ins` | varchar(255) | 说明书申购费（%） |  |  |  |
| 80 | `redemption_fee_ins` | varchar(255) | 说明书赎回费（%） |  |  |  |
| 81 | `floating_fee_ins` | text | 说明书浮动管理费 |  |  |  |
| 82 | `latest_fee_date` | varchar(36) | 最新费用日期 |  |  |  |
| 83 | `latest_sales_fee` | varchar(255) | 最新销售费(%) |  |  |  |
| 84 | `latest_custody_fee` | varchar(255) | 最新托管费(%) |  |  |  |
| 85 | `latest_fixed_management_fee` | varchar(255) | 最新固定管理费(%) |  |  |  |
| 86 | `latest_other_fee` | varchar(255) | 最新其他费用(%) |  |  |  |
| 87 | `latest_init_subscription_fee` | varchar(255) | 最新认购费(%) |  |  |  |
| 88 | `latest_subscription_fee` | varchar(255) | 最新申购费(%) |  |  |  |
| 89 | `latest_redemption_fee` | varchar(255) | 最新赎回费(%) |  |  |  |
| 90 | `latest_floating_fee_date` | varchar(24) | 最新浮动费用日期 |  |  |  |
| 91 | `latest_floating_fee` | text | 最新浮动管理费(%) |  |  |  |
| 92 | `raising_max_total` | decimal(18,2) | 计划募集总规模 |  |  |  |
| 93 | `rmb_raising_max_total` | varchar(255) | 折合人民币计划募集总规模 |  |  |  |
| 94 | `actual_raising_amount_total` | varchar(255) | 实际募集总规模 |  |  |  |
| 95 | `rmb_actual_raising_amount_total` | varchar(255) | 折合人民币实际募集总规模 |  |  |  |
| 96 | `actual_raising_share_total` | varchar(255) | 实际募集总份额(份) |  |  |  |
| 97 | `latest_asset_date` | date | 最新规模日期 |  |  |  |
| 98 | `latest_asset_amount` | varchar(255) | 最新存续总规模 |  |  |  |
| 99 | `latest_rmb_asset_amount` | varchar(255) | 折合人民币最新存续总规模(元) |  |  |  |
| 100 | `latest_net_worth_date` | varchar(24) | 最新净值日期 |  |  |  |
| 101 | `latest_net_worth` | varchar(50) | 最新单位净值 |  |  |  |
| 102 | `latest_accumulated_net` | varchar(255) | 最新累计净值 |  |  |  |
| 103 | `net_frequency` | varchar(255) | 净值更新频率 |  |  |  |
| 104 | `payment_date` | varchar(24) | 兑付日期 |  |  |  |
| 105 | `payment_disclosure` | varchar(255) | 兑付说明 |  |  |  |
| 106 | `payment_yield` | varchar(255) | 兑付收益率（%） |  |  |  |
| 107 | `diff_yield_and_benchmark` | varchar(255) | 兑付收益率与业绩比较基准差值 |  |  |  |
| 108 | `is_higher_than_benchmark` | varchar(255) | 兑付是否达到业绩比较基准 |  |  |  |
| 109 | `product_revenue_type` | varchar(100) | 产品收益类型 |  |  |  |
| 110 | `is_test` | varchar(30) | 是否测试产品 |  |  |  |
| 111 | `create_time` | datetime | 创建时间 |  |  |  |
| 112 | `update_time` | datetime | 更新时间 |  |  |  |
| 113 | `valid` | int(11) | 是否有效（1有效 0失效） |  |  |  |

#### 12. 母产品登记编码变更记录表（`lh_dc_wealth_code_change_history`）

- **业务主键**：`product_id,change_date`
- **表说明**：该表包含理财产品登记编码变更的历史数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `change_date` | date | 变更日期 |  |  |  |
| 4 | `product_code_new` | varchar(64) | 理财网编码（新） |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 5 | `org_id_new` | int(11) | 管理机构id（新） |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 6 | `org_name_new` | varchar(100) | 管理机构名称（新） |  |  |  |
| 7 | `product_id_old` | varchar(40) | 产品ID（旧） |  |  |  |
| 8 | `product_code_old` | varchar(64) | 理财网编码（旧） |  |  |  |
| 9 | `org_id_old` | int(11) | 管理机构id（旧） |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 10 | `org_name_old` | varchar(100) | 管理机构名称（旧） |  |  |  |
| 11 | `change_reason` | tinyint(4) | 变更原因(1：产品迁移，2：发行机构重组，9：其它) |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='change_reason'，获取字典值 |  |
| 12 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 13 | `create_time` | datetime | 创建日期 |  |  |  |
| 14 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 13. 子产品基本信息表（`lh_dc_wealth_sub_product`）

- **业务主键**：`product_id，sub_id`
- **表说明**：该表为理财子产品维度的基本信息表，以不同份额和销售对象进行划分，得到更加细分领域的子产品基本信息。该表主要保存子产品维度的销售代码、子产品成立日期、子产品实际募集规模等基本信息。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL |  |  |
| 3 | `sub_name` | varchar(100) | 子产品名称 |  |  |  |
| 4 | `sub_sname` | varchar(255) | 子产品简称 |  |  |  |
| 5 | `product_id` | varchar(40) | 产品ID | MUL |  |  |
| 6 | `sale_code` | varchar(64) | 发行机构的销售代码 | MUL |  |  |
| 7 | `product_period` | varchar(100) | 产品期次 |  |  |  |
| 8 | `first_raising_start_date` | date | 首次募集开始日期 | MUL |  |  |
| 9 | `first_raising_end_date` | date | 首次募集结束日期 |  |  |  |
| 10 | `actual_raising_amount` | decimal(32,2) | 实际募集规模（元） |  |  |  |
| 11 | `actual_raised_share` | decimal(32,2) | 实际募集份额（份） |  |  |  |
| 12 | `actual_raising_statement` | tinyint(4) | 实际募集情况披露说明(1:未成立,2:有公告有数据,3:有公告无数据,4:未找到成立公告,5:募集失败) |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='actual_raising_statement'，获取字典值 |  |
| 13 | `raising_upper_ceiling` | decimal(18,2) | 募集上限(元) |  |  |  |
| 14 | `internal_rating` | tinyint(4) | 内部评级（1:一级（低风险）,2:二级（中低风险）,3:三级（中风险）,4:四级（中高风险）,5:五级（高风险）） |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='internal_rating'，获取字典值 |  |
| 15 | `product_revenue_type` | tinyint(4) | 产品收益类型（1:保本保收益,2:保本浮动收益,3:非保本浮动收益） |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_revenue_type'，获取字典值 |  |
| 16 | `product_start_date` | date | 产品成立日期 |  |  |  |
| 17 | `product_end_date` | date | 产品结束日期 | MUL |  |  |
| 18 | `actual_start_date` | date | 实际成立日期 | MUL |  |  |
| 19 | `actual_end_date` | date | 实际到期日期 | MUL |  |  |
| 20 | `is_fixed_term` | tinyint(4) | 是否有固定期限(1是0否) |  |  |  |
| 21 | `closure_period_start_date` | date | 封闭期开始日期 |  |  |  |
| 22 | `closing_period_end_date` | date | 封闭期结束日期 |  |  |  |
| 23 | `min_holding_period` | int(11) | 最短持有期限(天) |  |  |  |
| 24 | `delays_number` | int(11) | 延期次数 |  |  |  |
| 25 | `interest_payment_period` | int(11) | 付息周期 |  |  |  |
| 26 | `is_early_termination` | tinyint(4) | 是否提前终止(1是0否) |  |  |  |
| 27 | `early_termination_date` | date | 提前终止日期 |  |  |  |
| 28 | `is_free_redemption` | int(11) | 最短持有期后是否自由赎回(1是0否) |  |  |  |
| 29 | `product_status` | tinyint(4) | 产品状态 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_status'，获取字典值 |  |
| 30 | `invest_report` | tinyint(4) | 是否有投资管理的报告(1是0否) |  |  |  |
| 31 | `is_struct` | tinyint(4) | 是否结构产品(1是0否) |  |  |  |
| 32 | `realized_gain` | tinyint(4) | 实现收益 |  |  |  |
| 33 | `settlement_date` | date | 产品结算日期 |  |  |  |
| 34 | `cashing_disclosure` | tinyint(4) | 兑付情况披露(废弃) |  |  |  |
| 35 | `struct_type` | int(11) | 结构产品类型 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='struct_type'，获取字典值 |  |
| 36 | `bull_bear_raise` | tinyint(4) | 看涨看跌是否同时募集 |  |  |  |
| 37 | `org_id` | int(11) | 发行机构id | MUL | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 38 | `product_code` | varchar(64) | 产品登记编码 | MUL |  |  |
| 39 | `is_initial` | tinyint(4) | 是否初始份额(1是0否) |  |  |  |
| 40 | `main_flag` | tinyint(4) | 子产品主标识(1是0否) |  |  |  |
| 41 | `sub_product_name` | varchar(255) | 分份额产品名称 |  |  |  |
| 42 | `is_test_sub_product` | tinyint(4) | 是否测试(1是0否) |  |  |  |
| 43 | `is_direct_selling` | tinyint(4) | 是否直销(1是0否) |  |  |  |
| 44 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） | MUL |  |  |
| 45 | `create_time` | datetime | 创建日期 |  |  |  |
| 46 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 14. 子产品募集规模信息表（`lh_dc_wealth_sub_product_scale`）

- **业务主键**：`sub_id`
- **表说明**：该表为理财子产品维度的募集规模信息表，主要保存子产品维度的募集上限、下限，以及实际募集规模信息。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL |  |  |
| 3 | `share_raised_amount` | decimal(16,2) | 分份额实际募集规模 |  |  |  |
| 4 | `share_raised_count` | decimal(16,2) | 分份额实际募集份额 |  |  |  |
| 5 | `share_raised_limit` | decimal(16,2) | 分份额募集上限 |  |  |  |
| 6 | `share_raised_lower_limit` | decimal(16,2) | 分份额募集下限 |  |  |  |
| 7 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 8 | `create_time` | datetime | 创建日期 |  |  |  |
| 9 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 15. 子产品信息宽表（`lh_dc_wealth_sub_product_wide_table`）

- **业务主键**：`sub_id`
- **表说明**：该表为理财子产品维度的基本信息宽表，包含子产品维度的常规信息。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) |  |  |  |  |
| 2 | `product_id` | varchar(64) | 产品ID | MUL |  |  |
| 3 | `sub_id` | varchar(64) | 子产品id | PRI |  |  |
| 4 | `product_name` | varchar(255) | 理财产品名称 |  |  |  |
| 5 | `product_code` | varchar(255) | 理财产品登记编码 |  |  |  |
| 6 | `sub_product_name` | varchar(255) | 理财子产品名称 |  |  |  |
| 7 | `issuer_org_name` | varchar(255) | 发行机构 |  |  |  |
| 8 | `abbreviation` | varchar(255) | 产品简称 |  |  |  |
| 9 | `issuer_org_type` | varchar(64) | 发行机构性质 |  |  |  |
| 10 | `series` | varchar(255) | 产品系列 |  |  |  |
| 11 | `sale_code` | varchar(64) | 发行机构销售代码 |  |  |  |
| 12 | `product_status` | varchar(64) | 产品状态 |  |  |  |
| 13 | `oper_pattern` | varchar(64) | 运作模式 |  |  |  |
| 14 | `open_type` | varchar(64) | 开放类型 |  |  |  |
| 15 | `internal_rating` | varchar(64) | 风险等级 |  |  |  |
| 16 | `investment_type` | varchar(64) | 投资性质 |  |  |  |
| 17 | `revenue_type` | varchar(64) | 收益类型 |  |  |  |
| 18 | `lh_secondary_classification2` | varchar(64) | 投资性质二级 |  |  |  |
| 19 | `is_apply_new_shares` | varchar(64) | 是否新股申购 |  |  |  |
| 20 | `raising_type` | varchar(64) | 募集方式 |  |  |  |
| 21 | `investment_manager` | varchar(255) | 投资管理人 |  |  |  |
| 22 | `custodian_bank` | varchar(255) | 资金托管行 |  |  |  |
| 23 | `customer_type` | varchar(255) | 销售对象 |  |  |  |
| 24 | `sales_area` | varchar(255) | 销售地区 |  |  |  |
| 25 | `sales_channel` | varchar(255) | 销售渠道 |  |  |  |
| 26 | `is_direct_selling` | varchar(64) | 是否直销产品 |  |  |  |
| 27 | `raising_currency` | varchar(64) | 募集币种 |  |  |  |
| 28 | `reveune_currency` | varchar(64) | 收益兑付币种 |  |  |  |
| 29 | `is_struct` | varchar(64) | 是否结构性产品 |  |  |  |
| 30 | `is_test` | varchar(64) | 是否测试产品 |  |  |  |
| 31 | `first_raising_start_date` | date | 首次募集开始日期 |  |  |  |
| 32 | `first_raising_end_date` | date | 首次募集结束日期 |  |  |  |
| 33 | `product_start_date` | date | 产品成立日期 |  |  |  |
| 34 | `product_end_date` | date | 产品结束日期 |  |  |  |
| 35 | `actual_start_date` | date | 产品实际成立日期 |  |  |  |
| 36 | `actual_end_date` | date | 产品实际结束日期 |  |  |  |
| 37 | `min_holding_period` | int(11) | 投资周期（天） |  |  |  |
| 38 | `period_type` | varchar(64) | 投资周期（区间） |  |  |  |
| 39 | `principal_arrival_date` | varchar(64) | 投资本金到账日 |  |  |  |
| 40 | `revenue_arrival_date` | varchar(64) | 投资收益到账日 |  |  |  |
| 41 | `next_period_start` | date | 下一个投资周期开始日期 |  |  |  |
| 42 | `next_period_end` | date | 下一个投资周期结束日期 |  |  |  |
| 43 | `is_early_termination` | varchar(64) | 是否提前终止 |  |  |  |
| 44 | `is_delay` | varchar(64) | 产品是否延期 |  |  |  |
| 45 | `delays_number` | int(11) | 延期次数 |  |  |  |
| 46 | `init_subscription_start_amount` | varchar(64) | 认购起点（元） |  |  |  |
| 47 | `subscription_start_amount` | varchar(64) | 申购起点（元） |  |  |  |
| 48 | `init_subscription_inc_amount` | varchar(64) | 认购递增金额（元） |  |  |  |
| 49 | `subscription_inc_amount` | varchar(64) | 申购递增金额（元） |  |  |  |
| 50 | `subscription_frequency` | varchar(64) | 申购频率 |  |  |  |
| 51 | `redemption_frequency` | varchar(64) | 赎回频率 |  |  |  |
| 52 | `subscription_confirm_date` | varchar(64) | 申购确认日期 |  |  |  |
| 53 | `min_holding_share` | varchar(64) | 最低持有份额（份） |  |  |  |
| 54 | `redemption_confirm_date` | varchar(64) | 赎回确认日期 |  |  |  |
| 55 | `benchmark_conclusion` | mediumtext | 业绩比较基准说明 |  |  |  |
| 56 | `benchmark_form` | varchar(64) | 业绩比较基准形式 |  |  |  |
| 57 | `benchmark_result` | varchar(64) | 业绩比较基准（%） |  |  |  |
| 58 | `benchmark_min` | varchar(64) | 当前业绩比较基准下限（%） |  |  |  |
| 59 | `benchmark_max` | varchar(64) | 当前业绩比较基准上限（%） |  |  |  |
| 60 | `monetary_asset_min` | decimal(5,2) | 货币类资产投资比例下限（%） |  |  |  |
| 61 | `monetary_asset_max` | decimal(5,2) | 货币类资产投资比例上限（%） |  |  |  |
| 62 | `fixed_income_asset_min` | decimal(5,2) | 固定收益类资产投资比例下限（%） |  |  |  |
| 63 | `fixed_income_asset_max` | decimal(5,2) | 固定收益类资产投资比例上限（%） |  |  |  |
| 64 | `non_std_debt_asset_min` | decimal(5,2) | 非标准化债权类资产投资比例下限（%） |  |  |  |
| 65 | `non_std_debt_asset_max` | decimal(5,2) | 非标准化债权类资产投资比例上限（%） |  |  |  |
| 66 | `equity_asset_min` | decimal(5,2) | 权益类资产投资比例下限（%） |  |  |  |
| 67 | `equity_asset_max` | decimal(5,2) | 权益类资产投资比例上限（%） |  |  |  |
| 68 | `fin_dderivative_asset_min` | decimal(5,2) | 商品及金融衍生品类资产投资比例下限（%） |  |  |  |
| 69 | `fin_dderivative_asset_max` | decimal(5,2) | 商品及金融衍生品类资产投资比例上限（%） |  |  |  |
| 70 | `sale_org` | text | 代销机构 |  |  |  |
| 71 | `third_sale_org` | text | 第三方代销机构 |  |  |  |
| 72 | `sale_model` | varchar(64) | 代销模式 |  |  |  |
| 73 | `sales_fee_ins` | decimal(9,6) | 说明书销售费（%） |  |  |  |
| 74 | `custody_fee_ins` | decimal(9,6) | 说明书托管费（%） |  |  |  |
| 75 | `fixed_management_fee_ins` | decimal(9,6) | 说明书固定管理费（%） |  |  |  |
| 76 | `other_fee_ins` | decimal(9,6) | 说明书其他费用（%） |  |  |  |
| 77 | `init_subscription_fee_ins` | decimal(9,6) | 说明书认购费（%） |  |  |  |
| 78 | `subscription_fee_ins` | decimal(9,6) | 说明书申购费（%） |  |  |  |
| 79 | `redemption_fee_ins` | decimal(9,6) | 说明书赎回费（%） |  |  |  |
| 80 | `floating_fee_ins` | text | 说明书浮动管理费 |  |  |  |
| 81 | `fee_date` | date | 最新费用日期 |  |  |  |
| 82 | `sales_fee` | decimal(9,6) | 最新销售费(%) |  |  |  |
| 83 | `custody_fee` | decimal(9,6) | 最新托管费(%) |  |  |  |
| 84 | `fixed_management_fee` | decimal(9,6) | 最新固定管理费(%) |  |  |  |
| 85 | `other_fee` | decimal(9,6) | 最新其他费用(%) |  |  |  |
| 86 | `init_subscription_fee` | decimal(9,6) | 最新认购费(%) |  |  |  |
| 87 | `subscription_fee` | decimal(9,6) | 最新申购费(%) |  |  |  |
| 88 | `redemption_fee` | decimal(9,6) | 最新赎回费(%) |  |  |  |
| 89 | `floating_fee_date` | date | 最新浮动费用日期 |  |  |  |
| 90 | `floating_fee` | varchar(255) | 最新浮动管理费 |  |  |  |
| 91 | `raising_max` | decimal(20,2) | 计划募集规模 |  |  |  |
| 92 | `raising_max_exchange` | decimal(20,2) | 折合人民币计划募集规模(元) |  |  |  |
| 93 | `actual_raising_amount` | decimal(20,2) | 实际募集规模 |  |  |  |
| 94 | `actual_raising_amount_exchange` | decimal(20,2) | 折合人民币实际募集规模(元) |  |  |  |
| 95 | `actual_raising_share` | decimal(20,2) | 实际募集份额(份) |  |  |  |
| 96 | `raising_max_total` | decimal(20,2) | 计划募集总规模 |  |  |  |
| 97 | `raising_max_total_exchange` | decimal(20,2) | 折合人民币计划募集总规模(元) |  |  |  |
| 98 | `actual_raising_amount_total` | decimal(20,2) | 实际募集总规模 |  |  |  |
| 99 | `actual_raising_amount_exchange_total` | decimal(20,2) | 折合人民币实际募集总规模(元) |  |  |  |
| 100 | `actual_raising_share_total` | decimal(20,2) | 实际募集总份额(份) |  |  |  |
| 101 | `recent_asset_date` | date | 最新总规模日期 |  |  |  |
| 102 | `asset_amount` | decimal(20,2) | 最新存续总规模 |  |  |  |
| 103 | `asset_amount_exchange` | decimal(20,2) | 折合人民币最新存续总规模(元) |  |  |  |
| 104 | `recent_sub_asset_date` | date | 最新规模日期 |  |  |  |
| 105 | `sub_asset_amount` | decimal(20,2) | 最新存续分份额规模(元) |  |  |  |
| 106 | `sub_asset_amount_exchange` | decimal(20,2) | 折合人民币最新存续分份额规模(元) |  |  |  |
| 107 | `recent_net_worth_date` | date | 最新净值日期 |  |  |  |
| 108 | `net_update_frequency` | varchar(64) | 净值更新频率 |  |  |  |
| 109 | `recent_net_worth` | decimal(18,8) | 最新单位净值 |  |  |  |
| 110 | `recent_accumulated_net` | decimal(18,8) | 最新累计净值 |  |  |  |
| 111 | `payment_date` | date | 兑付时间 |  |  |  |
| 112 | `payment_disclosure` | varchar(64) | 兑付情况披露说明 |  |  |  |
| 113 | `payment_yield` | decimal(18,8) | 兑付收益率（%） |  |  |  |
| 114 | `diff_yield_and_benchmark` | decimal(18,8) | 兑付收益率与业绩比较基准差值 |  |  |  |
| 115 | `is_higher_than_benchmark` | varchar(64) | 兑付是否达到业绩比较基准 |  |  |  |
| 116 | `product_revenue_type` | varchar(60) | 产品收益类型 |  | 重复字典 |  |
| 117 | `add_subscription_start_amount` | varchar(64) |  |  |  |  |
| 118 | `valid` | tinyint(4) | 状态标识位，1有效，0无效 |  |  |  |
| 119 | `create_time` | datetime | 创建时间 |  |  |  |
| 120 | `update_time` | datetime | 更新时间 |  |  |  |

#### 16. 子产品销售代码变更记录表（`lh_dc_wealth_inner_code_change_history`）

- **业务主键**：`sub_id,change_date`
- **表说明**：该表包含理财子产品维度销售代码的历史变更记录。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `change_date` | date | 变更日期 |  |  |  |
| 4 | `sale_code_new` | varchar(64) | 内部销售代码（新 ） |  |  |  |
| 5 | `sale_code_old` | varchar(64) | 内部销售代码（旧） |  |  |  |
| 6 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 7 | `create_time` | datetime | 创建日期 |  |  |  |
| 8 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 17. 理财产品所属系列信息表（`lh_dc_wealth_product_series`）

- **业务主键**：`product_id`
- **表说明**：该表包含理财产品所属的产品系列信息，其中理财公司产品根据其产品体系划分了产品一级系列和产品二级系列，银行理财产品产品体系相对简单，仅划分产品一级系列。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(64) | 产品id | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `series_id` | varchar(40) | 产品一级系列 |  | 关联lh_dc_wealth_series表的series_id，获取产品一级系列标签 |  |
| 4 | `sub_series_id` | varchar(40) | 产品二级系列 |  | 关联lh_dc_wealth_sub_series表的sub_series_id，获取产品二级系列标签 |  |
| 5 | `valid` | tinyint(4) | 是否有效(1:有效,0:无效) |  |  |  |
| 6 | `create_time` | datetime | 创建日期 |  |  |  |
| 7 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 18. 理财公司产品系列信息表（`lh_dc_wealth_series`）

- **业务主键**：`series_id,series_date`
- **表说明**：该表包含发行机构的产品系列（产品体系）信息，以及各产品系列建立时间。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `series_id` | varchar(40) | 系列ID | MUL |  |  |
| 3 | `org_id` | int(11) | 机构ID |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 4 | `series_date` | varchar(12) | 产品系列创建时间 |  |  |  |
| 5 | `series_name` | varchar(100) | 系列名称 |  |  |  |
| 6 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 7 | `create_time` | datetime | 创建日期 |  |  |  |
| 8 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 19. 理财公司产品子系列（二级系列）信息表（`lh_dc_wealth_sub_series`）

- **业务主键**：`series_id,sub_series_id,series_date`
- **表说明**：该表包含发行机构的产品子系列（二级系列）信息，以及产品子系列（二级系列）建立时间。目前仅理财公司划分了产品子系列（二级系列），银行（作为发行机构）无产品子系列。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `org_id` | int(11) | 机构ID | MUL | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `series_date` | date | 产品系列创建时间 |  |  |  |
| 4 | `series_end_date` | date | 产品系列结束时间 |  |  |  |
| 5 | `series_id` | varchar(40) | 一级系列ID |  |  |  |
| 6 | `series_name` | varchar(100) | 一级系列名称 |  |  |  |
| 7 | `sub_series_id` | varchar(40) | 子系列ID |  |  |  |
| 8 | `sub_series_name` | varchar(100) | 子系列名称 |  |  |  |
| 9 | `product_series_description` | text | 备注 |  |  |  |
| 10 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 11 | `create_time` | datetime | 创建日期 |  |  |  |
| 12 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 20. 理财产品与系列信息表（`lh_dc_wealth_product_series_relation`）

- **业务主键**：`product_id`
- **表说明**：该表包含理财产品的母产品id与发行机构的系列id的关联关系表。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `series_id` | varchar(40) | 系列ID |  | 关联lh_dc_wealth_series表的series_id，获取产品一级系列标签 |  |
| 4 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 5 | `create_time` | datetime | 创建日期 |  |  |  |
| 6 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 21. 产品代销机构信息表（`lh_dc_wealth_affiliate_agencies`）

- **业务主键**：`sub_id,org_id,sale_code,consignment_start_date,consignment_end_date`
- **表说明**：该表包含理财产品各子产品的代销机构数据，以及各代销机构的代销开始日期与代销结束日期。除特别公告披露终止代销外，其余理财产品不披露代销结束日期。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `sale_code` | varchar(64) | 代销机构销售码 |  |  |  |
| 4 | `org_id` | int(11) | 代销机构id | MUL | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 5 | `consignment_start_date` | datetime | 代销开始日期 | MUL |  |  |
| 6 | `consignment_end_date` | datetime | 代销结束日期 | MUL |  |  |
| 7 | `remark` | varchar(255) | 备注 |  |  |  |
| 8 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） | MUL |  |  |
| 9 | `create_time` | datetime | 创建日期 |  |  |  |
| 10 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 22. 代销机构风险等级调整表（`lh_dc_wealth_product_risk_adjust`）

- **业务主键**：`product_code,risk_level_org,risk_start_date`
- **表说明**：该表包含理财产品各子产品的代销机构数据，以及各代销机构的代销开始日期与代销结束日期。除特别公告披露终止代销外，其余理财产品不披露代销结束日期。
- **同名副本**：apidata2.lh_dc_wealth_product_risk_adjust

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增id | PRI |  |  |
| 2 | `product_code` | varchar(40) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `product_name` | varchar(100) | 产品名称 |  |  |  |
| 4 | `org_name` | varchar(100) | 机构名称 |  |  |  |
| 5 | `issuer_org_risk` | varchar(40) | 发行机构内部评级 |  |  |  |
| 6 | `risk_start_date` | date | 风险等级生效日期 |  |  |  |
| 7 | `risk_level_org` | varchar(100) | 风险等级来源机构名称 |  |  |  |
| 8 | `scale_org_risk` | varchar(40) | 销售机构风险等级 |  |  |  |
| 9 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 10 | `create_time` | datetime | 创建日期 |  |  |  |
| 11 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 23. 理财网产品代销机构信息表（`lh_dc_wealth_chinawealth_affiliate_agencies`）

- **业务主键**：`product_code,sales_agency`
- **表说明**：该表包含中国理财网披露的理财产品（母产品）的代销机构数据，为母产品维度的所有代销机构。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `md5` | varchar(32) | 唯一标识 | UNI |  |  |
| 2 | `product_code` | varchar(20) | 产品登记编码 |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `sales_agency` | text | 代销机构列表 |  |  |  |
| 4 | `valid` | tinyint(4) | 是否有效(1有效,0无效) |  |  |  |
| 5 | `create_time` | datetime | 创建日期 |  |  |  |
| 6 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 7 | `id` | bigint(20) | 自增id | PRI |  |  |

#### 24. 发行机构签约代销机构表（`lh_dc_wealth_contract_agency`）

- **业务主键**：`bank_id,sales_agency_id,contract_start_date,contract_end_date`
- **表说明**：该表包含发行机构签约合作的代销机构列表，以及各签约代销合作机构的签约日期与解约日期。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `bank_id` | bigint(20) | 银行id | MUL | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `sales_agency_id` | bigint(20) | 签约代销机构 |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 4 | `contract_start_date` | date | 签约日期 |  |  |  |
| 5 | `contract_end_date` | date | 代销解约日期 |  |  |  |
| 6 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 7 | `create_time` | datetime | 创建日期 |  |  |  |
| 8 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 25. 产品开放日期信息表（`lh_dc_wealth_product_open_date`）

- **业务主键**：`sub_id,revenue_start_date,revenue_end_date`
- **表说明**：该表包含理财产品子产品维度的投资周期相关日期数据，覆盖了子产品的每个投资周期的申购、赎回日期，以及投资周期收益开始日期和收益结束日期（以净值日期为准）。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `subscription_start_date` | date | 申购开始日期 | MUL |  |  |
| 4 | `subscription_end_date` | date | 申购结束日期 | MUL |  |  |
| 5 | `revenue_start_date` | date | 净值确认日期/收益起记日期 |  |  |  |
| 6 | `revenue_end_date` | date | 净值确认日期/收益截止日期 |  |  |  |
| 7 | `redemption_start_date` | date | 赎回开始日期 |  |  |  |
| 8 | `redemption_end_date` | date | 赎回结束日期 |  |  |  |
| 9 | `curr_calculation_date` | date | 本期结算日期 |  |  |  |
| 10 | `actual_period` | int(11) | 实际投资天数 |  |  |  |
| 11 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 12 | `create_time` | datetime | 创建日期 |  |  |  |
| 13 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 26. 产品购买规则表（`lh_dc_wealth_purchase`）

- **业务主键**：`sub_id`
- **表说明**：该表包含理财产品子产品维度的购买规则信息，主要包括子产品维度的销售对象、购买起点、申购频率等，与购买理财产品相关的规则。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `customer_type` | tinyint(4) | 客户限制(1:个人客户,2:机构客户（不含同业）,3:同业客户,4:高净值客户,5:私人银行客户,6:合格投资者) |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='customer_type'，获取字典值 |  |
| 4 | `customer_remark` | varchar(255) | 客户限制备注 |  |  |  |
| 5 | `sales_area` | mediumtext | 销售区域 |  | 关联lh_wealth_area的area_code，获取区域名称 |  |
| 6 | `sales_province` | mediumtext | 销售省份 |  | 关联lh_wealth_area的area_code，获取区域名称 |  |
| 7 | `sales_channel` | varchar(10) | 销售渠道 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='sales_channel'，获取字典值 |  |
| 8 | `init_subscription_start_amount` | decimal(13,2) | 认购起点 |  |  |  |
| 9 | `subscription_start_amount` | decimal(13,2) | 申购起点 |  |  |  |
| 10 | `add_subscription_start_amount` | decimal(13,2) | 追加购买起点 |  |  |  |
| 11 | `init_subscription_inc_amount` | decimal(13,2) | 认购递增金额 |  |  |  |
| 12 | `single_customer_trading_limit` | decimal(18,2) | 单客户购买上限 |  |  |  |
| 13 | `subscription_inc_amount` | decimal(13,2) | 申购递增金额 |  |  |  |
| 14 | `add_subscription_inc_amount` | decimal(13,2) | 追加递增金额 |  |  |  |
| 15 | `raising_max` | decimal(18,2) | 募集上限 |  |  |  |
| 16 | `raising_min` | decimal(18,2) | 募集下限 |  |  |  |
| 17 | `is_duration_open_subscription` | tinyint(4) | 存续期是否开放申购(1是0否) |  |  |  |
| 18 | `is_reservation_subscription` | tinyint(4) | 是否预约申购(1是0否) |  |  |  |
| 19 | `subscription_frequency` | int(11) | 申购频率(数值) |  |  |  |
| 20 | `subscription_frequency_unit` | tinyint(4) | 申购频率(1:天,2:个工作日,3:周,4:个月,5:年) |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='subscription_frequency_unit'，获取字典值 |  |
| 21 | `subscription_term` | int(11) | 每次申购期限 |  |  |  |
| 22 | `subscription_period_unit` | tinyint(4) | 每次申购期限单位(1:天,2:工作日) |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='subscription_period_unit'，获取字典值 |  |
| 23 | `is_open_subscriptio_holidays` | tinyint(4) | 节假日是否开放申购(1是0否) |  |  |  |
| 24 | `subscription_frequency_times` | int(11) | 申购频率(次数) |  |  |  |
| 25 | `bull_bear_raise` | tinyint(4) | 看涨看跌是否同时募集 |  |  |  |
| 26 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 27 | `create_time` | datetime | 创建日期 |  |  |  |
| 28 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 27. 产品赎回规则表（`lh_dc_wealth_redemption`）

- **业务主键**：`sub_id`
- **表说明**：该表包含理财产品子产品维度的赎回规则信息，主要包括各子产品的是否可质押、转让、紧急赎回、以及赎回频率、巨额赎回情况等，与产品赎回相关的规则。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `is_emergency_redemption` | tinyint(4) | 持有期内能否紧急赎回(1是0否) |  |  |  |
| 4 | `emergency_redemption_charge` | decimal(5,2) | 紧急赎回手续费 |  | 数据带%，例如，10代表10% |  |
| 5 | `is_pledged` | tinyint(4) | 是否可质押(1是0否) |  |  |  |
| 6 | `max_redemption_share` | decimal(13,2) | 单一客户赎回上限 |  |  |  |
| 7 | `min_redemption_share` | decimal(13,2) | 最低赎回份额 |  |  |  |
| 8 | `redemption_incremental_shares` | decimal(13,2) | 赎回递增份额 |  |  |  |
| 9 | `min_holding_share` | decimal(13,2) | 最低持有份额 |  |  |  |
| 10 | `is_order_redemption` | tinyint(4) | 能否预约赎回(1是0否) |  |  |  |
| 11 | `is_maturity_auto_redemption` | tinyint(4) | 能否到期自动赎回(1是0否) |  |  |  |
| 12 | `huge_redemptions_standard` | varchar(512) | 巨额赎回标准 |  |  |  |
| 13 | `historical_huge_redemptions` | int(11) | 历史巨额赎回发生次数 |  |  |  |
| 14 | `is_open_redemption_duration` | tinyint(4) | 存续期是否开放赎回(1是0否) |  |  |  |
| 15 | `redemption_frequency_value` | int(11) | 赎回频率/数值 |  |  |  |
| 16 | `redemption_frequency_unit` | int(11) | 赎回频率/单位 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='subscription_frequency_unit'，获取字典值 |  |
| 17 | `redemption_frequency_times` | int(11) | 赎回频率/次数 |  |  |  |
| 18 | `redemption_period` | int(11) | 每次赎回期限 |  |  |  |
| 19 | `redemption_period_units` | int(11) | 每次赎回期限单位 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='subscription_period_unit'，获取字典值 |  |
| 20 | `is_principal_redeemed_one_time` | tinyint(4) | 本金是否一次性赎回(1是0否) |  |  |  |
| 21 | `principal_amortization` | decimal(13,2) | 本金分期偿还 |  |  |  |
| 22 | `passive_redemption_within_during` | tinyint(4) | 结构理财-持有期内是否可能发生被动赎回 |  |  |  |
| 23 | `is_transferable` | tinyint(4) | 是否可转让(1是0否) |  |  |  |
| 24 | `is_transferable_remark` | varchar(100) | 是否可转让备注 |  |  |  |
| 25 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 26 | `create_time` | datetime | 创建日期 |  |  |  |
| 27 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 28. 产品分批赎回规则表（`lh_dc_wealth_redemption_date`）

- **业务主键**：`sub_id,redemption_date`
- **表说明**：该表包含理财产品子产品维度的分批赎回规则信息，主要包括封闭式产品的分批赎回日期、额度、比例等规定。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `serial_number` | int(11) | 序号 |  |  |  |
| 4 | `redemption_date` | date | 赎回日期 |  |  |  |
| 5 | `principal_redemption_amount` | decimal(16,4) | 本金赎回额度 |  |  |  |
| 6 | `principal_redemption_ratio` | decimal(7,4) | 本金赎回比例 |  | 数据带%，例如，10代表10% |  |
| 7 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 8 | `create_time` | datetime | 创建日期 |  |  |  |
| 9 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 29. 产品固定费率表（`lh_dc_wealth_commision_charge`）

- **业务主键**：`sub_id,source_type,fee_date`
- **表说明**：该表包含理财产品子产品维度的全部历史固定费率数据，包括产品说明书的固定费率数据（source_type=1）和历史固定费率优惠、调整数据（source_type=2）。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `fee_date` | date | 费率日期 |  |  |  |
| 4 | `sales_fee` | decimal(9,6) | 销售费 |  | 数据带%，例如，10代表10% |  |
| 5 | `custody_fee` | decimal(9,6) | 托管费 |  | 数据带%，例如，10代表11% |  |
| 6 | `fixed_management_fee` | decimal(9,6) | 固定管理费 |  | 数据带%，例如，10代表12% |  |
| 7 | `init_subscription_fee` | decimal(9,6) | 认购费 |  | 数据带%，例如，10代表13% |  |
| 8 | `subscription_fee` | decimal(9,6) | 申购费 |  | 数据带%，例如，10代表14% |  |
| 9 | `redemption_fee` | decimal(9,6) | 赎回费 |  | 数据带%，例如，10代表15% |  |
| 10 | `other_fee` | decimal(9,6) | 其他费用 |  | 数据带%，例如，10代表16% |  |
| 11 | `other_fee_statement` | tinytext | 其他费率描述 |  |  |  |
| 12 | `total_fixed_fee` | decimal(9,6) | 费用总计 |  | 数据带%，例如，10代表16% |  |
| 13 | `source_type` | tinyint(4) | 来源类型(1产品说明书，2费率调整) |  |  |  |
| 14 | `deri_trade_fee_min` | decimal(7,4) | 衍生品交易相关费用/小（结构性理财特有字段） |  | 数据带%，例如，10代表16% |  |
| 15 | `deri_trade_fee_max` | decimal(7,4) | 衍生品交易相关费用/大（结构性理财特有字段） |  | 数据带%，例如，10代表16% |  |
| 16 | `is_progressive` | tinyint(4) | 是否有累进费率(1是0否) |  |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |
| 19 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 30. 产品累进费率表（`lh_dc_wealth_progressive_commission_charge`）

- **业务主键**：`sub_id,fee_type,order_number`
- **表说明**：该表包含理财产品子产品维度的累进固定费率数据，可通过sub_id和费率日期与产品固定费率表并表查询。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | sub_id |  | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `fee_type` | int(11) | 费用类型（1.销售费，2.固定管理费，3.托管费，4.认购费，5.申购费，6.赎回费，7.其他费率） |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='fee_type'，获取字典值 |  |
| 4 | `order_number` | int(11) | 序号 |  |  |  |
| 5 | `fee_date` | date | 费率日期 |  |  |  |
| 6 | `buy_amount_lower` | decimal(15,2) | 购买金额下限 |  | 单位：元 |  |
| 7 | `buy_amount_upper` | decimal(15,2) | 购买金额上限 |  | 单位：元 |  |
| 8 | `holding_period_lower` | int(11) | 持有期限下限 |  | 单位：天 |  |
| 9 | `holding_period_upper` | int(11) | 持有期限上限 |  | 单位：天 |  |
| 10 | `fee_rate` | decimal(5,2) | 费率(%) |  | 数据带%，例如，10代表16% |  |
| 11 | `max_fee_limit` | decimal(15,2) | 最高费用 |  | 单位：元 |  |
| 12 | `source_type` | int(11) | 来源类型(1产品说明书，2费率调整) |  |  |  |
| 13 | `valid` | int(11) | 是否有效（1:有效，0：失效） |  |  |  |
| 14 | `create_time` | datetime | 创建日期 |  |  |  |
| 15 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 31. 产品浮动管理费率表（`lh_dc_wealth_floating_commision_charge`）

- **业务主键**：`sub_id,serial_number,floating_charge_date,floating_commision_source`
- **表说明**：该表包含理财产品子产品维度的浮动管理费率历史数据，即理财产品的超额业绩报酬，包括产品说明书中的浮动管理费（floating_commision_source=1）和费率变更的浮动管理费(floating_commision_source=2)。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `serial_number` | int(11) | 序号 |  |  |  |
| 4 | `floating_charge_date` | date | 浮动费用日期 |  |  |  |
| 5 | `billing_basis` | tinyint(4) | 计费基础(1:超过单一业绩比较基准，2:范围业绩比较基准下限~上限之间，3:超过范围业绩比较基准上限，4:其他) |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='billing_basis'，获取字典值 |  |
| 6 | `billing_basis_remarks` | varchar(200) | 计费基础备注 |  |  |  |
| 7 | `calculation_method` | tinyint(4) | 计算方式(1:全部资产收取，2:超额收益收取) |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='calculation_method'，获取字典值 |  |
| 8 | `proportion` | decimal(5,2) | 比例（%） |  | 数据带%，例如，10代表10% |  |
| 9 | `rate_max` | decimal(7,4) | 费率上限（%） |  | 数据带%，例如，10代表10% |  |
| 10 | `after_collection_yield_min` | tinyint(4) | 收取后收益率下限(1:单一业绩比较基准，2:范围业绩比较基准下限，3:范围业绩比较基准上限，4:其他) |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='after_collection_yield_baseline'，获取字典值 |  |
| 11 | `after_collection_yield_remarks` | varchar(200) | 收取后收益率备注 |  |  |  |
| 12 | `floating_commision_source` | tinyint(4) | 浮动费率来源(1：产品说明书 2：费率变更) |  |  |  |
| 13 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 14 | `create_time` | datetime | 创建日期 |  |  |  |
| 15 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 32. 产品当前业绩比较基准表（`lh_dc_wealth_performance_benchmark`）

- **业务主键**：`sub_id`
- **表说明**：该表包含理财产品子产品维度的当前生效的业绩比较基准数据，每个子产品一条数据，日期主要用于标识该业绩比较基准从什么时间开始生效。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `benchmark_date` | date | 日期 |  |  |  |
| 4 | `benchmark_form` | tinyint(4) | 业绩比较基准形式(1:单一股票指数型,2:单一债券指数型,3:单一利率型,4:范围型,5:单一数值型,6:未披露,7:范围利率型,8:范围债券指数型,9:范围股票指数型,10:不设置, 11:条件型) |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='benchmark_form'，获取字典值 |  |
| 5 | `benchmark_adj_num` | int(11) | 业绩比较基准调整次数 |  |  |  |
| 6 | `benchmark_min` | decimal(7,4) | 业绩比较基准(低) |  | 数据带%，例如，10代表10% |  |
| 7 | `benchmark_max` | decimal(7,4) | 业绩比较基准(高) |  | 数据带%，例如，10代表10% |  |
| 8 | `conclusion` | mediumtext | 业绩比较基准结论 |  |  |  |
| 9 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 10 | `create_time` | datetime | 创建日期 |  |  |  |
| 11 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 8 | `yield` | decimal(10,4) | 测算收益率(已废弃) |  |  | 实库新增 |

#### 33. 数值型业绩比较基准历史数据表（`lh_dc_wealth_benchmark_numeric`）

- **业务主键**：`sub_id,execution_date,purchase_amount_min,purchase_amount_max,holding_period_min,holding_period_max,open_ended_type`
- **表说明**：该表包含理财产品子产品维度的数值型业绩比较基准历史数据。同一个子产品同一个日期，可能因为购买金额、持有期限等因素不同，而存在多条不同的业绩比较基准数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `execution_date` | date | 执行日期 |  |  |  |
| 4 | `purchase_amount_min` | decimal(14,2) | 购买金额（元）/下限 |  |  |  |
| 5 | `purchase_amount_max` | decimal(14,0) | 购买金额（元）/上限 |  |  |  |
| 6 | `holding_period_min` | int(11) | 持有期限（天）/下限 |  |  |  |
| 7 | `holding_period_max` | int(11) | 持有期限（天）/上限 |  |  |  |
| 8 | `open_ended_type` | tinyint(4) | 开放期/封闭期(1开放期2封闭期) |  |  |  |
| 9 | `benchmark_min` | decimal(7,4) | 业绩比较基准/低 |  | 数据带%，例如，10代表10% |  |
| 10 | `benchmark_max` | decimal(7,4) | 业绩比较基准/高 |  | 数据带%，例如，10代表10% |  |
| 11 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 12 | `create_time` | datetime | 创建日期 |  |  |  |
| 13 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 34. 指数型业绩比较基准历史数据表（`lh_dc_wealth_benchmark_index`）

- **业务主键**：`sub_id,execution_date,is_range,serial_number`
- **表说明**：该表包含理财产品子产品维度的指数型业绩比较基准历史数据，主要包括组成业绩比较基准的参考指数及其权重。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `execution_date` | date | 执行日期 |  |  |  |
| 4 | `serial_number` | int(11) | 序号 |  |  |  |
| 5 | `index_id` | bigint(20) | 业绩比较基准参考(指数信息ID) |  | 关联lh_dc_wealth_index_info(关联字段为该表的id)获取指数基本信息，关联lh_dc_wealth_index_data(关联字段为该表的index_id)获取指数的历史数据 |  |
| 6 | `weight_value` | decimal(5,2) | 权重（%） |  | 数据带%，例如，10代表10% |  |
| 7 | `float_value` | decimal(5,2) | 浮动（%） |  | 数据带%，例如，10代表10% |  |
| 8 | `is_range` | tinyint(4) | 1:下限，2上限 |  |  |  |
| 9 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 10 | `create_time` | datetime | 创建日期 |  |  |  |
| 11 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 35. 指数型业绩比较基准浮动部分表（`lh_dc_wealth_benchmark_floating`）

- **业务主键**：`sub_id`
- **表说明**：该表包含理财产品子产品维度的指数型业绩比较基准的浮动部分（即数值部分），如“沪深300指数+2.0%”中的2.0%部分

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID |  | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `benchmark_floating_lower_limit` | decimal(7,4) | 浮动下限（%） |  | 数据带%，例如，10代表10% |  |
| 4 | `benchmark_floating_upper_limit` | decimal(7,4) | 浮动上限（%） |  | 数据带%，例如，10代表10% |  |
| 5 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 6 | `create_time` | datetime | 创建日期 |  |  |  |
| 7 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 3 | `execution_date` | date | 业绩比较基准生效日期 | MUL |  | 实库新增 |

#### 36. 条件型业绩比较基准历史数据表（`lh_dc_wealth_struct_benchmark`）

- **业务主键**：`sub_id,execution_date`
- **表说明**：该表包含结构性理财产品子产品维度的条件型业绩比较基准历史数据，主要包括不同情景的业绩比较基准。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(64) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `execution_date` | datetime | 业绩比较基准日期 |  |  |  |
| 4 | `benchmark_min` | decimal(7,4) | 业绩比较基准下限（%） |  | 数据带%，例如，10代表10% |  |
| 5 | `benchmark_max` | decimal(7,4) | 业绩比较基准上限（%） |  | 数据带%，例如，10代表10% |  |
| 6 | `first_scenario` | varchar(255) | 情景一描述 |  |  |  |
| 7 | `first_scenario_benchmark` | decimal(7,4) | 情景一的业绩比较基准 |  | 数据带%，例如，10代表10% |  |
| 8 | `second_scenario` | varchar(255) | 情景二描述 |  |  |  |
| 9 | `second_scenario_benchmark` | decimal(7,4) | 情景二的业绩比较基准 |  | 数据带%，例如，10代表10% |  |
| 10 | `thrid_scenario` | varchar(255) | 情景三描述 |  |  |  |
| 11 | `thrid_scenario_benchmark_min` | decimal(7,4) | 情景三的业绩比较基准下限 |  | 数据带%，例如，10代表10% |  |
| 12 | `thrid_scenario_benchmark_max` | decimal(7,4) | 情景三的业绩比较基准上限 |  | 数据带%，例如，10代表10% |  |
| 13 | `forth_scenario` | varchar(255) | 情景四描述 |  |  |  |
| 14 | `forth_scenario_benchmark` | decimal(7,4) | 情景四的业绩比较基准 |  | 数据带%，例如，10代表10% |  |
| 15 | `fifth_scenario` | varchar(255) | 情景五描述 |  |  |  |
| 16 | `fifth_scenario_benchmark` | decimal(7,4) | 情景五的业绩比较基准 |  | 数据带%，例如，10代表10% |  |
| 17 | `sixth_scenario` | varchar(255) | 情景六描述 |  |  |  |
| 18 | `sixth_scenario_benchmark` | decimal(7,4) | 情景六的业绩比较基准 |  | 数据带%，例如，10代表10% |  |
| 19 | `seventh_scenario` | varchar(255) | 情景七描述 |  |  |  |
| 20 | `seventh_scenario_benchmark` | decimal(7,4) | 情景七的业绩比较基准 |  | 数据带%，例如，10代表10% |  |
| 21 | `eighth_scenario` | varchar(255) | 情景八描述 |  |  |  |
| 22 | `eighth_scenario_benchmark` | decimal(7,4) | 情景八的业绩比较基准 |  | 数据带%，例如，10代表10% |  |
| 23 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 24 | `create_time` | datetime | 创建时间 |  |  |  |
| 25 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 37. 业绩比较基准参考指数基本信息表（`lh_dc_wealth_index_info`）

- **业务主键**：`id`
- **表说明**：该表包含业绩比较基准参考指数的基本信息，主要包括指数名称、指数编码、指数分类（股票指数、债券指数、利率）、指数类型（1:数值型，2:收益率型，3:数值+收益率型）等。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI | 关联lh_dc_wealth_index_data表的index_id，获取指数历史数据 |  |
| 2 | `index_name` | varchar(255) | 指数名称 |  |  |  |
| 3 | `index_code` | varchar(255) | 指数编码 |  |  |  |
| 4 | `wind_code` | varchar(255) | wind指数编码 |  |  |  |
| 5 | `index_classification` | tinyint(4) | 指数分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='index_classification'，获取字典值 |  |
| 6 | `index_type` | tinyint(4) | 指数类型 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='index_type'，获取字典值 |  |
| 7 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 8 | `create_time` | datetime | 创建日期 |  |  |  |
| 9 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 38. 业绩比较基准参考指数历史数据表（`lh_dc_wealth_index_data`）

- **业务主键**：`index_id,index_date`
- **表说明**：该表包含业绩比较基准参考指数的历史数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `index_id` | bigint(20) | 指数ID | MUL | 关联lh_dc_wealth_index_info的id，获取指数的基本信息 |  |
| 3 | `index_date` | date | 指数日期 |  |  |  |
| 4 | `value_closing_price` | decimal(10,4) | 指数数值（收盘价） |  |  |  |
| 5 | `value_yield` | decimal(10,4) | 指数收益率（利率） |  | 数据带%，例如，10代表10% |  |
| 6 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 7 | `create_time` | datetime | 创建日期 |  |  |  |
| 8 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 39. 业绩比较基准汇总表（`lh_dc_wealth_benchmark_summary`）

- **业务主键**：`sub_id,benchmark_start_date,benchmark_end_date`
- **表说明**：该表包含理财产品子产品维度的全部业绩比较基准历史数据，主要包含业绩比较基准生效日期和结束日期、类型、下限、中枢、上限、公式等。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID |  | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `benchmark_start_date` | date | 业绩比较基准生效日期 |  |  |  |
| 4 | `benchmark_end_date` | date | 业绩比较基准结束日期 |  |  |  |
| 5 | `benchmark_form` | tinyint(4) | 业绩比较基准形式 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='benchmark_form'，获取字典值 |  |
| 6 | `official_benchmark_form` | tinyint(4) | 官方业绩比较基准类型 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='official_benchmark_form'，获取字典值 |  |
| 7 | `benchmark_min` | decimal(7,4) | 业绩比较基准下限 |  | 数据带%，例如，10代表10% |  |
| 8 | `benchmark_middle` | decimal(7,4) | 业绩比较基准中枢 |  | 数据带%，例如，10代表10% |  |
| 9 | `benchmark_max` | decimal(7,4) | 业绩比较基准上限 |  | 数据带%，例如，10代表10% |  |
| 10 | `conclusion` | mediumtext | 业绩比较基准公式 |  |  |  |
| 11 | `benchmark_id` | varchar(64) | 业绩比较基准详情id |  |  |  |
| 12 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 13 | `create_time` | datetime | 创建时间 |  |  |  |
| 14 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 40. 产品当前投资范围表（`lh_dc_wealth_product_investment_scope`）

- **业务主键**：`product_id`
- **表说明**：该表包含理财产品母产品维度当前生效的投资范围数据，该数据主要来源于产品说明书及相关调整公告。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `execute_date` | date | 日期 |  | 指当前投资范围从什么时间开始生效 |  |
| 4 | `investment_type` | tinyint(4) | 投资性质 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='investment_type'，获取字典值 |  |
| 5 | `monetary_asset_min` | decimal(5,2) | 货币类资产/下限 |  | 数据带%，例如，10代表10% |  |
| 6 | `monetary_asset_max` | decimal(5,2) | 货币类资 产/上限 |  | 数据带%，例如，10代表10% |  |
| 7 | `monetary_asset_remark` | mediumtext | 货币类资产/资产 |  |  |  |
| 8 | `fixed_income_asset_min` | decimal(5,2) | 固定收益类资产/下限 |  | 数据带%，例如，10代表10% |  |
| 9 | `fixed_income_asset_max` | decimal(5,2) | 固定收益类资产/上限 |  | 数据带%，例如，10代表10% |  |
| 10 | `fixed_income_asset_remark` | mediumtext | 固定收益类资产/资产 |  |  |  |
| 11 | `std_debt_asset_min` | decimal(5,2) | 标准化债权类资产/下限 |  | 数据带%，例如，10代表10% |  |
| 12 | `std_debt_asset_max` | decimal(5,2) | 标准化债权类资产/上限 |  | 数据带%，例如，10代表10% |  |
| 13 | `std_debt_asset_remark` | mediumtext | 标准化债权类资产/资产 |  |  |  |
| 14 | `non_std_debt_asset_min` | decimal(5,2) | 非标准化债权类资产/下限 |  | 数据带%，例如，10代表10% |  |
| 15 | `non_std_debt_asset_max` | decimal(5,2) | 非标准化债权类资产/上限 |  | 数据带%，例如，10代表10% |  |
| 16 | `non_std_debt_asset_remark` | mediumtext | 非标准化债权类资产/资产 |  |  |  |
| 17 | `equity_asset_min` | decimal(5,2) | 权益类资产/下限 |  | 数据带%，例如，10代表10% |  |
| 18 | `equity_asset_max` | decimal(5,2) | 权益类资产/上限 |  | 数据带%，例如，10代表10% |  |
| 19 | `equity_asset_remark` | mediumtext | 权益类资产/资产 |  |  |  |
| 20 | `fin_dderivative_asset_min` | decimal(5,2) | 商品及金融衍生品类资产/下限 |  | 数据带%，例如，10代表10% |  |
| 21 | `fin_dderivative_asset_max` | decimal(5,2) | 商品及金融 衍生品类资产/上限 |  | 数据带%，例如，10代表10% |  |
| 22 | `fin_dderivative_asset_remark` | mediumtext | 商品 及金融衍生品类资产/资产 |  |  |  |
| 23 | `other_asset_min` | decimal(5,2) | 其他资产或资产组合/下限 |  | 数据带%，例如，10代表10% |  |
| 24 | `other_asset_max` | decimal(5,2) | 其他资产或资产组合/上限 |  | 数据带%，例如，10代表10% |  |
| 25 | `other_asset_remark` | mediumtext | 其他资产或资产组合/资产 |  |  |  |
| 26 | `is_non_std_debt` | int(11) | 是否投资非标准化债权类资产 |  |  |  |
| 27 | `is_preference` | int(11) | 是否投资（优先股、明股实债股权等）权益类资产 |  |  |  |
| 28 | `is_other_equity` | int(11) | 是否投资于（除优先股外）权益类资产 |  |  |  |
| 29 | `is_hedging_instrument` | int(11) | 是否投资于（国债期货、利率互换等衍生金融工具等）衍生品类资产 |  |  |  |
| 30 | `is_other_derivative_asset` | int(11) | 是否投资于（除国债期货、利率互换等衍生金融工具等以外）衍生品类资产 |  |  |  |
| 31 | `preference_stock_min` | decimal(5,2) | （优先股、明股实债股权等）权益类资产-下限 |  | 数据带%，例如，10代表10% |  |
| 32 | `preference_stock_max` | decimal(5,2) | （优先股、明股实债股权等）权益类资产-上限 |  | 数据带%，例如，10代表10% |  |
| 33 | `preference_stock_remark` | mediumtext | （优先股、明股实债股权等）权益类资产备注 |  |  |  |
| 34 | `other_equity_min` | decimal(5,2) | （除优先股外）权益类资产-下限 |  | 数据带%，例如，10代表10% |  |
| 35 | `other_equity_max` | decimal(5,2) | （除优先股外）权益类资产-上限 |  | 数据带%，例如，10代表10% |  |
| 36 | `other_equity_remark` | mediumtext | （除优先股外）权益类资产备注 |  |  |  |
| 37 | `hedging_instrument_min` | decimal(5,2) | （国债期货、利率互换等衍生金融工具等）衍生品类资产-下限 |  | 数据带%，例如，10代表10% |  |
| 38 | `hedging_instrument_max` | decimal(5,2) | （国债期货、利率互换等衍生金融工具等）衍生品类资产-上限 |  | 数据带%，例如，10代表10% |  |
| 39 | `hedging_instrument_remark` | mediumtext | （国债期货、利率互换等衍生金融工具等）衍生品类资产备注 |  |  |  |
| 40 | `other_derivative_asset_min` | decimal(5,2) | （除国债期货、利率互换等衍生金融工具等以外）衍生品类资产-下限 |  | 数据带%，例如，10代表10% |  |
| 41 | `other_derivative_asset_max` | decimal(5,2) | （除国债期货、利率互换等衍生金融工具等以外）衍生品类资产-上限 |  | 数据带%，例如，10代表10% |  |
| 42 | `other_derivative_asset_remark` | mediumtext | （除国债期货、利率互换等衍生金融工具等以外）衍生品类资备注 |  |  |  |
| 43 | `is_hook_target` | tinyint(4) | 是否投向挂钩标的 |  |  |  |
| 44 | `hook_rate_max` | decimal(5,2) | 投向比例 高 |  | 数据带%，例如，10代表10% |  |
| 45 | `hook_rate_min` | decimal(5,2) | 投向比例 低 |  | 数据带%，例如，10代表10% |  |
| 46 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 47 | `create_time` | datetime | 创建日期 |  |  |  |
| 48 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 46 | `equity_and_derivative_asset_min` | decimal(5,2) | 权益类和商品及金融衍生品类资产合计-下限 |  |  | 实库新增 |
| 47 | `equity_and_derivative_asset_max` | decimal(5,2) | 权益类和商品及金融衍生品类资产合计-上限 |  |  | 实库新增 |
| 48 | `fixed_income_and_derivative_asset_min` | decimal(5,2) | 固定收益类和商品及金融衍生品类资产合计-下限 |  |  | 实库新增 |
| 49 | `fixed_income_and_derivative_asset_max` | decimal(5,2) | 固定收益类和商品及金融衍生品类资产合计-上限 |  |  | 实库新增 |
| 50 | `other_equity_and_other_derivative_asset_min` | decimal(5,2) | 其他权益类和其他衍生品类资产合计-下限 |  |  | 实库新增 |
| 51 | `other_equity_and_other_derivative_asset_max` | decimal(5,2) | 其他权益类和其他衍生品类资产合计-上限 |  |  | 实库新增 |

#### 41. 产品历史投资范围表（`lh_dc_wealth_product_investment_scope_his`）

- **业务主键**：`product_id,execute_date`
- **表说明**：该表包含理财产品母产品维度历史全部的投资范围数据，该数据主要来源于产品说明书及相关调整公告。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `execute_date` | date | 日期 |  |  |  |
| 4 | `investment_type` | tinyint(4) | 投资性质 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='investment_type'，获取字典值 |  |
| 5 | `monetary_asset_min` | decimal(5,2) | 货币类资产/下限 |  | 数据带%，例如，10代表10% |  |
| 6 | `monetary_asset_max` | decimal(5,2) | 货币类资 产/上限 |  | 数据带%，例如，10代表10% |  |
| 7 | `monetary_asset_remark` | mediumtext | 货币类资产/资产 |  |  |  |
| 8 | `fixed_income_asset_min` | decimal(5,2) | 固定收益类资产/下限 |  | 数据带%，例如，10代表10% |  |
| 9 | `fixed_income_asset_max` | decimal(5,2) | 固定收益类资产/上限 |  | 数据带%，例如，10代表10% |  |
| 10 | `fixed_income_asset_remark` | mediumtext | 固定收益类资产/资产 |  |  |  |
| 11 | `std_debt_asset_min` | decimal(5,2) | 标准化债权类资产/下限 |  | 数据带%，例如，10代表10% |  |
| 12 | `std_debt_asset_max` | decimal(5,2) | 标准化债权类资产/上限 |  | 数据带%，例如，10代表10% |  |
| 13 | `std_debt_asset_remark` | mediumtext | 标准化债权类资产/资产 |  |  |  |
| 14 | `non_std_debt_asset_min` | decimal(5,2) | 非标准化债权类资产/下限 |  | 数据带%，例如，10代表10% |  |
| 15 | `non_std_debt_asset_max` | decimal(5,2) | 非标准化债权类资产/上限 |  | 数据带%，例如，10代表10% |  |
| 16 | `non_std_debt_asset_remark` | mediumtext | 非标准化债权类资产/资产 |  |  |  |
| 17 | `equity_asset_min` | decimal(5,2) | 权益类资产/下限 |  | 数据带%，例如，10代表10% |  |
| 18 | `equity_asset_max` | decimal(5,2) | 权益类资产/上限 |  | 数据带%，例如，10代表10% |  |
| 19 | `equity_asset_remark` | mediumtext | 权益类资产/资产 |  |  |  |
| 20 | `fin_dderivative_asset_min` | decimal(5,2) | 商品及金融衍生品类资产/下限 |  | 数据带%，例如，10代表10% |  |
| 21 | `fin_dderivative_asset_max` | decimal(5,2) | 商品及金融 衍生品类资产/上限 |  | 数据带%，例如，10代表10% |  |
| 22 | `fin_dderivative_asset_remark` | mediumtext | 商品 及金融衍生品类资产/资产 |  |  |  |
| 23 | `other_asset_min` | decimal(5,2) | 其他资产或资产组合/下限 |  | 数据带%，例如，10代表10% |  |
| 24 | `other_asset_max` | decimal(5,2) | 其他资产或资产组合/上限 |  | 数据带%，例如，10代表10% |  |
| 25 | `other_asset_remark` | mediumtext | 其他资产或资产组合/资产 |  |  |  |
| 26 | `is_non_std_debt` | int(11) | 是否投资非标准化债权类资产 |  |  |  |
| 27 | `is_preference` | int(11) | 是否投资（优先股、明股实债股权等）权益类资产 |  |  |  |
| 28 | `is_other_equity` | int(11) | 是否投资于（除优先股外）权益类资产 |  |  |  |
| 29 | `is_hedging_instrument` | int(11) | 是否投资于（国债期货、利率互换等衍生金融工具等）衍生品类资产 |  |  |  |
| 30 | `is_other_derivative_asset` | int(11) | 是否投资于（除国债期货、利率互换等衍生金融工具等以外）衍生品类资产 |  |  |  |
| 31 | `preference_stock_min` | decimal(5,2) | （优先股、明股实债股权等）权益类资产-下限 |  | 数据带%，例如，10代表10% |  |
| 32 | `preference_stock_max` | decimal(5,2) | （优先股、明股实债股权等）权益类资产-上限 |  | 数据带%，例如，10代表10% |  |
| 33 | `preference_stock_remark` | mediumtext | （优先股、明股实债股权等）权益类资产备注 |  |  |  |
| 34 | `other_equity_min` | decimal(5,2) | （除优先股外）权益类资产-下限 |  | 数据带%，例如，10代表10% |  |
| 35 | `other_equity_max` | decimal(5,2) | （除优先股外）权益类资产-上限 |  | 数据带%，例如，10代表10% |  |
| 36 | `other_equity_remark` | mediumtext | （除优先股外）权益类资产备注 |  |  |  |
| 37 | `hedging_instrument_min` | decimal(5,2) | （国债期货、利率互换等衍生金融工具等）衍生品类资产-下限 |  | 数据带%，例如，10代表10% |  |
| 38 | `hedging_instrument_max` | decimal(5,2) | （国债期货、利率互换等衍生金融工具等）衍生品类资产-上限 |  | 数据带%，例如，10代表10% |  |
| 39 | `hedging_instrument_remark` | mediumtext | （国债期货、利率互换等衍生金融工具等）衍生品类资产备注 |  |  |  |
| 40 | `other_derivative_asset_min` | decimal(5,2) | （除国债期货、利率互换等衍生金融工具等以外）衍生品类资产-下限 |  | 数据带%，例如，10代表10% |  |
| 41 | `other_derivative_asset_max` | decimal(5,2) | （除国债期货、利率互换等衍生金融工具等以外）衍生品类资产-上限 |  | 数据带%，例如，10代表10% |  |
| 42 | `other_derivative_asset_remark` | mediumtext | （除国债期货、利率互换等衍生金融工具等以外）衍生品类资备注 |  |  |  |
| 43 | `is_hook_target` | tinyint(4) | 是否投向挂钩标的 |  |  |  |
| 44 | `hook_rate_max` | decimal(5,2) | 投向比例 高 |  | 数据带%，例如，10代表10% |  |
| 45 | `hook_rate_min` | decimal(5,2) | 投向比例 低 |  | 数据带%，例如，10代表10% |  |
| 46 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 47 | `create_time` | datetime | 创建日期 |  |  |  |
| 48 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 46 | `equity_and_derivative_asset_min` | decimal(5,2) | 权益类和商品及金融衍生品类资产合计-下限 |  |  | 实库新增 |
| 47 | `equity_and_derivative_asset_max` | decimal(5,2) | 权益类和商品及金融衍生品类资产合计-上限 |  |  | 实库新增 |
| 48 | `fixed_income_and_derivative_asset_min` | decimal(5,2) | 固定收益类和商品及金融衍生品类资产合计-下限 |  |  | 实库新增 |
| 49 | `fixed_income_and_derivative_asset_max` | decimal(5,2) | 固定收益类和商品及金融衍生品类资产合计-上限 |  |  | 实库新增 |
| 50 | `other_equity_and_other_derivative_asset_min` | decimal(5,2) | 其他权益类和其他衍生品类资产合计-下限 |  |  | 实库新增 |
| 51 | `other_equity_and_other_derivative_asset_max` | decimal(5,2) | 其他权益类和其他衍生品类资产合计-上限 |  |  | 实库新增 |

#### 42. 当前投资性质分类表（`lh_cal_wealth_classification`）

- **业务主键**：`product_id`
- **表说明**：该表包含理财产品母产品维度当前生效的理财产品分类，主要是根据理财产品的投资性质与投资范围，划分的一级分类、二级分类。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `investment_type` | tinyint(4) | 投资性质 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='investment_type'，获取字典值 |  |
| 4 | `lh_secondary_classification1` | varchar(30) | 二级分类1 |  |  |  |
| 5 | `lh_secondary_classification2` | varchar(30) | 二级分类2 |  |  |  |
| 6 | `lh_secondary_classification_code1` | varchar(30) | 二级分类code1 |  |  |  |
| 7 | `lh_secondary_classification_code2` | varchar(30) | 二级分类code2 |  |  |  |
| 8 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 9 | `create_time` | datetime | 创建日期 |  |  |  |
| 10 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 43. 历史投资性质分类表（`lh_cal_wealth_classification_history`）

- **业务主键**：`product_id, execution_date`
- **表说明**：该表包含理财产品母产品维度历史全部的理财产品分类，主要是根据理财产品的投资性质与投资范围，划分的一级分类、二级分类。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `execution_date` | date | 生效日期 |  |  |  |
| 4 | `investment_type` | tinyint(4) | 投资性质 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='investment_type'，获取字典值 |  |
| 5 | `lh_secondary_classification1` | varchar(30) | 二级分类1 |  |  |  |
| 6 | `lh_secondary_classification2` | varchar(30) | 二级分类2 |  |  |  |
| 7 | `lh_secondary_classification_code1` | varchar(30) | 二级分类code1 |  |  |  |
| 8 | `lh_secondary_classification_code2` | varchar(30) | 二级分类code2 |  |  |  |
| 9 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 10 | `create_time` | datetime | 创建日期 |  |  |  |
| 11 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 44. 当前投资分类（监管规则）表（`lh_dc_wealth_classification_official`）

- **业务主键**：`product_id`
- **表说明**：该表包含理财产品母产品维度当前生效的理财产品分类（按照监管指引），主要是根据理财产品的投资性质与投资范围，划分的一级分类、二级分类。
- **同名副本**：apidata2.lh_dc_wealth_classification_official

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品id | UNI | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `official_type1` | varchar(30) | 监管一级分类 |  |  |  |
| 4 | `official_type1_code` | tinyint(4) | 监管一级分类代码:固定收益类:1,权益类:2,商品及金融衍生品类:3,混合类:4 |  |  |  |
| 5 | `official_type2` | varchar(30) | 监管二级分类 |  |  |  |
| 6 | `official_type2_code` | tinyint(4) | 监管二级分类代码:现金管理类:1,纯固收型:2,固收增强型:3,其他固收型:4,权益类:5  ,商品及金融衍生品类:6,偏债混合型:7,偏股混合型:8,平衡混合型:9,灵活配置类:10,其他混合型:11 |  |  |  |
| 7 | `official_type3` | varchar(30) | 监管三级分类 |  |  |  |
| 8 | `official_type3_code` | tinyint(4) | 监管三级分类代码:现金管理类:1,纯固收型:2,一级固收增强型:3,二级固收增强型:4 ,其他固收增强型:5,其他固收型:6,权益类:7,商品及金融衍生品类:8,偏债混合型:9,偏股混合型:10,平衡混合型:11,灵活配置类:12,其他混合型:13 |  |  |  |
| 9 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 10 | `create_time` | datetime | 创建日期 |  |  |  |
| 11 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 45. 历史投资分类（监管规则）表（`lh_dc_wealth_classification_official_history`）

- **业务主键**：`product_id, execution_date`
- **表说明**：该表包含理财产品母产品维度历史全部的理财产品分类（按照监管指引），主要是根据理财产品的投资性质与投资范围，划分的一级分类、二级分类。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品id | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `execution_date` | datetime | 生效日期 |  |  |  |
| 4 | `official_type1` | varchar(30) | 监管一级分类 |  |  |  |
| 5 | `official_type1_code` | tinyint(4) | 监管一级分类代码:固定收益类:1,权益类:2,商品及金融衍生品类:3,混合类:4 |  |  |  |
| 6 | `official_type2` | varchar(30) | 监管二级分类 |  |  |  |
| 7 | `official_type2_code` | tinyint(4) | 监管二级分类代码:现金管理类:1,纯固收型:2,固收增强型:3,其他固收型:4,权益类:5  ,商品及金融衍生品类:6,偏债混合型:7,偏股混合型:8,平衡混合型:9,灵活配置类:10,其他混合型:11 |  |  |  |
| 8 | `official_type3` | varchar(30) | 监管三级分类 |  |  |  |
| 9 | `official_type3_code` | tinyint(4) | 监管三级分类代码:现金管理类:1,纯固收型:2,一级固收增强型:3,二级固收增强型:4 ,其他固收增强型:5,其他固收型:6,权益类:7,商品及金融衍生品类:8,偏债混合型:9,偏股混合型:10,平衡混合型:11,灵活配置类:12,其他混合型:13 |  |  |  |
| 10 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 11 | `create_time` | datetime | 创建日期 |  |  |  |
| 12 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 46. 前十大底层资产（直接投资）表（`lh_dc_wealth_asset_direct_details`）

- **业务主键**：`product_id, asset_date,serial_number`
- **表说明**：该表包含理财产品母产品维度历史全部的直接投资前十大资产数据，该数据主要来源于发行机构披露的理财产品投资管理报告。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `serial_number` | int(11) | 序号 |  |  |  |
| 4 | `asset_date` | date | 底层资产日期 |  |  |  |
| 5 | `primary_asset_classify` | tinyint(4) | 一级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='primary_asset_classify'，获取字典值 |  |
| 6 | `secondary_asset_classify` | tinyint(4) | 二级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='secondary_asset_classify'，获取字典值 |  |
| 7 | `tertiary_asset_classify` | tinyint(4) | 三级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='tertiary_asset_classify'，获取字典值 |  |
| 8 | `quaternary_asset_classify` | tinyint(4) | 四级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='quaternary_asset_classify'，获取字典值 |  |
| 9 | `asset_code` | varchar(100) | 资产代码 |  |  |  |
| 10 | `asset_name` | varchar(64) | 资产名称 | MUL |  |  |
| 11 | `asset_full_name` | varchar(64) | 资产全称 |  |  |  |
| 12 | `asset_cost` | decimal(19,4) | 资产成本 |  |  |  |
| 13 | `asset_value` | decimal(19,4) | 资产市值 |  |  |  |
| 14 | `asset_proportion` | decimal(7,4) | 资产占比 |  | 数据带%，例如，10代表10% |  |
| 15 | `asset_total_proportion` | decimal(7,4) | 资产总值占比 |  | 数据带%，例如，10代表10% |  |
| 16 | `wd_id` | varchar(40) | 底层资产识别标识 |  |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |
| 19 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 20 | `end_date` | date | 季报结束日期(非对外同步字段) |  |  | 实库新增 |

#### 47. 前十大底层资产（穿透投资）表（`lh_dc_wealth_asset_details`）

- **业务主键**：`product_id, asset_date,serial_number`
- **表说明**：该表包含理财产品母产品维度历史全部的穿透投资前十大资产数据，该数据主要来源于发行机构披露的理财产品投资管理报告。如果发行机构披露的前十大资产无法穿透，如资产管理计划等，也保存在该表中。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `serial_number` | int(11) | 序号 |  |  |  |
| 4 | `asset_date` | date | 底层资产日期 | MUL |  |  |
| 5 | `primary_asset_classify` | tinyint(4) | 一级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='primary_asset_classify'，获取字典值 |  |
| 6 | `secondary_asset_classify` | tinyint(4) | 二级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='secondary_asset_classify'，获取字典值 |  |
| 7 | `tertiary_asset_classify` | tinyint(4) | 三级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='tertiary_asset_classify'，获取字典值 |  |
| 8 | `quaternary_asset_classify` | tinyint(4) | 四级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='quaternary_asset_classify'，获取字典值 |  |
| 9 | `asset_code` | varchar(100) | 资产代码 |  |  |  |
| 10 | `asset_name` | varchar(64) | 资产名称 | MUL |  |  |
| 11 | `asset_full_name` | varchar(64) | 资产全称 |  |  |  |
| 12 | `asset_cost` | decimal(19,4) | 资产成本 |  |  |  |
| 13 | `asset_value` | decimal(19,4) | 资产市值 |  |  |  |
| 14 | `asset_proportion` | decimal(7,4) | 资产占比 |  | 数据带%，例如，10代表10% |  |
| 15 | `asset_total_proportion` | decimal(7,4) | 资产总值占比 |  | 数据带%，例如，10代表10% |  |
| 16 | `wd_id` | varchar(40) | 底层资产识别标识 |  |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） | MUL |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |
| 19 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 20 | `end_date` | date | 季报结束日期(非对外同步字段) |  |  | 实库新增 |

#### 48. 底层投资组合占比（直接投资）表（`lh_dc_wealth_asset_direct_prop`）

- **业务主键**：`product_id, asset_date,serial_number`
- **表说明**：该表包含理财产品母产品维度历史全部的直接投资底层投资组合占比数据，该数据主要来源于发行机构披露的理财产品投资管理报告。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `serial_number` | int(11) | 序号 |  |  |  |
| 4 | `asset_date` | date | 底层资产日期 |  |  |  |
| 5 | `primary_asset_classify` | tinyint(4) | 一级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='primary_asset_classify'，获取字典值 |  |
| 6 | `secondary_asset_classify` | int(11) | 二级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='secondary_asset_classify'，获取字典值 |  |
| 7 | `tertiary_asset_classify` | tinyint(4) | 三级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='tertiary_asset_classify'，获取字典值 |  |
| 8 | `quaternary_asset_classify` | tinyint(4) | 四级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='quaternary_asset_classify'，获取字典值 |  |
| 9 | `asset_type_raw` | varchar(255) | 资产种类原始值 |  |  |  |
| 10 | `amount` | decimal(19,2) | 金额（元） |  |  |  |
| 11 | `proportion_assets` | decimal(8,4) | 资产占比（%） |  | 数据带%，例如，10代表10% |  |
| 12 | `proportion_assets_net` | decimal(9,4) | 资产净值占比（%） |  | 数据带%，例如，10代表10% |  |
| 13 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 14 | `create_time` | datetime | 创建日期 |  |  |  |
| 15 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 16 | `end_date` | date | 季报结束日期(非对外同步字段) |  |  | 实库新增 |

#### 49. 底层投资组合占比（穿透投资）表（`lh_dc_wealth_asset_penetrating_prop`）

- **业务主键**：`product_id, asset_date,serial_number`
- **表说明**：该表包含理财产品母产品维度历史全部的穿透投资底层投资组合占比数据，该数据主要来源于发行机构披露的理财产品投资管理报告。如果发行机构披露的底层投资组合占比未进行穿透，也保存在该表中。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `serial_number` | int(11) | 序号 |  |  |  |
| 4 | `asset_date` | date | 底层资产日期 |  |  |  |
| 5 | `primary_asset_classify` | tinyint(4) | 一级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='primary_asset_classify'，获取字典值 |  |
| 6 | `secondary_asset_classify` | tinyint(4) | 二级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='secondary_asset_classify'，获取字典值 |  |
| 7 | `tertiary_asset_classify` | tinyint(4) | 三级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='tertiary_asset_classify'，获取字典值 |  |
| 8 | `quaternary_asset_classify` | tinyint(4) | 四级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='quaternary_asset_classify'，获取字典值 |  |
| 9 | `asset_type_raw` | varchar(255) | 资产种类原始值 |  |  |  |
| 10 | `amount` | decimal(19,2) | 金额（元） |  |  |  |
| 11 | `proportion_assets` | decimal(11,8) | 资产占比（%） |  | 数据带%，例如，10代表10% |  |
| 12 | `proportion_assets_net` | decimal(12,8) | 资产净值占比（%） |  | 数据带%，例如，10代表10% |  |
| 13 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 14 | `create_time` | datetime | 创建日期 |  |  |  |
| 15 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 16 | `end_date` | date | 季报结束日期(非对外同步字段) |  |  | 实库新增 |

#### 50. 非标资产投资记录表（`lh_dc_wealth_asset_details_non`）

- **业务主键**：`product_id, change_date,change_type,serial_number`
- **表说明**：该表包含理财产品母产品维度的非标资产投资记录历史数据，包括新增（change_type=1)、减少（change_type=2）和存续（change_type=3）的非标资产数据。该数据主要来源于发行机构披露的理财产品投资管理报告和非标资产公告。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `serial_number` | int(11) | 序号 |  |  |  |
| 4 | `change_date` | date | 变更日期 |  |  |  |
| 5 | `change_type` | tinyint(4) | 变更类型 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='change_type'，获取字典值 |  |
| 6 | `project_name` | varchar(255) | 项目名称 |  |  |  |
| 7 | `project_code` | varchar(100) | 项目代码 |  |  |  |
| 8 | `customer` | varchar(1000) | 融资客户 |  |  |  |
| 9 | `change_amount` | decimal(19,2) | 变动金额 |  | 单位：元 |  |
| 10 | `remaining_financing_period` | double | 剩余融资期限(月) |  |  |  |
| 11 | `return_of_assets` | decimal(7,4) | 资产收益率 |  | 数据带%，例如，10代表10% |  |
| 12 | `transaction_structure_model` | varchar(255) | 交易结构/投资模式 |  |  |  |
| 13 | `cooperative_institutions` | varchar(100) | 合作机构 |  |  |  |
| 14 | `risk_status` | varchar(100) | 风险状况 |  |  |  |
| 15 | `proportion_of_portfolio` | decimal(5,2) | 组合占 比(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 17 | `create_time` | datetime | 创建日期 |  |  |  |
| 18 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 19 | `end_date` | date | 季报结束日期(非对外同步字段) |  |  | 实库新增 |

#### 51. 投资关联方发行证券情况表（`lh_dc_wealth_inv_related_issue`）

- **业务主键**：`product_id, serial_number,publish_date`
- **表说明**：该表包含理财产品母产品维度的关联交易中，理财产品投资于关联方发行证券的历史数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `serial_number` | int(11) | 序号 |  |  |  |
| 4 | `publish_date` | date | 披露日期 |  |  |  |
| 5 | `related_name` | varchar(64) | 关联方名称 |  |  |  |
| 6 | `related_role` | tinyint(4) | 关联方角色 |  |  |  |
| 7 | `asset_name` | varchar(64) | 资产名称 |  |  |  |
| 8 | `asset_code` | varchar(64) | 资产代码 |  |  |  |
| 9 | `buy_vloume` | decimal(15,4) | 公告期内买入证券数量（张） |  |  |  |
| 10 | `buy_amount` | decimal(15,4) | 公告期内买入证券金额（元） |  |  |  |
| 11 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 12 | `create_time` | datetime | 创建日期 |  |  |  |
| 13 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 14 | `end_date` | date | 季报结束日期(非对外同步字段) |  |  | 实库新增 |

#### 52. 投资关联方承销证券情况表（`lh_dc_wealth_inv_related_underwriting`）

- **业务主键**：`product_id, serial_number,publish_date`
- **表说明**：该表包含理财产品母产品维度的关联交易记录中，理财产品投资于关联方承销证券的历史数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `serial_number` | int(11) | 序号 |  |  |  |
| 4 | `publish_date` | date | 披露日期 |  |  |  |
| 5 | `related_name` | varchar(64) | 关联方名称 |  |  |  |
| 6 | `related_role` | tinyint(4) | 关联方角色 |  |  |  |
| 7 | `asset_name` | varchar(64) | 资产名称 |  |  |  |
| 8 | `asset_code` | varchar(64) | 资产代码 |  |  |  |
| 9 | `buy_vloume` | decimal(15,4) | 公告期内买入证券数量（张） |  |  |  |
| 10 | `buy_amount` | decimal(15,4) | 公告期内买入证券金额（元） |  |  |  |
| 11 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 12 | `create_time` | datetime | 创建日期 |  |  |  |
| 13 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 14 | `end_date` | date | 季报结束日期(非对外同步字段) |  |  | 实库新增 |

#### 53. 其他重大关联交易表（`lh_dc_wealth_inv_related_other`）

- **业务主键**：`product_id, serial_number,publish_date`
- **表说明**：该表包含理财产品母产品维度的关联交易记录中，其他重大关联交易的历史数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `serial_number` | int(11) | 序号 |  |  |  |
| 4 | `publish_date` | date | 披露日期 |  |  |  |
| 5 | `related_name` | varchar(64) | 关联方名称 |  |  |  |
| 6 | `related_role` | varchar(255) | 关联方角色 |  |  |  |
| 7 | `asset_name` | varchar(64) | 资产名称 |  |  |  |
| 8 | `asset_code` | varchar(64) | 资产代码 |  |  |  |
| 9 | `transaction_type` | varchar(64) | 交易类型 |  |  |  |
| 10 | `total_amount` | decimal(15,4) | 总金额 |  |  |  |
| 11 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 12 | `create_time` | datetime | 创建日期 |  |  |  |
| 13 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 14 | `end_date` | date | 季报结束日期(非对外同步字段) |  |  | 实库新增 |

#### 54. 产品运作杠杆表（`lh_dc_wealth_leverage_ratio`）

- **业务主键**：`product_id, leverage_date`
- **表说明**：该表包含理财产品母产品维度的杠杆率历史数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `leverage_date` | date | 杠杆率日期 |  |  |  |
| 4 | `leverage_ratio` | decimal(7,4) | 杠杆率 |  | 数据带%，例如，10代表10% |  |
| 5 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 6 | `create_time` | datetime | 创建日期 |  |  |  |
| 7 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 8 | `end_date` | date | 季报结束日期(非对外同步字段) |  |  | 实库新增 |

#### 55. 母产品测算规模表_年份分表（`lh_dc_wealth_product_balance_2019~2027`）

- **业务主键**：`product_code,asset_date`
- **表说明**：该表包含理财产品母产品维度的测算规模历史数据。
- **年份分表**：实库按年拆分为 `lh_dc_wealth_product_balance_2019`、`lh_dc_wealth_product_balance_2020`、`lh_dc_wealth_product_balance_2021`、`lh_dc_wealth_product_balance_2022`、`lh_dc_wealth_product_balance_2023`、`lh_dc_wealth_product_balance_2024`、`lh_dc_wealth_product_balance_2025`、`lh_dc_wealth_product_balance_2026`、`lh_dc_wealth_product_balance_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_code` | varchar(20) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `asset_date` | date | 资产净值统计日期 |  |  |  |
| 4 | `asset_amount` | decimal(20,4) | 资产净值（元） |  |  |  |
| 5 | `product_share` | decimal(20,4) | 产品份额 |  |  |  |
| 6 | `asset_amount_source` | tinyint(4) | 数据来源 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='asset_amount_source'，获取字典值 |  |
| 7 | `exchange_rate` | decimal(14,4) | 汇率 |  | 每100外币兑换多少人民币 |  |
| 8 | `exchanged_asset_amount` | decimal(24,4) | 汇率换算后资产规模（元） |  |  |  |
| 9 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 10 | `create_time` | datetime | 创建日期 |  |  |  |
| 11 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 56. 子产品测算规模表_年份分表（`lh_dc_wealth_product_sub_balance_2019~2027`）

- **业务主键**：`sub_id,asset_date`
- **表说明**：该表包含理财产品子产品维度的测算规模历史数据。
- **年份分表**：实库按年拆分为 `lh_dc_wealth_product_sub_balance_2019`、`lh_dc_wealth_product_sub_balance_2020`、`lh_dc_wealth_product_sub_balance_2021`、`lh_dc_wealth_product_sub_balance_2022`、`lh_dc_wealth_product_sub_balance_2023`、`lh_dc_wealth_product_sub_balance_2024`、`lh_dc_wealth_product_sub_balance_2025`、`lh_dc_wealth_product_sub_balance_2026`、`lh_dc_wealth_product_sub_balance_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(50) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `product_code` | varchar(20) | 理财产品登记编码 | MUL |  |  |
| 4 | `sale_code` | varchar(50) | 销售代码 | MUL |  |  |
| 5 | `org_id` | int(11) | 机构ID |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 6 | `asset_date` | datetime | 资产净值日期 | MUL |  |  |
| 7 | `asset_amount` | decimal(20,4) | 资产净值（元） |  |  |  |
| 8 | `asset_amount_source` | tinyint(4) | 数据来源 1:季度报告 2:特定渠道 3:官方 4:成立公告 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='asset_amount_source'，获取字典值 |  |
| 9 | `product_share` | decimal(20,4) | 产品份额 |  |  |  |
| 10 | `exchange_rate` | decimal(20,4) | 汇率 |  | 每100外币兑换多少人民币 |  |
| 11 | `exchanged_asset_amount` | decimal(20,4) | 汇率换算后资产规模（元） |  |  |  |
| 12 | `valid` | tinyint(2) | 是否有效 1:有效  0:失效 |  |  |  |
| 13 | `create_time` | datetime | 创建日期 |  |  |  |
| 14 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 57. 披露兑付情况表（`lh_dc_wealth_payment_history`）

- **业务主键**：`sub_id,revenue_start_date,revenue_end_date,purchase_amount_min,purchase_amount_max,holding_period_min,holding_period_max,open_ended_type`
- **表说明**：该表包含理财产品子产品维度的历史兑付数据，包含期间兑付和到期兑付，主要来源于发行机构披露的兑付公告或到期公告。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `payment_date` | date | 兑付时间 | MUL |  |  |
| 4 | `revenue_start_date` | date | 起息日(收益起计日期) |  |  |  |
| 5 | `revenue_end_date` | date | 到期日（收益截止日期） |  |  |  |
| 6 | `payment_yield` | decimal(10,6) | 兑付收益率（%） |  | 数据带%，例如，10代表10% |  |
| 7 | `payment_yield_theoretical` | decimal(10,6) | 理论兑付收益率（%） |  | 数据带%，例如，10代表10% |  |
| 8 | `payment_disclosure` | tinyint(4) | 兑付情况披露说明 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='payment_disclosure'，获取字典值 |  |
| 9 | `benchmark_min` | decimal(10,6) | 业绩比较基准下限（%） |  | 数据带%，例如，10代表10% |  |
| 10 | `benchmark_max` | decimal(10,6) | 业绩比较基准上限（%） |  | 数据带%，例如，10代表10% |  |
| 11 | `benchmark_middle` | decimal(10,6) | 业绩比较基准中枢（%） |  | 数据带%，例如，10代表10% |  |
| 12 | `is_lower_than_expected` | tinyint(4) | 实际兑付收益率不及预期 |  |  |  |
| 13 | `diff_yield_and_benchmark` | decimal(10,6) | 实际兑付收益率偏离度-下限（%） |  | 数据带%，例如，10代表10% |  |
| 14 | `diff_yield_and_benchmark_upper` | decimal(10,6) | 实际兑付收益率偏离度-上限（%） |  | 数据带%，例如，10代表10% |  |
| 15 | `diff_yield_and_benchmark_middle` | decimal(10,6) | 实际兑付收益率偏离度-中枢（%） |  | 数据带%，例如，10代表10% |  |
| 16 | `purchase_amount_min` | decimal(15,2) | 购买金额下限 |  |  |  |
| 17 | `purchase_amount_max` | decimal(15,2) | 购买金额上限 |  |  |  |
| 18 | `holding_period_min` | int(11) | 持有期限下限 |  |  |  |
| 19 | `holding_period_max` | int(11) | 持有期限上限 |  |  |  |
| 20 | `open_ended_type` | tinyint(4) | 开放期/封闭期(1开放期 2封闭期) |  |  |  |
| 21 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 22 | `create_time` | datetime | 创建日期 |  |  |  |
| 23 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 58. 兑付情况汇总表（`lh_dc_wealth_payment_summary`）

- **业务主键**：`sub_id,revenue_start_date,revenue_end_date`
- **表说明**：该表包含理财产品子产品维度的全部历史兑付情况，包括公告披露的数据和根据起息日和到期日净值计算的兑付收益数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(11) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `revenue_start_date` | date | 起息日（投资周期开始日期） | MUL |  |  |
| 4 | `revenue_end_date` | date | 到期日（投资周期结束日期） | MUL |  |  |
| 5 | `payed_net_worth` | decimal(18,8) | 到期日单位净值 |  |  |  |
| 6 | `payed_accumulated_net` | decimal(18,8) | 到期日累计净值 |  |  |  |
| 7 | `is_payed_net_worth_break` | tinyint(4) | 兑付单位净值是否破净 |  |  |  |
| 8 | `is_payed_accumulated_net_break` | tinyint(4) | 兑付累计净值是否破净 |  |  |  |
| 9 | `payment_yield` | decimal(10,6) | 披露兑付收益率（%） |  | 数据带%，例如，10代表10% |  |
| 10 | `payment_yield_bff` | decimal(10,6) | 披露费前兑付收益率（%） |  | 数据带%，例如，10代表10% |  |
| 11 | `cal_payment_yield` | decimal(10,6) | 计算兑付收益率（%） |  | 数据带%，例如，10代表10% |  |
| 12 | `cal_payment_yield_bff` | decimal(10,6) | 计算费前兑付收益率（%） |  | 数据带%，例如，10代表10% |  |
| 13 | `payed_benchmark_min` | decimal(10,6) | 兑付业绩比较基准下限（%） |  | 数据带%，例如，10代表10% |  |
| 14 | `payed_benchmark_max` | decimal(10,6) | 兑付业绩比较基准上限（%） |  | 数据带%，例如，10代表10% |  |
| 15 | `payment_type` | tinyint(4) | 兑付类型 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='payment_type'，获取字典值 |  |
| 16 | `start_net_worth` | decimal(18,8) | 起息日单位净值 |  |  |  |
| 17 | `start_accumulated_net` | decimal(18,8) | 起息日累计净值 |  |  |  |
| 18 | `unit_change` | decimal(18,8) | 单位收益 |  |  |  |
| 19 | `payed_amount` | decimal(20,4) | 到期日总规模 |  |  |  |
| 20 | `exchanged_payed_amount` | decimal(20,4) | 折合人民币到期日总规模 |  |  |  |
| 21 | `combined_payment_yield` | decimal(10,6) | 综合兑付收益率（%） |  | 数据带%，例如，10代表10% |  |
| 22 | `combined_payment_yield_bff` | decimal(10,6) | 综合费前兑付收益率（%） |  | 数据带%，例如，10代表10% |  |
| 23 | `payed_benchmark_middle` | decimal(10,6) | 兑付业绩比较基准中枢（%） |  | 数据带%，例如，10代表10% |  |
| 24 | `payed_yield_higher_than_benchmark_lower` | tinyint(4) | 兑付收益率是否达到业绩比较基准下限 | MUL |  |  |
| 25 | `payed_yield_and_benchmark_lower_dev` | decimal(10,6) | 兑付收益率超过业绩比较基准下限（%） |  | 数据带%，例如，10代表10% |  |
| 26 | `payed_yield_higher_than_benchmark_middle` | tinyint(4) | 兑付收益率是否达到业绩比较基准中枢 | MUL |  |  |
| 27 | `payed_yield_and_benchmark_middle_dev` | decimal(10,6) | 兑付收益率超过业绩比较基准中枢（%） |  | 数据带%，例如，10代表10% |  |
| 28 | `payed_yield_higher_than_benchmark_upper` | tinyint(4) | 兑付收益率是否达到业绩比较基准上限 | MUL |  |  |
| 29 | `payed_yield_and_benchmark_upper_dev` | decimal(10,6) | 兑付收益率超过业绩比较基准上限（%） |  | 数据带%，例如，10代表10% |  |
| 30 | `payment_remark` | tinyint(4) | 兑付数据备注 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='payment_remark'，获取字典值 |  |
| 31 | `valid` | tinyint(2) | 是否有效（0无效，1有效） | MUL |  |  |
| 32 | `create_time` | datetime | 创建日期 |  |  |  |
| 33 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 59. 产品初始净值表（`lh_dc_wealth_initial_net_worth`）

- **业务主键**：`sub_id`
- **表说明**：该表包含理财产品子产品维度的初始净值、分红设置、更新频率等数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `initial_net_worth` | decimal(18,8) | 产品初始净值 |  |  |  |
| 4 | `initial_net_worth_date` | date | 产品初始净值日期 |  |  |  |
| 5 | `is_dividend_product` | tinyint(4) | 是否为分红型产品(1是0否) |  |  |  |
| 6 | `dividend_cycle` | int(11) | 分红周期 |  |  |  |
| 7 | `net_worth_disclosure_form` | tinyint(4) | 净值披露形式（废弃） |  |  |  |
| 8 | `frequency` | int(11) | 数据更新频率 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='net_frequency'，获取字典值 |  |
| 9 | `dividend_type` | int(11) | 分红类型 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='dividend_type'，获取字典值 |  |
| 10 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 11 | `create_time` | datetime | 创建日期 |  |  |  |
| 12 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 60. 产品历史净值表_年份分表（`lh_dc_wealth_product_net_worth_history_2019~2027`）

- **业务主键**：`sub_id,net_worth_date,is_initial`
- **表说明**：该表包含理财产品子产品维度的全部历史净值数据，包含初始净值（is_initial=1）和其他历史净值（is_initial=0）。
- **年份分表**：实库按年拆分为 `lh_dc_wealth_product_net_worth_history_2019`、`lh_dc_wealth_product_net_worth_history_2020`、`lh_dc_wealth_product_net_worth_history_2021`、`lh_dc_wealth_product_net_worth_history_2022`、`lh_dc_wealth_product_net_worth_history_2023`、`lh_dc_wealth_product_net_worth_history_2024`、`lh_dc_wealth_product_net_worth_history_2025`、`lh_dc_wealth_product_net_worth_history_2026`、`lh_dc_wealth_product_net_worth_history_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `net_worth_date` | date | 净值日期 | MUL |  |  |
| 4 | `is_initial` | tinyint(4) | 是否初始净值 |  |  |  |
| 5 | `net_worth` | decimal(18,8) | 单位净值 |  |  |  |
| 6 | `accumulated_net` | decimal(18,8) | 累计净值 |  |  |  |
| 7 | `dividend_amount` | decimal(20,6) | 分红金额 |  |  |  |
| 8 | `yield_7d` | decimal(8,4) | 七日年化收益率 |  | 数据带%，例如，10代表10% |  |
| 9 | `revenue_per_10k_share` | decimal(8,4) | 万份收益 |  |  |  |
| 10 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 11 | `create_time` | datetime | 创建日期 |  |  |  |
| 12 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 61. 产品净值披露形式表（`lh_dc_wealth_product_disclosure_style`）

- **业务主键**：`sub_id`
- **表说明**：该表包含理财产品子产品维度的历史净值披露形式标签。 1:包含净值 2:包含万份收益+七日年化收益率 3:包含每日年化收益率+七日年化收益率 4:只包含七日年化收益率 5:只包含万份收益率 6:只包含每日年化收益率 7:未披露

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(64) | 子产品id | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `disclosure_style` | tinyint(4) | 净值披露方式:1-7 | MUL | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='net_disclosure_style'，获取字典值 |  |
| 4 | `valid` | tinyint(4) | 是否有效:0=失效;1=有效 |  |  |  |
| 5 | `create_time` | datetime | 创建日期 |  |  |  |
| 6 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 62. 产品估值方法表（`lh_dc_wealth_product_val_method`）

- **业务主键**：`product_id,primary_asset_classify,secondary_asset_classify,remarks`
- **表说明**：该表包含理财产品母产品维度的估值方法分类标签，数据主要来源理财产品说明书。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `primary_asset_classify` | tinyint(4) | 一级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='primary_asset_classify_val'，获取字典值 |  |
| 4 | `secondary_asset_classify` | tinyint(4) | 二级资产分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='secondary_asset_classify_val'，获取字典值 |  |
| 5 | `valuation_method` | tinyint(4) | 估值方法 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='valuation_method'，获取字典值 |  |
| 6 | `remarks` | varchar(500) | 备注 |  |  |  |
| 7 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 8 | `create_time` | datetime | 创建日期 |  |  |  |
| 9 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 63. 结构性理财产品测算要素表（`lh_dc_wealth_calculating_factors`）

- **业务主键**：`product_id`
- **表说明**：该表包含结构性理财产品母产品维度的相关测算要素，包括挂钩标的的期初价格、期末价格等。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `description_date` | date | 填写日期/说明 |  |  |  |
| 4 | `prediction_date` | date | 填写日期/预测值 |  |  |  |
| 5 | `actual_date` | date | 填写日期/实际值 |  |  |  |
| 6 | `initial_description` | varchar(255) | 期初价格/说明 |  |  |  |
| 7 | `initial_prediction` | decimal(16,6) | 期初价格/预测值 |  |  |  |
| 8 | `initial_actual` | decimal(16,6) | 期初价格/实际值 |  |  |  |
| 9 | `late_description` | varchar(255) | 期末价格/说明 |  |  |  |
| 10 | `late_prediction` | decimal(16,6) | 期末价格/预测值 |  |  |  |
| 11 | `late_actual` | decimal(17,6) | 期末价格/实际值 |  |  |  |
| 12 | `participation_rate` | decimal(9,4) | 参与率（%） |  |  |  |
| 13 | `refer_description` | varchar(255) | 参考报价说明 |  |  |  |
| 14 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 15 | `create_time` | datetime | 创建日期 |  |  |  |
| 16 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 64. 理财产品名称汇总表（`lh_dc_wealth_product_name`）

- **业务主键**：`sub_id,org_id,product_all_name_source,product_all_name`
- **表说明**：该表包含理财产品子产品维度的不同销售渠道、不同信息来源的理财产品名称。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `product_all_name` | varchar(200) | 理财产品名称 |  |  |  |
| 4 | `org_id` | int(11) | 理财产品名称来源机构 |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 5 | `product_all_name_source` | bigint(20) | 理财产品名称来源渠道 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='additional_name_source'，获取字典值 |  |
| 6 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 7 | `create_time` | datetime | 创建日期 |  |  |  |
| 8 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 65. 理财网产品基本信息表（`lh_dc_wealth_chinawealth_product`）

- **业务主键**：`product_code`
- **表说明**：该表包含理财产品在中国理财网披露的基本信息。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(19) | 自增id | UNI |  |  |
| 2 | `chinawealth_product_id` | varchar(50) | 产品ID | PRI |  |  |
| 3 | `product_code` | varchar(64) | 产品编码 |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `issuer_org_name` | varchar(150) | 发行机构名称 |  |  |  |
| 5 | `product_name` | varchar(200) | 产品名称 |  |  |  |
| 6 | `oper_pattern` | varchar(11) | 运营模式 |  |  |  |
| 7 | `raising_type` | varchar(11) | 募集类型 |  |  |  |
| 8 | `holding_period` | varchar(11) | 持有期限 |  |  |  |
| 9 | `raising_currency` | varchar(255) | 募集币种 |  |  |  |
| 10 | `investment_type` | char(11) | 投资类型 |  |  |  |
| 11 | `risk_level` | varchar(11) | 风险等级 |  |  |  |
| 12 | `raising_start_date` | datetime | 募集开始日期 |  |  |  |
| 13 | `raising_end_date` | datetime | 募集结束日期 |  |  |  |
| 14 | `product_start_date` | datetime | 产品起息日期 |  |  |  |
| 15 | `product_end_date` | datetime | 产品到期日期 |  |  |  |
| 16 | `management_start_date` | datetime | 管理开始日期 |  |  |  |
| 17 | `management_end_date` | datetime | 管理结束日期 |  |  |  |
| 18 | `actual_period` | bigint(20) | 实际期限 |  |  |  |
| 19 | `benchmark` | varchar(10) | 业绩基准 |  |  |  |
| 20 | `initial_net_worth` | varchar(10) | 初始净值 |  |  |  |
| 21 | `net_worth` | varchar(10) | 净值 |  |  |  |
| 22 | `accumulated_net` | varchar(10) | 累计净值 |  |  |  |
| 23 | `recent_payment_yield` | varchar(10) | 近期支付收益率 |  |  |  |
| 24 | `product_revenue_type` | varchar(64) | 产品收益类型 |  |  |  |
| 25 | `investment_assets_type` | varchar(64) | 投资资产类型 |  |  |  |
| 26 | `expected_yield_min` | varchar(10) | 预期收益最小值 |  |  |  |
| 27 | `expected_yield_max` | varchar(10) | 预期收益最大值 |  |  |  |
| 28 | `sales_area` | varchar(500) | 销售区域 |  |  |  |
| 29 | `product_status` | varchar(11) | 产品状态 |  |  |  |
| 30 | `org_type` | varchar(11) | 机构类型 |  |  |  |
| 31 | `customer_type` | varchar(11) | 客户类型 |  |  |  |
| 32 | `product_special_property` | varchar(40) | 产品特殊属性 |  |  |  |
| 33 | `valid` | tinyint(2) | 是否有效(0无效，1有效) |  |  |  |
| 34 | `create_time` | datetime | 创建日期 |  |  |  |
| 35 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 36 | `benchmark_original` | text | 业绩比较基准说明 |  |  | 实库新增 |

#### 66. 理财网产品状态信息表（`lh_dc_chinawealth_product_data`）

- **业务主键**：`product_code,product_status,status_date`
- **表说明**：该表包含理财产品在中国理财网的产品状态及其历史变更记录

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_code` | varchar(64) | 理财信息登记系统登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `product_status` | varchar(20) | 产品状态 |  |  |  |
| 4 | `status_date` | date | 状态日期 |  |  |  |
| 5 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 6 | `create_time` | datetime | 创建日期 |  |  |  |
| 7 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 67. 理财网产品净值表（`lh_dc_wealth_product_net_worth_chinawealth`）

- **业务主键**：`product_code,net_worth_date`
- **表说明**：该表包含中国理财网披露的母产品维度净值数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_code` | varchar(20) | 理财中心产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `net_worth` | decimal(18,8) | 单位净值 |  |  |  |
| 4 | `accumulated_net` | decimal(18,8) | 累计净值 |  |  |  |
| 5 | `net_worth_date` | date | 净值日期 |  |  |  |
| 6 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 7 | `create_time` | datetime | 创建日期 |  |  |  |
| 8 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 68. 理财网产品登记编码变更记录表（`lh_dc_wealth_chinawealth_code_change_history`）

- **业务主键**：`product_code_new,product_code_old`
- **表说明**：该表包含中国理财网披露的登记编码变更记录。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增id | PRI |  |  |
| 2 | `product_code_new` | varchar(20) | 产品登记编码 (变更后) |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `product_code_old` | varchar(20) | 产品登记编码 (变更前) |  |  |  |
| 4 | `change_date` | datetime | 变更日期 |  |  |  |
| 5 | `valid` | tinyint(4) | 是否有效(1有效,0无效) |  |  |  |
| 6 | `create_time` | datetime | 创建日期 |  |  |  |
| 7 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 69. 字典常量表（`lh_dc_wealth_constant_dict`）

- **业务主键**：`dict_type,dict_value`
- **表说明**：该表包含联信智评数据库中使用的所有枚举值字典。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `dict_value` | varchar(100) | 字典键值 | MUL |  |  |
| 3 | `parent_id` | varchar(100) | 父级键值 |  |  |  |
| 4 | `dict_label` | varchar(100) | 字典标签 |  |  |  |
| 5 | `dict_sort` | int(11) | 字典排序 |  |  |  |
| 6 | `dict_type` | varchar(100) | 字典类型 | MUL |  |  |
| 7 | `dict_type_name` | varchar(100) | 字典类型 |  |  |  |
| 8 | `remark` | varchar(500) | 备注 |  |  |  |
| 9 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 10 | `create_time` | datetime | 创建日期 |  |  |  |
| 11 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 70. 区域编码表（`lh_wealth_area`）

- **业务主键**：`area_code`
- **表说明**：该表包含行政区域代码与区域名称。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `area_code` | varchar(20) | 区域编码 | MUL |  |  |
| 3 | `area_name` | varchar(100) | 区域名称 | MUL |  |  |
| 4 | `admin_level_code` | varchar(20) | 民政部行政级别 |  |  |  |
| 5 | `lh_area_type_code` | varchar(20) | 行政层级编码 |  |  |  |
| 6 | `ind_park_type_code` | varchar(20) | 园区级别编码 |  |  |  |
| 7 | `since_year` | varchar(10) | 有效起始年 |  |  |  |
| 8 | `until_year` | varchar(10) | 有效终止年 |  |  |  |
| 9 | `province_code` | char(6) | 地区所属省级的编码 |  |  |  |
| 10 | `province_name` | varchar(100) | 所属省名 |  |  |  |
| 11 | `city_code` | char(6) | 地区所属市级的编码 |  |  |  |
| 12 | `city_name` | varchar(100) | 所属地市名 |  |  |  |
| 13 | `county_code` | varchar(20) | 地区所属县级的编码 |  |  |  |
| 14 | `county_name` | varchar(100) | 所属区县名 |  |  |  |
| 15 | `parent_area_code` | varchar(20) | 上级区域编码 | MUL |  |  |
| 16 | `area_common_name` | varchar(50) | 常用名称 |  |  |  |
| 17 | `area_abbreviation` | varchar(50) | 区域简称 |  |  |  |
| 18 | `area_intro` | varchar(500) | 区域简介 |  |  |  |
| 19 | `area_url` | varchar(500) | 区域相关网站网址 |  |  |  |
| 20 | `longitude` | decimal(20,6) | 经度 |  |  |  |
| 21 | `latitude` | decimal(20,6) | 纬度 |  |  |  |
| 22 | `area_location` | varchar(500) | 区位 |  |  |  |
| 23 | `characteristic_industry` | varchar(500) | 特色产业 |  |  |  |
| 24 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 25 | `create_time` | datetime | 创建日期 |  |  |  |
| 26 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 71. 汇率信息表（`lh_dc_wealth_exchange_rate`）

- **业务主键**：`ex_type,date`
- **表说明**：该表包含理财产品募集币种相关外币的汇率历史数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) |  | PRI |  |  |
| 2 | `date` | date |  | MUL |  |  |
| 3 | `rate` | varchar(20) |  |  |  |  |
| 4 | `ex_type` | int(11) | 2: 美元-人民币3：欧元4：港元5：日元6：澳元7：英镑8：澳门元9：卢布 |  | 关联lh_dc_wealth_product表的raising_currency |  |
| 5 | `update_time` | datetime |  | MUL |  |  |

#### 72. 理财产品与机构关系表（`lh_dc_wealth_product_org_relation`）

- **业务主键**：`product_id,sub_id,org_id,org_role,effective_date,expiration_date`
- **表说明**：该表主要包含理财产品与机构的关联关系，包括母产品与发行机构，母产品与托管机构，子产品与代销机构，母产品与其他合作机构等。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `sub_id` | varchar(40) | 子产品ID |  | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 4 | `rel_type` | tinyint(4) | 关系类型(1产品与机构关系2子产品与机构关系) | MUL |  |  |
| 5 | `org_role` | tinyint(4) | 机构角色 | MUL | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='org_role'，获取字典值 |  |
| 6 | `org_id` | int(11) | 机构ID | MUL | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 7 | `effective_date` | varchar(12) | 生效日 |  |  |  |
| 8 | `expiration_date` | varchar(12) | 失效日 |  |  |  |
| 9 | `remark` | varchar(255) | 备注 |  |  |  |
| 10 | `flag` | tinyint(4) | 与业务无关字段，且不用转档 | MUL |  |  |
| 11 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 12 | `create_time` | datetime | 创建日期 |  |  |  |
| 13 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 73. 理财产品资金站岗信息表（`lh_dc_wealth_capital_guard`）

- **业务主键**：`sub_id`
- **表说明**：该表主要包含理财产品资金站岗信息。资金站岗主要是指理财产品占用投资资金，但不产生对应的理财投资收益的时间区间，通常包含认购/申购期和赎回期。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `subscription_period_yield` | decimal(12,4) | 认购/申购期收益率 |  |  |  |
| 4 | `subscribe_max_standing` | decimal(10,2) | 认购/申购时的最长站岗期限 |  |  |  |
| 5 | `subscribe_min_standing` | decimal(10,2) | 认购/申购时最短站岗期限 |  |  |  |
| 6 | `redemption_period_yield` | decimal(12,4) | 赎回到账期收益率 |  |  |  |
| 7 | `principal_arrival_date` | tinyint(4) | 投资本金到账日 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='arrival_date'，获取字典值 |  |
| 8 | `income_arrival_date` | tinyint(4) | 投资收益到账日 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='arrival_date'，获取字典值 |  |
| 9 | `redemption_min_standing` | decimal(10,2) | 赎回时最短站岗期限 |  |  |  |
| 10 | `subscribe_confirmation_date` | tinyint(4) | 申购时确认日期 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='arrival_date'，获取字典值 |  |
| 11 | `redemption_confirmation_date` | tinyint(4) | 赎回时确认日期 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='arrival_date'，获取字典值 |  |
| 12 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 13 | `create_time` | datetime | 创建日期 |  |  |  |
| 14 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 74. 产品延期情况表（`lh_dc_wealth_product_extension`）

- **业务主键**：`sub_id,end_date_origin,end_date_delay`
- **表说明**：该表主要包含理财产品子产品维度的延期情况数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `serial_number` | int(11) | 序号 |  |  |  |
| 4 | `end_date_origin` | varchar(12) | 原产品到期日 |  |  |  |
| 5 | `end_date_delay` | varchar(12) | 延期后产品到期日 |  |  |  |
| 6 | `is_allowed_redeem` | tinyint(4) | 延期前是否允许赎回(1是0否) |  |  |  |
| 7 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 8 | `create_time` | datetime | 创建日期 |  |  |  |
| 9 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 75. 母产品维度存续期情况表（`lh_dc_wealth_product_amount_total`）

- **业务主键**：`product_id,report_date`
- **表说明**：该表包含理财产品公告披露的母产品维度的存续期规模与份额数据，主要来源于季度投资管理报告。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `report_date` | date | 投资管理报告日期 |  |  |  |
| 4 | `cum_subscription_amount` | decimal(16,2) | 累计申购金额（元） |  |  |  |
| 5 | `acc_cashing_principal_amount` | decimal(16,2) | 累计兑付本金金额（元） |  |  |  |
| 6 | `acc_cashing_income_amount` | decimal(16,2) | 累计兑付收益金额（元） |  |  |  |
| 7 | `cum_subscription_shares` | decimal(16,2) | 累计申购份额（份） |  |  |  |
| 8 | `cum_redeemed_shares` | decimal(16,2) | 累计赎回份额（份） |  |  |  |
| 9 | `product_balance` | decimal(16,2) | 产品余额（元） |  |  |  |
| 10 | `total_assets` | decimal(16,2) | 资产总值 |  |  |  |
| 11 | `product_share` | decimal(16,2) | 产品份额（份） |  |  |  |
| 12 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 13 | `create_time` | datetime | 创建日期 |  |  |  |
| 14 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 15 | `end_date` | date | 季报结束日期(非对外同步字段) |  |  | 实库新增 |

#### 76. 子产品维度存续期情况表（`lh_dc_wealth_product_amount`）

- **业务主键**：`sub_id,report_date`
- **表说明**：该表包含理财产品公告披露的子产品维度的存续期规模与份额数据，主要来源于季度投资管理报告。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `report_date` | date | 投资管理报告日期 |  |  |  |
| 4 | `cum_subscription_amount` | decimal(16,2) | 累计申购金额（元） |  |  |  |
| 5 | `acc_cashing_principal_amount` | decimal(16,2) | 累计兑付本金金额（元） |  |  |  |
| 6 | `acc_cashing_income_amount` | decimal(16,2) | 累计兑付收益金额（元） |  |  |  |
| 7 | `cum_subscription_shares` | decimal(16,2) | 累计申购份额（份） |  |  |  |
| 8 | `cum_redeemed_shares` | decimal(16,2) | 累计赎回份额（份） |  |  |  |
| 9 | `product_balance` | decimal(16,2) | 产品余额（元） |  |  |  |
| 10 | `total_assets` | decimal(16,2) | 资产总值 |  |  |  |
| 11 | `product_share` | decimal(16,2) | 产品份额（份） |  |  |  |
| 12 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 13 | `create_time` | datetime | 创建日期 |  |  |  |
| 14 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 15 | `end_date` | date | 季报结束日期(非对外同步字段) |  |  |  |

#### 77. 投资经理基本信息表（`lh_dc_wealth_inv_manager_basic_info`）

- **业务主键**：`manager_id`
- **表说明**：该表主要包含投资经理的基本信息，包括投资经理的学历、从业年限、从业经历等信息。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `manager_id` | varchar(64) | 投资经理ID | MUL |  |  |
| 3 | `bank_id` | bigint(20) | 银行id | MUL | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 4 | `full_name` | varchar(64) | 姓名 |  |  |  |
| 5 | `birth` | date | 出生日期 |  |  |  |
| 6 | `institution` | varchar(100) | 现任机构 |  |  |  |
| 7 | `gender` | tinyint(4) | 性别 |  |  |  |
| 8 | `undergraduate_school` | varchar(64) | 现任投资经理本科的毕业院校 |  |  |  |
| 9 | `master_school` | varchar(64) | 现任投资经理硕士的毕业院校 |  |  |  |
| 10 | `doctor_school` | varchar(64) | 现任投资经理博士的毕业院校 |  |  |  |
| 11 | `education` | varchar(64) | 现任投资经理的学历 |  |  |  |
| 12 | `major` | varchar(64) | 专业 |  |  |  |
| 13 | `manager_start_date` | date | 任职投资经理起始日期 |  |  |  |
| 14 | `employment_start_date` | date | 从业起始日期 |  |  |  |
| 15 | `company_numbers` | int(11) | 现任投资经理的历任公司的个数 |  |  |  |
| 16 | `manager_introduction` | text | 投资经理简介 |  |  |  |
| 17 | `certificate` | varchar(64) | 证书 |  |  |  |
| 18 | `investment_strategy` | text | 投资策略 |  |  |  |
| 19 | `good_type` | varchar(64) | 擅长类型 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='good_type'，获取字典值 |  |
| 20 | `good_area` | varchar(64) | 擅长区域 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='good_area'，获取字典值 |  |
| 21 | `good_industry` | varchar(64) | 擅长行业 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='good_industry'，获取字典值 |  |
| 22 | `investment_style` | varchar(64) | 投资风格 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='investment_style'，获取字典值 |  |
| 23 | `good_variety` | varchar(64) | 擅长品种 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='good_variety'，获取字典值 |  |
| 24 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 25 | `create_time` | datetime | 创建日期 |  |  |  |
| 26 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 78. 理财产品与投资经理关联关系表（`lh_dc_wealth_product_manager_relation`）

- **业务主键**：`product_id,manager_id,start_date`
- **表说明**：该表主要包含理财产品与投资经理之间的关联关系。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `manager_id` | varchar(64) | 投资经理ID |  | 关联lh_dc_wealth_inv_manager_basic_info的manager_id，获取投资经理基本信息 |  |
| 4 | `start_date` | date | 任职起始日 |  |  |  |
| 5 | `end_date` | date | 任职终止日 |  |  |  |
| 6 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 7 | `create_time` | datetime | 创建日期 |  |  |  |
| 8 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 79. 母产品投资策略表（`lh_dc_wealth_product_strategy`）

- **业务主键**：`product_id,strategy_date,id`
- **表说明**：该表主要包含理财产品母产品维度投资策略分类数据。我们将理财产品的投资策略按照一、二、三级策略进行详细划分。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `strategy_date` | date | 策略日期 |  |  |  |
| 4 | `is_clear` | tinyint(4) | 是否有明确策略/目标 |  |  |  |
| 5 | `strategy_level_1` | varchar(20) | 一级策略 |  |  |  |
| 6 | `strategy_level_2` | varchar(20) | 二级策略 |  |  |  |
| 7 | `strategy_level_3` | varchar(20) | 三级策略 |  |  |  |
| 8 | `is_master` | tinyint(4) | 是否为主策略 |  |  |  |
| 9 | `description` | text | 策略描述 |  | 废弃 |  |
| 10 | `remarks` | text | 备注 |  |  |  |
| 11 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 12 | `create_time` | datetime | 创建日期 |  |  |  |
| 13 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 80. 母产品投资策略描述表（`lh_dc_wealth_product_strategy_description`）

- **业务主键**：`product_id,strategy_date`
- **表说明**：该表主要包含理财产品母产品维度的投资策略文字描述内容，主要来源于理财产品的产品说明书、季度投资管理报告等相关公告、文件。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 3 | `strategy_date` | date | 日期 |  |  |  |
| 4 | `description` | text | 策略描述 |  |  |  |
| 5 | `remarks` | text | 备注 |  |  |  |
| 6 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 7 | `create_time` | datetime | 创建日期 |  |  |  |
| 8 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 81. 机构基本信息表（`lh_dc_wealth_org`）

- **业务主键**：`id`
- **表说明**：该表主要包含理财产品相关发行机构、代销机构、托管机构、合作机构等相关机构的信息。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 机构id | PRI |  |  |
| 2 | `org_name` | varchar(100) | 机构全称 | MUL |  |  |
| 3 | `org_abbreviation` | varchar(100) | 机构简称 |  |  |  |
| 4 | `establish_date` | date | 成立日期 |  |  |  |
| 5 | `legal` | varchar(100) | 法定代表 |  |  |  |
| 6 | `org_type` | tinyint(4) | 机构类型(1:基金公司,2:证券公司,3:资管公司（券商系）,4:商业银行,5:信托公司,6:期货公司,7:私募基金合伙人,8:私募基金管理人,9:资管公司（保险）,10:资管公司（其他）,11:投资银行,12:理财子公司) |  |  |  |
| 7 | `bank_classification` | tinyint(4) | 银行分类（新）(1:国有行理财子,2:股份行理财子,3:城商行理财子,4:农商行理财子,5:合资行理财子,6:国有银行,7:股份制银行,8:城商行,9:农商行,10:外资银行,11:农村合作联社,12:民营银行,13:其他银行,14:平台机构,15:证券公司,16:资管机构,17:其他非银机构) |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='bank_classification'，获取字典值 |  |
| 8 | `parent_bank_id` | bigint(20) | 父级银行ID |  |  |  |
| 9 | `org_properties` | tinyint(4) | 企业性质(1:境内注册法人企业,2:境外注册法人企业,3:境内注册非法人企业,4:境外注册非法人企业) |  |  |  |
| 10 | `org_tel` | varchar(255) | 机构电话 |  |  |  |
| 11 | `reg_address` | varchar(400) | 注册地址 |  |  |  |
| 12 | `org_website` | varchar(255) | 机构网站 |  |  |  |
| 13 | `registration_province` | varchar(6) | 注册地/省 |  |  |  |
| 14 | `registration_city` | varchar(6) | 注册地/市 |  |  |  |
| 15 | `introduction` | text | 机构简介 |  |  |  |
| 16 | `wealth_management_start_date` | date | 理财业务开始日期 |  |  |  |
| 17 | `is_issue_structured_products` | tinyint(4) | 是否可以发行结构性产品(1是0否) |  |  |  |
| 18 | `wealth_management_intr` | text | 理财业务介绍 |  |  |  |
| 19 | `is_trusteeship_qualification` | tinyint(4) | 是否具备托管资质(1是0否) |  |  |  |
| 20 | `custody_development_date` | date | 托管业务开展日期 |  |  |  |
| 21 | `risk_management_info` | int(11) | 风险管理体系建设情况 |  |  |  |
| 22 | `specific_situation` | text | 具体情况 |  |  |  |
| 23 | `major_opinion_remarks` | int(11) | 重大舆情备注 |  |  |  |
| 24 | `product_code_format` | varchar(100) | 产品编码格式 |  |  |  |
| 25 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 26 | `create_time` | datetime | 创建日期 |  |  |  |
| 27 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 82. 机构资产负债表（`lh_dc_wealth_org_balance_sheet`）

- **业务主键**：`org_id,balance_sheet_date,balance_sheet_type`
- **表说明**：该表包含理财产品相关机构的资产负债表数据，主要是上市银行数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `org_id` | int(11) | 机构ID |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `balance_sheet_date` | varchar(64) | 资产负债表统计日期 |  |  |  |
| 4 | `balance_sheet_type` | int(1) | 资产负债表统计口径 |  |  |  |
| 5 | `cash_and_cash_equivalents` | decimal(20,2) | 现金及存放中央银行款项 |  |  |  |
| 6 | `deposits_with_other_financial_institutions` | decimal(20,2) | 存放同业及其他金融机构款项 |  |  |  |
| 7 | `precious_metals` | decimal(20,2) | 贵金属 |  |  |  |
| 8 | `funds_lent` | decimal(20,2) | 拆出资金 |  |  |  |
| 9 | `derivative_financial_assets` | decimal(20,2) | 衍生金融资产 |  |  |  |
| 10 | `sell_back_receivables` | decimal(20,2) | 买入返售款项 |  |  |  |
| 11 | `customer_loans_and_advances` | decimal(20,2) | 客户贷款及垫款 |  |  |  |
| 12 | `total_financial_investments` | decimal(20,2) | 金融投资-合计 |  |  |  |
| 13 | `fvtpl` | decimal(20,2) | 金融投资-以公允价值计量且其变动计入当期损益的金融投资 |  |  |  |
| 14 | `fvtoci` | decimal(20,2) | 金融投资-以公允价值计量且其变动计入其他综合收益的金融投资 |  |  |  |
| 15 | `amortized_cost` | decimal(20,2) | 金融投资-以摊余成本计量的金融投资 |  |  |  |
| 16 | `trading_financial_assets` | decimal(20,2) | 金融投资-交易性金融资产 |  |  |  |
| 17 | `debt_investments` | decimal(20,2) | 金融投资-债权投资 |  |  |  |
| 18 | `other_debt_investments` | decimal(20,2) | 金融投资-其他债权投资 |  |  |  |
| 19 | `other_equity_instrument_investments` | decimal(20,2) | 金融投资-其他权益工具投资 |  |  |  |
| 20 | `available_for_sale_financial_assets` | decimal(20,2) | 金融投资-可供出售金融资产 |  |  |  |
| 21 | `financial_investments_held_to_maturity` | decimal(20,2) | 金融投资-持有至到期投资 |  |  |  |
| 22 | `other_financial_investments` | decimal(20,2) | 金融投资-其他金融投资 |  |  |  |
| 23 | `finance_lease_receivables` | decimal(20,2) | 应收融资租赁款 |  |  |  |
| 24 | `long_term_equity_investments` | decimal(20,2) | 长期股权投资 |  |  |  |
| 25 | `investment_property` | decimal(20,2) | 投资性房地产 |  |  |  |
| 26 | `fixed_assets` | decimal(20,2) | 固定资产 |  |  |  |
| 27 | `construction_in_progress` | decimal(20,2) | 在建工程 |  |  |  |
| 28 | `right_of_use_assets` | decimal(20,2) | 使用权资产 |  |  |  |
| 29 | `intangible_assets` | decimal(20,2) | 无形资产 |  |  |  |
| 30 | `goodwill` | decimal(20,2) | 商誉 |  |  |  |
| 31 | `deferred_tax_assets` | decimal(20,2) | 递延所得税资产 |  |  |  |
| 32 | `other_assets` | decimal(20,2) | 其他资产 |  |  |  |
| 33 | `total_assets` | decimal(20,2) | 资产总计 |  |  |  |
| 34 | `borrowings_from_central_bank` | decimal(20,2) | 向中央银行借款 |  |  |  |
| 35 | `deposits_from_other_financial_institutions` | decimal(20,2) | 同业及其他金融机构存放款项 |  |  |  |
| 36 | `funds_borrowed` | decimal(20,2) | 拆入资金 |  |  |  |
| 37 | `trading_financial_liabilities` | decimal(20,2) | 交易性金融负债 |  |  |  |
| 38 | `derivative_financial_liabilities` | decimal(20,2) | 衍生金融负债 |  |  |  |
| 39 | `sell_buy_back_financial_assets` | decimal(20,2) | 卖出回购金融资产款 |  |  |  |
| 40 | `deposits_received` | decimal(20,2) | 吸收存款 |  |  |  |
| 41 | `employee_benefits_payable` | decimal(20,2) | 应付职工薪酬 |  |  |  |
| 42 | `taxes_payable` | decimal(20,2) | 应交税费 |  |  |  |
| 43 | `interest_payable` | decimal(20,2) | 应付利息 |  |  |  |
| 44 | `issued_debt_securities` | decimal(20,2) | 已发行债务凭证 |  |  |  |
| 45 | `lease_liabilities` | decimal(20,2) | 租赁负债 |  |  |  |
| 46 | `provisions` | decimal(20,2) | 预计负债 |  |  |  |
| 47 | `deferred_tax_liabilities` | decimal(20,2) | 递延所得税负债 |  |  |  |
| 48 | `other_liabilities` | decimal(20,2) | 其他负债 |  |  |  |
| 49 | `total_liabilities` | decimal(20,2) | 负债合计 |  |  |  |
| 50 | `share_capital` | decimal(20,2) | 股本 |  |  |  |
| 51 | `total_other_equity_instruments` | decimal(20,2) | 其他权益工具-合计 |  |  |  |
| 52 | `preferred_shares` | decimal(20,2) | 其他权益工具-优先股 |  |  |  |
| 53 | `perpetual_bonds` | decimal(20,2) | 其他权益工具-无固定期限债券 |  |  |  |
| 54 | `convertible_bonds_equity_component` | decimal(20,2) | 其他权益工具-可转换公司债券权益成分 |  |  |  |
| 55 | `capital_reserve` | decimal(20,2) | 资本公积 |  |  |  |
| 56 | `less_treasury_shares` | decimal(20,2) | 减：库存股 |  |  |  |
| 57 | `other_comprehensive_income` | decimal(20,2) | 其他综合收益 |  |  |  |
| 58 | `surplus_reserve` | decimal(20,2) | 盈余公积 |  |  |  |
| 59 | `general_risk_reserve` | decimal(20,2) | 一般风险准备 |  |  |  |
| 60 | `retained_earnings` | decimal(20,2) | 未分配利润 |  |  |  |
| 61 | `other_shareholders_equity` | decimal(20,2) | 其他股东权益 |  |  |  |
| 62 | `total_equity_attributable_to_shareholders_of_the_bank` | decimal(20,2) | 归属于本行股东权益合计 |  |  |  |
| 63 | `minority_interests` | decimal(20,2) | 少数股东权益 |  |  |  |
| 64 | `equity_attributable_to_ordinary_shareholders_of_minority` | decimal(20,2) | 归属于普通股少数股东的权益 |  |  |  |
| 65 | `other_equity_instruments_attributable_to_minority` | decimal(20,2) | 归属于少数股东其他权益工具 |  |  |  |
| 66 | `equity_attributable_to_holders` | decimal(20,2) | 持有者的权益 |  |  |  |
| 67 | `total_equity_attributable_to_minority` | decimal(20,2) | 归属于少数股东权益合计 |  |  |  |
| 68 | `total_shareholders_equity` | decimal(20,2) | 股东权益合计 |  |  |  |
| 69 | `total_liabilities_and_shareholders_equity` | decimal(20,2) | 负债和股东权益合计 |  |  |  |
| 70 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 71 | `create_time` | datetime | 创建时间 |  |  |  |
| 72 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 83. 机构利润表（`lh_dc_wealth_org_income_statement`）

- **业务主键**：`org_id,income_statement_date,income_statement_type`
- **表说明**：该表包含理财产品相关机构的利润表数据，主要是上市银行数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `org_id` | int(11) | 机构ID |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `income_statement_date` | varchar(64) | 利润表统计日期 |  |  |  |
| 4 | `income_statement_type` | int(1) | 利润表统计口径 |  |  |  |
| 5 | `total_operating_revenue` | decimal(20,2) | 营业总收入 |  |  |  |
| 6 | `net_interest_income` | decimal(20,2) | 利息净收入 |  |  |  |
| 7 | `interest_income` | decimal(20,2) | 利息收入 |  |  |  |
| 8 | `interest_expense` | decimal(20,2) | 利息支出 |  |  |  |
| 9 | `net_fee_and_commission_income` | decimal(20,2) | 手续费及佣金净收入 |  |  |  |
| 10 | `fee_and_commission_income` | decimal(20,2) | 手续费及佣金收入 |  |  |  |
| 11 | `fee_and_commission_expense` | decimal(20,2) | 手续费及佣金支出 |  |  |  |
| 12 | `total_investment_income` | decimal(20,2) | 投资收益-合计 |  |  |  |
| 13 | `investment_income_from_associates_and_joint_ventures` | decimal(20,2) | 投资收益-对联营及合营企业的投资收益 |  |  |  |
| 14 | `investment_income_from_amortized_asset_derecognition` | decimal(20,2) | 投资收益-以摊余成本计量的金融资产终止确认产生的收益 |  |  |  |
| 15 | `gains_or_losses_from_fair_value_changes` | decimal(20,2) | 公允价值变动损益 |  |  |  |
| 16 | `exchange_gains` | decimal(20,2) | 汇兑收益 |  |  |  |
| 17 | `net_hedging_gains` | decimal(20,2) | 净敞口套期收益 |  |  |  |
| 18 | `other_operating_gains_or_losses` | decimal(20,2) | 其他业务损益 |  |  |  |
| 19 | `gains_or_losses_from_disposal_of_assets` | decimal(20,2) | 资产处置损益 |  |  |  |
| 20 | `other_income` | decimal(20,2) | 其他收益 |  |  |  |
| 21 | `other_special_income` | decimal(20,2) | 其他特殊收入 |  |  |  |
| 22 | `total_operating_expenses` | decimal(20,2) | 营业总支出 |  |  |  |
| 23 | `taxes_and_surcharges` | decimal(20,2) | 税金及附加 |  |  |  |
| 24 | `business_and_management_expenses` | decimal(20,2) | 业务及管理费 |  |  |  |
| 25 | `credit_impairment_losses` | decimal(20,2) | 信用减值损失 |  |  |  |
| 26 | `asset_impairment_losses` | decimal(20,2) | 资产减值损失 |  |  |  |
| 27 | `other_operating_costs` | decimal(20,2) | 其他业务成本 |  |  |  |
| 28 | `other_special_expenses` | decimal(20,2) | 其他特殊支出 |  |  |  |
| 29 | `operating_profit` | decimal(20,2) | 营业利润 |  |  |  |
| 30 | `non_operating_income` | decimal(20,2) | 营业外收入 |  |  |  |
| 31 | `non_operating_expenses` | decimal(20,2) | 营业外支出 |  |  |  |
| 32 | `other_gains_or_losses_affecting_total_profit` | decimal(20,2) | 其他影响利润总额的损益 |  |  |  |
| 33 | `total_profit` | decimal(20,2) | 利润总额 |  |  |  |
| 34 | `income_tax_expense` | decimal(20,2) | 所得税费用 |  |  |  |
| 35 | `other_gains_or_losses_affecting_net_profit` | decimal(20,2) | 其他影响净利润的损益 |  |  |  |
| 36 | `net_profit` | decimal(20,2) | 净利润 |  |  |  |
| 37 | `classification_by_operational_continuity` | varchar(100) | 按经营持续性分类 |  |  |  |
| 38 | `net_profit_parent_company_shareholders` | decimal(20,2) | 母公司股东的净利润 |  |  |  |
| 39 | `minority_interests_profit_or_loss` | decimal(20,2) | 少数股东损益 |  |  |  |
| 40 | `other_comprehensive_income_net_of_tax` | decimal(20,2) | 其他综合收益税后净额 |  |  |  |
| 41 | `other_comprehensive_income_parent_company_shareholders` | decimal(20,2) | 归属母公司股东的其他综合收益的税后净额 |  |  |  |
| 42 | `other_comprehensive_income_not_profit_or_loss` | decimal(20,2) | 不能重分类进损益的其他综合收益 |  |  |  |
| 43 | `other_comprehensive_income_profit_or_loss` | decimal(20,2) | 将重分类进损益的其他综合收益 |  |  |  |
| 44 | `other_comprehensive_income_under_equity_to_profit_or_loss` | decimal(20,2) | 权益法下可转损益的其他综合收益 |  |  |  |
| 45 | `foreign_currency_translation_differences` | decimal(20,2) | 外币财务报表折算差额 |  |  |  |
| 46 | `other_comprehensive_income_minority_shareholders` | decimal(20,2) | 归属少数股东的其他综合收益的税后净额 |  |  |  |
| 47 | `total_comprehensive_income` | decimal(20,2) | 综合收益总额 |  |  |  |
| 48 | `comprehensive_income_attributable_to_shareholders_of_the_bank` | decimal(20,2) | 归属于本行股东的综合收益 |  |  |  |
| 49 | `comprehensive_income_attributable_to_minority_shareholders` | decimal(20,2) | 归属于少数股东的综合收益 |  |  |  |
| 50 | `earnings_per_share_rmb` | decimal(20,2) | 每股收益(人民币元) |  |  |  |
| 51 | `basic_earnings_per_share` | decimal(20,2) | (一)基本每股收益 |  |  |  |
| 52 | `diluted_earnings_per_share` | decimal(20,2) | (二)稀释每股收益 |  |  |  |
| 53 | `changes_of_available_for_sale_financial_assets` | decimal(20,2) | 可供出售金融资产公允价值变动收益 |  |  |  |
| 54 | `cash_flow_hedging_reserve` | decimal(20,2) | 现金流量套期储备 |  |  |  |
| 55 | `insurance_business_expenses` | decimal(20,2) | 保险业务支出 |  |  |  |
| 56 | `insurance_business_revenue` | decimal(20,2) | 保险业务收入 |  |  |  |
| 57 | `vald` | tinyint(4) | 是否有效 |  |  | xlsx有·实库无 |
| 58 | `create_time` | datetime | 创建时间 |  |  |  |
| 59 | `update_time` | datetime | 更新时间 | MUL |  |  |
| 57 | `valid` | tinyint(4) | 是否有效 |  |  | 实库新增 |

#### 84. 机构现金流量表（`lh_dc_wealth_org_cash_flow_statement`）

- **业务主键**：`org_id,cash_flow_statement_date,cash_flow_statement_type`
- **表说明**：该表包含理财产品相关机构的现金流量表数据，主要是上市银行数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `org_id` | int(11) | 机构ID |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `cash_flow_statement_date` | varchar(64) | 现金流量表统计日期 |  |  |  |
| 4 | `cash_flow_statement_type` | int(1) | 现金流量表统计口径 |  |  |  |
| 5 | `cash_flows_from_operating_activities` | decimal(20,2) | 经营活动产生的现金流量 |  |  |  |
| 6 | `net_increase_in_deposits_and_placements` | decimal(20,2) | 吸收存款和同业及其他金融机构存放款项净增加额 |  |  |  |
| 7 | `net_increase_in_borrowings` | decimal(20,2) | 向中央银行借款净增加额 |  |  |  |
| 8 | `net_increase_in_funds_borrowed` | decimal(20,2) | 拆入资金净增加额 |  |  |  |
| 9 | `net_decrease_in_funds_lent` | decimal(20,2) | 拆出资金净减少额 |  |  |  |
| 10 | `net_increase_in_sell_buy_back_financial_assets` | decimal(20,2) | 卖出回购金融资产款净增加额 |  |  |  |
| 11 | `net_increase_in_issued_certificates_of_deposit` | decimal(20,2) | 已发行存款证净增加额 |  |  |  |
| 12 | `net_decrease_in_buy_sell_back_financial_assets` | decimal(20,2) | 买入返售金融资产净减少额 |  |  |  |
| 13 | `net_decrease_in_financial_assets_held_for_trading` | decimal(20,2) | 为交易目的而持有的金融资产净减少额 |  |  |  |
| 14 | `net_decrease_in_placements_with_financial_institutions` | decimal(20,2) | 存放中央银行和同业及其他金融机构款项净减少额 |  |  |  |
| 15 | `recovery_of_loans_written_off_in_previous_years` | decimal(20,2) | 收回的已于以前年度核销的贷款 |  |  |  |
| 16 | `cash_received_from_interest_fees_and_commissions` | decimal(20,2) | 收取利息、手续费及佣金的现金 |  |  |  |
| 17 | `cash_received_from_other_operating_activities` | decimal(20,2) | 收到其他与经营活动有关的现金 |  |  |  |
| 18 | `total_cash_inflows_from_operating_activities` | decimal(20,2) | 经营活动现金流入小计 |  |  |  |
| 19 | `net_increase_in_placements_with_other_financial_institutions` | decimal(20,2) | 存放中央银行和同业款项净增加额 |  |  |  |
| 20 | `net_increase_in_financial_assets_at_fvtpl` | decimal(20,2) | 以公允价值计量且其变动计入当期损益的金融资产净增加额 |  |  |  |
| 21 | `net_increase_in_buy_sell_back_financial_assets` | decimal(20,2) | 买入返售金融资产净增加额 |  |  |  |
| 22 | `net_increase_in_loans_and_advances` | decimal(20,2) | 发放贷款及垫款净增加额 |  |  |  |
| 23 | `net_increase_in_finance_leases` | decimal(20,2) | 融资租赁的净增加额 |  |  |  |
| 24 | `net_decrease_in_borrowings_from_central_bank` | decimal(20,2) | 向中央银行借款净减少额 |  |  |  |
| 25 | `net_decrease_in_placements_from_other_financial_institutions` | decimal(20,2) | 同业存放款项净减少额 |  |  |  |
| 26 | `net_increase_in_funds_lent` | decimal(20,2) | 拆出资金净增加额 |  |  |  |
| 27 | `net_decrease_in_funds_borrowed` | decimal(20,2) | 拆入资金净减少额 |  |  |  |
| 28 | `net_decrease_in_trading_financial_liabilities` | decimal(20,2) | 交易性金融负债净减少额 |  |  |  |
| 29 | `net_decrease_in_sell_buy_back_financial_assets` | decimal(20,2) | 卖出回购金融资产款净减少额 |  |  |  |
| 30 | `cash_paid_for_interest_fees_and_commissions` | decimal(20,2) | 支付利息、手续费及佣金的现金 |  |  |  |
| 31 | `cash_paid_to_and_for_employees` | decimal(20,2) | 支付给职工以及为职工支付的现金 |  |  |  |
| 32 | `cash_paid_for_taxes` | decimal(20,2) | 支付的各项税费 |  |  |  |
| 33 | `cash_paid_for_other_operating_activities` | decimal(20,2) | 支付其他与经营活动有关的现金 |  |  |  |
| 34 | `total_cash_outflows_from_operating_activities` | decimal(20,2) | 经营活动现金流出小计 |  |  |  |
| 35 | `net_cash_flows_from_operating_activities` | decimal(20,2) | 经营活动产生的现金流量净额 |  |  |  |
| 36 | `cash_flows_from_investing_activities` | decimal(20,2) | 投资活动产生的现金流量 |  |  |  |
| 37 | `cash_received_from_recovery_of_investments` | decimal(20,2) | 收回投资收到的现金 |  |  |  |
| 38 | `net_cash_received_from_investment_income` | decimal(20,2) | 取得投资收益收到的现金净额 |  |  |  |
| 39 | `cash_received_from_disposal_of_fixed_assets_and_other_assets` | decimal(20,2) | 处置固定资产和其他资产所收到的现金 |  |  |  |
| 40 | `cash_received_from_disposal_of_associates` | decimal(20,2) | 处置联营企业收到的现金 |  |  |  |
| 41 | `cash_received_from_other_investing_activities` | decimal(20,2) | 收到其他与投资活动有关的现金 |  |  |  |
| 42 | `total_cash_inflows_from_investing_activities` | decimal(20,2) | 投资活动现金流入小计 |  |  |  |
| 43 | `cash_paid_for_investments` | decimal(20,2) | 投资支付的现金 |  |  |  |
| 44 | `cash_paid_for_acquisition_of_fixed_assets_and_other_assets` | decimal(20,2) | 购建固定资产和其他资产支付的现金 |  |  |  |
| 45 | `cash_paid_for_subsidiaries_associates_joint_ventures` | decimal(20,2) | 取得子公司、联营及合营企业支付的现金 |  |  |  |
| 46 | `cash_paid_for_other_investing_activities` | decimal(20,2) | 支付其他与投资活动有关的现金 |  |  |  |
| 47 | `total_cash_outflows_from_investing_activities` | decimal(20,2) | 投资活动现金流出小计 |  |  |  |
| 48 | `net_cash_flows_used_in_investing_activities` | decimal(20,2) | 投资活动使用的现金流量净额 |  |  |  |
| 49 | `cash_flows_from_financing_activities` | decimal(20,2) | 筹资活动产生的现金流量 |  |  |  |
| 50 | `cash_received_from_issuance_of_other_equity_instruments` | decimal(20,2) | 发行其他权益工具收到的现金 |  |  |  |
| 51 | `cash_received_from_issuance_of_debt_securities` | decimal(20,2) | 发行债务凭证收到的现金 |  |  |  |
| 52 | `cash_received_from_investment_by_subsidiaries` | decimal(20,2) | 子公司吸收投资收到的现金 |  |  |  |
| 53 | `cash_received_from_other_financing_activities` | decimal(20,2) | 收到其他和筹资活动有关的现金 |  |  |  |
| 54 | `total_cash_inflows_from_financing_activities` | decimal(20,2) | 筹资活动现金流入小计 |  |  |  |
| 55 | `cash_paid_for_repayment_of_debt_securities` | decimal(20,2) | 偿还债务凭证支付的现金 |  |  |  |
| 56 | `cash_paid_for_interest_on_debt_securities` | decimal(20,2) | 偿还债务凭证利息支付的现金 |  |  |  |
| 57 | `cash_paid_for_dividends_or_profit_distribution` | decimal(20,2) | 分配股利或利润支付的现金 |  |  |  |
| 58 | `cash_paid_for_lease_liabilities_principal_and_interest` | decimal(20,2) | 偿还租赁负债本金和利息支付的现金 |  |  |  |
| 59 | `cash_paid_for_other_financing_activities` | decimal(20,2) | 支付其他与筹资活动有关的现金 |  |  |  |
| 60 | `total_cash_outflows_from_financing_activities` | decimal(20,2) | 筹资活动现金流出小计 |  |  |  |
| 61 | `net_cash_flows_from_financing_activities` | decimal(20,2) | 筹资活动产生的现金流量净额 |  |  |  |
| 62 | `effect_of_exchange_rate_changes_on_cash_and_cash_equivalents` | decimal(20,2) | 汇率变动对现金及现金等价物的影响 |  |  |  |
| 63 | `net_decrease_increase_in_cash_and_cash_equivalents` | decimal(20,2) | 现金及现金等价物净(减少)/增加额 |  |  |  |
| 64 | `cash_and_cash_equivalents_at_beginning_of_year` | decimal(20,2) | 年初现金及现金等价物余额 |  |  |  |
| 65 | `cash_and_cash_equivalents_at_end_of_year` | decimal(20,2) | 年末现金及现金等价物余额 |  |  |  |
| 66 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 67 | `create_time` | datetime | 创建时间 |  |  |  |
| 68 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 85. 机构财务指标表（`lh_dc_wealth_org_finance_indicators`）

- **业务主键**：`org_id,financial_date`
- **表说明**：该表包含理财产品相关机构的财务指标数据，主要是上市银行数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `org_id` | int(11) | 银行ID |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `financial_date` | datetime | 财务指标日期 |  |  |  |
| 4 | `registered_capital` | decimal(13,2) | 注册资本（亿元) |  |  |  |
| 5 | `capital_adequacy_ratio` | decimal(5,2) | 资本充足率（%） |  |  |  |
| 6 | `non_performing_loan_ratio` | decimal(5,2) | 不良贷款率（%） |  |  |  |
| 7 | `provision_coverage_ratio` | decimal(8,2) | 拨备覆盖率（%） |  |  |  |
| 8 | `liquidity_coverage_ratio` | decimal(5,2) | 流动性覆盖率（%） |  |  |  |
| 9 | `total_capital` | decimal(8,2) | 资产规模 （亿元) |  |  |  |
| 10 | `total_liability` | decimal(8,2) | 总负债（亿元) |  |  |  |
| 11 | `owner_equity` | decimal(8,2) | 所有者权益（亿元) |  |  |  |
| 12 | `operating_income` | decimal(8,2) | 营业收入（亿元) |  |  |  |
| 13 | `operating_profit` | decimal(8,2) | 营业利润（亿元) |  |  |  |
| 14 | `net_profit` | decimal(8,2) | 净利润（亿元) |  |  |  |
| 15 | `audit_accounting_firms` | varchar(200) | 审计会计师事务所 |  |  |  |
| 16 | `audit_opinion` | varchar(200) | 审计意见 |  |  |  |
| 17 | `valid` | tinyint(4) | 是否有效(1有效,0无效) |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |
| 19 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 86. 机构理财业务指标表（`lh_dc_wealth_org_custody_indicators`）

- **业务主键**：`org_id,report_date`
- **表说明**：该表包含理财产品发行机构开展理财业务的相关情况数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `org_id` | int(11) | 银行ID |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `report_date` | datetime | 理财托管业务时间 |  |  |  |
| 4 | `financial_business_income` | decimal(13,2) | 理财业务收入（亿元） |  |  |  |
| 5 | `issue_amount` | decimal(8,2) | 理财产品发行规模（亿元） |  |  |  |
| 6 | `duration_amount` | decimal(8,2) | 理财产品存续期规模（亿元） |  |  |  |
| 7 | `issue_number` | int(11) | 发行理财产品数量（支） |  |  |  |
| 8 | `non_breakeven_issue_number` | int(11) | 非保本理财产品数量（支） |  |  |  |
| 9 | `non_breakeven_issue_amount` | decimal(8,2) | 非保本理财产品规模 |  |  |  |
| 10 | `net_worth_issue_number` | int(11) | 净值型理财产品数量（支） |  |  |  |
| 11 | `net_worth_proportion` | decimal(5,2) | 净值型产品占比（%） |  |  |  |
| 12 | `net_worth_issue_amount` | decimal(8,2) | 净值型产品规模 |  |  |  |
| 13 | `rmb_issue_number` | int(11) | 人民币理财产品数量（支） |  |  |  |
| 14 | `foreign_issue_number` | int(11) | 外币理财产品数量（支） |  |  |  |
| 15 | `breakeven_survival_amount` | decimal(8,2) | 存续产品金额（亿元） |  |  |  |
| 16 | `survival_number` | int(11) | 存续产品数量（支） |  |  |  |
| 17 | `survival_amount` | decimal(8,2) | 在售产品金额（亿元） |  |  |  |
| 18 | `on_sale_amount` | decimal(8,2) | 保本理财产品规模 |  |  |  |
| 19 | `on_sale_number` | int(11) | 在售产品数量（支） |  |  |  |
| 20 | `pre_sale_amount` | decimal(8,2) | 预售产品金额（亿元） |  |  |  |
| 21 | `pre_sale_number` | int(11) | 预售产品数量（支） |  |  |  |
| 22 | `commission_amount` | decimal(8,2) | 代销产品金额（亿元） |  |  |  |
| 23 | `commission_number` | int(11) | 代销产品数量（支） |  |  |  |
| 24 | `custody_business_amount` | decimal(8,2) | 托管业务规模（亿元） |  |  |  |
| 25 | `custody_business_income` | decimal(8,2) | 托管业务收入（亿元） |  |  |  |
| 26 | `net_worth_survival_number` | int(11) | 净值型理财产品存续数量（支） |  |  |  |
| 27 | `net_worth_survival_amount` | decimal(8,2) | 净值型理财产品存续规模（亿元） |  |  |  |
| 28 | `net_worth_survival_proportion` | decimal(5,2) | 净值型理财产品存续规模占比（%） |  |  |  |
| 29 | `payment_number` | int(11) | 理财产品兑付数量（支） |  |  |  |
| 30 | `payment_amount` | decimal(8,2) | 理财产品兑付规模（亿元） |  |  |  |
| 31 | `net_worth_payment_number` | int(11) | 净值型理财产品兑付数量（支） |  |  |  |
| 32 | `net_worth_payment_amount` | decimal(8,2) | 净值型理财产品兑付规模（亿元） |  |  |  |
| 33 | `valid` | tinyint(4) | 是否有效(1有效,0无效) |  |  |  |
| 34 | `create_time` | datetime | 创建日期 |  |  |  |
| 35 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 87. 机构理财发行情况表（`lh_dc_wealth_org_financial_issue`）

- **业务主键**：`org_id,issuance_date`
- **表说明**：该表包含发行机构理财产品发行情况数据，主要来源于发行机构的理财业务报告，通常每半年披露一次。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `org_id` | int(11) | 银行id |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `issuance_date` | datetime | 日期 |  |  |  |
| 4 | `financial_count` | int(11) | 理财产品发行数量 |  |  |  |
| 5 | `financial_amount` | decimal(16,2) | 理财产品发行金额 |  |  |  |
| 6 | `pub_num` | int(11) | 公募产品发行数量 |  |  |  |
| 7 | `pub_num_ratio` | decimal(16,2) | 公募产品发行数量占比（%） |  |  |  |
| 8 | `pri_num` | int(11) | 私募产品发行数量 |  |  |  |
| 9 | `pri_num_ratio` | decimal(16,2) | 私募产品发行数量占比（%） |  |  |  |
| 10 | `pub_amount` | decimal(16,2) | 公募产品发行金额 |  |  |  |
| 11 | `pub_amount_ratio` | decimal(16,2) | 公募产品发行金额占比（%） |  |  |  |
| 12 | `pri_amount` | decimal(16,2) | 私募产品发行金额 |  |  |  |
| 13 | `pri_amount_ratio` | decimal(16,2) | 私募产品发行金额占比（%） |  |  |  |
| 14 | `fixed_num` | int(11) | 固定收益类产品发行数量 |  |  |  |
| 15 | `fixed_num_ratio` | decimal(16,2) | 固定收益类产品发行数量占比（%） |  |  |  |
| 16 | `equity_num` | int(11) | 权益类产品发行数量 |  |  |  |
| 17 | `equity_num_ratio` | decimal(16,2) | 权益类产品发行数量占比（%） |  |  |  |
| 18 | `mix_num` | int(11) | 混合类产品发行数量 |  |  |  |
| 19 | `mix_num_ratio` | decimal(16,2) | 混合类产品发行数量占比（%） |  |  |  |
| 20 | `com_num` | int(11) | 商品及金融衍生品类产品发行数量 |  |  |  |
| 21 | `com_num_ratio` | decimal(16,2) | 商品及金融衍生品类产品发行数量占比（%） |  |  |  |
| 22 | `fixed_amount` | decimal(16,2) | 固定收益类产品发行金额 |  |  |  |
| 23 | `fixed_amount_ratio` | decimal(16,2) | 固定收益类产品发行金额占比（%） |  |  |  |
| 24 | `equity_amount` | decimal(16,2) | 权益类产品发行金额 |  |  |  |
| 25 | `equity_amount_ratio` | decimal(16,2) | 权益类产品发行金额占比（%） |  |  |  |
| 26 | `mix_amount` | decimal(16,2) | 混合类产品发行金额 |  |  |  |
| 27 | `mix_amount_ratio` | decimal(16,2) | 混合类产品发行金额占比（%） |  |  |  |
| 28 | `com_amount` | decimal(16,2) | 商品及金融衍生品类产品发行金额 |  |  |  |
| 29 | `com_amount_ratio` | decimal(16,2) | 商品及金融衍生品类产品发行金额占比（%） |  |  |  |
| 30 | `valid` | tinyint(4) | 是否有效(1有效,0无效) |  |  |  |
| 31 | `create_time` | datetime | 创建日期 |  |  |  |
| 32 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 88. 机构理财存续情况表（`lh_dc_wealth_org_financial_existence`）

- **业务主键**：`org_id,existence_date`
- **表说明**：该表包含发行机构理财产品存续情况数据，主要来源于发行机构的理财业务报告，通常每半年披露一次。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `org_id` | int(11) | 银行id |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `existence_date` | datetime | 日期 |  |  |  |
| 4 | `financial_count` | int(11) | 理财产品存续数量 |  |  |  |
| 5 | `financial_amount` | decimal(16,2) | 理财产品存续金额 |  |  |  |
| 6 | `pub_num` | int(11) | 公募产品存续数量 |  |  |  |
| 7 | `pub_num_ratio` | decimal(16,2) | 公募产品存续数量占比（%） |  |  |  |
| 8 | `pri_num` | int(11) | 私募产品存续数量 |  |  |  |
| 9 | `pri_num_ratio` | decimal(16,2) | 私募产品存续数量占比（%） |  |  |  |
| 10 | `pub_amount` | decimal(16,2) | 公募产品存续金额 |  |  |  |
| 11 | `pub_amount_ratio` | decimal(16,2) | 公募产品存续金额占比（%） |  |  |  |
| 12 | `pri_amount` | decimal(16,2) | 私募产品存续金额 |  |  |  |
| 13 | `pri_amount_ratio` | decimal(16,2) | 私募产品存续金额占比（%） |  |  |  |
| 14 | `fixed_num` | int(11) | 固定收益类产品存续数量 |  |  |  |
| 15 | `fixed_num_ratio` | decimal(16,2) | 固定收益类产品存续数量占比（%） |  |  |  |
| 16 | `equity_num` | int(11) | 权益类产品存续数量 |  |  |  |
| 17 | `equity_num_ratio` | decimal(16,2) | 权益类产品存续数量占比（%） |  |  |  |
| 18 | `mix_num` | int(11) | 混合类产品存续数量 |  |  |  |
| 19 | `mix_num_ratio` | decimal(16,2) | 混合类产品存续数量占比（%） |  |  |  |
| 20 | `com_num` | int(11) | 商品及金融衍生品类产品存续数量 |  |  |  |
| 21 | `com_num_ratio` | decimal(16,2) | 商品及金融衍生品类产品存续数量占比（%） |  |  |  |
| 22 | `fixed_amount` | decimal(16,2) | 固定收益类产品存续金额 |  |  |  |
| 23 | `fixed_amount_ratio` | decimal(16,2) | 固定收益类产品存续金额占比（%） |  |  |  |
| 24 | `equity_amount` | decimal(16,2) | 权益类产品存续金额 |  |  |  |
| 25 | `equity_amount_ratio` | decimal(16,2) | 权益类产品存续金额占比（%） |  |  |  |
| 26 | `mix_amount` | decimal(16,2) | 混合类产品存续金额 |  |  |  |
| 27 | `mix_amount_ratio` | decimal(16,2) | 混合类产品存续金额占比（%） |  |  |  |
| 28 | `com_amount` | decimal(16,2) | 商品及金融衍生品类产品存续金额 |  |  |  |
| 29 | `com_amount_ratio` | decimal(16,2) | 商品及金融衍生品类产品存续金额占比（%） |  |  |  |
| 30 | `valid` | tinyint(4) | 是否有效(1有效,0无效) |  |  |  |
| 31 | `create_time` | datetime | 创建日期 |  |  |  |
| 32 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 89. 机构理财到期情况表（`lh_dc_wealth_org_financial_expire`）

- **业务主键**：`org_id,expire_date`
- **表说明**：该表包含发行机构理财产品到期情况数据，主要来源于发行机构的理财业务报告，通常每半年披露一次。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `org_id` | int(11) | 银行id |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `expire_date` | datetime | 日期 |  |  |  |
| 4 | `financial_count` | int(11) | 理财产品到期数量 |  |  |  |
| 5 | `financial_amount` | decimal(16,2) | 理财产品到期金额 |  |  |  |
| 6 | `pub_num` | int(11) | 公募产品到期数量 |  |  |  |
| 7 | `pub_num_ratio` | decimal(16,2) | 公募产品到期数量占比（%） |  |  |  |
| 8 | `pri_num` | int(11) | 私募产品到期数量 |  |  |  |
| 9 | `pri_num_ratio` | decimal(16,2) | 私募产品到期数量占比（%） |  |  |  |
| 10 | `pub_amount` | decimal(16,2) | 公募产品到期金额 |  |  |  |
| 11 | `pub_amount_ratio` | decimal(16,2) | 公募产品到期金额占比（%） |  |  |  |
| 12 | `pri_amount` | decimal(16,2) | 私募产品到期金额 |  |  |  |
| 13 | `pri_amount_ratio` | decimal(16,2) | 私募产品到期金额占比（%） |  |  |  |
| 14 | `fixed_num` | int(11) | 固定收益类产品到期数量 |  |  |  |
| 15 | `fixed_num_ratio` | decimal(16,2) | 固定收益类产品到期数量占比（%） |  |  |  |
| 16 | `equity_num` | int(11) | 权益类产品到期数量 |  |  |  |
| 17 | `equity_num_ratio` | decimal(16,2) | 权益类产品到期数量占比（%） |  |  |  |
| 18 | `mix_num` | int(11) | 混合类产品到期数量 |  |  |  |
| 19 | `mix_num_ratio` | decimal(16,2) | 混合类产品到期数量占比（%） |  |  |  |
| 20 | `com_num` | int(11) | 商品及金融衍生品类产品到期数量 |  |  |  |
| 21 | `com_num_ratio` | decimal(16,2) | 商品及金融衍生品类产品到期数量占比（%） |  |  |  |
| 22 | `fixed_amount` | decimal(16,2) | 固定收益类产品到期金额 |  |  |  |
| 23 | `fixed_amount_ratio` | decimal(16,2) | 固定收益类产品到期金额占比（%） |  |  |  |
| 24 | `equity_amount` | decimal(16,2) | 权益类产品到期金额 |  |  |  |
| 25 | `equity_amount_ratio` | decimal(16,2) | 权益类产品到期金额占比（%） |  |  |  |
| 26 | `mix_amount` | decimal(16,2) | 混合类产品到期金额 |  |  |  |
| 27 | `mix_amount_ratio` | decimal(16,2) | 混合类产品到期金额占比（%） |  |  |  |
| 28 | `com_amount` | decimal(16,2) | 商品及金融衍生品类产品到期金额 |  |  |  |
| 29 | `com_amount_ratio` | decimal(16,2) | 商品及金融衍生品类产品到期金额占比（%） |  |  |  |
| 30 | `valid` | tinyint(4) | 是否有效(1有效,0无效) |  |  |  |
| 31 | `create_time` | datetime | 创建日期 |  |  |  |
| 32 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 90. 机构理财投资情况(直接投资)表（`lh_dc_wealth_org_financial_invest_asset_direct`）

- **业务主键**：`org_id,asset_date,asset_category`
- **表说明**：该表包含发行机构理财产品投资情况（直接投资）数据，主要来源于发行机构的理财业务报告，通常每半年披露一次。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `org_id` | int(11) | 银行id |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `asset_date` | datetime | 日期 |  |  |  |
| 4 | `asset_category` | varchar(255) | 资产种类 |  |  |  |
| 5 | `invest_amount` | decimal(16,2) | 投资金额 |  |  |  |
| 6 | `invest_amount_proportion` | decimal(16,2) | 投资金额占比 |  |  |  |
| 7 | `valid` | tinyint(4) | 是否有效(1有效,0无效) |  |  |  |
| 8 | `create_time` | datetime | 创建日期 |  |  |  |
| 9 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 91. 机构理财投资情况(穿透底层)表（`lh_dc_wealth_org_financial_invest_asset`）

- **业务主键**：`org_id,asset_date,asset_category`
- **表说明**：该表包含发行机构理财产品投资情况（穿透底层）数据，主要来源于发行机构的理财业务报告，通常每半年披露一次。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `org_id` | int(11) | 银行id |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 3 | `asset_date` | datetime | 日期 |  |  |  |
| 4 | `asset_category` | varchar(255) | 资产种类 |  |  |  |
| 5 | `invest_amount` | decimal(16,2) | 投资金额 |  |  |  |
| 6 | `invest_amount_proportion` | decimal(16,2) | 投资金额占比 |  |  |  |
| 7 | `valid` | tinyint(4) | 是否有效(1有效,0无效) |  |  |  |
| 8 | `create_time` | datetime | 创建日期 |  |  |  |
| 9 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 92. 理财产品相关附件表（`lh_dc_wealth_underlying_attachment`）

- **业务主键**：`sub_id,file_name,release_date,attachment_type,attachment_url`
- **表说明**：该表包含理财产品全生命周期披露的所有文件、公告等相关材料，包括产品说明书、成立公告、费率调整公告、投资管理报告、分红公告、兑付公告等。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `file_name` | varchar(255) | 文件名称 |  |  |  |
| 4 | `extension_name` | varchar(40) | 文件后缀名 |  |  |  |
| 5 | `release_date` | date | 发布日期 |  |  |  |
| 6 | `attachment_type` | int(11) | 附件类型 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='attachment_type'，获取字典值 |  |
| 7 | `attachment_url` | varchar(255) | 附件地址 |  |  |  |
| 8 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） | MUL |  |  |
| 9 | `create_time` | datetime | 创建日期 |  |  |  |
| 10 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 6 | `publish_date` | date | 披露日期 |  |  | 实库新增 |
| 7 | `crawl_date` | date | 数据获取日期 |  |  | 实库新增 |

#### 93. 母产品相关说明文字内容表（`lh_dc_wealth_product_text_content`）

- **业务主键**：`product_id,data_type,release_date`
- **表说明**：该表主要包含理财产品母产品维度的说明书、公告等信息中的对于“投资标的说明”、“其他投资限制”等相关数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI | 关联lh_dc_wealth_product的product_id，获取产品信息 |  |
| 2 | `product_id` | varchar(40) | 产品ID | MUL |  |  |
| 3 | `data_type` | int(11) | 数据项/数据类型id |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='data_type'，获取字典值 |  |
| 4 | `md5` | varchar(40) | md5 |  |  |  |
| 5 | `release_date` | date | 数据发布日期 |  |  |  |
| 6 | `data_content` | text | 数据内容 |  |  |  |
| 7 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 8 | `create_time` | datetime | 创建日期 |  |  |  |
| 9 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 94. 子产品相关说明文字内容表（`lh_dc_wealth_sub_text_content`）

- **业务主键**：`sub_id,data_type,release_date`
- **表说明**：该表主要包含理财产品子产品维度的说明书、公告等信息中的对于“费用说明”、“申购赎回说明”、“收益说明”、“业绩比较基准说明”、“提前终止条件”等相关数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |  |
| 3 | `md5` | varchar(40) | md5 |  |  |  |
| 4 | `data_type` | int(11) | 数据项/数据类型id |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='data_type'，获取字典值 |  |
| 5 | `release_date` | date | 数据发布日期 |  |  |  |
| 6 | `data_content` | text | 数据内容 |  |  |  |
| 7 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 8 | `create_time` | datetime | 创建日期 |  |  |  |
| 9 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 95. 机构统计基本信息（`lh_dc_wealth_basic_info_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下产品的数量、规模、破净数量、破净规模统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `product_quantity` | int(11) | 产品数量 |  |  |  |
| 9 | `product_scale` | decimal(28,8) | 产品规模 |  |  |  |
| 10 | `number_of_products_with_net_value` | int(11) | 有净值的产品数量 |  |  |  |
| 11 | `scale_of_products_with_net_value` | decimal(28,8) | 有净值的产品规模 |  |  |  |
| 12 | `number_of_products_below_net` | int(11) | 破净产品数量 |  |  |  |
| 13 | `proportion_of_products_below_net` | decimal(28,8) | 破净产品数量占比 |  |  |  |
| 14 | `scale_of_products_below_net` | decimal(28,8) | 破净产品规模 |  |  |  |
| 15 | `proportion_of_scale_of_products_below_net` | decimal(28,8) | 破净产品规模占比 |  |  |  |
| 16 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 17 | `create_time` | datetime | 创建日期 |  |  |  |
| 18 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 96. 理财产品达基下限统计表（`lh_dc_wealth_compliance_beyond_lower_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下达到业绩基准下限产品的数量、规模占比统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_compliance_beyond_lower_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) |  | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `one_month_quantity_ratio` | decimal(20,8) | 近一个月产品达基下限数量占比 |  |  |  |
| 9 | `three_months_quantity_ratio` | decimal(20,8) | 近三个月产品达基下限数量占比 |  |  |  |
| 10 | `six_months_quantity_ratio` | decimal(20,8) | 近六个月产品达基下限数量占比 |  |  |  |
| 11 | `one_year_quantity_ratio` | decimal(20,8) | 近一年产品达基下限数量占比 |  |  |  |
| 12 | `two_years_quantity_ratio` | decimal(20,8) | 近两年产品达基下限数量占比 |  |  |  |
| 13 | `three_years_quantity_ratio` | decimal(20,8) | 近三年产品达基下限数量占比 |  |  |  |
| 14 | `year_to_date_quantity_ratio` | decimal(20,8) | 今年以来产品达基下限数量占比 |  |  |  |
| 15 | `since_inception_quantity_ratio` | decimal(20,8) | 成立以来产品达基下限数量占比 |  |  |  |
| 16 | `one_month_scale_ratio` | decimal(20,8) | 近一个月产品达基下限规模占比 |  |  |  |
| 17 | `three_months_scale_ratio` | decimal(20,8) | 近三个月产品达基下限规模占比 |  |  |  |
| 18 | `six_months_scale_ratio` | decimal(20,8) | 近六个月产品达基下限规模占比 |  |  |  |
| 19 | `one_year_scale_ratio` | decimal(20,8) | 近一年产品达基下限规模占比 |  |  |  |
| 20 | `two_years_scale_ratio` | decimal(20,8) | 近两年产品达基下限规模占比 |  |  |  |
| 21 | `three_years_scale_ratio` | decimal(20,8) | 近三年产品达基下限规模占比 |  |  |  |
| 22 | `year_to_date_scale_ratio` | decimal(20,8) | 今年以来产品达基下限规模占比 |  |  |  |
| 23 | `since_inception_scale_ratio` | decimal(20,8) | 成立以来产品达基下限规模占比 |  |  |  |
| 24 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 25 | `create_time` | datetime |  |  |  |  |
| 26 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 97. 理财产品达基中枢统计表（`lh_dc_wealth_compliance_beyond_middle_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下达到业绩基准中枢产品的数量、规模占比统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_compliance_beyond_middle_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) |  | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `one_month_average_quantity_ratio` | decimal(20,8) | 近一个月产品达基均值数量占比 |  |  |  |
| 9 | `three_months_average_quantity_ratio` | decimal(20,8) | 近三个月产品达基均值数量占比 |  |  |  |
| 10 | `six_months_average_quantity_ratio` | decimal(20,8) | 近六个月产品达基均值数量占比 |  |  |  |
| 11 | `one_year_average_quantity_ratio` | decimal(20,8) | 近一年产品达基均值数量占比 |  |  |  |
| 12 | `two_years_average_quantity_ratio` | decimal(20,8) | 近两年产品达基均值数量占比 |  |  |  |
| 13 | `three_years_average_quantity_ratio` | decimal(20,8) | 近三年产品达基均值数量占比 |  |  |  |
| 14 | `year_to_date_average_quantity_ratio` | decimal(20,8) | 今年以来产品达基均值数量占比 |  |  |  |
| 15 | `since_inception_average_quantity_ratio` | decimal(20,8) | 成立以来产品达基均值数量占比 |  |  |  |
| 16 | `one_month_average_scale_ratio` | decimal(20,8) | 近一个月产品达基均值规模占比 |  |  |  |
| 17 | `three_months_average_scale_ratio` | decimal(20,8) | 近三个月产品达基均值规模占比 |  |  |  |
| 18 | `six_months_average_scale_ratio` | decimal(20,8) | 近六个月产品达基均值规模占比 |  |  |  |
| 19 | `one_year_average_scale_ratio` | decimal(20,8) | 近一年产品达基均值规模占比 |  |  |  |
| 20 | `two_years_average_scale_ratio` | decimal(20,8) | 近两年产品达基均值规模占比 |  |  |  |
| 21 | `three_years_average_scale_ratio` | decimal(20,8) | 近三年产品达基均值规模占比 |  |  |  |
| 22 | `year_to_date_average_scale_ratio` | decimal(20,8) | 今年以来产品达基均值规模占比 |  |  |  |
| 23 | `since_inception_average_scale_ratio` | decimal(20,8) | 成立以来产品达基均值规模占比 |  |  |  |
| 24 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 25 | `create_time` | datetime |  |  |  |  |
| 26 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 98. 理财产品最大回撤统计表（`lh_dc_wealth_max_drawdown_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的最大回撤算术平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_max_drawdown_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | ID | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `max_drawdown_one_month_simple_average` | decimal(20,8) | 近一个月产品最大回撤(简单平均) |  |  |  |
| 9 | `max_drawdown_three_months_simple_average` | decimal(20,8) | 近三个月产品最大回撤(简单平均) |  |  |  |
| 10 | `max_drawdown_six_months_simple_average` | decimal(20,8) | 近六个月产品最大回撤(简单平均) |  |  |  |
| 11 | `max_drawdown_one_year_simple_average` | decimal(20,8) | 近一年产品最大回撤(简单平均) |  |  |  |
| 12 | `max_drawdown_two_years_simple_average` | decimal(20,8) | 近两年产品最大回撤(简单平均) |  |  |  |
| 13 | `max_drawdown_three_years_simple_average` | decimal(20,8) | 近三年产品最大回撤(简单平均) |  |  |  |
| 14 | `max_drawdown_year_to_date_simple_average` | decimal(20,8) | 今年以来产品最大回撤(简单平均) |  |  |  |
| 15 | `max_drawdown_since_inception_simple_average` | decimal(20,8) | 成立以来产品最大回撤(简单平均) |  |  |  |
| 16 | `update_time` | datetime | 更新时间 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |

#### 99. 理财产品最大回撤加权统计表（`lh_dc_wealth_max_drawdown_weighted_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的最大回撤规模加权平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_max_drawdown_weighted_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | ID | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 | MUL |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `max_drawdown_one_month_weighted_average` | decimal(20,8) | 近一个月产品最大回撤(规模加权) |  |  |  |
| 9 | `max_drawdown_three_months_weighted_average` | decimal(20,8) | 近三个月产品最大回撤(规模加权) |  |  |  |
| 10 | `max_drawdown_six_months_weighted_average` | decimal(20,8) | 近六个月产品最大回撤(规模加权) |  |  |  |
| 11 | `max_drawdown_one_year_weighted_average` | decimal(20,8) | 近一年产品最大回撤(规模加权) |  |  |  |
| 12 | `max_drawdown_two_years_weighted_average` | decimal(20,8) | 近两年产品最大回撤(规模加权) |  |  |  |
| 13 | `max_drawdown_three_years_weighted_average` | decimal(20,8) | 近三年产品最大回撤(规模加权) |  |  |  |
| 14 | `max_drawdown_year_to_date_weighted_average` | decimal(20,8) | 今年以来产品最大回撤(规模加权) |  |  |  |
| 15 | `max_drawdown_since_inception_weighted_average` | decimal(20,8) | 成立以来产品最大回撤(规模加权) |  |  |  |
| 16 | `update_time` | datetime | 更新时间 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |

#### 100. 理财产品负收益统计表（`lh_dc_wealth_negative_yield_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下负收益理财产品的数量、规模占比的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_negative_yield_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | ID | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `negative_yield_product_count_ratio_one_month` | decimal(20,8) | 近一个月产品负收益数量占比 |  |  |  |
| 9 | `negative_yield_product_count_ratio_three_months` | decimal(20,8) | 近三个月产品负收益数量占比 |  |  |  |
| 10 | `negative_yield_product_count_ratio_six_months` | decimal(20,8) | 近六个月产品负收益数量占比 |  |  |  |
| 11 | `negative_yield_product_count_ratio_one_year` | decimal(20,8) | 近一年产品负收益数量占比 |  |  |  |
| 12 | `negative_yield_product_count_ratio_two_years` | decimal(20,8) | 近两年产品负收益数量占比 |  |  |  |
| 13 | `negative_yield_product_count_ratio_three_years` | decimal(20,8) | 近三年产品负收益数量占比 |  |  |  |
| 14 | `negative_yield_product_count_ratio_year_to_date` | decimal(20,8) | 今年以来产品负收益数量占比 |  |  |  |
| 15 | `negative_yield_product_count_ratio_since_inception` | decimal(20,8) | 成立以来产品负收益数量占比 |  |  |  |
| 16 | `negative_yield_product_volume_ratio_one_month` | decimal(20,8) | 近一个月产品负收益规模占比 |  |  |  |
| 17 | `negative_yield_product_volume_ratio_three_months` | decimal(20,8) | 近三个月产品负收益规模占比 |  |  |  |
| 18 | `negative_yield_product_volume_ratio_six_months` | decimal(20,8) | 近六个月产品负收益规模占比 |  |  |  |
| 19 | `negative_yield_product_volume_ratio_one_year` | decimal(20,8) | 近一年产品负收益规模占比 |  |  |  |
| 20 | `negative_yield_product_volume_ratio_two_years` | decimal(20,8) | 近两年产品负收益规模占比 |  |  |  |
| 21 | `negative_yield_product_volume_ratio_three_years` | decimal(20,8) | 近三年产品负收益规模占比 |  |  |  |
| 22 | `negative_yield_product_volume_ratio_year_to_date` | decimal(20,8) | 今年以来产品负收益规模占比 |  |  |  |
| 23 | `negative_yield_product_volume_ratio_since_inception` | decimal(20,8) | 成立以来产品负收益规模占比 |  |  |  |
| 24 | `update_time` | datetime | 更新时间 | MUL |  |  |
| 25 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 26 | `create_time` | datetime | 创建日期 |  |  |  |

#### 101. 理财产品波动率统计表（`lh_dc_wealth_volatility_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的波动率算术平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_volatility_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) |  | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `one_month_volatility_avg` | decimal(20,8) | 近一个月产品波动率(简单平均) |  |  |  |
| 9 | `three_months_volatility_avg` | decimal(20,8) | 近三个月产品波动率(简单平均) |  |  |  |
| 10 | `six_months_volatility_avg` | decimal(20,8) | 近六个月产品波动率(简单平均) |  |  |  |
| 11 | `one_year_volatility_avg` | decimal(20,8) | 近一年产品波动率(简单平均) |  |  |  |
| 12 | `two_years_volatility_avg` | decimal(20,8) | 近两年产品波动率(简单平均) |  |  |  |
| 13 | `three_years_volatility_avg` | decimal(20,8) | 近三年产品波动率(简单平均) |  |  |  |
| 14 | `ytd_volatility_avg` | decimal(20,8) | 今年以来产品波动率(简单平均) |  |  |  |
| 15 | `since_inception_volatility_avg` | decimal(20,8) | 成立以来产品波动率(简单平均) |  |  |  |
| 16 | `update_time` | datetime | 更新时间 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |

#### 102. 理财产品波动率加权统计表（`lh_dc_wealth_volatility_weighted_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的波动率规模加权平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_volatility_weighted_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) |  | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 | MUL |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `one_month_volatility_weighted_avg` | decimal(20,8) | 近一个月产品波动率(规模加权) |  |  |  |
| 9 | `three_months_volatility_weighted_avg` | decimal(20,8) | 近三个月产品波动率(规模加权) |  |  |  |
| 10 | `six_months_volatility_weighted_avg` | decimal(20,8) | 近六个月产品波动率(规模加权) |  |  |  |
| 11 | `one_year_volatility_weighted_avg` | decimal(20,8) | 近一年产品波动率(规模加权) |  |  |  |
| 12 | `two_years_volatility_weighted_avg` | decimal(20,8) | 近两年产品波动率(规模加权) |  |  |  |
| 13 | `three_years_volatility_weighted_avg` | decimal(20,8) | 近三年产品波动率(规模加权) |  |  |  |
| 14 | `ytd_volatility_weighted_avg` | decimal(20,8) | 今年以来产品波动率(规模加权) |  |  |  |
| 15 | `since_inception_volatility_weighted_avg` | decimal(20,8) | 成立以来产品波动率(规模加权) |  |  |  |
| 16 | `update_time` | datetime | 更新时间 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |

#### 103. 理财产品收益率统计表（`lh_dc_wealth_yield_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的单利年化收益率算术平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_yield_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `one_month_simple_avg_annual_yield` | decimal(20,8) | 近一个月产品单利年化收益率(简单平均) |  |  |  |
| 9 | `three_months_simple_avg_annual_yield` | decimal(20,8) | 近三个月产品单利年化收益率(简单平均) |  |  |  |
| 10 | `six_months_simple_avg_annual_yield` | decimal(20,8) | 近六个月产品单利年化收益率(简单平均) |  |  |  |
| 11 | `one_year_simple_avg_annual_yield` | decimal(20,8) | 近一年产品单利年化收益率(简单平均) |  |  |  |
| 12 | `two_years_simple_avg_annual_yield` | decimal(20,8) | 近两年产品单利年化收益率(简单平均) |  |  |  |
| 13 | `three_years_simple_avg_annual_yield` | decimal(20,8) | 近三年产品单利年化收益率(简单平均) |  |  |  |
| 14 | `ytd_simple_avg_annual_yield` | decimal(20,8) | 今年以来产品单利年化收益率(简单平均) |  |  |  |
| 15 | `since_inception_simple_avg_annual_yield` | decimal(20,8) | 成立以来产品单利年化收益率(简单平均) |  |  |  |
| 16 | `update_time` | datetime | 更新时间 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |

#### 104. 理财产品收益率未达下限统计表（`lh_dc_wealth_yield_beyond_lower_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的超下限单利年化收益率算术平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_yield_beyond_lower_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `one_month_beyond_lower_simple_avg_annual_yield` | decimal(20,8) | 近一个月产品超下限单利年化收益率(简单平均) |  |  |  |
| 9 | `three_months_beyond_lower_simple_avg_annual_yield` | decimal(20,8) | 近三个月产品超下限单利年化收益率(简单平均) |  |  |  |
| 10 | `six_months_beyond_lower_simple_avg_annual_yield` | decimal(20,8) | 近六个月产品超下限单利年化收益率(简单平均) |  |  |  |
| 11 | `one_year_beyond_lower_simple_avg_annual_yield` | decimal(20,8) | 近一年产品超下限单利年化收益率(简单平均) |  |  |  |
| 12 | `two_years_beyond_lower_simple_avg_annual_yield` | decimal(20,8) | 近两年产品超下限单利年化收益率(简单平均) |  |  |  |
| 13 | `three_years_beyond_lower_simple_avg_annual_yield` | decimal(20,8) | 近三年产品超下限单利年化收益率(简单平均) |  |  |  |
| 14 | `ytd_beyond_lower_simple_avg_annual_yield` | decimal(20,8) | 今年以来产品超下限单利年化收益率(简单平均) |  |  |  |
| 15 | `since_inception_beyond_lower_simple_avg_annual_yield` | decimal(20,8) | 成立以来产品超下限单利年化收益率(简单平均) |  |  |  |
| 16 | `update_time` | datetime | 更新时间 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |

#### 105. 理财产品收益率未达下限加权统计表（`lh_dc_wealth_yield_beyond_lower_weighted_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的超下限单利年化收益率规模加权平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_yield_beyond_lower_weighted_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `one_month_beyond_lower_weighted_avg_annual_yield` | decimal(20,8) | 近一个月产品超下限单利年化收益率(规模加权) |  |  |  |
| 9 | `three_months_beyond_lower_weighted_avg_annual_yield` | decimal(20,8) | 近三个月产品超下限单利年化收益率(规模加权) |  |  |  |
| 10 | `six_months_beyond_lower_weighted_avg_annual_yield` | decimal(20,8) | 近六个月产品超下限单利年化收益率(规模加权) |  |  |  |
| 11 | `one_year_beyond_lower_weighted_avg_annual_yield` | decimal(20,8) | 近一年产品超下限单利年化收益率(规模加权) |  |  |  |
| 12 | `two_years_beyond_lower_weighted_avg_annual_yield` | decimal(20,8) | 近两年产品超下限单利年化收益率(规模加权) |  |  |  |
| 13 | `three_years_beyond_lower_weighted_avg_annual_yield` | decimal(20,8) | 近三年产品超下限单利年化收益率(规模加权) |  |  |  |
| 14 | `ytd_beyond_lower_weighted_avg_annual_yield` | decimal(20,8) | 今年以来产品超下限单利年化收益率(规模加权) |  |  |  |
| 15 | `since_inception_beyond_lower_weighted_avg_annual_yield` | decimal(20,8) | 成立以来产品超下限单利年化收益率(规模加权) |  |  |  |
| 16 | `update_time` | datetime | 更新时间 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |

#### 106. 理财产品收益率未达中枢统计表（`lh_dc_wealth_yield_beyond_middle_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的超均值单利年化收益率算术平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_yield_beyond_middle_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) |  | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `one_month_rate` | decimal(20,8) | 近一个月产品超均值单利年化收益率(简单平均) |  |  |  |
| 9 | `three_months_rate` | decimal(20,8) | 近三个月产品超均值单利年化收益率(简单平均) |  |  |  |
| 10 | `six_months_rate` | decimal(20,8) | 近六个月产品超均值单利年化收益率(简单平均) |  |  |  |
| 11 | `one_year_rate` | decimal(20,8) | 近一年产品超均值单利年化收益率(简单平均) |  |  |  |
| 12 | `two_years_rate` | decimal(20,8) | 近两年产品超均值单利年化收益率(简单平均) |  |  |  |
| 13 | `three_years_rate` | decimal(20,8) | 近三年产品超均值单利年化收益率(简单平均) |  |  |  |
| 14 | `year_to_date_rate` | decimal(20,8) | 今年以来产品超均值单利年化收益率(简单平均) |  |  |  |
| 15 | `since_inception_rate` | decimal(20,8) | 成立以来产品超均值单利年化收益率(简单平均) |  |  |  |
| 16 | `create_time` | datetime |  |  |  |  |
| 17 | `update_time` | datetime |  | MUL |  |  |
| 18 | `valid` | tinyint(4) | 是否有效 |  |  |  |

#### 107. 理财产品收益率未达中枢加权统计表（`lh_dc_wealth_yield_beyond_middle_weighted_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的超均值单利年化收益率规模加权平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_yield_beyond_middle_weighted_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) |  | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `one_month_weighted_rate` | decimal(20,8) | 近一个月产品超均值单利年化收益率(规模加权) |  |  |  |
| 9 | `three_months_weighted_rate` | decimal(20,8) | 近三个月产品超均值单利年化收益率(规模加权) |  |  |  |
| 10 | `six_months_weighted_rate` | decimal(20,8) | 近六个月产品超均值单利年化收益率(规模加权) |  |  |  |
| 11 | `one_year_weighted_rate` | decimal(20,8) | 近一年产品超均值单利年化收益率(规模加权) |  |  |  |
| 12 | `two_years_weighted_rate` | decimal(20,8) | 近两年产品超均值单利年化收益率(规模加权) |  |  |  |
| 13 | `three_years_weighted_rate` | decimal(20,8) | 近三年产品超均值单利年化收盖率(规模加权) |  |  |  |
| 14 | `year_to_date_weighted_rate` | decimal(20,8) | 今年以来产品超均值单利年化收益率(规模加权) |  |  |  |
| 15 | `since_inception_weighted_rate` | decimal(20,8) | 成立以来产品超均值单利年化收益率(规模加权) |  |  |  |
| 16 | `create_time` | datetime |  |  |  |  |
| 17 | `update_time` | datetime |  | MUL |  |  |
| 18 | `valid` | tinyint(4) | 是否有效 |  |  |  |

#### 108. 理财产品收益率加权统计表（`lh_dc_wealth_yield_weighted_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的单利年化收益率规模加权平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_yield_weighted_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 | MUL |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 | MUL |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 | MUL |  |  |
| 8 | `one_month_weighted_avg_annual_yield` | decimal(20,8) | 近一个月产品单利年化收益率(规模加权) |  |  |  |
| 9 | `three_months_weighted_avg_annual_yield` | decimal(20,8) | 近三个月产品单利年化收益率(规模加权) |  |  |  |
| 10 | `six_months_weighted_avg_annual_yield` | decimal(20,8) | 近六个月产品单利年化收益率(规模加权) |  |  |  |
| 11 | `one_year_weighted_avg_annual_yield` | decimal(20,8) | 近一年产品单利年化收益率(规模加权) |  |  |  |
| 12 | `two_years_weighted_avg_annual_yield` | decimal(20,8) | 近两年产品单利年化收益率(规模加权) |  |  |  |
| 13 | `three_years_weighted_avg_annual_yield` | decimal(20,8) | 近三年产品单利年化收益率(规模加权) |  |  |  |
| 14 | `ytd_weighted_avg_annual_yield` | decimal(20,8) | 今年以来产品单利年化收益率(规模加权) |  |  |  |
| 15 | `since_inception_weighted_avg_annual_yield` | decimal(20,8) | 成立以来产品单利年化收益率(规模加权) |  |  |  |
| 16 | `update_time` | datetime | 更新时间 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |

#### 109. 理财产品夏普比率统计表（`lh_dc_wealth_sharpe_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的夏普比率算术平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_sharpe_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增ID | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `one_month_sharpe_ratio_average` | decimal(20,8) | 近一个月产品夏普比率(简单平均) |  |  |  |
| 9 | `three_months_sharpe_ratio_average` | decimal(20,8) | 近三个月产品夏普比率(简单平均) |  |  |  |
| 10 | `six_months_sharpe_ratio_average` | decimal(20,8) | 近六个月产品夏普比率(简单平均) |  |  |  |
| 11 | `one_year_sharpe_ratio_average` | decimal(20,8) | 近一年产品夏普比率(简单平均) |  |  |  |
| 12 | `two_years_sharpe_ratio_average` | decimal(20,8) | 近两年产品夏普比率(简单平均) |  |  |  |
| 13 | `three_years_sharpe_ratio_average` | decimal(20,8) | 近三年产品夏普比率(简单平均) |  |  |  |
| 14 | `year_to_date_sharpe_ratio_average` | decimal(20,8) | 今年以来产品夏普比率(简单平均) |  |  |  |
| 15 | `since_inception_sharpe_ratio_average` | decimal(20,8) | 成立以来产品夏普比率(简单平均) |  |  |  |
| 16 | `update_time` | timestamp | 更新时间 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |

#### 110. 理财产品夏普比率加权统计表（`lh_dc_wealth_sharpe_weighted_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的夏普比率规模加权平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计
- **同名副本**：calculation_metric.lh_dc_wealth_sharpe_weighted_average_table

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增ID | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 |  |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 | MUL |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 | MUL |  |  |
| 8 | `one_month_sharpe_ratio_weighted_average` | decimal(20,8) | 近一个月产品夏普比率(规模加权) |  |  |  |
| 9 | `three_months_sharpe_ratio_weighted_average` | decimal(20,8) | 近三个月产品夏普比率(规模加权) |  |  |  |
| 10 | `six_months_sharpe_ratio_weighted_average` | decimal(20,8) | 近六个月产品夏普比率(规模加权) |  |  |  |
| 11 | `one_year_sharpe_ratio_weighted_average` | decimal(20,8) | 近一年产品夏普比率(规模加权) |  |  |  |
| 12 | `two_years_sharpe_ratio_weighted_average` | decimal(20,8) | 近两年产品夏普比率(规模加权) |  |  |  |
| 13 | `three_years_sharpe_ratio_weighted_average` | decimal(20,8) | 近三年产品夏普比率(规模加权) |  |  |  |
| 14 | `year_to_date_sharpe_ratio_weighted_average` | decimal(20,8) | 今年以来产品夏普比率(规模加权) |  |  |  |
| 15 | `since_inception_sharpe_ratio_weighted_average` | decimal(20,8) | 成立以来产品夏普比率(规模加权) |  |  |  |
| 16 | `update_time` | timestamp | 更新时间 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |

#### 111. 理财产品卡玛比率统计表（`lh_dc_wealth_calmar_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的卡玛比率算术平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增ID | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 | MUL |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `one_month_calmar_ratio_average` | decimal(20,8) | 近一个月产品卡玛比率(简单平均) |  |  |  |
| 9 | `three_months_calmar_ratio_average` | decimal(20,8) | 近三个月产品卡玛比率(简单平均) |  |  |  |
| 10 | `six_months_calmar_ratio_average` | decimal(20,8) | 近六个月产品卡玛比率(简单平均) |  |  |  |
| 11 | `one_year_calmar_ratio_average` | decimal(20,8) | 近一年产品卡玛比率(简单平均) |  |  |  |
| 12 | `two_years_calmar_ratio_average` | decimal(20,8) | 近两年产品卡玛比率(简单平均) |  |  |  |
| 13 | `three_years_calmar_ratio_average` | decimal(20,8) | 近三年产品卡玛比率(简单平均) |  |  |  |
| 14 | `year_to_date_calmar_ratio_average` | decimal(20,8) | 今年以来产品卡玛比率(简单平均) |  |  |  |
| 15 | `since_inception_calmar_ratio_average` | decimal(20,8) | 成立以来产品卡玛比率(简单平均) |  |  |  |
| 16 | `update_time` | timestamp | 更新时间 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |

#### 112. 理财产品卡玛比率加权统计表（`lh_dc_wealth_calmar_weighted_average_table`）

- **业务主键**：`statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension`
- **表说明**：该表用于存储发行机构下理财产品的卡玛比率规模加权平均的统计结果,分代销机构、投资性质、风险等级、开放类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增ID | PRI |  |  |
| 2 | `statistics_date` | date | 统计日期 | MUL |  |  |
| 3 | `issuer_type` | varchar(40) | 发行机构类型 |  |  |  |
| 4 | `issuer_name` | varchar(100) | 发行机构名称 |  |  |  |
| 5 | `sale_agency_name` | varchar(100) | 代销机构名称 |  |  |  |
| 6 | `first_level_dimension` | varchar(40) | 统计维度一级 |  |  |  |
| 7 | `second_level_dimension` | varchar(40) | 统计维度二级 |  |  |  |
| 8 | `one_month_calmar_ratio_weighted_average` | decimal(20,8) | 近一个月产品卡玛比率(规模加权) |  |  |  |
| 9 | `three_months_calmar_ratio_weighted_average` | decimal(20,8) | 近三个月产品卡玛比率(规模加权) |  |  |  |
| 10 | `six_months_calmar_ratio_weighted_average` | decimal(20,8) | 近六个月产品卡玛比率(规模加权) |  |  |  |
| 11 | `one_year_calmar_ratio_weighted_average` | decimal(20,8) | 近一年产品卡玛比率(规模加权) |  |  |  |
| 12 | `two_years_calmar_ratio_weighted_average` | decimal(20,8) | 近两年产品卡玛比率(规模加权) |  |  |  |
| 13 | `three_years_calmar_ratio_weighted_average` | decimal(20,8) | 近三年产品卡玛比率(规模加权) |  |  |  |
| 14 | `year_to_date_calmar_ratio_weighted_average` | decimal(20,8) | 今年以来产品卡玛比率(规模加权) |  |  |  |
| 15 | `since_inception_calmar_ratio_weighted_average` | decimal(20,8) | 成立以来产品卡玛比率(规模加权) |  |  |  |
| 16 | `update_time` | timestamp | 更新时间 | MUL |  |  |
| 17 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |

#### 113. 月度全部产品数量统计表（`lh_dc_wealth_monthly_total_prod_count`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,classifer_name,dimension_name`
- **表说明**：该表用于存储每个月月末理财公司全部理财产品（包含预售、在售、存续、已到期产品）数量及其占比的统计结果，分发行机构类型、发行机构、募集币种、募集方式、投资性质、风险等级、运作模式、开放类型、期限类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `classifer_name` | varchar(40) | 分类字段名 | MUL |  |  |
| 6 | `dimension_name` | varchar(40) | 分类维度名 |  |  |  |
| 7 | `prod_count` | int(11) | 产品数量 |  |  |  |
| 8 | `prod_count_prop` | decimal(20,6) | 产品数量占比(%) |  |  |  |
| 9 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 10 | `create_time` | datetime | 创建时间 |  |  |  |
| 11 | `update_time` | datetime | 更新时间 |  |  |  |

#### 114. 月度新发产品数量统计表（`lh_dc_wealth_monthly_new_issue_prod_count`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,raising_type,is_test,classifer_name,dimension_name`
- **表说明**：该表用于存储每个月理财公司新发行理财产品数量及其占比的统计结果，分发行机构类型、发行机构、募集币种、募集方式、投资性质、风险等级、运作模式、开放类型、期限类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `raising_type` | varchar(40) | 募集方式 | MUL |  |  |
| 6 | `is_test` | varchar(40) | 是否测试产品 | MUL |  |  |
| 7 | `classifer_name` | varchar(40) | 分类字段名 | MUL |  |  |
| 8 | `dimension_name` | varchar(40) | 分类维度名 |  |  |  |
| 9 | `prod_count` | int(11) | 产品数量 |  |  |  |
| 10 | `prod_count_change_yty` | int(11) | 产品数量同比变化数量 |  |  |  |
| 11 | `prod_count_change_rate_yty` | decimal(20,6) | 产品数量同比变化比例(%) |  |  |  |
| 12 | `prod_count_change_mtm` | int(11) | 产品数量月环比变化数量 |  |  |  |
| 13 | `prod_count_change_rate_mtm` | decimal(20,6) | 产品数量月环比变化比例(%) |  |  |  |
| 14 | `prod_count_prop` | decimal(20,6) | 产品数量占比(%) |  |  |  |
| 15 | `prod_count_prop_change_yty` | decimal(20,6) | 产品数量占比同比变化比例(%) |  |  |  |
| 16 | `prod_count_prop_change_mtm` | decimal(20,6) | 产品数量占比月环比变化比例(%) |  |  |  |
| 17 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 18 | `create_time` | datetime | 创建时间 |  |  |  |
| 19 | `update_time` | datetime | 更新时间 |  |  |  |

#### 115. 月度新发产品业绩比较基准统计表（`lh_dc_wealth_monthly_new_issue_prod_benchmark`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,raising_type,raising_currency,classifer_name,dimension_name`
- **表说明**：该表用于存储每个月理财公司新发行理财产品的数值型业绩比较基准下限、上限、中枢的统计结果，分发行机构类型、发行机构、募集币种、募集方式、投资性质、风险等级、运作模式、开放类型、期限类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `raising_type` | varchar(40) | 募集方式 | MUL |  |  |
| 6 | `raising_currency` | varchar(40) | 募集币种 | MUL |  |  |
| 7 | `classifer_name` | varchar(40) | 分类字段名 | MUL |  |  |
| 8 | `dimension_name` | varchar(40) | 分类维度名 |  |  |  |
| 9 | `avg_benchmark_min` | decimal(20,6) | 平均业绩比较基准下限(%) |  |  |  |
| 10 | `avg_benchmark_middle` | decimal(20,6) | 平均业绩比较基准中枢(%) |  |  |  |
| 11 | `avg_benchmark_max` | decimal(20,6) | 平均业绩比较基准上限(%) |  |  |  |
| 12 | `avg_benchmark_min_change_yty` | decimal(20,6) | 平均业绩比较基准下限同比变化(%) |  |  |  |
| 13 | `avg_benchmark_middle_change_yty` | decimal(20,6) | 平均业绩比较基准中枢同比变化(%) |  |  |  |
| 14 | `avg_benchmark_max_change_yty` | decimal(20,6) | 平均业绩比较基准上限同比变化(%) |  |  |  |
| 15 | `avg_benchmark_min_change_mtm` | decimal(20,6) | 平均业绩比较基准下限环比变化(%) |  |  |  |
| 16 | `avg_benchmark_middle_change_mtm` | decimal(20,6) | 平均业绩比较基准中枢环比变化(%) |  |  |  |
| 17 | `avg_benchmark_max_change_mtm` | decimal(20,6) | 平均业绩比较基准上限环比变化(%) |  |  |  |
| 18 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 19 | `create_time` | datetime | 创建时间 |  |  |  |
| 20 | `update_time` | datetime | 更新时间 |  |  |  |

#### 116. 月度新发产品固定费率统计表（`lh_dc_wealth_monthly_new_issue_prod_fixed_fee`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,raising_type,raising_currency,classifer_name,dimension_name`
- **表说明**：该表用于存储每个月理财公司新发行理财产品的销售费、固定管理费和托管费的统计结果，分发行机构类型、发行机构、募集币种、募集方式、投资性质、风险等级、运作模式、开放类型、期限类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `raising_type` | varchar(40) | 募集方式 | MUL |  |  |
| 6 | `raising_currency` | varchar(40) | 募集币种 | MUL |  |  |
| 7 | `classifer_name` | varchar(40) | 分类字段名 | MUL |  |  |
| 8 | `dimension_name` | varchar(40) | 分类维度名 |  |  |  |
| 9 | `avg_sales_fee` | decimal(20,6) | 平均销售费率(%) |  |  |  |
| 10 | `avg_fixed_management_fee` | decimal(20,6) | 平均固定管理费率(%) |  |  |  |
| 11 | `avg_custody_fee` | decimal(20,6) | 平均托管费率(%) |  |  |  |
| 12 | `avg_total_fixed_fee` | decimal(20,6) | 平均总固定费率(%) |  |  |  |
| 13 | `avg_sales_fee_change_yty` | decimal(20,6) | 平均销售费率同比变化(%) |  |  |  |
| 14 | `avg_fixed_management_fee_change_yty` | decimal(20,6) | 平均固定管理费率同比变化(%) |  |  |  |
| 15 | `avg_custody_fee_change_yty` | decimal(20,6) | 平均托管费率同比变化(%) |  |  |  |
| 16 | `avg_total_fixed_fee_change_yty` | decimal(20,6) | 平均总固定费率同比变化(%) |  |  |  |
| 17 | `avg_sales_fee_change_mtm` | decimal(20,6) | 平均销售费率环比变化(%) |  |  |  |
| 18 | `avg_fixed_management_fee_change_mtm` | decimal(20,6) | 平均固定管理费率环比变化(%) |  |  |  |
| 19 | `avg_custody_fee_change_mtm` | decimal(20,6) | 平均托管费率环比变化(%) |  |  |  |
| 20 | `avg_total_fixed_fee_change_mtm` | decimal(20,6) | 平均总固定费率环比变化(%) |  |  |  |
| 21 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 22 | `create_time` | datetime | 创建时间 |  |  |  |
| 23 | `update_time` | datetime | 更新时间 |  |  |  |

#### 117. 月度新成立产品数量规模统计表（`lh_dc_wealth_monthly_new_establish_prod_stat`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,raising_type,raising_currency,classifer_name,dimension_name`
- **表说明**：该表用于存储每个月理财公司新成立理财产品的数量、规模及其占比的统计结果，分发行机构类型、发行机构、募集币种、募集方式、投资性质、风险等级、运作模式、开放类型、期限类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `raising_type` | varchar(40) | 募集方式 | MUL |  |  |
| 6 | `raising_currency` | varchar(40) | 募集币种 | MUL |  |  |
| 7 | `classifer_name` | varchar(40) | 分类字段名 | MUL |  |  |
| 8 | `dimension_name` | varchar(40) | 分类维度名 |  |  |  |
| 9 | `prod_count` | int(11) | 产品数量 |  |  |  |
| 10 | `prod_count_change_yty` | int(11) | 产品数量同比变化数量 |  |  |  |
| 11 | `prod_count_change_rate_yty` | decimal(20,6) | 产品数量同比变化比例(%) |  |  |  |
| 12 | `prod_count_change_mtm` | int(11) | 产品数量环比变化数量 |  |  |  |
| 13 | `prod_count_change_rate_mtm` | decimal(20,6) | 产品数量环比变化比例(%) |  |  |  |
| 14 | `prod_count_prop` | decimal(20,6) | 产品数量占比(%) |  |  |  |
| 15 | `prod_count_prop_change_yty` | decimal(20,6) | 产品数量占比同比变化(%) |  |  |  |
| 16 | `prod_count_prop_change_mtm` | decimal(20,6) | 产品数量占比环比变化(%) |  |  |  |
| 17 | `raising_amount` | decimal(20,6) | 募集规模(亿元) |  |  |  |
| 18 | `raising_amount_change_yty` | decimal(20,6) | 募集规模同比变化(亿元) |  |  |  |
| 19 | `raising_amount_change_rate_yty` | decimal(20,6) | 募集规模同比变化比例(%) |  |  |  |
| 20 | `raising_amount_change_mtm` | decimal(20,6) | 募集规模环比变化(亿元) |  |  |  |
| 21 | `raising_amount_change_rate_mtm` | decimal(20,6) | 募集规模环比变化比例(%) |  |  |  |
| 22 | `raising_amount_prop` | decimal(20,6) | 募集规模占比(%) |  |  |  |
| 23 | `raising_amount_prop_change_yty` | decimal(20,6) | 募集规模占比同比变化比例(%) |  |  |  |
| 24 | `raising_amount_prop_change_mtm` | decimal(20,6) | 募集规模占比环比变化比例(%) |  |  |  |
| 25 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 26 | `create_time` | datetime | 创建时间 |  |  |  |
| 27 | `update_time` | datetime | 更新时间 |  |  |  |

#### 118. 月度存续产品数量规模统计表（`lh_dc_wealth_monthly_existing_prod_stat`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,raising_type,raising_currency,classifer_name,dimension_name`
- **表说明**：该表用于存储每个月月末理财公司存续理财产品的数量、规模及其占比的统计结果，分发行机构类型、发行机构、募集币种、募集方式、投资性质、风险等级、运作模式、开放类型、期限类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `raising_type` | varchar(40) | 募集方式 | MUL |  |  |
| 6 | `raising_currency` | varchar(40) | 募集币种 | MUL |  |  |
| 7 | `classifer_name` | varchar(40) | 分类字段名 | MUL |  |  |
| 8 | `dimension_name` | varchar(40) | 分类维度名 |  |  |  |
| 9 | `prod_count` | int(11) | 产品数量 |  |  |  |
| 10 | `prod_count_change_yty` | int(11) | 产品数量同比变化数量 |  |  |  |
| 11 | `prod_count_change_rate_yty` | decimal(20,6) | 产品数量同比变化比例(%) |  |  |  |
| 12 | `prod_count_change_mtm` | int(11) | 产品数量环比变化数量 |  |  |  |
| 13 | `prod_count_change_rate_mtm` | decimal(20,6) | 产品数量环比变化比例(%) |  |  |  |
| 14 | `prod_count_prop` | decimal(20,6) | 产品数量占比(%) |  |  |  |
| 15 | `prod_count_prop_change_yty` | decimal(20,6) | 产品数量占比同比变化(%) |  |  |  |
| 16 | `prod_count_prop_change_mtm` | decimal(20,6) | 产品数量占比环比变化(%) |  |  |  |
| 17 | `balance` | decimal(20,6) | 存续规模(亿元) |  |  |  |
| 18 | `balance_change_yty` | decimal(20,6) | 存续规模同比变化(亿元) |  |  |  |
| 19 | `balance_change_rate_yty` | decimal(20,6) | 存续规模同比变化比例(%) |  |  |  |
| 20 | `balance_change_mtm` | decimal(20,6) | 存续规模环比变化(亿元) |  |  |  |
| 21 | `balance_change_rate_mtm` | decimal(20,6) | 存续规模环比变化比例(%) |  |  |  |
| 22 | `balance_prop` | decimal(20,6) | 存续规模占比(%) |  |  |  |
| 23 | `balance_prop_change_yty` | decimal(20,6) | 存续规模占比同比变化(%) |  |  |  |
| 24 | `balance_prop_change_mtm` | decimal(20,6) | 存续规模占比环比变化(%) |  |  |  |
| 25 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 26 | `create_time` | datetime | 创建时间 |  |  |  |
| 27 | `update_time` | datetime | 更新时间 |  |  |  |

#### 119. 月度现金产品收益统计表（`lh_dc_wealth_monthly_existing_cash_prod_avg_return`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,raising_type`
- **表说明**：该表用于存储每个月月末理财公司存续现金管理类理财产品的收益统计结果，分发行机构类型、发行机构、募集方式等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `raising_type` | varchar(40) | 募集方式 | MUL |  |  |
| 6 | `monthly_avg_7d_annualized_return` | decimal(20,6) | 平均近1个月7日年化收益率(%) |  |  |  |
| 7 | `monthly_avg_7d_annualized_return_change_yty` | decimal(20,6) | 平均近1个月7日年化收益率同比变化(%) |  |  |  |
| 8 | `monthly_avg_7d_annualized_return_change_mtm` | decimal(20,6) | 平均近1个月7日年化收益率环比变化(%) |  |  |  |
| 9 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 10 | `create_time` | datetime | 创建时间 |  |  |  |
| 11 | `update_time` | datetime | 更新时间 |  |  |  |

#### 120. 月度存续产品收益统计表（`lh_dc_wealth_monthly_existing_prod_avg_return`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,raising_type,stat_product_type,classifer_name,dimension_name`
- **表说明**：该表用于存储每个月月末理财公司存续非现金管理类理财产品的收益统计结果，分发行机构类型、发行机构、募集币种、募集方式、投资性质、风险等级、运作模式、开放类型、期限类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `raising_type` | varchar(40) | 募集方式 | MUL |  |  |
| 6 | `stat_product_type` | varchar(40) | 统计产品类型 | MUL |  |  |
| 7 | `classifer_name` | varchar(40) | 分类字段名 | MUL |  |  |
| 8 | `dimension_name` | varchar(40) | 分类维度名 |  |  |  |
| 9 | `avg_month_annualized_return` | decimal(20,6) | 平均近1个月年化收益率(%) |  |  |  |
| 10 | `avg_quarter_annualized_return` | decimal(20,6) | 平均近3个月年化收益率(%) |  |  |  |
| 11 | `avg_half_annualized_return` | decimal(20,6) | 平均近6个月年化收益率(%) |  |  |  |
| 12 | `avg_one_year_annualized_return` | decimal(20,6) | 平均近1年年化收益率(%) |  |  |  |
| 13 | `avg_this_year_annualized_return` | decimal(20,6) | 平均今年以来年化收益率(%) |  |  |  |
| 14 | `avg_establishment_annualized_return` | decimal(20,6) | 平均成立以来年化收益率(%) |  |  |  |
| 15 | `avg_excessive_return` | decimal(20,6) | 平均超额收益率(%) |  |  |  |
| 16 | `avg_month_annualized_return_change_yty` | decimal(20,6) | 平均近1个月年化收益率同比变化(%) |  |  |  |
| 17 | `avg_quarter_annualized_return_change_yty` | decimal(20,6) | 平均近3个月年化收益率同比变化(%) |  |  |  |
| 18 | `avg_half_annualized_return_change_yty` | decimal(20,6) | 平均近6个月年化收益率同比变化(%) |  |  |  |
| 19 | `avg_one_year_annualized_return_change_yty` | decimal(20,6) | 平均近1年年化收益率同比变化(%) |  |  |  |
| 20 | `avg_this_year_annualized_return_change_yty` | decimal(20,6) | 平均今年以来年化收益率同比变化(%) |  |  |  |
| 21 | `avg_establishment_annualized_return_change_yty` | decimal(20,6) | 平均成立以来年化收益率同比变化(%) |  |  |  |
| 22 | `avg_excessive_return_change_yty` | decimal(20,6) | 平均超额收益率同比变化(%) |  |  |  |
| 23 | `avg_month_annualized_return_change_mtm` | decimal(20,6) | 平均近1个月年化收益率环比变化(%) |  |  |  |
| 24 | `avg_quarter_annualized_return_change_mtm` | decimal(20,6) | 平均近3个月年化收益率环比变化(%) |  |  |  |
| 25 | `avg_half_annualized_return_change_mtm` | decimal(20,6) | 平均近6个月年化收益率环比变化(%) |  |  |  |
| 26 | `avg_one_year_annualized_return_change_mtm` | decimal(20,6) | 平均近1年年化收益率环比变化(%) |  |  |  |
| 27 | `avg_this_year_annualized_return_change_mtm` | decimal(20,6) | 平均今年以来年化收益率环比变化(%) |  |  |  |
| 28 | `avg_establishment_annualized_return_change_mtm` | decimal(20,6) | 平均成立以来年化收益率环比变化(%) |  |  |  |
| 29 | `avg_excessive_return_change_mtm` | decimal(20,6) | 平均超额收益率环比变化(%) |  |  |  |
| 30 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 31 | `create_time` | datetime | 创建时间 |  |  |  |
| 32 | `update_time` | datetime | 更新时间 |  |  |  |

#### 121. 月度存续产品回撤统计表（`lh_dc_wealth_monthly_existing_prod_avg_drawdown`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,raising_type,stat_product_type,classifer_name,dimension_name`
- **表说明**：该表用于存储每个月月末理财公司存续非现金管理类理财产品的最大回撤统计结果，分发行机构类型、发行机构、募集币种、募集方式、投资性质、风险等级、运作模式、开放类型、期限类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `raising_type` | varchar(40) | 募集方式 | MUL |  |  |
| 6 | `stat_product_type` | varchar(40) | 统计产品类型 | MUL |  |  |
| 7 | `classifer_name` | varchar(40) | 分类字段名 | MUL |  |  |
| 8 | `dimension_name` | varchar(40) | 分类维度名 |  |  |  |
| 9 | `avg_month_max_drawdown` | decimal(20,6) | 平均近1个月最大回撤(%) |  |  |  |
| 10 | `avg_quarter_max_drawdown` | decimal(20,6) | 平均近3个月最大回撤(%) |  |  |  |
| 11 | `avg_half_max_drawdown` | decimal(20,6) | 平均近6个月最大回撤(%) |  |  |  |
| 12 | `avg_one_year_max_drawdown` | decimal(20,6) | 平均近1年年化最大回撤(%) |  |  |  |
| 13 | `avg_this_year_max_drawdown` | decimal(20,6) | 平均今年以来最大回撤(%) |  |  |  |
| 14 | `avg_establishment_max_drawdown` | decimal(20,6) | 平均成立以来最大回撤(%) |  |  |  |
| 15 | `avg_month_max_drawdown_change_yty` | decimal(20,6) | 平均近1个月最大回撤同比变化(%) |  |  |  |
| 16 | `avg_quarter_max_drawdown_change_yty` | decimal(20,6) | 平均近3个月最大回撤同比变化(%) |  |  |  |
| 17 | `avg_half_max_drawdown_change_yty` | decimal(20,6) | 平均近6个月最大回撤同比变化(%) |  |  |  |
| 18 | `avg_one_year_max_drawdown_change_yty` | decimal(20,6) | 平均近1年年化最大回撤同比变化(%) |  |  |  |
| 19 | `avg_this_year_max_drawdown_change_yty` | decimal(20,6) | 平均今年以来最大回撤同比变化(%) |  |  |  |
| 20 | `avg_establishment_max_drawdown_change_yty` | decimal(20,6) | 平均成立以来最大回撤同比变化(%) |  |  |  |
| 21 | `avg_month_max_drawdown_change_mtm` | decimal(20,6) | 平均近1个月最大回撤环比变化(%) |  |  |  |
| 22 | `avg_quarter_max_drawdown_change_mtm` | decimal(20,6) | 平均近3个月最大回撤环比变化(%) |  |  |  |
| 23 | `avg_half_max_drawdown_change_mtm` | decimal(20,6) | 平均近6个月最大回撤环比变化(%) |  |  |  |
| 24 | `avg_one_year_max_drawdown_change_mtm` | decimal(20,6) | 平均近1年年化最大回撤环比变化(%) |  |  |  |
| 25 | `avg_this_year_max_drawdown_change_mtm` | decimal(20,6) | 平均今年以来最大回撤环比变化(%) |  |  |  |
| 26 | `avg_establishment_max_drawdown_change_mtm` | decimal(20,6) | 平均成立以来最大回撤环比变化(%) |  |  |  |
| 27 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 28 | `create_time` | datetime | 创建时间 |  |  |  |
| 29 | `update_time` | datetime | 更新时间 |  |  |  |

#### 122. 月度到期产品数量规模统计表（`lh_dc_wealth_monthly_expired_prod_stat`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,raising_type,return_type,classifer_name,dimension_name`
- **表说明**：该表用于存储每个月理财公司当月到期的理财产品数量、规模及其占比的统计结果，分发行机构类型、发行机构、募集币种、募集方式、投资性质、风险等级、运作模式、开放类型、期限类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `raising_type` | varchar(40) | 募集方式 | MUL |  |  |
| 6 | `return_type` | varchar(40) | 收益类型 | MUL |  |  |
| 7 | `classifer_name` | varchar(40) | 分类字段名 | MUL |  |  |
| 8 | `dimension_name` | varchar(40) | 分类维度名 |  |  |  |
| 9 | `prod_count` | int(11) | 产品数量 |  |  |  |
| 10 | `prod_count_change_yty` | int(11) | 产品数量同比变化数量 |  |  |  |
| 11 | `prod_count_change_rate_yty` | decimal(20,6) | 产品数量同比变化比例(%) |  |  |  |
| 12 | `prod_count_change_mtm` | int(11) | 产品数量环比变化数量 |  |  |  |
| 13 | `prod_count_change_rate_mtm` | decimal(20,6) | 产品数量环比变化比例(%) |  |  |  |
| 14 | `prod_count_prop` | decimal(20,6) | 产品数量占比(%) |  |  |  |
| 15 | `prod_count_prop_change_yty` | decimal(20,6) | 产品数量占比同比变化(%) |  |  |  |
| 16 | `prod_count_prop_change_mtm` | decimal(20,6) | 产品数量占比环比变化(%) |  |  |  |
| 17 | `balance` | decimal(20,6) | 到期规模(亿元) |  |  |  |
| 18 | `balance_change_yty` | decimal(20,6) | 到期规模同比变化(亿元) |  |  |  |
| 19 | `balance_change_rate_yty` | decimal(20,6) | 到期规模同比变化比例(%) |  |  |  |
| 20 | `balance_change_mtm` | decimal(20,6) | 到期规模环比变化(亿元) |  |  |  |
| 21 | `balance_change_rate_mtm` | decimal(20,6) | 到期规模环比变化比例(%) |  |  |  |
| 22 | `balance_prop` | decimal(20,6) | 到期规模占比(%) |  |  |  |
| 23 | `balance_prop_change_yty` | decimal(20,6) | 到期规模占比同比变化(%) |  |  |  |
| 24 | `balance_prop_change_mtm` | decimal(20,6) | 到期规模占比环比变化(%) |  |  |  |
| 25 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 26 | `create_time` | datetime | 创建时间 |  |  |  |
| 27 | `update_time` | datetime | 更新时间 |  |  |  |

#### 123. 月度到期产品收益统计表（`lh_dc_wealth_monthly_expired_prod_avg_return`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,raising_type,return_type,classifer_name,dimension_name`
- **表说明**：该表用于存储每个月理财公司当月到期的理财产品兑付收益统计结果，分发行机构类型、发行机构、募集币种、募集方式、投资性质、风险等级、运作模式、开放类型、期限类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `raising_type` | varchar(40) | 募集方式 | MUL |  |  |
| 6 | `return_type` | varchar(40) | 收益类型 | MUL |  |  |
| 7 | `classifer_name` | varchar(40) | 分类字段名 | MUL |  |  |
| 8 | `dimension_name` | varchar(40) | 分类维度名 |  |  |  |
| 9 | `avg_payed_return` | decimal(20,6) | 平均兑付收益率(%) |  |  |  |
| 10 | `avg_excessive_return` | decimal(20,6) | 平均超额收益率(%) |  |  |  |
| 11 | `max_payed_return` | decimal(20,6) | 最高兑付收益率(%) |  |  |  |
| 12 | `max_excessive_return` | decimal(20,6) | 最高超额收益率(%) |  |  |  |
| 13 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 14 | `create_time` | datetime | 创建时间 |  |  |  |
| 15 | `update_time` | datetime | 更新时间 |  |  |  |

#### 124. 月度定开产品数量规模统计表（`lh_dc_wealth_monthly_open_prod_stat`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,raising_type,return_type,classifer_name,dimension_name`
- **表说明**：该表用于存储每个月理财公司当月开放兑付的定开型理财产品的数量、规模及其占比的统计结果，分发行机构类型、发行机构、募集币种、募集方式、投资性质、风险等级、运作模式、开放类型、期限类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `raising_type` | varchar(40) | 募集方式 | MUL |  |  |
| 6 | `return_type` | varchar(40) | 收益类型 | MUL |  |  |
| 7 | `classifer_name` | varchar(40) | 分类字段名 | MUL |  |  |
| 8 | `dimension_name` | varchar(40) | 分类维度名 |  |  |  |
| 9 | `prod_count` | int(11) | 产品数量 |  |  |  |
| 10 | `prod_count_change_yty` | int(11) | 产品数量同比变化数量 |  |  |  |
| 11 | `prod_count_change_rate_yty` | decimal(20,6) | 产品数量同比变化比例(%) |  |  |  |
| 12 | `prod_count_change_mtm` | int(11) | 产品数量环比变化数量 |  |  |  |
| 13 | `prod_count_change_rate_mtm` | decimal(20,6) | 产品数量环比变化比例(%) |  |  |  |
| 14 | `prod_count_prop` | decimal(20,6) | 产品数量占比(%) |  |  |  |
| 15 | `prod_count_prop_change_yty` | decimal(20,6) | 产品数量占比同比变化(%) |  |  |  |
| 16 | `prod_count_prop_change_mtm` | decimal(20,6) | 产品数量占比环比变化(%) |  |  |  |
| 17 | `balance` | decimal(20,6) | 存续规模(亿元) |  |  |  |
| 18 | `balance_change_yty` | decimal(20,6) | 存续规模同比变化(亿元) |  |  |  |
| 19 | `balance_change_rate_yty` | decimal(20,6) | 存续规模同比变化比例(%) |  |  |  |
| 20 | `balance_change_mtm` | decimal(20,6) | 存续规模环比变化(亿元) |  |  |  |
| 21 | `balance_change_rate_mtm` | decimal(20,6) | 存续规模环比变化比例(%) |  |  |  |
| 22 | `balance_prop` | decimal(20,6) | 存续规模占比(%) |  |  |  |
| 23 | `balance_prop_change_yty` | decimal(20,6) | 存续规模占比同比变化(%) |  |  |  |
| 24 | `balance_prop_change_mtm` | decimal(20,6) | 存续规模占比环比变化(%) |  |  |  |
| 25 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 26 | `create_time` | datetime | 创建时间 |  |  |  |
| 27 | `update_time` | datetime | 更新时间 |  |  |  |

#### 125. 月度破净产品数量与规模统计（`lh_dc_wealth_monthly_below1_prod_stat`）

- **业务主键**：`calculate_date,issue_org_type,issue_org,raising_type,classifer_name,dimension_name`
- **表说明**：该表用于存储每个月月末理财公司成立满3个月的存续理财产品破净数量及其占比的统计结果，分发行机构类型、发行机构、募集方式、投资性质、风险等级、运作模式、开放类型、期限类型等维度统计

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 主键ID | PRI |  |  |
| 2 | `calculate_date` | date | 统计日期 | MUL |  |  |
| 3 | `issue_org_type` | varchar(40) | 发行机构类型 | MUL |  |  |
| 4 | `issue_org` | varchar(40) | 发行机构 |  |  |  |
| 5 | `raising_type` | varchar(40) | 募集方式 | MUL |  |  |
| 6 | `classifer_name` | varchar(40) | 分类字段名 | MUL |  |  |
| 7 | `dimension_name` | varchar(40) | 分类维度名 |  |  |  |
| 8 | `full_3m_prod_count` | int(11) | 成立满3个月产品数量 |  |  |  |
| 9 | `below1_prod_count` | int(11) | 破净产品数量 |  |  |  |
| 10 | `below1_prod_count_change_yty` | int(11) | 破净产品数量同比变化数量 |  |  |  |
| 11 | `below1_prod_count_change_rate_yty` | decimal(20,6) | 破净产品数量同比变化比例(%) |  |  |  |
| 12 | `below1_prod_count_change_mtm` | int(11) | 破净产品数量环比变化数量 |  |  |  |
| 13 | `below1_prod_count_change_rate_mtm` | decimal(20,6) | 破净产品数量环比变化比例(%) |  |  |  |
| 14 | `below1_prop` | decimal(20,6) | 破净产品数量占比(%) |  |  |  |
| 15 | `below1_prop_change_yty` | decimal(20,6) | 破净产品数量占比同比变化(%) |  |  |  |
| 16 | `below1_prop_change_mtm` | decimal(20,6) | 破净产品数量占比环比变化(%) |  |  |  |
| 17 | `valid` | int(11) | 是否有效（1: 有效, 0: 无效） |  |  |  |
| 18 | `create_time` | datetime | 创建时间 |  |  |  |
| 19 | `update_time` | datetime | 更新时间 |  |  |  |

#### 126. 非标资产存续统计表（`lh_dc_wealth_asset_details_non_scale`）

- **业务主键**：`calculate_date,product_code`
- **表说明**：该表用于存储每个月月末理财产品存续非标资产数据。根据非标资产变更公告、投资管理报告等公告内容，以及剩余融资期限计算每个月月末非标资产的存续状态。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 3 | `product_code` | varchar(64) | 产品登记编码 | MUL | 关联lh_dc_wealth_product表的product_code，获取母产品基本信息 |  |
| 4 | `product_name` | varchar(255) | 理财产品名称 |  |  |  |
| 5 | `org_id` | int(11) | 发行机构id | MUL | 关联lh_dc_wealth_org表的id，获取发行机构的基本信息 |  |
| 6 | `project_name` | varchar(255) | 项目名称 |  |  |  |
| 7 | `project_code` | varchar(100) | 项目代码 |  |  |  |
| 8 | `customer` | varchar(1000) | 融资客户 |  |  |  |
| 9 | `transaction_structure_model` | varchar(255) | 交易结构/投资模式 |  |  |  |
| 10 | `asset_amount` | decimal(20,4) | 存续规模(元) |  |  |  |
| 11 | `change_amount` | decimal(19,2) | 变动规模(元) |  |  |  |
| 12 | `remaining_financing_period` | double | 剩余融资期限(月) |  |  |  |
| 13 | `return_of_assets` | decimal(7,4) | 资产收益率 |  |  |  |
| 14 | `risk_status` | varchar(100) | 风险状况 |  |  |  |
| 15 | `risk_status_std` | int(11) | 风险状况标准值(1:正常,2:其他,3:未披露) |  |  |  |
| 16 | `proportion_of_portfolio` | decimal(5,2) | 组合占比(%) |  |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |
| 19 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 127. 创新案例数据表（`lh_dc_wealth_innovation_case`）

- **业务主键**：`innovation_code,innovation_type1_id,innovation_type2_id`
- **表说明**：该表为理财产品母产品维度的创新案例数据。创新案例是指联信智评对市场上具有一定创新性理财产品进行案例分析，不包含同类所有产品。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(19) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID |  |  |  |
| 3 | `innovation_code` | varchar(64) | 创新案例编码 |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `innovation_name` | varchar(255) | 创新案例名称 |  |  |  |
| 5 | `innovation_type1_id` | int(11) | 创新案例一级标签id |  |  |  |
| 6 | `innovation_type1` | varchar(255) | 创新案例一级标签 |  |  |  |
| 7 | `innovation_type2_id` | int(11) | 创新案例二级标签id |  |  |  |
| 8 | `innovation_type2` | varchar(255) | 创新案例二级标签 |  |  |  |
| 9 | `innovation_statement` | text | 创新案例点评 |  |  |  |
| 10 | `valid` | tinyint(2) | 是否有效（1:有效，0：失效） |  |  |  |
| 11 | `create_time` | datetime | 创建日期 |  |  |  |
| 12 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 128. 母产品维度标签表（`lh_dc_wealth_tag_product_code`）

- **业务主键**：`product_code,tag_code`
- **表说明**：该表为理财产品母产品维度的特殊产品标签数据，如混合估值法产品、摊余成本法产品、FOF产品、存款及存单产品等。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `product_code` | varchar(64) | 产品登记编码 |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `product_name` | varchar(1000) | 产品名称 |  |  |  |
| 4 | `org_id` | int(11) | 发行机构 |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 5 | `tag_code` | varchar(100) | 产品标签 |  | 联lh_dc_wealth_constant_dict字典表，并筛选dict_type='tag_code'，获取字典值 |  |
| 6 | `valid` | tinyint(4) | 是否有效(1有效,0无效) |  |  |  |
| 7 | `create_time` | datetime | 创建日期 |  |  |  |
| 8 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 129. 子产品维度标签表（`lh_dc_wealth_tag_sale_code`）

- **业务主键**：`product_code,sale_code,tag_code`
- **表说明**：该表为理财产品子产品维度的特殊产品标签数据，主要包含新客专属产品、个人养老金产品、养老产品、定投产品等标签。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sale_code` | varchar(64) | 销售代码 | MUL | 关联lh_dc_wealth_sub_product的product_code+sale_code，获取子产品信息 |  |
| 3 | `product_code` | varchar(64) | 产品登记编码 |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `product_name` | varchar(1000) | 产品名称 |  |  |  |
| 5 | `org_id` | int(11) | 发行机构 |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |  |
| 6 | `tag_code` | varchar(100) | 产品标签 |  | 联lh_dc_wealth_constant_dict字典表，并筛选dict_type='tag_code'，获取字典值 |  |
| 7 | `valid` | tinyint(4) | 是否有效(1有效,0无效) |  |  |  |
| 8 | `create_time` | datetime | 创建日期 |  |  |  |
| 9 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 130. 智评指数基本信息表（`lh_dc_wealth_zp_index`）

- **业务主键**：`id`
- **表说明**：该表为联合智评编制的智评指数基本信息数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(19) | 自增id | PRI | 关联lh_dc_wealth_zp_index_detail的zp_index_id，获取智评指数的历史数据 |  |
| 2 | `index_name` | int(11) | 指数类型(字典"zp_index") |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='zp_index'，获取字典值 |  |
| 3 | `index_item` | varchar(200) | 指数名称 |  |  |  |
| 4 | `item_order` | int(11) | 指数排序 |  |  |  |
| 5 | `index_desc` | text | 指数简介 |  |  |  |
| 6 | `oss_url` | varchar(255) | 指数编制说明文档oss地址 |  |  |  |
| 7 | `index_short_name` | varchar(100) | 指数简称 |  |  |  |
| 8 | `zp_index_code` | varchar(20) | 智评指数代码 |  |  |  |
| 9 | `publish_date` | date | 发布日期 |  |  |  |
| 10 | `base_date` | date | 基准日 |  |  |  |
| 11 | `gpa` | varchar(40) | 绩点 |  |  |  |
| 12 | `weight_type` | varchar(40) | 加权方式 |  |  |  |
| 13 | `valid` | tinyint(2) | 是否有效:0=失效;1=有效 |  |  |  |
| 14 | `create_time` | datetime | 创建日期 |  |  |  |
| 15 | `update_time` | datetime | 更新时间 | MUL |  |  |
| 13 | `is_display` | tinyint(4) | 是否展示(1是,0否), 非业务字段, 不对外同步 |  |  | 实库新增 |

#### 131. 智评指数历史数据表（`lh_dc_wealth_zp_index_detail`）

- **业务主键**：`zp_index_id,index_date`
- **表说明**：该表为联合智评编制的智评指数的历史数据。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(19) | 自增id | PRI |  |  |
| 2 | `zp_index_id` | bigint(19) | 主表id | MUL | 关联lh_dc_wealth_zp_index的zp_index_id，获取智评指数的基本信息 |  |
| 3 | `index_date` | date | 指数日期 |  |  |  |
| 4 | `index_value` | decimal(20,8) | 指数值 |  |  |  |
| 5 | `yield_thirty` | decimal(20,8) | 近1个月年化收益率（%） |  |  |  |
| 6 | `yield_ninety` | decimal(20,8) | 近3个月年化收益率（%） |  |  |  |
| 7 | `yield_half_year` | decimal(20,8) | 近6个月年化收益率（%） |  |  |  |
| 8 | `yield_one_year` | decimal(20,8) | 近一年收益率（%） |  |  |  |
| 9 | `max_drawdown_thirty` | decimal(20,8) | 近1个月最大回撤 |  |  |  |
| 10 | `max_drawdown_ninety` | decimal(20,8) | 近3个月最大回撤 |  |  |  |
| 11 | `max_drawdown_half_year` | decimal(20,8) | 近6个月最大回撤 |  |  |  |
| 12 | `max_drawdown_one_year` | decimal(20,8) | 近一年最大回撤 |  |  |  |
| 13 | `valid` | tinyint(2) | 是否有效:0=失效;1=有效 |  |  |  |
| 14 | `create_time` | datetime | 创建日期 |  |  |  |
| 15 | `update_time` | datetime | 更新时间 | MUL |  |  |

#### 132. 理财产品年化单利收益率排名表_年份分表（`lh_dc_wealth_simple_return_ranking_2023-2027`）

- **业务主键**：`product_code,rank_date`
- **表说明**：该表用来存储理财产品母产品登记编码维度，每月同类或同类同期限的年化单利收益率排名，时间范围：7日、1个月、3个月、6个月、一年、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_simple_return_ranking_2023`、`lh_dc_wealth_simple_return_ranking_2024`、`lh_dc_wealth_simple_return_ranking_2025`、`lh_dc_wealth_simple_return_ranking_2026`、`lh_dc_wealth_simple_return_ranking_2027`
- **同名副本**：calculation_metric（2 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `sub_id` | varchar(64) | 产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息。排名表为母产品维度数据，因此虽然有sub_id字段，但仅包含部分子产品基本信息表的sub_id。 |  |
| 3 | `product_code` | varchar(64) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `rank_date` | date | 排名日期 | MUL |  |  |
| 5 | `product_type` | int(11) | 同类产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='lh_secondary_classification_code1'，获取字典值 |  |
| 6 | `sp_seven_day_simple_return_rank` | int(11) | 同类产品近7日年化收益率排名 |  |  |  |
| 7 | `sp_month_simple_return_rank` | int(11) | 同类产品近1个月年化收益率排名 |  |  |  |
| 8 | `sp_quarter_simple_return_rank` | int(11) | 同类产品近3个月年化收益率排名 |  |  |  |
| 9 | `sp_half_simple_return_rank` | int(11) | 同类产品近6个月年化收益率排名 |  |  |  |
| 10 | `sp_one_year_simple_return_rank` | int(11) | 同类产品近1年年化收益率排名 |  |  |  |
| 11 | `sp_establishment_simple_return_rank` | int(11) | 同类产品成立以来年化收益率排名 |  |  |  |
| 12 | `product_and_period_type` | int(11) | 同类同期限产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_type'，获取字典值 |  |
| 13 | `spp_seven_day_simple_return_rank` | int(11) | 同类同期限产品近7日年化收益率排名 |  |  |  |
| 14 | `spp_month_simple_return_rank` | int(11) | 同类同期限产品近1个月年化收益率排名 |  |  |  |
| 15 | `spp_quarter_simple_return_rank` | int(11) | 同类同期限产品近3个月年化收益率排名 |  |  |  |
| 16 | `spp_half_simple_return_rank` | int(11) | 同类同期限产品近6个月年化收益率排名 |  |  |  |
| 17 | `spp_one_year_simple_return_rank` | int(11) | 同类同期限产品近1年年化收益率排名 |  |  |  |
| 18 | `spp_establishment_simple_return_rank` | int(11) | 同类同期限产品成立以来年化收益率排名 |  |  |  |
| 19 | `valid` | tinyint(4) | 是否有效（1、有效、0：失效） |  |  |  |
| 20 | `update_time` | datetime |  | MUL |  |  |
| 21 | `create_time` | datetime |  |  |  |  |

#### 133. 理财产品年化复利收益率排名表_年份分表（`lh_dc_wealth_compound_return_ranking_2023-2027`）

- **业务主键**：`product_code,rank_date`
- **表说明**：该表用来存储理财产品母产品登记编码维度，每月同类或同类同期限的年化复利收益率排名，时间范围：7日、1个月、3个月、6个月、一年、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_compound_return_ranking_2023`、`lh_dc_wealth_compound_return_ranking_2024`、`lh_dc_wealth_compound_return_ranking_2025`、`lh_dc_wealth_compound_return_ranking_2026`、`lh_dc_wealth_compound_return_ranking_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `sub_id` | varchar(64) | 产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息。排名表为母产品维度数据，因此虽然有sub_id字段，但仅包含部分子产品基本信息表的sub_id。 |  |
| 3 | `product_code` | varchar(64) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `rank_date` | date | 排名日期 | MUL |  |  |
| 5 | `product_type` | int(11) | 同类产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='lh_secondary_classification_code1'，获取字典值 |  |
| 6 | `sp_seven_day_compound_return_rank` | int(11) | 同类产品近7日年化收益率排名 |  |  |  |
| 7 | `sp_month_compound_return_rank` | int(11) | 同类产品近1个月年化收益率排名 |  |  |  |
| 8 | `sp_quarter_compound_return_rank` | int(11) | 同类产品近3个月年化收益率排名 |  |  |  |
| 9 | `sp_half_compound_return_rank` | int(11) | 同类产品近6个月年化收益率排名 |  |  |  |
| 10 | `sp_one_year_compound_return_rank` | int(11) | 同类产品近1年年化收益率排名 |  |  |  |
| 11 | `sp_establishment_compound_return_rank` | int(11) | 同类产品成立以来年化收益率排名 |  |  |  |
| 12 | `product_and_period_type` | int(11) | 同类同期限产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_type'，获取字典值 |  |
| 13 | `spp_seven_day_compound_return_rank` | int(11) | 同类同期限产品近7日年化收益率排名 |  |  |  |
| 14 | `spp_month_compound_return_rank` | int(11) | 同类同期限产品近1个月年化收益率排名 |  |  |  |
| 15 | `spp_quarter_compound_return_rank` | int(11) | 同类同期限产品近3个月年化收益率排名 |  |  |  |
| 16 | `spp_half_compound_return_rank` | int(11) | 同类同期限产品近6个月年化收益率排名 |  |  |  |
| 17 | `spp_one_year_compound_return_rank` | int(11) | 同类同期限产品近1年年化收益率排名 |  |  |  |
| 18 | `spp_establishment_compound_return_rank` | int(11) | 同类同期限产品成立以来年化收益率排名 |  |  |  |
| 19 | `valid` | tinyint(4) | 是否有效（1、有效、0：失效） |  |  |  |
| 20 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 21 | `create_time` | datetime | 创建日期 |  |  |  |

#### 134. 理财产品最大回撤排名表_年份分表（`lh_dc_wealth_max_drawdown_ranking_2023-2027`）

- **业务主键**：`product_code,rank_date`
- **表说明**：该表用来存储理财产品母产品登记编码维度每月同类或同类同期限的最大回撤率排名，时间范围：1个月、3个月、6个月、一年、成立以来。
- **年份分表**：实库按年拆分为 `lh_dc_wealth_max_drawdown_ranking_2023`、`lh_dc_wealth_max_drawdown_ranking_2024`、`lh_dc_wealth_max_drawdown_ranking_2025`、`lh_dc_wealth_max_drawdown_ranking_2026`、`lh_dc_wealth_max_drawdown_ranking_2027`
- **同名副本**：calculation_metric（2 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `sub_id` | varchar(64) | 产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息。排名表为母产品维度数据，因此虽然有sub_id字段，但仅包含部分子产品基本信息表的sub_id。 |  |
| 3 | `product_code` | varchar(64) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `rank_date` | date | 排名日期 | MUL |  |  |
| 5 | `product_type` | int(11) | 同类产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='lh_secondary_classification_code1'，获取字典值 |  |
| 6 | `sp_month_max_drawdown_rank` | int(11) | 同类产品近1个月最大回撤排名 |  |  |  |
| 7 | `sp_quarter_max_drawdown_rank` | int(11) | 同类产品近3个月最大回撤排名 |  |  |  |
| 8 | `sp_half_max_drawdown_rank` | int(11) | 同类产品近6个月最大回撤排名 |  |  |  |
| 9 | `sp_one_year_max_drawdown_rank` | int(11) | 同类产品近1年最大回撤排名 |  |  |  |
| 10 | `sp_establishment_max_drawdown_rank` | int(11) | 同类产品成立以来最大回撤排名 |  |  |  |
| 11 | `product_and_period_type` | int(11) | 同类同期限产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_type'，获取字典值 |  |
| 12 | `spp_month_max_drawdown_rank` | int(11) | 同类同期限产品近1个月最大回撤排名 |  |  |  |
| 13 | `spp_quarter_max_drawdown_rank` | int(11) | 同类同期限产品近3个月最大回撤排名 |  |  |  |
| 14 | `spp_half_max_drawdown_rank` | int(11) | 同类同期限产品近6个月最大回撤排名 |  |  |  |
| 15 | `spp_one_year_max_drawdown_rank` | int(11) | 同类同期限产品近1年最大回撤排名 |  |  |  |
| 16 | `spp_establishment_max_drawdown_rank` | int(11) | 同类同期限产品成立以来最大回撤排名 |  |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（1、有效、0：失效） |  |  |  |
| 18 | `update_time` | datetime |  | MUL |  |  |
| 19 | `create_time` | datetime |  |  |  |  |

#### 135. 理财产品波动率排名表_年份分表（`lh_dc_wealth_volatility_ranking_2023-2027`）

- **业务主键**：`product_code,rank_date`
- **表说明**：该表用来存储理财产品母产品的登记编码维度，每月同类或同类同期限的波动率排名，时间范围：1个月、3个月、6个月、一年、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_volatility_ranking_2023`、`lh_dc_wealth_volatility_ranking_2024`、`lh_dc_wealth_volatility_ranking_2025`、`lh_dc_wealth_volatility_ranking_2026`、`lh_dc_wealth_volatility_ranking_2027`
- **同名副本**：calculation_metric（2 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `sub_id` | varchar(64) | 产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息。排名表为母产品维度数据，因此虽然有sub_id字段，但仅包含部分子产品基本信息表的sub_id。 |  |
| 3 | `product_code` | varchar(64) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `rank_date` | date | 排名日期 | MUL |  |  |
| 5 | `product_type` | int(11) | 同类产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='lh_secondary_classification_code1'，获取字典值 |  |
| 6 | `sp_month_volatility_rank` | int(11) | 同类产品近1个月波动率排名 |  |  |  |
| 7 | `sp_quarter_volatility_rank` | int(11) | 同类产品近3个月波动率排名 |  |  |  |
| 8 | `sp_half_volatility_rank` | int(11) | 同类产品近6个月波动率排名 |  |  |  |
| 9 | `sp_one_year_volatility_rank` | int(11) | 同类产品近1年波动率排名 |  |  |  |
| 10 | `sp_establishment_volatility_rank` | int(11) | 同类产品成立以来波动率排名 |  |  |  |
| 11 | `product_and_period_type` | int(11) | 同类同期限产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_type'，获取字典值 |  |
| 12 | `spp_month_volatility_rank` | int(11) | 同类同期限产品近1个月波动率排名 |  |  |  |
| 13 | `spp_quarter_volatility_rank` | int(11) | 同类同期限产品近3个月波动率排名 |  |  |  |
| 14 | `spp_half_volatility_rank` | int(11) | 同类同期限产品近6个月波动率排名 |  |  |  |
| 15 | `spp_one_year_volatility_rank` | int(11) | 同类同期限产品近1年波动率排名 |  |  |  |
| 16 | `spp_establishment_volatility_rank` | int(11) | 同类同期限产品成立以来波动率排名 |  |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（1、有效、0：失效） |  |  |  |
| 18 | `update_time` | datetime |  | MUL |  |  |
| 19 | `create_time` | datetime |  |  |  |  |

#### 136. 理财产品下行波动率排名表_年份分表（`lh_dc_wealth_downward_volatility_ranking_2023-2027`）

- **业务主键**：`product_code,rank_date`
- **表说明**：该表用来存储理财产品母产品登记编码维度每月同类或同类同期限的下行波动率排名，时间范围：1个月、3个月、6个月、一年、成立以来。
- **年份分表**：实库按年拆分为 `lh_dc_wealth_downward_volatility_ranking_2023`、`lh_dc_wealth_downward_volatility_ranking_2024`、`lh_dc_wealth_downward_volatility_ranking_2025`、`lh_dc_wealth_downward_volatility_ranking_2026`、`lh_dc_wealth_downward_volatility_ranking_2027`
- **同名副本**：calculation_metric（2 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `sub_id` | varchar(64) | 产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息。排名表为母产品维度数据，因此虽然有sub_id字段，但仅包含部分子产品基本信息表的sub_id。 |  |
| 3 | `product_code` | varchar(64) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `rank_date` | date | 排名日期 | MUL |  |  |
| 5 | `product_type` | int(11) | 该产品所属的同类产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='lh_secondary_classification_code1'，获取字典值 |  |
| 6 | `sp_month_downward_volatility_rank` | int(11) | 同类产品近1个月下行波动率排名 |  |  |  |
| 7 | `sp_quarter_downward_volatility_rank` | int(11) | 同类产品近3个月下行波动率排名 |  |  |  |
| 8 | `sp_half_downward_volatility_rank` | int(11) | 同类产品近6个月下行波动率排名 |  |  |  |
| 9 | `sp_one_year_downward_volatility_rank` | int(11) | 同类产品近1年下行波动率排名 |  |  |  |
| 10 | `sp_establishment_downward_volatility_rank` | int(11) | 同类产品成立以来下行波动率排名 |  |  |  |
| 11 | `product_and_period_type` | int(11) | 同类同期限产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_type'，获取字典值 |  |
| 12 | `spp_month_downward_volatility_rank` | int(11) | 同类同期限产品近1个月下行波动率排名 |  |  |  |
| 13 | `spp_quarter_downward_volatility_rank` | int(11) | 同类同期限产品近3个月下行波动率排名 |  |  |  |
| 14 | `spp_half_downward_volatility_rank` | int(11) | 同类同期限产品近6个月下行波动率排名 |  |  |  |
| 15 | `spp_one_year_downward_volatility_rank` | int(11) | 同类同期限产品近1年下行波动率排名 |  |  |  |
| 16 | `spp_establishment_downward_volatility_rank` | int(11) | 同类同期限产品成立以来下行波动率排名 |  |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（1、有效、0：失效） |  |  |  |
| 18 | `create_time` | datetime |  |  |  |  |
| 19 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 137. 理财产品夏普比率排名表_年份分表（`lh_dc_wealth_sharpe_ranking_2023-2027`）

- **业务主键**：`product_code,rank_date`
- **表说明**：该表用来存储理财产品母产品登记编码维度，每月同类或同类同期限的夏普比率排名，时间范围：1个月、3个月、6个月、一年、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_sharpe_ranking_2023`、`lh_dc_wealth_sharpe_ranking_2024`、`lh_dc_wealth_sharpe_ranking_2025`、`lh_dc_wealth_sharpe_ranking_2026`、`lh_dc_wealth_sharpe_ranking_2027`
- **同名副本**：calculation_metric（2 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `sub_id` | varchar(64) | 产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息。排名表为母产品维度数据，因此虽然有sub_id字段，但仅包含部分子产品基本信息表的sub_id。 |  |
| 3 | `product_code` | varchar(64) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `rank_date` | date | 排名日期 | MUL |  |  |
| 5 | `product_type` | int(11) | 同类产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='lh_secondary_classification_code1'，获取字典值 |  |
| 6 | `sp_month_sharpe_rank` | int(11) | 同类产品近1个月夏普比率排名 |  |  |  |
| 7 | `sp_quarter_sharpe_rank` | int(11) | 同类产品近3个月夏普比率排名 |  |  |  |
| 8 | `sp_half_sharpe_rank` | int(11) | 同类产品近6个月夏普比率排名 |  |  |  |
| 9 | `sp_one_year_sharpe_rank` | int(11) | 同类产品近1年夏普比率排名 |  |  |  |
| 10 | `sp_establishment_sharpe_rank` | int(11) | 同类产品成立以来夏普比率排名 |  |  |  |
| 11 | `product_and_period_type` | int(11) | 同类同期限产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_type'，获取字典值 |  |
| 12 | `spp_month_sharpe_rank` | int(11) | 同类同期限产品近1个月夏普比率排名 |  |  |  |
| 13 | `spp_quarter_sharpe_rank` | int(11) | 同类同期限产品近3个月夏普比率排名 |  |  |  |
| 14 | `spp_half_sharpe_rank` | int(11) | 同类同期限产品近6个月夏普比率排名 |  |  |  |
| 15 | `spp_one_year_sharpe_rank` | int(11) | 同类同期限产品近1年夏普比率排名 |  |  |  |
| 16 | `spp_establishment_sharpe_rank` | int(11) | 同类同期限产品成立以来夏普比率排名 |  |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（1、有效、0：失效） |  |  |  |
| 18 | `update_time` | datetime |  | MUL |  |  |
| 19 | `create_time` | datetime |  |  |  |  |

#### 138. 理财产品卡玛比率排名表_年份分表（`lh_dc_wealth_calmar_ranking_2023-2027`）

- **业务主键**：`product_code,rank_date`
- **表说明**：该表用来存储理财产品母产品登记编码维度每月同类或同类同期限的卡玛比率排名，时间范围：1个月、3个月、6个月、一年、成立以来。
- **年份分表**：实库按年拆分为 `lh_dc_wealth_calmar_ranking_2023`、`lh_dc_wealth_calmar_ranking_2024`、`lh_dc_wealth_calmar_ranking_2025`、`lh_dc_wealth_calmar_ranking_2026`、`lh_dc_wealth_calmar_ranking_2027`
- **同名副本**：calculation_metric（2 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `sub_id` | varchar(64) | 产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息。排名表为母产品维度数据，因此虽然有sub_id字段，但仅包含部分子产品基本信息表的sub_id。 |  |
| 3 | `product_code` | varchar(64) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `rank_date` | date | 排名日期 | MUL |  |  |
| 5 | `product_type` | int(11) | 同类产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='lh_secondary_classification_code1'，获取字典值 |  |
| 6 | `sp_month_calmar_rank` | int(11) | 同类产品近1个月卡玛比率排名 |  |  |  |
| 7 | `sp_quarter_calmar_rank` | int(11) | 同类产品近3个月卡玛比率排名 |  |  |  |
| 8 | `sp_half_calmar_rank` | int(11) | 同类产品近6个月卡玛比率排名 |  |  |  |
| 9 | `sp_one_year_calmar_rank` | int(11) | 同类产品近一年卡玛比率排名 |  |  |  |
| 10 | `sp_establishment_calmar_rank` | int(11) | 同类产品成立以来卡玛比率排名 |  |  |  |
| 11 | `product_and_period_type` | int(11) | 同类同期限产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_type'，获取字典值 |  |
| 12 | `spp_month_calmar_rank` | int(11) | 同类同期限产品近1个月卡玛比率排名 |  |  |  |
| 13 | `spp_quarter_calmar_rank` | int(11) | 同类同期限产品近3个月卡玛比率排名 |  |  |  |
| 14 | `spp_half_calmar_rank` | int(11) | 同类同期限产品近6个月卡玛比率排名 |  |  |  |
| 15 | `spp_one_year_calmar_rank` | int(11) | 同类同期限产品近1年卡玛比率排名 |  |  |  |
| 16 | `spp_establishment_calmar_rank` | int(11) | 同类同期限产品成立以来卡玛比率排名 |  |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（1、有效、0：失效） |  |  |  |
| 18 | `create_time` | datetime |  |  |  |  |
| 19 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 139. 理财产品索提诺比率排名表_年份分表（`lh_dc_wealth_sortino_ranking_2023-2027`）

- **业务主键**：`product_code,rank_date`
- **表说明**：该表用来存储理财产品母产品登记编码维度每月同类或同类同期限的索提诺比率排名，时间范围：1个月、3个月、6个月、一年、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_sortino_ranking_2023`、`lh_dc_wealth_sortino_ranking_2024`、`lh_dc_wealth_sortino_ranking_2025`、`lh_dc_wealth_sortino_ranking_2026`、`lh_dc_wealth_sortino_ranking_2027`
- **同名副本**：calculation_metric（2 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(19) | 主键 | PRI |  |  |
| 2 | `sub_id` | varchar(64) | 产品ID |  | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息。排名表为母产品维度数据，因此虽然有sub_id字段，但仅包含部分子产品基本信息表的sub_id。 |  |
| 3 | `product_code` | varchar(64) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `rank_date` | date | 排名日期 | MUL |  |  |
| 5 | `product_type` | int(255) | 同类产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='lh_secondary_classification_code1'，获取字典值 |  |
| 6 | `sp_month_sortino_rank` | int(255) | 同类产品近1个月索提诺比率排名 |  |  |  |
| 7 | `sp_quarter_sortino_rank` | int(255) | 同类产品近3个月索提诺比率排名 |  |  |  |
| 8 | `sp_half_sortino_rank` | int(255) | 同类产品近6个月索提诺比率排名 |  |  |  |
| 9 | `sp_one_year_sortino_rank` | int(255) | 同类产品近一年索提诺比率排名 |  |  |  |
| 10 | `sp_establishment_sortino_rank` | int(255) | 同类产品成立以来索提诺比率排名 |  |  |  |
| 11 | `product_and_period_type` | int(255) | 同类同期限产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_type'，获取字典值 |  |
| 12 | `spp_month_sortino_rank` | int(255) | 同类同期限产品近1个月索提诺比率排名 |  |  |  |
| 13 | `spp_quarter_sortino_rank` | int(255) | 同类同期限产品近3个月索提诺比率排名 |  |  |  |
| 14 | `spp_half_sortino_rank` | int(255) | 同类同期限产品近6个月索提诺比率排名 |  |  |  |
| 15 | `spp_one_year_sortino_rank` | int(255) | 同类同期限产品近1年索提诺比率排名 |  |  |  |
| 16 | `spp_establishment_sortino_rank` | int(255) | 同类同期限产品成立以来索提诺比率排名 |  |  |  |
| 17 | `valid` | tinyint(2) | 是否有效(1、有效、0:失效) |  |  |  |
| 18 | `update_time` | datetime |  | MUL |  |  |
| 19 | `create_time` | datetime |  |  |  |  |

#### 140. 理财产品信息比率排名表_年份分表（`lh_dc_wealth_information_ratio_ranking_2023-2027`）

- **业务主键**：`product_code,rank_date`
- **表说明**：该表用来存储理财产品母产品登记编码维度每月同类或同类同期限的信息比率排名，时间范围：7日、1个月、3个月、6个月、一年、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_information_ratio_ranking_2023`、`lh_dc_wealth_information_ratio_ranking_2024`、`lh_dc_wealth_information_ratio_ranking_2025`、`lh_dc_wealth_information_ratio_ranking_2026`、`lh_dc_wealth_information_ratio_ranking_2027`
- **同名副本**：calculation_metric（4 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息。排名表为母产品维度数据，因此虽然有sub_id字段，但仅包含部分子产品基本信息表的sub_id。 |  |
| 3 | `product_code` | varchar(64) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `rank_date` | date | 排名日期 | MUL |  |  |
| 5 | `product_type` | int(11) | 同类产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='lh_secondary_classification_code1'，获取字典值 |  |
| 6 | `sp_month_ir_rank` | int(11) | 同类产品近1个月信息比率排名 |  |  |  |
| 7 | `sp_quarter_ir_rank` | int(11) | 同类产品近3个月信息比率排名 |  |  |  |
| 8 | `sp_half_ir_rank` | int(11) | 同类产品近6个月信息比率排名 |  |  |  |
| 9 | `sp_one_year_ir_rank` | int(11) | 同类产品近1年信息比率排名 |  |  |  |
| 10 | `sp_establishment_ir_rank` | int(11) | 同类产品成立以来信息比率排名 |  |  |  |
| 11 | `product_and_period_type` | int(11) | 同类同期限产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_type'，获取字典值 |  |
| 12 | `spp_month_ir_rank` | int(11) | 同类同期限产品近1个月信息比率排名 |  |  |  |
| 13 | `spp_quarter_ir_rank` | int(11) | 同类同期限产品近3个月信息比率排名 |  |  |  |
| 14 | `spp_half_ir_rank` | int(11) | 同类同期限产品近6个月信息比率排名 |  |  |  |
| 15 | `spp_one_year_ir_rank` | int(11) | 同类同期限产品近1年信息比率排名 |  |  |  |
| 16 | `spp_establishment_ir_rank` | int(11) | 同类同期限产品成立以来信息比率排名 |  |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 18 | `create_time` | datetime | 创建日期 |  |  |  |
| 19 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 141. 理财产品开放周期指标排名表_年份分表（`lh_dc_wealth_open_period_index_ranking_2023-2027`）

- **业务主键**：`product_code,rank_date`
- **表说明**：该表用来存储理财产品母产品登记编码维度，每月同类或同类同期限的投资周期指标排名，时间范围：最近一个投资周期
- **年份分表**：实库按年拆分为 `lh_dc_wealth_open_period_index_ranking_2023`、`lh_dc_wealth_open_period_index_ranking_2024`、`lh_dc_wealth_open_period_index_ranking_2025`、`lh_dc_wealth_open_period_index_ranking_2026`、`lh_dc_wealth_open_period_index_ranking_2027`
- **同名副本**：calculation_metric（2 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 主键 | PRI |  |  |
| 2 | `sub_id` | varchar(64) | 产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息。排名表为母产品维度数据，因此虽然有sub_id字段，但仅包含部分子产品基本信息表的sub_id。 |  |
| 3 | `product_code` | varchar(64) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 4 | `rank_date` | date | 排名日期 | MUL |  |  |
| 5 | `product_type` | int(11) | 同类产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='lh_secondary_classification_code1'，获取字典值 |  |
| 6 | `sp_period_annualized_simple_return_rank` | int(11) | 同类产品最近一个投资周期收益率排名 |  |  |  |
| 7 | `sp_period_max_drawdown_rank` | int(11) | 同类产品最近一个投资周期最大回撤排名 |  |  |  |
| 8 | `product_and_period_type` | int(11) | 同类同期限产品分类 |  | 关联lh_dc_wealth_constant_dict字典表，并筛选dict_type='product_type'，获取字典值 |  |
| 9 | `spp_period_annualized_simple_return_rank` | int(11) | 同类同期限产品最近一个投资周期收益率排名 |  |  |  |
| 10 | `spp_period_max_drawdown_rank` | int(11) | 同类同期限产品最近一个投资周期最大回撤排名 |  |  |  |
| 11 | `sp_period_volatility_rank` | int(11) | 同类产品最近一个投资周期波动率排名 |  |  |  |
| 12 | `spp_period_volatility_rank` | int(11) | 同类同期限产品最近一个投资周期波动率排名 |  |  |  |
| 13 | `sp_period_downward_volatility_rank` | int(11) | 同类产品最近一个投资周期下行波动率排名 |  |  |  |
| 14 | `spp_period_downward_volatility_rank` | int(11) | 同类同期限产品最近一个投资周期下行波动率排名 |  |  |  |
| 15 | `sp_period_sharpe_rank` | int(11) | 同类产品最近一个投资周期夏普比率排名 |  |  |  |
| 16 | `spp_period_sharpe_rank` | int(11) | 同类同期限产品最近一个投资周期夏普比率排名 |  |  |  |
| 17 | `sp_period_calmar_rank` | int(11) | 同类产品最近一个投资周期卡玛比率排名 |  |  |  |
| 18 | `spp_period_calmar_rank` | int(11) | 同类同期限产品最近一个投资周期卡玛比率排名 |  |  |  |
| 19 | `valid` | tinyint(4) | 是否有效（1、有效、0：失效） |  |  |  |
| 20 | `update_time` | datetime |  | MUL |  |  |
| 21 | `spp_period_sortino_rank` | int(11) | 同类同期限产品最近一个投资周期索提诺比率排名 |  |  |  |
| 22 | `sp_period_sortino_rank` | int(11) | 同类产品最近一个投资周期索提诺比率排名 |  |  |  |
| 23 | `create_time` | datetime |  |  |  |  |

#### 142. 联合智评理财产品评价定性指标表（`lh_dc_wealth_qualitative_evaluation_data`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品评价所需的定性指标数据，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_qualitative_evaluation_data

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `pro_type_match_num` | int(11) | 与产品类型匹配度计数 |  |  |  |
| 7 | `pro_theme_match_num` | int(11) | 与产品主题匹配度计数 |  |  |  |
| 8 | `spp_avg_benchmark` | decimal(28,16) | 同类同期限产品平均业绩比较基准 |  |  |  |
| 9 | `spp_25per_benchmark` | decimal(28,16) | 同类同期限产品前25%业绩比较基准 |  |  |  |
| 10 | `net_update_freq` | varchar(24) | 净值更新频率 |  |  |  |
| 11 | `is_invest_report` | varchar(24) | 有无投资管理报告 |  |  |  |
| 12 | `investment_strategy` | decimal(28,16) | 投资策略 |  |  |  |
| 13 | `is_huge_redemptions_standard` | varchar(24) | 巨额赎回标准是否为空 |  |  |  |
| 14 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 15 | `create_time` | datetime | 创建时间 |  |  |  |
| 16 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 14 | `risk_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 15 | `risk_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 16 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 143. 联合智评理财产品收益评价定量指标表（`lh_dc_wealth_return_evaluation_data`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品收益评价所需的定量指标数据，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_return_evaluation_data

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `seven_day_annual_return` | decimal(28,16) | 近7日收益率 |  |  |  |
| 7 | `month_annual_return` | decimal(28,16) | 近1个月收益率 |  |  |  |
| 8 | `quarter_annual_return` | decimal(28,16) | 近3个月收益率 |  |  |  |
| 9 | `half_annual_return` | decimal(28,16) | 近6个月收益率 |  |  |  |
| 10 | `one_year_annual_return` | decimal(28,16) | 近1年收益率 |  |  |  |
| 11 | `two_year_annual_return` | decimal(28,16) | 近2年收益率 |  |  |  |
| 12 | `three_year_annual_return` | decimal(28,16) | 近3年收益率 |  |  |  |
| 13 | `this_year_annual_return` | decimal(28,16) | 今年以来收益率 |  |  |  |
| 14 | `establishment_annual_return` | decimal(28,16) | 成立以来收益率 |  |  |  |
| 15 | `period_annual_return_max` | decimal(28,16) | 最高开放周期收益率 |  |  |  |
| 16 | `period_annual_return_min` | decimal(28,16) | 最低开放周期收益率 |  |  |  |
| 17 | `period_annual_return_last` | decimal(28,16) | 最近一个开放周期收益率 |  |  |  |
| 18 | `sp_seven_day_annual_return_rank` | int(11) | 近7日收益率同类名次 |  |  |  |
| 19 | `sp_seven_day_annual_return_beat_num` | int(11) | 近7日收益率同类击败数量 |  |  |  |
| 20 | `sp_seven_day_annual_return_beat_prop` | decimal(28,16) | 近7日收益率同类击败比例 |  |  |  |
| 21 | `sp_quarter_annual_return_rank` | int(11) | 近3个月收益率同类名次 |  |  |  |
| 22 | `sp_quarter_annual_return_beat_num` | int(11) | 近3个月收益率同类击败数量 |  |  |  |
| 23 | `sp_quarter_annual_return_beat_prop` | decimal(28,16) | 近3个月收益率同类击败比例 |  |  |  |
| 24 | `sp_half_annual_return_rank` | int(11) | 近6个月收益率同类名次 |  |  |  |
| 25 | `sp_half_annual_return_beat_num` | int(11) | 近6个月收益率同类击败数量 |  |  |  |
| 26 | `sp_half_annual_return_beat_prop` | decimal(28,16) | 近6个月收益率同类击败比例 |  |  |  |
| 27 | `sp_one_year_annual_return_rank` | int(11) | 近1年收益率同类名次 |  |  |  |
| 28 | `sp_one_year_annual_return_beat_num` | int(11) | 近1年收益率同类击败数量 |  |  |  |
| 29 | `sp_one_year_annual_return_beat_prop` | decimal(28,16) | 近1年收益率同类击败比例 |  |  |  |
| 30 | `sp_establishment_annual_return_rank` | int(11) | 成立以来收益率同类名次 |  |  |  |
| 31 | `sp_establishment_annual_return_beat_num` | int(11) | 成立以来收益率同类击败数量 |  |  |  |
| 32 | `sp_establishment_annual_return_beat_prop` | decimal(28,16) | 成立以来收益率同类击败比例 |  |  |  |
| 33 | `sp_period_annual_return_max_rank` | int(11) | 最高开放周期收益率同类名次 |  |  |  |
| 34 | `sp_period_annual_return_max_beat_prop` | decimal(28,16) | 最高开放周期收益率同类击败比例 |  |  |  |
| 35 | `sp_period_annual_return_min_rank` | int(11) | 最低开放周期收益率同类名次 |  |  |  |
| 36 | `sp_period_annual_return_min_beat_prop` | decimal(28,16) | 最低开放周期收益率同类击败比例 |  |  |  |
| 37 | `sp_period_annual_return_rank` | int(11) | 最近一个开放周期收益率同类名次 |  |  |  |
| 38 | `sp_period_annual_return_beat_num` | int(11) | 最近一个开放周期收益率同类击败数量 |  |  |  |
| 39 | `sp_period_annual_return_beat_prop` | decimal(28,16) | 最近一个开放周期收益率同类击败比例 |  |  |  |
| 40 | `spp_seven_day_annual_return_rank` | int(11) | 近7日收益率同类同期限名次 |  |  |  |
| 41 | `spp_seven_day_annual_return_beat_num` | int(11) | 近7日收益率同类同期限击败数量 |  |  |  |
| 42 | `spp_seven_day_annual_return_beat_prop` | decimal(28,16) | 近7日收益率同类同期限击败比例 |  |  |  |
| 43 | `spp_quarter_annual_return_rank` | int(11) | 近3个月收益率同类同期限名次 |  |  |  |
| 44 | `spp_quarter_annual_return_beat_num` | int(11) | 近3个月收益率同类同期限击败数量 |  |  |  |
| 45 | `spp_quarter_annual_return_beat_prop` | decimal(28,16) | 近3个月收益率同类同期限击败比例 |  |  |  |
| 46 | `spp_half_annual_return_rank` | int(11) | 近6个月收益率同类同期限名次 |  |  |  |
| 47 | `spp_half_annual_return_beat_num` | int(11) | 近6个月收益率同类同期限击败数量 |  |  |  |
| 48 | `spp_half_annual_return_beat_prop` | decimal(28,16) | 近6个月收益率同类同期限击败比例 |  |  |  |
| 49 | `spp_one_year_annual_return_rank` | int(11) | 近1年收益率同类同期限名次 |  |  |  |
| 50 | `spp_one_year_annual_return_beat_num` | int(11) | 近1年收益率同类同期限击败数量 |  |  |  |
| 51 | `spp_one_year_annual_return_beat_prop` | decimal(28,16) | 近1年收益率同类同期限击败比例 |  |  |  |
| 52 | `spp_establishment_annual_return_rank` | int(11) | 成立以来收益率同类同期限名次 |  |  |  |
| 53 | `spp_establishment_annual_return_beat_num` | int(11) | 成立以来收益率同类同期限击败数量 |  |  |  |
| 54 | `spp_establishment_annual_return_beat_prop` | decimal(28,16) | 成立以来收益率同类同期限击败比例 |  |  |  |
| 55 | `spp_period_annual_return_rank` | int(11) | 最近一个开放周期收益率同类同期限名次 |  |  |  |
| 56 | `spp_period_annual_return_beat_num` | int(11) | 最近一个开放周期收益率同类同期限击败数量 |  |  |  |
| 57 | `spp_period_annual_return_beat_prop` | decimal(28,16) | 最近一个开放周期收益率同类同期限击败比例 |  |  |  |
| 58 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 59 | `create_time` | datetime | 创建时间 |  |  |  |
| 60 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 58 | `income_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 59 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 144. 联合智评理财产品收益评价一级指标评分表（`lh_dc_wealth_return_evaluation_score1`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品收益评价一级指标评分结果，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_return_evaluation_score1

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `return_quantitive_score` | decimal(28,16) | 收益量化指标评分 |  |  |  |
| 7 | `return_qualitative_score` | decimal(28,16) | 收益定性指标评分 |  |  |  |
| 8 | `return_score` | decimal(28,16) | 收益评分 |  |  |  |
| 9 | `return_score_level1` | varchar(24) | 收益评分一级分档 |  |  |  |
| 10 | `return_score_level2` | varchar(24) | 收益评分二级分档 |  |  |  |
| 11 | `return_score_level2_id` | int(11) | 收益评分二级分档id |  |  |  |
| 12 | `return_score_beat` | varchar(24) | 收益评分击败比例 |  |  |  |
| 13 | `return_score_level_beat` | varchar(24) | 收益分档击败比例 |  |  |  |
| 14 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 15 | `create_time` | datetime | 创建时间 |  |  |  |
| 16 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 14 | `income_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 15 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 145. 联合智评理财产品收益评价二级指标评分表（`lh_dc_wealth_return_evaluation_score2`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品收益评价二级指标评分结果，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_return_evaluation_score2

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `absolute_return_score` | decimal(28,16) | 绝对收益表现评分 |  |  |  |
| 7 | `sp_return_score` | decimal(28,16) | 同类相对收益对比评分 |  |  |  |
| 8 | `spp_return_score` | decimal(28,16) | 同类同期限相对收益对比评分 |  |  |  |
| 9 | `macro_growth_return_score` | decimal(28,16) | 宏观增长判断收益评分 |  |  |  |
| 10 | `issue_org_return_score` | decimal(28,16) | 发行机构收益评分 |  |  |  |
| 11 | `strategy_features_return_score` | decimal(28,16) | 收益策略特征评分 |  |  |  |
| 12 | `strategy_implement_return_score` | decimal(28,16) | 收益策略实施评分 |  |  |  |
| 13 | `return_requst_limit_score` | decimal(28,16) | 收益要求限制评分 |  |  |  |
| 14 | `return_enhance_effect_score` | decimal(28,16) | 收益增强影响评分 |  |  |  |
| 15 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 16 | `create_time` | datetime | 创建时间 |  |  |  |
| 17 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 15 | `income_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 16 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 146. 联合智评理财产品收益评价三级指标评分表（`lh_dc_wealth_return_evaluation_score3`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品收益评价三级指标评分结果，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_return_evaluation_score3

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `seven_day_annual_return_score` | decimal(28,16) | 近7日年化收益率评分 |  |  |  |
| 7 | `quarter_annual_return_score` | decimal(28,16) | 近3个月年化收益率评分 |  |  |  |
| 8 | `half_annual_return_acore` | decimal(28,16) | 近6个月年化收益率评分 |  |  |  |
| 9 | `establishment_annual_return_score` | decimal(28,16) | 成立以来年化收益率评分 |  |  |  |
| 10 | `period_annual_return_max_score` | decimal(28,16) | 最高开放周期收益率评分 |  |  |  |
| 11 | `period_annual_return_min_score` | decimal(28,16) | 最低开放周期收益率评分 |  |  |  |
| 12 | `period_annual_return_last_score` | decimal(28,16) | 最近一个开放周期收益率评分 |  |  |  |
| 13 | `one_year_annual_return_score` | decimal(28,16) | 近1年年化收益率评分 |  |  |  |
| 14 | `sp_seven_day_annual_return_rank_score` | decimal(28,16) | 近7日年化收益率同类排名评分 |  |  |  |
| 15 | `sp_quarter_annual_return_rank_score` | decimal(28,16) | 近3个月年化收益率同类排名评分 |  |  |  |
| 16 | `sp_half_annual_return_rank_score` | decimal(28,16) | 近6个月年化收益率同类排名评分 |  |  |  |
| 17 | `sp_establishment_annual_return_rank_score` | decimal(28,16) | 成立以来年化收益率同类排名评分 |  |  |  |
| 18 | `sp_period_annual_return_last_rank_score` | decimal(28,16) | 最近一个开放周期收益率同类排名评分 |  |  |  |
| 19 | `spp_seven_day_annual_return_rank_score` | decimal(28,16) | 近7日年化收益率同类同期限排名评分 |  |  |  |
| 20 | `spp_quarter_annual_return_rank_score` | decimal(28,16) | 近3个月年化收益率同类同期限排名评分 |  |  |  |
| 21 | `spp_half_annual_return_rank_score` | decimal(28,16) | 近6个月年化收益率同类同期限排名评分 |  |  |  |
| 22 | `spp_establishment_annual_return_rank_score` | decimal(28,16) | 成立以来年化收益率同类同期限排名评分 |  |  |  |
| 23 | `spp_period_annual_return_last_rank_score` | decimal(28,16) | 最近一个开放周期收益率同类同期限排名评分 |  |  |  |
| 24 | `sp_one_year_annual_return_rank_score` | decimal(28,16) | 近1年年化收益率同类排名评分 |  |  |  |
| 25 | `spp_one_year_annual_return_rank_score` | decimal(28,16) | 近1年年化收益率同类同期限排名评分 |  |  |  |
| 26 | `macro_return_score` | decimal(28,16) | 宏观经济表现收益评分 |  |  |  |
| 27 | `currency_market_return_score` | decimal(28,16) | 货币市场表现收益评分 |  |  |  |
| 28 | `issue_org_return_score` | decimal(28,16) | 发行机构收益表现评分 |  |  |  |
| 29 | `strategy_return_score` | decimal(28,16) | 策略收益表现评分 |  |  |  |
| 30 | `equity_asset_return_score` | decimal(28,16) | 权益类资产投资范围收益评分 |  |  |  |
| 31 | `strategy_qualitative_return_score` | decimal(28,16) | 策略定性表现收益评分 |  |  |  |
| 32 | `subscription_continuity_return_score` | decimal(28,16) | 申购延续性收益评分 |  |  |  |
| 33 | `redemption_continuity_return_score` | decimal(28,16) | 赎回延续性收益评分 |  |  |  |
| 34 | `inv_manager_number_return_score` | decimal(28,16) | 投资经理人数收益评分 |  |  |  |
| 35 | `inv_manager_highest_degree_return_score` | decimal(28,16) | 投资经理最高学历收益评分 |  |  |  |
| 36 | `inv_manager_change_times_return_score` | decimal(28,16) | 投资经理变更次数收益评分 |  |  |  |
| 37 | `inv_manager_duration_return_score` | decimal(28,16) | 投资经理任职时间收益评分 |  |  |  |
| 38 | `subscription_start_amount_return_score` | decimal(28,16) | 认购起点灵活性收益评分 |  |  |  |
| 39 | `customer_type_return_score` | decimal(28,16) | 销售对象灵活性收益评分 |  |  |  |
| 40 | `min_holding_return_score` | decimal(28,16) | 最短持有期限收益评分 |  |  |  |
| 41 | `trade_fee_score` | decimal(28,16) | 交易费用评分 |  |  |  |
| 42 | `float_fee_score` | decimal(28,16) | 浮动费用评分 |  |  |  |
| 43 | `fix_fee_rate_score` | decimal(28,16) | 固定费率评分 |  |  |  |
| 44 | `non_std_debt_asset_lower_return_score` | decimal(28,16) | 非标资产投向范围下限收益评分 |  |  |  |
| 45 | `non_std_debt_asset_upper_return_score` | decimal(28,16) | 非标资产投向范围上限收益评分 |  |  |  |
| 46 | `asset_guard_score` | decimal(28,16) | 最长资金站岗比例评分 |  |  |  |
| 47 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 48 | `create_time` | datetime | 创建时间 |  |  |  |
| 49 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 47 | `income_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 48 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 147. 联合智评理财产品风险评价定量指标表（`lh_dc_wealth_risk_evaluation_data`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品风险评价所需的定量指标数据，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_risk_evaluation_data

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `seven_day_max_drawdown` | decimal(28,16) | 近7日最大回撤 |  |  |  |
| 7 | `month_max_drawdown` | decimal(28,16) | 近1个月最大回撤 |  |  |  |
| 8 | `quarter_max_drawdown` | decimal(28,16) | 近3个月最大回撤 |  |  |  |
| 9 | `half_max_drawdown` | decimal(28,16) | 近6个月最大回撤 |  |  |  |
| 10 | `one_year_max_drawdown` | decimal(28,16) | 近1年最大回撤 |  |  |  |
| 11 | `two_year_max_drawdown` | decimal(28,16) | 近2年最大回撤 |  |  |  |
| 12 | `three_year_max_drawdown` | decimal(28,16) | 近3年最大回撤 |  |  |  |
| 13 | `this_year_max_drawdown` | decimal(28,16) | 今年以来最大回撤 |  |  |  |
| 14 | `establishment_max_drawdown` | decimal(28,16) | 成立以来最大回撤 |  |  |  |
| 15 | `period_max_drawdown_max` | decimal(28,16) | 最高开放周期最大回撤 |  |  |  |
| 16 | `period_max_drawdown_min` | decimal(28,16) | 最低开放周期最大回撤 |  |  |  |
| 17 | `period_max_drawdown_last` | decimal(28,16) | 最近一个开放周期最大回撤 |  |  |  |
| 18 | `drawdown_recovery_period` | int(11) | 回撤修复天数 |  |  |  |
| 19 | `sp_quarter_max_drawdown_rank` | int(11) | 近3个月最大回撤同类名次 |  |  |  |
| 20 | `sp_quarter_max_drawdown_beat_num` | int(11) | 近3个月最大回撤同类击败数量 |  |  |  |
| 21 | `sp_quarter_max_drawdown_beat_prop` | decimal(28,16) | 近3个月最大回撤同类击败比例 |  |  |  |
| 22 | `sp_half_max_drawdown_rank` | int(11) | 近6个月最大回撤同类名次 |  |  |  |
| 23 | `sp_half_max_drawdown_beat_num` | int(11) | 近6个月最大回撤同类击败数量 |  |  |  |
| 24 | `sp_half_max_drawdown_beat_prop` | decimal(28,16) | 近6个月最大回撤同类击败比例 |  |  |  |
| 25 | `sp_one_year_max_drawdown_rank` | int(11) | 近1年最大回撤同类名次 |  |  |  |
| 26 | `sp_one_year_max_drawdown_beat_num` | int(11) | 近1年最大回撤同类击败数量 |  |  |  |
| 27 | `sp_one_year_max_drawdown_beat_prop` | decimal(28,16) | 近1年最大回撤同类击败比例 |  |  |  |
| 28 | `sp_establishment_max_drawdown_rank` | int(11) | 成立以来最大回撤同类名次 |  |  |  |
| 29 | `sp_establishment_max_drawdown_beat_num` | int(11) | 成立以来最大回撤同类击败数量 |  |  |  |
| 30 | `sp_establishment_max_drawdown_beat_prop` | decimal(28,16) | 成立以来最大回撤同类击败比例 |  |  |  |
| 31 | `sp_period_max_drawdown_max_rank` | int(11) | 最高开放周期最大回撤同类名次 |  |  |  |
| 32 | `sp_period_max_drawdown_max_beat_prop` | decimal(28,16) | 最高开放周期最大回撤同类击败比例 |  |  |  |
| 33 | `sp_period_max_drawdown_min_rank` | int(11) | 最低开放周期最大回撤同类名次 |  |  |  |
| 34 | `sp_period_max_drawdown_min_beat_prop` | decimal(28,16) | 最低开放周期最大回撤同类击败比例 |  |  |  |
| 35 | `sp_period_max_drawdown_rank` | int(11) | 最近一个开放周期最大回撤同类名次 |  |  |  |
| 36 | `sp_period_max_drawdown_beat_num` | int(11) | 最近一个开放周期最大回撤同类击败数量 |  |  |  |
| 37 | `sp_period_max_drawdown_beat_prop` | decimal(28,16) | 最近一个开放周期最大回撤同类击败比例 |  |  |  |
| 38 | `spp_quarter_max_drawdown_rank` | int(11) | 近3个月最大回撤同类同期限名次 |  |  |  |
| 39 | `spp_quarter_max_drawdown_beat_num` | int(11) | 近3个月最大回撤同类同期限击败数量 |  |  |  |
| 40 | `spp_quarter_max_drawdown_beat_prop` | decimal(28,16) | 近3个月最大回撤同类同期限击败比例 |  |  |  |
| 41 | `spp_half_max_drawdown_rank` | int(11) | 近6个月最大回撤同类同期限名次 |  |  |  |
| 42 | `spp_half_max_drawdown_beat_num` | int(11) | 近6个月最大回撤同类同期限击败数量 |  |  |  |
| 43 | `spp_half_max_drawdown_beat_prop` | decimal(28,16) | 近6个月最大回撤同类同期限击败比例 |  |  |  |
| 44 | `spp_one_year_max_drawdown_rank` | int(11) | 近1年最大回撤同类同期限名次 |  |  |  |
| 45 | `spp_one_year_max_drawdown_beat_num` | int(11) | 近1年最大回撤同类同期限击败数量 |  |  |  |
| 46 | `spp_one_year_max_drawdown_beat_prop` | decimal(28,16) | 近1年最大回撤同类同期限击败比例 |  |  |  |
| 47 | `spp_establishment_max_drawdown_rank` | int(11) | 成立以来最大回撤同类同期限名次 |  |  |  |
| 48 | `spp_establishment_max_drawdown_beat_num` | int(11) | 成立以来最大回撤同类同期限击败数量 |  |  |  |
| 49 | `spp_establishment_max_drawdown_beat_prop` | decimal(28,16) | 成立以来最大回撤同类同期限击败比例 |  |  |  |
| 50 | `spp_period_max_drawdown_rank` | int(11) | 最近一个开放周期最大回撤同类同期限名次 |  |  |  |
| 51 | `spp_period_max_drawdown_beat_num` | int(11) | 最近一个开放周期最大回撤同类同期限击败数量 |  |  |  |
| 52 | `spp_period_max_drawdown_beat_prop` | decimal(28,16) | 最近一个开放周期最大回撤同类同期限击败比例 |  |  |  |
| 53 | `month_volatility` | decimal(28,16) | 近1个月波动率 |  |  |  |
| 54 | `quarter_volatility` | decimal(28,16) | 近3个月波动率 |  |  |  |
| 55 | `half_volatility` | decimal(28,16) | 近6个月波动率 |  |  |  |
| 56 | `one_year_volatility` | decimal(28,16) | 近1年波动率 |  |  |  |
| 57 | `two_year_volatility` | decimal(28,16) | 近2年波动率 |  |  |  |
| 58 | `three_year_volatility` | decimal(28,16) | 近3年波动率 |  |  |  |
| 59 | `this_year_volatility` | decimal(28,16) | 今年以来波动率 |  |  |  |
| 60 | `establishment_volatility` | decimal(28,16) | 成立以来波动率 |  |  |  |
| 61 | `break_rate` | decimal(28,16) | 破净率 |  |  |  |
| 62 | `win_rate` | decimal(28,16) | 胜率 |  |  |  |
| 63 | `sp_quarter_volatility_rank` | int(11) | 近3个月波动率同类名次 |  |  |  |
| 64 | `sp_quarter_volatility_beat_num` | int(11) | 近3个月波动率同类击败数量 |  |  |  |
| 65 | `sp_quarter_volatility_beat_prop` | decimal(28,16) | 近3个月波动率同类击败比例 |  |  |  |
| 66 | `sp_half_volatility_rank` | int(11) | 近6个月波动率同类名次 |  |  |  |
| 67 | `sp_half_volatility_beat_num` | int(11) | 近6个月波动率同类击败数量 |  |  |  |
| 68 | `sp_half_volatility_beat_prop` | decimal(28,16) | 近6个月波动率同类击败比例 |  |  |  |
| 69 | `sp_one_year_volatility_rank` | int(11) | 近1年波动率同类名次 |  |  |  |
| 70 | `sp_one_year_volatility_beat_num` | int(11) | 近1年波动率同类击败数量 |  |  |  |
| 71 | `sp_one_year_volatility_beat_prop` | decimal(28,16) | 近1年波动率同类击败比例 |  |  |  |
| 72 | `sp_establishment_volatility_rank` | int(11) | 成立以来波动率同类名次 |  |  |  |
| 73 | `sp_establishment_volatility_beat_num` | int(11) | 成立以来波动率同类击败数量 |  |  |  |
| 74 | `sp_establishment_volatility_beat_prop` | decimal(28,16) | 成立以来波动率同类击败比例 |  |  |  |
| 75 | `spp_quarter_volatility_rank` | int(11) | 近3个月波动率同类同期限名次 |  |  |  |
| 76 | `spp_quarter_volatility_beat_num` | int(11) | 近3个月波动率同类同期限击败数量 |  |  |  |
| 77 | `spp_quarter_volatility_beat_prop` | decimal(28,16) | 近3个月波动率同类同期限击败比例 |  |  |  |
| 78 | `spp_half_volatility_rank` | int(11) | 近6个月波动率同类同期限名次 |  |  |  |
| 79 | `spp_half_volatility_beat_num` | int(11) | 近6个月波动率同类同期限击败数量 |  |  |  |
| 80 | `spp_half_volatility_beat_prop` | decimal(28,16) | 近6个月波动率同类同期限击败比例 |  |  |  |
| 81 | `spp_one_year_volatility_rank` | int(11) | 近1年波动率同类同期限名次 |  |  |  |
| 82 | `spp_one_year_volatility_beat_num` | int(11) | 近1年波动率同类同期限击败数量 |  |  |  |
| 83 | `spp_one_year_volatility_beat_prop` | decimal(28,16) | 近1年波动率同类同期限击败比例 |  |  |  |
| 84 | `spp_establishment_volatility_rank` | int(11) | 成立以来波动率同类同期限名次 |  |  |  |
| 85 | `spp_establishment_volatility_beat_num` | int(11) | 成立以来波动率同类同期限击败数量 |  |  |  |
| 86 | `spp_establishment_volatility_beat_prop` | decimal(28,16) | 成立以来波动率同类同期限击败比例 |  |  |  |
| 87 | `month_downward_volatility` | decimal(28,16) | 近1个月下行波动率 |  |  |  |
| 88 | `quarter_downward_volatility` | decimal(28,16) | 近3个月下行波动率 |  |  |  |
| 89 | `half_downward_volatility` | decimal(28,16) | 近6个月下行波动率 |  |  |  |
| 90 | `one_year_downward_volatility` | decimal(28,16) | 近1年下行波动率 |  |  |  |
| 91 | `two_year_downward_volatility` | decimal(28,16) | 近2年下行波动率 |  |  |  |
| 92 | `three_year_downward_volatility` | decimal(28,16) | 近3年下行波动率 |  |  |  |
| 93 | `this_year_downward_volatility` | decimal(28,16) | 今年以来下行波动率 |  |  |  |
| 94 | `establishment_downward_volatility` | decimal(28,16) | 成立以来下行波动率 |  |  |  |
| 95 | `sp_quarter_downward_volatility_rank` | int(11) | 近3个月下行波动率同类名次 |  |  |  |
| 96 | `sp_quarter_downward_volatility_beat_num` | int(11) | 近3个月下行波动率同类击败数量 |  |  |  |
| 97 | `sp_quarter_downward_volatility_beat_prop` | decimal(28,16) | 近3个月下行波动率同类击败比例 |  |  |  |
| 98 | `sp_half_downward_volatility_rank` | int(11) | 近6个月下行波动率同类名次 |  |  |  |
| 99 | `sp_half_downward_volatility_beat_num` | int(11) | 近6个月下行波动率同类击败数量 |  |  |  |
| 100 | `sp_half_downward_volatility_beat_prop` | decimal(28,16) | 近6个月下行波动率同类击败比例 |  |  |  |
| 101 | `sp_one_year_downward_volatility_rank` | int(11) | 近1年下行波动率同类名次 |  |  |  |
| 102 | `sp_one_year_downward_volatility_beat_num` | int(11) | 近1年下行波动率同类击败数量 |  |  |  |
| 103 | `sp_one_year_downward_volatility_beat_prop` | decimal(28,16) | 近1年下行波动率同类击败比例 |  |  |  |
| 104 | `sp_establishment_downward_volatility_rank` | int(11) | 成立以来下行波动率同类名次 |  |  |  |
| 105 | `sp_establishment_downward_volatility_beat_num` | int(11) | 成立以来下行波动率同类击败数量 |  |  |  |
| 106 | `sp_establishment_downward_volatility_beat_prop` | decimal(28,16) | 成立以来下行波动率同类击败比例 |  |  |  |
| 107 | `spp_quarter_downward_volatility_rank` | int(11) | 近3个月下行波动率同类同期限名次 |  |  |  |
| 108 | `spp_quarter_downward_volatility_beat_num` | int(11) | 近3个月下行波动率同类同期限击败数量 |  |  |  |
| 109 | `spp_quarter_downward_volatility_beat_prop` | decimal(28,16) | 近3个月下行波动率同类同期限击败比例 |  |  |  |
| 110 | `spp_half_downward_volatility_rank` | int(11) | 近6个月下行波动率同类同期限名次 |  |  |  |
| 111 | `spp_half_downward_volatility_beat_num` | int(11) | 近6个月下行波动率同类同期限击败数量 |  |  |  |
| 112 | `spp_half_downward_volatility_beat_prop` | decimal(28,16) | 近6个月下行波动率同类同期限击败比例 |  |  |  |
| 113 | `spp_one_year_downward_volatility_rank` | int(11) | 近1年下行波动率同类同期限名次 |  |  |  |
| 114 | `spp_one_year_downward_volatility_beat_num` | int(11) | 近1年下行波动率同类同期限击败数量 |  |  |  |
| 115 | `spp_one_year_downward_volatility_beat_prop` | decimal(28,16) | 近1年下行波动率同类同期限击败比例 |  |  |  |
| 116 | `spp_establishment_downward_volatility_rank` | int(11) | 成立以来下行波动率同类同期限名次 |  |  |  |
| 117 | `spp_establishment_downward_volatility_beat_num` | int(11) | 成立以来下行波动率同类同期限击败数量 |  |  |  |
| 118 | `spp_establishment_downward_volatility_beat_prop` | decimal(28,16) | 成立以来下行波动率同类同期限击败比例 |  |  |  |
| 119 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 120 | `create_time` | datetime | 创建时间 |  |  |  |
| 121 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 119 | `risk_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 120 | `risk_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 121 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 148. 联合智评理财产品风险评价一级指标评分表（`lh_dc_wealth_risk_evaluation_score1`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品风险评价一级指标评分结果，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_risk_evaluation_score1

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `risk_quantitive_score` | decimal(28,16) | 风险定量指标评分 |  |  |  |
| 7 | `risk_qualitative_score` | decimal(28,16) | 风险定性指标评分 |  |  |  |
| 8 | `risk_score` | decimal(28,16) | 风险评分 |  |  |  |
| 9 | `risk_score_level1` | varchar(24) | 风险评分一级分档 |  |  |  |
| 10 | `risk_score_level2` | varchar(24) | 风险评分二级分档 |  |  |  |
| 11 | `risk_score_level2_id` | int(11) | 风险评分二级分档id |  |  |  |
| 12 | `risk_score_beat` | varchar(24) | 风险评分击败比例 |  |  |  |
| 13 | `risk_score_level_beat` | varchar(24) | 风险分档击败比例 |  |  |  |
| 14 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 15 | `create_time` | datetime | 创建时间 |  |  |  |
| 16 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 14 | `risk_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 15 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 149. 联合智评理财产品风险评价二级指标评分表（`lh_dc_wealth_risk_evaluation_score2`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品风险评价二级指标评分结果，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_risk_evaluation_score2

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `max_drawdown_score` | decimal(28,16) | 回撤表现评分 |  |  |  |
| 7 | `sp_max_drawdown_score` | decimal(28,16) | 同类回撤对比评分 |  |  |  |
| 8 | `spp_max_drawdown_score` | decimal(28,16) | 同类同期限回撤对比评分 |  |  |  |
| 9 | `volatility_score` | decimal(28,16) | 波动表现评分 |  |  |  |
| 10 | `sp_volatility_score` | decimal(28,16) | 同类波动对比评分 |  |  |  |
| 11 | `spp_volatility_score` | decimal(28,16) | 同类同期限波动对比评分 |  |  |  |
| 12 | `downward_volatility_score` | decimal(28,16) | 下行波动率评分 |  |  |  |
| 13 | `sp_downward_volatility_score` | decimal(28,16) | 同类下行波动率对比评分 |  |  |  |
| 14 | `spp_downward_volatility_score` | decimal(28,16) | 同类同期限下行波动率对比评分 |  |  |  |
| 15 | `macro_growth_risk_score` | decimal(28,16) | 宏观经济增长风险评分 |  |  |  |
| 16 | `issue_org_risk_score` | decimal(28,16) | 发行机构风险评分 |  |  |  |
| 17 | `pro_risk_level_score` | decimal(28,16) | 产品风险等级评分 |  |  |  |
| 18 | `asset_liquidity_risk_score` | decimal(28,16) | 资产流动性风险评分 |  |  |  |
| 19 | `info_disclose_state_score` | decimal(28,16) | 信息披露情况评分 |  |  |  |
| 20 | `investor_liquidity_score` | decimal(28,16) | 投资者流动性风险评分 |  |  |  |
| 21 | `strategy_risk_features_score` | decimal(28,16) | 策略风险特征评分 |  |  |  |
| 22 | `strategy_risk_implement_score` | decimal(28,16) | 策略风险实施评分 |  |  |  |
| 23 | `industry_risk_score` | decimal(28,16) | 行业风险评分 |  |  |  |
| 24 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 25 | `create_time` | datetime | 修改时间 |  |  |  |
| 26 | `update_time` | datetime | 创建时间 | MUL |  |  |
| 24 | `risk_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 25 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 150. 联合智评理财产品风险评价三级指标评分表（`lh_dc_wealth_risk_evaluation_score3`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品风险评价三级指标评分结果，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_risk_evaluation_score3

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `quarter_max_drawdown_score` | decimal(28,16) | 近3个月最大回撤评分 |  |  |  |
| 7 | `half_max_drawdown_score` | decimal(28,16) | 近6个月最大回撤评分 |  |  |  |
| 8 | `one_year_max_drawdown_score` | decimal(28,16) | 近1年最大回撤评分 |  |  |  |
| 9 | `establishment_max_drawdown_score` | decimal(28,16) | 成立以来最大回撤评分 |  |  |  |
| 10 | `period_max_drawdown_max_score` | decimal(28,16) | 最高开放周期最大回撤评分 |  |  |  |
| 11 | `period_max_drawdown_min_score` | decimal(28,16) | 最低开放周期最大回撤评分 |  |  |  |
| 12 | `drawdown_recovery_period_score` | decimal(28,16) | 回撤修复天数评分 |  |  |  |
| 13 | `period_max_drawdown_last_score` | decimal(28,16) | 最近一个开放周期最大回撤评分 |  |  |  |
| 14 | `sp_quarter_max_drawdown_rank_score` | decimal(28,16) | 近3个月最大回撤同类排名评分 |  |  |  |
| 15 | `sp_max_drawdown_rank_score` | decimal(28,16) | 近6个月最大回撤同类排名评分 |  |  |  |
| 16 | `sp_one_year_max_drawdown_rank_score` | decimal(28,16) | 近1年最大回撤同类排名评分 |  |  |  |
| 17 | `sp_establishment_max_drawdown_rank_score` | decimal(28,16) | 成立以来最大回撤同类排名评分 |  |  |  |
| 18 | `sp_period_max_drawdown_last_rank_score` | decimal(28,16) | 最近一个开放周期最大回撤同类排名评分 |  |  |  |
| 19 | `spp_quarter_max_drawdown_rank_score` | decimal(28,16) | 近3个月最大回撤同类同期限排名评分 |  |  |  |
| 20 | `spp_max_drawdown_rank_score` | decimal(28,16) | 近6个月最大回撤同类同期限排名评分 |  |  |  |
| 21 | `spp_one_year_max_drawdown_rank_score` | decimal(28,16) | 近1年最大回撤同类同期限排名评分 |  |  |  |
| 22 | `spp_establishment_max_drawdown_rank_score` | decimal(28,16) | 成立以来最大回撤同类同期限排名评分 |  |  |  |
| 23 | `spp_period_max_drawdown_last_rank_score` | decimal(28,16) | 最近一个开放周期最大回撤同类同期限排名评分 |  |  |  |
| 24 | `quarter_volatility_score` | decimal(28,16) | 近3个月波动率评分 |  |  |  |
| 25 | `half_volatility_score` | decimal(28,16) | 近6个月波动率评分 |  |  |  |
| 26 | `one_year_volatility_score` | decimal(28,16) | 近1年波动率评分 |  |  |  |
| 27 | `establishment_volatility_score` | decimal(28,16) | 成立以来波动率评分 |  |  |  |
| 28 | `break_rate_score` | decimal(28,16) | 破净率评分 |  |  |  |
| 29 | `win_rate_score` | decimal(28,16) | 胜率评分 |  |  |  |
| 30 | `sp_quarter_volatility_rank_score` | decimal(28,16) | 近3个月波动率同类排名评分 |  |  |  |
| 31 | `sp_volatility_rank_score` | decimal(28,16) | 近6个月波动率同类排名评分 |  |  |  |
| 32 | `sp_one_year_volatility_rank_score` | decimal(28,16) | 近1年波动率同类排名评分 |  |  |  |
| 33 | `sp_establishment_volatility_rank_score` | decimal(28,16) | 成立以来波动率同类排名评分 |  |  |  |
| 34 | `spp_quarter_volatility_rank_score` | decimal(28,16) | 近3个月波动率同类同期限排名评分 |  |  |  |
| 35 | `spp_volatility_rank_score` | decimal(28,16) | 近6个月波动率同类同期限排名评分 |  |  |  |
| 36 | `spp_one_year_volatility_rank_score` | decimal(28,16) | 近1年波动率同类同期限排名评分 |  |  |  |
| 37 | `spp_establishment_volatility_rank_score` | decimal(28,16) | 成立以来波动率同类同期限排名评分 |  |  |  |
| 38 | `quarter_downward_volatility_score` | decimal(28,16) | 近3个月下行波动率评分 |  |  |  |
| 39 | `half_downward_volatility_score` | decimal(28,16) | 近6个月下行波动率评分 |  |  |  |
| 40 | `one_year_downward_volatility_score` | decimal(28,16) | 近1年下行波动率评分 |  |  |  |
| 41 | `establishment_downward_volatility_score` | decimal(28,16) | 成立以来下行波动率评分 |  |  |  |
| 42 | `sp_quarter_downward_volatility_rank_score` | decimal(28,16) | 近3个月下行波动率同类排名评分 |  |  |  |
| 43 | `sp_downward_volatility_rank_score` | decimal(28,16) | 近6个月下行波动率同类排名评分 |  |  |  |
| 44 | `sp_one_year_downward_volatility_rank_score` | decimal(28,16) | 近1年下行波动率同类排名评分 |  |  |  |
| 45 | `sp_establishment_downward_volatility_rank_score` | decimal(28,16) | 成立以来下行波动率同类排名评分 |  |  |  |
| 46 | `spp_quarter_downward_volatility_rank_score` | decimal(28,16) | 近3个月下行波动率同类同期限排名评分 |  |  |  |
| 47 | `spp_downward_volatility_rank_score` | decimal(28,16) | 近6个月下行波动率同类同期限排名评分 |  |  |  |
| 48 | `spp_one_year_downward_volatility_rank_score` | decimal(28,16) | 近1年下行波动率同类同期限排名评分 |  |  |  |
| 49 | `spp_establishment_downward_volatility_rank_score` | decimal(28,16) | 成立以来下行波动率同类同期限排名评分 |  |  |  |
| 50 | `macro_risk_score` | decimal(28,16) | 宏观经济表现风险评分 |  |  |  |
| 51 | `currency_market_risk_score` | decimal(28,16) | 货币市场表现风险评分 |  |  |  |
| 52 | `issue_org_risk_score` | decimal(28,16) | 发行机构风险评分 |  |  |  |
| 53 | `pro_risk_level_score` | decimal(28,16) | 产品风险等级评分 |  |  |  |
| 54 | `unstd_debt_asset_lower_risk_score` | decimal(28,16) | 非标资产投向范围下限风险评分 |  |  |  |
| 55 | `unstd_debt_asset_upper_risk_score` | decimal(28,16) | 非标资产投向范围上限风险评分 |  |  |  |
| 56 | `is_raising_amount_score` | decimal(28,16) | 是否披露实际募集规模评分 |  |  |  |
| 57 | `net_update_freq_score` | decimal(28,16) | 净值更新频率评分 |  |  |  |
| 58 | `is_invest_report_score` | decimal(28,16) | 是否披露投资管理报告评分 |  |  |  |
| 59 | `subscription_continuity_risk_score` | decimal(28,16) | 申购延续性风险评分 |  |  |  |
| 60 | `redemption_continuity_risk_score` | decimal(28,16) | 赎回延续性风险评分 |  |  |  |
| 61 | `is_transferable_score` | decimal(28,16) | 是否可转让评分 |  |  |  |
| 62 | `is_emergency_redemption_score` | decimal(28,16) | 是否可紧急赎回评分 |  |  |  |
| 63 | `is_pledged_score` | decimal(28,16) | 是否可质押评分 |  |  |  |
| 64 | `subscription_start_amount_risk_score` | decimal(28,16) | 认购起点灵活性风险评分 |  |  |  |
| 65 | `customer_type_risk_score` | decimal(28,16) | 销售对象灵活性风险评分 |  |  |  |
| 66 | `min_holding_risk_score` | decimal(28,16) | 最短持有期限风险评分 |  |  |  |
| 67 | `strategy_risk_score` | decimal(28,16) | 策略风险表现评分 |  |  |  |
| 68 | `equity_asset_risk_score` | decimal(28,16) | 权益类资产投资范围风险评分 |  |  |  |
| 69 | `strategy_qualitative_risk_score` | decimal(28,16) | 策略定性表现风险评分 |  |  |  |
| 70 | `pro_type_match_num_score` | decimal(28,16) | 与产品类型匹配度评分 |  |  |  |
| 71 | `pro_theme_match_num_score` | decimal(28,16) | 与产品主题匹配度评分 |  |  |  |
| 72 | `pro_price_match_avg_score` | decimal(28,16) | 产品定价匹配度-均值评分 |  |  |  |
| 73 | `pro_price_match_25per_score` | decimal(28,16) | 产品定价匹配度-25%评分 |  |  |  |
| 74 | `pro_period_match_score` | decimal(28,16) | 产品期限匹配度评分 |  |  |  |
| 75 | `huge_redemptions_standard_score` | varchar(24) | 巨额赎回标准评分 |  |  |  |
| 76 | `inv_manager_number_risk_score` | decimal(28,16) | 投资经理人数风险评分 |  |  |  |
| 77 | `inv_manager_highest_degree_risk_score` | decimal(28,16) | 投资经理最高学历风险评分 |  |  |  |
| 78 | `inv_manager_change_times_risk_score` | decimal(28,16) | 投资经理变更次数风险评分 |  |  |  |
| 79 | `inv_manager_duration_risk_score` | decimal(28,16) | 投资经理任职时间风险评分 |  |  |  |
| 80 | `industry_policy_score` | decimal(28,16) | 行业政策评分 |  |  |  |
| 81 | `public_opinion_risk_score` | decimal(28,16) | 舆情风险评分 |  |  |  |
| 82 | `regulatory_penalties_score` | decimal(28,16) | 监管处罚评分 |  |  |  |
| 83 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 84 | `create_time` | datetime | 创建时间 |  |  |  |
| 85 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 83 | `risk_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 84 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 151. 联合智评理财产品综合评价定量指标表（`lh_dc_wealth_comprehesive_evaluation_data`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品综合评价所需的定量指标数据，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_comprehesive_evaluation_data

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `month_sharpe` | decimal(28,16) | 近1个月夏普比率 |  |  |  |
| 7 | `quarter_sharpe` | decimal(28,16) | 近3个月夏普比率 |  |  |  |
| 8 | `half_sharpe` | decimal(28,16) | 近6个月夏普比率 |  |  |  |
| 9 | `one_year_sharpe` | decimal(28,16) | 近1年夏普比率 |  |  |  |
| 10 | `two_year_sharpe` | decimal(28,16) | 近2年夏普比率 |  |  |  |
| 11 | `three_year_sharpe` | decimal(28,16) | 近3年夏普比率 |  |  |  |
| 12 | `this_year_sharpe` | decimal(28,16) | 今年以来夏普比率 |  |  |  |
| 13 | `establishment_sharpe` | decimal(28,16) | 成立以来夏普比率 |  |  |  |
| 14 | `sp_quarter_sharpe_rank` | int(11) | 近3个月夏普比率同类名次 |  |  |  |
| 15 | `sp_quarter_sharpe_beat_num` | int(11) | 近3个月夏普比率同类击败数量 |  |  |  |
| 16 | `sp_quarter_sharpe_beat_prop` | decimal(28,16) | 近3个月夏普比率同类击败比例 |  |  |  |
| 17 | `sp_half_sharpe_rank` | int(11) | 近6个月夏普比率同类名次 |  |  |  |
| 18 | `sp_half_sharpe_beat_num` | int(11) | 近6个月夏普比率同类击败数量 |  |  |  |
| 19 | `sp_half_sharpe_beat_prop` | decimal(28,16) | 近6个月夏普比率同类击败比例 |  |  |  |
| 20 | `sp_one_sharpe_rank` | int(11) | 近1年夏普比率同类名次 |  |  |  |
| 21 | `sp_one_year_sharpe_beat_num` | int(11) | 近1年夏普比率同类击败数量 |  |  |  |
| 22 | `sp_one_year_sharpe_beat_prop` | decimal(28,16) | 近1年夏普比率同类击败比例 |  |  |  |
| 23 | `sp_establishment_sharpe_rank` | int(11) | 成立以来夏普比率同类名次 |  |  |  |
| 24 | `sp_establishment_sharpe_beat_num` | int(11) | 成立以来夏普比率同类击败数量 |  |  |  |
| 25 | `sp_establishment_sharpe_beat_prop` | decimal(28,16) | 成立以来夏普比率同类击败比例 |  |  |  |
| 26 | `spp_quarter_sharpe_rank` | int(11) | 近3个月夏普比率同类同期限名次 |  |  |  |
| 27 | `spp_quarter_sharpe_beat_num` | int(11) | 近3个月夏普比率同类同期限击败数量 |  |  |  |
| 28 | `spp_quarter_sharpe_beat_prop` | decimal(28,16) | 近3个月夏普比率同类同期限击败比例 |  |  |  |
| 29 | `spp_half_sharpe_rank` | int(11) | 近6个月夏普比率同类同期限名次 |  |  |  |
| 30 | `spp_half_sharpe_beat_num` | int(11) | 近6个月夏普比率同类同期限击败数量 |  |  |  |
| 31 | `spp_half_sharpe_beat_prop` | decimal(28,16) | 近6个月夏普比率同类同期限击败比例 |  |  |  |
| 32 | `spp_one_sharpe_rank` | int(11) | 近1年夏普比率同类同期限名次 |  |  |  |
| 33 | `spp_one_year_sharpe_beat_num` | int(11) | 近1年夏普比率同类同期限击败数量 |  |  |  |
| 34 | `spp_one_year_sharpe_beat_prop` | decimal(28,16) | 近1年夏普比率同类同期限击败比例 |  |  |  |
| 35 | `spp_establishment_sharpe_rank` | int(11) | 成立以来夏普比率同类同期限名次 |  |  |  |
| 36 | `spp_establishment_sharpe_beat_num` | int(11) | 成立以来夏普比率同类同期限击败数量 |  |  |  |
| 37 | `spp_establishment_sharpe_beat_prop` | decimal(28,16) | 成立以来夏普比率同类同期限击败比例 |  |  |  |
| 38 | `month_calmar` | decimal(28,16) | 近1个月卡玛比率 |  |  |  |
| 39 | `quarter_calmar` | decimal(28,16) | 近3个月卡玛比率 |  |  |  |
| 40 | `half_calmar` | decimal(28,16) | 近6个月卡玛比率 |  |  |  |
| 41 | `one_year_calmar` | decimal(28,16) | 近1年卡玛比率 |  |  |  |
| 42 | `two_year_calmar` | decimal(28,16) | 近2年卡玛比率 |  |  |  |
| 43 | `three_year_calmar` | decimal(28,16) | 近3年卡玛比率 |  |  |  |
| 44 | `this_year_calmar` | decimal(28,16) | 今年以来卡玛比率 |  |  |  |
| 45 | `establishment_calmar` | decimal(28,16) | 成立以来卡玛比率 |  |  |  |
| 46 | `sp_quarter_calmar_rank` | int(11) | 近3个月卡玛比率同类名次 |  |  |  |
| 47 | `sp_quarter_calmar_beat_num` | int(11) | 近3个月卡玛比率同类击败数量 |  |  |  |
| 48 | `sp_quarter_calmar_beat_prop` | decimal(28,16) | 近3个月卡玛比率同类击败比例 |  |  |  |
| 49 | `sp_half_calmar_rank` | int(11) | 近6个月卡玛比率同类名次 |  |  |  |
| 50 | `sp_half_calmar_beat_num` | int(11) | 近6个月卡玛比率同类击败数量 |  |  |  |
| 51 | `sp_half_calmar_beat_prop` | decimal(28,16) | 近6个月卡玛比率同类击败比例 |  |  |  |
| 52 | `sp_one_calmar_rank` | int(11) | 近1年卡玛比率同类名次 |  |  |  |
| 53 | `sp_one_year_calmar_beat_num` | int(11) | 近1年卡玛比率同类击败数量 |  |  |  |
| 54 | `sp_one_year_calmar_beat_prop` | decimal(28,16) | 近1年卡玛比率同类击败比例 |  |  |  |
| 55 | `sp_establishment_calmar_rank` | int(11) | 成立以来卡玛比率同类名次 |  |  |  |
| 56 | `sp_establishment_calmar_beat_num` | int(11) | 成立以来卡玛比率同类击败数量 |  |  |  |
| 57 | `sp_establishment_calmar_beat_prop` | decimal(28,16) | 成立以来卡玛比率同类击败比例 |  |  |  |
| 58 | `spp_quarter_calmar_rank` | int(11) | 近3个月卡玛比率同类同期限名次 |  |  |  |
| 59 | `spp_quarter_calmar_beat_num` | int(11) | 近3个月卡玛比率同类同期限击败数量 |  |  |  |
| 60 | `spp_quarter_calmar_beat_prop` | decimal(28,16) | 近3个月卡玛比率同类同期限击败比例 |  |  |  |
| 61 | `spp_half_calmar_rank` | int(11) | 近6个月卡玛比率同类同期限名次 |  |  |  |
| 62 | `spp_half_calmar_beat_num` | int(11) | 近6个月卡玛比率同类同期限击败数量 |  |  |  |
| 63 | `spp_half_calmar_beat_prop` | decimal(28,16) | 近6个月卡玛比率同类同期限击败比例 |  |  |  |
| 64 | `spp_one_calmar_rank` | int(11) | 近1年卡玛比率同类同期限名次 |  |  |  |
| 65 | `spp_one_year_calmar_beat_num` | int(11) | 近1年卡玛比率同类同期限击败数量 |  |  |  |
| 66 | `spp_one_year_calmar_beat_prop` | decimal(28,16) | 近1年卡玛比率同类同期限击败比例 |  |  |  |
| 67 | `spp_establishment_calmar_rank` | int(11) | 成立以来卡玛比率同类同期限名次 |  |  |  |
| 68 | `spp_establishment_calmar_beat_num` | int(11) | 成立以来卡玛比率同类同期限击败数量 |  |  |  |
| 69 | `spp_establishment_calmar_beat_prop` | decimal(28,16) | 成立以来卡玛比率同类同期限击败比例 |  |  |  |
| 70 | `month_ir` | decimal(28,16) | 近1个月信息比率 |  |  |  |
| 71 | `quarter_ir` | decimal(28,16) | 近3个月信息比率 |  |  |  |
| 72 | `half_ir` | decimal(28,16) | 近6个月信息比率 |  |  |  |
| 73 | `one_year_ir` | decimal(28,16) | 近1年信息比率 |  |  |  |
| 74 | `two_year_ir` | decimal(28,16) | 近2年信息比率 |  |  |  |
| 75 | `three_year_ir` | decimal(28,16) | 近3年信息比率 |  |  |  |
| 76 | `this_year_ir` | decimal(28,16) | 今年以来信息比率 |  |  |  |
| 77 | `establishment_ir` | decimal(28,16) | 成立以来信息比率 |  |  |  |
| 78 | `sp_quarter_ir_rank` | int(11) | 近3个月信息比率同类名次 |  |  |  |
| 79 | `sp_quarter_ir_beat_num` | int(11) | 近3个月信息比率同类击败数量 |  |  |  |
| 80 | `sp_quarter_ir_beat_prop` | decimal(28,16) | 近3个月信息比率同类击败比例 |  |  |  |
| 81 | `sp_half_ir_rank` | int(11) | 近6个月信息比率同类名次 |  |  |  |
| 82 | `sp_half_ir_beat_num` | int(11) | 近6个月信息比率同类击败数量 |  |  |  |
| 83 | `sp_half_ir_beat_prop` | decimal(28,16) | 近6个月信息比率同类击败比例 |  |  |  |
| 84 | `sp_one_ir_rank` | int(11) | 近1年信息比率同类名次 |  |  |  |
| 85 | `sp_one_year_ir_beat_num` | int(11) | 近1年信息比率同类击败数量 |  |  |  |
| 86 | `sp_one_year_ir_beat_prop` | decimal(28,16) | 近1年信息比率同类击败比例 |  |  |  |
| 87 | `sp_establishment_ir_rank` | int(11) | 成立以来信息比率同类名次 |  |  |  |
| 88 | `sp_establishment_ir_beat_num` | int(11) | 成立以来信息比率同类击败数量 |  |  |  |
| 89 | `sp_establishment_ir_beat_prop` | decimal(28,16) | 成立以来信息比率同类击败比例 |  |  |  |
| 90 | `spp_quarter_ir_rank` | int(11) | 近3个月信息比率同类同期限名次 |  |  |  |
| 91 | `spp_quarter_ir_beat_num` | int(11) | 近3个月信息比率同类同期限击败数量 |  |  |  |
| 92 | `spp_quarter_ir_beat_prop` | decimal(28,16) | 近3个月信息比率同类同期限击败比例 |  |  |  |
| 93 | `spp_half_ir_rank` | int(11) | 近6个月信息比率同类同期限名次 |  |  |  |
| 94 | `spp_half_ir_beat_num` | int(11) | 近6个月信息比率同类同期限击败数量 |  |  |  |
| 95 | `spp_half_ir_beat_prop` | decimal(28,16) | 近6个月信息比率同类同期限击败比例 |  |  |  |
| 96 | `spp_one_ir_rank` | int(11) | 近1年信息比率同类同期限名次 |  |  |  |
| 97 | `spp_one_year_ir_beat_num` | int(11) | 近1年信息比率同类同期限击败数量 |  |  |  |
| 98 | `spp_one_year_ir_beat_prop` | decimal(28,16) | 近1年信息比率同类同期限击败比例 |  |  |  |
| 99 | `spp_establishment_ir_rank` | int(11) | 成立以来信息比率同类同期限名次 |  |  |  |
| 100 | `spp_establishment_ir_beat_num` | int(11) | 成立以来信息比率同类同期限击败数量 |  |  |  |
| 101 | `spp_establishment_ir_beat_prop` | decimal(28,16) | 成立以来信息比率同类同期限击败比例 |  |  |  |
| 102 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 103 | `create_time` | datetime | 创建时间 |  |  |  |
| 104 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 102 | `synthesis_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 103 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 152. 联合智评理财产品综合评价一级指标评分表（`lh_dc_wealth_comprehesive_evaluation_score1`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品综合评价一级指标评分结果，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_comprehesive_evaluation_score1

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `comprehension_quantitive_score` | decimal(28,18) | 综合定量指标评分 |  |  |  |
| 7 | `comprehension_qualitative_score` | decimal(28,18) | 综合定性指标评分 |  |  |  |
| 8 | `comprehension_score` | decimal(28,18) | 综合评分 |  |  |  |
| 9 | `comprehension_score_level1` | varchar(24) | 综合评价一级分档 |  |  |  |
| 10 | `comprehension_score_level2` | varchar(24) | 综合评价二级分档 |  |  |  |
| 11 | `comprehension_score_level2_id` | int(11) | 综合评价二级分档id |  |  |  |
| 12 | `comprehension_score_beat` | varchar(24) | 综合评分击败比例 |  |  |  |
| 13 | `comprehension_score_level_beat` | varchar(24) | 综合分档击败比例 |  |  |  |
| 14 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 15 | `create_time` | datetime | 创建时间 |  |  |  |
| 16 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 14 | `synthesis_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 15 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 153. 联合智评理财产品综合评价二级指标评分表（`lh_dc_wealth_comprehesive_evaluation_score2`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品综合评价二级指标评分结果，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_comprehesive_evaluation_score2

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `sharpe_score` | decimal(28,16) | 夏普比率评分 |  |  |  |
| 7 | `sp_sharpe_score` | decimal(28,16) | 同类夏普比率对比评分 |  |  |  |
| 8 | `spp_sharpe_score` | decimal(28,16) | 同类同期限夏普比率对比评分 |  |  |  |
| 9 | `calmar_score` | decimal(28,16) | 卡玛比率评分 |  |  |  |
| 10 | `sp_calmar_score` | decimal(28,16) | 同类卡玛比率对比评分 |  |  |  |
| 11 | `spp_calmar_score` | decimal(28,16) | 同类同期限卡玛比率对比评分 |  |  |  |
| 12 | `ir_score` | decimal(28,16) | 信息比率评分 |  |  |  |
| 13 | `sp_ir_score` | decimal(28,16) | 同类信息比率对比评分 |  |  |  |
| 14 | `spp_ir_score` | decimal(28,16) | 同类同期限信息比率对比评分 |  |  |  |
| 15 | `macro_growth_comprehension_score` | decimal(28,16) | 宏观经济增长综合评分 |  |  |  |
| 16 | `strategy_comprehension_score` | decimal(28,16) | 策略综合评价评分 |  |  |  |
| 17 | `industry_comprehension_score` | decimal(28,16) | 行业综合评分 |  |  |  |
| 18 | `return_forecast_score` | decimal(28,16) | 收益预测评分 |  |  |  |
| 19 | `risk_forecast_score` | decimal(28,16) | 风险预测评分 |  |  |  |
| 20 | `scale_manage_score` | decimal(28,16) | 规模管理能力评分 |  |  |  |
| 21 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 22 | `create_time` | datetime | 创建时间 |  |  |  |
| 23 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 21 | `synthesis_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 22 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 154. 联合智评理财产品综合评价三级指标评分表（`lh_dc_wealth_comprehesive_evaluation_score3`）

- **业务主键**：`product_code,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品综合评价三级指标评分结果，母产品登记编码维度。
- **同名副本**：calculation_metric.lh_dc_wealth_comprehesive_evaluation_score3

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 5 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 6 | `quarter_sharpe_score` | decimal(28,16) | 近3个月夏普比率评分 |  |  |  |
| 7 | `half_sharpe_score` | decimal(28,16) | 近6个月夏普比率评分 |  |  |  |
| 8 | `one_year_sharpe_score` | decimal(28,16) | 近1年夏普比率评分 |  |  |  |
| 9 | `establishment_sharpe_score` | decimal(28,16) | 成立以来夏普比率评分 |  |  |  |
| 10 | `sp_quarter_sharpe_rank_score` | decimal(28,16) | 近3个月夏普比率同类排名评分 |  |  |  |
| 11 | `sp_half_sharpe_rank_score` | decimal(28,16) | 近6个月夏普比率同类排名评分 |  |  |  |
| 12 | `sp_one_year_sharpe_rank_score` | decimal(28,16) | 近1年夏普比率同类排名评分 |  |  |  |
| 13 | `sp_establishment_sharpe_rank_score` | decimal(28,16) | 成立以来夏普比率同类排名评分 |  |  |  |
| 14 | `spp_quarter_sharpe_rank_score` | decimal(28,16) | 近3个月夏普比率同类同期限排名评分 |  |  |  |
| 15 | `spp_half_sharpe_rank_score` | decimal(28,16) | 近6个月夏普比率同类同期限排名评分 |  |  |  |
| 16 | `spp_one_year_sharpe_rank_score` | decimal(28,16) | 近1年夏普比率同类同期限排名评分 |  |  |  |
| 17 | `spp_establishment_sharpe_rank_score` | decimal(28,16) | 成立以来夏普比率同类同期限排名评分 |  |  |  |
| 18 | `quarter_calmar_score` | decimal(28,16) | 近3个月卡玛比率评分 |  |  |  |
| 19 | `half_calmar_score` | decimal(28,16) | 近6个月卡玛比率评分 |  |  |  |
| 20 | `one_year_calmar_score` | decimal(28,16) | 近1年卡玛比率评分 |  |  |  |
| 21 | `establishment_calmar_score` | decimal(28,16) | 成立以来卡玛比率评分 |  |  |  |
| 22 | `sp_quarter_calmar_rank_score` | decimal(28,16) | 近3个月卡玛比率同类排名评分 |  |  |  |
| 23 | `sp_half_calmar_rank_score` | decimal(28,16) | 近6个月卡玛比率同类排名评分 |  |  |  |
| 24 | `sp_one_year_calmar_rank_score` | decimal(28,16) | 近1年卡玛比率同类排名评分 |  |  |  |
| 25 | `sp_establishment_calmar_rank_score` | decimal(28,16) | 成立以来卡玛比率同类排名评分 |  |  |  |
| 26 | `spp_quarter_calmar_rank_score` | decimal(28,16) | 近3个月卡玛比率同类同期限排名评分 |  |  |  |
| 27 | `spp_half_calmar_rank_score` | decimal(28,16) | 近6个月卡玛比率同类同期限排名评分 |  |  |  |
| 28 | `spp_one_year_calmar_rank_score` | decimal(28,16) | 近1年卡玛比率同类同期限排名评分 |  |  |  |
| 29 | `spp_establishment_calmar_rank_score` | decimal(28,16) | 成立以来卡玛比率同类同期限排名评分 |  |  |  |
| 30 | `quarter_ir_score` | decimal(28,16) | 近3个月信息比率评分 |  |  |  |
| 31 | `half_ir_score` | decimal(28,16) | 近6个月信息比率评分 |  |  |  |
| 32 | `one_year_ir_score` | decimal(28,16) | 近1年信息比率评分 |  |  |  |
| 33 | `establishment_ir_score` | decimal(28,16) | 成立以来信息比率评分 |  |  |  |
| 34 | `sp_quarter_ir_rank_score` | decimal(28,16) | 近3个月信息比率同类排名评分 |  |  |  |
| 35 | `sp_half_ir_rank_score` | decimal(28,16) | 近6个月信息比率同类排名评分 |  |  |  |
| 36 | `sp_one_year_ir_rank_score` | decimal(28,16) | 近1年信息比率同类排名评分 |  |  |  |
| 37 | `sp_establishment_ir_rank_score` | decimal(28,16) | 成立以来信息比率同类排名评分 |  |  |  |
| 38 | `spp_quarter_ir_rank_score` | decimal(28,16) | 近3个月信息比率同类同期限排名评分 |  |  |  |
| 39 | `spp_half_ir_rank_score` | decimal(28,16) | 近6个月信息比率同类同期限排名评分 |  |  |  |
| 40 | `spp_one_year_ir_rank_score` | decimal(28,16) | 近1年信息比率同类同期限排名评分 |  |  |  |
| 41 | `spp_establishment_ir_rank_score` | decimal(28,16) | 成立以来信息比率同类同期限排名评分 |  |  |  |
| 42 | `macro_comprehesion_score` | decimal(28,16) | 宏观经济表现综合评分 |  |  |  |
| 43 | `currency_market_comprehension_score` | decimal(28,16) | 货币市场表现综合评分 |  |  |  |
| 44 | `inv_manager_number_comprehension_score` | decimal(28,16) | 投资经理人数综合评分 |  |  |  |
| 45 | `inv_manager_highest_degree_comprehension_score` | decimal(28,16) | 投资经理最高学历综合评分 |  |  |  |
| 46 | `inv_manager_change_times_comprehension_score` | decimal(28,16) | 投资经理变更次数综合评分 |  |  |  |
| 47 | `inv_manager_duration_comprehension_score` | decimal(28,16) | 投资经理任职时间综合评分 |  |  |  |
| 48 | `strategy_qualitative_comprehension_score` | decimal(28,16) | 策略定性表现综合评分 |  |  |  |
| 49 | `industry_policy_comprehension_score` | decimal(28,16) | 行业政策综合评分 |  |  |  |
| 50 | `public_opinion_comprehension_score` | decimal(28,16) | 舆情综合评分 |  |  |  |
| 51 | `regulatory_penalties_comprehension_score` | decimal(28,16) | 监管处罚综合评分 |  |  |  |
| 52 | `scale_score` | decimal(28,16) | 管理规模评分 |  |  |  |
| 53 | `scale_change_rate_score` | decimal(28,16) | 规模变动率评分 |  |  |  |
| 56 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 57 | `create_time` | datetime | 创建时间 |  |  |  |
| 58 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 54 | `synthesis_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 55 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 155. 理财产品评价定量指标同类平均值表（`lh_dc_wealth_sp_evaluation_avg`）

- **业务主键**：`same_prod_type,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品评价定量指标的同类平均值数据。
- **同名副本**：calculation_metric.lh_dc_wealth_sp_evaluation_avg

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 5 | `sp_prod_num` | int(11) | 同类产品数量 |  |  |  |
| 6 | `sp_seven_day_annual_return_avg` | decimal(28,16) | 近7日年化收益率同类均值 |  |  |  |
| 7 | `sp_quater_annual_return_avg` | decimal(28,16) | 近3个月收益率同类均值 |  |  |  |
| 8 | `sp_half_annual_return_avg` | decimal(28,16) | 近6个月收益率同类均值 |  |  |  |
| 9 | `sp_one_year_annual_return_avg` | decimal(28,16) | 近1年收益率同类均值 |  |  |  |
| 10 | `sp_establishment_annual_return_avg` | decimal(28,16) | 成立以来收益率同类均值 |  |  |  |
| 11 | `sp_period_annual_return_max_avg` | decimal(28,16) | 最高开放周期收益率同类均值 |  |  |  |
| 12 | `sp_period_annual_return_min_avg` | decimal(28,16) | 最低开放周期收益率同类均值 |  |  |  |
| 13 | `sp_period_annual_return_last_avg` | decimal(28,16) | 最近一个开放周期收益率同类均值 |  |  |  |
| 14 | `sp_seven_day_annual_return_avg_devi` | decimal(28,16) | 近7日年化收益率同类均值-偏离 |  |  |  |
| 15 | `sp_quater_annual_return_avg_devi` | decimal(28,16) | 近3个月收益率同类均值-偏离 |  |  |  |
| 16 | `sp_half_annual_return_avg_devi` | decimal(28,16) | 近6个月收益率同类均值-偏离 |  |  |  |
| 17 | `sp_one_year_annual_return_avg_devi` | decimal(28,16) | 近1年收益率同类均值-偏离 |  |  |  |
| 18 | `sp_establishment_annual_return_avg_devi` | decimal(28,16) | 成立以来收益率同类均值-偏离 |  |  |  |
| 19 | `sp_period_annual_return_max_avg_devi` | decimal(28,16) | 最高开放周期收益率同类均值-偏离 |  |  |  |
| 20 | `sp_period_annual_return_min_avg_devi` | decimal(28,16) | 最低开放周期收益率同类均值-偏离 |  |  |  |
| 21 | `sp_period_annual_return_last_avg_devi` | decimal(28,16) | 最近一个开放周期收益率同类均值-偏离 |  |  |  |
| 22 | `sp_quater_max_drawdown_avg` | decimal(28,16) | 近3个月最大回撤同类均值 |  |  |  |
| 23 | `sp_half_max_drawdown_avg` | decimal(28,16) | 近6个月最大回撤同类均值 |  |  |  |
| 24 | `sp_one_year_max_drawdown_avg` | decimal(28,16) | 近1年最大回撤同类均值 |  |  |  |
| 25 | `sp_establishment_max_drawdown_avg` | decimal(28,16) | 成立以来最大回撤同类均值 |  |  |  |
| 26 | `sp_period_max_drawdown_max_avg` | decimal(28,16) | 最高开放周期最大回撤同类均值 |  |  |  |
| 27 | `sp_period_max_drawdown_min_avg` | decimal(28,16) | 最低开放周期最大回撤同类均值 |  |  |  |
| 28 | `sp_period_max_drawdown_last_avg` | decimal(28,16) | 最近一个开放周期最大回撤同类均值 |  |  |  |
| 29 | `sp_quater_max_drawdown_avg_devi` | decimal(28,16) | 近3个月最大回撤同类均值-偏离 |  |  |  |
| 30 | `sp_half_max_drawdown_avg_devi` | decimal(28,16) | 近6个月最大回撤同类均值-偏离 |  |  |  |
| 31 | `sp_one_year_max_drawdown_avg_devi` | decimal(28,16) | 近1年最大回撤同类均值-偏离 |  |  |  |
| 32 | `sp_establishment_max_drawdown_avg_devi` | decimal(28,16) | 成立以来最大回撤同类均值-偏离 |  |  |  |
| 33 | `sp_period_max_drawdown_max_avg_devi` | decimal(28,16) | 最高开放周期最大回撤同类均值-偏离 |  |  |  |
| 34 | `sp_period_max_drawdown_min_avg_devi` | decimal(28,16) | 最低开放周期最大回撤同类均值-偏离 |  |  |  |
| 35 | `sp_period_max_drawdown_last_avg_devi` | decimal(28,16) | 最近一个开放周期最大回撤同类均值-偏离 |  |  |  |
| 36 | `sp_quater_volatility_avg` | decimal(28,16) | 近3个月波动率同类均值 |  |  |  |
| 37 | `sp_half_volatility_avg` | decimal(28,16) | 近6个月波动率同类均值 |  |  |  |
| 38 | `sp_one_year_volatility_avg` | decimal(28,16) | 近1年波动率同类均值 |  |  |  |
| 39 | `sp_establishment_volatility_avg` | decimal(28,16) | 成立以来波动率同类均值 |  |  |  |
| 40 | `sp_quater_volatility_avg_devi` | decimal(28,16) | 近3个月波动率同类均值-偏离 |  |  |  |
| 41 | `sp_half_volatility_avg_devi` | decimal(28,16) | 近6个月波动率同类均值-偏离 |  |  |  |
| 42 | `sp_one_year_volatility_avg_devi` | decimal(28,16) | 近1年波动率同类均值-偏离 |  |  |  |
| 43 | `sp_establishment_volatility_avg_devi` | decimal(28,16) | 成立以来波动率同类均值-偏离 |  |  |  |
| 44 | `sp_quater_downward_volatility_avg` | decimal(28,16) | 近3个月下行波动率同类均值 |  |  |  |
| 45 | `sp_half_downward_volatility_avg` | decimal(28,16) | 近6个月下行波动率同类均值 |  |  |  |
| 46 | `sp_one_year_downward_volatility_avg` | decimal(28,16) | 近1年下行波动率同类均值 |  |  |  |
| 47 | `sp_establishment_downward_volatility_avg` | decimal(28,16) | 成立以来下行波动率同类均值 |  |  |  |
| 48 | `sp_quater_downward_volatility_avg_devi` | decimal(28,16) | 近3个月下行波动率同类均值-偏离 |  |  |  |
| 49 | `sp_half_downward_volatility_avg_devi` | decimal(28,16) | 近6个月下行波动率同类均值-偏离 |  |  |  |
| 50 | `sp_one_year_downward_volatility_avg_devi` | decimal(28,16) | 近1年下行波动率同类均值-偏离 |  |  |  |
| 51 | `sp_establishment_downward_volatility_avg_devi` | decimal(28,16) | 成立以来下行波动率同类均值-偏离 |  |  |  |
| 52 | `sp_quarter_sharpe_avg` | decimal(28,16) | 近3个月夏普比率同类均值 |  |  |  |
| 53 | `sp_half_sharpe_avg` | decimal(28,16) | 近6个月夏普比率同类均值 |  |  |  |
| 54 | `sp_one_year_sharpe_avg` | decimal(28,16) | 近1年夏普比率同类均值 |  |  |  |
| 55 | `sp_establishment_sharpe_avg` | decimal(28,16) | 成立以来夏普比率同类均值 |  |  |  |
| 56 | `sp_quarter_sharpe_avg_devi` | decimal(28,16) | 近3个月夏普比率同类均值-偏离 |  |  |  |
| 57 | `sp_half_sharpe_avg_devi` | decimal(28,16) | 近6个月夏普比率同类均值-偏离 |  |  |  |
| 58 | `sp_one_year_sharpe_avg_devi` | decimal(28,16) | 近1年夏普比率同类均值-偏离 |  |  |  |
| 59 | `sp_establishment_sharpe_avg_devi` | decimal(28,16) | 成立以来夏普比率同类均值-偏离 |  |  |  |
| 60 | `sp_quarter_calmar_avg` | decimal(28,16) | 近3个月卡玛比率同类均值 |  |  |  |
| 61 | `sp_half_calmar_avg` | decimal(28,16) | 近6个月卡玛比率同类均值 |  |  |  |
| 62 | `sp_one_year_calmar_avg` | decimal(28,16) | 近1年卡玛比率同类均值 |  |  |  |
| 63 | `sp_establishment_calmar_avg` | decimal(28,16) | 成立以来卡玛比率同类均值 |  |  |  |
| 64 | `sp_quarter_calmar_avg_devi` | decimal(28,16) | 近3个月卡玛比率同类均值-偏离 |  |  |  |
| 65 | `sp_half_calmar_avg_devi` | decimal(28,16) | 近6个月卡玛比率同类均值-偏离 |  |  |  |
| 66 | `sp_one_year_calmar_avg_devi` | decimal(28,16) | 近1年卡玛比率同类均值-偏离 |  |  |  |
| 67 | `sp_establishment_calmar_avg_devi` | decimal(28,16) | 成立以来卡玛比率同类均值-偏离 |  |  |  |
| 68 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 69 | `create_time` | datetime | 创建时间 |  |  |  |
| 70 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 68 | `synthesis_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 69 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 70 | `risk_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 71 | `income_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 156. 理财产品评价定量指标同类中位数表（`lh_dc_wealth_sp_evaluation_median`）

- **业务主键**：`same_prod_type,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品评价定量指标的同类中位数数据。
- **同名副本**：calculation_metric.lh_dc_wealth_sp_evaluation_median

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_prod_type` | varchar(24) | 同类产品类型 |  |  |  |
| 4 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 5 | `sp_prod_num` | int(11) | 同类产品数量 |  |  |  |
| 6 | `sp_seven_day_annual_return_median` | decimal(28,16) | 近7日年化收益率同类中位数 |  |  |  |
| 7 | `sp_quater_annual_return_median` | decimal(28,16) | 近3个月收益率同类中位数 |  |  |  |
| 8 | `sp_half_annual_return_median` | decimal(28,16) | 近6个月收益率同类中位数 |  |  |  |
| 9 | `sp_one_year_annual_return_median` | decimal(28,16) | 近1年收益率同类中位数 |  |  |  |
| 10 | `sp_establishment_annual_return_median` | decimal(28,16) | 成立以来收益率同类中位数 |  |  |  |
| 11 | `sp_period_annual_return_max_median` | decimal(28,16) | 最高开放周期收益率同类中位数 |  |  |  |
| 12 | `sp_period_annual_return_min_median` | decimal(28,16) | 最低开放周期收益率同类中位数 |  |  |  |
| 13 | `sp_period_annual_return_last_median` | decimal(28,16) | 最近一个开放周期收益率同类中位数 |  |  |  |
| 14 | `sp_seven_day_annual_return_median_devi` | decimal(28,16) | 近7日年化收益率同类中位数-偏离 |  |  |  |
| 15 | `sp_quater_annual_return_median_devi` | decimal(28,16) | 近3个月收益率同类中位数-偏离 |  |  |  |
| 16 | `sp_half_annual_return_median_devi` | decimal(28,16) | 近6个月收益率同类中位数-偏离 |  |  |  |
| 17 | `sp_one_year_annual_return_median_devi` | decimal(28,16) | 近1年收益率同类中位数-偏离 |  |  |  |
| 18 | `sp_establishment_annual_return_median_devi` | decimal(28,16) | 成立以来收益率同类中位数-偏离 |  |  |  |
| 19 | `sp_period_annual_return_max_median_devi` | decimal(28,16) | 最高开放周期收益率同类中位数-偏离 |  |  |  |
| 20 | `sp_period_annual_return_min_median_devi` | decimal(28,16) | 最低开放周期收益率同类中位数-偏离 |  |  |  |
| 21 | `sp_period_annual_return_last_median_devi` | decimal(28,16) | 最近一个开放周期收益率同类中位数-偏离 |  |  |  |
| 22 | `sp_quater_max_drawdown_median` | decimal(28,16) | 近3个月最大回撤同类中位数 |  |  |  |
| 23 | `sp_half_max_drawdown_median` | decimal(28,16) | 近6个月最大回撤同类中位数 |  |  |  |
| 24 | `sp_one_year_max_drawdown_median` | decimal(28,16) | 近1年最大回撤同类中位数 |  |  |  |
| 25 | `sp_establishment_max_drawdown_median` | decimal(28,16) | 成立以来最大回撤同类中位数 |  |  |  |
| 26 | `sp_period_max_drawdown_max_median` | decimal(28,16) | 最高开放周期最大回撤同类中位数 |  |  |  |
| 27 | `sp_period_max_drawdown_min_median` | decimal(28,16) | 最低开放周期最大回撤同类中位数 |  |  |  |
| 28 | `sp_period_max_drawdown_last_median` | decimal(28,16) | 最近一个开放周期最大回撤同类中位数 |  |  |  |
| 29 | `sp_quater_max_drawdown_median_devi` | decimal(28,16) | 近3个月最大回撤同类中位数-偏离 |  |  |  |
| 30 | `sp_half_max_drawdown_median_devi` | decimal(28,16) | 近6个月最大回撤同类中位数-偏离 |  |  |  |
| 31 | `sp_one_year_max_drawdown_median_devi` | decimal(28,16) | 近1年最大回撤同类中位数-偏离 |  |  |  |
| 32 | `sp_establishment_max_drawdown_median_devi` | decimal(28,16) | 成立以来最大回撤同类中位数-偏离 |  |  |  |
| 33 | `sp_period_max_drawdown_max_median_devi` | decimal(28,16) | 最高开放周期最大回撤同类中位数-偏离 |  |  |  |
| 34 | `sp_period_max_drawdown_min_median_devi` | decimal(28,16) | 最低开放周期最大回撤同类中位数-偏离 |  |  |  |
| 35 | `sp_period_max_drawdown_last_median_devi` | decimal(28,16) | 最近一个开放周期最大回撤同类中位数-偏离 |  |  |  |
| 36 | `sp_quater_volatility_median` | decimal(28,16) | 近3个月波动率同类中位数 |  |  |  |
| 37 | `sp_half_volatility_median` | decimal(28,16) | 近6个月波动率同类中位数 |  |  |  |
| 38 | `sp_one_year_volatility_median` | decimal(28,16) | 近1年波动率同类中位数 |  |  |  |
| 39 | `sp_establishment_volatility_median` | decimal(28,16) | 成立以来波动率同类中位数 |  |  |  |
| 40 | `sp_quater_volatility_median_devi` | decimal(28,16) | 近3个月波动率同类中位数-偏离 |  |  |  |
| 41 | `sp_half_volatility_median_devi` | decimal(28,16) | 近6个月波动率同类中位数-偏离 |  |  |  |
| 42 | `sp_one_year_volatility_median_devi` | decimal(28,16) | 近1年波动率同类中位数-偏离 |  |  |  |
| 43 | `sp_establishment_volatility_median_devi` | decimal(28,16) | 成立以来波动率同类中位数-偏离 |  |  |  |
| 44 | `sp_quater_downward_volatility_median` | decimal(28,16) | 近3个月下行波动率同类中位数 |  |  |  |
| 45 | `sp_half_downward_volatility_median` | decimal(28,16) | 近6个月下行波动率同类中位数 |  |  |  |
| 46 | `sp_one_year_downward_volatility_median` | decimal(28,16) | 近1年下行波动率同类中位数 |  |  |  |
| 47 | `sp_establishment_downward_volatility_median` | decimal(28,16) | 成立以来下行波动率同类中位数 |  |  |  |
| 48 | `sp_quater_downward_volatility_median_devi` | decimal(28,16) | 近3个月下行波动率同类中位数-偏离 |  |  |  |
| 49 | `sp_half_downward_volatility_median_devi` | decimal(28,16) | 近6个月下行波动率同类中位数-偏离 |  |  |  |
| 50 | `sp_one_year_downward_volatility_median_devi` | decimal(28,16) | 近1年下行波动率同类中位数-偏离 |  |  |  |
| 51 | `sp_establishment_downward_volatility_median_devi` | decimal(28,16) | 成立以来下行波动率同类中位数-偏离 |  |  |  |
| 52 | `sp_quarter_sharpe_median` | decimal(28,16) | 近3个月夏普比率同类中位数 |  |  |  |
| 53 | `sp_half_sharpe_median` | decimal(28,16) | 近6个月夏普比率同类中位数 |  |  |  |
| 54 | `sp_one_year_sharpe_median` | decimal(28,16) | 近1年夏普比率同类中位数 |  |  |  |
| 55 | `sp_establishment_sharpe_median` | decimal(28,16) | 成立以来夏普比率同类中位数 |  |  |  |
| 56 | `sp_quarter_sharpe_median_devi` | decimal(28,16) | 近3个月夏普比率同类中位数-偏离 |  |  |  |
| 57 | `sp_half_sharpe_median_devi` | decimal(28,16) | 近6个月夏普比率同类中位数-偏离 |  |  |  |
| 58 | `sp_one_year_sharpe_median_devi` | decimal(28,16) | 近1年夏普比率同类中位数-偏离 |  |  |  |
| 59 | `sp_establishment_sharpe_median_devi` | decimal(28,16) | 成立以来夏普比率同类中位数-偏离 |  |  |  |
| 60 | `sp_quarter_calmar_median` | decimal(28,16) | 近3个月卡玛比率同类中位数 |  |  |  |
| 61 | `sp_half_calmar_median` | decimal(28,16) | 近6个月卡玛比率同类中位数 |  |  |  |
| 62 | `sp_one_year_calmar_median` | decimal(28,16) | 近1年卡玛比率同类中位数 |  |  |  |
| 63 | `sp_establishment_calmar_median` | decimal(28,16) | 成立以来卡玛比率同类中位数 |  |  |  |
| 64 | `sp_quarter_calmar_median_devi` | decimal(28,16) | 近3个月卡玛比率同类中位数-偏离 |  |  |  |
| 65 | `sp_half_calmar_median_devi` | decimal(28,16) | 近6个月卡玛比率同类中位数-偏离 |  |  |  |
| 66 | `sp_one_year_calmar_median_devi` | decimal(28,16) | 近1年卡玛比率同类中位数-偏离 |  |  |  |
| 67 | `sp_establishment_calmar_median_devi` | decimal(28,16) | 成立以来卡玛比率同类中位数-偏离 |  |  |  |
| 68 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 69 | `create_time` | datetime | 创建时间 |  |  |  |
| 70 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 68 | `synthesis_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 69 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 70 | `risk_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 71 | `income_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 157. 理财产品评价定量指标同类同期限平均值表（`lh_dc_wealth_spp_evaluation_avg`）

- **业务主键**：`same_product_type_and_period,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品评价定量指标的同类同期限平均值数据。
- **同名副本**：calculation_metric.lh_dc_wealth_spp_evaluation_avg

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 4 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 5 | `spp_prod_num` | int(11) | 同类同期限产品数量 |  |  |  |
| 6 | `spp_seven_day_annual_return_avg` | decimal(28,16) | 近7日年化收益率同类同期限均值 |  |  |  |
| 7 | `spp_quater_annual_return_avg` | decimal(28,16) | 近3个月收益率同类同期限均值 |  |  |  |
| 8 | `spp_half_annual_return_avg` | decimal(28,16) | 近6个月收益率同类同期限均值 |  |  |  |
| 9 | `spp_one_year_annual_return_avg` | decimal(28,16) | 近1年收益率同类同期限均值 |  |  |  |
| 10 | `spp_establishment_annual_return_avg` | decimal(28,16) | 成立以来收益率同类同期限均值 |  |  |  |
| 11 | `spp_period_annual_return_max_avg` | decimal(28,16) | 最高开放周期收益率同类同期限均值 |  |  |  |
| 12 | `spp_period_annual_return_min_avg` | decimal(28,16) | 最低开放周期收益率同类同期限均值 |  |  |  |
| 13 | `spp_period_annual_return_last_avg` | decimal(28,16) | 最近一个开放周期收益率同类同期限均值 |  |  |  |
| 14 | `spp_seven_day_annual_return_avg_devi` | decimal(28,16) | 近7日年化收益率同类同期限均值-偏离 |  |  |  |
| 15 | `spp_quater_annual_return_avg_devi` | decimal(28,16) | 近3个月收益率同类同期限均值-偏离 |  |  |  |
| 16 | `spp_half_annual_return_avg_devi` | decimal(28,16) | 近6个月收益率同类同期限均值-偏离 |  |  |  |
| 17 | `spp_one_year_annual_return_avg_devi` | decimal(28,16) | 近1年收益率同类同期限均值-偏离 |  |  |  |
| 18 | `spp_establishment_annual_return_avg_devi` | decimal(28,16) | 成立以来收益率同类同期限均值-偏离 |  |  |  |
| 19 | `spp_period_annual_return_max_avg_devi` | decimal(28,16) | 最高开放周期收益率同类同期限均值-偏离 |  |  |  |
| 20 | `spp_period_annual_return_min_avg_devi` | decimal(28,16) | 最低开放周期收益率同类同期限均值-偏离 |  |  |  |
| 21 | `spp_period_annual_return_last_avg_devi` | decimal(28,16) | 最近一个开放周期收益率同类同期限均值-偏离 |  |  |  |
| 22 | `spp_quater_max_drawdown_avg` | decimal(28,16) | 近3个月最大回撤同类同期限均值 |  |  |  |
| 23 | `spp_half_max_drawdown_avg` | decimal(28,16) | 近6个月最大回撤同类同期限均值 |  |  |  |
| 24 | `spp_one_year_max_drawdown_avg` | decimal(28,16) | 近1年最大回撤同类同期限均值 |  |  |  |
| 25 | `spp_establishment_max_drawdown_avg` | decimal(28,16) | 成立以来最大回撤同类同期限均值 |  |  |  |
| 26 | `spp_period_max_drawdown_max_avg` | decimal(28,16) | 最高开放周期最大回撤同类同期限均值 |  |  |  |
| 27 | `spp_period_max_drawdown_min_avg` | decimal(28,16) | 最低开放周期最大回撤同类同期限均值 |  |  |  |
| 28 | `spp_period_max_drawdown_last_avg` | decimal(28,16) | 最近一个开放周期最大回撤同类同期限均值 |  |  |  |
| 29 | `spp_quater_max_drawdown_avg_devi` | decimal(28,16) | 近3个月最大回撤同类同期限均值-偏离 |  |  |  |
| 30 | `spp_half_max_drawdown_avg_devi` | decimal(28,16) | 近6个月最大回撤同类同期限均值-偏离 |  |  |  |
| 31 | `spp_one_year_max_drawdown_avg_devi` | decimal(28,16) | 近1年最大回撤同类同期限均值-偏离 |  |  |  |
| 32 | `spp_establishment_max_drawdown_avg_devi` | decimal(28,16) | 成立以来最大回撤同类同期限均值-偏离 |  |  |  |
| 33 | `spp_period_max_drawdown_max_avg_devi` | decimal(28,16) | 最高开放周期最大回撤同类同期限均值-偏离 |  |  |  |
| 34 | `spp_period_max_drawdown_min_avg_devi` | decimal(28,16) | 最低开放周期最大回撤同类同期限均值-偏离 |  |  |  |
| 35 | `spp_period_max_drawdown_last_avg_devi` | decimal(28,16) | 最近一个开放周期最大回撤同类同期限均值-偏离 |  |  |  |
| 36 | `spp_quater_volatility_avg` | decimal(28,16) | 近3个月波动率同类同期限均值 |  |  |  |
| 37 | `spp_half_volatility_avg` | decimal(28,16) | 近6个月波动率同类同期限均值 |  |  |  |
| 38 | `spp_one_year_volatility_avg` | decimal(28,16) | 近1年波动率同类同期限均值 |  |  |  |
| 39 | `spp_establishment_volatility_avg` | decimal(28,16) | 成立以来波动率同类同期限均值 |  |  |  |
| 40 | `spp_quater_volatility_avg_devi` | decimal(28,16) | 近3个月波动率同类同期限均值-偏离 |  |  |  |
| 41 | `spp_half_volatility_avg_devi` | decimal(28,16) | 近6个月波动率同类同期限均值-偏离 |  |  |  |
| 42 | `spp_one_year_volatility_avg_devi` | decimal(28,16) | 近1年波动率同类同期限均值-偏离 |  |  |  |
| 43 | `spp_establishment_volatility_avg_devi` | decimal(28,16) | 成立以来波动率同类同期限均值-偏离 |  |  |  |
| 44 | `spp_quater_downward_volatility_avg` | decimal(28,16) | 近3个月下行波动率同类同期限均值 |  |  |  |
| 45 | `spp_half_downward_volatility_avg` | decimal(28,16) | 近6个月下行波动率同类同期限均值 |  |  |  |
| 46 | `spp_one_year_downward_volatility_avg` | decimal(28,16) | 近1年下行波动率同类同期限均值 |  |  |  |
| 47 | `spp_establishment_downward_volatility_avg` | decimal(28,16) | 成立以来下行波动率同类同期限均值 |  |  |  |
| 48 | `spp_quater_downward_volatility_avg_devi` | decimal(28,16) | 近3个月下行波动率同类同期限均值-偏离 |  |  |  |
| 49 | `spp_half_downward_volatility_avg_devi` | decimal(28,16) | 近6个月下行波动率同类同期限均值-偏离 |  |  |  |
| 50 | `spp_one_year_downward_volatility_avg_devi` | decimal(28,16) | 近1年下行波动率同类同期限均值-偏离 |  |  |  |
| 51 | `spp_establishment_downward_volatility_avg_devi` | decimal(28,16) | 成立以来下行波动率同类同期限均值-偏离 |  |  |  |
| 52 | `spp_quarter_sharpe_avg` | decimal(28,16) | 近3个月夏普比率同类同期限均值 |  |  |  |
| 53 | `spp_half_sharpe_avg` | decimal(28,16) | 近6个月夏普比率同类同期限均值 |  |  |  |
| 54 | `spp_one_year_sharpe_avg` | decimal(28,16) | 近1年夏普比率同类同期限均值 |  |  |  |
| 55 | `spp_establishment_sharpe_avg` | decimal(28,16) | 成立以来夏普比率同类同期限均值 |  |  |  |
| 56 | `spp_quarter_sharpe_avg_devi` | decimal(28,16) | 近3个月夏普比率同类同期限均值-偏离 |  |  |  |
| 57 | `spp_half_sharpe_avg_devi` | decimal(28,16) | 近6个月夏普比率同类同期限均值-偏离 |  |  |  |
| 58 | `spp_one_year_sharpe_avg_devi` | decimal(28,16) | 近1年夏普比率同类同期限均值-偏离 |  |  |  |
| 59 | `spp_establishment_sharpe_avg_devi` | decimal(28,16) | 成立以来夏普比率同类同期限均值-偏离 |  |  |  |
| 60 | `spp_quarter_calmar_avg` | decimal(28,16) | 近3个月卡玛比率同类同期限均值 |  |  |  |
| 61 | `spp_half_calmar_avg` | decimal(28,16) | 近6个月卡玛比率同类同期限均值 |  |  |  |
| 62 | `spp_one_year_calmar_avg` | decimal(28,16) | 近1年卡玛比率同类同期限均值 |  |  |  |
| 63 | `spp_establishment_calmar_avg` | decimal(28,16) | 成立以来卡玛比率同类同期限均值 |  |  |  |
| 64 | `spp_quarter_calmar_avg_devi` | decimal(28,16) | 近3个月卡玛比率同类同期限均值-偏离 |  |  |  |
| 65 | `spp_half_calmar_avg_devi` | decimal(28,16) | 近6个月卡玛比率同类同期限均值-偏离 |  |  |  |
| 66 | `spp_one_year_calmar_avg_devi` | decimal(28,16) | 近1年卡玛比率同类同期限均值-偏离 |  |  |  |
| 67 | `spp_establishment_calmar_avg_devi` | decimal(28,16) | 成立以来卡玛比率同类同期限均值-偏离 |  |  |  |
| 68 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 69 | `create_time` | datetime | 创建时间 |  |  |  |
| 70 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 68 | `synthesis_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 69 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 70 | `risk_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 71 | `income_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 158. 理财产品评价定量指标同类同期限中位数表（`lh_dc_wealth_spp_evaluation_median`）

- **业务主键**：`same_product_type_and_period,calculate_date`
- **表说明**：该表用来存储联合智评每月理财产品评价定量指标的同类同期限中位数数据。
- **同名副本**：calculation_metric.lh_dc_wealth_spp_evaluation_median

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | int(11) | 自增主键 | PRI |  |  |
| 2 | `product_code` | varchar(24) | 产品登记编码 | MUL | 关联lh_dc_wealth_product的product_code，获取产品信息 |  |
| 3 | `same_product_type_and_period` | varchar(24) | 同类同期限产品类型 |  |  |  |
| 4 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 5 | `spp_prod_num` | int(11) | 同类同期限产品数量 |  |  |  |
| 6 | `spp_seven_day_annual_return_median` | decimal(28,16) | 近7日年化收益率同类同期限中位数 |  |  |  |
| 7 | `spp_quater_annual_return_median` | decimal(28,16) | 近3个月收益率同类同期限中位数 |  |  |  |
| 8 | `spp_half_annual_return_median` | decimal(28,16) | 近6个月收益率同类同期限中位数 |  |  |  |
| 9 | `spp_one_year_annual_return_median` | decimal(28,16) | 近1年收益率同类同期限中位数 |  |  |  |
| 10 | `spp_establishment_annual_return_median` | decimal(28,16) | 成立以来收益率同类同期限中位数 |  |  |  |
| 11 | `spp_period_annual_return_max_median` | decimal(28,16) | 最高开放周期收益率同类同期限中位数 |  |  |  |
| 12 | `spp_period_annual_return_min_median` | decimal(28,16) | 最低开放周期收益率同类同期限中位数 |  |  |  |
| 13 | `spp_period_annual_return_last_median` | decimal(28,16) | 最近一个开放周期收益率同类同期限中位数 |  |  |  |
| 14 | `spp_seven_day_annual_return_median_devi` | decimal(28,16) | 近7日年化收益率同类同期限中位数-偏离 |  |  |  |
| 15 | `spp_quater_annual_return_median_devi` | decimal(28,16) | 近3个月收益率同类同期限中位数-偏离 |  |  |  |
| 16 | `spp_half_annual_return_median_devi` | decimal(28,16) | 近6个月收益率同类同期限中位数-偏离 |  |  |  |
| 17 | `spp_one_year_annual_return_median_devi` | decimal(28,16) | 近1年收益率同类同期限中位数-偏离 |  |  |  |
| 18 | `spp_establishment_annual_return_median_devi` | decimal(28,16) | 成立以来收益率同类同期限中位数-偏离 |  |  |  |
| 19 | `spp_period_annual_return_max_median_devi` | decimal(28,16) | 最高开放周期收益率同类同期限中位数-偏离 |  |  |  |
| 20 | `spp_period_annual_return_min_median_devi` | decimal(28,16) | 最低开放周期收益率同类同期限中位数-偏离 |  |  |  |
| 21 | `spp_period_annual_return_last_median_devi` | decimal(28,16) | 最近一个开放周期收益率同类同期限中位数-偏离 |  |  |  |
| 22 | `spp_quater_max_drawdown_median` | decimal(28,16) | 近3个月最大回撤同类同期限中位数 |  |  |  |
| 23 | `spp_half_max_drawdown_median` | decimal(28,16) | 近6个月最大回撤同类同期限中位数 |  |  |  |
| 24 | `spp_one_year_max_drawdown_median` | decimal(28,16) | 近1年最大回撤同类同期限中位数 |  |  |  |
| 25 | `spp_establishment_max_drawdown_median` | decimal(28,16) | 成立以来最大回撤同类同期限中位数 |  |  |  |
| 26 | `spp_period_max_drawdown_max_median` | decimal(28,16) | 最高开放周期最大回撤同类同期限中位数 |  |  |  |
| 27 | `spp_period_max_drawdown_min_median` | decimal(28,16) | 最低开放周期最大回撤同类同期限中位数 |  |  |  |
| 28 | `spp_period_max_drawdown_last_median` | decimal(28,16) | 最近一个开放周期最大回撤同类同期限中位数 |  |  |  |
| 29 | `spp_quater_max_drawdown_median_devi` | decimal(28,16) | 近3个月最大回撤同类同期限中位数-偏离 |  |  |  |
| 30 | `spp_half_max_drawdown_median_devi` | decimal(28,16) | 近6个月最大回撤同类同期限中位数-偏离 |  |  |  |
| 31 | `spp_one_year_max_drawdown_median_devi` | decimal(28,16) | 近1年最大回撤同类同期限中位数-偏离 |  |  |  |
| 32 | `spp_establishment_max_drawdown_median_devi` | decimal(28,16) | 成立以来最大回撤同类同期限中位数-偏离 |  |  |  |
| 33 | `spp_period_max_drawdown_max_median_devi` | decimal(28,16) | 最高开放周期最大回撤同类同期限中位数-偏离 |  |  |  |
| 34 | `spp_period_max_drawdown_min_median_devi` | decimal(28,16) | 最低开放周期最大回撤同类同期限中位数-偏离 |  |  |  |
| 35 | `spp_period_max_drawdown_last_median_devi` | decimal(28,16) | 最近一个开放周期最大回撤同类同期限中位数-偏离 |  |  |  |
| 36 | `spp_quater_volatility_median` | decimal(28,16) | 近3个月波动率同类同期限中位数 |  |  |  |
| 37 | `spp_half_volatility_median` | decimal(28,16) | 近6个月波动率同类同期限中位数 |  |  |  |
| 38 | `spp_one_year_volatility_median` | decimal(28,16) | 近1年波动率同类同期限中位数 |  |  |  |
| 39 | `spp_establishment_volatility_median` | decimal(28,16) | 成立以来波动率同类同期限中位数 |  |  |  |
| 40 | `spp_quater_volatility_median_devi` | decimal(28,16) | 近3个月波动率同类同期限中位数-偏离 |  |  |  |
| 41 | `spp_half_volatility_median_devi` | decimal(28,16) | 近6个月波动率同类同期限中位数-偏离 |  |  |  |
| 42 | `spp_one_year_volatility_median_devi` | decimal(28,16) | 近1年波动率同类同期限中位数-偏离 |  |  |  |
| 43 | `spp_establishment_volatility_median_devi` | decimal(28,16) | 成立以来波动率同类同期限中位数-偏离 |  |  |  |
| 44 | `spp_quater_downward_volatility_median` | decimal(28,16) | 近3个月下行波动率同类同期限中位数 |  |  |  |
| 45 | `spp_half_downward_volatility_median` | decimal(28,16) | 近6个月下行波动率同类同期限中位数 |  |  |  |
| 46 | `spp_one_year_downward_volatility_median` | decimal(28,16) | 近1年下行波动率同类同期限中位数 |  |  |  |
| 47 | `spp_establishment_downward_volatility_median` | decimal(28,16) | 成立以来下行波动率同类同期限中位数 |  |  |  |
| 48 | `spp_quater_downward_volatility_median_devi` | decimal(28,16) | 近3个月下行波动率同类同期限中位数-偏离 |  |  |  |
| 49 | `spp_half_downward_volatility_median_devi` | decimal(28,16) | 近6个月下行波动率同类同期限中位数-偏离 |  |  |  |
| 50 | `spp_one_year_downward_volatility_median_devi` | decimal(28,16) | 近1年下行波动率同类同期限中位数-偏离 |  |  |  |
| 51 | `spp_establishment_downward_volatility_median_devi` | decimal(28,16) | 成立以来下行波动率同类同期限中位数-偏离 |  |  |  |
| 52 | `spp_quarter_sharpe_median` | decimal(28,16) | 近3个月夏普比率同类同期限中位数 |  |  |  |
| 53 | `spp_half_sharpe_median` | decimal(28,16) | 近6个月夏普比率同类同期限中位数 |  |  |  |
| 54 | `spp_one_year_sharpe_median` | decimal(28,16) | 近1年夏普比率同类同期限中位数 |  |  |  |
| 55 | `spp_establishment_sharpe_median` | decimal(28,16) | 成立以来夏普比率同类同期限中位数 |  |  |  |
| 56 | `spp_quarter_sharpe_median_devi` | decimal(28,16) | 近3个月夏普比率同类同期限中位数-偏离 |  |  |  |
| 57 | `spp_half_sharpe_median_devi` | decimal(28,16) | 近6个月夏普比率同类同期限中位数-偏离 |  |  |  |
| 58 | `spp_one_year_sharpe_median_devi` | decimal(28,16) | 近1年夏普比率同类同期限中位数-偏离 |  |  |  |
| 59 | `spp_establishment_sharpe_median_devi` | decimal(28,16) | 成立以来夏普比率同类同期限中位数-偏离 |  |  |  |
| 60 | `spp_quarter_calmar_median` | decimal(28,16) | 近3个月卡玛比率同类同期限中位数 |  |  |  |
| 61 | `spp_half_calmar_median` | decimal(28,16) | 近6个月卡玛比率同类同期限中位数 |  |  |  |
| 62 | `spp_one_year_calmar_median` | decimal(28,16) | 近1年卡玛比率同类同期限中位数 |  |  |  |
| 63 | `spp_establishment_calmar_median` | decimal(28,16) | 成立以来卡玛比率同类同期限中位数 |  |  |  |
| 64 | `spp_quarter_calmar_median_devi` | decimal(28,16) | 近3个月卡玛比率同类同期限中位数-偏离 |  |  |  |
| 65 | `spp_half_calmar_median_devi` | decimal(28,16) | 近6个月卡玛比率同类同期限中位数-偏离 |  |  |  |
| 66 | `spp_one_year_calmar_median_devi` | decimal(28,16) | 近1年卡玛比率同类同期限中位数-偏离 |  |  |  |
| 67 | `spp_establishment_calmar_median_devi` | decimal(28,16) | 成立以来卡玛比率同类同期限中位数-偏离 |  |  |  |
| 68 | `valid` | tinyint(4) | 是否有效 |  |  |  |
| 69 | `create_time` | datetime | 创建时间 |  |  |  |
| 70 | `update_time` | datetime | 修改时间 | MUL |  |  |
| 68 | `synthesis_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 69 | `income_etl_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 70 | `risk_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |
| 71 | `income_valid` | tinyint(4) | 来源表是否有效（禁止对外展示） |  |  | 实库新增 |

#### 159. 理财产品年化单利收益率表_年份分表（`lh_dc_wealth_annualized_simple_return_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的单利年化收益率和对应业绩比较基准（下限）的单利年化收益率、是否达预期和偏离度，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_annualized_simple_return_2019`、`lh_dc_wealth_annualized_simple_return_2020`、`lh_dc_wealth_annualized_simple_return_2021`、`lh_dc_wealth_annualized_simple_return_2022`、`lh_dc_wealth_annualized_simple_return_2023`、`lh_dc_wealth_annualized_simple_return_2024`、`lh_dc_wealth_annualized_simple_return_2025`、`lh_dc_wealth_annualized_simple_return_2026`、`lh_dc_wealth_annualized_simple_return_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_annualized_simple_return` | decimal(28,16) | 近7日产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 6 | `seven_day_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 7 | `seven_day_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近7日单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近7日单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 9 | `seven_day_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近7日单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 10 | `month_annualized_simple_return` | decimal(28,16) | 近一个月产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 11 | `month_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 12 | `month_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 13 | `month_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近一个月单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近一个月单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 15 | `month_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近一个月单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 16 | `quarter_annualized_simple_return` | decimal(28,16) | 近三个月产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 17 | `quarter_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 18 | `quarter_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 19 | `quarter_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近三个月单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近三个月单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 21 | `quarter_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近三个月单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 22 | `half_annualized_simple_return` | decimal(28,16) | 近六个月产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 23 | `half_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 24 | `half_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 25 | `half_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近六个月单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近六个月单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 27 | `half_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近六个月单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 28 | `one_year_annualized_simple_return` | decimal(28,16) | 近一年产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 29 | `one_year_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 30 | `one_year_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 31 | `one_year_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近一年单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `one_year_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近一年单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 33 | `one_year_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近一年单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 34 | `two_year_annualized_simple_return` | decimal(28,16) | 近两年产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 35 | `two_year_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 36 | `two_year_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 37 | `two_year_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近两年单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `two_year_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近两年单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 39 | `two_year_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近两年单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 40 | `three_year_annualized_simple_return` | decimal(28,16) | 近三年产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 41 | `three_year_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 42 | `three_year_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 43 | `three_year_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近三年单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `three_year_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近三年单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 45 | `three_year_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近三年单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 46 | `this_quarter_annualized_simple_return` | decimal(28,16) | 本季以来产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 47 | `this_quarter_annualized_simple_return_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 48 | `this_quarter_annualized_simple_return_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 49 | `this_quarter_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 本季以来单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_quarter_annualized_simple_return_benchmark_lower_dev` | decimal(28,16) | 本季以来单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 51 | `this_quarter_annualized_simple_return_benchmark_upper_dev` | decimal(28,16) | 本季以来单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 52 | `this_year_annualized_simple_return` | decimal(28,16) | 今年以来产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 53 | `this_year_annualized_simple_return_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 54 | `this_year_annualized_simple_return_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 55 | `this_year_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 今年以来单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `this_year_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 今年以来单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 57 | `this_year_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 今年以来单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 58 | `establishment_annualized_simple_return` | decimal(28,16) | 成立以来产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 59 | `establishment_annualized_simple_return_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 60 | `establishment_annualized_simple_return_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 61 | `establishment_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 成立以来单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 62 | `establishment_annualized_simple_return_benchmark_lower_dev` | decimal(28,16) | 成立以来单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 63 | `establishment_annualized_simple_return_benchmark_upper_dev` | decimal(28,16) | 成立以来单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 64 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 65 | `create_time` | datetime | 创建日期 |  |  |  |
| 66 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 160. 理财产品年化单利收益率表2_年份分表（`lh_dc_wealth_annualized_simple_return2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的单利年化收益率和对应业绩比较基准（中枢、上限）的单利年化收益率、是否达预期和偏离度，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_annualized_simple_return2_2019`、`lh_dc_wealth_annualized_simple_return2_2020`、`lh_dc_wealth_annualized_simple_return2_2021`、`lh_dc_wealth_annualized_simple_return2_2022`、`lh_dc_wealth_annualized_simple_return2_2023`、`lh_dc_wealth_annualized_simple_return2_2024`、`lh_dc_wealth_annualized_simple_return2_2025`、`lh_dc_wealth_annualized_simple_return2_2026`、`lh_dc_wealth_annualized_simple_return2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_ann_simple_return_benchmark_middle` | decimal(28,16) | 近7日业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_ann_simple_return_below_benchmark_upper` | decimal(28,16) | 近7日年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 6 | `seven_day_ann_simple_return_below_benchmark_middle` | decimal(28,16) | 近7日年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 7 | `seven_day_ann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近7日年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 8 | `month_ann_simple_return_benchmark_middle` | decimal(28,16) | 近一个月业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 9 | `month_ann_simple_return_below_benchmark_upper` | decimal(28,16) | 近一个月年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 10 | `month_ann_simple_return_below_benchmark_middle` | decimal(28,16) | 近一个月年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 11 | `month_ann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近一个月年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 12 | `quarter_ann_simple_return_benchmark_middle` | decimal(28,16) | 近三个月业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 13 | `quarter_ann_simple_return_below_benchmark_upper` | decimal(28,16) | 近三个月年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 14 | `quarter_ann_simple_return_below_benchmark_middle` | decimal(28,16) | 近三个月年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 15 | `quarter_ann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近三个月年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `half_ann_simple_return_benchmark_middle` | decimal(28,16) | 近六个月业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 17 | `half_ann_simple_return_below_benchmark_upper` | decimal(28,16) | 近六个月年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 18 | `half_ann_simple_return_below_benchmark_middle` | decimal(28,16) | 近六个月年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 19 | `half_ann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近六个月年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 20 | `one_year_ann_simple_return_benchmark_middle` | decimal(28,16) | 近一年业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 21 | `one_year_ann_simple_return_below_benchmark_upper` | decimal(28,16) | 近一年年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 22 | `one_year_ann_simple_return_below_benchmark_middle` | decimal(28,16) | 近一年年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 23 | `one_year_ann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近一年年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 24 | `two_year_ann_simple_return_benchmark_middle` | decimal(28,16) | 近两年业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 25 | `two_year_ann_simple_return_below_benchmark_upper` | decimal(28,16) | 近两年年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 26 | `two_year_ann_simple_return_below_benchmark_middle` | decimal(28,16) | 近两年年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 27 | `two_year_ann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近两年年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 28 | `three_year_ann_simple_return_benchmark_middle` | decimal(28,16) | 近三年业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 29 | `three_year_ann_simple_return_below_benchmark_upper` | decimal(28,16) | 近三年年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 30 | `three_year_ann_simple_return_below_benchmark_middle` | decimal(28,16) | 近三年年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 31 | `three_year_ann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近三年年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 32 | `this_month_ann_simple_return_benchmark_middle` | decimal(28,16) | 本月以来业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 33 | `this_month_ann_simple_return_below_benchmark_upper` | decimal(28,16) | 本月以来年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 34 | `this_month_ann_simple_return_below_benchmark_middle` | decimal(28,16) | 本月以来年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 35 | `this_month_ann_simple_return_benchmark_middle_dev` | decimal(28,16) | 本月以来年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 36 | `this_quarter_ann_simple_return_benchmark_middle` | decimal(28,16) | 本季以来业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 37 | `this_quarter_ann_simple_return_below_benchmark_upper` | decimal(28,16) | 本季以来年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 38 | `this_quarter_ann_simple_return_below_benchmark_middle` | decimal(28,16) | 本季以来年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 39 | `this_quarter_ann_simple_return_benchmark_middle_dev` | decimal(28,16) | 本季以来年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 40 | `this_year_ann_simple_return_benchmark_middle` | decimal(28,16) | 今年以来业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 41 | `this_year_ann_simple_return_below_benchmark_upper` | decimal(28,16) | 今年以来年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 42 | `this_year_ann_simple_return_below_benchmark_middle` | decimal(28,16) | 今年以来年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 43 | `this_year_ann_simple_return_benchmark_middle_dev` | decimal(28,16) | 今年以来年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 44 | `establishment_ann_simple_return_benchmark_middle` | decimal(28,16) | 成立以来业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 45 | `establishment_ann_simple_return_below_benchmark_upper` | decimal(28,16) | 成立以来年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 46 | `establishment_ann_simple_return_below_benchmark_middle` | decimal(28,16) | 成立以来年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 47 | `establishment_ann_simple_return_benchmark_middle_dev` | decimal(28,16) | 成立以来年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 48 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 49 | `create_time` | datetime | 创建日期 |  |  |  |
| 50 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 161. 理财产品年化单利收益率表_最新计算日期（`lh_dc_wealth_annualized_simple_return_latest`）

- **业务主键**：`sub_id`
- **表说明**：该表用来存储理财产品子产品最新计算日期的单利年化收益率和对应业绩比较基准的单利年化收益率、是否达预期和偏离度，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本季度以来、今年以来、成立以来

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | UNI | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL | 截至目前，每个sub_id最新的一个计算日期 |  |
| 4 | `seven_day_annualized_simple_return` | decimal(28,16) | 近7日产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 6 | `seven_day_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 7 | `seven_day_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近7日单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近7日单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 9 | `seven_day_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近7日单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 10 | `month_annualized_simple_return` | decimal(28,16) | 近一个月产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 11 | `month_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 12 | `month_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 13 | `month_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近一个月单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近一个月单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 15 | `month_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近一个月单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 16 | `quarter_annualized_simple_return` | decimal(28,16) | 近三个月产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 17 | `quarter_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 18 | `quarter_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 19 | `quarter_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近三个月单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近三个月单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 21 | `quarter_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近三个月单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 22 | `half_annualized_simple_return` | decimal(28,16) | 近六个月产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 23 | `half_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 24 | `half_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 25 | `half_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近六个月单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近六个月单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 27 | `half_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近六个月单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 28 | `one_year_annualized_simple_return` | decimal(28,16) | 近一年产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 29 | `one_year_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 30 | `one_year_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 31 | `one_year_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近一年单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `one_year_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近一年单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 33 | `one_year_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近一年单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 34 | `two_year_annualized_simple_return` | decimal(28,16) | 近两年产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 35 | `two_year_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 36 | `two_year_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 37 | `two_year_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近两年单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `two_year_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近两年单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 39 | `two_year_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近两年单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 40 | `three_year_annualized_simple_return` | decimal(28,16) | 近三年产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 41 | `three_year_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 42 | `three_year_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 43 | `three_year_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 近三年单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `three_year_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近三年单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 45 | `three_year_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近三年单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 46 | `this_quarter_annualized_simple_return` | decimal(28,16) | 本季以来产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 47 | `this_quarter_annualized_simple_return_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 48 | `this_quarter_annualized_simple_return_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 49 | `this_quarter_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 本季以来单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_quarter_annualized_simple_return_benchmark_lower_dev` | decimal(28,16) | 本季以来单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 51 | `this_quarter_annualized_simple_return_benchmark_upper_dev` | decimal(28,16) | 本季以来单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 52 | `this_year_annualized_simple_return` | decimal(28,16) | 今年以来产品单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 53 | `this_year_annualized_simple_return_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 54 | `this_year_annualized_simple_return_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 55 | `this_year_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 今年以来单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `this_year_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 今年以来单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 57 | `this_year_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 今年以来单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 58 | `establishment_annualized_simple_return` | decimal(28,16) | 成立以来产品单利年化收益率（%） | MUL | 数据带%，例如，10代表10% |  |
| 59 | `establishment_annualized_simple_return_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 60 | `establishment_annualized_simple_return_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限单利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 61 | `establishment_annualized_simple_return_below_benchmark_lower` | decimal(28,16) | 成立以来单利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 62 | `establishment_annualized_simple_return_benchmark_lower_dev` | decimal(28,16) | 成立以来单利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 63 | `establishment_annualized_simple_return_benchmark_upper_dev` | decimal(28,16) | 成立以来单利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 64 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 65 | `create_time` | datetime | 创建日期 |  |  |  |
| 66 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 162. 理财产品年化复利收益率表_年份分表（`lh_dc_wealth_annualized_compound_return_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的复利年化收益率和对应业绩比较基准的复利年化收益率、是否达预期和偏离度，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_annualized_compound_return_2019`、`lh_dc_wealth_annualized_compound_return_2020`、`lh_dc_wealth_annualized_compound_return_2021`、`lh_dc_wealth_annualized_compound_return_2022`、`lh_dc_wealth_annualized_compound_return_2023`、`lh_dc_wealth_annualized_compound_return_2024`、`lh_dc_wealth_annualized_compound_return_2025`、`lh_dc_wealth_annualized_compound_return_2026`、`lh_dc_wealth_annualized_compound_return_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_annualized_compound_return` | decimal(28,16) | 近7日产品复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 6 | `seven_day_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 7 | `seven_day_annualized_compound_return_below_benchmark_lower` | decimal(28,16) | 近7日复利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_annualized_compound_return_benchmark_lower_dev` | decimal(28,16) | 近7日复利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 9 | `seven_day_annualized_compound_return_benchmark_upper_dev` | decimal(28,16) | 近7日复利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 10 | `month_annualized_compound_return` | decimal(28,16) | 近一个月产品复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 11 | `month_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 12 | `month_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 13 | `month_annualized_compound_return_below_benchmark_lower` | decimal(28,16) | 近一个月复利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_annualized_compound_return_benchmark_lower_deviation` | decimal(28,16) | 近一个月复利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 15 | `month_annualized_compound_return_benchmark_upper_deviation` | decimal(28,16) | 近一个月复利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 16 | `quarter_annualized_compound_return` | decimal(28,16) | 近三个月产品复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 17 | `quarter_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 18 | `quarter_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 19 | `quarter_annualized_compound_return_below_benchmark_lower` | decimal(28,16) | 近三个月复利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_annualized_compound_return_benchmark_lower_deviation` | decimal(28,16) | 近三个月复利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 21 | `quarter_annualized_compound_return_benchmark_upper_deviation` | decimal(28,16) | 近三个月复利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 22 | `half_annualized_compound_return` | decimal(28,16) | 近六个月产品复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 23 | `half_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 24 | `half_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 25 | `half_annualized_compound_return_below_benchmark_lower` | decimal(28,16) | 近六个月复利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_annualized_compound_return_benchmark_lower_deviation` | decimal(28,16) | 近六个月复利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 27 | `half_annualized_compound_return_benchmark_upper_deviation` | decimal(28,16) | 近六个月复利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 28 | `one_year_annualized_compound_return` | decimal(28,16) | 近一年产品复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 29 | `one_year_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 30 | `one_year_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 31 | `one_year_annualized_compound_return_below_benchmark_lower` | decimal(28,16) | 近一年复利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `one_year_annualized_compound_return_benchmark_lower_deviation` | decimal(28,16) | 近一年复利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 33 | `one_year_annualized_compound_return_benchmark_upper_deviation` | decimal(28,16) | 近一年复利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 34 | `two_year_annualized_compound_return` | decimal(28,16) | 近两年产品复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 35 | `two_year_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 36 | `two_year_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 37 | `two_year_annualized_compound_return_below_benchmark_lower` | decimal(28,16) | 近两年复利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `two_year_annualized_compound_return_benchmark_lower_deviation` | decimal(28,16) | 近两年复利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 39 | `two_year_annualized_compound_return_benchmark_upper_deviation` | decimal(28,16) | 近两年复利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 40 | `three_year_annualized_compound_return` | decimal(28,16) | 近三年产品复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 41 | `three_year_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 42 | `three_year_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 43 | `three_year_annualized_compound_return_below_benchmark_lower` | decimal(28,16) | 近三年复利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `three_year_annualized_compound_return_benchmark_lower_dev` | decimal(28,16) | 近三年复利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 45 | `three_year_annualized_compound_return_benchmark_upper_dev` | decimal(28,16) | 近三年复利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 46 | `this_quarter_annualized_compound_return` | decimal(28,16) | 本季以来产品复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 47 | `this_quarter_annualized_compound_return_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 48 | `this_quarter_annualized_compound_return_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 49 | `this_quarter_annualized_compound_return_below_benchmark_lower` | decimal(28,16) | 本季以来复利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_quarter_annualized_compound_return_benchmark_lower_dev` | decimal(28,16) | 本季以来复利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 51 | `this_quarter_annualized_compound_return_benchmark_upper_dev` | decimal(28,16) | 本季以来复利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 52 | `this_year_annualized_compound_return` | decimal(28,16) | 今年以来产品复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 53 | `this_year_annualized_compound_return_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 54 | `this_year_annualized_compound_return_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 55 | `this_year_annualized_compound_return_below_benchmark_lower` | decimal(28,16) | 今年以来复利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `this_year_annualized_compound_return_benchmark_lower_dev` | decimal(28,16) | 今年以来复利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 57 | `this_year_annualized_compound_return_benchmark_upper_dev` | decimal(28,16) | 今年以来复利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 58 | `establishment_annualized_compound_return` | decimal(28,16) | 成立以来产品复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 59 | `establishment_annualized_compound_return_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 60 | `establishment_annualized_compound_return_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限复利年化收益率（%） |  | 数据带%，例如，10代表10% |  |
| 61 | `establishment_annualized_compound_return_below_benchmark_low` | decimal(28,16) | 成立以来复利年化收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 62 | `establishment_annualized_compound_return_benchmark_lower_dev` | decimal(28,16) | 成立以来复利年化收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 63 | `establishment_annualized_compound_return_benchmark_upper_dev` | decimal(28,16) | 成立以来复利年化收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 64 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 65 | `create_time` | datetime | 创建日期 |  |  |  |
| 66 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 163. 理财产品年化复利收益率表2_年份分表（`lh_dc_wealth_annualized_compound_return2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的复利年化收益率、是否达预期和偏离度，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_annualized_compound_return2_2019`、`lh_dc_wealth_annualized_compound_return2_2020`、`lh_dc_wealth_annualized_compound_return2_2021`、`lh_dc_wealth_annualized_compound_return2_2022`、`lh_dc_wealth_annualized_compound_return2_2023`、`lh_dc_wealth_annualized_compound_return2_2024`、`lh_dc_wealth_annualized_compound_return2_2025`、`lh_dc_wealth_annualized_compound_return2_2026`、`lh_dc_wealth_annualized_compound_return2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_ann_compound_return_benchmark_middle` | decimal(28,16) | 近7日业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_ann_compound_return_below_benchmark_upper` | decimal(28,16) | 近7日年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 6 | `seven_day_ann_compound_return_below_benchmark_middle` | decimal(28,16) | 近7日年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 7 | `seven_day_ann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近7日年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 8 | `month_ann_compound_return_benchmark_middle` | decimal(28,16) | 近一个月业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 9 | `month_ann_compound_return_below_benchmark_upper` | decimal(28,16) | 近一个月年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 10 | `month_ann_compound_return_below_benchmark_middle` | decimal(28,16) | 近一个月年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 11 | `month_ann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近一个月年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 12 | `quarter_ann_compound_return_benchmark_middle` | decimal(28,16) | 近三个月业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 13 | `quarter_ann_compound_return_below_benchmark_upper` | decimal(28,16) | 近三个月年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 14 | `quarter_ann_compound_return_below_benchmark_middle` | decimal(28,16) | 近三个月年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 15 | `quarter_ann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近三个月年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `half_ann_compound_return_benchmark_middle` | decimal(28,16) | 近六个月业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 17 | `half_ann_compound_return_below_benchmark_upper` | decimal(28,16) | 近六个月年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 18 | `half_ann_compound_return_below_benchmark_middle` | decimal(28,16) | 近六个月年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 19 | `half_ann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近六个月年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 20 | `one_year_ann_compound_return_benchmark_middle` | decimal(28,16) | 近一年业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 21 | `one_year_ann_compound_return_below_benchmark_upper` | decimal(28,16) | 近一年年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 22 | `one_year_ann_compound_return_below_benchmark_middle` | decimal(28,16) | 近一年年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 23 | `one_year_ann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近一年年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 24 | `two_year_ann_compound_return_benchmark_middle` | decimal(28,16) | 近两年业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 25 | `two_year_ann_compound_return_below_benchmark_upper` | decimal(28,16) | 近两年年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 26 | `two_year_ann_compound_return_below_benchmark_middle` | decimal(28,16) | 近两年年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 27 | `two_year_ann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近两年年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 28 | `three_year_ann_compound_return_benchmark_middle` | decimal(28,16) | 近三年业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 29 | `three_year_ann_compound_return_below_benchmark_upper` | decimal(28,16) | 近三年年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 30 | `three_year_ann_compound_return_below_benchmark_middle` | decimal(28,16) | 近三年年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 31 | `three_year_ann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近三年年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 32 | `this_month_ann_compound_return_benchmark_middle` | decimal(28,16) | 本月以来业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 33 | `this_month_ann_compound_return_below_benchmark_upper` | decimal(28,16) | 本月以来年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 34 | `this_month_ann_compound_return_below_benchmark_middle` | decimal(28,16) | 本月以来年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 35 | `this_month_ann_compound_return_benchmark_middle_dev` | decimal(28,16) | 本月以来年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 36 | `this_quarter_ann_compound_return_benchmark_middle` | decimal(28,16) | 本季以来业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 37 | `this_quarter_ann_compound_return_below_benchmark_upper` | decimal(28,16) | 本季以来年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 38 | `this_quarter_ann_compound_return_below_benchmark_middle` | decimal(28,16) | 本季以来年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 39 | `this_quarter_ann_compound_return_benchmark_middle_dev` | decimal(28,16) | 本季以来年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 40 | `this_year_ann_compound_return_benchmark_middle` | decimal(28,16) | 今年以来业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 41 | `this_year_ann_compound_return_below_benchmark_upper` | decimal(28,16) | 今年以来年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 42 | `this_year_ann_compound_return_below_benchmark_middle` | decimal(28,16) | 今年以来年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 43 | `this_year_ann_compound_return_benchmark_middle_dev` | decimal(28,16) | 今年以来年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 44 | `establishment_ann_compound_return_benchmark_middle` | decimal(28,16) | 成立以来业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 45 | `establishment_ann_compound_return_below_benchmark_upper` | decimal(28,16) | 成立以来年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 46 | `establishment_ann_compound_return_below_benchmark_middle` | decimal(28,16) | 成立以来年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 47 | `establishment_ann_compound_return_benchmark_middle_dev` | decimal(28,16) | 成立以来年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 48 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 49 | `create_time` | datetime | 创建日期 |  |  |  |
| 50 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 164. 理财产品累计收益率表_年份分表（`lh_dc_wealth_accumulated_return_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的累计收益率和对应业绩比较基准的累计收益率、是否达预期和偏离度，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_accumulated_return_2019`、`lh_dc_wealth_accumulated_return_2020`、`lh_dc_wealth_accumulated_return_2021`、`lh_dc_wealth_accumulated_return_2022`、`lh_dc_wealth_accumulated_return_2023`、`lh_dc_wealth_accumulated_return_2024`、`lh_dc_wealth_accumulated_return_2025`、`lh_dc_wealth_accumulated_return_2026`、`lh_dc_wealth_accumulated_return_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_accumulated_return` | decimal(28,16) | 近7日产品累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_accumulated_return_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 6 | `seven_day_accumulated_return_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 7 | `seven_day_accumulated_return_below_benchmark_lower` | decimal(28,16) | 近7日累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_accumulated_return_benchmark_lower_deviation` | decimal(28,16) | 近7日累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 9 | `seven_day_accumulated_return_benchmark_upper_deviation` | decimal(28,16) | 近7日累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 10 | `month_accumulated_return` | decimal(28,16) | 近一个月产品累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 11 | `month_accumulated_return_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 12 | `month_accumulated_return_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 13 | `month_accumulated_return_below_benchmark_lower` | decimal(28,16) | 近一个月累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_accumulated_return_benchmark_lower_deviation` | decimal(28,16) | 近一个月累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 15 | `month_accumulated_return_benchmark_upper_deviation` | decimal(28,16) | 近一个月累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 16 | `quarter_accumulated_return` | decimal(28,16) | 近三个月产品累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 17 | `quarter_accumulated_return_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 18 | `quarter_accumulated_return_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 19 | `quarter_accumulated_return_below_benchmark_lower` | decimal(28,16) | 近三个月累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_accumulated_return_benchmark_lower_deviation` | decimal(28,16) | 近三个月累计收益率与业绩比较基准下限的偏离度（% ） |  | 数据带%，例如，10代表10% |  |
| 21 | `quarter_accumulated_return_benchmark_upper_deviation` | decimal(28,16) | 近三个月累计收益率与业绩比较基准上限的偏离度（% ） |  | 数据带%，例如，10代表10% |  |
| 22 | `half_accumulated_return` | decimal(28,16) | 近六个月产品累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 23 | `half_accumulated_return_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 24 | `half_accumulated_return_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 25 | `half_accumulated_return_below_benchmark_lower` | decimal(28,16) | 近六个月累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_accumulated_return_benchmark_lower_deviation` | decimal(28,16) | 近六个月累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 27 | `half_accumulated_return_benchmark_upper_deviation` | decimal(28,16) | 近六个月累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 28 | `one_year_accumulated_return` | decimal(28,16) | 近一年产品累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 29 | `one_year_accumulated_return_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 30 | `one_year_accumulated_return_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 31 | `one_year_accumulated_return_below_benchmark_lower` | decimal(28,16) | 近一年累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `one_year_accumulated_return_benchmark_lower_deviation` | decimal(28,16) | 近一年累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 33 | `one_year_accumulated_return_benchmark_upper_deviation` | decimal(28,16) | 近一年累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 34 | `two_year_accumulated_return` | decimal(28,16) | 近两年产品累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 35 | `two_year_accumulated_return_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 36 | `two_year_accumulated_return_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 37 | `two_year_accumulated_return_below_benchmark_lower` | decimal(28,16) | 近两年累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `two_year_accumulated_return_benchmark_lower_deviation` | decimal(28,16) | 近两年累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 39 | `two_year_accumulated_return_benchmark_upper_deviation` | decimal(28,16) | 近两年累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 40 | `three_year_accumulated_return` | decimal(28,16) | 近三年产品累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 41 | `three_year_accumulated_return_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 42 | `three_year_accumulated_return_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 43 | `three_year_accumulated_return_below_benchmark_lower` | decimal(28,16) | 近三年累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `three_year_accumulated_return_benchmark_lower_deviation` | decimal(28,16) | 近三年累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 45 | `three_year_accumulated_return_benchmark_upper_deviation` | decimal(28,16) | 近三年累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 46 | `this_quarter_accumulated_return` | decimal(28,16) | 本季以来产品累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 47 | `this_quarter_accumulated_return_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 48 | `this_quarter_accumulated_return_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 49 | `this_quarter_accumulated_return_below_benchmark_lower` | decimal(28,16) | 本季以来累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_quarter_accumulated_return_benchmark_lower_deviation` | decimal(28,16) | 本季以来累计收益率与业绩比较基准下限的偏离 度（%） |  | 数据带%，例如，10代表10% |  |
| 51 | `this_quarter_accumulated_return_benchmark_upper_deviation` | decimal(28,16) | 本季以来累计收益率与业绩比较基准上限的偏离 度（%） |  | 数据带%，例如，10代表10% |  |
| 52 | `this_year_accumulated_return` | decimal(28,16) | 今年以来产品累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 53 | `this_year_accumulated_return_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 54 | `this_year_accumulated_return_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 55 | `this_year_accumulated_return_below_benchmark_lower` | decimal(28,16) | 今年以来累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `this_year_accumulated_return_benchmark_lower_deviation` | decimal(28,16) | 今年以来累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 57 | `this_year_accumulated_return_benchmark_upper_deviation` | decimal(28,16) | 今年以来累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 58 | `establishment_accumulated_return` | decimal(28,16) | 成立以来产品累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 59 | `establishment_accumulated_return_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 60 | `establishment_accumulated_return_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 61 | `establishment_accumulated_return_below_benchmark_lower` | decimal(28,16) | 成立以来累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 62 | `establishment_accumulated_return_benchmark_lower_deviation` | decimal(28,16) | 成立以来累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 63 | `establishment_accumulated_return_benchmark_upper_deviation` | decimal(28,16) | 成立以来累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 64 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 65 | `create_time` | datetime | 创建日期 |  |  |  |
| 66 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 165. 理财产品累计收益率表2_年份分表（`lh_dc_wealth_accumulated_return2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的累计收益率、是否达预期和偏离度，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_accumulated_return2_2019`、`lh_dc_wealth_accumulated_return2_2020`、`lh_dc_wealth_accumulated_return2_2021`、`lh_dc_wealth_accumulated_return2_2022`、`lh_dc_wealth_accumulated_return2_2023`、`lh_dc_wealth_accumulated_return2_2024`、`lh_dc_wealth_accumulated_return2_2025`、`lh_dc_wealth_accumulated_return2_2026`、`lh_dc_wealth_accumulated_return2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_accumulated_return_benchmark_middle` | decimal(28,16) | 近7日业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_accumulated_return_below_benchmark_upper` | decimal(28,16) | 近7日累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 6 | `seven_day_accumulated_return_below_benchmark_middle` | decimal(28,16) | 近7日累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 7 | `seven_day_accumulated_return_benchmark_middle_dev` | decimal(28,16) | 近7日累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 8 | `month_accumulated_return_benchmark_middle` | decimal(28,16) | 近一个月业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 9 | `month_accumulated_return_below_benchmark_upper` | decimal(28,16) | 近一个月累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 10 | `month_accumulated_return_below_benchmark_middle` | decimal(28,16) | 近一个月累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 11 | `month_accumulated_return_benchmark_middle_dev` | decimal(28,16) | 近一个月累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 12 | `quarter_accumulated_return_benchmark_middle` | decimal(28,16) | 近三个月业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 13 | `quarter_accumulated_return_below_benchmark_upper` | decimal(28,16) | 近三个月累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 14 | `quarter_accumulated_return_below_benchmark_middle` | decimal(28,16) | 近三个月累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 15 | `quarter_accumulated_return_benchmark_middle_dev` | decimal(28,16) | 近三个月累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `half_accumulated_return_benchmark_middle` | decimal(28,16) | 近六个月业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 17 | `half_accumulated_return_below_benchmark_upper` | decimal(28,16) | 近六个月累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 18 | `half_accumulated_return_below_benchmark_middle` | decimal(28,16) | 近六个月累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 19 | `half_accumulated_return_benchmark_middle_dev` | decimal(28,16) | 近六个月累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 20 | `one_year_accumulated_return_benchmark_middle` | decimal(28,16) | 近一年业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 21 | `one_year_accumulated_return_below_benchmark_upper` | decimal(28,16) | 近一年累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 22 | `one_year_accumulated_return_below_benchmark_middle` | decimal(28,16) | 近一年累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 23 | `one_year_accumulated_return_benchmark_middle_dev` | decimal(28,16) | 近一年累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 24 | `two_year_accumulated_return_benchmark_middle` | decimal(28,16) | 近两年业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 25 | `two_year_accumulated_return_below_benchmark_upper` | decimal(28,16) | 近两年累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 26 | `two_year_accumulated_return_below_benchmark_middle` | decimal(28,16) | 近两年累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 27 | `two_year_accumulated_return_benchmark_middle_dev` | decimal(28,16) | 近两年累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 28 | `three_year_accumulated_return_benchmark_middle` | decimal(28,16) | 近三年业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 29 | `three_year_accumulated_return_below_benchmark_upper` | decimal(28,16) | 近三年累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 30 | `three_year_accumulated_return_below_benchmark_middle` | decimal(28,16) | 近三年累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 31 | `three_year_accumulated_return_benchmark_middle_dev` | decimal(28,16) | 近三年累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 32 | `this_month_accumulated_return_benchmark_middle` | decimal(28,16) | 本月以来业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 33 | `this_month_accumulated_return_below_benchmark_upper` | decimal(28,16) | 本月以来累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 34 | `this_month_accumulated_return_below_benchmark_middle` | decimal(28,16) | 本月以来累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 35 | `this_month_accumulated_return_benchmark_middle_dev` | decimal(28,16) | 本月以来累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 36 | `this_quarter_accumulated_return_benchmark_middle` | decimal(28,16) | 本季以来业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 37 | `this_quarter_accumulated_return_below_benchmark_upper` | decimal(28,16) | 本季以来累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 38 | `this_quarter_accumulated_return_below_benchmark_middle` | decimal(28,16) | 本季以来累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 39 | `this_quarter_accumulated_return_benchmark_middle_dev` | decimal(28,16) | 本季以来累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 40 | `this_year_accumulated_return_benchmark_middle` | decimal(28,16) | 今年以来业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 41 | `this_year_accumulated_return_below_benchmark_upper` | decimal(28,16) | 今年以来累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 42 | `this_year_accumulated_return_below_benchmark_middle` | decimal(28,16) | 今年以来累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 43 | `this_year_accumulated_return_benchmark_middle_dev` | decimal(28,16) | 今年以来累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 44 | `establishment_accumulated_return_benchmark_middle` | decimal(28,16) | 成立以来业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 45 | `establishment_accumulated_return_below_benchmark_upper` | decimal(28,16) | 成立以来累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 46 | `establishment_accumulated_return_below_benchmark_middle` | decimal(28,16) | 成立以来累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 47 | `establishment_accumulated_return_benchmark_middle_dev` | decimal(28,16) | 成立以来累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 48 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 49 | `create_time` | datetime | 创建日期 |  |  |  |
| 50 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 166. 理财产品固定费前累计收益率表_年份分表（`lh_dc_wealth_bff_accumulated_return_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的固定费前累计收益率指标，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_bff_accumulated_return_2019`、`lh_dc_wealth_bff_accumulated_return_2020`、`lh_dc_wealth_bff_accumulated_return_2021`、`lh_dc_wealth_bff_accumulated_return_2022`、`lh_dc_wealth_bff_accumulated_return_2023`、`lh_dc_wealth_bff_accumulated_return_2024`、`lh_dc_wealth_bff_accumulated_return_2025`、`lh_dc_wealth_bff_accumulated_return_2026`、`lh_dc_wealth_bff_accumulated_return_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_bffacc_return` | decimal(28,16) | 近7日产品固定费前累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_accumulated_return_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 6 | `seven_day_accumulated_return_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 7 | `seven_day_bffacc_return_below_benchmark_lower` | tinyint(4) | 近7日固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_bffacc_return_benchmark_lower_deviation` | decimal(28,16) | 近7日固定费前累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 9 | `seven_day_bffacc_return_benchmark_upper_deviation` | decimal(28,16) | 近7日固定费前累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 10 | `month_bffacc_return` | decimal(28,16) | 近一个月产品固定费前累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 11 | `month_accumulated_return_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 12 | `month_accumulated_return_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 13 | `month_bffacc_return_below_benchmark_lower` | tinyint(4) | 近一个月固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_bffacc_return_benchmark_lower_deviation` | decimal(28,16) | 近一个月固定费前累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 15 | `month_bffacc_return_benchmark_upper_deviation` | decimal(28,16) | 近一个月固定费前累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 16 | `quarter_bffacc_return` | decimal(28,16) | 近三个月产品固定费前累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 17 | `quarter_accumulated_return_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 18 | `quarter_accumulated_return_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 19 | `quarter_bffacc_return_below_benchmark_lower` | tinyint(4) | 近三个月固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_bffacc_return_benchmark_lower_deviation` | decimal(28,16) | 近三个月固定费前累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 21 | `quarter_bffacc_return_benchmark_upper_deviation` | decimal(28,16) | 近三个月固定费前累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 22 | `half_bffacc_return` | decimal(28,16) | 近六个月产品固定费前累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 23 | `half_accumulated_return_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 24 | `half_accumulated_return_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 25 | `half_bffacc_return_below_benchmark_lower` | tinyint(4) | 近六个月固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_bffacc_return_benchmark_lower_deviation` | decimal(28,16) | 近六个月固定费前累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 27 | `half_bffacc_return_benchmark_upper_deviation` | decimal(28,16) | 近六个月固定费前累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 28 | `one_year_bffacc_return` | decimal(28,16) | 近一年产品固定费前累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 29 | `one_year_accumulated_return_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 30 | `one_year_accumulated_return_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 31 | `one_year_bffacc_return_below_benchmark_lower` | tinyint(4) | 近一年固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `one_year_bffacc_return_benchmark_lower_deviation` | decimal(28,16) | 近一年固定费前累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 33 | `one_year_bffacc_return_benchmark_upper_deviation` | decimal(28,16) | 近一年固定费前累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 34 | `two_year_bffacc_return` | decimal(28,16) | 近两年产品固定费前累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 35 | `two_year_accumulated_return_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 36 | `two_year_accumulated_return_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 37 | `two_year_bffacc_return_below_benchmark_lower` | tinyint(4) | 近两年固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `two_year_bffacc_return_benchmark_lower_deviation` | decimal(28,16) | 近两年固定费前累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 39 | `two_year_bffacc_return_benchmark_upper_deviation` | decimal(28,16) | 近两年固定费前累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 40 | `three_year_bffacc_return` | decimal(28,16) | 近三年产品固定费前累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 41 | `three_year_accumulated_return_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 42 | `three_year_accumulated_return_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 43 | `three_year_bffacc_return_below_benchmark_lower` | tinyint(4) | 近三年固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `three_year_bffacc_return_benchmark_lower_deviation` | decimal(28,16) | 近三年固定费前累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 45 | `three_year_bffacc_return_benchmark_upper_deviation` | decimal(28,16) | 近三年固定费前累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 46 | `this_quarter_bffacc_return` | decimal(28,16) | 本季以来产品固定费前累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 47 | `this_quarter_accumulated_return_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 48 | `this_quarter_accumulated_return_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 49 | `this_quarter_bffacc_return_below_benchmark_lower` | tinyint(4) | 本季以来固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_quarter_bffacc_return_benchmark_lower_deviation` | decimal(28,16) | 本季以来固定费前累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 51 | `this_quarter_bffacc_return_benchmark_upper_deviation` | decimal(28,16) | 本季以来固定费前累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 52 | `this_year_bffacc_return` | decimal(28,16) | 今年以来产品固定费前累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 53 | `this_year_accumulated_return_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 54 | `this_year_accumulated_return_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 55 | `this_year_bffacc_return_below_benchmark_lower` | tinyint(4) | 今年以来固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `this_year_bffacc_return_benchmark_lower_deviation` | decimal(28,16) | 今年以来固定费前累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 57 | `this_year_bffacc_return_benchmark_upper_deviation` | decimal(28,16) | 今年以来固定费前累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 58 | `establishment_bffacc_return` | decimal(28,16) | 成立以来产品固定费前累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 59 | `establishment_accumulated_return_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 60 | `establishment_accumulated_return_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 61 | `establishment_bffacc_return_below_benchmark_lower` | tinyint(4) | 成立以来固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 62 | `establishment_bffacc_return_benchmark_lower_deviation` | decimal(28,16) | 成立以来固定费前累计收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 63 | `establishment_bffacc_return_benchmark_upper_deviation` | decimal(28,16) | 成立以来固定费前累计收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 64 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 65 | `create_time` | datetime | 创建日期 |  |  |  |
| 66 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 167. 理财产品固定费前累计收益率表2_年份分表（`lh_dc_wealth_bff_accumulated_return2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的固定费前累计收益率指标，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_bff_accumulated_return2_2019`、`lh_dc_wealth_bff_accumulated_return2_2020`、`lh_dc_wealth_bff_accumulated_return2_2021`、`lh_dc_wealth_bff_accumulated_return2_2022`、`lh_dc_wealth_bff_accumulated_return2_2023`、`lh_dc_wealth_bff_accumulated_return2_2024`、`lh_dc_wealth_bff_accumulated_return2_2025`、`lh_dc_wealth_bff_accumulated_return2_2026`、`lh_dc_wealth_bff_accumulated_return2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_accumulated_return_benchmark_middle` | decimal(28,16) | 近7日业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_bffacc_return_below_benchmark_upper` | decimal(28,16) | 近7日固定费前累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 6 | `seven_day_bffacc_return_below_benchmark_middle` | decimal(28,16) | 近7日固定费前累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 7 | `seven_day_bffacc_return_benchmark_middle_dev` | decimal(28,16) | 近7日固定费前累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 8 | `month_accumulated_return_benchmark_middle` | decimal(28,16) | 近一个月业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 9 | `month_bffacc_return_below_benchmark_upper` | decimal(28,16) | 近一个月固定费前累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 10 | `month_bffacc_return_below_benchmark_middle` | decimal(28,16) | 近一个月固定费前累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 11 | `month_bffacc_return_benchmark_middle_dev` | decimal(28,16) | 近一个月固定费前累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 12 | `quarter_accumulated_return_benchmark_middle` | decimal(28,16) | 近三个月业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 13 | `quarter_bffacc_return_below_benchmark_upper` | decimal(28,16) | 近三个月固定费前累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 14 | `quarter_bffacc_return_below_benchmark_middle` | decimal(28,16) | 近三个月固定费前累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 15 | `quarter_bffacc_return_benchmark_middle_dev` | decimal(28,16) | 近三个月固定费前累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `half_accumulated_return_benchmark_middle` | decimal(28,16) | 近六个月业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 17 | `half_bffacc_return_below_benchmark_upper` | decimal(28,16) | 近六个月固定费前累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 18 | `half_bffacc_return_below_benchmark_middle` | decimal(28,16) | 近六个月固定费前累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 19 | `half_bffacc_return_benchmark_middle_dev` | decimal(28,16) | 近六个月固定费前累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 20 | `one_year_accumulated_return_benchmark_middle` | decimal(28,16) | 近一年业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 21 | `one_year_bffacc_return_below_benchmark_upper` | decimal(28,16) | 近一年固定费前累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 22 | `one_year_bffacc_return_below_benchmark_middle` | decimal(28,16) | 近一年固定费前累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 23 | `one_year_bffacc_return_benchmark_middle_dev` | decimal(28,16) | 近一年固定费前累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 24 | `two_year_accumulated_return_benchmark_middle` | decimal(28,16) | 近两年业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 25 | `two_year_bffacc_return_below_benchmark_upper` | decimal(28,16) | 近两年固定费前累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 26 | `two_year_bffacc_return_below_benchmark_middle` | decimal(28,16) | 近两年固定费前累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 27 | `two_year_bffacc_return_benchmark_middle_dev` | decimal(28,16) | 近两年固定费前累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 28 | `three_year_accumulated_return_benchmark_middle` | decimal(28,16) | 近三年业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 29 | `three_year_bffacc_return_below_benchmark_upper` | decimal(28,16) | 近三年固定费前累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 30 | `three_year_bffacc_return_below_benchmark_middle` | decimal(28,16) | 近三年固定费前累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 31 | `three_year_bffacc_return_benchmark_middle_dev` | decimal(28,16) | 近三年固定费前累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 32 | `this_month_accumulated_return_benchmark_middle` | decimal(28,16) | 本月以来业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 33 | `this_month_bffacc_return_below_benchmark_upper` | decimal(28,16) | 本月以来固定费前累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 34 | `this_month_bffacc_return_below_benchmark_middle` | decimal(28,16) | 本月以来固定费前累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 35 | `this_month_bffacc_return_benchmark_middle_dev` | decimal(28,16) | 本月以来固定费前累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 36 | `this_quarter_accumulated_return_benchmark_middle` | decimal(28,16) | 本季以来业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 37 | `this_quarter_bffacc_return_below_benchmark_upper` | decimal(28,16) | 本季以来固定费前累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 38 | `this_quarter_bffacc_return_below_benchmark_middle` | decimal(28,16) | 本季以来固定费前累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 39 | `this_quarter_bffacc_return_benchmark_middle_dev` | decimal(28,16) | 本季以来固定费前累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 40 | `this_year_accumulated_return_benchmark_middle` | decimal(28,16) | 今年以来业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 41 | `this_year_bffacc_return_below_benchmark_upper` | decimal(28,16) | 今年以来固定费前累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 42 | `this_year_bffacc_return_below_benchmark_middle` | decimal(28,16) | 今年以来固定费前累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 43 | `this_year_bffacc_return_benchmark_middle_dev` | decimal(28,16) | 今年以来固定费前累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 44 | `establishment_accumulated_return_benchmark_middle` | decimal(28,16) | 成立以来业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 45 | `establishment_bffacc_return_below_benchmark_upper` | decimal(28,16) | 成立以来固定费前累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 46 | `establishment_bffacc_return_below_benchmark_middle` | decimal(28,16) | 成立以来固定费前累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 47 | `establishment_bffacc_return_benchmark_middle_dev` | decimal(28,16) | 成立以来固定费前累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 48 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 49 | `create_time` | datetime | 创建日期 |  |  |  |
| 50 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 168. 理财产品固定费前年化单利收益率表_年份分表（`lh_dc_wealth_bff_annualized_simple_return_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的固定费前单利年化收益率指标，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_bff_annualized_simple_return_2019`、`lh_dc_wealth_bff_annualized_simple_return_2020`、`lh_dc_wealth_bff_annualized_simple_return_2021`、`lh_dc_wealth_bff_annualized_simple_return_2022`、`lh_dc_wealth_bff_annualized_simple_return_2023`、`lh_dc_wealth_bff_annualized_simple_return_2024`、`lh_dc_wealth_bff_annualized_simple_return_2025`、`lh_dc_wealth_bff_annualized_simple_return_2026`、`lh_dc_wealth_bff_annualized_simple_return_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_bffann_simple_return` | decimal(28,16) | 近7日产品固定费前年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 6 | `seven_day_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 7 | `seven_day_bffann_simple_return_below_benchmark_lower` | tinyint(4) | 近7日固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_bffann_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近7日固定费前年化单利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 9 | `seven_day_bffann_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近7日固定费前年化单利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 10 | `month_bffann_simple_return` | decimal(28,16) | 近一个月产品固定费前年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 11 | `month_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 12 | `month_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 13 | `month_bffann_simple_return_below_benchmark_lower` | tinyint(4) | 近一个月固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_bffann_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近一个月固定费前年化单利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 15 | `month_bffann_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近一个月固定费前年化单利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 16 | `quarter_bffann_simple_return` | decimal(28,16) | 近三个月产品固定费前年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 17 | `quarter_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 18 | `quarter_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 19 | `quarter_bffann_simple_return_below_benchmark_lower` | tinyint(4) | 近三个月固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_bffann_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近三个月固定费前年化单利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 21 | `quarter_bffann_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近三个月固定费前年化单利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 22 | `half_bffann_simple_return` | decimal(28,16) | 近六个月产品固定费前年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 23 | `half_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 24 | `half_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 25 | `half_bffann_simple_return_below_benchmark_lower` | tinyint(4) | 近六个月固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_bffann_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近六个月固定费前年化单利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 27 | `half_bffann_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近六个月固定费前年化单利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 28 | `one_year_bffann_simple_return` | decimal(28,16) | 近一年产品固定费前年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 29 | `one_year_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 30 | `one_year_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 31 | `one_year_bffann_simple_return_below_benchmark_lower` | tinyint(4) | 近一年固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `one_year_bffann_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近一年固定费前年化单利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 33 | `one_year_bffann_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近一年固定费前年化单利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 34 | `two_year_bffann_simple_return` | decimal(28,16) | 近两年产品固定费前年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 35 | `two_year_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 36 | `two_year_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 37 | `two_year_bffann_simple_return_below_benchmark_lower` | tinyint(4) | 近两年固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `two_year_bffann_simple_return_benchmark_lower_deviation` | decimal(28,16) | 近两年固定费前年化单利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 39 | `two_year_bffann_simple_return_benchmark_upper_deviation` | decimal(28,16) | 近两年固定费前年化单利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 40 | `three_year_bffann_simple_return` | decimal(28,16) | 近三年产品固定费前年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 41 | `three_year_annualized_simple_return_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 42 | `three_year_annualized_simple_return_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 43 | `three_year_bffann_simple_return_below_benchmark_lower` | tinyint(4) | 近三年固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `three_year_bffann_simple_return_benchmark_lower_dev` | decimal(28,16) | 近三年固定费前年化单利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 45 | `three_year_bffann_simple_return_benchmark_upper_dev` | decimal(28,16) | 近三年固定费前年化单利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 46 | `this_quarter_bffann_simple_return` | decimal(28,16) | 本季以来产品固定费前年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 47 | `this_quarter_annualized_simple_return_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 48 | `this_quarter_annualized_simple_return_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 49 | `this_quarter_bffann_simple_return_below_benchmark_lower` | tinyint(4) | 本季以来固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_quarter_bffann_simple_return_benchmark_lower_dev` | decimal(28,16) | 本季以来固定费前年化单利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 51 | `this_quarter_bffann_simple_return_benchmark_upper_dev` | decimal(28,16) | 本季以来固定费前年化单利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 52 | `this_year_bffann_simple_return` | decimal(28,16) | 今年以来产品固定费前年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 53 | `this_year_annualized_simple_return_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 54 | `this_year_annualized_simple_return_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 55 | `this_year_bffann_simple_return_below_benchmark_lower` | tinyint(4) | 今年以来固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `this_year_bffann_simple_return_benchmark_lower_deviation` | decimal(28,16) | 今年以来固定费前年化单利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 57 | `this_year_bffann_simple_return_benchmark_upper_deviation` | decimal(28,16) | 今年以来固定费前年化单利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 58 | `establishment_bffann_simple_return` | decimal(28,16) | 成立以来产品固定费前年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 59 | `establishment_annualized_simple_return_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 60 | `establishment_annualized_simple_return_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限年化单利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 61 | `establishment_bffann_simple_return_below_benchmark_lower` | tinyint(4) | 成立以来固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 62 | `establishment_bffann_simple_return_benchmark_lower_dev` | decimal(28,16) | 成立以来固定费前年化单利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 63 | `establishment_bffann_simple_return_benchmark_upper_dev` | decimal(28,16) | 成立以来固定费前年化单利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 64 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 65 | `create_time` | datetime | 创建日期 |  |  |  |
| 66 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 169. 理财产品固定费前年化单利收益率表2_年份分表（`lh_dc_wealth_bff_annualized_simple_return2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的固定费前复利年化收益率指标，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_bff_annualized_simple_return2_2019`、`lh_dc_wealth_bff_annualized_simple_return2_2020`、`lh_dc_wealth_bff_annualized_simple_return2_2021`、`lh_dc_wealth_bff_annualized_simple_return2_2022`、`lh_dc_wealth_bff_annualized_simple_return2_2023`、`lh_dc_wealth_bff_annualized_simple_return2_2024`、`lh_dc_wealth_bff_annualized_simple_return2_2025`、`lh_dc_wealth_bff_annualized_simple_return2_2026`、`lh_dc_wealth_bff_annualized_simple_return2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_ann_simple_return_benchmark_middle` | decimal(28,16) | 近7日业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_bffann_simple_return_below_benchmark_upper` | decimal(28,16) | 近7日固定费前年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 6 | `seven_day_bffann_simple_return_below_benchmark_middle` | decimal(28,16) | 近7日固定费前年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 7 | `seven_day_bffann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近7日固定费前年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 8 | `month_ann_simple_return_benchmark_middle` | decimal(28,16) | 近一个月业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 9 | `month_bffann_simple_return_below_benchmark_upper` | decimal(28,16) | 近一个月固定费前年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 10 | `month_bffann_simple_return_below_benchmark_middle` | decimal(28,16) | 近一个月固定费前年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 11 | `month_bffann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近一个月固定费前年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 12 | `quarter_ann_simple_return_benchmark_middle` | decimal(28,16) | 近三个月业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 13 | `quarter_bffann_simple_return_below_benchmark_upper` | decimal(28,16) | 近三个月固定费前年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 14 | `quarter_bffann_simple_return_below_benchmark_middle` | decimal(28,16) | 近三个月固定费前年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 15 | `quarter_bffann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近三个月固定费前年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `half_ann_simple_return_benchmark_middle` | decimal(28,16) | 近六个月业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 17 | `half_bffann_simple_return_below_benchmark_upper` | decimal(28,16) | 近六个月固定费前年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 18 | `half_bffann_simple_return_below_benchmark_middle` | decimal(28,16) | 近六个月固定费前年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 19 | `half_bffann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近六个月固定费前年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 20 | `one_year_ann_simple_return_benchmark_middle` | decimal(28,16) | 近一年业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 21 | `one_year_bffann_simple_return_below_benchmark_upper` | decimal(28,16) | 近一年固定费前年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 22 | `one_year_bffann_simple_return_below_benchmark_middle` | decimal(28,16) | 近一年固定费前年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 23 | `one_year_bffann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近一年固定费前年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 24 | `two_year_ann_simple_return_benchmark_middle` | decimal(28,16) | 近两年业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 25 | `two_year_bffann_simple_return_below_benchmark_upper` | decimal(28,16) | 近两年固定费前年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 26 | `two_year_bffann_simple_return_below_benchmark_middle` | decimal(28,16) | 近两年固定费前年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 27 | `two_year_bffann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近两年固定费前年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 28 | `three_year_ann_simple_return_benchmark_middle` | decimal(28,16) | 近三年业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 29 | `three_year_bffann_simple_return_below_benchmark_upper` | decimal(28,16) | 近三年固定费前年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 30 | `three_year_bffann_simple_return_below_benchmark_middle` | decimal(28,16) | 近三年固定费前年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 31 | `three_year_bffann_simple_return_benchmark_middle_dev` | decimal(28,16) | 近三年固定费前年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 32 | `this_month_ann_simple_return_benchmark_middle` | decimal(28,16) | 本月以来业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 33 | `this_month_bffann_simple_return_below_benchmark_upper` | decimal(28,16) | 本月以来固定费前年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 34 | `this_month_bffann_simple_return_below_benchmark_middle` | decimal(28,16) | 本月以来固定费前年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 35 | `this_month_bffann_simple_return_benchmark_middle_dev` | decimal(28,16) | 本月以来固定费前年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 36 | `this_quarter_ann_simple_return_benchmark_middle` | decimal(28,16) | 本季以来业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 37 | `this_quarter_bffann_simple_return_below_benchmark_upper` | decimal(28,16) | 本季以来固定费前年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 38 | `this_quarter_bffann_simple_return_below_benchmark_middle` | decimal(28,16) | 本季以来固定费前年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 39 | `this_quarter_bffann_simple_return_benchmark_middle_dev` | decimal(28,16) | 本季以来固定费前年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 40 | `this_year_ann_simple_return_benchmark_middle` | decimal(28,16) | 今年以来业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 41 | `this_year_bffann_simple_return_below_benchmark_upper` | decimal(28,16) | 今年以来固定费前年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 42 | `this_year_bffann_simple_return_below_benchmark_middle` | decimal(28,16) | 今年以来固定费前年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 43 | `this_year_bffann_simple_return_benchmark_middle_dev` | decimal(28,16) | 今年以来固定费前年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 44 | `establishment_ann_simple_return_benchmark_middle` | decimal(28,16) | 成立以来业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 45 | `establishment_bffann_simple_return_below_benchmark_upper` | decimal(28,16) | 成立以来固定费前年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 46 | `establishment_bffann_simple_return_below_benchmark_middle` | decimal(28,16) | 成立以来固定费前年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 47 | `establishment_bffann_simple_return_benchmark_middle_dev` | decimal(28,16) | 成立以来固定费前年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 48 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 49 | `create_time` | datetime | 创建日期 |  |  |  |
| 50 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 170. 理财产品固定费前年化复利收益率表_年份分表（`lh_dc_wealth_bff_annualized_compound_return_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的固定费前复利年化收益率指标，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_bff_annualized_compound_return_2019`、`lh_dc_wealth_bff_annualized_compound_return_2020`、`lh_dc_wealth_bff_annualized_compound_return_2021`、`lh_dc_wealth_bff_annualized_compound_return_2022`、`lh_dc_wealth_bff_annualized_compound_return_2023`、`lh_dc_wealth_bff_annualized_compound_return_2024`、`lh_dc_wealth_bff_annualized_compound_return_2025`、`lh_dc_wealth_bff_annualized_compound_return_2026`、`lh_dc_wealth_bff_annualized_compound_return_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_bffann_compound_return` | decimal(28,16) | 近7日产品固定费前年化复利收益率(%)废弃 |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 6 | `seven_day_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 7 | `seven_day_bffann_compound_return_below_benchmark_lower` | tinyint(4) | 近7日固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_bffann_compound_return_benchmark_lower_dev` | decimal(28,16) | 近7日固定费前年化复利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 9 | `seven_day_bffann_compound_return_benchmark_upper_dev` | decimal(28,16) | 近7日固定费前年化复利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 10 | `month_bffann_compound_return` | decimal(28,16) | 近一个月产品固定费前年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 11 | `month_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 12 | `month_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 13 | `month_bffann_compound_return_below_benchmark_lower` | tinyint(4) | 近一个月固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_bffann_compound_return_benchmark_lower_dev` | decimal(28,16) | 近一个月固定费前年化复利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 15 | `month_bffann_compound_return_benchmark_upper_dev` | decimal(28,16) | 近一个月固定费前年化复利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 16 | `quarter_bffann_compound_return` | decimal(28,16) | 近三个月产品固定费前年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 17 | `quarter_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 18 | `quarter_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 19 | `quarter_bffann_compound_return_below_benchmark_lower` | tinyint(4) | 近三个月固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_bffann_compound_return_benchmark_lower_dev` | decimal(28,16) | 近三个月固定费前年化复利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 21 | `quarter_bffann_compound_return_benchmark_upper_dev` | decimal(28,16) | 近三个月固定费前年化复利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 22 | `half_bffann_compound_return` | decimal(28,16) | 近六个月产品固定费前年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 23 | `half_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 24 | `half_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 25 | `half_bffann_compound_return_below_benchmark_lower` | tinyint(4) | 近六个月固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_bffann_compound_return_benchmark_lower_deviation` | decimal(28,16) | 近六个月固定费前年化复利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 27 | `half_bffann_compound_return_benchmark_upper_deviation` | decimal(28,16) | 近六个月固定费前年化复利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 28 | `one_year_bffann_compound_return` | decimal(28,16) | 近一年产品固定费前年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 29 | `one_year_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 30 | `one_year_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 31 | `one_year_bffann_compound_return_below_benchmark_lower` | tinyint(4) | 近一年固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `one_year_bffann_compound_return_benchmark_lower_dev` | decimal(28,16) | 近一年固定费前年化复利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 33 | `one_year_bffann_compound_return_benchmark_upper_dev` | decimal(28,16) | 近一年固定费前年化复利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 34 | `two_year_bffann_compound_return` | decimal(28,16) | 近两年产品固定费前年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 35 | `two_year_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 36 | `two_year_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 37 | `two_year_bffann_compound_return_below_benchmark_lower` | tinyint(4) | 近两年固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `two_year_bffann_compound_return_benchmark_lower_dev` | decimal(28,16) | 近两年固定费前年化复利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 39 | `two_year_bffann_compound_return_benchmark_upper_dev` | decimal(28,16) | 近两年固定费前年化复利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 40 | `three_year_bffann_compound_return` | decimal(28,16) | 近三年产品固定费前年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 41 | `three_year_annualized_compound_return_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 42 | `three_year_annualized_compound_return_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 43 | `three_year_bffann_compound_return_below_benchmark_lower` | tinyint(4) | 近三年固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `three_year_bffann_compound_return_benchmark_lower_dev` | decimal(28,16) | 近三年固定费前年化复利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 45 | `three_year_bffann_compound_return_benchmark_upper_dev` | decimal(28,16) | 近三年固定费前年化复利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 46 | `this_quarter_bffann_compound_return` | decimal(28,16) | 本季以来产品固定费前年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 47 | `this_quarter_annualized_compound_return_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 48 | `this_quarter_annualized_compound_return_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 49 | `this_quarter_bffann_compound_return_below_benchmark_lower` | tinyint(4) | 本季以来固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_quarter_bffann_compound_return_benchmark_lower_dev` | decimal(28,16) | 本季以来固定费前年化复利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 51 | `this_quarter_bffann_compound_return_benchmark_upper_dev` | decimal(28,16) | 本季以来固定费前年化复利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 52 | `this_year_bffann_compound_return` | decimal(28,16) | 今年以来产品固定费前年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 53 | `this_year_annualized_compound_return_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 54 | `this_year_annualized_compound_return_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 55 | `this_year_bffann_compound_return_below_benchmark_lower` | tinyint(4) | 今年以来固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `this_year_bffann_compound_return_benchmark_lower_dev` | decimal(28,16) | 今年以来固定费前年化复利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 57 | `this_year_bffann_compound_return_benchmark_upper_dev` | decimal(28,16) | 今年以来固定费前年化复利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 58 | `establishment_bffann_compound_return` | decimal(28,16) | 成立以来产品固定费前年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 59 | `establishment_annualized_compound_return_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 60 | `establishment_annualized_compound_return_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限年化复利收益率（%） |  | 数据带%，例如，10代表10% |  |
| 61 | `establishment_bffann_compound_return_below_benchmark_lower` | tinyint(4) | 成立以来固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 62 | `establishment_bffann_compound_return_benchmark_lower_dev` | decimal(28,16) | 成立以来固定费前年化复利收益率与业绩比较基准下限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 63 | `establishment_bffann_compound_return_benchmark_upper_dev` | decimal(28,16) | 成立以来固定费前年化复利收益率与业绩比较基准上限的偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 64 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 65 | `create_time` | datetime | 创建日期 |  |  |  |
| 66 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 67 | `seven_day_before_fixed_fee_annualized_compound_return` | decimal(28,16) |  |  |  | 实库新增 |

#### 171. 理财产品固定费前年化复利收益率表2_年份分表（`lh_dc_wealth_bff_annualized_compound_return2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的固定费前复利年化收益率指标，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_bff_annualized_compound_return2_2019`、`lh_dc_wealth_bff_annualized_compound_return2_2020`、`lh_dc_wealth_bff_annualized_compound_return2_2021`、`lh_dc_wealth_bff_annualized_compound_return2_2022`、`lh_dc_wealth_bff_annualized_compound_return2_2023`、`lh_dc_wealth_bff_annualized_compound_return2_2024`、`lh_dc_wealth_bff_annualized_compound_return2_2025`、`lh_dc_wealth_bff_annualized_compound_return2_2026`、`lh_dc_wealth_bff_annualized_compound_return2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_ann_compound_return_benchmark_middle` | decimal(28,16) | 近7日业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_bffann_compound_return_below_benchmark_upper` | decimal(28,16) | 近7日固定费前年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 6 | `seven_day_bffann_compound_return_below_benchmark_middle` | decimal(28,16) | 近7日固定费前年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 7 | `seven_day_bffann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近7日固定费前年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 8 | `month_ann_compound_return_benchmark_middle` | decimal(28,16) | 近一个月业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 9 | `month_bffann_compound_return_below_benchmark_upper` | decimal(28,16) | 近一个月固定费前年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 10 | `month_bffann_compound_return_below_benchmark_middle` | decimal(28,16) | 近一个月固定费前年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 11 | `month_bffann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近一个月固定费前年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 12 | `quarter_ann_compound_return_benchmark_middle` | decimal(28,16) | 近三个月业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 13 | `quarter_bffann_compound_return_below_benchmark_upper` | decimal(28,16) | 近三个月固定费前年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 14 | `quarter_bffann_compound_return_below_benchmark_middle` | decimal(28,16) | 近三个月固定费前年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 15 | `quarter_bffann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近三个月固定费前年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `half_ann_compound_return_benchmark_middle` | decimal(28,16) | 近六个月业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 17 | `half_bffann_compound_return_below_benchmark_upper` | decimal(28,16) | 近六个月固定费前年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 18 | `half_bffann_compound_return_below_benchmark_middle` | decimal(28,16) | 近六个月固定费前年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 19 | `half_bffann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近六个月固定费前年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 20 | `one_year_ann_compound_return_benchmark_middle` | decimal(28,16) | 近一年业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 21 | `one_year_bffann_compound_return_below_benchmark_upper` | decimal(28,16) | 近一年固定费前年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 22 | `one_year_bffann_compound_return_below_benchmark_middle` | decimal(28,16) | 近一年固定费前年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 23 | `one_year_bffann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近一年固定费前年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 24 | `two_year_ann_compound_return_benchmark_middle` | decimal(28,16) | 近两年业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 25 | `two_year_bffann_compound_return_below_benchmark_upper` | decimal(28,16) | 近两年固定费前年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 26 | `two_year_bffann_compound_return_below_benchmark_middle` | decimal(28,16) | 近两年固定费前年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 27 | `two_year_bffann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近两年固定费前年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 28 | `three_year_ann_compound_return_benchmark_middle` | decimal(28,16) | 近三年业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 29 | `three_year_bffann_compound_return_below_benchmark_upper` | decimal(28,16) | 近三年固定费前年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 30 | `three_year_bffann_compound_return_below_benchmark_middle` | decimal(28,16) | 近三年固定费前年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 31 | `three_year_bffann_compound_return_benchmark_middle_dev` | decimal(28,16) | 近三年固定费前年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 32 | `this_month_ann_compound_return_benchmark_middle` | decimal(28,16) | 本月以来业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 33 | `this_month_bffann_compound_return_below_benchmark_upper` | decimal(28,16) | 本月以来固定费前年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 34 | `this_month_bffann_compound_return_below_benchmark_middle` | decimal(28,16) | 本月以来固定费前年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 35 | `this_month_bffann_compound_return_benchmark_middle_dev` | decimal(28,16) | 本月以来固定费前年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 36 | `this_quarter_ann_compound_return_benchmark_middle` | decimal(28,16) | 本季以来业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 37 | `this_quarter_bffann_compound_return_below_benchmark_upper` | decimal(28,16) | 本季以来固定费前年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 38 | `this_quarter_bffann_compound_return_below_benchmark_middle` | decimal(28,16) | 本季以来固定费前年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 39 | `this_quarter_bffann_compound_return_benchmark_middle_dev` | decimal(28,16) | 本季以来固定费前年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 40 | `this_year_ann_compound_return_benchmark_middle` | decimal(28,16) | 今年以来业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 41 | `this_year_bffann_compound_return_below_benchmark_upper` | decimal(28,16) | 今年以来固定费前年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 42 | `this_year_bffann_compound_return_below_benchmark_middle` | decimal(28,16) | 今年以来固定费前年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 43 | `this_year_bffann_compound_return_benchmark_middle_dev` | decimal(28,16) | 今年以来固定费前年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 44 | `establishment_ann_compound_return_benchmark_middle` | decimal(28,16) | 成立以来业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 45 | `establishment_bffann_compound_return_below_benchmark_upper` | decimal(28,16) | 成立以来固定费前年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 46 | `establishment_bffann_compound_return_below_benchmark_middle` | decimal(28,16) | 成立以来固定费前年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 47 | `establishment_bffann_compound_return_benchmark_middle_dev` | decimal(28,16) | 成立以来固定费前年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 48 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 49 | `create_time` | datetime | 创建日期 |  |  |  |
| 50 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 172. 理财产品每日年化收益率表_年份分表（`lh_dc_wealth_annualized_daily_return_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的每日年化收益率指标。
- **年份分表**：实库按年拆分为 `lh_dc_wealth_annualized_daily_return_2019`、`lh_dc_wealth_annualized_daily_return_2020`、`lh_dc_wealth_annualized_daily_return_2021`、`lh_dc_wealth_annualized_daily_return_2022`、`lh_dc_wealth_annualized_daily_return_2023`、`lh_dc_wealth_annualized_daily_return_2024`、`lh_dc_wealth_annualized_daily_return_2025`、`lh_dc_wealth_annualized_daily_return_2026`、`lh_dc_wealth_annualized_daily_return_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `ann_simple_daily_return` | decimal(28,16) | 理财产品的每日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 5 | `ann_simple_daily_return_benchmark_lower` | decimal(28,16) | 业绩比较基准下限的每日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 6 | `ann_simple_daily_return_benchmark_upper` | decimal(28,16) | 业绩比较基准上限的每日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 7 | `ann_simple_daily_return_benchmark_middle` | decimal(28,16) | 业绩比较基准中枢的每日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 8 | `ann_simple_daily_return_below_benchmark_lower` | decimal(28,17) | 每日年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 9 | `ann_simple_daily_return_below_benchmark_upper` | decimal(28,17) | 每日年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 10 | `ann_simple_daily_return_below_benchmark_middle` | decimal(28,17) | 每日年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 11 | `ann_simple_daily_return_benchmark_lower_dev` | decimal(28,18) | 每日年化单利收益率与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 12 | `ann_simple_daily_return_benchmark_upper_dev` | decimal(28,19) | 每日年化单利收益率与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 13 | `ann_simple_daily_return_benchmark_middle_dev` | decimal(28,19) | 每日年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 14 | `ann_compound_daily_return` | decimal(28,16) | 理财产品的每日年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 15 | `ann_compound_daily_return_benchmark_lower` | decimal(28,16) | 业绩比较基准下限的每日年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `ann_compound_daily_return_benchmark_upper` | decimal(28,16) | 业绩比较基准上限的每日年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 17 | `ann_compound_daily_return_benchmark_middle` | decimal(28,16) | 业绩比较基准中枢的每日年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 18 | `ann_compound_daily_return_below_benchmark_lower` | decimal(28,17) | 每日年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 19 | `ann_compound_daily_return_below_benchmark_upper` | decimal(28,17) | 每日年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 20 | `ann_compound_daily_return_below_benchmark_middle` | decimal(28,17) | 每日年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 21 | `ann_compound_daily_return_benchmark_lower_dev` | decimal(28,18) | 每日年化复利收益率与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 22 | `ann_compound_daily_return_benchmark_upper_dev` | decimal(28,19) | 每日年化复利收益率与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 23 | `ann_compound_daily_return_benchmark_middle_dev` | decimal(28,19) | 每日年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 24 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 25 | `create_time` | datetime | 创建日期 |  |  |  |
| 26 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 173. 理财产品固定费前每日年化收益率表_年份分表（`lh_dc_wealth_bff_annualized_daily_return_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的固定费前每日年化收益率指标。
- **年份分表**：实库按年拆分为 `lh_dc_wealth_bff_annualized_daily_return_2019`、`lh_dc_wealth_bff_annualized_daily_return_2020`、`lh_dc_wealth_bff_annualized_daily_return_2021`、`lh_dc_wealth_bff_annualized_daily_return_2022`、`lh_dc_wealth_bff_annualized_daily_return_2023`、`lh_dc_wealth_bff_annualized_daily_return_2024`、`lh_dc_wealth_bff_annualized_daily_return_2025`、`lh_dc_wealth_bff_annualized_daily_return_2026`、`lh_dc_wealth_bff_annualized_daily_return_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `bffann_simple_daily_return` | decimal(28,16) | 理财产品的每日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 5 | `ann_simple_daily_return_benchmark_lower` | decimal(28,16) | 业绩比较基准下限的每日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 6 | `ann_simple_daily_return_benchmark_upper` | decimal(28,16) | 业绩比较基准上限的每日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 7 | `ann_simple_daily_return_benchmark_middle` | decimal(28,16) | 业绩比较基准中枢的每日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 8 | `ann_simple_daily_return_below_benchmark_lower` | decimal(28,17) | 每日年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 9 | `ann_simple_daily_return_below_benchmark_upper` | decimal(28,17) | 每日年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 10 | `ann_simple_daily_return_below_benchmark_middle` | decimal(28,17) | 每日年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 11 | `ann_simple_daily_return_benchmark_lower_dev` | decimal(28,18) | 每日年化单利收益率与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 12 | `ann_simple_daily_return_benchmark_upper_dev` | decimal(28,19) | 每日年化单利收益率与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 13 | `ann_simple_daily_return_benchmark_middle_dev` | decimal(28,19) | 每日年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 14 | `bffann_compound_daily_return` | decimal(28,16) | 理财产品的每日年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 15 | `ann_compound_daily_return_benchmark_lower` | decimal(28,16) | 业绩比较基准下限的每日年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `ann_compound_daily_return_benchmark_upper` | decimal(28,16) | 业绩比较基准上限的每日年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 17 | `ann_compound_daily_return_benchmark_middle` | decimal(28,16) | 业绩比较基准中枢的每日年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 18 | `ann_compound_daily_return_below_benchmark_lower` | decimal(28,17) | 每日年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 19 | `ann_compound_daily_return_below_benchmark_upper` | decimal(28,17) | 每日年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 20 | `ann_compound_daily_return_below_benchmark_middle` | decimal(28,17) | 每日年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 21 | `ann_compound_daily_return_benchmark_lower_dev` | decimal(28,18) | 每日年化复利收益率与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 22 | `ann_compound_daily_return_benchmark_upper_dev` | decimal(28,19) | 每日年化复利收益率与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 23 | `ann_compound_daily_return_benchmark_middle_dev` | decimal(28,19) | 每日年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 24 | `valid` | tinyint(4) | 是否有效(0无效，1有效) |  |  |  |
| 25 | `create_time` | datetime | 创建日期 |  |  |  |
| 26 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 174. 理财产品每日增长率表_年份分表（`lh_dc_wealth_daily_growth_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的每日增长率指标。
- **年份分表**：实库按年拆分为 `lh_dc_wealth_daily_growth_2019`、`lh_dc_wealth_daily_growth_2020`、`lh_dc_wealth_daily_growth_2021`、`lh_dc_wealth_daily_growth_2022`、`lh_dc_wealth_daily_growth_2023`、`lh_dc_wealth_daily_growth_2024`、`lh_dc_wealth_daily_growth_2025`、`lh_dc_wealth_daily_growth_2026`、`lh_dc_wealth_daily_growth_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `daily_growth` | decimal(28,16) | 理财产品的每日增长率 |  | 数据带%，例如，10代表10% |  |
| 4 | `daily_growth_benchmark_lower` | decimal(28,16) | 业绩比较基准下限每日增长率 |  | 数据带%，例如，10代表10% |  |
| 5 | `valid` | tinyint(4) | 是否有效（0：无效，1：有效） |  |  |  |
| 6 | `create_time` | datetime | 创建日期 |  |  |  |
| 7 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 8 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 9 | `daily_growth_benchmark_upper` | decimal(28,16) | 业绩比较基准上限每日增长率 |  | 数据带%，例如，10代表10% |  |

#### 175. 理财产品最大回撤表_年份分表（`lh_dc_wealth_max_drawdown_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的最大回撤和对应业绩比较基准的最大回撤、是否超基准和偏离度，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_max_drawdown_2019`、`lh_dc_wealth_max_drawdown_2020`、`lh_dc_wealth_max_drawdown_2021`、`lh_dc_wealth_max_drawdown_2022`、`lh_dc_wealth_max_drawdown_2023`、`lh_dc_wealth_max_drawdown_2024`、`lh_dc_wealth_max_drawdown_2025`、`lh_dc_wealth_max_drawdown_2026`、`lh_dc_wealth_max_drawdown_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_max_drawdown` | decimal(28,16) | 近7日产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `seven_day_max_drawdown_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `seven_day_max_drawdown_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `seven_day_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近7日最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近7日最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `seven_day_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近7日最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `month_max_drawdown` | decimal(28,16) | 近一个月产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `month_max_drawdown_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `month_max_drawdown_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `month_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近一个月最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近一个月最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 15 | `month_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近一个月最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `quarter_max_drawdown` | decimal(28,16) | 近三个月产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `quarter_max_drawdown_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 18 | `quarter_max_drawdown_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 19 | `quarter_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近三个月最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近三个月最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 21 | `quarter_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近三个月最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 22 | `half_max_drawdown` | decimal(28,16) | 近六个月产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 23 | `half_max_drawdown_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 24 | `half_max_drawdown_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 25 | `half_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近六个月最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近六个月最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 27 | `half_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近六个月最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 28 | `one_year_max_drawdown` | decimal(28,16) | 近一年产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 29 | `one_year_max_drawdown_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 30 | `one_year_max_drawdown_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 31 | `one_year_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近一年最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `one_year_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近一年最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 33 | `one_year_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近一年最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 34 | `two_year_max_drawdown` | decimal(28,16) | 近两年产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 35 | `two_year_max_drawdown_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 36 | `two_year_max_drawdown_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 37 | `two_year_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近两年最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `two_year_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近两年最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 39 | `two_year_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近两年最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 40 | `three_year_max_drawdown` | decimal(28,16) | 近三年产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 41 | `three_year_max_drawdown_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 42 | `three_year_max_drawdown_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 43 | `three_year_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近三年最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `three_year_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近三年最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 45 | `three_year_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近三年最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 46 | `this_quarter_max_drawdown` | decimal(28,16) | 本季以来产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 47 | `this_quarter_max_drawdown_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 48 | `this_quarter_max_drawdown_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 49 | `this_quarter_max_drawdown_below_benchmark_lower` | decimal(28,16) | 本季以来最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_quarter_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 本季以来最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 51 | `this_quarter_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 本季以来最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 52 | `this_year_max_drawdown` | decimal(28,16) | 今年以来产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 53 | `this_year_max_drawdown_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 54 | `this_year_max_drawdown_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 55 | `this_year_max_drawdown_below_benchmark_lower` | decimal(28,16) | 今年以来最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `this_year_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 今年以来最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 57 | `this_year_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 今年以来最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 58 | `establishment_max_drawdown` | decimal(28,16) | 成立以来产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 59 | `establishment_max_drawdown_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 60 | `establishment_max_drawdown_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 61 | `establishment_max_drawdown_below_benchmark_lower` | decimal(28,16) | 成立以来最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 62 | `establishment_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 成立以来最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 63 | `establishment_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 成立以来最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 64 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 65 | `create_time` | datetime | 创建日期 |  |  |  |
| 66 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 176. 理财产品最大回撤表2_年份分表（`lh_dc_wealth_max_drawdown2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的最大回撤和对应业绩比较基准的最大回撤、是否超基准和偏离度，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_max_drawdown2_2019`、`lh_dc_wealth_max_drawdown2_2020`、`lh_dc_wealth_max_drawdown2_2021`、`lh_dc_wealth_max_drawdown2_2022`、`lh_dc_wealth_max_drawdown2_2023`、`lh_dc_wealth_max_drawdown2_2024`、`lh_dc_wealth_max_drawdown2_2025`、`lh_dc_wealth_max_drawdown2_2026`、`lh_dc_wealth_max_drawdown2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_max_drawdown_benchmark_middle` | decimal(28,16) | 近7日业绩比较基准中枢最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `seven_day_max_drawdown_below_benchmark_upper` | decimal(28,16) | 近7日最大回撤是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 6 | `seven_day_max_drawdown_below_benchmark_middle` | decimal(28,16) | 近7日最大回撤是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 7 | `seven_day_max_drawdown_benchmark_middle_dev` | decimal(28,16) | 近7日最大回撤与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 8 | `month_max_drawdown_benchmark_middle` | decimal(28,16) | 近一个月业绩比较基准中枢最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `month_max_drawdown_below_benchmark_upper` | decimal(28,16) | 近一个月最大回撤是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 10 | `month_max_drawdown_below_benchmark_middle` | decimal(28,16) | 近一个月最大回撤是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 11 | `month_max_drawdown_benchmark_middle_dev` | decimal(28,16) | 近一个月最大回撤与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `quarter_max_drawdown_benchmark_middle` | decimal(28,16) | 近三个月业绩比较基准中枢最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `quarter_max_drawdown_below_benchmark_upper` | decimal(28,16) | 近三个月最大回撤是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 14 | `quarter_max_drawdown_below_benchmark_middle` | decimal(28,16) | 近三个月最大回撤是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 15 | `quarter_max_drawdown_benchmark_middle_dev` | decimal(28,16) | 近三个月最大回撤与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `half_max_drawdown_benchmark_middle` | decimal(28,16) | 近六个月业绩比较基准中枢最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `half_max_drawdown_below_benchmark_upper` | decimal(28,16) | 近六个月最大回撤是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 18 | `half_max_drawdown_below_benchmark_middle` | decimal(28,16) | 近六个月最大回撤是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 19 | `half_max_drawdown_benchmark_middle_dev` | decimal(28,16) | 近六个月最大回撤与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 20 | `one_year_max_drawdown_benchmark_middle` | decimal(28,16) | 近一年业绩比较基准中枢最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 21 | `one_year_max_drawdown_below_benchmark_upper` | decimal(28,16) | 近一年最大回撤是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 22 | `one_year_max_drawdown_below_benchmark_middle` | decimal(28,16) | 近一年最大回撤是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 23 | `one_year_max_drawdown_benchmark_middle_dev` | decimal(28,16) | 近一年最大回撤与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 24 | `two_year_max_drawdown_benchmark_middle` | decimal(28,16) | 近两年业绩比较基准中枢最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 25 | `two_year_max_drawdown_below_benchmark_upper` | decimal(28,16) | 近两年最大回撤是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 26 | `two_year_max_drawdown_below_benchmark_middle` | decimal(28,16) | 近两年最大回撤是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 27 | `two_year_max_drawdown_benchmark_middle_dev` | decimal(28,16) | 近两年最大回撤与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 28 | `three_year_max_drawdown_benchmark_middle` | decimal(28,16) | 近三年业绩比较基准中枢最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 29 | `three_year_max_drawdown_below_benchmark_upper` | decimal(28,16) | 近三年最大回撤是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 30 | `three_year_max_drawdown_below_benchmark_middle` | decimal(28,16) | 近三年最大回撤是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 31 | `three_year_max_drawdown_benchmark_middle_dev` | decimal(28,16) | 近三年最大回撤与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 32 | `this_month_max_drawdown_benchmark_middle` | decimal(28,16) | 本月以来业绩比较基准中枢最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 33 | `this_month_max_drawdown_below_benchmark_upper` | decimal(28,16) | 本月以来最大回撤是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 34 | `this_month_max_drawdown_below_benchmark_middle` | decimal(28,16) | 本月以来最大回撤是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 35 | `this_month_max_drawdown_benchmark_middle_dev` | decimal(28,16) | 本月以来最大回撤与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 36 | `this_quarter_max_drawdown_benchmark_middle` | decimal(28,16) | 本季以来业绩比较基准中枢最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 37 | `this_quarter_max_drawdown_below_benchmark_upper` | decimal(28,16) | 本季以来最大回撤是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 38 | `this_quarter_max_drawdown_below_benchmark_middle` | decimal(28,16) | 本季以来最大回撤是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 39 | `this_quarter_max_drawdown_benchmark_middle_dev` | decimal(28,16) | 本季以来最大回撤与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 40 | `this_year_max_drawdown_benchmark_middle` | decimal(28,16) | 今年以来业绩比较基准中枢最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 41 | `this_year_max_drawdown_below_benchmark_upper` | decimal(28,16) | 今年以来最大回撤是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 42 | `this_year_max_drawdown_below_benchmark_middle` | decimal(28,16) | 今年以来最大回撤是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 43 | `this_year_max_drawdown_benchmark_middle_dev` | decimal(28,16) | 今年以来最大回撤与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 44 | `establishment_max_drawdown_benchmark_middle` | decimal(28,16) | 成立以来业绩比较基准中枢最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 45 | `establishment_max_drawdown_below_benchmark_upper` | decimal(28,16) | 成立以来最大回撤是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 46 | `establishment_max_drawdown_below_benchmark_middle` | decimal(28,16) | 成立以来最大回撤是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 47 | `establishment_max_drawdown_benchmark_middle_dev` | decimal(28,16) | 成立以来最大回撤与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 48 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 49 | `create_time` | datetime | 创建日期 |  |  |  |
| 50 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 177. 理财产品最大回撤表_最新计算日期（`lh_dc_wealth_max_drawdown_latest`）

- **业务主键**：`sub_id`
- **表说明**：该表用来存储理财产品子产品最新计算日期的最大回撤和对应业绩比较基准的最大回撤、是否超基准和偏离度，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本季度以来、今年以来、成立以来

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | UNI | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL | 每个sub_id最新的一个计算日期 |  |
| 4 | `seven_day_max_drawdown` | decimal(28,16) | 近7日产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `seven_day_max_drawdown_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `seven_day_max_drawdown_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `seven_day_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近7日最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近7日最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `seven_day_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近7日最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `month_max_drawdown` | decimal(28,16) | 近一个月产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `month_max_drawdown_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `month_max_drawdown_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `month_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近一个月最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近一个月最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 15 | `month_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近一个月最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `quarter_max_drawdown` | decimal(28,16) | 近三个月产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `quarter_max_drawdown_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 18 | `quarter_max_drawdown_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 19 | `quarter_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近三个月最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近三个月最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 21 | `quarter_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近三个月最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 22 | `half_max_drawdown` | decimal(28,16) | 近六个月产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 23 | `half_max_drawdown_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 24 | `half_max_drawdown_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 25 | `half_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近六个月最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近六个月最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 27 | `half_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近六个月最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 28 | `one_year_max_drawdown` | decimal(28,16) | 近一年产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 29 | `one_year_max_drawdown_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 30 | `one_year_max_drawdown_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 31 | `one_year_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近一年最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `one_year_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近一年最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 33 | `one_year_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近一年最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 34 | `two_year_max_drawdown` | decimal(28,16) | 近两年产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 35 | `two_year_max_drawdown_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 36 | `two_year_max_drawdown_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 37 | `two_year_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近两年最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `two_year_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近两年最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 39 | `two_year_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近两年最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 40 | `three_year_max_drawdown` | decimal(28,16) | 近三年产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 41 | `three_year_max_drawdown_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 42 | `three_year_max_drawdown_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 43 | `three_year_max_drawdown_below_benchmark_lower` | decimal(28,16) | 近三年最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `three_year_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 近三年最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 45 | `three_year_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 近三年最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 46 | `this_quarter_max_drawdown` | decimal(28,16) | 本季以来产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 47 | `this_quarter_max_drawdown_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 48 | `this_quarter_max_drawdown_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 49 | `this_quarter_max_drawdown_below_benchmark_lower` | decimal(28,16) | 本季以来最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_quarter_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 本季以来最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 51 | `this_quarter_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 本季以来最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 52 | `this_year_max_drawdown` | decimal(28,16) | 今年以来产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 53 | `this_year_max_drawdown_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 54 | `this_year_max_drawdown_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 55 | `this_year_max_drawdown_below_benchmark_lower` | decimal(28,16) | 今年以来最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `this_year_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 今年以来最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 57 | `this_year_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 今年以来最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 58 | `establishment_max_drawdown` | decimal(28,16) | 成立以来产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 59 | `establishment_max_drawdown_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 60 | `establishment_max_drawdown_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 61 | `establishment_max_drawdown_below_benchmark_lower` | decimal(28,16) | 成立以来最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 62 | `establishment_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 成立以来最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 63 | `establishment_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 成立以来最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 64 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 65 | `create_time` | datetime | 创建日期 |  |  |  |
| 66 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 178. 理财产品最大回撤时间表_年份分表（`lh_dc_wealth_max_drawdown_time_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品历史发生的最大回撤、回撤开始日期、回撤结束日期和回撤修复日期。
- **年份分表**：实库按年拆分为 `lh_dc_wealth_max_drawdown_time_2019`、`lh_dc_wealth_max_drawdown_time_2020`、`lh_dc_wealth_max_drawdown_time_2021`、`lh_dc_wealth_max_drawdown_time_2022`、`lh_dc_wealth_max_drawdown_time_2023`、`lh_dc_wealth_max_drawdown_time_2024`、`lh_dc_wealth_max_drawdown_time_2025`、`lh_dc_wealth_max_drawdown_time_2026`、`lh_dc_wealth_max_drawdown_time_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | varchar(40) | 计算日期 |  |  |  |
| 4 | `seven_day_max_drawdown` | decimal(28,16) | 近7日最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `seven_day_max_drawdown_start_date` | date | 近7日最大回撤开始日期 |  |  |  |
| 6 | `seven_day_max_drawdown_end_date` | date | 近7日最大回撤结束日期 |  |  |  |
| 7 | `seven_day_max_drawdown_fix_date` | date | 近7日最大回撤修复日期 |  |  |  |
| 8 | `month_max_drawdown` | decimal(28,16) | 近一个月最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `month_max_drawdown_start_date` | date | 近一个月最大回撤开始日期 |  |  |  |
| 10 | `month_max_drawdown_end_date` | date | 近一个月最大回撤结束日期 |  |  |  |
| 11 | `month_max_drawdown_fix_date` | date | 近一个月最大回撤修复日期 |  |  |  |
| 12 | `quarter_max_drawdown` | decimal(28,16) | 近三个月最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `quarter_max_drawdown_start_date` | date | 近三个月最大回撤开始日期 |  |  |  |
| 14 | `quarter_max_drawdown_end_date` | date | 近三个月最大回撤结束日期 |  |  |  |
| 15 | `quarter_max_drawdown_fix_date` | date | 近三个月最大回撤修复日期 |  |  |  |
| 16 | `half_max_drawdown` | decimal(28,16) | 近六个月最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `half_max_drawdown_start_date` | date | 近六个月最大回撤开始日期 |  |  |  |
| 18 | `half_max_drawdown_end_date` | date | 近六个月最大回撤结束日期 |  |  |  |
| 19 | `half_max_drawdown_fix_date` | date | 近六个月最大回撤修复日期 |  |  |  |
| 20 | `one_year_max_drawdown` | decimal(28,16) | 近一年最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 21 | `one_year_max_drawdown_start_date` | date | 近一年最大回撤开始日期 |  |  |  |
| 22 | `one_year_max_drawdown_end_date` | date | 近一年最大回撤结束日期 |  |  |  |
| 23 | `one_year_max_drawdown_fix_date` | date | 近一年最大回撤修复日期 |  |  |  |
| 24 | `two_year_max_drawdown` | decimal(28,16) | 近两年最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 25 | `two_year_max_drawdown_start_date` | date | 近两年最大回撤开始日期 |  |  |  |
| 26 | `two_year_max_drawdown_end_date` | date | 近两年最大回撤结束日期 |  |  |  |
| 27 | `two_year_max_drawdown_fix_date` | date | 近两年最大回撤修复日期 |  |  |  |
| 28 | `three_year_max_drawdown` | decimal(28,16) | 近三年最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 29 | `three_year_max_drawdown_start_date` | date | 近三年最大回撤开始日期 |  |  |  |
| 30 | `three_year_max_drawdown_end_date` | date | 近三年最大回撤结束日期 |  |  |  |
| 31 | `three_year_max_drawdown_fix_date` | date | 近三年最大回撤修复日期 |  |  |  |
| 32 | `this_month_max_drawdown` | decimal(28,16) | 本月以来最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 33 | `this_month_max_drawdown_start_date` | date | 本月以来最大回撤开始日期 |  |  |  |
| 34 | `this_month_max_drawdown_end_date` | date | 本月以来最大回撤结束日期 |  |  |  |
| 35 | `this_month_max_drawdown_fix_date` | date | 本月以来最大回撤修复日期 |  |  |  |
| 36 | `this_quarter_max_drawdown` | decimal(28,16) | 本季以来最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 37 | `this_quarter_max_drawdown_start_date` | date | 本季以来最大回撤开始日期 |  |  |  |
| 38 | `this_quarter_max_drawdown_end_date` | date | 本季以来最大回撤结束日期 |  |  |  |
| 39 | `this_quarter_max_drawdown_fix_date` | date | 本季以来最大回撤修复日期 |  |  |  |
| 40 | `this_year_max_drawdown` | decimal(28,16) | 今年以来最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 41 | `this_year_max_drawdown_start_date` | date | 今年以来最大回撤开始日期 |  |  |  |
| 42 | `this_year_max_drawdown_end_date` | date | 今年以来最大回撤结束日期 |  |  |  |
| 43 | `this_year_max_drawdown_fix_date` | date | 今年以来最大回撤修复日期 |  |  |  |
| 44 | `establishment_max_drawdown` | decimal(28,16) | 成立以来最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 45 | `establishment_max_drawdown_start_date` | date | 成立以来最大回撤开始日期 |  |  |  |
| 46 | `establishment_max_drawdown_end_date` | date | 成立以来最大回撤结束日期 |  |  |  |
| 47 | `establishment_max_drawdown_fix_date` | date | 成立以来最大回撤修复日期 |  |  |  |
| 48 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 49 | `update_time` | datetime | 更新日期 |  |  |  |
| 50 | `create_time` | datetime | 创建日期 |  |  |  |

#### 179. 理财产品波动率表_年份分表（`lh_dc_wealth_volatility_seven_day_basis_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的波动率（基于七日年化收益率计算）指标，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_volatility_seven_day_basis_2019`、`lh_dc_wealth_volatility_seven_day_basis_2020`、`lh_dc_wealth_volatility_seven_day_basis_2021`、`lh_dc_wealth_volatility_seven_day_basis_2022`、`lh_dc_wealth_volatility_seven_day_basis_2023`、`lh_dc_wealth_volatility_seven_day_basis_2024`、`lh_dc_wealth_volatility_seven_day_basis_2025`、`lh_dc_wealth_volatility_seven_day_basis_2026`、`lh_dc_wealth_volatility_seven_day_basis_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `month_volatility` | decimal(28,16) | 近一个月产品波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `month_volatility_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `month_volatility_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `month_volatility_below_benchmark_lower` | decimal(28,16) | 近一个月波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `month_volatility_benchmark_lower_deviation` | decimal(28,16) | 近一个月波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `month_volatility_benchmark_upper_deviation` | decimal(28,16) | 近一个月波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `quarter_volatility` | decimal(28,16) | 近三个月产品波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `quarter_volatility_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `quarter_volatility_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `quarter_volatility_below_benchmark_lower` | decimal(28,16) | 近三个月波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `quarter_volatility_benchmark_lower_deviation` | decimal(28,16) | 近三个月波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 15 | `quarter_volatility_benchmark_upper_deviation` | decimal(28,16) | 近三个月波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `half_volatility` | decimal(28,16) | 近六个月产品波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `half_volatility_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 18 | `half_volatility_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 19 | `half_volatility_below_benchmark_lower` | decimal(28,16) | 近六个月波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `half_volatility_benchmark_lower_deviation` | decimal(28,16) | 近六个月波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 21 | `half_volatility_benchmark_upper_deviation` | decimal(28,16) | 近六个月波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 22 | `one_year_volatility` | decimal(28,16) | 近一年产品波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 23 | `one_year_volatility_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 24 | `one_year_volatility_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 25 | `one_year_volatility_below_benchmark_lower` | decimal(28,16) | 近一年波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `one_year_volatility_benchmark_lower_deviation` | decimal(28,16) | 近一年波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 27 | `one_year_volatility_benchmark_upper_deviation` | decimal(28,16) | 近一年波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 28 | `two_year_volatility` | decimal(28,16) | 近两年产品波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 29 | `two_year_volatility_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 30 | `two_year_volatility_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 31 | `two_year_volatility_below_benchmark_lower` | decimal(28,16) | 近两年波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `two_year_volatility_benchmark_lower_deviation` | decimal(28,16) | 近两年波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 33 | `two_year_volatility_benchmark_upper_deviation` | decimal(28,16) | 近两年波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 34 | `three_year_volatility` | decimal(28,16) | 近三年产品波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 35 | `three_year_volatility_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 36 | `three_year_volatility_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 37 | `three_year_volatility_below_benchmark_lower` | decimal(28,16) | 近三年波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `three_year_volatility_benchmark_lower_deviation` | decimal(28,16) | 近三年波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 39 | `three_year_volatility_benchmark_upper_deviation` | decimal(28,16) | 近三年波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 40 | `this_quarter_volatility` | decimal(28,16) | 本季以来产品波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 41 | `this_quarter_volatility_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 42 | `this_quarter_volatility_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 43 | `this_quarter_volatility_below_benchmark_lower` | decimal(28,16) | 本季以来波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `this_quarter_volatility_benchmark_lower_deviation` | decimal(28,16) | 本季以来波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 45 | `this_quarter_volatility_benchmark_upper_deviation` | decimal(28,16) | 本季以来波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 46 | `this_year_volatility` | decimal(28,16) | 今年以来产品波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 47 | `this_year_volatility_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 48 | `this_year_volatility_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 49 | `this_year_volatility_below_benchmark_lower` | decimal(28,16) | 今年以来波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_year_volatility_benchmark_lower_deviation` | decimal(28,16) | 今年以来波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 51 | `this_year_volatility_benchmark_upper_deviation` | decimal(28,16) | 今年以来波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 52 | `establishment_volatility` | decimal(28,16) | 成立以来产品波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 53 | `establishment_volatility_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 54 | `establishment_volatility_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 55 | `establishment_volatility_below_benchmark_lower` | decimal(28,16) | 成立以来波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `establishment_volatility_benchmark_lower_deviation` | decimal(28,16) | 成立以来波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 57 | `establishment_volatility_benchmark_upper_deviation` | decimal(28,16) | 成立以来波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 58 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 59 | `create_time` | datetime | 创建日期 |  |  |  |
| 60 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 180. 理财产品波动率表2_年份分表（`lh_dc_wealth_volatility_seven_day_basis2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的波动率（基于七日年化收益率计算）指标，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_volatility_seven_day_basis2_2019`、`lh_dc_wealth_volatility_seven_day_basis2_2020`、`lh_dc_wealth_volatility_seven_day_basis2_2021`、`lh_dc_wealth_volatility_seven_day_basis2_2022`、`lh_dc_wealth_volatility_seven_day_basis2_2023`、`lh_dc_wealth_volatility_seven_day_basis2_2024`、`lh_dc_wealth_volatility_seven_day_basis2_2025`、`lh_dc_wealth_volatility_seven_day_basis2_2026`、`lh_dc_wealth_volatility_seven_day_basis2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_volatility_benchmark_middle` | decimal(28,16) | 近7日业绩比较基准中枢波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `seven_day_volatility_below_benchmark_upper` | decimal(28,16) | 近7日波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 6 | `seven_day_volatility_below_benchmark_middle` | decimal(28,16) | 近7日波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 7 | `seven_day_volatility_benchmark_middle_dev` | decimal(28,16) | 近7日波动率与业绩比较基准中枢的偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 8 | `month_volatility_benchmark_middle` | decimal(28,16) | 近一个月业绩比较基准中枢波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `month_volatility_below_benchmark_upper` | decimal(28,16) | 近一个月波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 10 | `month_volatility_below_benchmark_middle` | decimal(28,16) | 近一个月波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 11 | `month_volatility_benchmark_middle_dev` | decimal(28,16) | 近一个月波动率与业绩比较基准中枢的偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `quarter_volatility_benchmark_middle` | decimal(28,16) | 近三个月业绩比较基准中枢波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `quarter_volatility_below_benchmark_upper` | decimal(28,16) | 近三个月波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 14 | `quarter_volatility_below_benchmark_middle` | decimal(28,16) | 近三个月波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 15 | `quarter_volatility_benchmark_middle_dev` | decimal(28,16) | 近三个月波动率与业绩比较基准中枢的偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `half_volatility_benchmark_middle` | decimal(28,16) | 近六个月业绩比较基准中枢波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `half_volatility_below_benchmark_upper` | decimal(28,16) | 近六个月波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 18 | `half_volatility_below_benchmark_middle` | decimal(28,16) | 近六个月波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 19 | `half_volatility_benchmark_middle_dev` | decimal(28,16) | 近六个月波动率与业绩比较基准中枢的偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 20 | `one_year_volatility_benchmark_middle` | decimal(28,16) | 近一年业绩比较基准中枢波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 21 | `one_year_volatility_below_benchmark_upper` | decimal(28,16) | 近一年波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 22 | `one_year_volatility_below_benchmark_middle` | decimal(28,16) | 近一年波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 23 | `one_year_volatility_benchmark_middle_dev` | decimal(28,16) | 近一年波动率与业绩比较基准中枢的偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 24 | `two_year_volatility_benchmark_middle` | decimal(28,16) | 近两年业绩比较基准中枢波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 25 | `two_year_volatility_below_benchmark_upper` | decimal(28,16) | 近两年波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 26 | `two_year_volatility_below_benchmark_middle` | decimal(28,16) | 近两年波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 27 | `two_year_volatility_benchmark_middle_dev` | decimal(28,16) | 近两年波动率与业绩比较基准中枢的偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 28 | `three_year_volatility_benchmark_middle` | decimal(28,16) | 近三年业绩比较基准中枢波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 29 | `three_year_volatility_below_benchmark_upper` | decimal(28,16) | 近三年波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 30 | `three_year_volatility_below_benchmark_middle` | decimal(28,16) | 近三年波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 31 | `three_year_volatility_benchmark_middle_dev` | decimal(28,16) | 近三年波动率与业绩比较基准中枢的偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 32 | `this_month_volatility_benchmark_middle` | decimal(28,16) | 本月以来业绩比较基准中枢波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 33 | `this_month_volatility_below_benchmark_upper` | decimal(28,16) | 本月以来波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 34 | `this_month_volatility_below_benchmark_middle` | decimal(28,16) | 本月以来波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 35 | `this_month_volatility_benchmark_middle_dev` | decimal(28,16) | 本月以来波动率与业绩比较基准中枢的偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 36 | `this_quarter_volatility_benchmark_middle` | decimal(28,16) | 本季以来业绩比较基准中枢波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 37 | `this_quarter_volatility_below_benchmark_upper` | decimal(28,16) | 本季以来波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 38 | `this_quarter_volatility_below_benchmark_middle` | decimal(28,16) | 本季以来波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 39 | `this_quarter_volatility_benchmark_middle_dev` | decimal(28,16) | 本季以来波动率与业绩比较基准中枢的偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 40 | `this_year_volatility_benchmark_middle` | decimal(28,16) | 今年以来业绩比较基准中枢波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 41 | `this_year_volatility_below_benchmark_upper` | decimal(28,16) | 今年以来波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 42 | `this_year_volatility_below_benchmark_middle` | decimal(28,16) | 今年以来波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 43 | `this_year_volatility_benchmark_middle_dev` | decimal(28,16) | 今年以来波动率与业绩比较基准中枢的偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 44 | `establishment_volatility_benchmark_middle` | decimal(28,16) | 成立以来业绩比较基准中枢波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 45 | `establishment_volatility_below_benchmark_upper` | decimal(28,16) | 成立以来波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 46 | `establishment_volatility_below_benchmark_middle` | decimal(28,16) | 成立以来波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 47 | `establishment_volatility_benchmark_middle_dev` | decimal(28,16) | 成立以来波动率与业绩比较基准中枢的偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 48 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 49 | `create_time` | datetime | 创建日期 |  |  |  |
| 50 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 181. 理财产品卡玛比率表1_年份分表（`lh_dc_wealth_calmar1_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的卡玛比率（基于七日年化收益率计算）指标，时间范围：一个月、一个季度、半年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_calmar1_2019`、`lh_dc_wealth_calmar1_2020`、`lh_dc_wealth_calmar1_2021`、`lh_dc_wealth_calmar1_2022`、`lh_dc_wealth_calmar1_2023`、`lh_dc_wealth_calmar1_2024`、`lh_dc_wealth_calmar1_2025`、`lh_dc_wealth_calmar1_2026`、`lh_dc_wealth_calmar1_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `month_calmar` | decimal(28,16) | 近一个月产品卡玛比率 |  |  |  |
| 5 | `month_calmar_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限卡玛比率 |  |  |  |
| 6 | `month_calmar_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限卡玛比率 |  |  |  |
| 7 | `month_calmar_below_benchmark_lower` | decimal(28,16) | 近一个月卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `month_calmar_benchmark_lower_deviation` | decimal(28,16) | 近一个月卡玛比率与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `month_calmar_benchmark_upper_deviation` | decimal(28,16) | 近一个月卡玛比率与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `quarter_calmar` | decimal(28,16) | 近三个月产品卡玛比率 |  |  |  |
| 11 | `quarter_calmar_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限卡玛比率 |  |  |  |
| 12 | `quarter_calmar_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限卡玛比率 |  |  |  |
| 13 | `quarter_calmar_below_benchmark_lower` | decimal(28,16) | 近三个月卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `quarter_calmar_benchmark_lower_deviation` | decimal(28,16) | 近三个月卡玛比率与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `quarter_calmar_benchmark_upper_deviation` | decimal(28,16) | 近三个月卡玛比率与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `half_calmar` | decimal(28,16) | 近六个月产品卡玛比率 |  |  |  |
| 17 | `half_calmar_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限卡玛比率 |  |  |  |
| 18 | `half_calmar_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限卡玛比率 |  |  |  |
| 19 | `half_calmar_below_benchmark_lower` | decimal(28,16) | 近六个月卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `half_calmar_benchmark_lower_deviation` | decimal(28,16) | 近六个月卡玛比率与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `half_calmar_benchmark_upper_deviation` | decimal(28,16) | 近六个月卡玛比率与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 182. 理财产品卡玛比率表2_年份分表（`lh_dc_wealth_calmar2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的卡玛比率（基于七日年化收益率计算）指标，时间范围：一年、两年、三年。
- **年份分表**：实库按年拆分为 `lh_dc_wealth_calmar2_2019`、`lh_dc_wealth_calmar2_2020`、`lh_dc_wealth_calmar2_2021`、`lh_dc_wealth_calmar2_2022`、`lh_dc_wealth_calmar2_2023`、`lh_dc_wealth_calmar2_2024`、`lh_dc_wealth_calmar2_2025`、`lh_dc_wealth_calmar2_2026`、`lh_dc_wealth_calmar2_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `one_year_calmar` | decimal(28,16) | 近一年产品卡玛比率 |  |  |  |
| 5 | `one_year_calmar_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限卡玛比率 |  |  |  |
| 6 | `one_year_calmar_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限卡玛比率 |  |  |  |
| 7 | `one_year_calmar_below_benchmark_lower` | decimal(28,16) | 近一年卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `one_year_calmar_benchmark_lower_deviation` | decimal(28,16) | 近一年卡玛比率与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `one_year_calmar_benchmark_upper_deviation` | decimal(28,16) | 近一年卡玛比率与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `two_year_calmar` | decimal(28,16) | 近两年产品卡玛比率 |  |  |  |
| 11 | `two_year_calmar_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限卡玛比率 |  |  |  |
| 12 | `two_year_calmar_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限卡玛比率 |  |  |  |
| 13 | `two_year_calmar_below_benchmark_lower` | decimal(28,16) | 近两年卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `two_year_calmar_benchmark_lower_deviation` | decimal(28,16) | 近两年卡玛比率与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `two_year_calmar_benchmark_upper_deviation` | decimal(28,16) | 近两年卡玛比率与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `three_year_calmar` | decimal(28,16) | 近三年产品卡玛比率 |  |  |  |
| 17 | `three_year_calmar_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限卡玛比率 |  |  |  |
| 18 | `three_year_calmar_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限卡玛比率 |  |  |  |
| 19 | `three_year_calmar_below_benchmark_lower` | decimal(28,16) | 近三年卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `three_year_calmar_benchmark_lower_deviation` | decimal(28,16) | 近三年卡玛比率与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `three_year_calmar_benchmark_upper_deviation` | decimal(28,16) | 近三年卡玛比率与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 183. 理财产品卡玛比率表3_年份分表（`lh_dc_wealth_calmar3_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的卡玛比率（基于七日年化收益率计算）指标，时间范围：本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_calmar3_2019`、`lh_dc_wealth_calmar3_2020`、`lh_dc_wealth_calmar3_2021`、`lh_dc_wealth_calmar3_2022`、`lh_dc_wealth_calmar3_2023`、`lh_dc_wealth_calmar3_2024`、`lh_dc_wealth_calmar3_2025`、`lh_dc_wealth_calmar3_2026`、`lh_dc_wealth_calmar3_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_quarter_calmar` | decimal(28,16) | 本季以来产品卡玛比率 |  |  |  |
| 5 | `this_quarter_calmar_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限卡玛比率 |  |  |  |
| 6 | `this_quarter_calmar_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限卡玛比率 |  |  |  |
| 7 | `this_quarter_calmar_below_benchmark_lower` | decimal(28,16) | 本季以来卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `this_quarter_calmar_benchmark_lower_deviation` | decimal(28,16) | 本季以来卡玛比率与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `this_quarter_calmar_benchmark_upper_deviation` | decimal(28,16) | 本季以来卡玛比率与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `this_year_calmar` | decimal(28,16) | 今年以来产品卡玛比率 |  |  |  |
| 11 | `this_year_calmar_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限卡玛比率 |  |  |  |
| 12 | `this_year_calmar_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限卡玛比率 |  |  |  |
| 13 | `this_year_calmar_below_benchmark_lower` | decimal(28,16) | 今年以来卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `this_year_calmar_benchmark_lower_deviation` | decimal(28,16) | 今年以来卡玛比率与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `this_year_calmar_benchmark_upper_deviation` | decimal(28,16) | 今年以来卡玛比率与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `establishment_calmar` | decimal(28,16) | 成立以来产品卡玛比率 |  |  |  |
| 17 | `establishment_calmar_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限卡玛比率 |  |  |  |
| 18 | `establishment_calmar_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限卡玛比率 |  |  |  |
| 19 | `establishment_calmar_below_benchmark_lower` | decimal(28,16) | 成立以来卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `establishment_calmar_benchmark_lower_deviation` | decimal(28,16) | 成立以来卡玛比率与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `establishment_calmar_benchmark_upper_deviation` | decimal(28,16) | 成立以来卡玛比率与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 184. 理财产品詹森比率计算表1_年份分表（`lh_dc_wealth_jensen_seven_day_basis1_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的詹森比率（基于七日年化收益率计算）指标，时间范围：7日、一个月、一个季度、半年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_jensen_seven_day_basis1_2019`、`lh_dc_wealth_jensen_seven_day_basis1_2020`、`lh_dc_wealth_jensen_seven_day_basis1_2021`、`lh_dc_wealth_jensen_seven_day_basis1_2022`、`lh_dc_wealth_jensen_seven_day_basis1_2023`、`lh_dc_wealth_jensen_seven_day_basis1_2024`、`lh_dc_wealth_jensen_seven_day_basis1_2025`、`lh_dc_wealth_jensen_seven_day_basis1_2026`、`lh_dc_wealth_jensen_seven_day_basis1_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_alpha` | decimal(28,16) | 近7日产品詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_alpha_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 6 | `seven_day_alpha_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 7 | `seven_day_alpha_below_benchmark_lower` | decimal(28,16) | 近7日詹森指数是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_alpha_benchmark_lower_dev` | decimal(28,16) | 近7日詹森指数与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 9 | `seven_day_alpha_benchmark_upper_dev` | decimal(28,16) | 近7日詹森指数与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 10 | `month_alpha` | decimal(28,16) | 近一个月产品詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 11 | `month_alpha_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 12 | `month_alpha_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 13 | `month_alpha_below_benchmark_lower` | decimal(28,16) | 近一个月詹森指数是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_alpha_benchmark_lower_dev` | decimal(28,16) | 近一个月詹森指数与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 15 | `month_alpha_benchmark_upper_dev` | decimal(28,16) | 近一个月詹森指数与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `quarter_alpha` | decimal(28,16) | 近三个月产品詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 17 | `quarter_alpha_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 18 | `quarter_alpha_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 19 | `quarter_alpha_below_benchmark_lower` | decimal(28,16) | 近三个月詹森指数是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_alpha_benchmark_lower_dev` | decimal(28,16) | 近三个月詹森指数与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 21 | `quarter_alpha_benchmark_upper_dev` | decimal(28,16) | 近三个月詹森指数与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 22 | `half_alpha` | decimal(28,16) | 近六个月产品詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 23 | `half_alpha_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 24 | `half_alpha_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 25 | `half_alpha_below_benchmark_lower` | decimal(28,16) | 近六个月詹森指数是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_alpha_benchmark_lower_dev` | decimal(28,16) | 近六个月詹森指数与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 27 | `half_alpha_benchmark_upper_dev` | decimal(28,16) | 近六个月詹森指数与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 28 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 29 | `create_time` | datetime | 创建日期 |  |  |  |
| 30 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 185. 理财产品詹森比率计算表2_年份分表（`lh_dc_wealth_jensen_seven_day_basis2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的詹森比率（基于七日年化收益率计算）指标，时间范围：一年、两年、三年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_jensen_seven_day_basis2_2019`、`lh_dc_wealth_jensen_seven_day_basis2_2020`、`lh_dc_wealth_jensen_seven_day_basis2_2021`、`lh_dc_wealth_jensen_seven_day_basis2_2022`、`lh_dc_wealth_jensen_seven_day_basis2_2023`、`lh_dc_wealth_jensen_seven_day_basis2_2024`、`lh_dc_wealth_jensen_seven_day_basis2_2025`、`lh_dc_wealth_jensen_seven_day_basis2_2026`、`lh_dc_wealth_jensen_seven_day_basis2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `one_year_alpha` | decimal(28,16) | 近一年产品詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 5 | `one_year_alpha_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 6 | `one_year_alpha_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 7 | `one_year_alpha_below_benchmark_lower` | decimal(28,16) | 近一年詹森指数是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `one_year_alpha_benchmark_lower_dev` | decimal(28,16) | 近一年詹森指数与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 9 | `one_year_alpha_benchmark_upper_dev` | decimal(28,16) | 近一年詹森指数与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 10 | `two_year_alpha` | decimal(28,16) | 近两年产品詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 11 | `two_year_alpha_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 12 | `two_year_alpha_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 13 | `two_year_alpha_below_benchmark_lower` | decimal(28,16) | 近两年詹森指数是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `two_year_alpha_benchmark_lower_dev` | decimal(28,16) | 近两年詹森指数与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 15 | `two_year_alpha_benchmark_upper_dev` | decimal(28,16) | 近两年詹森指数与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `three_year_alpha` | decimal(28,16) | 近三年产品詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 17 | `three_year_alpha_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 18 | `three_year_alpha_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 19 | `three_year_alpha_below_benchmark_lower` | decimal(28,16) | 近三年詹森指数是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `three_year_alpha_benchmark_lower_dev` | decimal(28,16) | 近三年詹森指数与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 21 | `three_year_alpha_benchmark_upper_dev` | decimal(28,16) | 近三年詹森指数与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 22 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 186. 理财产品詹森比率计算表3_年份分表（`lh_dc_wealth_jensen_seven_day_basis3_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的詹森比率（基于七日年化收益率计算）指标，时间范围：本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_jensen_seven_day_basis3_2019`、`lh_dc_wealth_jensen_seven_day_basis3_2020`、`lh_dc_wealth_jensen_seven_day_basis3_2021`、`lh_dc_wealth_jensen_seven_day_basis3_2022`、`lh_dc_wealth_jensen_seven_day_basis3_2023`、`lh_dc_wealth_jensen_seven_day_basis3_2024`、`lh_dc_wealth_jensen_seven_day_basis3_2025`、`lh_dc_wealth_jensen_seven_day_basis3_2026`、`lh_dc_wealth_jensen_seven_day_basis3_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_month_alpha` | decimal(28,16) | 本月以来产品詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 5 | `this_month_alpha_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 6 | `this_month_alpha_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 7 | `this_month_alpha_below_benchmark_lower` | decimal(28,16) | 本月以来詹森指数是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `this_month_alpha_benchmark_lower_dev` | decimal(28,16) | 本月以来詹森指数与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 9 | `this_month_alpha_benchmark_upper_dev` | decimal(28,16) | 本月以来詹森指数与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 10 | `this_quarter_alpha` | decimal(28,16) | 本季以来产品詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 11 | `this_quarter_alpha_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 12 | `this_quarter_alpha_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 13 | `this_quarter_alpha_below_benchmark_lower` | decimal(28,16) | 本季以来詹森指数是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `this_quarter_alpha_benchmark_lower_dev` | decimal(28,16) | 本季以来詹森指数与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 15 | `this_quarter_alpha_benchmark_upper_dev` | decimal(28,16) | 本季以来詹森指数与业绩比较基准上限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 16 | `this_year_alpha` | decimal(28,16) | 今年以来产品詹森指数 |  | 数据带%，例如，10代表10% |  |
| 17 | `this_year_alpha_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 18 | `this_year_alpha_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 19 | `this_year_alpha_below_benchmark_lower` | decimal(28,16) | 今年以来詹森指数是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `this_year_alpha_benchmark_lower_dev` | decimal(28,16) | 今年以来詹森指数与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 21 | `this_year_alpha_benchmark_upper_dev` | decimal(28,16) | 今年以来詹森指数与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 22 | `establishment_alpha` | decimal(28,16) | 成立以来产品詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 23 | `establishment_alpha_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 24 | `establishment_alpha_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限詹森指数(%) |  | 数据带%，例如，10代表10% |  |
| 25 | `establishment_alpha_below_benchmark_lower` | decimal(28,16) | 成立以来詹森指数是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `establishment_alpha_benchmark_lower_dev` | decimal(28,16) | 成立以来詹森指数与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 27 | `establishment_alpha_benchmark_upper_dev` | decimal(28,16) | 成立以来詹森指数与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 28 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 29 | `create_time` | datetime | 创建日期 |  |  |  |
| 30 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 187. 理财产品信息比率计算表1_年份分表（`lh_dc_wealth_information_ratio_seven_day_basis1_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的信息比率（基于七日年化收益率计算）指标，时间范围：7日、一个月、一个季度、半年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_information_ratio_seven_day_basis1_2019`、`lh_dc_wealth_information_ratio_seven_day_basis1_2020`、`lh_dc_wealth_information_ratio_seven_day_basis1_2021`、`lh_dc_wealth_information_ratio_seven_day_basis1_2022`、`lh_dc_wealth_information_ratio_seven_day_basis1_2023`、`lh_dc_wealth_information_ratio_seven_day_basis1_2024`、`lh_dc_wealth_information_ratio_seven_day_basis1_2025`、`lh_dc_wealth_information_ratio_seven_day_basis1_2026`、`lh_dc_wealth_information_ratio_seven_day_basis1_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_info_ratio` | decimal(28,16) | 近7日产品信息比率 |  |  |  |
| 5 | `seven_day_info_ratio_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限信息比率 |  |  |  |
| 6 | `seven_day_info_ratio_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限信息比率 |  |  |  |
| 7 | `seven_day_info_ratio_below_benchmark_lower` | decimal(28,16) | 近7日信息比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_info_ratio_benchmark_lower_dev` | decimal(28,16) | 近7日信息比率与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `seven_day_info_ratio_benchmark_upper_dev` | decimal(28,16) | 近7日信息比率与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `month_info_ratio` | decimal(28,16) | 近一个月产品信息比率 |  |  |  |
| 11 | `month_info_ratio_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限信息比率 |  |  |  |
| 12 | `month_info_ratio_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限信息比率 |  |  |  |
| 13 | `month_info_ratio_below_benchmark_lower` | decimal(28,16) | 近一个月信息比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_info_ratio_benchmark_lower_dev` | decimal(28,16) | 近一个月信息比率与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `month_info_ratio_benchmark_upper_dev` | decimal(28,16) | 近一个月信息比率与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `quarter_info_ratio` | decimal(28,16) | 近三个月产品信息比率 |  |  |  |
| 17 | `quarter_info_ratio_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限信息比率 |  |  |  |
| 18 | `quarter_info_ratio_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限信息比率 |  |  |  |
| 19 | `quarter_info_ratio_below_benchmark_lower` | decimal(28,16) | 近三个月信息比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_info_ratio_benchmark_lower_dev` | decimal(28,16) | 近三个月信息比率与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `quarter_info_ratio_benchmark_upper_dev` | decimal(28,16) | 近三个月信息比率与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `half_info_ratio` | decimal(28,16) | 近六个月产品信息比率 |  |  |  |
| 23 | `half_info_ratio_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限信息比率 |  |  |  |
| 24 | `half_info_ratio_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限信息比率 |  |  |  |
| 25 | `half_info_ratio_below_benchmark_lower` | decimal(28,16) | 近六个月信息比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_info_ratio_benchmark_lower_dev` | decimal(28,16) | 近六个月信息比率与业绩比较基准下限的偏离度 |  |  |  |
| 27 | `half_info_ratio_benchmark_upper_dev` | decimal(28,16) | 近六个月信息比率与业绩比较基准上限的偏离度 |  |  |  |
| 28 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 29 | `create_time` | datetime | 创建日期 |  |  |  |
| 30 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 188. 理财产品信息比率计算表2_年份分表（`lh_dc_wealth_information_ratio_seven_day_basis2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的信息比率（基于七日年化收益率计算）指标，时间范围：一年、两年、三年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_information_ratio_seven_day_basis2_2019`、`lh_dc_wealth_information_ratio_seven_day_basis2_2020`、`lh_dc_wealth_information_ratio_seven_day_basis2_2021`、`lh_dc_wealth_information_ratio_seven_day_basis2_2022`、`lh_dc_wealth_information_ratio_seven_day_basis2_2023`、`lh_dc_wealth_information_ratio_seven_day_basis2_2024`、`lh_dc_wealth_information_ratio_seven_day_basis2_2025`、`lh_dc_wealth_information_ratio_seven_day_basis2_2026`、`lh_dc_wealth_information_ratio_seven_day_basis2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `one_year_info_ratio` | decimal(28,16) | 近一年产品信息比率 |  |  |  |
| 5 | `one_year_info_ratio_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限信息比率 |  |  |  |
| 6 | `one_year_info_ratio_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限信息比率 |  |  |  |
| 7 | `one_year_info_ratio_below_benchmark_lower` | decimal(28,16) | 近一年信息比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `one_year_info_ratio_benchmark_lower_dev` | decimal(28,16) | 近一年信息比率与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `one_year_info_ratio_benchmark_upper_dev` | decimal(28,16) | 近一年信息比率与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `two_year_info_ratio` | decimal(28,16) | 近两年产品信息比率 |  |  |  |
| 11 | `two_year_info_ratio_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限信息比率 |  |  |  |
| 12 | `two_year_info_ratio_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限信息比率 |  |  |  |
| 13 | `two_year_info_ratio_below_benchmark_lower` | decimal(28,16) | 近两年信息比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `two_year_info_ratio_benchmark_lower_dev` | decimal(28,16) | 近两年信息比率与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `two_year_info_ratio_benchmark_upper_dev` | decimal(28,16) | 近两年信息比率与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `three_year_info_ratio` | decimal(28,16) | 近三年产品信息比率 |  |  |  |
| 17 | `three_year_info_ratio_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限信息比率 |  |  |  |
| 18 | `three_year_info_ratio_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限信息比率 |  |  |  |
| 19 | `three_year_info_ratio_below_benchmark_lower` | decimal(28,16) | 近三年信息比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `three_year_info_ratio_benchmark_lower_dev` | decimal(28,16) | 近三年信息比率与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `three_year_info_ratio_benchmark_upper_dev` | decimal(28,16) | 近三年信息比率与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 189. 理财产品信息比率计算表3_年份分表（`lh_dc_wealth_information_ratio_seven_day_basis3_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的信息比率（基于七日年化收益率计算）指标，时间范围：本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_information_ratio_seven_day_basis3_2019`、`lh_dc_wealth_information_ratio_seven_day_basis3_2020`、`lh_dc_wealth_information_ratio_seven_day_basis3_2021`、`lh_dc_wealth_information_ratio_seven_day_basis3_2022`、`lh_dc_wealth_information_ratio_seven_day_basis3_2023`、`lh_dc_wealth_information_ratio_seven_day_basis3_2024`、`lh_dc_wealth_information_ratio_seven_day_basis3_2025`、`lh_dc_wealth_information_ratio_seven_day_basis3_2026`、`lh_dc_wealth_information_ratio_seven_day_basis3_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_month_info_ratio` | decimal(28,16) | 本月以来产品信息比率 |  |  |  |
| 5 | `this_month_info_ratio_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限信息比率 |  |  |  |
| 6 | `this_month_info_ratio_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限信息比率 |  |  |  |
| 7 | `this_month_info_ratio_below_benchmark_lower` | decimal(28,16) | 本月以来信息比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `this_month_info_ratio_benchmark_lower_dev` | decimal(28,16) | 本月以来信息比率与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `this_month_info_ratio_benchmark_upper_dev` | decimal(28,16) | 本月以来信息比率与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `this_quarter_info_ratio` | decimal(28,16) | 本季以来产品信息比率 |  |  |  |
| 11 | `this_quarter_info_ratio_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限信息比率 |  |  |  |
| 12 | `this_quarter_info_ratio_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限信息比率 |  |  |  |
| 13 | `this_quarter_info_ratio_below_benchmark_lower` | decimal(28,16) | 本季以来信息比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `this_quarter_info_ratio_benchmark_lower_dev` | decimal(28,16) | 本季以来信息比率与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `this_quarter_info_ratio_benchmark_upper_dev` | decimal(28,16) | 本季以来信息比率与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `this_year_info_ratio` | decimal(28,16) | 今年以来产品信息比率 |  |  |  |
| 17 | `this_year_info_ratio_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限信息比率 |  |  |  |
| 18 | `this_year_info_ratio_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限信息比率 |  |  |  |
| 19 | `this_year_info_ratio_below_benchmark_lower` | decimal(28,16) | 今年以来信息比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `this_year_info_ratio_benchmark_lower_dev` | decimal(28,16) | 今年以来信息比率与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `this_year_info_ratio_benchmark_upper_dev` | decimal(28,16) | 今年以来信息比率与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `establishment_info_ratio` | decimal(28,16) | 成立以来产品信息比率 |  |  |  |
| 23 | `establishment_info_ratio_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限信息比率 |  |  |  |
| 24 | `establishment_info_ratio_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限信息比率 |  |  |  |
| 25 | `establishment_info_ratio_below_benchmark_lower` | decimal(28,16) | 成立以来信息比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `establishment_info_ratio_benchmark_lower_dev` | decimal(28,16) | 成立以来信息比率与业绩比较基准下限的偏离度 |  |  |  |
| 27 | `establishment_info_ratio_benchmark_upper_dev` | decimal(28,16) | 成立以来信息比率与业绩比较基准上限的偏离度 |  |  |  |
| 28 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 29 | `create_time` | datetime | 创建日期 |  |  |  |
| 30 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 190. 理财产品beta计算表1_年份分表（`lh_dc_wealth_beta_seven_day_basis1_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的beta指标，时间范围：7日、一个月、一个季度、半年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_beta_seven_day_basis1_2019`、`lh_dc_wealth_beta_seven_day_basis1_2020`、`lh_dc_wealth_beta_seven_day_basis1_2021`、`lh_dc_wealth_beta_seven_day_basis1_2022`、`lh_dc_wealth_beta_seven_day_basis1_2023`、`lh_dc_wealth_beta_seven_day_basis1_2024`、`lh_dc_wealth_beta_seven_day_basis1_2025`、`lh_dc_wealth_beta_seven_day_basis1_2026`、`lh_dc_wealth_beta_seven_day_basis1_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_beta` | decimal(28,16) | 近7日产品beta |  |  |  |
| 5 | `seven_day_beta_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限beta |  |  |  |
| 6 | `seven_day_beta_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限beta |  |  |  |
| 7 | `seven_day_beta_below_benchmark_lower` | decimal(28,16) | 近7日beta是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_beta_benchmark_lower_dev` | decimal(28,16) | 近7日beta与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `seven_day_beta_benchmark_upper_dev` | decimal(28,16) | 近7日beta与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `month_beta` | decimal(28,16) | 近一个月产品beta |  |  |  |
| 11 | `month_beta_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限beta |  |  |  |
| 12 | `month_beta_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限beta |  |  |  |
| 13 | `month_beta_below_benchmark_lower` | decimal(28,16) | 近一个月beta是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_beta_benchmark_lower_dev` | decimal(28,16) | 近一个月beta与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `month_beta_benchmark_upper_dev` | decimal(28,16) | 近一个月beta与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `quarter_beta` | decimal(28,16) | 近三个月产品beta |  |  |  |
| 17 | `quarter_beta_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限beta |  |  |  |
| 18 | `quarter_beta_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限beta |  |  |  |
| 19 | `quarter_beta_below_benchmark_lower` | decimal(28,16) | 近三个月beta是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_beta_benchmark_lower_dev` | decimal(28,16) | 近三个月beta与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `quarter_beta_benchmark_upper_dev` | decimal(28,16) | 近三个月beta与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `half_beta` | decimal(28,16) | 近六个月产品beta |  |  |  |
| 23 | `half_beta_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限beta |  |  |  |
| 24 | `half_beta_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限beta |  |  |  |
| 25 | `half_beta_below_benchmark_lower` | decimal(28,16) | 近六个月beta是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_beta_benchmark_lower_dev` | decimal(28,16) | 近六个月beta与业绩比较基准下限的偏离度 |  |  |  |
| 27 | `half_beta_benchmark_upper_dev` | decimal(28,16) | 近六个月beta与业绩比较基准上限的偏离度 |  |  |  |
| 28 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 29 | `create_time` | datetime | 创建日期 |  |  |  |
| 30 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 191. 理财产品beta计算表2_年份分表（`lh_dc_wealth_beta_seven_day_basis2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的beta指标，时间范围：一年、两年、三年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_beta_seven_day_basis2_2019`、`lh_dc_wealth_beta_seven_day_basis2_2020`、`lh_dc_wealth_beta_seven_day_basis2_2021`、`lh_dc_wealth_beta_seven_day_basis2_2022`、`lh_dc_wealth_beta_seven_day_basis2_2023`、`lh_dc_wealth_beta_seven_day_basis2_2024`、`lh_dc_wealth_beta_seven_day_basis2_2025`、`lh_dc_wealth_beta_seven_day_basis2_2026`、`lh_dc_wealth_beta_seven_day_basis2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `one_year_beta` | decimal(28,16) | 近一年产品beta |  |  |  |
| 5 | `one_year_beta_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限beta |  |  |  |
| 6 | `one_year_beta_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限beta |  |  |  |
| 7 | `one_year_beta_below_benchmark_lower` | decimal(28,16) | 近一年beta是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `one_year_beta_benchmark_lower_dev` | decimal(28,16) | 近一年beta与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `one_year_beta_benchmark_upper_dev` | decimal(28,16) | 近一年beta与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `two_year_beta` | decimal(28,16) | 近两年产品beta |  |  |  |
| 11 | `two_year_beta_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限beta |  |  |  |
| 12 | `two_year_beta_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限beta |  |  |  |
| 13 | `two_year_beta_below_benchmark_lower` | decimal(28,16) | 近两年beta是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `two_year_beta_benchmark_lower_dev` | decimal(28,16) | 近两年beta与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `two_year_beta_benchmark_upper_dev` | decimal(28,16) | 近两年beta与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `three_year_beta` | decimal(28,16) | 近三年产品beta |  |  |  |
| 17 | `three_year_beta_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限beta |  |  |  |
| 18 | `three_year_beta_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限beta |  |  |  |
| 19 | `three_year_beta_below_benchmark_lower` | decimal(28,16) | 近三年beta是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `three_year_beta_benchmark_lower_dev` | decimal(28,16) | 近三年beta与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `three_year_beta_benchmark_upper_dev` | decimal(28,16) | 近三年beta与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 192. 理财产品beta计算表3_年份分表（`lh_dc_wealth_beta_seven_day_basis3_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的beta指标，时间范围：本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_beta_seven_day_basis3_2019`、`lh_dc_wealth_beta_seven_day_basis3_2020`、`lh_dc_wealth_beta_seven_day_basis3_2021`、`lh_dc_wealth_beta_seven_day_basis3_2022`、`lh_dc_wealth_beta_seven_day_basis3_2023`、`lh_dc_wealth_beta_seven_day_basis3_2024`、`lh_dc_wealth_beta_seven_day_basis3_2025`、`lh_dc_wealth_beta_seven_day_basis3_2026`、`lh_dc_wealth_beta_seven_day_basis3_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_month_beta` | decimal(28,16) | 本月以来产品beta |  |  |  |
| 5 | `this_month_beta_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限beta |  |  |  |
| 6 | `this_month_beta_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限beta |  |  |  |
| 7 | `this_month_beta_below_benchmark_lower` | decimal(28,16) | 本月以来beta是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `this_month_beta_benchmark_lower_dev` | decimal(28,16) | 本月以来beta与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `this_month_beta_benchmark_upper_dev` | decimal(28,16) | 本月以来beta与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `this_quarter_beta` | decimal(28,16) | 本季以来产品beta |  |  |  |
| 11 | `this_quarter_beta_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限beta |  |  |  |
| 12 | `this_quarter_beta_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限beta |  |  |  |
| 13 | `this_quarter_beta_below_benchmark_lower` | decimal(28,16) | 本季以来beta是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `this_quarter_beta_benchmark_lower_dev` | decimal(28,16) | 本季以来beta与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `this_quarter_beta_benchmark_upper_dev` | decimal(28,16) | 本季以来beta与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `this_year_beta` | decimal(28,16) | 今年以来产品beta |  |  |  |
| 17 | `this_year_beta_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限beta |  |  |  |
| 18 | `this_year_beta_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限beta |  |  |  |
| 19 | `this_year_beta_below_benchmark_lower` | decimal(28,16) | 今年以来beta是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `this_year_beta_benchmark_lower_dev` | decimal(28,16) | 今年以来beta与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `this_year_beta_benchmark_upper_dev` | decimal(28,16) | 今年以来beta与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `establishment_beta` | decimal(28,16) | 成立以来产品beta |  |  |  |
| 23 | `establishment_beta_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限beta |  |  |  |
| 24 | `establishment_beta_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限beta |  |  |  |
| 25 | `establishment_beta_below_benchmark_lower` | decimal(28,16) | 成立以来beta是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `establishment_beta_benchmark_lower_dev` | decimal(28,16) | 成立以来beta与业绩比较基准下限的偏离度 |  |  |  |
| 27 | `establishment_beta_benchmark_upper_dev` | decimal(28,16) | 成立以来beta与业绩比较基准上限的偏离度 |  |  |  |
| 28 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 29 | `create_time` | datetime | 创建日期 |  |  |  |
| 30 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 193. 理财产品峰度表1_年份分表（`lh_dc_wealth_kurtosis1_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的峰度指标，时间范围：7日、一个月、一个季度、半年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_kurtosis1_2019`、`lh_dc_wealth_kurtosis1_2020`、`lh_dc_wealth_kurtosis1_2021`、`lh_dc_wealth_kurtosis1_2022`、`lh_dc_wealth_kurtosis1_2023`、`lh_dc_wealth_kurtosis1_2024`、`lh_dc_wealth_kurtosis1_2025`、`lh_dc_wealth_kurtosis1_2026`、`lh_dc_wealth_kurtosis1_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_kurtosis` | decimal(28,16) | 近7日产品峰度 |  |  |  |
| 5 | `seven_day_kurtosis_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限峰度 |  |  |  |
| 6 | `seven_day_kurtosis_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限峰度 |  |  |  |
| 7 | `seven_day_kurtosis_below_benchmark_lower` | decimal(28,16) | 近7日峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_kurtosis_benchmark_lower_deviation` | decimal(28,16) | 近7日峰度与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `seven_day_kurtosis_benchmark_upper_deviation` | decimal(28,16) | 近7日峰度与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `month_kurtosis` | decimal(28,16) | 近一个月产品峰度 |  |  |  |
| 11 | `month_kurtosis_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限峰度 |  |  |  |
| 12 | `month_kurtosis_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限峰度 |  |  |  |
| 13 | `month_kurtosis_below_benchmark_lower` | decimal(28,16) | 近一个月峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_kurtosis_benchmark_lower_deviation` | decimal(28,16) | 近一个月峰度与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `month_kurtosis_benchmark_upper_deviation` | decimal(28,16) | 近一个月峰度与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `quarter_kurtosis` | decimal(28,16) | 近三个月产品峰度 |  |  |  |
| 17 | `quarter_kurtosis_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限峰度 |  |  |  |
| 18 | `quarter_kurtosis_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限峰度 |  |  |  |
| 19 | `quarter_kurtosis_below_benchmark_lower` | decimal(28,16) | 近三个月峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_kurtosis_benchmark_lower_deviation` | decimal(28,16) | 近三个月峰度与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `quarter_kurtosis_benchmark_upper_deviation` | decimal(28,16) | 近三个月峰度与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `half_kurtosis` | decimal(28,16) | 近六个月产品峰度 |  |  |  |
| 23 | `half_kurtosis_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限峰度 |  |  |  |
| 24 | `half_kurtosis_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限峰度 |  |  |  |
| 25 | `half_kurtosis_below_benchmark_lower` | decimal(28,16) | 近六个月峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_kurtosis_benchmark_lower_deviation` | decimal(28,16) | 近六个月峰度与业绩比较基准下限的偏离度 |  |  |  |
| 27 | `half_kurtosis_benchmark_upper_deviation` | decimal(28,16) | 近六个月峰度与业绩比较基准上限的偏离度 |  |  |  |
| 28 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 29 | `create_time` | datetime | 创建日期 |  |  |  |
| 30 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 194. 理财产品峰度表2_年份分表（`lh_dc_wealth_kurtosis2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的峰度指标，时间范围：一年、两年、三年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_kurtosis2_2019`、`lh_dc_wealth_kurtosis2_2020`、`lh_dc_wealth_kurtosis2_2021`、`lh_dc_wealth_kurtosis2_2022`、`lh_dc_wealth_kurtosis2_2023`、`lh_dc_wealth_kurtosis2_2024`、`lh_dc_wealth_kurtosis2_2025`、`lh_dc_wealth_kurtosis2_2026`、`lh_dc_wealth_kurtosis2_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `one_year_kurtosis` | decimal(28,16) | 近一年产品峰度 |  |  |  |
| 5 | `one_year_kurtosis_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限峰度 |  |  |  |
| 6 | `one_year_kurtosis_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限峰度 |  |  |  |
| 7 | `one_year_kurtosis_below_benchmark_lower` | decimal(28,16) | 近一年峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `one_year_kurtosis_benchmark_lower_deviation` | decimal(28,16) | 近一年峰度与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `one_year_kurtosis_benchmark_upper_deviation` | decimal(28,16) | 近一年峰度与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `two_year_kurtosis` | decimal(28,16) | 近两年产品峰度 |  |  |  |
| 11 | `two_year_kurtosis_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限峰度 |  |  |  |
| 12 | `two_year_kurtosis_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限峰度 |  |  |  |
| 13 | `two_year_kurtosis_below_benchmark_lower` | decimal(28,16) | 近两年峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `two_year_kurtosis_benchmark_lower_deviation` | decimal(28,16) | 近两年峰度与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `two_year_kurtosis_benchmark_upper_deviation` | decimal(28,16) | 近两年峰度与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `three_year_kurtosis` | decimal(28,16) | 近三年产品峰度 |  |  |  |
| 17 | `three_year_kurtosis_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限峰度 |  |  |  |
| 18 | `three_year_kurtosis_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限峰度 |  |  |  |
| 19 | `three_year_kurtosis_below_benchmark_lower` | decimal(28,16) | 近三年峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `three_year_kurtosis_benchmark_lower_deviation` | decimal(28,16) | 近三年峰度与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `three_year_kurtosis_benchmark_upper_deviation` | decimal(28,16) | 近三年峰度与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 195. 理财产品峰度表3_年份分表（`lh_dc_wealth_kurtosis3_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的峰度指标，时间范围：本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_kurtosis3_2019`、`lh_dc_wealth_kurtosis3_2020`、`lh_dc_wealth_kurtosis3_2021`、`lh_dc_wealth_kurtosis3_2022`、`lh_dc_wealth_kurtosis3_2023`、`lh_dc_wealth_kurtosis3_2024`、`lh_dc_wealth_kurtosis3_2025`、`lh_dc_wealth_kurtosis3_2026`、`lh_dc_wealth_kurtosis3_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_quarter_kurtosis` | decimal(28,16) | 本季以来产品峰度 |  |  |  |
| 5 | `this_quarter_kurtosis_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限峰度 |  |  |  |
| 6 | `this_quarter_kurtosis_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限峰度 |  |  |  |
| 7 | `this_quarter_kurtosis_below_benchmark_lower` | decimal(28,16) | 本季以来峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `this_quarter_kurtosis_benchmark_lower_deviation` | decimal(28,16) | 本季以来峰度与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `this_quarter_kurtosis_benchmark_upper_deviation` | decimal(28,16) | 本季以来峰度与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `this_year_kurtosis` | decimal(28,16) | 今年以来产品峰度 |  |  |  |
| 11 | `this_year_kurtosis_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限峰度 |  |  |  |
| 12 | `this_year_kurtosis_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限峰度 |  |  |  |
| 13 | `this_year_kurtosis_below_benchmark_lower` | decimal(28,16) | 今年以来峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `this_year_kurtosis_benchmark_lower_deviation` | decimal(28,16) | 今年以来峰度与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `this_year_kurtosis_benchmark_upper_deviation` | decimal(28,16) | 今年以来峰度与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `establishment_kurtosis` | decimal(28,16) | 成立以来产品峰度 |  |  |  |
| 17 | `establishment_kurtosis_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限峰度 |  |  |  |
| 18 | `establishment_kurtosis_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限峰度 |  |  |  |
| 19 | `establishment_kurtosis_below_benchmark_lower` | decimal(28,16) | 成立以来峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `establishment_kurtosis_benchmark_lower_deviation` | decimal(28,16) | 成立以来峰度与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `establishment_kurtosis_benchmark_upper_deviation` | decimal(28,16) | 成立以来峰度与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 196. 理财产品偏度计算表1_年份分表（`lh_dc_wealth_skewness1_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的偏度指标，时间范围：7日、一个月、一个季度、半年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_skewness1_2019`、`lh_dc_wealth_skewness1_2020`、`lh_dc_wealth_skewness1_2021`、`lh_dc_wealth_skewness1_2022`、`lh_dc_wealth_skewness1_2023`、`lh_dc_wealth_skewness1_2024`、`lh_dc_wealth_skewness1_2025`、`lh_dc_wealth_skewness1_2026`、`lh_dc_wealth_skewness1_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_skewness` | decimal(28,16) | 近7日产品偏度 |  |  |  |
| 5 | `seven_day_skewness_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限偏度 |  |  |  |
| 6 | `seven_day_skewness_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限偏度 |  |  |  |
| 7 | `seven_day_skewness_below_benchmark_lower` | decimal(28,16) | 近7日偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_skewness_benchmark_lower_deviation` | decimal(28,16) | 近7日偏度与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `seven_day_skewness_benchmark_upper_deviation` | decimal(28,16) | 近7日偏度与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `month_skewness` | decimal(28,16) | 近一个月产品偏度 |  |  |  |
| 11 | `month_skewness_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限偏度 |  |  |  |
| 12 | `month_skewness_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限偏度 |  |  |  |
| 13 | `month_skewness_below_benchmark_lower` | decimal(28,16) | 近一个月偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_skewness_benchmark_lower_deviation` | decimal(28,16) | 近一个月偏度与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `month_skewness_benchmark_upper_deviation` | decimal(28,16) | 近一个月偏度与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `quarter_skewness` | decimal(28,16) | 近三个月产品偏度 |  |  |  |
| 17 | `quarter_skewness_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限偏度 |  |  |  |
| 18 | `quarter_skewness_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限偏度 |  |  |  |
| 19 | `quarter_skewness_below_benchmark_lower` | decimal(28,16) | 近三个月偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_skewness_benchmark_lower_deviation` | decimal(28,16) | 近三个月偏度与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `quarter_skewness_benchmark_upper_deviation` | decimal(28,16) | 近三个月偏度与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `half_skewness` | decimal(28,16) | 近六个月产品偏度 |  |  |  |
| 23 | `half_skewness_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限偏度 |  |  |  |
| 24 | `half_skewness_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限偏度 |  |  |  |
| 25 | `half_skewness_below_benchmark_lower` | decimal(28,16) | 近六个月偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_skewness_benchmark_lower_deviation` | decimal(28,16) | 近六个月偏度与业绩比较基准下限的偏离度 |  |  |  |
| 27 | `half_skewness_benchmark_upper_deviation` | decimal(28,16) | 近六个月偏度与业绩比较基准上限的偏离度 |  |  |  |
| 28 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 29 | `create_time` | datetime | 创建日期 |  |  |  |
| 30 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 197. 理财产品偏度计算表2_年份分表（`lh_dc_wealth_skewness2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的偏度指标，时间范围：一年、两年、三年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_skewness2_2019`、`lh_dc_wealth_skewness2_2020`、`lh_dc_wealth_skewness2_2021`、`lh_dc_wealth_skewness2_2022`、`lh_dc_wealth_skewness2_2023`、`lh_dc_wealth_skewness2_2024`、`lh_dc_wealth_skewness2_2025`、`lh_dc_wealth_skewness2_2026`、`lh_dc_wealth_skewness2_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `one_year_skewness` | decimal(28,16) | 近一年产品偏度 |  |  |  |
| 5 | `one_year_skewness_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限偏度 |  |  |  |
| 6 | `one_year_skewness_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限偏度 |  |  |  |
| 7 | `one_year_skewness_below_benchmark_lower` | decimal(28,16) | 近一年偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `one_year_skewness_benchmark_lower_deviation` | decimal(28,16) | 近一年偏度与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `one_year_skewness_benchmark_upper_deviation` | decimal(28,16) | 近一年偏度与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `two_year_skewness` | decimal(28,16) | 近两年产品偏度 |  |  |  |
| 11 | `two_year_skewness_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限偏度 |  |  |  |
| 12 | `two_year_skewness_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限偏度 |  |  |  |
| 13 | `two_year_skewness_below_benchmark_lower` | decimal(28,16) | 近两年偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `two_year_skewness_benchmark_lower_deviation` | decimal(28,16) | 近两年偏度与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `two_year_skewness_benchmark_upper_deviation` | decimal(28,16) | 近两年偏度与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `three_year_skewness` | decimal(28,16) | 近三年产品偏度 |  |  |  |
| 17 | `three_year_skewness_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限偏度 |  |  |  |
| 18 | `three_year_skewness_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限偏度 |  |  |  |
| 19 | `three_year_skewness_below_benchmark_lower` | decimal(28,16) | 近三年偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `three_year_skewness_benchmark_lower_deviation` | decimal(28,16) | 近三年偏度与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `three_year_skewness_benchmark_upper_deviation` | decimal(28,16) | 近三年偏度与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 198. 理财产品偏度计算表3_年份分表（`lh_dc_wealth_skewness3_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的偏度指标，时间范围：本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_skewness3_2019`、`lh_dc_wealth_skewness3_2020`、`lh_dc_wealth_skewness3_2021`、`lh_dc_wealth_skewness3_2022`、`lh_dc_wealth_skewness3_2023`、`lh_dc_wealth_skewness3_2024`、`lh_dc_wealth_skewness3_2025`、`lh_dc_wealth_skewness3_2026`、`lh_dc_wealth_skewness3_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_quarter_skewness` | decimal(28,16) | 本季以来产品偏度 |  |  |  |
| 5 | `this_quarter_skewness_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限偏度 |  |  |  |
| 6 | `this_quarter_skewness_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限偏度 |  |  |  |
| 7 | `this_quarter_skewness_below_benchmark_lower` | decimal(28,16) | 本季以来偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `this_quarter_skewness_benchmark_lower_deviation` | decimal(28,16) | 本季以来偏度与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `this_quarter_skewness_benchmark_upper_deviation` | decimal(28,16) | 本季以来偏度与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `this_year_skewness` | decimal(28,16) | 今年以来产品偏度 |  |  |  |
| 11 | `this_year_skewness_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限偏度 |  |  |  |
| 12 | `this_year_skewness_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限偏度 |  |  |  |
| 13 | `this_year_skewness_below_benchmark_lower` | decimal(28,16) | 今年以来偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `this_year_skewness_benchmark_lower_deviation` | decimal(28,16) | 今年以来偏度与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `this_year_skewness_benchmark_upper_deviation` | decimal(28,16) | 今年以来偏度与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `establishment_skewness` | decimal(28,16) | 成立以来产品偏度 |  |  |  |
| 17 | `establishment_skewness_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限偏度 |  |  |  |
| 18 | `establishment_skewness_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限偏度 |  |  |  |
| 19 | `establishment_skewness_below_benchmark_lower` | decimal(28,16) | 成立以来偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `establishment_skewness_benchmark_lower_deviation` | decimal(28,16) | 成立以来偏度与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `establishment_skewness_benchmark_upper_deviation` | decimal(28,16) | 成立以来偏度与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 199. 理财产品战胜业绩比较基准的比例表1_年份分表（`lh_dc_wealth_overcome_benchmark_ratio1_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的收益率战胜对应业绩比较基准的比例指标，时间范围：7日、一个月、一个季度、半年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_overcome_benchmark_ratio1_2019`、`lh_dc_wealth_overcome_benchmark_ratio1_2020`、`lh_dc_wealth_overcome_benchmark_ratio1_2021`、`lh_dc_wealth_overcome_benchmark_ratio1_2022`、`lh_dc_wealth_overcome_benchmark_ratio1_2023`、`lh_dc_wealth_overcome_benchmark_ratio1_2024`、`lh_dc_wealth_overcome_benchmark_ratio1_2025`、`lh_dc_wealth_overcome_benchmark_ratio1_2026`、`lh_dc_wealth_overcome_benchmark_ratio1_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_overcome_benchmark_lower_ratio` | decimal(28,16) | 理财产品的近7日年化单利收益率战胜业绩比较基准下限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `seven_day_overcome_benchmark_upper_ratio` | decimal(28,16) | 理财产品的近7日年化单利收益率战胜业绩比较基准上限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `seven_day_overcome_benchmark_middle_ratio` | decimal(28,16) | 理财产品的近7日年化单利收益率战胜业绩比较基准中枢的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `month_overcome_benchmark_lower_ratio` | decimal(28,16) | 理财产品的近一个月年化单利收益率战胜业绩比较基准下限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 8 | `month_overcome_benchmark_upper_ratio` | decimal(28,16) | 理财产品的近一个月年化单利收益率战胜业绩比较基准上限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `month_overcome_benchmark_middle_ratio` | decimal(28,16) | 理财产品的近一个月年化单利收益率战胜业绩比较基准中枢的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `quarter_overcome_benchmark_lower_ratio` | decimal(28,16) | 理财产品的近三个月年化单利收益率战胜业绩比较基准下限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `quarter_overcome_benchmark_upper_ratio` | decimal(28,16) | 理财产品的近三个月年化单利收益率战胜业绩比较基准上限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `quarter_overcome_benchmark_middle_ratio` | decimal(28,16) | 理财产品的近三个月年化单利收益率战胜业绩比较基准中枢的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `half_overcome_benchmark_lower_ratio` | decimal(28,16) | 理财产品的近半年年化单利收益率战胜业绩比较基准下限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 14 | `half_overcome_benchmark_upper_ratio` | decimal(28,16) | 理财产品的近半年年化单利收益率战胜业绩比较基准上限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 15 | `half_overcome_benchmark_middle_ratio` | decimal(28,16) | 理财产品的近半年年化单利收益率战胜业绩比较基准中枢的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `valid` | tinyint(4) | 是否有效(0无效，1有效) |  |  |  |
| 17 | `create_time` | datetime | 创建日期 |  |  |  |
| 18 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 200. 理财产品战胜业绩比较基准的比例表2_年份分表（`lh_dc_wealth_overcome_benchmark_ratio2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的收益率战胜对应业绩比较基准的比例指标，时间范围：一年、两年、三年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_overcome_benchmark_ratio2_2019`、`lh_dc_wealth_overcome_benchmark_ratio2_2020`、`lh_dc_wealth_overcome_benchmark_ratio2_2021`、`lh_dc_wealth_overcome_benchmark_ratio2_2022`、`lh_dc_wealth_overcome_benchmark_ratio2_2023`、`lh_dc_wealth_overcome_benchmark_ratio2_2024`、`lh_dc_wealth_overcome_benchmark_ratio2_2025`、`lh_dc_wealth_overcome_benchmark_ratio2_2026`、`lh_dc_wealth_overcome_benchmark_ratio2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `one_year_overcome_benchmark_lower_ratio` | decimal(28,16) | 理财产品的近一年年化单利收益率战胜业绩比较基准下限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `one_year_overcome_benchmark_upper_ratio` | decimal(28,16) | 理财产品的近一年年化单利收益率战胜业绩比较基准上限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `one_year_overcome_benchmark_middle_ratio` | decimal(28,16) | 理财产品的近一年年化单利收益率战胜业绩比较基准中枢的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `two_year_overcome_benchmark_lower_ratio` | decimal(28,16) | 理财产品的近两年年化单利收益率战胜业绩比较基准下限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 8 | `two_year_overcome_benchmark_upper_ratio` | decimal(28,16) | 理财产品的近两年年化单利收益率战胜业绩比较基准上限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `two_year_overcome_benchmark_middle_ratio` | decimal(28,16) | 理财产品的近两年年化单利收益率战胜业绩比较基准中枢的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `three_year_overcome_benchmark_lower_ratio` | decimal(28,16) | 理财产品的近三年年化单利收益率战胜业绩比较基准下限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `three_year_overcome_benchmark_upper_ratio` | decimal(28,16) | 理财产品的近三年年化单利收益率战胜业绩比较基准上限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `three_year_overcome_benchmark_middle_ratio` | decimal(28,16) | 理财产品的近三年年化单利收益率战胜业绩比较基准中枢的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `valid` | tinyint(4) | 是否有效(0无效，1有效) |  |  |  |
| 14 | `create_time` | datetime | 创建日期 |  |  |  |
| 15 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 201. 理财产品战胜业绩比较基准的比例表3_年份分表（`lh_dc_wealth_overcome_benchmark_ratio3_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的收益率战胜对应业绩比较基准的比例指标，时间范围：本月以来、本季以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_overcome_benchmark_ratio3_2019`、`lh_dc_wealth_overcome_benchmark_ratio3_2020`、`lh_dc_wealth_overcome_benchmark_ratio3_2021`、`lh_dc_wealth_overcome_benchmark_ratio3_2022`、`lh_dc_wealth_overcome_benchmark_ratio3_2023`、`lh_dc_wealth_overcome_benchmark_ratio3_2024`、`lh_dc_wealth_overcome_benchmark_ratio3_2025`、`lh_dc_wealth_overcome_benchmark_ratio3_2026`、`lh_dc_wealth_overcome_benchmark_ratio3_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_month_overcome_benchmark_lower_ratio` | decimal(28,16) | 理财产品的本月以来年化单利收益率战胜业绩比较基准下限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `this_month_overcome_benchmark_upper_ratio` | decimal(28,16) | 理财产品的本月以来年化单利收益率战胜业绩比较基准上限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `this_month_overcome_benchmark_middle_ratio` | decimal(28,16) | 理财产品的本月以来年化单利收益率战胜业绩比较基准中枢的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `this_quarter_overcome_benchmark_lower_ratio` | decimal(28,16) | 理财产品的本季以来年化单利收益率战胜业绩比较基准下限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 8 | `this_quarter_overcome_benchmark_upper_ratio` | decimal(28,16) | 理财产品的本季以来年化单利收益率战胜业绩比较基准上限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `this_quarter_overcome_benchmark_middle_ratio` | decimal(28,16) | 理财产品的本季以来年化单利收益率战胜业绩比较基准中枢的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `this_year_overcome_benchmark_lower_ratio` | decimal(28,16) | 理财产品的今年以来年化单利收益率战胜业绩比较基准下限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `this_year_overcome_benchmark_upper_ratio` | decimal(28,16) | 理财产品的今年以来年化单利收益率战胜业绩比较基准上限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `this_year_overcome_benchmark_middle_ratio` | decimal(28,16) | 理财产品的今年以来年化单利收益率战胜业绩比较基准中枢的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `establishment_overcome_benchmark_lower_ratio` | decimal(28,16) | 理财产品的成立以来年化单利收益率战胜业绩比较基准下限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 14 | `establishment_overcome_benchmark_upper_ratio` | decimal(28,16) | 理财产品的成立以来年化单利收益率战胜业绩比较基准上限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 15 | `establishment_overcome_benchmark_middle_ratio` | decimal(28,16) | 理财产品的成立以来年化单利收益率战胜业绩比较基准中枢的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `valid` | tinyint(4) | 是否有效(0无效，1有效) |  |  |  |
| 17 | `create_time` | datetime | 创建日期 |  |  |  |
| 18 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 202. 理财产品下行波动率表_年份分表（`lh_dc_wealth_downward_volatility_seven_day_basis_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的下行波动率（基于七日年化收益率计算）指标，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_downward_volatility_seven_day_basis_2019`、`lh_dc_wealth_downward_volatility_seven_day_basis_2020`、`lh_dc_wealth_downward_volatility_seven_day_basis_2021`、`lh_dc_wealth_downward_volatility_seven_day_basis_2022`、`lh_dc_wealth_downward_volatility_seven_day_basis_2023`、`lh_dc_wealth_downward_volatility_seven_day_basis_2024`、`lh_dc_wealth_downward_volatility_seven_day_basis_2025`、`lh_dc_wealth_downward_volatility_seven_day_basis_2026`、`lh_dc_wealth_downward_volatility_seven_day_basis_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `month_downward_volatility` | decimal(28,16) | 近一个月产品下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `month_downward_volatility_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `month_downward_volatility_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `month_downward_volatility_below_benchmark_lower` | decimal(28,16) | 近一个月下行波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `month_downward_volatility_benchmark_lower_deviation` | decimal(28,16) | 近一个月下行波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `month_downward_volatility_benchmark_upper_deviation` | decimal(28,16) | 近一个月下行波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `quarter_downward_volatility` | decimal(28,16) | 近三个月产品下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `quarter_downward_volatility_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `quarter_downward_volatility_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `quarter_downward_volatility_below_benchmark_lower` | decimal(28,16) | 近三个月下行波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `quarter_downward_volatility_benchmark_lower_deviation` | decimal(28,16) | 近三个月下行波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 15 | `quarter_downward_volatility_benchmark_upper_deviation` | decimal(28,16) | 近三个月下行波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `half_downward_volatility` | decimal(28,16) | 近六个月产品下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `half_downward_volatility_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 18 | `half_downward_volatility_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 19 | `half_downward_volatility_below_benchmark_lower` | decimal(28,16) | 近六个月下行波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `half_downward_volatility_benchmark_lower_deviation` | decimal(28,16) | 近六个月下行波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 21 | `half_downward_volatility_benchmark_upper_deviation` | decimal(28,16) | 近六个月下行波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 22 | `one_year_downward_volatility` | decimal(28,16) | 近一年产品下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 23 | `one_year_downward_volatility_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 24 | `one_year_downward_volatility_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 25 | `one_year_downward_volatility_below_benchmark_lower` | decimal(28,16) | 近一年下行波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `one_year_downward_volatility_benchmark_lower_deviation` | decimal(28,16) | 近一年下行波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 27 | `one_year_downward_volatility_benchmark_upper_deviation` | decimal(28,16) | 近一年下行波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 28 | `two_year_downward_volatility` | decimal(28,16) | 近两年产品下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 29 | `two_year_downward_volatility_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 30 | `two_year_downward_volatility_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 31 | `two_year_downward_volatility_below_benchmark_lower` | decimal(28,16) | 近两年下行波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `two_year_downward_volatility_benchmark_lower_deviation` | decimal(28,16) | 近两年下行波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 33 | `two_year_downward_volatility_benchmark_upper_deviation` | decimal(28,16) | 近两年下行波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 34 | `three_year_downward_volatility` | decimal(28,16) | 近三年产品下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 35 | `three_year_downward_volatility_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 36 | `three_year_downward_volatility_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 37 | `three_year_downward_volatility_below_benchmark_lower` | decimal(28,16) | 近三年下行波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `three_year_downward_volatility_benchmark_lower_deviation` | decimal(28,16) | 近三年下行波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 39 | `three_year_downward_volatility_benchmark_upper_deviation` | decimal(28,16) | 近三年下行波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 40 | `this_quarter_downward_volatility` | decimal(28,16) | 本季以来产品下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 41 | `this_quarter_downward_volatility_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 42 | `this_quarter_downward_volatility_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 43 | `this_quarter_downward_volatility_below_benchmark_lower` | decimal(28,16) | 本季以来下行波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `this_quarter_downward_volatility_benchmark_lower_deviation` | decimal(28,16) | 本季以来下行波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 45 | `this_quarter_downward_volatility_benchmark_upper_deviation` | decimal(28,16) | 本季以来下行波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 46 | `this_year_downward_volatility` | decimal(28,16) | 今年以来产品下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 47 | `this_year_downward_volatility_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 48 | `this_year_downward_volatility_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 49 | `this_year_downward_volatility_below_benchmark_lower` | decimal(28,16) | 今年以来下行波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_year_downward_volatility_benchmark_lower_deviation` | decimal(28,16) | 今年以来下行波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 51 | `this_year_downward_volatility_benchmark_upper_deviation` | decimal(28,16) | 今年以来下行波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 52 | `establishment_downward_volatility` | decimal(28,16) | 成立以来产品下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 53 | `establishment_downward_volatility_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 54 | `establishment_downward_volatility_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 55 | `establishment_downward_volatility_below_benchmark_lower` | decimal(28,16) | 成立以来下行波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `establishment_downward_volatility_benchmark_lower_deviation` | decimal(28,16) | 成立以来下行波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 57 | `establishment_downward_volatility_benchmark_upper_deviation` | decimal(28,16) | 成立以来下行波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 58 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 59 | `create_time` | datetime | 创建日期 |  |  |  |
| 60 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 203. 理财产品下行波动率表2_年份分表（`lh_dc_wealth_downward_volatility_seven_day_basis2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品对应业绩比较基准的下行波动率（基于七日年化收益率计算）指标，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_downward_volatility_seven_day_basis2_2019`、`lh_dc_wealth_downward_volatility_seven_day_basis2_2020`、`lh_dc_wealth_downward_volatility_seven_day_basis2_2021`、`lh_dc_wealth_downward_volatility_seven_day_basis2_2022`、`lh_dc_wealth_downward_volatility_seven_day_basis2_2023`、`lh_dc_wealth_downward_volatility_seven_day_basis2_2024`、`lh_dc_wealth_downward_volatility_seven_day_basis2_2025`、`lh_dc_wealth_downward_volatility_seven_day_basis2_2026`、`lh_dc_wealth_downward_volatility_seven_day_basis2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_down_vol_benchmark_middle` | decimal(28,16) | 近7日业绩比较基准中枢下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `seven_day_down_vol_below_benchmark_upper` | decimal(28,16) | 近7日下行波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 6 | `seven_day_down_vol_below_benchmark_middle` | decimal(28,16) | 近7日下行波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 7 | `seven_day_down_vol_benchmark_middle_dev` | decimal(28,16) | 近7日下行波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 8 | `month_down_vol_benchmark_middle` | decimal(28,16) | 近一个月业绩比较基准中枢下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `month_down_vol_below_benchmark_upper` | decimal(28,16) | 近一个月下行波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 10 | `month_down_vol_below_benchmark_middle` | decimal(28,16) | 近一个月下行波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 11 | `month_down_vol_benchmark_middle_dev` | decimal(28,16) | 近一个月下行波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `quarter_down_vol_benchmark_middle` | decimal(28,16) | 近三个月业绩比较基准中枢下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `quarter_down_vol_below_benchmark_upper` | decimal(28,16) | 近三个月下行波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 14 | `quarter_down_vol_below_benchmark_middle` | decimal(28,16) | 近三个月下行波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 15 | `quarter_down_vol_benchmark_middle_dev` | decimal(28,16) | 近三个月下行波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `half_down_vol_benchmark_middle` | decimal(28,16) | 近六个月业绩比较基准中枢下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `half_down_vol_below_benchmark_upper` | decimal(28,16) | 近六个月下行波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 18 | `half_down_vol_below_benchmark_middle` | decimal(28,16) | 近六个月下行波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 19 | `half_down_vol_benchmark_middle_dev` | decimal(28,16) | 近六个月下行波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 20 | `one_year_down_vol_benchmark_middle` | decimal(28,16) | 近一年业绩比较基准中枢下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 21 | `one_year_down_vol_below_benchmark_upper` | decimal(28,16) | 近一年下行波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 22 | `one_year_down_vol_below_benchmark_middle` | decimal(28,16) | 近一年下行波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 23 | `one_year_down_vol_benchmark_middle_dev` | decimal(28,16) | 近一年下行波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 24 | `two_year_down_vol_benchmark_middle` | decimal(28,16) | 近两年业绩比较基准中枢下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 25 | `two_year_down_vol_below_benchmark_upper` | decimal(28,16) | 近两年下行波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 26 | `two_year_down_vol_below_benchmark_middle` | decimal(28,16) | 近两年下行波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 27 | `two_year_down_vol_benchmark_middle_dev` | decimal(28,16) | 近两年下行波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 28 | `three_year_down_vol_benchmark_middle` | decimal(28,16) | 近三年业绩比较基准中枢下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 29 | `three_year_down_vol_below_benchmark_upper` | decimal(28,16) | 近三年下行波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 30 | `three_year_down_vol_below_benchmark_middle` | decimal(28,16) | 近三年下行波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 31 | `three_year_down_vol_benchmark_middle_dev` | decimal(28,16) | 近三年下行波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 32 | `this_month_down_vol_benchmark_middle` | decimal(28,16) | 本月以来业绩比较基准中枢下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 33 | `this_month_down_vol_below_benchmark_upper` | decimal(28,16) | 本月以来下行波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 34 | `this_month_down_vol_below_benchmark_middle` | decimal(28,16) | 本月以来下行波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 35 | `this_month_down_vol_benchmark_middle_dev` | decimal(28,16) | 本月以来下行波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 36 | `this_quarter_down_vol_benchmark_middle` | decimal(28,16) | 本季以来业绩比较基准中枢下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 37 | `this_quarter_down_vol_below_benchmark_upper` | decimal(28,16) | 本季以来下行波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 38 | `this_quarter_down_vol_below_benchmark_middle` | decimal(28,16) | 本季以来下行波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 39 | `this_quarter_down_vol_benchmark_middle_dev` | decimal(28,16) | 本季以来下行波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 40 | `this_year_down_vol_benchmark_middle` | decimal(28,16) | 今年以来业绩比较基准中枢下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 41 | `this_year_down_vol_below_benchmark_upper` | decimal(28,16) | 今年以来下行波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 42 | `this_year_down_vol_below_benchmark_middle` | decimal(28,16) | 今年以来下行波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 43 | `this_year_down_vol_benchmark_middle_dev` | decimal(28,16) | 今年以来下行波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 44 | `establishment_down_vol_benchmark_middle` | decimal(28,16) | 成立以来业绩比较基准中枢下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 45 | `establishment_down_vol_below_benchmark_upper` | decimal(28,16) | 成立以来下行波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 46 | `establishment_down_vol_below_benchmark_middle` | decimal(28,16) | 成立以来下行波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 47 | `establishment_down_vol_benchmark_middle_dev` | decimal(28,16) | 成立以来下行波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 48 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 49 | `create_time` | datetime | 创建日期 |  |  |  |
| 50 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 204. 理财产品本月以来收益率补充表_年份分表（`lh_dc_wealth_this_month_supplement_return_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的累计收益率、单利年化收益率以及复利年化收益率和对应业绩比较基准的上述指标、是否超基准和偏离度，时间范围：本月以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_this_month_supplement_return_2019`、`lh_dc_wealth_this_month_supplement_return_2020`、`lh_dc_wealth_this_month_supplement_return_2021`、`lh_dc_wealth_this_month_supplement_return_2022`、`lh_dc_wealth_this_month_supplement_return_2023`、`lh_dc_wealth_this_month_supplement_return_2024`、`lh_dc_wealth_this_month_supplement_return_2025`、`lh_dc_wealth_this_month_supplement_return_2026`、`lh_dc_wealth_this_month_supplement_return_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_month_accumulated_return` | decimal(28,16) | 本月以来累计收益率 |  | 数据带%，例如，10代表10% |  |
| 5 | `this_month_accumulated_return_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限累计收益率 |  | 数据带%，例如，10代表10% |  |
| 6 | `this_month_accumulated_return_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限累计收益率 |  | 数据带%，例如，10代表10% |  |
| 7 | `this_month_accumulated_return_below_benchmark_lower` | decimal(28,16) | 本月以来累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `this_month_accumulated_return_benchmark_lower_dev` | decimal(28,16) | 本月以来累计收益率与业绩比较基准下限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 9 | `this_month_accumulated_return_benchmark_upper_dev` | decimal(28,16) | 本月以来累计收益率与业绩比较基准上限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 10 | `this_month_ann_simple_return` | decimal(28,16) | 本月以来年化单利收益率 |  | 数据带%，例如，10代表10% |  |
| 11 | `this_month_ann_simple_return_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限年化单利收益率 |  | 数据带%，例如，10代表10% |  |
| 12 | `this_month_ann_simple_return_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限年化单利收益率 |  | 数据带%，例如，10代表10% |  |
| 13 | `this_month_ann_simple_return_below_benchmark_lower` | decimal(28,16) | 本月以来年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `this_month_ann_simple_return_benchmark_lower_dev` | decimal(28,16) | 本月以来年化单利收益率与业绩比较基准下限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 15 | `this_month_ann_simple_return_benchmark_upper_dev` | decimal(28,16) | 本月以来年化单利收益率与业绩比较基准上限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 16 | `this_month_ann_compound_return` | decimal(28,16) | 本月以来年化复利收益率 |  | 数据带%，例如，10代表10% |  |
| 17 | `this_month_ann_compound_return_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限年化复利收益率 |  | 数据带%，例如，10代表10% |  |
| 18 | `this_month_ann_compound_return_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限年化复利收益率 |  | 数据带%，例如，10代表10% |  |
| 19 | `this_month_ann_compound_return_below_benchmark_lower` | decimal(28,16) | 本月以来年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `this_month_ann_compound_return_benchmark_lower_dev` | decimal(28,16) | 本月以来年化复利收益率与业绩比较基准下限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 21 | `this_month_ann_compound_return_benchmark_upper_dev` | decimal(28,16) | 本月以来年化复利收益率与业绩比较基准上限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 22 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 205. 理财产品本月以来固定费前收益率补充表_年份分表（`lh_dc_wealth_this_month_supplement_before_fixed_fee_return_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的固定费前累计收益率、固定费前单利年化收益率以及复利年化收益率和对应业绩比较基准的上述指标、是否超基准和偏离度，时间范围：本月以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_this_month_supplement_before_fixed_fee_return_2019`、`lh_dc_wealth_this_month_supplement_before_fixed_fee_return_2020`、`lh_dc_wealth_this_month_supplement_before_fixed_fee_return_2021`、`lh_dc_wealth_this_month_supplement_before_fixed_fee_return_2022`、`lh_dc_wealth_this_month_supplement_before_fixed_fee_return_2023`、`lh_dc_wealth_this_month_supplement_before_fixed_fee_return_2024`、`lh_dc_wealth_this_month_supplement_before_fixed_fee_return_2025`、`lh_dc_wealth_this_month_supplement_before_fixed_fee_return_2026`、`lh_dc_wealth_this_month_supplement_before_fixed_fee_return_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_month_bffacc_return` | decimal(28,16) | 本月以来固定费前累计收益率 |  | 数据带%，例如，10代表10% |  |
| 5 | `this_month_accumulated_return_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限累计收益率 |  | 数据带%，例如，10代表10% |  |
| 6 | `this_month_accumulated_return_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限累计收益率 |  | 数据带%，例如，10代表10% |  |
| 7 | `this_month_accumulated_return_below_benchmark_lower` | decimal(28,16) | 本月以来固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `this_month_accumulated_return_benchmark_lower_dev` | decimal(28,16) | 本月以来固定费前累计收益率与业绩比较基准下限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 9 | `this_month_accumulated_return_benchmark_upper_dev` | decimal(28,16) | 本月以来固定费前累计收益率与业绩比较基准上限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 10 | `this_month_bffann_simple_return` | decimal(28,16) | 本月以来固定费前年化单利收益率 |  | 数据带%，例如，10代表10% |  |
| 11 | `this_month_ann_simple_return_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限年化单利收益率 |  | 数据带%，例如，10代表10% |  |
| 12 | `this_month_ann_simple_return_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限年化单利收益率 |  | 数据带%，例如，10代表10% |  |
| 13 | `this_month_ann_simple_return_below_benchmark_lower` | decimal(28,16) | 本月以来固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `this_month_ann_simple_return_benchmark_lower_dev` | decimal(28,16) | 本月以来固定费前年化单利收益率与业绩比较基准下限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 15 | `this_month_ann_simple_return_benchmark_upper_dev` | decimal(28,16) | 本月以来固定费前年化单利收益率与业绩比较基准上限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 16 | `this_month_bffann_compound_return` | decimal(28,16) | 本月以来固定费前年化复利收益率 |  | 数据带%，例如，10代表10% |  |
| 17 | `this_month_ann_compound_return_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限年化复利收益率 |  | 数据带%，例如，10代表10% |  |
| 18 | `this_month_ann_compound_return_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限年化复利收益率 |  | 数据带%，例如，10代表10% |  |
| 19 | `this_month_ann_compound_return_below_benchmark_lower` | decimal(28,16) | 本月以来固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `this_month_ann_compound_return_benchmark_lower_dev` | decimal(28,16) | 本月以来固定费前年化复利收益率与业绩比较基准下限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 21 | `this_month_ann_compound_return_benchmark_upper_dev` | decimal(28,16) | 本月以来固定费前年化复利收益率与业绩比较基准上限的偏离度 |  | 数据带%，例如，10代表10% |  |
| 22 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 206. 理财产品的本月以来风险指标补充表_年份分表（`lh_dc_wealth_this_month_supplement_risk_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的最大回撤、波动率、下行波动率、偏度以及峰度和对应业绩比较基准的上述指标、是否超基准和偏离度，时间范围：本月以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_this_month_supplement_risk_2019`、`lh_dc_wealth_this_month_supplement_risk_2020`、`lh_dc_wealth_this_month_supplement_risk_2021`、`lh_dc_wealth_this_month_supplement_risk_2022`、`lh_dc_wealth_this_month_supplement_risk_2023`、`lh_dc_wealth_this_month_supplement_risk_2024`、`lh_dc_wealth_this_month_supplement_risk_2025`、`lh_dc_wealth_this_month_supplement_risk_2026`、`lh_dc_wealth_this_month_supplement_risk_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_month_max_drawdown` | decimal(28,16) | 本月以来最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `this_month_max_drawdown_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `this_month_max_drawdown_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `this_month_max_drawdown_below_benchmark_lower` | decimal(28,16) | 本月以来最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `this_month_max_drawdown_benchmark_lower_dev` | decimal(28,16) | 本月以来最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `this_month_max_drawdown_benchmark_upper_dev` | decimal(28,16) | 本月以来最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `this_month_volatility` | decimal(28,16) | 本月以来波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `this_month_volatility_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `this_month_volatility_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `this_month_volatility_below_benchmark_lower` | decimal(28,16) | 本月以来波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `this_month_volatility_benchmark_lower_dev` | decimal(28,16) | 本月以来波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 15 | `this_month_volatility_benchmark_upper_dev` | decimal(28,16) | 本月以来波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `this_month_down_vol` | decimal(28,16) | 本月以来下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `this_month_down_vol_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 18 | `this_month_down_vol_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 19 | `this_month_down_vol_below_benchmark_lower` | decimal(28,16) | 本月以来下行波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `this_month_down_vol_benchmark_lower_dev` | decimal(28,16) | 本月以来下行波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 21 | `this_month_down_vol_benchmark_upper_dev` | decimal(28,16) | 本月以来下行波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 22 | `this_month_skewness` | decimal(28,16) | 本月以来偏度 |  | 数据不带%，例如，0.10代表10% |  |
| 23 | `this_month_skewness_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限偏度 |  | 数据不带%，例如，0.10代表10% |  |
| 24 | `this_month_skewness_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限偏度 |  | 数据不带%，例如，0.10代表10% |  |
| 25 | `this_month_skewness_below_benchmark_lower` | decimal(28,16) | 本月以来偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `this_month_skewness_benchmark_lower_dev` | decimal(28,16) | 本月以来偏度与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 27 | `this_month_skewness_benchmark_upper_dev` | decimal(28,16) | 本月以来偏度与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 28 | `this_month_kurtosis` | decimal(28,16) | 本月以来峰度 |  | 数据不带%，例如，0.10代表10% |  |
| 29 | `this_month_kurtosis_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限峰度 |  | 数据不带%，例如，0.10代表10% |  |
| 30 | `this_month_kurtosis_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限峰度 |  | 数据不带%，例如，0.10代表10% |  |
| 31 | `this_month_kurtosis_below_benchmark_lower` | decimal(28,16) | 本月以来峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `this_month_kurtosis_benchmark_lower_dev` | decimal(28,16) | 本月以来峰度与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 33 | `this_month_kurtosis_benchmark_upper_dev` | decimal(28,16) | 本月以来峰度与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 34 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 35 | `create_time` | datetime | 创建日期 |  |  |  |
| 36 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 207. 理财产品本月以来风险调整后收益指标计算表_年份分表（`lh_dc_wealth_this_month_supplement_risk_adjust_return_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的夏普比率、索提诺比率、卡玛比率指标，时间范围：本月以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_this_month_supplement_risk_adjust_return_2019`、`lh_dc_wealth_this_month_supplement_risk_adjust_return_2020`、`lh_dc_wealth_this_month_supplement_risk_adjust_return_2021`、`lh_dc_wealth_this_month_supplement_risk_adjust_return_2022`、`lh_dc_wealth_this_month_supplement_risk_adjust_return_2023`、`lh_dc_wealth_this_month_supplement_risk_adjust_return_2024`、`lh_dc_wealth_this_month_supplement_risk_adjust_return_2025`、`lh_dc_wealth_this_month_supplement_risk_adjust_return_2026`、`lh_dc_wealth_this_month_supplement_risk_adjust_return_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_month_sharpe` | decimal(28,16) | 本月以来夏普比率 |  |  |  |
| 5 | `this_month_sharpe_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限夏普比率 |  |  |  |
| 6 | `this_month_sharpe_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限夏普比率 |  |  |  |
| 7 | `this_month_sharpe_below_benchmark_lower` | decimal(28,16) | 本月以来夏普比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `this_month_sharpe_benchmark_lower_dev` | decimal(28,16) | 本月以来夏普比率与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `this_month_sharpe_benchmark_upper_dev` | decimal(28,16) | 本月以来夏普比率与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `this_month_sortino` | decimal(28,16) | 本月以来索提诺比率 |  |  |  |
| 11 | `this_month_sortino_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限索提诺比率 |  |  |  |
| 12 | `this_month_sortino_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限索提诺比率 |  |  |  |
| 13 | `this_month_sortino_below_benchmark_lower` | decimal(28,16) | 本月以来索提诺比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `this_month_sortino_benchmark_lower_dev` | decimal(28,16) | 本月以来索提诺比率与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `this_month_sortino_benchmark_upper_dev` | decimal(28,16) | 本月以来索提诺比率与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `this_month_calmar` | decimal(28,16) | 本月以来卡玛比率 |  |  |  |
| 17 | `this_month_calmar_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限卡玛比率 |  |  |  |
| 18 | `this_month_calmar_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限卡玛比率 |  |  |  |
| 19 | `this_month_calmar_below_benchmark_lower` | decimal(28,16) | 本月以来卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `this_month_calmar_benchmark_lower_dev` | decimal(28,16) | 本月以来卡玛比率与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `this_month_calmar_benchmark_upper_dev` | decimal(28,16) | 本月以来卡玛比率与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 208. 理财产品跟踪误差计算表1_年份分表（`lh_dc_wealth_tracking_error_seven_day_basis1_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的跟踪误差（基于七日年化收益率计算）指标，时间范围：7日、一个月、一个季度、半年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_tracking_error_seven_day_basis1_2019`、`lh_dc_wealth_tracking_error_seven_day_basis1_2020`、`lh_dc_wealth_tracking_error_seven_day_basis1_2021`、`lh_dc_wealth_tracking_error_seven_day_basis1_2022`、`lh_dc_wealth_tracking_error_seven_day_basis1_2023`、`lh_dc_wealth_tracking_error_seven_day_basis1_2024`、`lh_dc_wealth_tracking_error_seven_day_basis1_2025`、`lh_dc_wealth_tracking_error_seven_day_basis1_2026`、`lh_dc_wealth_tracking_error_seven_day_basis1_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_tracking_error` | decimal(28,16) | 近7日产品跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `seven_day_tracking_error_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限跟踪误差 |  | 数据不带%，例如，0.10代表11% |  |
| 6 | `seven_day_tracking_error_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限跟踪误差 |  | 数据不带%，例如，0.10代表12% |  |
| 7 | `seven_day_tracking_error_below_benchmark_lower` | decimal(28,16) | 近7日跟踪误差是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_tracking_error_benchmark_lower_dev` | decimal(28,16) | 近7日跟踪误差与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表14% |  |
| 9 | `seven_day_tracking_error_benchmark_upper_dev` | decimal(28,16) | 近7日跟踪误差与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表15% |  |
| 10 | `month_tracking_error` | decimal(28,16) | 近一个月产品跟踪误差 |  | 数据不带%，例如，0.10代表16% |  |
| 11 | `month_tracking_error_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限跟踪误差 |  | 数据不带%，例如，0.10代表17% |  |
| 12 | `month_tracking_error_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限跟踪误差 |  | 数据不带%，例如，0.10代表18% |  |
| 13 | `month_tracking_error_below_benchmark_lower` | decimal(28,16) | 近一个月跟踪误差是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `month_tracking_error_benchmark_lower_dev` | decimal(28,16) | 近一个月跟踪误差与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表20% |  |
| 15 | `month_tracking_error_benchmark_upper_dev` | decimal(28,16) | 近一个月跟踪误差与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表21% |  |
| 16 | `quarter_tracking_error` | decimal(28,16) | 近三个月产品跟踪误差 |  | 数据不带%，例如，0.10代表22% |  |
| 17 | `quarter_tracking_error_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限跟踪误差 |  | 数据不带%，例如，0.10代表23% |  |
| 18 | `quarter_tracking_error_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限跟踪误差 |  | 数据不带%，例如，0.10代表24% |  |
| 19 | `quarter_tracking_error_below_benchmark_lower` | decimal(28,16) | 近三个月跟踪误差是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `quarter_tracking_error_benchmark_lower_dev` | decimal(28,16) | 近三个月跟踪误差与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表26% |  |
| 21 | `quarter_tracking_error_benchmark_upper_dev` | decimal(28,16) | 近三个月跟踪误差与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表27% |  |
| 22 | `half_tracking_error` | decimal(28,16) | 近六个月产品跟踪误差 |  | 数据不带%，例如，0.10代表28% |  |
| 23 | `half_tracking_error_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限跟踪误差 |  | 数据不带%，例如，0.10代表29% |  |
| 24 | `half_tracking_error_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限跟踪误差 |  | 数据不带%，例如，0.10代表30% |  |
| 25 | `half_tracking_error_below_benchmark_lower` | decimal(28,16) | 近六个月跟踪误差是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `half_tracking_error_benchmark_lower_dev` | decimal(28,16) | 近六个月跟踪误差与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表32% |  |
| 27 | `half_tracking_error_benchmark_upper_dev` | decimal(28,16) | 近六个月跟踪误差与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表33% |  |
| 28 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 29 | `create_time` | datetime | 创建日期 |  |  |  |
| 30 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 209. 理财产品跟踪误差计算表2_年份分表（`lh_dc_wealth_tracking_error_seven_day_basis2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的跟踪误差（基于七日年化收益率计算）指标，时间范围：一年、两年、三年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_tracking_error_seven_day_basis2_2019`、`lh_dc_wealth_tracking_error_seven_day_basis2_2020`、`lh_dc_wealth_tracking_error_seven_day_basis2_2021`、`lh_dc_wealth_tracking_error_seven_day_basis2_2022`、`lh_dc_wealth_tracking_error_seven_day_basis2_2023`、`lh_dc_wealth_tracking_error_seven_day_basis2_2024`、`lh_dc_wealth_tracking_error_seven_day_basis2_2025`、`lh_dc_wealth_tracking_error_seven_day_basis2_2026`、`lh_dc_wealth_tracking_error_seven_day_basis2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `one_year_tracking_error` | decimal(28,16) | 近一年产品跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `one_year_tracking_error_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `one_year_tracking_error_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `one_year_tracking_error_below_benchmark_lower` | decimal(28,16) | 近一年跟踪误差是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `one_year_tracking_error_benchmark_lower_dev` | decimal(28,16) | 近一年跟踪误差与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `one_year_tracking_error_benchmark_upper_dev` | decimal(28,16) | 近一年跟踪误差与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `two_year_tracking_error` | decimal(28,16) | 近两年产品跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `two_year_tracking_error_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `two_year_tracking_error_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `two_year_tracking_error_below_benchmark_lower` | decimal(28,16) | 近两年跟踪误差是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `two_year_tracking_error_benchmark_lower_dev` | decimal(28,16) | 近两年跟踪误差与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 15 | `two_year_tracking_error_benchmark_upper_dev` | decimal(28,16) | 近两年跟踪误差与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `three_year_tracking_error` | decimal(28,16) | 近三年产品跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `three_year_tracking_error_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 18 | `three_year_tracking_error_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 19 | `three_year_tracking_error_below_benchmark_lower` | decimal(28,16) | 近三年跟踪误差是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `three_year_tracking_error_benchmark_lower_dev` | decimal(28,16) | 近三年跟踪误差与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 21 | `three_year_tracking_error_benchmark_upper_dev` | decimal(28,16) | 近三年跟踪误差与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 22 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 23 | `create_time` | datetime | 创建日期 |  |  |  |
| 24 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 210. 理财产品跟踪误差计算表3_年份分表（`lh_dc_wealth_tracking_error_seven_day_basis3_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的跟踪误差（基于七日年化收益率计算）指标，时间范围：本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_tracking_error_seven_day_basis3_2019`、`lh_dc_wealth_tracking_error_seven_day_basis3_2020`、`lh_dc_wealth_tracking_error_seven_day_basis3_2021`、`lh_dc_wealth_tracking_error_seven_day_basis3_2022`、`lh_dc_wealth_tracking_error_seven_day_basis3_2023`、`lh_dc_wealth_tracking_error_seven_day_basis3_2024`、`lh_dc_wealth_tracking_error_seven_day_basis3_2025`、`lh_dc_wealth_tracking_error_seven_day_basis3_2026`、`lh_dc_wealth_tracking_error_seven_day_basis3_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_month_tracking_error` | decimal(28,16) | 本月以来产品跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `this_month_tracking_error_benchmark_lower` | decimal(28,16) | 本月以来业绩比较基准下限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `this_month_tracking_error_benchmark_upper` | decimal(28,16) | 本月以来业绩比较基准上限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `this_month_tracking_error_below_benchmark_lower` | decimal(28,16) | 本月以来跟踪误差是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `this_month_tracking_error_benchmark_lower_dev` | decimal(28,16) | 本月以来跟踪误差与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `this_month_tracking_error_benchmark_upper_dev` | decimal(28,16) | 本月以来跟踪误差与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `this_quarter_tracking_error` | decimal(28,16) | 本季以来产品跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `this_quarter_tracking_error_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `this_quarter_tracking_error_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `this_quarter_tracking_error_below_benchmark_lower` | decimal(28,16) | 本季以来跟踪误差是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `this_quarter_tracking_error_benchmark_lower_dev` | decimal(28,16) | 本季以来跟踪误差与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 15 | `this_quarter_tracking_error_benchmark_upper_dev` | decimal(28,16) | 本季以来跟踪误差与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `this_year_tracking_error` | decimal(28,16) | 今年以来产品跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `this_year_tracking_error_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 18 | `this_year_tracking_error_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 19 | `this_year_tracking_error_below_benchmark_lower` | decimal(28,16) | 今年以来跟踪误差是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `this_year_tracking_error_benchmark_lower_dev` | decimal(28,16) | 今年以来跟踪误差与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 21 | `this_year_tracking_error_benchmark_upper_dev` | decimal(28,16) | 今年以来跟踪误差与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 22 | `establishment_tracking_error` | decimal(28,16) | 成立以来产品跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 23 | `establishment_tracking_error_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 24 | `establishment_tracking_error_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 25 | `establishment_tracking_error_below_benchmark_lower` | decimal(28,16) | 成立以来跟踪误差是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `establishment_tracking_error_benchmark_lower_dev` | decimal(28,16) | 成立以来跟踪误差与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 27 | `establishment_tracking_error_benchmark_upper_dev` | decimal(28,16) | 成立以来跟踪误差与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 28 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 29 | `create_time` | datetime | 创建日期 |  |  |  |
| 30 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 211. 理财产品单位净值破净比率表1_年份分表（`lh_dc_wealth_net_worth_break_rate1_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品单位净值和累计净值破净比率的指标，时间范围：7日、一个月、一个季度、半年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_net_worth_break_rate1_2019`、`lh_dc_wealth_net_worth_break_rate1_2020`、`lh_dc_wealth_net_worth_break_rate1_2021`、`lh_dc_wealth_net_worth_break_rate1_2022`、`lh_dc_wealth_net_worth_break_rate1_2023`、`lh_dc_wealth_net_worth_break_rate1_2024`、`lh_dc_wealth_net_worth_break_rate1_2025`、`lh_dc_wealth_net_worth_break_rate1_2026`、`lh_dc_wealth_net_worth_break_rate1_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_net_worth_break_rate` | decimal(28,16) | 理财产品的近7日单位净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `seven_day_accumulated_net_break_rate` | decimal(28,16) | 理财产品的近7日累计净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `month_net_worth_break_rate` | decimal(28,16) | 理财产品的近一个月单位净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `month_accumulated_net_break_rate` | decimal(28,16) | 理财产品的近一个月累计净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 8 | `quarter_net_worth_break_rate` | decimal(28,16) | 理财产品的近三个月单位净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `quarter_accumulated_net_break_rate` | decimal(28,16) | 理财产品的近三个月累计净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `half_net_worth_break_rate` | decimal(28,16) | 理财产品的近半年单位净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `half_accumulated_net_break_rate` | decimal(28,16) | 理财产品的近半年累计净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `valid` | tinyint(4) | 是否有效(0无效，1有效) |  |  |  |
| 13 | `create_time` | datetime | 创建日期 |  |  |  |
| 14 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 212. 理财产品单位净值破净比率表2_年份分表（`lh_dc_wealth_net_worth_break_rate2_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品单位净值和累计净值破净比率的指标，时间范围：一年、两年、三年
- **年份分表**：实库按年拆分为 `lh_dc_wealth_net_worth_break_rate2_2019`、`lh_dc_wealth_net_worth_break_rate2_2020`、`lh_dc_wealth_net_worth_break_rate2_2021`、`lh_dc_wealth_net_worth_break_rate2_2022`、`lh_dc_wealth_net_worth_break_rate2_2023`、`lh_dc_wealth_net_worth_break_rate2_2024`、`lh_dc_wealth_net_worth_break_rate2_2025`、`lh_dc_wealth_net_worth_break_rate2_2026`、`lh_dc_wealth_net_worth_break_rate2_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `one_year_net_worth_break_rate` | decimal(28,16) | 理财产品的近一年单位净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `one_year_accumulated_net_break_rate` | decimal(28,16) | 理财产品的近一年累计净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `two_year_net_worth_break_rate` | decimal(28,16) | 理财产品的近两年单位净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `two_year_accumulated_net_break_rate` | decimal(28,16) | 理财产品的近两年累计净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 8 | `three_year_net_worth_break_rate` | decimal(28,16) | 理财产品的近三年单位净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `three_year_accumulated_net_break_rate` | decimal(28,16) | 理财产品的近三年累计净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `valid` | tinyint(4) | 是否有效(0无效，1有效) |  |  |  |
| 11 | `create_time` | datetime | 创建日期 |  |  |  |
| 12 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 213. 理财产品单位净值破净比率表3_年份分表（`lh_dc_wealth_net_worth_break_rate3_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品单位净值和累计净值破净比率的指标，时间范围：本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_net_worth_break_rate3_2019`、`lh_dc_wealth_net_worth_break_rate3_2020`、`lh_dc_wealth_net_worth_break_rate3_2021`、`lh_dc_wealth_net_worth_break_rate3_2022`、`lh_dc_wealth_net_worth_break_rate3_2023`、`lh_dc_wealth_net_worth_break_rate3_2024`、`lh_dc_wealth_net_worth_break_rate3_2025`、`lh_dc_wealth_net_worth_break_rate3_2026`、`lh_dc_wealth_net_worth_break_rate3_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `this_month_net_worth_break_rate` | decimal(28,16) | 理财产品的本月以来单位净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `this_month_accumulated_net_break_rate` | decimal(28,16) | 理财产品的本月以来累计净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `this_quarter_net_worth_break_rate` | decimal(28,16) | 理财产品的本季以来单位净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `this_quarter_accumulated_net_break_rate` | decimal(28,16) | 理财产品的本季以来累计净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 8 | `this_year_net_worth_break_rate` | decimal(28,16) | 理财产品的今年以来单位净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `this_year_accumulated_net_break_rate` | decimal(28,16) | 理财产品的今年以来累计净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `establishment_net_worth_break_rate` | decimal(28,16) | 理财产品的成立以来单位净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `establishment_accumulated_net_break_rate` | decimal(28,16) | 理财产品的成立以来累计净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `valid` | tinyint(4) | 是否有效(0无效，1有效) |  |  |  |
| 13 | `create_time` | datetime | 创建日期 |  |  |  |
| 14 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 214. 理财产品索提诺比率计算表_年份分表（`lh_dc_wealth_sortino_seven_day_basis_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的索提诺比率（基于七日年化收益率计算）指标，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_sortino_seven_day_basis_2019`、`lh_dc_wealth_sortino_seven_day_basis_2020`、`lh_dc_wealth_sortino_seven_day_basis_2021`、`lh_dc_wealth_sortino_seven_day_basis_2022`、`lh_dc_wealth_sortino_seven_day_basis_2023`、`lh_dc_wealth_sortino_seven_day_basis_2024`、`lh_dc_wealth_sortino_seven_day_basis_2025`、`lh_dc_wealth_sortino_seven_day_basis_2026`、`lh_dc_wealth_sortino_seven_day_basis_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `month_sortino` | decimal(28,16) | 近一个月产品索提诺比率 |  |  |  |
| 5 | `month_sortino_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限索提诺比率 |  |  |  |
| 6 | `month_sortino_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限索提诺比率 |  |  |  |
| 7 | `month_sortino_below_benchmark_lower` | decimal(28,16) | 近一个月索提诺比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `month_sortino_benchmark_lower_deviation` | decimal(28,16) | 近一个月索提诺比率与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `month_sortino_benchmark_upper_deviation` | decimal(28,16) | 近一个月索提诺比率与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `quarter_sortino` | decimal(28,16) | 近三个月产品索提诺比率 |  |  |  |
| 11 | `quarter_sortino_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限索提诺比率 |  |  |  |
| 12 | `quarter_sortino_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限索提诺比率 |  |  |  |
| 13 | `quarter_sortino_below_benchmark_lower` | decimal(28,16) | 近三个月索提诺比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `quarter_sortino_benchmark_lower_deviation` | decimal(28,16) | 近三个月索提诺比率与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `quarter_sortino_benchmark_upper_deviation` | decimal(28,16) | 近三个月索提诺比率与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `half_sortino` | decimal(28,16) | 近六个月产品索提诺比率 |  |  |  |
| 17 | `half_sortino_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限索提诺比率 |  |  |  |
| 18 | `half_sortino_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限索提诺比率 |  |  |  |
| 19 | `half_sortino_below_benchmark_lower` | decimal(28,16) | 近六个月索提诺比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `half_sortino_benchmark_lower_deviation` | decimal(28,16) | 近六个月索提诺比率与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `half_sortino_benchmark_upper_deviation` | decimal(28,16) | 近六个月索提诺比率与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `one_year_sortino` | decimal(28,16) | 近一年产品索提诺比率 |  |  |  |
| 23 | `one_year_sortino_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限索提诺比率 |  |  |  |
| 24 | `one_year_sortino_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限索提诺比率 |  |  |  |
| 25 | `one_year_sortino_below_benchmark_lower` | decimal(28,16) | 近一年索提诺比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `one_year_sortino_benchmark_lower_deviation` | decimal(28,16) | 近一年索提诺比率与业绩比较基准下限的偏离度 |  |  |  |
| 27 | `one_year_sortino_benchmark_upper_deviation` | decimal(28,16) | 近一年索提诺比率与业绩比较基准上限的偏离度 |  |  |  |
| 28 | `two_year_sortino` | decimal(28,16) | 近两年产品索提诺比率 |  |  |  |
| 29 | `two_year_sortino_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限索提诺比率 |  |  |  |
| 30 | `two_year_sortino_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限索提诺比率 |  |  |  |
| 31 | `two_year_sortino_below_benchmark_lower` | decimal(28,16) | 近两年索提诺比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `two_year_sortino_benchmark_lower_deviation` | decimal(28,16) | 近两年索提诺比率与业绩比较基准下限的偏离度 |  |  |  |
| 33 | `two_year_sortino_benchmark_upper_deviation` | decimal(28,16) | 近两年索提诺比率与业绩比较基准上限的偏离度 |  |  |  |
| 34 | `three_year_sortino` | decimal(28,16) | 近三年产品索提诺比率 |  |  |  |
| 35 | `three_year_sortino_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限索提诺比率 |  |  |  |
| 36 | `three_year_sortino_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限索提诺比率 |  |  |  |
| 37 | `three_year_sortino_below_benchmark_lower` | decimal(28,16) | 近三年索提诺比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `three_year_sortino_benchmark_lower_deviation` | decimal(28,16) | 近三年索提诺比率与业绩比较基准下限的偏离度 |  |  |  |
| 39 | `three_year_sortino_benchmark_upper_deviation` | decimal(28,16) | 近三年索提诺比率与业绩比较基准上限的偏离度 |  |  |  |
| 40 | `this_quarter_sortino` | decimal(28,16) | 本季以来产品索提诺比率 |  |  |  |
| 41 | `this_quarter_sortino_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限索提诺比率 |  |  |  |
| 42 | `this_quarter_sortino_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限索提诺比率 |  |  |  |
| 43 | `this_quarter_sortino_below_benchmark_lower` | decimal(28,16) | 本季以来索提诺比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `this_quarter_sortino_benchmark_lower_deviation` | decimal(28,16) | 本季以来索提诺比率与业绩比较基准下限的偏离度 |  |  |  |
| 45 | `this_quarter_sortino_benchmark_upper_deviation` | decimal(28,16) | 本季以来索提诺比率与业绩比较基准上限的偏离度 |  |  |  |
| 46 | `this_year_sortino` | decimal(28,16) | 今年以来产品索提诺比率 |  |  |  |
| 47 | `this_year_sortino_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限索提诺比率 |  |  |  |
| 48 | `this_year_sortino_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限索提诺比率 |  |  |  |
| 49 | `this_year_sortino_below_benchmark_lower` | decimal(28,16) | 今年以来索提诺比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_year_sortino_benchmark_lower_deviation` | decimal(28,16) | 今年以来索提诺比率与业绩比较基准下限的偏离度 |  |  |  |
| 51 | `this_year_sortino_benchmark_upper_deviation` | decimal(28,16) | 今年以来索提诺比率与业绩比较基准上限的偏离度 |  |  |  |
| 52 | `establishment_sortino` | decimal(28,16) | 成立以来产品索提诺比率 |  |  |  |
| 53 | `establishment_sortino_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限索提诺比率 |  |  |  |
| 54 | `establishment_sortino_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限索提诺比率 |  |  |  |
| 55 | `establishment_sortino_below_benchmark_lower` | decimal(28,16) | 成立以来索提诺比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `establishment_sortino_benchmark_lower_deviation` | decimal(28,16) | 成立以来索提诺比率与业绩比较基准下限的偏离度 |  |  |  |
| 57 | `establishment_sortino_benchmark_upper_deviation` | decimal(28,16) | 成立以来索提诺比率与业绩比较基准上限的偏离度 |  |  |  |
| 58 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 59 | `create_time` | datetime | 创建日期 |  |  |  |
| 60 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 215. 理财产品夏普比率计算表_年份分表（`lh_dc_wealth_sharpe_seven_day_basis_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的夏普比率（基于七日年化收益率计算）指标，时间范围：7日、一个月、一个季度、半年、一年、两年、三年、本月以来、本季度以来、今年以来、成立以来
- **年份分表**：实库按年拆分为 `lh_dc_wealth_sharpe_seven_day_basis_2019`、`lh_dc_wealth_sharpe_seven_day_basis_2020`、`lh_dc_wealth_sharpe_seven_day_basis_2021`、`lh_dc_wealth_sharpe_seven_day_basis_2022`、`lh_dc_wealth_sharpe_seven_day_basis_2023`、`lh_dc_wealth_sharpe_seven_day_basis_2024`、`lh_dc_wealth_sharpe_seven_day_basis_2025`、`lh_dc_wealth_sharpe_seven_day_basis_2026`、`lh_dc_wealth_sharpe_seven_day_basis_2027`
- **同名副本**：apidata2（7 张年份分表）

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `month_sharpe` | decimal(28,16) | 近一个月产品夏普比率 |  |  |  |
| 5 | `month_sharpe_benchmark_lower` | decimal(28,16) | 近一个月业绩比较基准下限夏普比率 |  |  |  |
| 6 | `month_sharpe_benchmark_upper` | decimal(28,16) | 近一个月业绩比较基准上限夏普比率 |  |  |  |
| 7 | `month_sharpe_below_benchmark_lower` | decimal(28,16) | 近一个月夏普比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `month_sharpe_benchmark_lower_deviation` | decimal(28,16) | 近一个月夏普比率与业绩比较基准下限的偏离度 |  |  |  |
| 9 | `month_sharpe_benchmark_upper_deviation` | decimal(28,16) | 近一个月夏普比率与业绩比较基准上限的偏离度 |  |  |  |
| 10 | `quarter_sharpe` | decimal(28,16) | 近三个月产品夏普比率 |  |  |  |
| 11 | `quarter_sharpe_benchmark_lower` | decimal(28,16) | 近三个月业绩比较基准下限夏普比率 |  |  |  |
| 12 | `quarter_sharpe_benchmark_upper` | decimal(28,16) | 近三个月业绩比较基准上限夏普比率 |  |  |  |
| 13 | `quarter_sharpe_below_benchmark_lower` | decimal(28,16) | 近三个月夏普比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `quarter_sharpe_benchmark_lower_deviation` | decimal(28,16) | 近三个月夏普比率与业绩比较基准下限的偏离度 |  |  |  |
| 15 | `quarter_sharpe_benchmark_upper_deviation` | decimal(28,16) | 近三个月夏普比率与业绩比较基准上限的偏离度 |  |  |  |
| 16 | `half_sharpe` | decimal(28,16) | 近六个月产品夏普比率 |  |  |  |
| 17 | `half_sharpe_benchmark_lower` | decimal(28,16) | 近六个月业绩比较基准下限夏普比率 |  |  |  |
| 18 | `half_sharpe_benchmark_upper` | decimal(28,16) | 近六个月业绩比较基准上限夏普比率 |  |  |  |
| 19 | `half_sharpe_below_benchmark_lower` | decimal(28,16) | 近六个月夏普比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `half_sharpe_benchmark_lower_deviation` | decimal(28,16) | 近六个月夏普比率与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `half_sharpe_benchmark_upper_deviation` | decimal(28,16) | 近六个月夏普比率与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `one_year_sharpe` | decimal(28,16) | 近一年产品夏普比率 |  |  |  |
| 23 | `one_year_sharpe_benchmark_lower` | decimal(28,16) | 近一年业绩比较基准下限夏普比率 |  |  |  |
| 24 | `one_year_sharpe_benchmark_upper` | decimal(28,16) | 近一年业绩比较基准上限夏普比率 |  |  |  |
| 25 | `one_year_sharpe_below_benchmark_lower` | decimal(28,16) | 近一年夏普比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `one_year_sharpe_benchmark_lower_deviation` | decimal(28,16) | 近一年夏普比率与业绩比较基准下限的偏离度 |  |  |  |
| 27 | `one_year_sharpe_benchmark_upper_deviation` | decimal(28,16) | 近一年夏普比率与业绩比较基准上限的偏离度 |  |  |  |
| 28 | `two_year_sharpe` | decimal(28,16) | 近两年产品夏普比率 |  |  |  |
| 29 | `two_year_sharpe_benchmark_lower` | decimal(28,16) | 近两年业绩比较基准下限夏普比率 |  |  |  |
| 30 | `two_year_sharpe_benchmark_upper` | decimal(28,16) | 近两年业绩比较基准上限夏普比率 |  |  |  |
| 31 | `two_year_sharpe_below_benchmark_lower` | decimal(28,16) | 近两年夏普比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `two_year_sharpe_benchmark_lower_deviation` | decimal(28,16) | 近两年夏普比率与业绩比较基准下限的偏离度 |  |  |  |
| 33 | `two_year_sharpe_benchmark_upper_deviation` | decimal(28,16) | 近两年夏普比率与业绩比较基准上限的偏离度 |  |  |  |
| 34 | `three_year_sharpe` | decimal(28,16) | 近三年产品夏普比率 |  |  |  |
| 35 | `three_year_sharpe_benchmark_lower` | decimal(28,16) | 近三年业绩比较基准下限夏普比率 |  |  |  |
| 36 | `three_year_sharpe_benchmark_upper` | decimal(28,16) | 近三年业绩比较基准上限夏普比率 |  |  |  |
| 37 | `three_year_sharpe_below_benchmark_lower` | decimal(28,16) | 近三年夏普比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 38 | `three_year_sharpe_benchmark_lower_deviation` | decimal(28,16) | 近三年夏普比率与业绩比较基准下限的偏离度 |  |  |  |
| 39 | `three_year_sharpe_benchmark_upper_deviation` | decimal(28,16) | 近三年夏普比率与业绩比较基准上限的偏离度 |  |  |  |
| 40 | `this_quarter_sharpe` | decimal(28,16) | 本季以来产品夏普比率 |  |  |  |
| 41 | `this_quarter_sharpe_benchmark_lower` | decimal(28,16) | 本季以来业绩比较基准下限夏普比率 |  |  |  |
| 42 | `this_quarter_sharpe_benchmark_upper` | decimal(28,16) | 本季以来业绩比较基准上限夏普比率 |  |  |  |
| 43 | `this_quarter_sharpe_below_benchmark_lower` | decimal(28,16) | 本季以来夏普比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 44 | `this_quarter_sharpe_benchmark_lower_deviation` | decimal(28,16) | 本季以来夏普比率与业绩比较基准下限的偏离度 |  |  |  |
| 45 | `this_quarter_sharpe_benchmark_upper_deviation` | decimal(28,16) | 本季以来夏普比率与业绩比较基准上限的偏离度 |  |  |  |
| 46 | `this_year_sharpe` | decimal(28,16) | 今年以来产品夏普比率 |  |  |  |
| 47 | `this_year_sharpe_benchmark_lower` | decimal(28,16) | 今年以来业绩比较基准下限夏普比率 |  |  |  |
| 48 | `this_year_sharpe_benchmark_upper` | decimal(28,16) | 今年以来业绩比较基准上限夏普比率 |  |  |  |
| 49 | `this_year_sharpe_below_benchmark_lower` | decimal(28,16) | 今年以来夏普比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 50 | `this_year_sharpe_benchmark_lower_deviation` | decimal(28,16) | 今年以来夏普比率与业绩比较基准下限的偏离度 |  |  |  |
| 51 | `this_year_sharpe_benchmark_upper_deviation` | decimal(28,16) | 今年以来夏普比率与业绩比较基准上限的偏离度 |  |  |  |
| 52 | `establishment_sharpe` | decimal(28,16) | 成立以来产品夏普比率 |  |  |  |
| 53 | `establishment_sharpe_benchmark_lower` | decimal(28,16) | 成立以来业绩比较基准下限夏普比率 |  |  |  |
| 54 | `establishment_sharpe_benchmark_upper` | decimal(28,16) | 成立以来业绩比较基准上限夏普比率 |  |  |  |
| 55 | `establishment_sharpe_below_benchmark_lower` | decimal(28,16) | 成立以来夏普比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `establishment_sharpe_benchmark_lower_deviation` | decimal(28,16) | 成立以来夏普比率与业绩比较基准下限的偏离度 |  |  |  |
| 57 | `establishment_sharpe_benchmark_upper_deviation` | decimal(28,16) | 成立以来夏普比率与业绩比较基准上限的偏离度 |  |  |  |
| 58 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 59 | `create_time` | datetime | 创建日期 |  |  |  |
| 60 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 216. 理财产品近7日指标补充表_年份分表（`lh_dc_wealth_seven_day_supplement_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品的波动率、下行波动率、夏普比率、索提诺比率、卡玛比率和对应业绩比较基准的上述指标、是否超基准和偏离度，时间范围：7日
- **年份分表**：实库按年拆分为 `lh_dc_wealth_seven_day_supplement_2019`、`lh_dc_wealth_seven_day_supplement_2020`、`lh_dc_wealth_seven_day_supplement_2021`、`lh_dc_wealth_seven_day_supplement_2022`、`lh_dc_wealth_seven_day_supplement_2023`、`lh_dc_wealth_seven_day_supplement_2024`、`lh_dc_wealth_seven_day_supplement_2025`、`lh_dc_wealth_seven_day_supplement_2026`、`lh_dc_wealth_seven_day_supplement_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_volatility` | decimal(28,16) | 近7日产品波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 5 | `seven_day_volatility_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 6 | `seven_day_volatility_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `seven_day_volatility_below_benchmark_lower` | decimal(28,16) | 近7日波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 8 | `seven_day_volatility_benchmark_lower_dev` | decimal(28,16) | 近7日波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `seven_day_volatility_benchmark_upper_dev` | decimal(28,16) | 近7日波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `seven_day_down_vol` | decimal(28,16) | 近7日产品下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 11 | `seven_day_down_vol_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 12 | `seven_day_down_vol_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `seven_day_down_vol_below_benchmark_lower` | decimal(28,16) | 近7日下行波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 14 | `seven_day_down_vol_benchmark_lower_dev` | decimal(28,16) | 近7日下行波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 15 | `seven_day_down_vol_benchmark_upper_dev` | decimal(28,16) | 近7日下行波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `seven_day_sharpe` | decimal(28,16) | 近7日产品夏普比率 |  |  |  |
| 17 | `seven_day_sharpe_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限夏普比率 |  |  |  |
| 18 | `seven_day_sharpe_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限夏普比率 |  |  |  |
| 19 | `seven_day_sharpe_below_benchmark_lower` | decimal(28,16) | 近7日夏普比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 20 | `seven_day_sharpe_benchmark_lower_dev` | decimal(28,16) | 近7日夏普比率与业绩比较基准下限的偏离度 |  |  |  |
| 21 | `seven_day_sharpe_benchmark_upper_dev` | decimal(28,16) | 近7日夏普比率与业绩比较基准上限的偏离度 |  |  |  |
| 22 | `seven_day_sortino` | decimal(28,16) | 近7日产品索提诺比率 |  |  |  |
| 23 | `seven_day_sortino_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限索提诺比率 |  |  |  |
| 24 | `seven_day_sortino_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限索提诺比率 |  |  |  |
| 25 | `seven_day_sortino_below_benchmark_lower` | decimal(28,16) | 近7日索提诺比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 26 | `seven_day_sortino_benchmark_lower_dev` | decimal(28,16) | 近7日索提诺比率与业绩比较基准下限的偏离度 |  |  |  |
| 27 | `seven_day_sortino_benchmark_upper_dev` | decimal(28,16) | 近7日索提诺比率与业绩比较基准上限的偏离度 |  |  |  |
| 28 | `seven_day_calmar` | decimal(28,16) | 近7日产品卡玛比率 |  |  |  |
| 29 | `seven_day_calmar_benchmark_lower` | decimal(28,16) | 近7日业绩比较基准下限卡玛比率 |  |  |  |
| 30 | `seven_day_calmar_benchmark_upper` | decimal(28,16) | 近7日业绩比较基准上限卡玛比率 |  |  |  |
| 31 | `seven_day_calmar_below_benchmark_lower` | decimal(28,16) | 近7日卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 32 | `seven_day_calmar_benchmark_lower_dev` | decimal(28,16) | 近7日卡玛比率与业绩比较基准下限的偏离度 |  |  |  |
| 33 | `seven_day_calmar_benchmark_upper_dev` | decimal(28,16) | 近7日卡玛比率与业绩比较基准上限的偏离度 |  |  |  |
| 34 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 35 | `create_time` | datetime | 创建日期 |  |  |  |
| 36 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 217. 理财产品超额收益率表_年份分表（`lh_dc_wealth_excess_return_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准以及市场常用的业绩基准超额收益率指标，时间范围：7日
- **年份分表**：实库按年拆分为 `lh_dc_wealth_excess_return_2019`、`lh_dc_wealth_excess_return_2020`、`lh_dc_wealth_excess_return_2021`、`lh_dc_wealth_excess_return_2022`、`lh_dc_wealth_excess_return_2023`、`lh_dc_wealth_excess_return_2024`、`lh_dc_wealth_excess_return_2025`、`lh_dc_wealth_excess_return_2026`、`lh_dc_wealth_excess_return_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `seven_day_ann_simple_risk_free_return` | decimal(28,16) | 无风险收益率的7日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 5 | `seven_day_ann_simple_return` | decimal(28,17) | 产品的7日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 6 | `seven_day_ann_simple_excess_return` | decimal(28,18) | 产品的7日年化单利超额收益率(%) |  | 数据带%，例如，10代表10% |  |
| 7 | `seven_day_ann_simple_return_benchmark_lower` | decimal(28,19) | 业绩比较基准下限的7日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 8 | `seven_day_ann_simple_return_benchmark_upper` | decimal(28,20) | 业绩比较基准上限的7日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 9 | `seven_day_ann_simple_excess_return_benchmark_lower` | decimal(28,21) | 业绩比较基准下限的7日年化单利超额收益率(%) |  | 数据带%，例如，10代表10% |  |
| 10 | `seven_day_ann_simple_excess_return_benchmark_upper` | decimal(28,22) | 业绩比较基准上限的7日年化单利超额收益率(%) |  | 数据带%，例如，10代表10% |  |
| 11 | `seven_day_ann_simple_return_market` | decimal(28,23) | 市场的7日年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 12 | `seven_day_ann_simple_excess_return_market` | decimal(28,20) | 市场的7日年化单利超额收益率(%) |  | 数据带%，例如，10代表10% |  |
| 13 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 14 | `create_time` | datetime | 创建日期 |  |  |  |
| 15 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 218. 理财产品净值插值表_年份分表（`lh_dc_wealth_interpolate_value_2019-2027`）

- **业务主键**：`sub_id,calculate_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准的净值线性插值计算后的结果。
- **年份分表**：实库按年拆分为 `lh_dc_wealth_interpolate_value_2019`、`lh_dc_wealth_interpolate_value_2020`、`lh_dc_wealth_interpolate_value_2021`、`lh_dc_wealth_interpolate_value_2022`、`lh_dc_wealth_interpolate_value_2023`、`lh_dc_wealth_interpolate_value_2024`、`lh_dc_wealth_interpolate_value_2025`、`lh_dc_wealth_interpolate_value_2026`、`lh_dc_wealth_interpolate_value_2027`

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `interpolate_net_value` | decimal(28,16) | 理财产品的单位净值插值 |  |  |  |
| 5 | `interpolate_accumulated_net_value` | decimal(28,16) | 理财产品的累计净值插值 |  |  |  |
| 6 | `interpolate_net_value_benchmark_lower` | decimal(28,16) | 业绩比较基准下限模拟净值插值 |  |  |  |
| 7 | `interpolate_net_value_benchmark_upper` | decimal(28,16) | 业绩比较基准上限模拟净值插值 |  |  |  |
| 8 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 9 | `create_time` | datetime | 创建日期 |  |  |  |
| 10 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 11 | `disclosed_net_value` | decimal(28,16) | 披露净值，添加于2026-07-22 |  |  | 实库新增 |
| 12 | `disclosed_accumulated_net_value` | decimal(28,16) | 披露累计净值，添加于2026-07-22 |  |  | 实库新增 |

#### 219. 理财产品开放周期指标计算表（`lh_dc_wealth_open_period_index`）

- **业务主键**：`sub_id,	period_start_date,period_end_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准每个投资周期下的收益、风险计算指标。
- **同名副本**：apidata2.lh_dc_wealth_open_period_index

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | varchar(40) | 计算日期 | MUL |  |  |
| 4 | `period_start_date` | date | 投资周期开始日期 |  |  |  |
| 5 | `period_end_date` | date | 投资周期结束日期 |  |  |  |
| 6 | `period_accumulated_return` | decimal(28,16) | 投资周期产品累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 7 | `period_accumulated_return_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 8 | `period_accumulated_return_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限累计收益率（%） |  | 数据带%，例如，10代表10% |  |
| 9 | `period_accumulated_return_below_benchmark_lower` | tinyint(4) | 投资周期累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 10 | `period_accumulated_return_benchmark_lower_deviation` | decimal(28,16) | 投资周期累计收益率与业绩比较基准下限偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 11 | `period_accumulated_return_benchmark_upper_deviation` | decimal(28,16) | 投资周期累计收益率与业绩比较基准上限偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 12 | `period_annualized_simple_return` | decimal(28,16) | 投资周期产品单利年华收益率（%） |  | 数据带%，例如，10代表10% |  |
| 13 | `period_annualized_simple_return_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限单利年华收益率（%） |  | 数据带%，例如，10代表10% |  |
| 14 | `period_annualized_simple_return_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限单利年华收益率（%） |  | 数据带%，例如，10代表10% |  |
| 15 | `period_annualized_simple_return_below_benchmark_lower` | tinyint(4) | 投资周期单利年华收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 16 | `period_annualized_simple_return_benchmark_lower_deviation` | decimal(28,16) | 投资周期单利年华收益率与业绩比较基准下限偏 离度（%） |  | 数据带%，例如，10代表10% |  |
| 17 | `period_annualized_simple_return_benchmark_upper_deviation` | decimal(28,16) | 投资周期单利年华收益率与业绩比较基准上限偏 离度（%） |  | 数据带%，例如，10代表10% |  |
| 18 | `period_annualized_compound_return` | decimal(28,16) | 投资周期产品复利年华收益率（%） |  | 数据带%，例如，10代表10% |  |
| 19 | `period_annualized_compound_return_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限复利年华收益率（%） |  | 数据带%，例如，10代表10% |  |
| 20 | `period_annualized_compound_return_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限复利年华收益率（%） |  | 数据带%，例如，10代表10% |  |
| 21 | `period_annualized_compound_return_below_benchmark_lower` | tinyint(4) | 投资周期复利年华收益率是否低于业绩比较基准下 限 |  | 1.是，0.否 |  |
| 22 | `period_annualized_compound_return_benchmark_lower_deviation` | decimal(28,16) | 投资周期复利年华收益率与业绩比较基准下限 偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 23 | `period_annualized_compound_return_benchmark_upper_deviation` | decimal(28,16) | 投资周期复利年华收益率与业绩比较基准上限 偏离度（%） |  | 数据带%，例如，10代表10% |  |
| 24 | `period_max_drawdown` | decimal(28,16) | 投资周期产品最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 25 | `period_max_drawdown_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 26 | `period_max_drawdown_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 27 | `period_max_drawdown_below_benchmark_lower` | tinyint(4) | 投资周期最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 28 | `period_max_drawdown_benchmark_lower_deviation` | decimal(28,16) | 投资周期最大回撤与业绩比较基准下限偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 29 | `period_max_drawdown_benchmark_upper_deviation` | decimal(28,16) | 投资周期最大回撤与业绩比较基准上限偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 30 | `period_volatility_seven_day_basis` | decimal(28,16) | 投资周期产品波动率（使用近7日内年化收益率） |  | 数据不带%，例如，0.10代表10% |  |
| 31 | `period_volatility_seven_day_basis_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限波动率（使用近7日内年化收益率） |  | 数据不带%，例如，0.10代表10% |  |
| 32 | `period_volatility_seven_day_basis_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限波动率（使用近7日内年化收益率） |  | 数据不带%，例如，0.10代表10% |  |
| 33 | `period_volatility_seven_day_basis_below_benchmark_lower` | tinyint(4) | 投资周期波动率（使用近7日内年化收益率）是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 34 | `period_volatility_seven_day_basis_benchmark_lower_deviation` | decimal(28,16) | 投资周期波动率（使用近7日内年化收益率）与业绩比较基准下限偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 35 | `period_volatility_seven_day_basis_benchmark_upper_deviation` | decimal(28,16) | 投资周期波动率（使用近7日内年化收益率）与业绩比较基准上限偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 36 | `period_downward_volatility_seven_day_basis` | decimal(28,16) | 投资周期产品下行波动率（使用近7日内年化收益率） |  | 数据不带%，例如，0.10代表10% |  |
| 37 | `period_downward_volatility_seven_day_basis_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限下行波动率（使用近7日内年化收益率） |  | 数据不带%，例如，0.10代表10% |  |
| 38 | `period_downward_volatility_seven_day_basis_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限下行波动率（使用近7日内年化收益率） |  | 数据不带%，例如，0.10代表10% |  |
| 39 | `period_downward_volatility_seven_basis_below_benchmark_lower` | tinyint(4) | 投资周期下行波动率（使用近7日内年化收益率）是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 40 | `period_downward_volatility_seven_basis_benchmark_lower_dev` | decimal(28,16) | 投资周期下行波动率（使用近7日内年化收益率）与业绩比较基准下限偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 41 | `period_downward_volatility_seven_basis_benchmark_upper_dev` | decimal(28,16) | 投资周期下行波动率（使用近7日内年化收益率）与业绩比较基准上限偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 42 | `period_sharpe_seven_day_basis` | decimal(28,16) | 投资周期产品夏普比率（使用近7日内年化收益率） |  |  |  |
| 43 | `period_sharpe_seven_day_basis_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限夏普比率（使用近7日内年化收益率） |  |  |  |
| 44 | `period_sharpe_seven_day_basis_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限夏普比率（使用近7日内年化收益率） |  |  |  |
| 45 | `period_sharpe_seven_day_basis_below_benchmark_lower` | tinyint(4) | 投资周期夏普比率（使用近7日内年化收益率）是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 46 | `period_sharpe_seven_day_basis_benchmark_lower_deviation` | decimal(28,16) | 投资周期夏普比率（使用近7日内年化收益率）与业绩比较基准下限偏离度 |  |  |  |
| 47 | `period_sharpe_seven_day_basis_benchmark_upper_deviation` | decimal(28,16) | 投资周期夏普比率（使用近7日内年化收益率）与业绩比较基准上限偏离度 |  |  |  |
| 48 | `period_sortino_seven_day_basis` | decimal(28,16) | 投资周期产品索提诺比率（使用近7日内年化收益率） |  |  |  |
| 49 | `period_sortino_seven_day_basis_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限索提诺比率（使用近7日内年化收益率） |  |  |  |
| 50 | `period_sortino_seven_day_basis_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限索提诺比率（使用近7日内年化收益率） |  |  |  |
| 51 | `period_sortino_seven_day_basis_below_benchmark_lower` | tinyint(4) | 投资周期索提诺比率（使用近7日内年化收益率）是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 52 | `period_sortino_seven_day_basis_benchmark_lower_deviation` | decimal(28,16) | 投资周期索提诺比率（使用近7日内年化收益率）与业绩比较基准下限偏离度 |  |  |  |
| 53 | `period_sortino_seven_day_basis_benchmark_upper_deviation` | decimal(28,16) | 投资周期索提诺比率（使用近7日内年化收益率）与业绩比较基准上限偏离度 |  |  |  |
| 54 | `period_bffacc_return` | decimal(28,16) | 投资周期产品固定费前累计收益率(%) |  | 数据不带%，例如，0.10代表10% |  |
| 55 | `period_bffacc_return_below_benchmark_lower` | tinyint(4) | 投资周期固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 56 | `period_bffacc_return_benchmark_lower_deviation` | decimal(28,16) | 投资周期固定费钱累计收益率与业绩比较基准下限偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 57 | `period_bffann_compound_return_benchmark_upper_deviation` | decimal(28,16) | 投资周期固定费前年化复利收益率与业绩比较基准上限偏离度（%） |  | 数据不带%，例如，0.10代表10% |  |
| 58 | `period_bffacc_return_benchmark_upper_deviation` | decimal(28,16) | 投资周期固定费前累计收益率与业绩比较基准上限偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 59 | `period_bffann_simple_return` | decimal(28,16) | 投资周期产品固定费前年化单利收益率(%) |  | 数据不带%，例如，0.10代表10% |  |
| 60 | `period_bffann_simple_return_below_benchmark_lower` | tinyint(4) | 投资周期固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 61 | `period_bffann_simple_return_benchmark_lower_deviation` | decimal(28,16) | 投资周期固定费前年化单利收益率与业绩比较基准下限偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 62 | `period_bffann_simple_return_benchmark_upper_deviation` | decimal(28,16) | 投资周期固定费前年化单利收益率与业绩比较基准上限偏离度(%) |  | 数据不带%，例如，0.10代表10% |  |
| 63 | `period_bffann_compound_return` | decimal(28,16) | 投资周期产品固定费前年化复利收益率（%） |  | 数据不带%，例如，0.10代表10% |  |
| 64 | `period_bffann_compound_return_below_benchmark_lower` | tinyint(4) | 投资周期固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 65 | `period_bffann_compound_return_benchmark_lower_deviation` | decimal(28,16) | 投资周期固定费前年化复利收益率与业绩比较基准下限偏离度（%） |  | 数据不带%，例如，0.10代表10% |  |
| 66 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 67 | `create_time` | datetime | 创建日期 |  |  |  |
| 68 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 69 | `period_downward_volatility_7day_basis_below_benchmark_low` | decimal(28,16) | 投资周期下行波动率（使用近7日内年化收益率）是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 70 | `period_downward_volatility_7day_basis_benchmark_lower_dev` | decimal(28,16) | 投资周期下行波动率（使用近7日内年化收益率）与业绩比较基准下限偏离度 |  |  |  |
| 71 | `period_downward_volatility_7day_basis_benchmark_upper_dev` | decimal(28,16) | 投资周期下行波动率（使用近7日内年化收益率）与业绩比较基准上限偏离度 |  |  |  |

#### 220. 理财产品开放周期指标计算表2（`lh_dc_wealth_open_period_index2`）

- **业务主键**：`sub_id,	period_start_date,period_end_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准每个投资周期下的峰度、偏度、卡玛比率计算指标。
- **同名副本**：apidata2.lh_dc_wealth_open_period_index2

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `period_start_date` | date | 投资周期开始日期 |  |  |  |
| 4 | `period_end_date` | date | 投资周期结束日期 |  |  |  |
| 5 | `period_skewness` | decimal(28,16) | 投资周期产品偏度 |  |  |  |
| 6 | `period_skewness_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限偏度 |  |  |  |
| 7 | `period_skewness_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限偏度 |  |  |  |
| 8 | `period_skewness_below_benchmark_lower` | decimal(28,16) | 投资周期偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 9 | `period_skewness_benchmark_lower_deviation` | decimal(28,16) | 投资周期偏度与业绩比较基准下限偏离度 |  |  |  |
| 10 | `period_skewness_benchmark_upper_deviation` | decimal(28,16) | 投资周期偏度与业绩比较基准上限偏离度 |  |  |  |
| 11 | `period_kurtosis` | decimal(28,16) | 投资周期产品峰度 |  |  |  |
| 12 | `period_kurtosis_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限峰度 |  |  |  |
| 13 | `period_kurtosis_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限峰度 |  |  |  |
| 14 | `period_kurtosis_below_benchmark_lower` | decimal(28,16) | 投资周期峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 15 | `period_kurtosis_benchmark_lower_deviation` | decimal(28,16) | 投资周期峰度与业绩比较基准下限偏离度 |  |  |  |
| 16 | `period_kurtosis_benchmark_upper_deviation` | decimal(28,16) | 投资周期峰度与业绩比较基准上限偏离度 |  |  |  |
| 17 | `period_calmar` | decimal(28,16) | 投资周期产品卡玛比率 |  |  |  |
| 18 | `period_calmar_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限卡玛比率 |  |  |  |
| 19 | `period_calmar_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限卡玛比率 |  |  |  |
| 20 | `period_calmar_below_benchmark_lower` | decimal(28,16) | 投资周期卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 21 | `period_calmar_benchmark_lower_deviation` | decimal(28,16) | 投资周期卡玛比率与业绩比较基准下限偏离度 |  |  |  |
| 22 | `period_calmar_benchmark_upper_deviation` | decimal(28,16) | 投资周期卡玛比率与业绩比较基准上限偏离度 |  |  |  |
| 23 | `valid` | tinyint(4) | 是否有效(1:有效,0:失效) |  |  |  |
| 24 | `create_time` | datetime | 创建日期 |  |  |  |
| 25 | `update_time` | datetime | 更新日期 | MUL |  |  |
| 26 | `calculate_date` | varchar(40) | 计算日期 | MUL |  | 实库新增 |

#### 221. 理财产品开放周期收益指标计算表（`lh_dc_wealth_open_period_return`）

- **业务主键**：`sub_id,	period_start_date,period_end_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准每个投资周期的收益计算指标。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | varchar(40) | 计算日期 | MUL |  |  |
| 4 | `period_start_date` | date | 投资周期开始日 |  |  |  |
| 5 | `period_end_date` | date | 投资周期结束日 |  |  |  |
| 6 | `period_accumulated_return` | decimal(28,16) | 投资周期累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 7 | `period_accumulated_return_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 8 | `period_accumulated_return_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 9 | `period_accumulated_return_benchmark_middle` | decimal(28,16) | 投资周期业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 10 | `period_accumulated_return_below_benchmark_lower` | decimal(28,16) | 投资周期累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 11 | `period_accumulated_return_below_benchmark_upper` | decimal(28,16) | 投资周期累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 12 | `period_accumulated_return_below_benchmark_middle` | decimal(28,16) | 投资周期累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 13 | `period_accumulated_return_benchmark_lower_dev` | decimal(28,16) | 投资周期累计收益率与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 14 | `period_accumulated_return_benchmark_upper_dev` | decimal(28,16) | 投资周期累计收益率与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 15 | `period_accumulated_return_benchmark_middle_dev` | decimal(28,16) | 投资周期累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `period_ann_simple_return` | decimal(28,16) | 投资周期年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 17 | `period_ann_simple_return_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 18 | `period_ann_simple_return_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 19 | `period_ann_simple_return_benchmark_middle` | decimal(28,16) | 投资周期业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 20 | `period_ann_simple_return_below_benchmark_lower` | decimal(28,16) | 投资周期年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 21 | `period_ann_simple_return_below_benchmark_upper` | decimal(28,16) | 投资周期年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 22 | `period_ann_simple_return_below_benchmark_middle` | decimal(28,16) | 投资周期年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 23 | `period_ann_simple_return_benchmark_lower_dev` | decimal(28,16) | 投资周期年化单利收益率与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 24 | `period_ann_simple_return_benchmark_upper_dev` | decimal(28,16) | 投资周期年化单利收益率与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 25 | `period_ann_simple_return_benchmark_middle_dev` | decimal(28,16) | 投资周期年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 26 | `period_ann_compound_return` | decimal(28,16) | 投资周期年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 27 | `period_ann_compound_return_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 28 | `period_ann_compound_return_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 29 | `period_ann_compound_return_benchmark_middle` | decimal(28,16) | 投资周期业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 30 | `period_ann_compound_return_below_benchmark_lower` | decimal(28,16) | 投资周期年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 31 | `period_ann_compound_return_below_benchmark_upper` | decimal(28,16) | 投资周期年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 32 | `period_ann_compound_return_below_benchmark_middle` | decimal(28,16) | 投资周期年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 33 | `period_ann_compound_return_benchmark_lower_dev` | decimal(28,16) | 投资周期年化复利收益率与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 34 | `period_ann_compound_return_benchmark_upper_dev` | decimal(28,16) | 投资周期年化复利收益率与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 35 | `period_ann_compound_return_benchmark_middle_dev` | decimal(28,16) | 投资周期年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 36 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 37 | `create_time` | datetime | 创建日期 |  |  |  |
| 38 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 222. 理财产品开放周期风险指标计算表（`lh_dc_wealth_open_period_risk`）

- **业务主键**：`sub_id,	period_start_date,period_end_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准每个投资周期的风险计算指标。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | varchar(40) | 计算日期 | MUL |  |  |
| 4 | `period_start_date` | date | 投资周期开始日 |  |  |  |
| 5 | `period_end_date` | date | 投资周期结束日 |  |  |  |
| 6 | `period_max_drawdown` | decimal(28,16) | 投资周期最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `period_max_drawdown_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 8 | `period_max_drawdown_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `period_max_drawdown_benchmark_middle` | decimal(28,16) | 投资周期业绩比较基准中枢最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 10 | `period_max_drawdown_below_benchmark_lower` | decimal(28,16) | 投资周期最大回撤是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 11 | `period_max_drawdown_below_benchmark_upper` | decimal(28,16) | 投资周期最大回撤是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 12 | `period_max_drawdown_below_benchmark_middle` | decimal(28,16) | 投资周期最大回撤是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 13 | `period_max_drawdown_benchmark_lower_dev` | decimal(28,16) | 投资周期最大回撤与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 14 | `period_max_drawdown_benchmark_upper_dev` | decimal(28,16) | 投资周期最大回撤与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 15 | `period_max_drawdown_benchmark_middle_dev` | decimal(28,16) | 投资周期最大回撤与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 16 | `period_volatility_seven_day_basis` | decimal(28,16) | 投资周期波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `period_volatility_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准下限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 18 | `period_volatility_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准上限波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 19 | `period_volatility_benchmark_middle_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准中枢波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 20 | `period_volatility_below_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 21 | `period_volatility_below_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 22 | `period_volatility_below_benchmark_middle_seven_day_basis` | decimal(28,16) | 投资周期波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 23 | `period_volatility_benchmark_lower_dev_seven_day_basis` | decimal(28,16) | 投资周期波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 24 | `period_volatility_benchmark_upper_dev_seven_day_basis` | decimal(28,16) | 投资周期波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 25 | `period_volatility_benchmark_middle_dev_seven_day_basis` | decimal(28,16) | 投资周期波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 26 | `period_down_vol_seven_day_basis` | decimal(28,16) | 投资周期下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 27 | `period_down_vol_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准下限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 28 | `period_down_vol_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准上限下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 29 | `period_down_vol_benchmark_middle_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准中枢下行波动率 |  | 数据不带%，例如，0.10代表10% |  |
| 30 | `period_down_vol_below_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期下行波动率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 31 | `period_down_vol_below_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期下行波动率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 32 | `period_down_vol_below_benchmark_middle_seven_day_basis` | decimal(28,16) | 投资周期下行波动率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 33 | `period_down_vol_benchmark_lower_dev_seven_day_basis` | decimal(28,16) | 投资周期下行波动率与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 34 | `period_down_vol_benchmark_upper_dev_seven_day_basis` | decimal(28,16) | 投资周期下行波动率与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 35 | `period_down_vol_benchmark_middle_dev_seven_day_basis` | decimal(28,16) | 投资周期下行波动率与业绩比较基准中枢的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 36 | `period_skewness_seven_day_basis` | decimal(28,16) | 投资周期偏度 |  |  |  |
| 37 | `period_skewness_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准下限偏度 |  |  |  |
| 38 | `period_skewness_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准上限偏度 |  |  |  |
| 39 | `period_skewness_benchmark_middle_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准中枢偏度 |  |  |  |
| 40 | `period_skewness_below_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期偏度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 41 | `period_skewness_below_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期偏度是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 42 | `period_skewness_below_benchmark_middle_seven_day_basis` | decimal(28,16) | 投资周期偏度是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 43 | `period_skewness_benchmark_lower_dev_seven_day_basis` | decimal(28,16) | 投资周期偏度与业绩比较基准下限的偏离度 |  |  |  |
| 44 | `period_skewness_benchmark_upper_dev_seven_day_basis` | decimal(28,16) | 投资周期偏度与业绩比较基准上限的偏离度 |  |  |  |
| 45 | `period_skewness_benchmark_middle_dev_seven_day_basis` | decimal(28,16) | 投资周期偏度与业绩比较基准中枢的偏离度 |  |  |  |
| 46 | `period_kurtosis_seven_day_basis` | decimal(28,16) | 投资周期峰度 |  |  |  |
| 47 | `period_kurtosis_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准下限峰度 |  |  |  |
| 48 | `period_kurtosis_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准上限峰度 |  |  |  |
| 49 | `period_kurtosis_benchmark_middle_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准中枢峰度 |  |  |  |
| 50 | `period_kurtosis_below_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期峰度是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 51 | `period_kurtosis_below_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期峰度是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 52 | `period_kurtosis_below_benchmark_middle_seven_day_basis` | decimal(28,16) | 投资周期峰度是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 53 | `period_kurtosis_benchmark_lower_dev_seven_day_basis` | decimal(28,16) | 投资周期峰度与业绩比较基准下限的偏离度 |  |  |  |
| 54 | `period_kurtosis_benchmark_upper_dev_seven_day_basis` | decimal(28,16) | 投资周期峰度与业绩比较基准上限的偏离度 |  |  |  |
| 55 | `period_kurtosis_benchmark_middle_dev_seven_day_basis` | decimal(28,16) | 投资周期峰度与业绩比较基准中枢的偏离度 |  |  |  |
| 56 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 57 | `create_time` | datetime | 创建日期 |  |  |  |
| 58 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 223. 理财产品开放周期风险调整后收益指标计算表（`lh_dc_wealth_open_period_risk_adjust_return`）

- **业务主键**：`sub_id,	period_start_date,period_end_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准每个投资周期的风险调整后收益计算指标。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | varchar(40) | 计算日期 | MUL |  |  |
| 4 | `period_start_date` | date | 投资周期开始日 |  |  |  |
| 5 | `period_end_date` | date | 投资周期结束日 |  |  |  |
| 6 | `period_sharpe_seven_day_basis` | decimal(28,16) | 投资周期夏普比率 |  |  |  |
| 7 | `period_sharpe_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准下限夏普比率 |  |  |  |
| 8 | `period_sharpe_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准上限夏普比率 |  |  |  |
| 9 | `period_sharpe_seven_day_basis_below_benchmark_lower` | decimal(28,16) | 投资周期夏普比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 10 | `period_sharpe_seven_day_basis_benchmark_lower_dev` | decimal(28,16) | 投资周期夏普比率与业绩比较基准下限的偏离度 |  |  |  |
| 11 | `period_sharpe_seven_day_basis_benchmark_upper_dev` | decimal(28,16) | 投资周期夏普比率与业绩比较基准上限的偏离度 |  |  |  |
| 12 | `period_sortino_seven_day_basis` | decimal(28,16) | 投资周期索提诺比率 |  |  |  |
| 13 | `period_sortino_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准下限索提诺比率 |  |  |  |
| 14 | `period_sortino_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准上限索提诺比率 |  |  |  |
| 15 | `period_sortino_seven_day_basis_below_benchmark_lower` | decimal(28,16) | 投资周期索提诺比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 16 | `period_sortino_seven_day_basis_benchmark_lower_dev` | decimal(28,16) | 投资周期索提诺比率与业绩比较基准下限的偏离度 |  |  |  |
| 17 | `period_sortino_seven_day_basis_benchmark_upper_dev` | decimal(28,16) | 投资周期索提诺比率与业绩比较基准上限的偏离度 |  |  |  |
| 18 | `period_calmar_seven_day_basis` | decimal(28,16) | 投资周期卡玛比率 |  |  |  |
| 19 | `period_calmar_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准下限卡玛比率 |  |  |  |
| 20 | `period_calmar_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准上限卡玛比率 |  |  |  |
| 21 | `period_calmar_seven_day_basis_below_benchmark_lower` | decimal(28,16) | 投资周期卡玛比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 22 | `period_calmar_seven_day_basis_benchmark_lower_dev` | decimal(28,16) | 投资周期卡玛比率与业绩比较基准下限的偏离度 |  |  |  |
| 23 | `period_calmar_seven_day_basis_benchmark_upper_dev` | decimal(28,16) | 投资周期卡玛比率与业绩比较基准上限的偏离度 |  |  |  |
| 24 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 25 | `create_time` | datetime | 创建日期 |  |  |  |
| 26 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 224. 理财产品开放周期固定费前收益指标计算表（`lh_dc_wealth_open_period_before_fixed_fee_return`）

- **业务主键**：`sub_id,	period_start_date,period_end_date`
- **表说明**：该表用来存储理财产品和对应业绩比较基准每个投资周期的固定费前收益计算指标。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL |  |  |
| 3 | `calculate_date` | varchar(40) | 计算日期 | MUL |  |  |
| 4 | `period_start_date` | date | 投资周期开始日 |  |  |  |
| 5 | `period_end_date` | date | 投资周期结束日 |  |  |  |
| 6 | `period_bffacc_return` | decimal(28,16) | 投资周期固定费前累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 7 | `period_accumulated_return_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 8 | `period_accumulated_return_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 9 | `period_accumulated_return_benchmark_middle` | decimal(28,16) | 投资周期业绩比较基准中枢累计收益率(%) |  | 数据带%，例如，10代表10% |  |
| 10 | `period_bffacc_return_below_benchmark_lower` | decimal(28,16) | 投资周期固定费前累计收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 11 | `period_bffacc_return_below_benchmark_upper` | decimal(28,16) | 投资周期固定费前累计收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 12 | `period_bffacc_return_below_benchmark_middle` | decimal(28,16) | 投资周期固定费前累计收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 13 | `period_bffacc_return_benchmark_lower_dev` | decimal(28,16) | 投资周期固定费前累计收益率与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 14 | `period_bffacc_return_benchmark_upper_dev` | decimal(28,16) | 投资周期固定费前累计收益率与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 15 | `period_bffacc_return_benchmark_middle_dev` | decimal(28,16) | 投资周期固定费前累计收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 16 | `period_bffann_simple_return` | decimal(28,16) | 投资周期固定费前年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 17 | `period_ann_simple_return_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 18 | `period_ann_simple_return_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 19 | `period_ann_simple_return_benchmark_middle` | decimal(28,16) | 投资周期业绩比较基准中枢年化单利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 20 | `period_bffann_simple_return_below_benchmark_lower` | decimal(28,16) | 投资周期固定费前年化单利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 21 | `period_bffann_simple_return_below_benchmark_upper` | decimal(28,16) | 投资周期固定费前年化单利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 22 | `period_bffann_simple_return_below_benchmark_middle` | decimal(28,16) | 投资周期固定费前年化单利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 23 | `period_bffann_simple_return_benchmark_lower_dev` | decimal(28,16) | 投资周期固定费前年化单利收益率与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 24 | `period_bffann_simple_return_benchmark_upper_dev` | decimal(28,16) | 投资周期固定费前年化单利收益率与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 25 | `period_bffann_simple_return_benchmark_middle_dev` | decimal(28,16) | 投资周期固定费前年化单利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 26 | `period_bffann_compound_return` | decimal(28,16) | 投资周期固定费前年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 27 | `period_ann_compound_return_benchmark_lower` | decimal(28,16) | 投资周期业绩比较基准下限年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 28 | `period_ann_compound_return_benchmark_upper` | decimal(28,16) | 投资周期业绩比较基准上限年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 29 | `period_ann_compound_return_benchmark_middle` | decimal(28,16) | 投资周期业绩比较基准中枢年化复利收益率(%) |  | 数据带%，例如，10代表10% |  |
| 30 | `period_bffann_compound_return_below_benchmark_lower` | decimal(28,16) | 投资周期固定费前年化复利收益率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 31 | `period_bffann_compound_return_below_benchmark_upper` | decimal(28,16) | 投资周期固定费前年化复利收益率是否低于业绩比较基准上限 |  | 1.是，0.否 |  |
| 32 | `period_bffann_compound_return_below_benchmark_middle` | decimal(28,16) | 投资周期固定费前年化复利收益率是否低于业绩比较基准中枢 |  | 1.是，0.否 |  |
| 33 | `period_bffann_compound_return_benchmark_lower_dev` | decimal(28,16) | 投资周期固定费前年化复利收益率与业绩比较基准下限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 34 | `period_bffann_compound_return_benchmark_upper_dev` | decimal(28,16) | 投资周期固定费前年化复利收益率与业绩比较基准上限的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 35 | `period_bffann_compound_return_benchmark_middle_dev` | decimal(28,16) | 投资周期固定费前年化复利收益率与业绩比较基准中枢的偏离度(%) |  | 数据带%，例如，10代表10% |  |
| 36 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 37 | `create_time` | datetime | 创建日期 |  |  |  |
| 38 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 225. 理财产品开放周期信息比率指标计算表（`lh_dc_wealth_open_period_information_ratio`）

- **业务主键**：`sub_id,	period_start_date,period_end_date`
- **表说明**：该表用来存储理财产品子产品和对应业绩比较基准每个投资周期的信息比率计算指标。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | varchar(40) | 计算日期 | MUL |  |  |
| 4 | `period_start_date` | date | 投资周期开始日 |  |  |  |
| 5 | `period_end_date` | date | 投资周期结束日 |  |  |  |
| 6 | `period_beta_seven_day_basis` | decimal(28,16) | 投资周期beta |  |  |  |
| 7 | `period_beta_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准下限beta |  |  |  |
| 8 | `period_beta_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准上限beta |  |  |  |
| 9 | `period_beta_seven_day_basis_below_benchmark_lower` | decimal(28,16) | 投资周期beta是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 10 | `period_beta_seven_day_basis_benchmark_lower_dev` | decimal(28,16) | 投资周期beta与业绩比较基准下限的偏离度 |  |  |  |
| 11 | `period_beta_seven_day_basis_benchmark_upper_dev` | decimal(28,16) | 投资周期beta与业绩比较基准上限的偏离度 |  |  |  |
| 12 | `period_alpha_seven_day_basis` | decimal(28,16) | 投资周期詹森指数 |  | 数据不带%，例如，0.10代表10% |  |
| 13 | `period_alpha_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准下限詹森指数 |  | 数据不带%，例如，0.10代表10% |  |
| 14 | `period_alpha_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准上限詹森指数 |  | 数据不带%，例如，0.10代表10% |  |
| 15 | `period_alpha_seven_day_basis_below_benchmark_lower` | decimal(28,16) | 投资周期詹森指数是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 16 | `period_alpha_seven_day_basis_benchmark_lower_dev` | decimal(28,16) | 投资周期詹森指数与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 17 | `period_alpha_seven_day_basis_benchmark_upper_dev` | decimal(28,16) | 投资周期詹森指数与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 18 | `period_tracking_error_seven_day_basis` | decimal(28,16) | 投资周期跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 19 | `period_tracking_error_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准下限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 20 | `period_tracking_error_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准上限跟踪误差 |  | 数据不带%，例如，0.10代表10% |  |
| 21 | `period_tracking_error_seven_day_basis_below_benchmark_lower` | decimal(28,16) | 投资周期跟踪误差是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 22 | `period_tracking_error_seven_day_basis_benchmark_lower_dev` | decimal(28,16) | 投资周期跟踪误差与业绩比较基准下限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 23 | `period_tracking_error_seven_day_basis_benchmark_upper_dev` | decimal(28,16) | 投资周期跟踪误差与业绩比较基准上限的偏离度 |  | 数据不带%，例如，0.10代表10% |  |
| 24 | `period_info_ratio_seven_day_basis` | decimal(28,16) | 投资周期信息比率 |  |  |  |
| 25 | `period_info_ratio_benchmark_lower_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准下限信息比率 |  |  |  |
| 26 | `period_info_ratio_benchmark_upper_seven_day_basis` | decimal(28,16) | 投资周期业绩比较基准上限信息比率 |  |  |  |
| 27 | `period_info_ratio_seven_day_basis_below_benchmark_lower` | decimal(28,16) | 投资周期信息比率是否低于业绩比较基准下限 |  | 1.是，0.否 |  |
| 28 | `period_info_ratio_seven_day_basis_benchmark_lower_dev` | decimal(28,16) | 投资周期信息比率与业绩比较基准下限的偏离度 |  |  |  |
| 29 | `period_info_ratio_seven_day_basis_benchmark_upper_dev` | decimal(28,16) | 投资周期信息比率与业绩比较基准上限的偏离度 |  |  |  |
| 30 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 31 | `create_time` | datetime | 创建日期 |  |  |  |
| 32 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 226. 理财产品开放周期净值破净比率表（`lh_dc_wealth_open_period_net_worth_break_rate`）

- **业务主键**：`sub_id,	period_start_date,period_end_date`
- **表说明**：该表用来存储理财产品子产品每个投资周期单位净值和累计净值破净比率的指标。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | varchar(40) | 计算日期(周期开始日和周期结束日拼接) | MUL |  |  |
| 4 | `period_start_date` | date | 投资周期开始日 |  |  |  |
| 5 | `period_end_date` | date | 投资周期结束日 |  |  |  |
| 6 | `period_net_worth_break_rate` | decimal(28,16) | 理财产品投资周期单位净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `period_accumulated_net_break_rate` | decimal(28,16) | 理财产品投资周期累计净值破净比率 |  | 数据不带%，例如，0.10代表10% |  |
| 8 | `valid` | tinyint(4) | 是否有效(0无效，1有效) |  |  |  |
| 9 | `create_time` | datetime | 创建日期 |  |  |  |
| 10 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 227. 理财产品开放周期战胜业绩比较基准的比例表（`lh_dc_wealth_open_period_overcome_benchmark_ratio`）

- **业务主键**：`sub_id,	period_start_date,period_end_date`
- **表说明**：该表用来存储理财产品子产品每个投资周期收益率战胜对应业绩比较基准的比例指标

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | varchar(40) | 计算日期(周期开始日和周期结束日拼接) | MUL |  |  |
| 4 | `period_start_date` | date | 投资周期开始日 |  |  |  |
| 5 | `period_end_date` | date | 投资周期开始日 |  |  |  |
| 6 | `period_overcome_benchmark_lower_ratio` | decimal(28,16) | 理财产品投资周期收益率战胜业绩比较基准下限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `period_overcome_benchmark_upper_ratio` | decimal(28,16) | 理财产品投资周期收益率战胜业绩比较基准上限的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 8 | `period_overcome_benchmark_middle_ratio` | decimal(28,16) | 理财产品投资周期收益率战胜业绩比较基准中枢的比例 |  | 数据不带%，例如，0.10代表10% |  |
| 9 | `valid` | tinyint(4) | 是否有效(0无效，1有效) |  |  |  |
| 10 | `create_time` | datetime | 创建日期 |  |  |  |
| 11 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 228. 理财产品开放周期理财产品开放周期正收益率表（`lh_dc_wealth_positive_open_period_return`）

- **业务主键**：`sub_id,	period_start_date,period_end_date`
- **表说明**：用来存储理财产品每个开放周期下收益和对应业绩比较基准是否正收益指标

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增id | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 产品id，产品的唯一标识 | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | date | 计算日期 | MUL |  |  |
| 4 | `period_start_date` | date | 投资周期开始日 |  |  |  |
| 5 | `period_end_date` | date | 投资周期结束日 |  |  |  |
| 6 | `period_return_positive` | tinyint(4) | 投资周期收益率是否为正 |  | 1.是，0.否 |  |
| 7 | `period_return_benchmark_lower_positive` | tinyint(4) | 投资周期业绩比较基准下限是否为正 |  | 1.是，0.否 |  |
| 8 | `period_return_benchmark_upper_positive` | tinyint(4) | 投资周期业绩比较基准上限是否为正 |  | 1.是，0.否 |  |
| 9 | `period_return_benchmark_middle_positive` | tinyint(4) | 投资周期业绩比较基准中枢是否为正 |  | 1.是，0.否 |  |
| 10 | `valid` | tinyint(4) | 是否有效(0无效,1有效) |  |  |  |
| 11 | `create_time` | datetime | 创建日期 |  |  |  |
| 12 | `update_time` | datetime | 更新日期 | MUL |  |  |

#### 229. 理财产品开放周期最大回撤时间表（`lh_dc_wealth_open_period_max_drawdown`）

- **业务主键**：`sub_id,	period_start_date,period_end_date`
- **表说明**：该表用来存储理财产品子产品每个投资周期发生的最大回撤、回撤开始日期、回撤结束日期和回撤修复日期。

| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |
|---|---|---|---|---|---|---|
| 1 | `id` | bigint(20) | 自增主键 | PRI |  |  |
| 2 | `sub_id` | varchar(40) | 子产品ID | MUL | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息，并通过筛选main_flag=1获取子份额数据 |  |
| 3 | `calculate_date` | varchar(40) | 计算日期 |  |  |  |
| 4 | `period_start_date` | date | 投资周期开始日期 |  |  |  |
| 5 | `period_end_date` | date | 投资周期结束日期 |  |  |  |
| 6 | `period_max_drawdown` | decimal(28,16) | 投资周期最大回撤 |  | 数据不带%，例如，0.10代表10% |  |
| 7 | `period_max_drawdown_start_date` | date | 投资周期内最大回撤开始日期 |  |  |  |
| 8 | `period_max_drawdown_end_date` | date | 投资周期内最大回撤结束日期 |  |  |  |
| 9 | `period_max_drawdown_fix_date` | date | 投资周期内最大回撤修复日期 |  |  |  |
| 10 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |  |
| 11 | `update_time` | datetime | 更新日期 |  |  |  |
| 12 | `create_time` | datetime | 创建日期 |  |  |  |

---

## 四、其它物理库（副本 / 录入库 / 其它）

### 4.1 `calculation_metric` —— 同名副本

| 主库表 | 副本（calculation_metric） |
|---|---|
| `lh_dc_wealth_compliance_beyond_lower_average_table` | `lh_dc_wealth_compliance_beyond_lower_average_table` |
| `lh_dc_wealth_compliance_beyond_middle_average_table` | `lh_dc_wealth_compliance_beyond_middle_average_table` |
| `lh_dc_wealth_max_drawdown_average_table` | `lh_dc_wealth_max_drawdown_average_table` |
| `lh_dc_wealth_max_drawdown_weighted_average_table` | `lh_dc_wealth_max_drawdown_weighted_average_table` |
| `lh_dc_wealth_negative_yield_table` | `lh_dc_wealth_negative_yield_table` |
| `lh_dc_wealth_volatility_average_table` | `lh_dc_wealth_volatility_average_table` |
| `lh_dc_wealth_volatility_weighted_average_table` | `lh_dc_wealth_volatility_weighted_average_table` |
| `lh_dc_wealth_yield_average_table` | `lh_dc_wealth_yield_average_table` |
| `lh_dc_wealth_yield_beyond_lower_average_table` | `lh_dc_wealth_yield_beyond_lower_average_table` |
| `lh_dc_wealth_yield_beyond_lower_weighted_average_table` | `lh_dc_wealth_yield_beyond_lower_weighted_average_table` |
| `lh_dc_wealth_yield_beyond_middle_average_table` | `lh_dc_wealth_yield_beyond_middle_average_table` |
| `lh_dc_wealth_yield_beyond_middle_weighted_average_table` | `lh_dc_wealth_yield_beyond_middle_weighted_average_table` |
| `lh_dc_wealth_yield_weighted_average_table` | `lh_dc_wealth_yield_weighted_average_table` |
| `lh_dc_wealth_sharpe_average_table` | `lh_dc_wealth_sharpe_average_table` |
| `lh_dc_wealth_sharpe_weighted_average_table` | `lh_dc_wealth_sharpe_weighted_average_table` |
| `lh_dc_wealth_simple_return_ranking_2023-2027` | `lh_dc_wealth_simple_return_ranking_2023`、`lh_dc_wealth_simple_return_ranking_2024` |
| `lh_dc_wealth_max_drawdown_ranking_2023-2027` | `lh_dc_wealth_max_drawdown_ranking_2023`、`lh_dc_wealth_max_drawdown_ranking_2024` |
| `lh_dc_wealth_volatility_ranking_2023-2027` | `lh_dc_wealth_volatility_ranking_2023`、`lh_dc_wealth_volatility_ranking_2024` |
| `lh_dc_wealth_downward_volatility_ranking_2023-2027` | `lh_dc_wealth_downward_volatility_ranking_2023`、`lh_dc_wealth_downward_volatility_ranking_2024` |
| `lh_dc_wealth_sharpe_ranking_2023-2027` | `lh_dc_wealth_sharpe_ranking_2023`、`lh_dc_wealth_sharpe_ranking_2024` |
| `lh_dc_wealth_calmar_ranking_2023-2027` | `lh_dc_wealth_calmar_ranking_2023`、`lh_dc_wealth_calmar_ranking_2024` |
| `lh_dc_wealth_sortino_ranking_2023-2027` | `lh_dc_wealth_sortino_ranking_2023`、`lh_dc_wealth_sortino_ranking_2024` |
| `lh_dc_wealth_information_ratio_ranking_2023-2027` | `lh_dc_wealth_information_ratio_ranking_2024`、`lh_dc_wealth_information_ratio_ranking_2025`、`lh_dc_wealth_information_ratio_ranking_2026`、`lh_dc_wealth_information_ratio_ranking_2027` |
| `lh_dc_wealth_open_period_index_ranking_2023-2027` | `lh_dc_wealth_open_period_index_ranking_2023`、`lh_dc_wealth_open_period_index_ranking_2024` |
| `lh_dc_wealth_qualitative_evaluation_data` | `lh_dc_wealth_qualitative_evaluation_data` |
| `lh_dc_wealth_return_evaluation_data` | `lh_dc_wealth_return_evaluation_data` |
| `lh_dc_wealth_return_evaluation_score1` | `lh_dc_wealth_return_evaluation_score1` |
| `lh_dc_wealth_return_evaluation_score2` | `lh_dc_wealth_return_evaluation_score2` |
| `lh_dc_wealth_return_evaluation_score3` | `lh_dc_wealth_return_evaluation_score3` |
| `lh_dc_wealth_risk_evaluation_data` | `lh_dc_wealth_risk_evaluation_data` |
| `lh_dc_wealth_risk_evaluation_score1` | `lh_dc_wealth_risk_evaluation_score1` |
| `lh_dc_wealth_risk_evaluation_score2` | `lh_dc_wealth_risk_evaluation_score2` |
| `lh_dc_wealth_risk_evaluation_score3` | `lh_dc_wealth_risk_evaluation_score3` |
| `lh_dc_wealth_comprehesive_evaluation_data` | `lh_dc_wealth_comprehesive_evaluation_data` |
| `lh_dc_wealth_comprehesive_evaluation_score1` | `lh_dc_wealth_comprehesive_evaluation_score1` |
| `lh_dc_wealth_comprehesive_evaluation_score2` | `lh_dc_wealth_comprehesive_evaluation_score2` |
| `lh_dc_wealth_comprehesive_evaluation_score3` | `lh_dc_wealth_comprehesive_evaluation_score3` |
| `lh_dc_wealth_sp_evaluation_avg` | `lh_dc_wealth_sp_evaluation_avg` |
| `lh_dc_wealth_sp_evaluation_median` | `lh_dc_wealth_sp_evaluation_median` |
| `lh_dc_wealth_spp_evaluation_avg` | `lh_dc_wealth_spp_evaluation_avg` |
| `lh_dc_wealth_spp_evaluation_median` | `lh_dc_wealth_spp_evaluation_median` |

### 4.2 `apidata2` —— 录入库同名副本

| 主库表 | 副本（apidata2） |
|---|---|
| `lh_dc_wealth_app_ranking_list` | `lh_dc_wealth_app_ranking_list` |
| `lh_dc_wealth_product_risk_adjust` | `lh_dc_wealth_product_risk_adjust` |
| `lh_dc_wealth_classification_official` | `lh_dc_wealth_classification_official` |
| `lh_dc_wealth_annualized_simple_return_2019-2027` | `lh_dc_wealth_annualized_simple_return_2019`、`lh_dc_wealth_annualized_simple_return_2020`、`lh_dc_wealth_annualized_simple_return_2021`、`lh_dc_wealth_annualized_simple_return_2022`、`lh_dc_wealth_annualized_simple_return_2023`、`lh_dc_wealth_annualized_simple_return_2024`、`lh_dc_wealth_annualized_simple_return_2025` |
| `lh_dc_wealth_annualized_compound_return_2019-2027` | `lh_dc_wealth_annualized_compound_return_2019`、`lh_dc_wealth_annualized_compound_return_2020`、`lh_dc_wealth_annualized_compound_return_2021`、`lh_dc_wealth_annualized_compound_return_2022`、`lh_dc_wealth_annualized_compound_return_2023`、`lh_dc_wealth_annualized_compound_return_2024`、`lh_dc_wealth_annualized_compound_return_2025` |
| `lh_dc_wealth_accumulated_return_2019-2027` | `lh_dc_wealth_accumulated_return_2019`、`lh_dc_wealth_accumulated_return_2020`、`lh_dc_wealth_accumulated_return_2021`、`lh_dc_wealth_accumulated_return_2022`、`lh_dc_wealth_accumulated_return_2023`、`lh_dc_wealth_accumulated_return_2024`、`lh_dc_wealth_accumulated_return_2025` |
| `lh_dc_wealth_bff_accumulated_return_2019-2027` | `lh_dc_wealth_bff_accumulated_return_2019`、`lh_dc_wealth_bff_accumulated_return_2020`、`lh_dc_wealth_bff_accumulated_return_2021`、`lh_dc_wealth_bff_accumulated_return_2022`、`lh_dc_wealth_bff_accumulated_return_2023`、`lh_dc_wealth_bff_accumulated_return_2024`、`lh_dc_wealth_bff_accumulated_return_2025` |
| `lh_dc_wealth_bff_annualized_simple_return_2019-2027` | `lh_dc_wealth_bff_annualized_simple_return_2019`、`lh_dc_wealth_bff_annualized_simple_return_2020`、`lh_dc_wealth_bff_annualized_simple_return_2021`、`lh_dc_wealth_bff_annualized_simple_return_2022`、`lh_dc_wealth_bff_annualized_simple_return_2023`、`lh_dc_wealth_bff_annualized_simple_return_2024`、`lh_dc_wealth_bff_annualized_simple_return_2025` |
| `lh_dc_wealth_bff_annualized_compound_return_2019-2027` | `lh_dc_wealth_bff_annualized_compound_return_2019`、`lh_dc_wealth_bff_annualized_compound_return_2020`、`lh_dc_wealth_bff_annualized_compound_return_2021`、`lh_dc_wealth_bff_annualized_compound_return_2022`、`lh_dc_wealth_bff_annualized_compound_return_2023`、`lh_dc_wealth_bff_annualized_compound_return_2024`、`lh_dc_wealth_bff_annualized_compound_return_2025` |
| `lh_dc_wealth_daily_growth_2019-2027` | `lh_dc_wealth_daily_growth_2019`、`lh_dc_wealth_daily_growth_2020`、`lh_dc_wealth_daily_growth_2021`、`lh_dc_wealth_daily_growth_2022`、`lh_dc_wealth_daily_growth_2023`、`lh_dc_wealth_daily_growth_2024`、`lh_dc_wealth_daily_growth_2025` |
| `lh_dc_wealth_max_drawdown_2019-2027` | `lh_dc_wealth_max_drawdown_2019`、`lh_dc_wealth_max_drawdown_2020`、`lh_dc_wealth_max_drawdown_2021`、`lh_dc_wealth_max_drawdown_2022`、`lh_dc_wealth_max_drawdown_2023`、`lh_dc_wealth_max_drawdown_2024`、`lh_dc_wealth_max_drawdown_2025` |
| `lh_dc_wealth_volatility_seven_day_basis_2019-2027` | `lh_dc_wealth_volatility_seven_day_basis_2019`、`lh_dc_wealth_volatility_seven_day_basis_2020`、`lh_dc_wealth_volatility_seven_day_basis_2021`、`lh_dc_wealth_volatility_seven_day_basis_2022`、`lh_dc_wealth_volatility_seven_day_basis_2023`、`lh_dc_wealth_volatility_seven_day_basis_2024`、`lh_dc_wealth_volatility_seven_day_basis_2025` |
| `lh_dc_wealth_calmar1_2019-2027` | `lh_dc_wealth_calmar1_2019`、`lh_dc_wealth_calmar1_2020`、`lh_dc_wealth_calmar1_2021`、`lh_dc_wealth_calmar1_2022`、`lh_dc_wealth_calmar1_2023`、`lh_dc_wealth_calmar1_2024`、`lh_dc_wealth_calmar1_2025` |
| `lh_dc_wealth_calmar2_2019-2027` | `lh_dc_wealth_calmar2_2019`、`lh_dc_wealth_calmar2_2020`、`lh_dc_wealth_calmar2_2021`、`lh_dc_wealth_calmar2_2022`、`lh_dc_wealth_calmar2_2023`、`lh_dc_wealth_calmar2_2024`、`lh_dc_wealth_calmar2_2025` |
| `lh_dc_wealth_calmar3_2019-2027` | `lh_dc_wealth_calmar3_2019`、`lh_dc_wealth_calmar3_2020`、`lh_dc_wealth_calmar3_2021`、`lh_dc_wealth_calmar3_2022`、`lh_dc_wealth_calmar3_2023`、`lh_dc_wealth_calmar3_2024`、`lh_dc_wealth_calmar3_2025` |
| `lh_dc_wealth_kurtosis1_2019-2027` | `lh_dc_wealth_kurtosis1_2019`、`lh_dc_wealth_kurtosis1_2020`、`lh_dc_wealth_kurtosis1_2021`、`lh_dc_wealth_kurtosis1_2022`、`lh_dc_wealth_kurtosis1_2023`、`lh_dc_wealth_kurtosis1_2024`、`lh_dc_wealth_kurtosis1_2025` |
| `lh_dc_wealth_kurtosis2_2019-2027` | `lh_dc_wealth_kurtosis2_2019`、`lh_dc_wealth_kurtosis2_2020`、`lh_dc_wealth_kurtosis2_2021`、`lh_dc_wealth_kurtosis2_2022`、`lh_dc_wealth_kurtosis2_2023`、`lh_dc_wealth_kurtosis2_2024`、`lh_dc_wealth_kurtosis2_2025` |
| `lh_dc_wealth_kurtosis3_2019-2027` | `lh_dc_wealth_kurtosis3_2019`、`lh_dc_wealth_kurtosis3_2020`、`lh_dc_wealth_kurtosis3_2021`、`lh_dc_wealth_kurtosis3_2022`、`lh_dc_wealth_kurtosis3_2023`、`lh_dc_wealth_kurtosis3_2024`、`lh_dc_wealth_kurtosis3_2025` |
| `lh_dc_wealth_skewness1_2019-2027` | `lh_dc_wealth_skewness1_2019`、`lh_dc_wealth_skewness1_2020`、`lh_dc_wealth_skewness1_2021`、`lh_dc_wealth_skewness1_2022`、`lh_dc_wealth_skewness1_2023`、`lh_dc_wealth_skewness1_2024`、`lh_dc_wealth_skewness1_2025` |
| `lh_dc_wealth_skewness2_2019-2027` | `lh_dc_wealth_skewness2_2019`、`lh_dc_wealth_skewness2_2020`、`lh_dc_wealth_skewness2_2021`、`lh_dc_wealth_skewness2_2022`、`lh_dc_wealth_skewness2_2023`、`lh_dc_wealth_skewness2_2024`、`lh_dc_wealth_skewness2_2025` |
| `lh_dc_wealth_skewness3_2019-2027` | `lh_dc_wealth_skewness3_2019`、`lh_dc_wealth_skewness3_2020`、`lh_dc_wealth_skewness3_2021`、`lh_dc_wealth_skewness3_2022`、`lh_dc_wealth_skewness3_2023`、`lh_dc_wealth_skewness3_2024`、`lh_dc_wealth_skewness3_2025` |
| `lh_dc_wealth_downward_volatility_seven_day_basis_2019-2027` | `lh_dc_wealth_downward_volatility_seven_day_basis_2019`、`lh_dc_wealth_downward_volatility_seven_day_basis_2020`、`lh_dc_wealth_downward_volatility_seven_day_basis_2021`、`lh_dc_wealth_downward_volatility_seven_day_basis_2022`、`lh_dc_wealth_downward_volatility_seven_day_basis_2023`、`lh_dc_wealth_downward_volatility_seven_day_basis_2024`、`lh_dc_wealth_downward_volatility_seven_day_basis_2025` |
| `lh_dc_wealth_sortino_seven_day_basis_2019-2027` | `lh_dc_wealth_sortino_seven_day_basis_2019`、`lh_dc_wealth_sortino_seven_day_basis_2020`、`lh_dc_wealth_sortino_seven_day_basis_2021`、`lh_dc_wealth_sortino_seven_day_basis_2022`、`lh_dc_wealth_sortino_seven_day_basis_2023`、`lh_dc_wealth_sortino_seven_day_basis_2024`、`lh_dc_wealth_sortino_seven_day_basis_2025` |
| `lh_dc_wealth_sharpe_seven_day_basis_2019-2027` | `lh_dc_wealth_sharpe_seven_day_basis_2019`、`lh_dc_wealth_sharpe_seven_day_basis_2020`、`lh_dc_wealth_sharpe_seven_day_basis_2021`、`lh_dc_wealth_sharpe_seven_day_basis_2022`、`lh_dc_wealth_sharpe_seven_day_basis_2023`、`lh_dc_wealth_sharpe_seven_day_basis_2024`、`lh_dc_wealth_sharpe_seven_day_basis_2025` |
| `lh_dc_wealth_open_period_index` | `lh_dc_wealth_open_period_index` |
| `lh_dc_wealth_open_period_index2` | `lh_dc_wealth_open_period_index2` |

### 4.3 `lxzp_wm_disclosure_db` / `social_entity_database`

上述两库不含本字典的 229 张业务表。

---

## 五、字典常量表 `lh_dc_wealth_constant_dict`

| 字段名 | 类型 | 中文注释 | 键 |
|---|---|---|---|
| `id` | bigint(20) | 自增id | PRI |
| `dict_value` | varchar(100) | 字典键值 | MUL |
| `parent_id` | varchar(100) | 父级键值 |  |
| `dict_label` | varchar(100) | 字典标签 |  |
| `dict_sort` | int(11) | 字典排序 |  |
| `dict_type` | varchar(100) | 字典类型 | MUL |
| `dict_type_name` | varchar(100) | 字典类型 |  |
| `remark` | varchar(500) | 备注 |  |
| `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |
| `create_time` | datetime | 创建日期 |  |
| `update_time` | datetime | 更新日期 | MUL |

**`dict_type` 实核清单（共 93 类，`valid=1`）**：

| dict_type | 中文名 | 取值数 |
|---|---|---|
| `actual_raising_statement` | 实际募集情况披露说明 | 4 |
| `additional_name_source` | 名称数据来源 | 7 |
| `after_collection_yield_baseline` | 收取后收益率下限 | 4 |
| `arrival_date` | 到账日 | 22 |
| `asset_amount_source` | 规模数据来源 | 8 |
| `attachment_type` | 附件类型 | 87 |
| `bank_classification` | 银行分类（新） | 18 |
| `benchmark_form` | 业绩比较基准形式 | 11 |
| `benchmark_limit` | 业绩参考上下限 | 2 |
| `billing_basis` | 计费基础 | 10 |
| `calc_symbol` | 计算符号 | 5 |
| `calculation_method` | 计算方式 | 2 |
| `change_reason` | 变更原因 | 3 |
| `change_type` | 变更类型 | 3 |
| `consignment_type` | 代销模式 | 3 |
| `convenient` | 便捷性 | 2 |
| `credit_enhancement_form` | 产品增信形式 | 3 |
| `credit_enhancement_org_type` | 产品增信机构类型 | 5 |
| `currency` | 币种 | 14 |
| `customer_type` | 客户限制 | 8 |
| `data_type` | 数据类型 | 7 |
| `dividend_type` | 分红方式 | 4 |
| `exception` | 通用异常 | 3 |
| `fee_type` | 费用类型 | 7 |
| `finance_method` | 底层资产-融资方式 | 2 |
| `financial_statement_type` | 报表类型 | 2 |
| `gender` | 性别 | 3 |
| `good_area` | 擅长区域 | 5 |
| `good_industry` | 擅长行业 | 28 |
| `good_type` | 擅长类型 | 15 |
| `good_variety` | 擅长品种 | 12 |
| `hooked_type` | 挂钩标的类型 | 6 |
| `index_classification` | 指数分类 | 7 |
| `index_type` | 指数类型 | 3 |
| `innovation_type1_id` | 创新案例一级标签字典 | 6 |
| `innovation_type2_id` | 创新案例二级标签字典 | 106 |
| `internal_rating` | 内部评级 | 5 |
| `invest_object` | 投资中间标的 | 8 |
| `investment_cycle_range` | 投资周期 | 8 |
| `investment_style` | 投资风格 | 5 |
| `investment_type` | 投资性质 | 5 |
| `lh_secondary_classification_code_zhaoyin` | 投资性质二级分类(招银) | 12 |
| `lh_secondary_classification_code1` | 投资性质二级分类1 | 18 |
| `major_opinion_remarks` | 重大舆情备注 | 4 |
| `net_disclosure_style` | 净值披露方式 | 7 |
| `net_frequency` | 净值更新频率 | 7 |
| `net_worth_disclosure_form` | 净值披露形式 | 4 |
| `observation_term` | 挂钩标的-观察期 | 2 |
| `official_benchmark_form` | 官方业绩比较基准类型 | 6 |
| `open_ended` | 开放期/封闭期 | 2 |
| `open_type` | 开放类型 | 9 |
| `open_type2` | 开放类型二级 | 21 |
| `oper_pattern` | 运作模式 | 2 |
| `oper_pattern_new` | 运作模式(新) | 4 |
| `org_properties` | 企业性质 | 4 |
| `org_role` | 机构角色 | 10 |
| `org_type` | 机构类型 | 13 |
| `payment_disclosure` | 兑付情况披露说明 | 5 |
| `payment_remark` | 兑付数据备注 | 3 |
| `payment_type` | 兑付类型 | 4 |
| `period_type_sale_platform` | 期限类型 | 7 |
| `primary_asset_classify` | 一级资产分类 | 14 |
| `primary_asset_classify_val` | 一级资产分类(估值方法) | 10 |
| `pro_type` | 产品类型 | 3 |
| `product_and_period_type` | 产品期限类型 | 19 |
| `product_revenue_type` | 产品收益类型 | 3 |
| `product_status` | 产品状态 | 5 |
| `product_strategy` | 产品策略 | 195 |
| `product_type` | 榜单类型 | 3 |
| `quaternary_asset_classify` | 四级资产分类 | 42 |
| `raising_type` | 募集方式 | 2 |
| `rating_agency` | 评级机构 | 8 |
| `rating_level` | 信用等级 | 20 |
| `realized_gain` | 实现收益 | 3 |
| `reasonable` | 合理性 | 2 |
| `related_role` | 关联方角色 | 2 |
| `risk_level` | 风险级别 | 3 |
| `risk_management_info` | 风险管理体系建设情况 | 2 |
| `risk_status_std` | 风险类型 | 3 |
| `sales_channel` | 销售渠道 | 4 |
| `secondary_asset_classify` | 二级资产分类 | 32 |
| `secondary_asset_classify_val` | 二级资产分类(估值方法) | 59 |
| `source_type` | 来源类型 | 2 |
| `struct_type` | 结构产品类型 | 36 |
| `subscription_calculation_method` | 计算方式 | 4 |
| `subscription_frequency_unit` | 申购频率 | 5 |
| `subscription_period_unit` | 每次申购期限单位 | 2 |
| `tag_code` | 产品标签 | 14 |
| `tag_code_share` | 份额标签 | 8 |
| `tertiary_asset_classify` | 三级资产分类 | 55 |
| `topic_classification_code_zhaoyin` | 其他专题维度(招银) | 3 |
| `valuation_method` | 估值方法 | 3 |
| `zp_index` | 理财指数 | 5 |

---

## 六、连库实核差异清单

共 **41** 张表的实库字段与源 xlsx 存在差异：「实库新增」＝实库有而 xlsx 未列；「xlsx多余」＝xlsx 列而实库无。

| 表名 | 实库新增字段 | xlsx 多余字段 |
|---|---|---|
| `lh_dc_wealth_app_shelf_label_data` | `spider_order`, `shelf_yield_type_std`, `sale_status_std`, `app_product_id` | — |
| `lh_dc_wealth_app_shelf_label_source` | `main_flag`, `shelf_type`, `shelf_label_id` | — |
| `lh_dc_wealth_app_daily_product_data` | `is_hot`, `highlight`, `app_label` | — |
| `lh_dc_wealth_performance_benchmark` | `yield` | — |
| `lh_dc_wealth_benchmark_floating` | `execution_date` | — |
| `lh_dc_wealth_product_investment_scope` | `equity_and_derivative_asset_min`, `equity_and_derivative_asset_max`, `fixed_income_and_derivative_asset_min`, `fixed_income_and_derivative_asset_max`, `other_equity_and_other_derivative_asset_min`, `other_equity_and_other_derivative_asset_max` | — |
| `lh_dc_wealth_product_investment_scope_his` | `equity_and_derivative_asset_min`, `equity_and_derivative_asset_max`, `fixed_income_and_derivative_asset_min`, `fixed_income_and_derivative_asset_max`, `other_equity_and_other_derivative_asset_min`, `other_equity_and_other_derivative_asset_max` | — |
| `lh_dc_wealth_asset_direct_details` | `end_date` | — |
| `lh_dc_wealth_asset_details` | `end_date` | — |
| `lh_dc_wealth_asset_direct_prop` | `end_date` | — |
| `lh_dc_wealth_asset_penetrating_prop` | `end_date` | — |
| `lh_dc_wealth_asset_details_non` | `end_date` | — |
| `lh_dc_wealth_inv_related_issue` | `end_date` | — |
| `lh_dc_wealth_inv_related_underwriting` | `end_date` | — |
| `lh_dc_wealth_inv_related_other` | `end_date` | — |
| `lh_dc_wealth_leverage_ratio` | `end_date` | — |
| `lh_dc_wealth_chinawealth_product` | `benchmark_original` | — |
| `lh_dc_wealth_product_amount_total` | `end_date` | — |
| `lh_dc_wealth_org_income_statement` | `valid` | `vald` |
| `lh_dc_wealth_underlying_attachment` | `publish_date`, `crawl_date` | — |
| `lh_dc_wealth_zp_index` | `is_display` | — |
| `lh_dc_wealth_qualitative_evaluation_data` | `risk_etl_valid`, `risk_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_return_evaluation_data` | `income_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_return_evaluation_score1` | `income_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_return_evaluation_score2` | `income_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_return_evaluation_score3` | `income_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_risk_evaluation_data` | `risk_etl_valid`, `risk_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_risk_evaluation_score1` | `risk_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_risk_evaluation_score2` | `risk_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_risk_evaluation_score3` | `risk_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_comprehesive_evaluation_data` | `synthesis_etl_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_comprehesive_evaluation_score1` | `synthesis_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_comprehesive_evaluation_score2` | `synthesis_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_comprehesive_evaluation_score3` | `synthesis_valid`, `income_etl_valid` | — |
| `lh_dc_wealth_sp_evaluation_avg` | `synthesis_valid`, `income_etl_valid`, `risk_valid`, `income_valid` | — |
| `lh_dc_wealth_sp_evaluation_median` | `synthesis_valid`, `income_etl_valid`, `risk_valid`, `income_valid` | — |
| `lh_dc_wealth_spp_evaluation_avg` | `synthesis_valid`, `income_etl_valid`, `risk_valid`, `income_valid` | — |
| `lh_dc_wealth_spp_evaluation_median` | `synthesis_valid`, `income_etl_valid`, `risk_valid`, `income_valid` | — |
| `lh_dc_wealth_bff_annualized_compound_return_2019-2027` | `seven_day_before_fixed_fee_annualized_compound_return` | — |
| `lh_dc_wealth_interpolate_value_2019-2027` | `disclosed_net_value`, `disclosed_accumulated_net_value` | — |
| `lh_dc_wealth_open_period_index2` | `calculate_date` | — |

---

> 本字典由连库实核 + 源 xlsx 自动生成；结构口径以实库为准。