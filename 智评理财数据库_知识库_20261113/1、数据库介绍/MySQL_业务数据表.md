# 联信智评 - 业务数据表指南

> 核心业务表清单 + 业务关系 + 场景速查
> 供 AI 在回答业务问题时快速定位数据源
> **版本**：v1.4
> **创建日期**：2026-06-26
> **最后更新**：2026-08-21
> **v1.4** - 真实库核验修正：`lh_dc_wealth_product_net_worth_history_2019~2027` 按 MySQL_表清单.md / 其他_字典.md 归属"其他"库、真实库为按年单表（详见伴生 [MySQL_业务数据表_历史变更.md](MySQL_业务数据表_历史变更.md)）
> **v1.3** - 表名与字典全面对齐：修正 25 处不一致表名 + 17 处数据库归属标注，详见文末修订历史
> **v1.2** - 表名与字典对齐：修正 5 处不一致表名（asset_direct_details / performance_benchmark / benchmark_numeric / inv_manager_basic_info / product_manager_relation）
> **v1.1** - 新增字段命名约定、层面标识、main_flag 排序说明（参考 [数据提取规范.md](../2、业务数据导出/数据提取规范.md)）

---

## 1. 核心业务表清单（高频使用）

### 1.1 产品域

| 表名 | 中文名 | 数据库 | 用途 | 关键字段 |
|------|--------|--------|------|----------|
| `lh_dc_wealth_product` | 母产品基本信息表 | 基础数据库 | 母产品维度基本信息 | product_id, product_code, product_name |
| `lh_dc_wealth_sub_product` | 子产品基本信息表 | 基础数据库 | 子产品（份额）信息 | product_id, sub_id, sale_code |
| `lh_dc_wealth_product_wide_table` | 母产品信息宽表 | 基础数据库 | 母产品常用信息汇总（推荐） | 包含 product + 基础属性 |
| `lh_dc_wealth_sub_product_wide_table` | 子产品信息宽表 | 基础数据库 | 子产品常用信息汇总 | 包含 sub + 基础属性 |
| `lh_dc_wealth_chinawealth_product` | 理财网产品基本信息表 | 基础数据库 | 中国理财网披露的产品信息 | product_code |

### 1.2 业绩域

| 表名 | 中文名 | 数据库 | 用途 |
|------|--------|--------|------|
| `lh_dc_wealth_performance_benchmark` | 产品当前业绩比较基准表 | 基础数据库 | 当前业绩比较基准（原表名 lh_dc_wealth_performance_benchmark 已更正） |
| `lh_dc_wealth_benchmark_numeric` | 数值型业绩比较基准历史数据表 | 基础数据库 | 历史业绩比较基准（原表名 lh_dc_wealth_benchmark_numeric 已更正） |
| `lh_dc_wealth_benchmark_index` | 指数型业绩比较基准历史数据表 | 基础数据库 | 指数型业绩比较基准（原表名 lh_dc_wealth_benchmark_index 已更正） |
| `lh_dc_wealth_benchmark_summary` | 业绩比较基准汇总表 | 基础数据库 | 子产品维度全部业绩比较基准历史（生效/结束日期、类型、下限/中枢/上限、公式） |
| `lh_dc_wealth_initial_net_worth` | 产品初始净值表 | 基础数据库 | 产品初始净值（原表名 lh_dc_wealth_initial_net_worth 已更正） |
| `lh_dc_wealth_product_net_worth_history_2019~2027` | 产品历史净值表_年份分表 | 其他 | 历史净值（按年分表；2026-08-21 修正：按 MySQL_表清单.md/其他_字典.md 归属"其他"库，真实库为按年单表） |
| `lh_dc_wealth_product_disclosure_style` | 产品净值披露形式表 | 基础数据库 | 净值披露规则（原表名 lh_dc_wealth_product_disclosure_style 已更正） |

### 1.3 资产域（底层资产）

