# APP数据库 - 数据字典

> ⚠️ **业务域逻辑视图（非物理库）**：本文件按“业务域”组织，**不是物理库**——所列表的物理落点均为 `lh_dc_wealth_investment`（连库实核 2026-09-22）。**按实际物理库组织的权威字典**见 [数据字典_MySQL_229表.md](数据字典_MySQL_229表.md)（md）/ [数据字典_MySQL_229表.xlsx](数据字典_MySQL_229表.xlsx)（xlsx）。

> **版本**：v1.1
> **创建日期**：2026-06-26
> **最后更新**：2026-09-20（引用修正：规范引用「§五 参考文档类豁免」改为「§2.2 适用范围」；此前为 2026-09-10）
> **版本管理**：参考类文档，历史变更不单独分离（依《知识库_文档版本管理规范》§2.2 适用范围：参考类文档豁免）
> 自动生成于 2026-06-26 11:29:29
> 数据来源：联合智评_理财产品数据库字典（外发版IT表）-20260826.xlsx

---

## 统计

- 表数量：**9** 张

## 表索引

| 序号 | 表名 | 中文表名 | 业务主键 | 年份分表 |
|------|------|----------|----------|----------|
| 1 | `lh_dc_wealth_app_daily_product_data` | APP每日产品表 | capture_date+app_product_id | 否 |
| 2 | `lh_dc_wealth_app_data_parse` | APP剩余额度数据表 | org_id+bank_inner_code+product_name+data_capture_time | 否 |
| 3 | `lh_dc_wealth_app_product_data` | APP产品汇总表 | app_product_id | 否 |
| 4 | `lh_dc_wealth_app_shelf_label_data` | APP货架数据表 | org_id+shelf_label+order_number+data_capture_time | 否 |
| 5 | `lh_dc_wealth_app_shelf_label_source` | APP货架体系表 | org_id+app_name+login_type+shelf_label_mark+start_time+end_time | 否 |
| 6 | `lh_dc_wealth_cash_tool` | APP现金宝组合表 | sale_org+management_tool_name | 否 |
| 7 | `lh_dc_wealth_cash_tool_detail` | APP现金宝组合详情表 | cash_id+issue_org+underlying_product_code+underlying_sale_code | 否 |
| 8 | `lh_dc_wealth_app_product_label` | APP产品标签表 | id | 否 |
| 9 | `lh_dc_wealth_app_ranking_list` | APP产品排行表 | id | 否 |

---

## 表详细信息

### APP每日产品表

- **表名**：`lh_dc_wealth_app_daily_product_data`
- **业务主键**：`capture_date+app_product_id`
- **表说明**：该表主要包含各销售银行的手机银行APP渠道上每日展示的理财产品数据，包含在售产品和展示出来的不在售产品。

**字段定义**：

| 序号 | 字段名 | 类型 | 中文注释 | 主键 | 备注 |
|------|--------|------|----------|------|------|
| 1 | `id` | bigint(11) | 自增id | 🔑 |  |
| 2 | `capture_date` | date | 数据日期 | 🔗 |  |
| 3 | `app_product_id` | varchar(40) | 营销数据库产品id | 🔗 |  |
| 4 | `app_name` | varchar(50) | 销售渠道 | 🔗 |  |
| 5 | `sale_org_id` | int(11) | 销售机构id | 🔗 | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |
| 6 | `sale_agency` | varchar(30) | 销售机构 |  |  |
| 7 | `sale_name` | varchar(50) | 销售名称 |  |  |
| 8 | `sale_org_sale_code` | varchar(50) | 销售机构销售代码 |  |  |
| 9 | `sale_status` | varchar(30) | 销售状态 |  |  |
| 10 | `sale_status_std` | varchar(30) | 销售状态-标准化 |  |  |
| 11 | `shelf_yield` | varchar(255) | 收益率取值 |  |  |
| 12 | `shelf_yield_type` | varchar(30) | 收益率类型 |  |  |
| 13 | `num_of_purchase` | varchar(20) | 申购人数 |  |  |
| 14 | `issue_org_id` | varchar(50) | 发行机构id |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |
| 15 | `issue_agency` | varchar(50) | 发行机构 |  |  |
| 16 | `sub_id` | varchar(40) | 子产品id | 🔗 | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |
| 17 | `issue_org_sale_code` | varchar(50) | 发行机构销售代码 |  |  |
| 18 | `product_code` | varchar(64) | 登记编码 | 🔗 |  |
| 19 | `valid` | tinyint(4) | 是否有效(0无效，1有效) |  |  |
| 20 | `create_time` | datetime | 创建日期 |  |  |
| 21 | `update_time` | datetime | 更新日期 |  |  |

