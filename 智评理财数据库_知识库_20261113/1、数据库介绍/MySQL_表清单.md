# MySQL 表清单

> **版本**：v2.8
> **创建日期**：2026-07-20
> **最后更新**：2026-10-13（v2.8：**业务主键口径统一**——`app_product_label` / `app_ranking_list` / `product_name` 三表业务主键回正为与《数据字典_MySQL_229表.md》一致的复合业务键（此前误填代理键 `id`/`sub_id`）；并登记连库实核物理主键=代理键 `id`。不改表集合/取数口径。v2.7：2026-09-28（**H1 裁定落地（用户 2026-09-28）**——§1「APP 数据库」组实况注由「该口径同适用于「评价/深度统计/特色/基础文件/其他」等逻辑库；仅「指标计算」域为 `calculation_metric`」更正为「该口径同适用于「评价/深度统计/特色/基础文件/其他/**指标计算**」等**全部业务逻辑库**；业务取数一律使用连接 key `lh_dc_wealth_investment`，`calculation_metric` 仅为计算产物副本库，**不作为业务取数连接 key**」；不改取数口径。v2.6：连库实核日期统一为 2026-09-23（与事实源台账 D-014 一致）——头部物理库实况、ES 行、§「表数量分布」物理库口径三处原 2026-09-20/2026-09-22 统一为 2026-09-23，不改取数口径；v2.5：**物理库口径**——§「表数量分布」明确 229 张业务表物理落于 `lh_dc_wealth_investment`、“库”为业务域逻辑分组，并指向物理库口径权威字典；v2.4：数据源实况校正——「APP数据库」等业务逻辑域的物理 schema/连接 key 均为 `lh_dc_wealth_investment`，正文 §1 加实况注；v2.2：新增「表白名单权威说明」——本清单即导出表白名单唯一权威数据源（规范 48），运行时由 `scripts/table_whitelist.py` 解析正文分组；明示典型禁止表（`middle_*` 中间表等）。v2.1：连库实核口径修正：物理表数 1029/788→1043/792；"md 字典 214/缺 15 待补录"改为"已补录至 230"；正文分组计数按 md 8 库口径补齐 APP 9 / 深度 32 并补录 16 张表行）
> **数据来源**：[数据库字典/README_字典总索引.md](数据库字典/README_字典总索引.md)（8 个 MySQL 数据库共 229 张业务字典表，按 2026-08-26 外发版字典校准）
> **适用范围**：智评理财数据库（联信智评 MySQL）所有表的速查地图
> **生成方式**：从 8 个字典文件的"表索引"小节自动提取，表名/中文表名/业务主键均与字典保持一致

---

## 📊 总体统计

| 项目 | 数量 |
|------|------|
| MySQL 数据库数量 | 8 |
| MySQL 表总数 | **229**（业务字典表；**物理库实况（2026-09-23 连库实核**，账号 `cuiyada@%` 为各库 **schema 级 SELECT**、非可见范围受限）：`lh_dc_wealth_investment`=**999**（BASE 985 + VIEW 14）、`calculation_metric`=**127**（全 BASE）、`apidata2`=**751**（BASE 747 + VIEW 4）；物理 schema 另含 `social_entity_database`、`lxzp_wm_disclosure_db`。含大量中间/原始表，业务字典为其中 229 张） |
| ES 评价数据库（索引，非 MySQL 表） | 13（评价业务口径；连库可见 14。11 个 evaluates_* + 2 个 wealth_*；本文档不含，详见 ES评价数据库_字典.md）——**2026-09-23 连库实核：可见索引 14 个**（`evaluates` 家族 11 + `wealth_daily_product` + `wealth_affiliate_agencies` + `lhcredit-operation-log`），**与本口径完全吻合**） |

### 表数量分布（权威口径：2026-08-26 外发版字典；**229 张业务表物理落于 `lh_dc_wealth_investment`**）

> **物理库口径（2026-09-23 连库实核）**：下列“库”为**业务域逻辑分组**（**非物理库、非连接 key**），其表物理上均位于 `lh_dc_wealth_investment`。**按实际物理库组织的权威字典**：[数据库字典/数据字典_MySQL_229表.md](数据库字典/数据字典_MySQL_229表.md)（md）/ [数据字典_MySQL_229表.xlsx](数据库字典/数据字典_MySQL_229表.xlsx)（xlsx）。

| 数据库 | 表数量 | 字典文件 |
|--------|--------|----------|
| 基础数据库 | 62 | [基础数据库_字典.md](数据库字典/基础数据库_字典.md) |
| 指标计算数据库 | 71 | [指标计算数据库_字典.md](数据库字典/指标计算数据库_字典.md) |
| 深度统计数据库 | 32 | [深度统计数据库_字典.md](数据库字典/深度统计数据库_字典.md) |
| 评价数据库 | 27 | [评价数据库_字典.md](数据库字典/评价数据库_字典.md) |
| 基础文件数据库 | 23 | [基础文件数据库_字典.md](数据库字典/基础文件数据库_字典.md) |
| APP数据库 | 9 | [APP数据库_字典.md](数据库字典/APP数据库_字典.md) |
| 特色数据库 | 5 | [特色数据库_字典.md](数据库字典/特色数据库_字典.md) |
| **合计** | **229**（2026-08-26 外发版 `汇总表` sheet 去重实测：229 个唯一表名） | |

> **md 字典补录状态（2026-09-10 复核）**：8 份 md 字典文件**已补录完成**，合计 **230** 张（APP9/基础59/其他4/基础文件23/深度32/特色5/评价27/指标71），较外发版权威口径 **229** 多 1 张（`lh_dc_wealth_product_net_worth_history_cash`：外发版 20260826 未收录、但真实库已存在的历史登记表，2026-09-08 连库实核确认）。16 张补录表明细见下节"2026-08-28 按最新字典补录新增表"：
> - 深度统计库补入 14 张（13 张 `monthly_*` 月度统计 + `lh_dc_wealth_asset_details_non_scale` 非标存续统计）；
> - APP 库补入 2 张（`lh_dc_wealth_app_product_label` / `lh_dc_wealth_app_ranking_list`）；
> - 基础文件库 2 张表曾存在拼写错误副本（`org_cash_flow_statement_statement`→`org_cash_flow_statement`、`org_finance_indicatorss`→`org_finance_indicators`）——已于 2026-09-08 连库实核并完成改名（正确名存在、错名不存在）；
> - 3 张年份分表（`product_balance_2019~2027` / `product_sub_balance_2019~2027` / `product_net_worth_history_2019~2027`）外发版归**基础数据库**，md 现单列于"其他"库（净差为 0，仅归库口径差异）。
> - **口径分层说明**：头部"表数量分布"采用**外发版 7 库权威口径 = 229**；下方"表清单（按数据库分组）"正文采用 **md 8 库口径 = 230**（含上述 1 张外发版未收录表）。两者差异仅为该 1 张表；各文档引用总数时一律采用 **229（以本清单为准）**。

---

## ⛔ 表白名单权威说明（2026-09-16 新增）

> **本清单即导出表白名单的唯一权威数据源**（《数据提取规范》规范 48）。运行时由
> `scripts/table_whitelist.py` 解析**本文件「表清单（按数据库分组）」正文分组**生成白名单
> （年份分表按具体年份展开判定）。**凡不在本清单内的表一律禁止使用**；确需使用时，必须经用户
> **逐次**显式确认后放行（不得任务内复用、不得登记长期例外），并留痕
> `product_scope['approved_out_of_scope_tables']`。

**典型禁止表**：

| 类别 | 示例 | 说明 |
|------|------|------|
| 库内中间/加工表 | `middle_*`（如 `middle_latest_max_drawdown`） | 名称与标准表相似，但口径/单位/覆盖面不同，**不在本清单内**，禁止使用 |
| 录入库原始表 | `lc_product*` / `bs_*` / `app_lc_product` / `sys_dict_data` | 属录入库源表，不在业务字典内；仅指标计算引擎链路使用（该引擎入口显式豁免护栏） |
| 物理库其他表 | `lh_dc_wealth_investment` 下未被本清单收录的表 | 物理库逾千张，本清单仅列业务字典表 |

**正确做法**：先查本清单 + 对应主题的「导出底层逻辑.md」，确认标准表名后再写 SQL。

> **反例（本说明的由来）**：某次「重点产品监测」任务按"表名相似度"误取库内中间表
> `middle_latest_max_drawdown`，而正确表为 `lh_dc_wealth_max_drawdown_{年份}`
> （见下方「8. 指标计算数据库」`lh_dc_wealth_max_drawdown_2019-2027`）。误取导致回撤的
> **口径（最新快照 vs 按日全历史）、单位（已×100 百分数 vs 原始小数）、覆盖面、能否卡统计时点**全错。

**配套护栏**：运行时 `scripts/mydb_module.py::_guard_sql` 对全部 SQL 执行入口前置阻断；
导出后由检查规则 **R095**（critical）逐表核对。

---

## 🔄 2026-08-28 按最新字典补录新增表（md 字典待办清单）

> 依据 `联合智评_理财产品数据库字典（外发版IT表）-20260826.xlsx` 汇总表与真实库核对，以下 16 张表为 md 字典未登记的新增表（已允许新增，已补入所属字典的表索引）。补齐后 8 份 md 字典合计 230 张（含 1 张外发版未收录、但真实库已存在的历史表 `lh_dc_wealth_product_net_worth_history_cash`，见下"其他处理"）。

**深度统计库缺 14 张**：
- 月度统计类（13 张，归深度统计库）：`lh_dc_wealth_monthly_total_prod_count`、`lh_dc_wealth_monthly_new_issue_prod_count`、`lh_dc_wealth_monthly_new_issue_prod_benchmark`、`lh_dc_wealth_monthly_new_issue_prod_fixed_fee`、`lh_dc_wealth_monthly_new_establish_prod_stat`、`lh_dc_wealth_monthly_existing_prod_stat`、`lh_dc_wealth_monthly_existing_cash_prod_avg_return`、`lh_dc_wealth_monthly_existing_prod_avg_return`、`lh_dc_wealth_monthly_existing_prod_avg_drawdown`、`lh_dc_wealth_monthly_expired_prod_stat`、`lh_dc_wealth_monthly_expired_prod_avg_return`、`lh_dc_wealth_monthly_open_prod_stat`、`lh_dc_wealth_monthly_below1_prod_stat`
- `lh_dc_wealth_asset_details_non_scale`（非标资产存续统计表）

**APP库缺 2 张**：`lh_dc_wealth_app_product_label`（APP 产品标签表）、`lh_dc_wealth_app_ranking_list`（APP 榜单数据表）

**其他处理（不增加 md 总数）**：
- 基础文件库 2 张错名副本修正：`lh_dc_wealth_org_cash_flow_statement_statement`→`lh_dc_wealth_org_cash_flow_statement`（机构现金流量表）、`lh_dc_wealth_org_finance_indicatorss`→`lh_dc_wealth_org_finance_indicators`（机构财务指标表）——✅ 已完成（2026-09-08 连库实核）；
- 3 张年份分表移库（md"其他"→基础数据库）：`lh_dc_wealth_product_balance_2019~2027`（母产品测算规模）、`lh_dc_wealth_product_sub_balance_2019~2027`（子产品测算规模）、`lh_dc_wealth_product_net_worth_history_2019~2027`（产品历史净值）；
- `lh_dc_wealth_product_net_worth_history_cash`（现金产品净值年份分表）：外发版 20260826 未收录，但真实库已存在（2026-09-08 连库实核确认），md 历史登记沿用。

---

## 📋 表清单（按数据库分组）

### 1. APP数据库（9 张表）

> 字典文件：[APP数据库_字典.md](数据库字典/APP数据库_字典.md)
> 用途：各销售银行手机银行 APP 渠道展示的理财产品数据、货架数据、现金宝组合数据
>
> **数据源实况（实际连接，2026-09-22 连库实核）**：本组「APP数据库」为**业务逻辑库**（按表名前缀 `lh_dc_wealth_app_` 划分的业务域），**非独立物理库**；其物理 schema 与连接 key 均为 **`lh_dc_wealth_investment`**——`information_schema.TABLES` 实测确认本组全部表 `TABLE_SCHEMA=lh_dc_wealth_investment`，且 `Param_Data` 中**不存在** `lh_dc_wealth_app` 连接 key。故运行时取数一律使用连接 key `lh_dc_wealth_investment`。该口径同适用于「评价/深度统计/特色/基础文件/其他/**指标计算**」等**全部业务逻辑库**；业务取数一律使用连接 key `lh_dc_wealth_investment`，`calculation_metric` 仅为计算产物副本库，**不作为业务取数连接 key**（2026-09-28 用户裁定）。详见 [MySQL_主档案.md](MySQL_主档案.md) §「业务库逻辑划分说明」。

| 表名 | 中文表名 | 业务主键 |
|------|----------|----------|
| `lh_dc_wealth_app_daily_product_data` | APP每日产品表 | capture_date+app_product_id |
| `lh_dc_wealth_app_data_parse` | APP剩余额度数据表 | org_id+bank_inner_code+product_name+data_capture_time |
| `lh_dc_wealth_app_product_data` | APP产品汇总表 | app_product_id |
| `lh_dc_wealth_app_shelf_label_data` | APP货架数据表 | org_id+shelf_label+order_number+data_capture_time |
| `lh_dc_wealth_app_shelf_label_source` | APP货架体系表 | org_id+app_name+login_type+shelf_label_mark+start_time+end_time |
| `lh_dc_wealth_cash_tool` | APP现金宝组合表 | sale_org+management_tool_name |
| `lh_dc_wealth_cash_tool_detail` | APP现金宝组合详情表 | cash_id+issue_org+underlying_product_code+underlying_sale_code |
| `lh_dc_wealth_app_product_label` | APP产品标签表 | app_name+app_product_id+data_capture_time |
| `lh_dc_wealth_app_ranking_list` | APP产品排行表 | app_product_id+data_capture_time |

> **注（2026-10-13 主键口径统一）**：本列为**业务主键（逻辑键）**，与《数据字典_MySQL_229表.md》保持一致（本清单 §8 生成方式即「从 8 个字典文件的表索引提取」）。以上两表与 `lh_dc_wealth_product_name` 此前误填代理键，2026-10-13 已回正为字典业务键。另：连库实核（`information_schema.STATISTICS` + `KEY_COLUMN_USAGE`，2026-10-13）确认三表的**物理主键均为代理键 `id`**，与业务主键不同，勿混用。

### 2. 基础数据库（59 张表）

> 字典文件：[基础数据库_字典.md](数据库字典/基础数据库_字典.md)
> 用途：理财产品核心基础数据（产品、子产品、业绩、底层资产、费率、机构、字典等）

| 表名 | 中文表名 | 业务主键 |
|------|----------|----------|
| `lh_cal_wealth_classification` | 当前投资性质分类表 | product_id |
| `lh_cal_wealth_classification_history` | 历史投资性质分类表 | product_id, execution_date |
| `lh_dc_chinawealth_product_data` | 理财网产品状态信息表 | product_code,product_status,status_date |
| `lh_dc_wealth_affiliate_agencies` | 产品代销机构信息表 | sub_id,org_id,sale_code,consignment_start_date,consignment_end_date |
| `lh_dc_wealth_asset_details` | 前十大底层资产（穿透投资）表 | product_id, asset_date,serial_number |
| `lh_dc_wealth_asset_details_non` | 非标资产投资记录表 | product_id, change_date,change_type,serial_number |
| `lh_dc_wealth_asset_direct_details` | 前十大底层资产（直接投资）表 | product_id, asset_date,serial_number |
| `lh_dc_wealth_asset_direct_prop` | 底层投资组合占比（直接投资）表 | product_id, asset_date,serial_number |
| `lh_dc_wealth_asset_penetrating_prop` | 底层投资组合占比（穿透投资）表 | product_id, asset_date,serial_number |
| `lh_dc_wealth_benchmark_floating` | 指数型业绩比较基准浮动部分表 | sub_id |
| `lh_dc_wealth_benchmark_index` | 指数型业绩比较基准历史数据表 | sub_id,execution_date,is_range,serial_number |
| `lh_dc_wealth_benchmark_numeric` | 数值型业绩比较基准历史数据表 | sub_id,execution_date,purchase_amount_min,purchase_amount_max,holding_period_min,holding_period_max,open_ended_type |
| `lh_dc_wealth_benchmark_summary` | 业绩比较基准汇总表 | sub_id,benchmark_start_date,benchmark_end_date |
| `lh_dc_wealth_calculating_factors` | 结构性理财产品测算要素表 | product_id |
| `lh_dc_wealth_chinawealth_affiliate_agencies` | 理财网产品代销机构信息表 | product_code,sales_agency |
| `lh_dc_wealth_chinawealth_code_change_history` | 理财网产品登记编码变更记录表 | product_code_new,product_code_old |
| `lh_dc_wealth_chinawealth_product` | 理财网产品基本信息表 | product_code |
| `lh_dc_wealth_classification_official` | 当前投资分类（监管规则）表 | product_id |
| `lh_dc_wealth_classification_official_history` | 历史投资分类（监管规则）表 | product_id, execution_date |
| `lh_dc_wealth_code_change_history` | 母产品登记编码变更记录表 | product_id,change_date |
| `lh_dc_wealth_commision_charge` | 产品固定费率表 | sub_id,source_type,fee_date |
| `lh_dc_wealth_constant_dict` | 字典常量表 | dict_type,dict_value |
| `lh_dc_wealth_contract_agency` | 发行机构签约代销机构表 | bank_id,sales_agency_id,contract_start_date,contract_end_date |
| `lh_dc_wealth_exchange_rate` | 汇率信息表 | ex_type,date |
| `lh_dc_wealth_floating_commision_charge` | 产品浮动管理费率表 | sub_id,serial_number,floating_charge_date,floating_commision_source |
| `lh_dc_wealth_index_data` | 业绩比较基准参考指数的基本信息 | index_id,index_date |
| `lh_dc_wealth_index_info` | 参考指数基本信息表 | id |
| `lh_dc_wealth_initial_net_worth` | 产品初始净值表 | sub_id |
| `lh_dc_wealth_inner_code_change_history` | 子产品销售代码变更记录表 | sub_id,change_date |
| `lh_dc_wealth_inv_related_issue` | 投资关联方发行证券情况表 | product_id, serial_number,publish_date |
| `lh_dc_wealth_inv_related_other` | 其他重大关联交易表 | product_id, serial_number,publish_date |
| `lh_dc_wealth_inv_related_underwriting` | 投资关联方承销证券情况表 | product_id, serial_number,publish_date |
| `lh_dc_wealth_leverage_ratio` | 产品运作杠杆表 | product_id, leverage_date |
| `lh_dc_wealth_payment_history` | 披露兑付情况表 | sub_id,revenue_start_date,revenue_end_date,purchase_amount_min,purchase_amount_max,holding_period_min,holding_period_max,open_ended_type |
| `lh_dc_wealth_payment_summary` | 兑付情况汇总表 | sub_id,revenue_start_date,revenue_end_date |
| `lh_dc_wealth_performance_benchmark` | 产品当前业绩比较基准表 | sub_id |
| `lh_dc_wealth_product` | 母产品基本信息表 | product_id |
| `lh_dc_wealth_product_disclosure_style` | 产品净值披露形式表 | sub_id |
| `lh_dc_wealth_product_investment_scope` | 产品当前投资范围表 | product_id |
| `lh_dc_wealth_product_investment_scope_his` | 产品历史投资范围表 | product_id,execute_date |
| `lh_dc_wealth_product_name` | 理财产品名称汇总表 | sub_id,org_id,product_all_name_source,product_all_name |
| `lh_dc_wealth_product_net_worth_chinawealth` | 理财网产品净值表 | product_code,net_worth_date |
| `lh_dc_wealth_product_open_date` | 产品开放日期信息表 | sub_id,revenue_start_date,revenue_end_date |
| `lh_dc_wealth_product_risk_adjust` | 代销机构风险等级调整表 | sub_id,org_id,sale_code,consignment_start_date,consignment_end_date |
| `lh_dc_wealth_product_series` | 理财产品所属系列信息表 | product_id |
| `lh_dc_wealth_product_series_relation` | 理财产品与系列信息表 | product_id |
| `lh_dc_wealth_product_val_method` | 产品估值方法表 | product_id,primary_asset_classify,secondary_asset_classify,remarks |
| `lh_dc_wealth_product_wide_table` | 母产品信息宽表 | product_id |
| `lh_dc_wealth_progressive_commission_charge` | 产品累进费率表 | sub_id,fee_type,order_number |
| `lh_dc_wealth_purchase` | 产品购买规则表 | sub_id |
| `lh_dc_wealth_redemption` | 产品赎回规则表 | sub_id |
| `lh_dc_wealth_redemption_date` | 产品分批赎回规则表 | sub_id,redemption_date |
| `lh_dc_wealth_series` | 理财公司产品系列信息表 | series_id,series_date |
| `lh_dc_wealth_struct_benchmark` | 条件型业绩比较基准历史数据表 | sub_id,execution_date |
| `lh_dc_wealth_sub_product` | 子产品基本信息表 | product_id，sub_id |
| `lh_dc_wealth_sub_product_scale` | 子产品募集规模信息表 | sub_id |
| `lh_dc_wealth_sub_product_wide_table` | 子产品信息宽表 | sub_id |
| `lh_dc_wealth_sub_series` | 理财公司产品子系列（二级系列）信息表 | series_id,sub_series_id,series_date |
| `lh_wealth_area` | 区域编码表 | area_code |

### 3. 其他（4 张表）

> 字典文件：[其他_字典.md](数据库字典/其他_字典.md)
> 用途：按年份分表的历史净值、测算规模数据（2019~2027）
> **年份分表命名说明（2026-08-21 真实库核验修订）**：下表 3 张年份分表在**真实库中按年拆分为单表**
> （如 `lh_dc_wealth_product_net_worth_history_2019` ~ `_2027`，另有 `_cash`/`_latest` 表），
> 表清单以区间写法表示该逻辑集合，SQL 引用时必须使用具体年份表名。详见《分年份表追溯方式专项底层逻辑.md》。

| 表名 | 中文表名 | 业务主键 |
|------|----------|----------|
| `lh_dc_wealth_product_balance_2019~2027` | 母产品测算规模表（2019~2027年分表） | product_code,asset_date |
| `lh_dc_wealth_product_net_worth_history_2019~2027` | 产品历史净值表（2019年~2027年分表） | sub_id,net_worth_date,is_initial |
| `lh_dc_wealth_product_net_worth_history_cash` | 现金管理类产品历史净值表 | sub_id,net_worth_date |
| `lh_dc_wealth_product_sub_balance_2019~2027` | 子产品测算规模表（2019~2027年分表） | sub_id,asset_date |

### 4. 基础文件数据库（23 张表）

> 字典文件：[基础文件数据库_字典.md](数据库字典/基础文件数据库_字典.md)
> 用途：机构信息、机构财务、投资经理、产品策略、产品存续期、附件等基础文件类数据

| 表名 | 中文表名 | 业务主键 |
|------|----------|----------|
| `lh_dc_wealth_capital_guard` | 理财产品资金站岗信息表 | sub_id |
| `lh_dc_wealth_inv_manager_basic_info` | 投资经理基本信息表 | manager_id |
| `lh_dc_wealth_org` | 机构基本信息表 | id |
| `lh_dc_wealth_org_balance_sheet` | 机构资产负债表 | org_id,balance_sheet_date,balance_sheet_type |
| `lh_dc_wealth_org_cash_flow_statement` | 机构现金流量表 | org_id,cash_flow_statement_date,cash_flow_statement_type |
| `lh_dc_wealth_org_custody_indicators` | 机构理财业务指标表 | org_id,report_date |
| `lh_dc_wealth_org_finance_indicators` | 机构财务指标表 | org_id,financial_date |
| `lh_dc_wealth_org_financial_existence` | 机构理财存续情况表 | org_id,existence_date |
| `lh_dc_wealth_org_financial_expire` | 机构理财到期情况表 | org_id,expire_date |
| `lh_dc_wealth_org_financial_invest_asset` | 机构理财投资情况(穿透底层)表 | org_id,asset_date |
| `lh_dc_wealth_org_financial_invest_asset_direct` | 机构理财投资情况(直接投资)表 | org_id,asset_date |
| `lh_dc_wealth_org_financial_issue` | 机构理财发行情况表 | org_id,issuance_date |
| `lh_dc_wealth_org_income_statement` | 机构利润表 | org_id,income_statement_date,income_statement_type |
| `lh_dc_wealth_product_amount` | 子产品维度存续期情况表 | sub_id,report_date |
| `lh_dc_wealth_product_amount_total` | 母产品维度存续期情况表 | product_id,report_date |
| `lh_dc_wealth_product_extension` | 产品延期情况表 | sub_id,end_date_origin,end_date_delay |
| `lh_dc_wealth_product_manager_relation` | 理财产品与投资经理关联关系表 | product_id,manager_id,start_date |
| `lh_dc_wealth_product_org_relation` | 理财产品与机构关系表 | product_id,sub_id,org_id,org_role |
| `lh_dc_wealth_product_strategy` | 母产品投资策略表 | product_id,strategy_date,id |
| `lh_dc_wealth_product_strategy_description` | 母产品投资策略描述表 | product_id,strategy_date |
| `lh_dc_wealth_product_text_content` | 母产品相关说明文字内容表 | product_id,data_type,release_date |
| `lh_dc_wealth_sub_text_content` | 子产品相关说明文字内容表 | sub_id,data_type,release_date |
| `lh_dc_wealth_underlying_attachment` | 理财产品相关附件表 | sub_id,file_name,release_date,attachment_type,attachment_url |

### 5. 深度统计数据库（32 张表）

> 字典文件：[深度统计数据库_字典.md](数据库字典/深度统计数据库_字典.md)
> 用途：理财产品按机构/维度的统计聚合表（收益率、波动率、夏普、卡玛、最大回撤等）+ 月度产品统计表（2026-08-28 补录）
> **月度统计表说明（2026-08-28 补录）**：13 张 `lh_dc_wealth_monthly_*` 月度统计表与 `lh_dc_wealth_asset_details_non_scale` 非标存续统计表，业务主键均为 `id`。

| 表名 | 中文表名 | 业务主键 |
|------|----------|----------|
| `lh_dc_wealth_basic_info_table` | 机构统计基本信息 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_calmar_average_table` | 理财产品卡玛比率统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_calmar_weighted_average_table` | 理财产品卡玛比率加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_compliance_beyond_lower_average_table` | 理财产品达基下限统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_compliance_beyond_middle_average_table` | 理财产品达基中枢统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_max_drawdown_average_table` | 理财产品最大回撤统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_max_drawdown_weighted_average_table` | 理财产品最大回撤加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_negative_yield_table` | 理财产品负收益统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_sharpe_average_table` | 理财产品夏普比率统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_sharpe_weighted_average_table` | 理财产品夏普比率加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_volatility_average_table` | 理财产品波动率统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_volatility_weighted_average_table` | 理财产品波动率加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_yield_average_table` | 理财产品收益率统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_yield_beyond_lower_average_table` | 理财产品收益率未达下限统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_yield_beyond_lower_weighted_average_table` | 理财产品收益率未达下限加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_yield_beyond_middle_average_table` | 理财产品收益率未达中枢统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_yield_beyond_middle_weighted_average_table` | 理财产品收益率未达中枢加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_yield_weighted_average_table` | 理财产品收益率加权统计表 | statistics_date,issuer_type,issuer_name,sale_agency_name,first_level_dimension,second_level_dimension |
| `lh_dc_wealth_monthly_below1_prod_stat` | 月度净值破1产品统计 | id |
| `lh_dc_wealth_monthly_existing_cash_prod_avg_return` | 月度存续现金产品平均收益 | id |
| `lh_dc_wealth_monthly_existing_prod_avg_drawdown` | 月度存续产品平均回撤 | id |
| `lh_dc_wealth_monthly_existing_prod_avg_return` | 月度存续产品平均收益 | id |
| `lh_dc_wealth_monthly_existing_prod_stat` | 月度存续产品统计 | id |
| `lh_dc_wealth_monthly_expired_prod_avg_return` | 月度到期产品平均收益 | id |
| `lh_dc_wealth_monthly_expired_prod_stat` | 月度到期产品统计 | id |
| `lh_dc_wealth_monthly_new_establish_prod_stat` | 月度新成立产品统计 | id |
| `lh_dc_wealth_monthly_new_issue_prod_benchmark` | 月度新发产品业绩比较基准 | id |
| `lh_dc_wealth_monthly_new_issue_prod_count` | 月度新发产品数量 | id |
| `lh_dc_wealth_monthly_new_issue_prod_fixed_fee` | 月度新发产品固定费率 | id |
| `lh_dc_wealth_monthly_open_prod_stat` | 月度开放产品统计 | id |
| `lh_dc_wealth_monthly_total_prod_count` | 月度产品总数 | id |
| `lh_dc_wealth_asset_details_non_scale` | 非标资产存续规模明细（非净值规模） | id |

### 6. 特色数据库（5 张表）

> 字典文件：[特色数据库_字典.md](数据库字典/特色数据库_字典.md)
> 用途：创新案例、产品标签、智评指数等特色维度数据

| 表名 | 中文表名 | 业务主键 |
|------|----------|----------|
| `lh_dc_wealth_innovation_case` | 创新案例数据表 | innovation_code+innovation_type1_id+innovation_type2_id |
| `lh_dc_wealth_tag_product_code` | 母产品维度标签表 | product_code+tag_code |
| `lh_dc_wealth_tag_sale_code` | 子产品维度标签表 | product_code+sale_code+tag_code |
| `lh_dc_wealth_zp_index` | 智评指数基本信息表 | id |
| `lh_dc_wealth_zp_index_detail` | 智评指数历史数据表 | zp_index_id+index_date |

### 7. 评价数据库（27 张表）

> 字典文件：[评价数据库_字典.md](数据库字典/评价数据库_字典.md)
> 用途：联合智评理财产品评价（综合/收益/风险评价、各类排名、同类平均值/中位数）
> **年份分表命名说明（2026-08-21 真实库核验修订）**：本库 9 张排名表（后缀 `_2023-2027`）在**真实库中按年拆分为单表**
> （如 `lh_dc_wealth_calmar_ranking_2023` ~ `_2027`），表清单以区间写法表示该逻辑集合，SQL 引用时必须使用具体年份表名。

| 表名 | 中文表名 | 业务主键 |
|------|----------|----------|
| `lh_dc_wealth_calmar_ranking_2023-2027` | 理财产品卡玛比率排名表_年份分表 | product_code,rank_date |
| `lh_dc_wealth_compound_return_ranking_2023-2027` | 理财产品年化复利收益率排名表_年份分表 | product_code,rank_date |
| `lh_dc_wealth_comprehesive_evaluation_data` | 联合智评理财产品综合评价定量指标表 | product_code,calculate_date |
| `lh_dc_wealth_comprehesive_evaluation_score1` | 联合智评理财产品综合评价一级指标评分表 | product_code,calculate_date |
| `lh_dc_wealth_comprehesive_evaluation_score2` | 联合智评理财产品综合评价二级指标评分表 | product_code,calculate_date |
| `lh_dc_wealth_comprehesive_evaluation_score3` | 联合智评理财产品综合评价三级指标评分表 | product_code,calculate_date |
| `lh_dc_wealth_downward_volatility_ranking_2023-2027` | 理财产品下行波动率排名表_年份分表 | product_code,rank_date |
| `lh_dc_wealth_information_ratio_ranking_2023-2027` | 理财产品信息比率排名表_年份分表 | product_code,rank_date |
| `lh_dc_wealth_max_drawdown_ranking_2023-2027` | 理财产品最大回撤排名表_年份分表 | product_code,rank_date |
| `lh_dc_wealth_open_period_index_ranking_2023-2027` | 理财产品开放周期指标排名表_年份分表 | product_code,rank_date |
| `lh_dc_wealth_qualitative_evaluation_data` | 联合智评理财产品评价定性指标表 | product_code,calculate_date |
| `lh_dc_wealth_return_evaluation_data` | 联合智评理财产品收益评价定量指标表 | product_code,calculate_date |
| `lh_dc_wealth_return_evaluation_score1` | 联合智评理财产品收益评价一级指标评分表 | product_code,calculate_date |
| `lh_dc_wealth_return_evaluation_score2` | 联合智评理财产品收益评价二级指标评分表 | product_code,calculate_date |
| `lh_dc_wealth_return_evaluation_score3` | 联合智评理财产品收益评价三级指标评分表 | product_code,calculate_date |
| `lh_dc_wealth_risk_evaluation_data` | 联合智评理财产品风险评价定量指标表 | product_code,calculate_date |
| `lh_dc_wealth_risk_evaluation_score1` | 联合智评理财产品风险评价一级指标评分表 | product_code,calculate_date |
| `lh_dc_wealth_risk_evaluation_score2` | 联合智评理财产品风险评价二级指标评分表 | product_code,calculate_date |
| `lh_dc_wealth_risk_evaluation_score3` | 联合智评理财产品风险评价三级指标评分表 | product_code,calculate_date |
| `lh_dc_wealth_sharpe_ranking_2023-2027` | 理财产品夏普比率排名表_年份分表 | product_code,rank_date |
| `lh_dc_wealth_simple_return_ranking_2023-2027` | 理财产品年化单利收益率排名表_年份分表 | product_code,rank_date |
| `lh_dc_wealth_sortino_ranking_2023-2027` | 理财产品索提诺比率排名表_年份分表 | product_code,rank_date |
| `lh_dc_wealth_sp_evaluation_avg` | 理财产品评价定量指标同类平均值表 | same_prod_type,calculate_date |
| `lh_dc_wealth_sp_evaluation_median` | 理财产品评价定量指标同类中位数表 | same_prod_type,calculate_date |
| `lh_dc_wealth_spp_evaluation_avg` | 理财产品评价定量指标同类同期限平均值表 | same_product_type_and_period,calculate_date |
| `lh_dc_wealth_spp_evaluation_median` | 理财产品评价定量指标同类同期限中位数表 | same_product_type_and_period,calculate_date |
| `lh_dc_wealth_volatility_ranking_2023-2027` | 理财产品波动率排名表_年份分表 | product_code,rank_date |

### 8. 指标计算数据库（71 张表）

> 字典文件：[指标计算数据库_字典.md](数据库字典/指标计算数据库_字典.md)
> 用途：理财产品各类指标计算结果（收益率、波动率、夏普、卡玛、最大回撤、开放周期指标等，多按年份分表）
> **年份分表命名说明**：本库收益率/风险类指标表（后缀 `_2019-2027`）在**真实库中按年拆分为单表**
> （如 `lh_dc_wealth_annualized_simple_return_2019` ~ `_2027`，部分另有 `_latest` 最新表），
> 表清单以区间写法表示该逻辑集合，SQL 引用时必须使用具体年份表名。

| 表名 | 中文表名 | 业务主键 |
|------|----------|----------|
| `lh_dc_wealth_accumulated_return2_2019-2027` | 理财产品累计收益率表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_accumulated_return_2019-2027` | 理财产品累计收益率表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_annualized_compound_return2_2019-2027` | 理财产品年化复利收益率表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_annualized_compound_return_2019-2027` | 理财产品年化复利收益率表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_annualized_daily_return_2019-2027` | 理财产品每日年化收益率表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_annualized_simple_return2_2019-2027` | 理财产品年化单利收益率表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_annualized_simple_return_2019-2027` | 理财产品年化单利收益率表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_annualized_simple_return_latest` | 理财产品年化单利收益率表_最新计算日期 | sub_id |
| `lh_dc_wealth_beta_seven_day_basis1_2019-2027` | 理财产品beta计算表1_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_beta_seven_day_basis2_2019-2027` | 理财产品beta计算表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_beta_seven_day_basis3_2019-2027` | 理财产品beta计算表3_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_bff_accumulated_return2_2019-2027` | 理财产品固定费前累计收益率表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_bff_accumulated_return_2019-2027` | 理财产品固定费前累计收益率表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_bff_annualized_compound_return2_2019-2027` | 理财产品固定费前年化复利收益率表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_bff_annualized_compound_return_2019-2027` | 理财产品固定费前年化复利收益率表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_bff_annualized_daily_return_2019-2027` | 理财产品固定费前每日年化收益率表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_bff_annualized_simple_return2_2019-2027` | 理财产品固定费前年化单利收益率表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_bff_annualized_simple_return_2019-2027` | 理财产品固定费前年化单利收益率表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_calmar1_2019-2027` | 理财产品卡玛比率表1_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_calmar2_2019-2027` | 理财产品卡玛比率表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_calmar3_2019-2027` | 理财产品卡玛比率表3_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_daily_growth_2019-2027` | 理财产品每日增长率表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_downward_volatility_seven_day_basis2_2019-2027` | 理财产品下行波动率表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_downward_volatility_seven_day_basis_2019-2027` | 理财产品下行波动率表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_excess_return_2019-2027` | 理财产品超额收益率表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_information_ratio_seven_day_basis1_2019-2027` | 理财产品信息比率计算表1_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_information_ratio_seven_day_basis2_2019-2027` | 理财产品信息比率计算表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_information_ratio_seven_day_basis3_2019-2027` | 理财产品信息比率计算表3_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_interpolate_value_2019-2027` | 理财产品净值插值表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_jensen_seven_day_basis1_2019-2027` | 理财产品詹森比率计算表1_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_jensen_seven_day_basis2_2019-2027` | 理财产品詹森比率计算表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_jensen_seven_day_basis3_2019-2027` | 理财产品詹森比率计算表3_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_kurtosis1_2019-2027` | 理财产品峰度表1_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_kurtosis2_2019-2027` | 理财产品峰度表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_kurtosis3_2019-2027` | 理财产品峰度表3_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_max_drawdown2_2019-2027` | 理财产品最大回撤表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_max_drawdown_2019-2027` | 理财产品最大回撤表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_max_drawdown_latest` | 理财产品最大回撤表_最新计算日期 | sub_id |
| `lh_dc_wealth_max_drawdown_time_2019-2027` | 理财产品最大回撤时间表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_net_worth_break_rate1_2019-2027` | 理财产品单位净值破净比率表1_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_net_worth_break_rate2_2019-2027` | 理财产品单位净值破净比率表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_net_worth_break_rate3_2019-2027` | 理财产品单位净值破净比率表3_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_open_period_before_fixed_fee_return` | 理财产品开放周期固定费前收益指标计算表 | sub_id, period_start_date,period_end_date |
| `lh_dc_wealth_open_period_index` | 理财产品开放周期指标计算表 | sub_id, period_start_date,period_end_date |
| `lh_dc_wealth_open_period_index2` | 理财产品开放周期指标计算表2 | sub_id, period_start_date,period_end_date |
| `lh_dc_wealth_open_period_information_ratio` | 理财产品开放周期信息比率指标计算表 | sub_id, period_start_date,period_end_date |
| `lh_dc_wealth_open_period_max_drawdown` | 理财产品开放周期最大回撤时间表 | sub_id, period_start_date,period_end_date |
| `lh_dc_wealth_open_period_net_worth_break_rate` | 理财产品开放周期净值破净比率表 | sub_id, period_start_date,period_end_date |
| `lh_dc_wealth_open_period_overcome_benchmark_ratio` | 理财产品开放周期战胜业绩比较基准的比例表 | sub_id, period_start_date,period_end_date |
| `lh_dc_wealth_open_period_return` | 理财产品开放周期收益指标计算表 | sub_id, period_start_date,period_end_date |
| `lh_dc_wealth_open_period_risk` | 理财产品开放周期风险指标计算表 | sub_id, period_start_date,period_end_date |
| `lh_dc_wealth_open_period_risk_adjust_return` | 理财产品开放周期风险调整后收益指标计算表 | sub_id, period_start_date,period_end_date |
| `lh_dc_wealth_overcome_benchmark_ratio1_2019-2027` | 理财产品战胜业绩比较基准的比例表1_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_overcome_benchmark_ratio2_2019-2027` | 理财产品战胜业绩比较基准的比例表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_overcome_benchmark_ratio3_2019-2027` | 理财产品战胜业绩比较基准的比例表3_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_positive_open_period_return` | 理财产品开放周期理财产品开放周期正收益率表 | sub_id, period_start_date,period_end_date |
| `lh_dc_wealth_seven_day_supplement_2019-2027` | 理财产品近7日指标补充表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_sharpe_seven_day_basis_2019-2027` | 理财产品夏普比率计算表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_skewness1_2019-2027` | 理财产品偏度计算表1_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_skewness2_2019-2027` | 理财产品偏度计算表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_skewness3_2019-2027` | 理财产品偏度计算表3_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_sortino_seven_day_basis_2019-2027` | 理财产品索提诺比率计算表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_this_month_supplement_before_fixed_fee_return_2019-2027` | 理财产品本月以来固定费前收益率补充表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_this_month_supplement_return_2019-2027` | 理财产品本月以来收益率补充表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_this_month_supplement_risk_2019-2027` | 理财产品的本月以来风险指标补充表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_this_month_supplement_risk_adjust_return_2019-2027` | 理财产品本月以来风险调整后收益指标计算表_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_tracking_error_seven_day_basis1_2019-2027` | 理财产品跟踪误差计算表1_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_tracking_error_seven_day_basis2_2019-2027` | 理财产品跟踪误差计算表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_tracking_error_seven_day_basis3_2019-2027` | 理财产品跟踪误差计算表3_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_volatility_seven_day_basis2_2019-2027` | 理财产品波动率表2_年份分表 | sub_id,calculate_date |
| `lh_dc_wealth_volatility_seven_day_basis_2019-2027` | 理财产品波动率表_年份分表 | sub_id,calculate_date |

---

## 🔍 表名命名规范

### 表名前缀

| 前缀 | 含义 | 示例 |
|------|------|------|
| `lh_dc_wealth_` | 理财产品主数据表（绝大多数表） | `lh_dc_wealth_product` |
| `lh_cal_wealth_` | 投资性质分类表（计算库归属但收录于基础字典） | `lh_cal_wealth_classification` |
| `lh_dc_chinawealth_` | 理财网产品数据表 | `lh_dc_chinawealth_product_data` |
| `lh_wealth_` | 通用基础表（如区域编码） | `lh_wealth_area` |

### 后缀规律

| 后缀 | 含义 | 示例 |
|------|------|------|
| `_2019-2027` | 按年份分表（2019~2027） | `lh_dc_wealth_annualized_compound_return_2019-2027` |
| `_2023-2027` | 按年份分表（2023~2027） | `lh_dc_wealth_calmar_ranking_2023-2027` |
| `_latest` | 最新计算日期版本 | `lh_dc_wealth_max_drawdown_latest` |
| `_wide_table` | 宽表（汇总常用字段） | `lh_dc_wealth_product_wide_table` |
| `_average_table` | 统计平均值表 | `lh_dc_wealth_yield_average_table` |
| `_weighted_average_table` | 加权统计表 | `lh_dc_wealth_yield_weighted_average_table` |

### 业务主键常用字段

| 字段 | 含义 | 所属层面 |
|------|------|----------|
| `product_id` | 母产品 ID | 母产品层面 |
| `product_code` | 母产品登记编码 | 母产品层面 |
| `sub_id` | 子产品 ID | 子产品层面 |
| `sale_code` | 子产品销售代码 | 子产品层面 |
| `org_id` | 机构 ID | 机构层面 |
| `manager_id` | 投资经理 ID | 投资经理层面 |
| `calculate_date` | 计算日期 | 指标计算层面 |
| `statistics_date` | 统计日期 | 深度统计层面 |
| `rank_date` | 排名日期 | 评价排名层面 |

---

## 💡 速查提示

### AI 生成 SQL 时常用的表
- 单表查询：直接对应业务表（参考 [MySQL_业务数据表.md](MySQL_业务数据表.md)）
- 多表 JOIN：参考 [MySQL_表关系图.md](MySQL_表关系图.md)
- 聚合统计：参考 [MySQL_常用查询示例.md](MySQL_常用查询示例.md)
- 字段中文含义：参考 [数据库字典/字典_中英文字段映射.md](数据库字典/字典_中英文字段映射.md)

### 层面区分（极重要）
- **母产品层面**：以 `product_id` / `product_code` 为主键的表（如 `lh_dc_wealth_product`）
- **子产品层面**：以 `sub_id` / `sale_code` 为主键的表（如 `lh_dc_wealth_sub_product`）
- 同一字段在两个层面可能值不同，详见 [数据提取规范.md](../2、业务数据导出/数据提取规范.md)

### 年份分表查询
- 涉及 `_2019-2027` / `_2023-2027` 后缀的表为年份分表，实际查询时需拼接年份后缀
- 示例：`lh_dc_wealth_product_net_worth_history_2024`（2024 年净值表）

---

## 🏷️ 标签

- #MySQL #表清单
- #数据库地图 #229张表
- #智评理财 #联信智评


---

## 历史变更引用

> 本文档的历史变更记录已分离到独立文档：[MySQL_表清单_历史变更.md](MySQL_表清单_历史变更.md)
>
> 包含所有修订历史、版本历史、版本变更、修改记录等内容。