| 表名 | 中文名 | 数据库 | 用途 |
|------|--------|--------|------|
| `lh_dc_wealth_asset_direct_details` | 前十大底层资产（直接投资）表 | 基础数据库 | 直接投资前十大（原表名 lh_dc_wealth_asset_direct_details 已更正） |
| `lh_dc_wealth_asset_details` | 前十大底层资产（穿透投资）表 | 基础数据库 | 穿透后前十大（原表名 lh_dc_wealth_asset_details 已更正） |
| `lh_dc_wealth_asset_direct_prop` | 底层投资组合占比（直接投资）表 | 基础数据库 | 直接投资组合（原表名 lh_dc_wealth_asset_direct_prop 已更正） |
| `lh_dc_wealth_asset_penetrating_prop` | 底层投资组合占比（穿透投资）表 | 基础数据库 | 穿透后组合（原表名 lh_dc_wealth_asset_penetrating_prop 已更正） |
| `lh_dc_wealth_asset_details_non` | 非标资产投资记录表 | 基础数据库 | 非标资产明细（原表名 lh_dc_wealth_asset_details_non 已更正） |
| `lh_dc_wealth_inv_related_underwriting` | 投资关联方承销证券情况表 | 基础数据库 | 关联方承销（原表名 lh_dc_wealth_inv_related_underwriting 已更正） |
| `lh_dc_wealth_inv_related_issue` | 投资关联方发行证券情况表 | 基础数据库 | 关联方发行（原表名 lh_dc_wealth_inv_related_issue 已更正） |
| `lh_dc_wealth_inv_related_other` | 其他重大关联交易表 | 基础数据库 | 其他关联交易（原表名 lh_dc_wealth_inv_related_other 已更正） |

### 1.4 投资域

| 表名 | 中文名 | 数据库 | 用途 |
|------|--------|--------|------|
| `lh_dc_wealth_product_investment_scope` | 产品当前投资范围表 | 基础数据库 | 当前投资范围（原表名 lh_dc_wealth_product_investment_scope 已更正） |
| `lh_dc_wealth_product_investment_scope_his` | 产品历史投资范围表 | 基础数据库 | 历史投资范围（原表名 lh_dc_wealth_product_investment_scope_his 已更正） |
| `lh_cal_wealth_classification` | 当前投资性质分类表 | 基础数据库 | 投资性质（标准/非标）（原表名 lh_dc_wealth_current_invest_property 已更正） |
| `lh_cal_wealth_classification_history` | 历史投资性质分类表 | 基础数据库 | 历史投资性质（原表名 lh_dc_wealth_history_invest_property 已更正） |
| `lh_dc_wealth_classification_official` | 当前投资分类（监管规则）表 | 基础数据库 | 监管分类（原表名 lh_dc_wealth_current_invest_category 已更正） |
| `lh_dc_wealth_classification_official_history` | 历史投资分类（监管规则）表 | 基础数据库 | 历史监管分类（原表名 lh_dc_wealth_history_invest_category 已更正） |
| `lh_dc_wealth_leverage_ratio` | 产品运作杠杆表 | 基础数据库 | 杠杆水平（原表名 lh_dc_wealth_leverage_ratio 已更正） |
| `lh_dc_wealth_product_strategy` | 母产品投资策略表 | 基础文件数据库 | 投资策略 |

### 1.5 费率和规则域

| 表名 | 中文名 | 数据库 | 用途 |
|------|--------|--------|------|
| `lh_dc_wealth_commision_charge` | 产品固定费率表 | 基础数据库 | 固定费率（含历史） |
| `lh_dc_wealth_progressive_commission_charge` | 产品累进费率表 | 基础数据库 | 累进费率 |
| `lh_dc_wealth_floating_commision_charge` | 产品浮动管理费率表 | 基础数据库 | 浮动管理费（数据库实际拼写为 commision，详见基础数据库_字典.md 拼写说明） |
| `lh_dc_wealth_purchase` | 产品购买规则表 | 基础数据库 | 购买规则 |
| `lh_dc_wealth_redemption` | 产品赎回规则表 | 基础数据库 | 赎回规则 |
| `lh_dc_wealth_redemption_date` | 产品分批赎回规则表 | 基础数据库 | 分批赎回 |
| `lh_dc_wealth_product_open_date` | 产品开放日期信息表 | 基础数据库 | 申购/赎回日期 |

### 1.6 机构域