**外键关系**：

- `sale_org_id` → `lh_dc_wealth_org`
- `issue_org_id` → `lh_dc_wealth_org`
- `sub_id` → `lh_dc_wealth_sub_product表的sub_id`

---

### APP剩余额度数据表

- **表名**：`lh_dc_wealth_app_data_parse`
- **业务主键**：`org_id+bank_inner_code+product_name+data_capture_time`
- **表说明**：该表主要包含销售银行手机银行APP渠道上展示的理财产品剩余额度数据。

**字段定义**：

| 序号 | 字段名 | 类型 | 中文注释 | 主键 | 备注 |
|------|--------|------|----------|------|------|
| 1 | `id` | bigint(20) | 自增id | 🔑 |  |
| 2 | `md5` | varchar(32) | 唯一索引 | 🔗 |  |
| 3 | `product_name` | varchar(100) | 产品名称 |  |  |
| 4 | `org_id` | int(11) | 销售机构代码 |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |
| 5 | `product_code` | varchar(40) | 产品登记编码 |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |
| 6 | `bank_inner_code` | varchar(40) | 内部识别码 |  | 关联lh_dc_wealth_sub_product表的sale_code，获取子产品基本信息 |
| 7 | `sales_agency` | varchar(100) | 销售机构名称 |  |  |
| 8 | `issuer_org_name` | varchar(100) | 发行机构名称 |  |  |
| 9 | `remainquota` | varchar(40) | 剩余金额 |  |  |
| 10 | `remainquota_ch` | varchar(40) | 剩余金额文字 |  |  |
| 11 | `remainquota_rate` | varchar(40) | 剩余比例 |  |  |
| 12 | `totalquota` | varchar(40) | 产品总额度 |  |  |
| 13 | `valid` | tinyint(2) | 是否有效(0无效，1有效) |  |  |
| 14 | `create_time` | datetime | 创建日期 |  |  |
| 15 | `update_time` | datetime | 更新日期 |  |  |
| 16 | `data_capture_time` | datetime | 数据采集时间 |  |  |

**外键关系**：

- `org_id` → `lh_dc_wealth_org`
- `product_code` → `lh_dc_wealth_product的product_code`
- `bank_inner_code` → `lh_dc_wealth_sub_product表的sale_code`

---

### APP产品汇总表

- **表名**：`lh_dc_wealth_app_product_data`
- **业务主键**：`app_product_id`
- **表说明**：该表主要包含各销售银行的手机银行APP渠道上展示过的所有理财产品。

**字段定义**：

| 序号 | 字段名 | 类型 | 中文注释 | 主键 | 备注 |
|------|--------|------|----------|------|------|
| 1 | `id` | int(11) | 自增id | 🔑 |  |
| 2 | `app_product_id` | varchar(40) | 营销数据库产品id | 🔗 |  |
| 3 | `app_name` | varchar(100) | 销售渠道 | 🔗 |  |
| 4 | `sale_org_id` | int(11) | 销售机构id | 🔗 | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |
| 5 | `sale_agency` | varchar(30) | 销售机构 |  |  |
| 6 | `sale_name` | varchar(50) | 销售名称 |  |  |
| 7 | `sale_org_sale_code` | varchar(50) | 销售机构销售代码 |  |  |
| 8 | `first_capture_time` | datetime | 首次获取时间 |  |  |
| 9 | `issue_agency` | varchar(50) | 发行机构 |  |  |
| 10 | `issue_org_id` | int(11) | 发行机构id |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |
| 11 | `sub_id` | varchar(40) | 子产品id | 🔗 | 关联lh_dc_wealth_sub_product表的sub_id，获取子产品基本信息 |
| 12 | `issue_org_sale_code` | varchar(50) | 发行机构销售代码 |  |  |
| 13 | `product_code` | varchar(64) | 登记编码 | 🔗 |  |
| 14 | `match_type` | tinyint(4) | 匹配类型 |  | 0=待匹配，1=匹配成功 |
| 15 | `valid` | tinyint(4) | 是否有效（1:有效，0：失效） |  |  |
| 16 | `create_time` | datetime | 创建日期 |  |  |
| 17 | `update_time` | datetime | 更新日期 |  |  |

**外键关系**：