| 表名 | 中文名 | 数据库 | 用途 |
|------|--------|--------|------|
| `lh_dc_wealth_org` | 机构基本信息表 | 基础文件数据库 | 理财公司/银行基本信息 |
| `lh_dc_wealth_org_balance_sheet` | 机构资产负债表 | 基础文件数据库 | 财务数据 |
| `lh_dc_wealth_org_income_statement` | 机构利润表 | 基础文件数据库 | 财务数据 |
| `lh_dc_wealth_org_cash_flow_statement` | 机构现金流量表 | 基础文件数据库 | 财务数据 |
| `lh_dc_wealth_org_finance_indicators` | 机构财务指标表 | 基础文件数据库 | 财务指标 |
| `lh_dc_wealth_org_custody_indicators` | 机构理财业务指标表 | 基础文件数据库 | 理财业务指标（原表名 lh_dc_wealth_org_custody_indicators 已更正） |
| `lh_dc_wealth_org_financial_issue` | 机构理财发行情况表 | 基础文件数据库 | 发行统计（原表名 lh_dc_wealth_org_financial_issue 已更正） |
| `lh_dc_wealth_org_financial_existence` | 机构理财存续情况表 | 基础文件数据库 | 存续统计（原表名 lh_dc_wealth_org_financial_existence 已更正） |
| `lh_dc_wealth_org_financial_invest_asset_direct` | 机构理财投资情况(直接投资)表 | 基础文件数据库 | 直接投资（原表名 lh_dc_wealth_org_financial_invest_asset_direct 已更正） |
| `lh_dc_wealth_org_financial_invest_asset` | 机构理财投资情况(穿透底层)表 | 基础文件数据库 | 穿透投资（原表名 lh_dc_wealth_org_financial_invest_asset 已更正） |

### 1.7 销售域

| 表名 | 中文名 | 数据库 | 用途 |
|------|--------|--------|------|
| `lh_dc_wealth_affiliate_agencies` | 产品代销机构信息表 | 基础数据库 | 代销关系 |
| `lh_dc_wealth_chinawealth_affiliate_agencies` | 理财网产品代销机构信息表 | 基础数据库 | 母产品维度的代销 |
| `lh_dc_wealth_contract_agency` | 发行机构签约代销机构表 | 基础数据库 | 签约关系 |
| `lh_dc_wealth_product_risk_adjust` | 代销机构风险等级调整表 | 基础数据库 | 风险等级调整 |

### 1.8 产品系列域

| 表名 | 中文名 | 数据库 | 用途 |
|------|--------|--------|------|
| `lh_dc_wealth_product_series` | 理财产品所属系列信息表 | 基础数据库 | 产品系列 |
| `lh_dc_wealth_series` | 理财公司产品系列信息表 | 基础数据库 | 发行机构系列 |
| `lh_dc_wealth_sub_series` | 理财公司产品子系列（二级系列）信息表 | 基础数据库 | 子系列 |
| `lh_dc_wealth_product_series_relation` | 理财产品与系列信息表 | 基础数据库 | 产品-系列关联 |

### 1.9 字典与常量

| 表名 | 中文名 | 数据库 | 用途 |
|------|--------|--------|------|
| `lh_dc_wealth_constant_dict` | 字典常量表 | 基础数据库 | 所有数字字典的中文含义 |
| `lh_wealth_area` | 区域编码表 | 基础数据库 | 省市区编码（原表名 lh_wealth_area 已更正） |
| `lh_dc_wealth_exchange_rate` | 汇率信息表 | 基础数据库 | 汇率 |

### 1.10 标签与识别

| 表名 | 中文名 | 数据库 | 用途 |
|------|--------|--------|------|
| `lh_dc_wealth_code_change_history` | 母产品登记编码变更记录表 | 基础数据库 | 编码变更历史（原表名 lh_dc_wealth_code_change_history 已更正） |
| `lh_dc_wealth_inner_code_change_history` | 子产品销售代码变更记录表 | 基础数据库 | 代码变更历史 |
| `lh_dc_wealth_tag_product_code` | 母产品维度标签表 | 特色数据库 | 产品标签（原表名 lh_dc_wealth_tag_product_code 已更正） |
| `lh_dc_wealth_tag_sale_code` | 子产品维度标签表 | 特色数据库 | 产品标签（原表名 lh_dc_wealth_tag_sale_code 已更正） |
| `lh_dc_wealth_innovation_case` | 创新案例数据表 | 特色数据库 | 创新案例 |

### 1.11 投资经理

| 表名 | 中文名 | 数据库 | 用途 |
|------|--------|--------|------|
| `lh_dc_wealth_inv_manager_basic_info` | 投资经理基本信息表 | 基础文件数据库 | 投资经理信息（原表名 lh_dc_wealth_inv_manager_basic_info 已更正） |
| `lh_dc_wealth_product_manager_relation` | 理财产品与投资经理关联关系表 | 基础文件数据库 | 产品-经理关联（原表名 lh_dc_wealth_product_invest_manager 已更正） |

### 1.12 评估与延期

| 表名 | 中文名 | 数据库 | 用途 |
|------|--------|--------|------|
| `lh_dc_wealth_product_extension` | 产品延期情况表 | 基础文件数据库 | 延期信息 |
| `lh_dc_wealth_product_amount_total` | 母产品维度存续期情况表 | 基础文件数据库 | 母产品存续期（原表名 lh_dc_wealth_product_amount_total 已更正） |
| `lh_dc_wealth_product_amount` | 子产品维度存续期情况表 | 基础文件数据库 | 子产品存续期（原表名 lh_dc_wealth_product_amount 已更正） |
| `lh_dc_wealth_payment_history` | 披露兑付情况表 | 基础数据库 | 兑付记录（原表名 lh_dc_wealth_payment_history 已更正） |
| `lh_dc_wealth_payment_summary` | 兑付情况汇总表 | 基础数据库 | 兑付汇总（原表名 lh_dc_wealth_payment_summary 已更正） |
| `lh_dc_wealth_capital_guard` | 理财产品资金站岗信息表 | 基础文件数据库 | 资金站岗（原表名 lh_dc_wealth_capital_guard 已更正） |

---

## 2. 业务关系 ER 图

```mermaid
erDiagram
    lh_dc_wealth_org ||--o{ lh_dc_wealth_product : "发行"
    lh_dc_wealth_org ||--o{ lh_dc_wealth_affiliate_agencies : "代销"
    lh_dc_wealth_product ||--o{ lh_dc_wealth_sub_product : "包含子份额"
    lh_dc_wealth_sub_product ||--o{ lh_dc_wealth_affiliate_agencies : "代销"
    lh_dc_wealth_sub_product ||--|| lh_dc_wealth_commision_charge : "费率"
    lh_dc_wealth_sub_product ||--|| lh_dc_wealth_purchase : "购买规则"
    lh_dc_wealth_sub_product ||--|| lh_dc_wealth_redemption : "赎回规则"
    lh_dc_wealth_sub_product ||--o{ lh_dc_wealth_product_open_date : "开放日期"
    lh_dc_wealth_sub_product ||--o{ lh_dc_wealth_product_net_worth_history_{年份} : "净值"
    lh_dc_wealth_sub_product ||--o{ lh_dc_wealth_asset_direct_details : "前十大底层资产"
    lh_dc_wealth_sub_product ||--o{ lh_dc_wealth_asset_direct_prop : "底层组合"
    lh_dc_wealth_product ||--o{ lh_dc_wealth_product_series_relation : "所属系列"
    lh_dc_wealth_series ||--o{ lh_dc_wealth_sub_series : "子系列"
    lh_dc_wealth_product ||--o{ lh_dc_wealth_performance_benchmark : "业绩比较基准"
    lh_dc_wealth_product ||--o{ lh_dc_wealth_product_strategy : "投资策略"
    lh_dc_wealth_product ||--o{ lh_dc_wealth_tag_product_code : "标签"
    lh_dc_wealth_sub_product ||--o{ lh_dc_wealth_tag_sale_code : "标签"
    lh_dc_wealth_inv_manager_basic_info ||--o{ lh_dc_wealth_product_manager_relation : "管理产品"
    lh_dc_wealth_product ||--|| lh_dc_wealth_product_extension : "延期"
    lh_dc_wealth_product ||--|| lh_dc_wealth_product_amount_total : "存续期"
    lh_dc_wealth_sub_product ||--|| lh_dc_wealth_product_amount : "存续期"
    lh_dc_wealth_constant_dict ||--o{ lh_dc_wealth_product : "字段含义"
```