- `sale_org_id` → `lh_dc_wealth_org`
- `issue_org_id` → `lh_dc_wealth_org`
- `sub_id` → `lh_dc_wealth_sub_product表的sub_id`

---

### APP货架数据表

- **表名**：`lh_dc_wealth_app_shelf_label_data`
- **业务主键**：`org_id+shelf_label+order_number+data_capture_time`
- **表说明**：该表主要包含各销售银行的手机银行APP渠道上展示的理财产品货架位置数据。货架位置是指在手机银行APP渠道上展示的不同板块、不同筛选条件下，理财产品在结果列表中所处的位置。

**字段定义**：

| 序号 | 字段名 | 类型 | 中文注释 | 主键 | 备注 |
|------|--------|------|----------|------|------|
| 1 | `id` | int(11) |  | 🔑 |  |
| 2 | `org_id` | int(11) | 银行id | 🔗 | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |
| 3 | `md5` | varchar(32) | 索引 | ⚡ |  |
| 4 | `sale_agency` | varchar(30) | 销售机构 |  |  |
| 5 | `product_code` | varchar(50) | 产品登记编码 |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |
| 6 | `app_product_id` | varchar(40) | 营销数据库产品id |  |  |
| 7 | `product_name` | varchar(50) | 产品名称 |  |  |
| 8 | `sale_code` | varchar(50) | 销售代码 |  |  |
| 9 | `shelf_label` | varchar(20) | 货架标签 |  | 关联lh_dc_wealth_app_shelf_label_source表的shelf_label_mark（筛选org_id相同，valid=1，start_time<=data_capture_ |
| 10 | `order_number` | varchar(10) | 产品排序 |  |  |
| 11 | `sale_status` | varchar(30) | 销售状态 |  |  |
| 12 | `sale_status_std` | varchar(30) | 销售状态-标准化 |  | 值为'1'=在售, '2'=不在售, '3'=无法确定 |
| 13 | `shelf_yield` | varchar(255) | 收益率取值 |  |  |
| 14 | `shelf_yield_type` | varchar(30) | 收益率类型 |  |  |
| 15 | `shelf_yield_type_std` | varchar(30) | 收益率类型-标准化 |  |  |
| 16 | `issuer_agency` | varchar(50) | 发行机构 |  |  |
| 17 | `num_of_purchase` | varchar(20) | 申购人数 |  |  |
| 18 | `over_status` | int(11) | 同步状态位 |  |  |
| 19 | `data_capture_time` | datetime | 原始数据更新日期 | 🔗 |  |
| 20 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |
| 21 | `create_time` | datetime | 创建日期 |  |  |
| 22 | `update_time` | datetime | 更新日期 |  |  |
| 23 | `spider_order` | tinyint(4) | 采集频次(1=第一次,2=第二次) |  | 标识同一货架同一产品当日第几次采集 |

**外键关系**：

- `org_id` → `lh_dc_wealth_org`
- `product_code` → `lh_dc_wealth_product的product_code`
- `shelf_label` → `lh_dc_wealth_app_shelf_label_source表的shelf_label_mark`

---

### APP货架体系表

- **表名**：`lh_dc_wealth_app_shelf_label_source`
- **业务主键**：`org_id+app_name+login_type+shelf_label_mark+start_time+end_time`
- **表说明**：该表主要包含各销售银行的手机银行APP渠道上展示的货架体系数据。货架体系是指在手机银行APP渠道上展示的页面板块、筛选条件等设置。

**字段定义**：

| 序号 | 字段名 | 类型 | 中文注释 | 主键 | 备注 |
|------|--------|------|----------|------|------|
| 1 | `id` | int(11) |  | 🔑 |  |
| 2 | `org_id` | int(11) | 机构id |  | 关联lh_dc_wealth_org（关联字段为该表的id），获取发行机构名称或简称 |
| 3 | `app_name` | varchar(50) | 货架数据来源APP名称 |  |  |
| 4 | `shelf_label_mark` | varchar(20) | 排序渠道来源标记 |  | 关联lh_dc_wealth_app_shelf_label_data表的shelf_label（筛选org_id相同，valid=1，start_time<=data_capture_time，en |
| 5 | `shelf_label_source` | varchar(100) | 排序渠道来源 |  |  |
| 6 | `start_time` | varchar(10) | 分类栏目的起始日 |  |  |
| 7 | `end_time` | varchar(10) | 分类栏目的终止日 |  |  |
| 8 | `status` | tinyint(4) | 启用状态，0为启用，其他为未启用 |  |  |
| 9 | `login_type` | varchar(255) | 登录类型 |  |  |
| 10 | `l1shelf` | varchar(80) | 一级货架 |  |  |
| 11 | `l2shelf` | varchar(80) | 二级货架 |  |  |
| 12 | `l3shelf` | varchar(80) | 三级货架 |  |  |
| 13 | `l4shelf` | varchar(80) | 四级货架 |  |  |
| 14 | `note_text` | varchar(255) | 备注 |  |  |
| 15 | `app_version` | varchar(40) | App版本 |  |  |
| 16 | `os_type` | varchar(40) | 系统版本：iOS、Android |  |  |
| 17 | `valid` | tinyint(4) | 是否有效（0无效，1有效） |  |  |
| 18 | `create_time` | datetime |  |  |  |
| 19 | `update_time` | datetime | 更新日期 |  |  |