---

## 3. 业务场景速查表

### 3.1 产品信息查询

| 业务问题 | 推荐表 | 推荐 SQL 模式 |
|---------|--------|---------------|
| 查所有母产品基本信息 | `lh_dc_wealth_product` | `SELECT * FROM lh_dc_wealth_product WHERE deleted=0` |
| 查某产品详细信息 | `lh_dc_wealth_product_wide_table` | `SELECT * FROM ... WHERE product_id='xxx'` |
| 查某产品的子份额 | `lh_dc_wealth_sub_product` | `SELECT * FROM ... WHERE product_id='xxx'` |
| 查产品登记编码变更历史 | `lh_dc_wealth_code_change_history` | `SELECT * FROM ... WHERE product_id='xxx' ORDER BY change_date` |
| 查产品系列归属 | `lh_dc_wealth_product_series_relation` | `JOIN lh_dc_wealth_series ON ...` |
| 查产品标签 | `lh_dc_wealth_tag_product_code` | `SELECT * FROM ... WHERE product_id='xxx'` |

### 3.2 业绩与净值查询

| 业务问题 | 推荐表 | 推荐 SQL 模式 |
|---------|--------|---------------|
| 查当前业绩比较基准 | `lh_dc_wealth_performance_benchmark` | `SELECT * FROM ... WHERE product_id='xxx'` |
| 查历史业绩比较基准 | `lh_dc_wealth_benchmark_numeric` | `SELECT * FROM ... WHERE product_id='xxx' AND year=2024` |
| 查产品初始净值 | `lh_dc_wealth_initial_net_worth` | `SELECT * FROM ... WHERE product_id='xxx'` |
| 查历史净值（按年） | `lh_dc_wealth_product_net_worth_history_2019~2027` | `SELECT * FROM lh_dc_wealth_product_net_worth_history_2024 WHERE sub_id='xxx'` |
| 查净值披露规则 | `lh_dc_wealth_product_disclosure_style` | `SELECT * FROM ... WHERE product_id='xxx'` |

### 3.3 底层资产查询

| 业务问题 | 推荐表 | 推荐 SQL 模式 |
|---------|--------|---------------|
| 查直接投资前十大 | `lh_dc_wealth_asset_direct_details` | `SELECT * FROM ... WHERE sub_id='xxx' ORDER BY order_number LIMIT 10` |
| 查穿透后前十大 | `lh_dc_wealth_asset_details` | 同上 |
| 查直接投资组合占比 | `lh_dc_wealth_asset_direct_prop` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查非标资产 | `lh_dc_wealth_asset_details_non` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查关联方承销 | `lh_dc_wealth_inv_related_underwriting` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查其他关联交易 | `lh_dc_wealth_inv_related_other` | `SELECT * FROM ... WHERE sub_id='xxx'` |

### 3.4 投资范围与策略

| 业务问题 | 推荐表 | 推荐 SQL 模式 |
|---------|--------|---------------|
| 查当前投资范围 | `lh_dc_wealth_product_investment_scope` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查历史投资范围 | `lh_dc_wealth_product_investment_scope_his` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查当前投资性质 | `lh_cal_wealth_classification` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查当前投资分类 | `lh_dc_wealth_classification_official` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查投资策略 | `lh_dc_wealth_product_strategy` | `SELECT * FROM ... WHERE product_id='xxx'` |
| 查产品杠杆 | `lh_dc_wealth_leverage_ratio` | `SELECT * FROM ... WHERE sub_id='xxx'` |

### 3.5 费率与规则

| 业务问题 | 推荐表 | 推荐 SQL 模式 |
|---------|--------|---------------|
| 查固定费率 | `lh_dc_wealth_commision_charge` | `SELECT * FROM ... WHERE sub_id='xxx' AND source_type=1` |
| 查累进费率 | `lh_dc_wealth_progressive_commission_charge` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查浮动管理费 | `lh_dc_wealth_floating_commision_charge` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查购买规则 | `lh_dc_wealth_purchase` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查赎回规则 | `lh_dc_wealth_redemption` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查分批赎回日期 | `lh_dc_wealth_redemption_date` | `SELECT * FROM ... WHERE sub_id='xxx' ORDER BY redemption_date` |
| 查开放日期 | `lh_dc_wealth_product_open_date` | `SELECT * FROM ... WHERE sub_id='xxx'` |

### 3.6 机构信息查询

| 业务问题 | 推荐表 | 推荐 SQL 模式 |
|---------|--------|---------------|
| 查机构基本信息 | `lh_dc_wealth_org` | `SELECT * FROM ... WHERE id='xxx'` |
| 查机构财务（资产） | `lh_dc_wealth_org_balance_sheet` | `SELECT * FROM ... WHERE org_id='xxx' AND period='2024Q4'` |
| 查机构理财发行 | `lh_dc_wealth_org_financial_issue` | `SELECT * FROM ... WHERE org_id='xxx' AND year=2024` |
| 查机构理财存续 | `lh_dc_wealth_org_financial_existence` | `SELECT * FROM ... WHERE org_id='xxx' AND year=2024` |

### 3.7 销售与代销

| 业务问题 | 推荐表 | 推荐 SQL 模式 |
|---------|--------|---------------|
| 查产品代销机构 | `lh_dc_wealth_affiliate_agencies` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查代销风险调整 | `lh_dc_wealth_product_risk_adjust` | `SELECT * FROM ... WHERE sub_id='xxx'` |
| 查发行机构签约 | `lh_dc_wealth_contract_agency` | `SELECT * FROM ... WHERE bank_id='xxx'` |

### 3.8 字典与通用

| 业务问题 | 推荐表 | 推荐 SQL 模式 |
|---------|--------|---------------|
| 查字段中文含义 | `lh_dc_wealth_constant_dict` | `SELECT * FROM ... WHERE dict_type='xxx'` |
| 查区域编码 | `lh_wealth_area` | `SELECT * FROM ...` |
| 查汇率 | `lh_dc_wealth_exchange_rate` | `SELECT * FROM ... WHERE currency='USD'` |

---

## 4. 宽表 vs 窄表选择

### 推荐使用宽表的场景
- ✅ 频繁查询的字段组合
- ✅ 报表生成
- ✅ 跨表 JOIN 性能差时
- ✅ AI 生成数据导出（减少 JOIN 复杂度）

**宽表示例**：
- `lh_dc_wealth_product_wide_table`（推荐）vs `lh_dc_wealth_product`（窄表）
- `lh_dc_wealth_sub_product_wide_table`（推荐）vs `lh_dc_wealth_sub_product`（窄表）

### 推荐使用窄表的场景
- ✅ 高频更新（减少锁表）
- ✅ 数据量大（避免宽表臃肿）
- ✅ 字段职责分离（性能/维护）

---

## 5. 业务常用 SQL 模式

### 5.1 查产品 + 净值 + 业绩（综合查询）

```sql
SELECT 
    p.product_id,
    p.product_name,
    psp.sub_id,
    psp.sale_code,
    nav.nav AS 当前净值,
    nav.nav_date AS 净值日期,
    pcp.benchmark AS 业绩比较基准
FROM lh_dc_wealth_product p
INNER JOIN lh_dc_wealth_sub_product psp 
    ON p.product_id = psp.product_id
LEFT JOIN lh_dc_wealth_product_net_worth_history_2024 nav 
    ON psp.sub_id = nav.sub_id
LEFT JOIN lh_dc_wealth_performance_benchmark pcp 
    ON p.product_id = pcp.product_id
WHERE p.deleted = 0
  AND p.create_date >= '2024-01-01';
```

### 5.2 查代销 + 风险等级 + 客户群