**外键关系**：

- `org_id` → `lh_dc_wealth_org`
- `shelf_label_mark` → `lh_dc_wealth_app_shelf_label_data表的shelf_label`

---

### APP现金宝组合表

- **表名**：`lh_dc_wealth_cash_tool`
- **业务主键**：`sale_org+management_tool_name`
- **表说明**：该表主要包含销售银行手机银行APP渠道销售的现金管理类理财产品组合数据。

**字段定义**：

| 序号 | 字段名 | 类型 | 中文注释 | 主键 | 备注 |
|------|--------|------|----------|------|------|
| 1 | `id` | int(11) | ID | 🔑 |  |
| 2 | `cash_id` | int(11) | CASH_ID |  |  |
| 3 | `sale_org` | int(11) | 销售机构 |  |  |
| 4 | `management_tool_name` | varchar(128) | 现金管理工具组合名称 |  |  |
| 5 | `comb_daily_quick_redemption_amount` | double | 组合每日快速赎回金额（元） |  |  |
| 6 | `combination_product_amount` | double | 组合产品总额度 |  |  |
| 7 | `combination_product_count` | int(11) | 组合产品总数 |  |  |
| 8 | `combination_product_type` | varchar(128) | 组合产品类型 |  |  |
| 9 | `risk_level` | varchar(128) | 风险等级 |  |  |
| 10 | `valid` | tinyint(4) | 是否有效 |  |  |
| 11 | `create_time` | datetime | 创建日期 |  |  |
| 12 | `update_time` | datetime | 更新日期 |  |  |

---

### APP现金宝组合详情表

- **表名**：`lh_dc_wealth_cash_tool_detail`
- **业务主键**：`cash_id+issue_org+underlying_product_code+underlying_sale_code`
- **表说明**：该表主要包含销售机构手机银行APP渠道现金管理类产品组合的底层产品详情数据。

**字段定义**：

| 序号 | 字段名 | 类型 | 中文注释 | 主键 | 备注 |
|------|--------|------|----------|------|------|
| 1 | `id` | int(11) | ID | 🔑 |  |
| 2 | `cash_id` | varchar(23) | 现金管理工具表id |  | 关联lh_dc_wealth_cash_tool表的cash_id，获取现金宝组合基本信息 |
| 3 | `release_org` | int(11) | 发行机构 |  |  |
| 4 | `daily_quick_redemption_amount` | double | 每日快速赎回金额（元） |  |  |
| 5 | `underlying_product_type` | varchar(128) | 底层产品类型 |  |  |
| 6 | `issue_org` | int(11) | 底层产品发行机构 |  |  |
| 7 | `underlying_product_name` | varchar(128) | 底层产品名称 |  |  |
| 8 | `underlying_product_code` | varchar(64) | 底层产品登记编码 |  | 关联lh_dc_wealth_product的product_code，获取产品信息 |
| 9 | `underlying_sale_code` | varchar(64) | 底层产品销售代码 |  | 关联lh_dc_wealth_sub_product的product_code+sale_code，获取子产品信息 |
| 10 | `valid` | tinyint(4) | 是否有效 |  |  |
| 11 | `create_time` | datetime | 创建日期 |  |  |
| 12 | `update_time` | datetime | 更新日期 |  |  |

**外键关系**：

- `cash_id` → `lh_dc_wealth_cash_tool表的cash_id`
- `underlying_product_code` → `lh_dc_wealth_product的product_code`
- `underlying_sale_code` → `lh_dc_wealth_sub_product的product_code`

---