```sql
SELECT 
    psp.sub_id,
    psp.sale_code,
    org.org_name AS 代销机构,
    pra.risk_level AS 风险等级,
    pra.consignment_start_date AS 代销开始日期
FROM lh_dc_wealth_sub_product psp
INNER JOIN lh_dc_wealth_affiliate_agencies aa 
    ON psp.sub_id = aa.sub_id
INNER JOIN lh_dc_wealth_org org 
    ON aa.org_id = org.id
LEFT JOIN lh_dc_wealth_product_risk_adjust pra 
    ON aa.sub_id = pra.sub_id AND aa.org_id = pra.org_id
WHERE psp.deleted = 0;
```

### 5.3 查底层资产 + 投资范围

```sql
SELECT 
    psp.sub_id,
    psp.sale_code,
    ut.invest_asset_name AS 底层资产,
    ut.invest_ratio AS 占比,
    cis.invest_scope AS 投资范围,
    cip.invest_property AS 投资性质
FROM lh_dc_wealth_sub_product psp
LEFT JOIN lh_dc_wealth_asset_direct_details ut 
    ON psp.sub_id = ut.sub_id
LEFT JOIN lh_dc_wealth_product_investment_scope cis 
    ON psp.sub_id = cis.sub_id
LEFT JOIN lh_cal_wealth_classification cip 
    ON psp.sub_id = cip.sub_id
WHERE psp.deleted = 0
ORDER BY psp.sub_id, ut.order_number;
```

---

## 6. AI 业务问题速查指南

当用户问业务问题时，AI 应该：

1. **识别业务对象**：是产品、机构、净值、底层资产？
2. **定位核心表**：参考本指南第 1 节
3. **选择查询粒度**：母产品 / 子产品 / 子份额
4. **考虑 JOIN 路径**：参考第 5 节 SQL 模式
5. **处理业务约定**：参考 [MySQL_数据类型映射参考.md](MySQL_数据类型映射参考.md)

**示例对话**：

> 用户："查某理财产品的底层资产和投资范围"
> 
> AI 应：
> 1. 识别：底层资产 + 投资范围 -> 资产域
> 2. 定位：`lh_dc_wealth_asset_*` + `lh_dc_wealth_product_investment_scope`
> 3. 粒度：子产品（sub_id）
> 4. JOIN：sub_product -> asset -> invest_scope
> 5. 业务约定：投资范围可能含 2099-12-31（表示"长期"）

---

## 🔑 字段命名约定（必读）

> 详细规范见 [数据提取规范.md](../2、业务数据导出/数据提取规范.md)

### 核心规则

| 规则 | 说明 |
|------|------|
| **子产品名称** | 使用 `sub_product_name`（**不是** sub_name / sub_sname） |
| **母产品名称** | 使用 `product_name` |
| **主份额标记** | 子产品表有 `main_flag` 字段，按其降序取首条 |
| **首期标记** | 母产品表无 `is_initial` 字段，需通过子产品表的 `is_initial` 字段进行筛选 |
| **子产品日期** | actual_start_date / actual_end_date 来自 sub_product（不是 product） |
| **代销/购买** | 不过滤 main_flag，保留所有 sub_id 的关联 |

### 层面区分（极重要！）

| 层面 | 数据源 | 主键 |
|------|--------|------|
| **母产品** | `lh_dc_wealth_product` | product_id |
| **子产品** | `lh_dc_wealth_sub_product` | sub_id |

> 同一字段在不同层面可能值不同！例如 actual_start_date 在母产品和子产品中可能不同。

### 排序模板

```sql
-- 子产品：每组取首条（main_flag 降序）
SELECT *
FROM lh_dc_wealth_sub_product
WHERE product_code = ? AND sale_code = ?
ORDER BY main_flag DESC, sub_id ASC
LIMIT 1

-- 母产品：每组取首条（is_initial 降序）
SELECT *
FROM lh_dc_wealth_product
WHERE product_code = ?
ORDER BY is_initial DESC, ...
LIMIT 1
```

---

## 🏷️ 标签

- #业务数据表 #核心表清单
- #业务关系ER图 #业务场景
- #AI业务问题速查
- #字段命名约定 #main_flag #is_initial
- #sub_product_name #母产品 #子产品


---

## 历史变更引用

> 本文档的历史变更记录已分离到独立文档：[MySQL_业务数据表_历史变更.md](MySQL_业务数据表_历史变更.md)
>
> 包含所有修订历史、版本历史、版本变更、修改记录等内容。
