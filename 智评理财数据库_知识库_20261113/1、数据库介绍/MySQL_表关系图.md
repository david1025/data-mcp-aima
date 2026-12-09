# MySQL 表关系图

> **版本**：v1.0
> **创建日期**：2026-07-20
> **最后更新**：2026-07-20
> **数据来源**：[数据库字典/字典_外键关系_人类可读版.md](数据库字典/字典_外键关系_人类可读版.md)（共 325 条外键关系）
> **适用范围**：智评理财数据库（联信智评 MySQL）核心表的外键关系、JOIN 模式、业务关联
> **说明**：本文档绘制核心表的 ER 图；完整 325 条外键关系见上述数据来源文件

---

## 🔗 核心表整体关系图（Mermaid ER 图）

> 覆盖 9 个核心表：`lh_dc_wealth_product`、`lh_dc_wealth_sub_product`、`lh_dc_wealth_org`、`lh_dc_wealth_constant_dict`、`lh_dc_wealth_commision_charge`、`lh_dc_wealth_app_product_data`、`lh_dc_wealth_app_daily_product_data`、`lh_dc_wealth_app_shelf_label_data`、`lh_dc_wealth_app_shelf_label_source`
> 另含 4 个高频关联表：`lh_dc_wealth_affiliate_agencies`、`lh_dc_wealth_purchase`、`lh_dc_wealth_redemption`、`lh_dc_wealth_product_manager_relation` / `lh_dc_wealth_inv_manager_basic_info`

```mermaid
erDiagram
    lh_dc_wealth_org ||--o{ lh_dc_wealth_product : "发行（issue_org_id）"
    lh_dc_wealth_org ||--o{ lh_dc_wealth_affiliate_agencies : "代销（org_id）"
    lh_dc_wealth_product ||--o{ lh_dc_wealth_sub_product : "包含子份额（product_id）"
    lh_dc_wealth_sub_product ||--o{ lh_dc_wealth_affiliate_agencies : "代销（sub_id）"
    lh_dc_wealth_sub_product ||--o{ lh_dc_wealth_commision_charge : "固定费率（sub_id）"
    lh_dc_wealth_sub_product ||--|| lh_dc_wealth_purchase : "购买规则（sub_id）"
    lh_dc_wealth_sub_product ||--|| lh_dc_wealth_redemption : "赎回规则（sub_id）"
    lh_dc_wealth_sub_product ||--o{ lh_dc_wealth_app_product_data : "APP产品汇总（sub_id）"
    lh_dc_wealth_sub_product ||--o{ lh_dc_wealth_app_daily_product_data : "APP每日产品（sub_id）"
    lh_dc_wealth_org ||--o{ lh_dc_wealth_app_product_data : "销售/发行机构（sale_org_id/issue_org_id）"
    lh_dc_wealth_org ||--o{ lh_dc_wealth_app_daily_product_data : "销售/发行机构（sale_org_id/issue_org_id）"
    lh_dc_wealth_org ||--o{ lh_dc_wealth_app_shelf_label_data : "货架归属机构（org_id）"
    lh_dc_wealth_org ||--o{ lh_dc_wealth_app_shelf_label_source : "货架体系归属机构（org_id）"
    lh_dc_wealth_product ||--o{ lh_dc_wealth_app_shelf_label_data : "货架产品（product_code）"
    lh_dc_wealth_app_shelf_label_source ||--o{ lh_dc_wealth_app_shelf_label_data : "货架标签定义（shelf_label_mark）"
    lh_dc_wealth_app_shelf_label_data }o--|| lh_dc_wealth_app_shelf_label_source : "所属货架体系（shelf_label）"
    lh_dc_wealth_constant_dict ||--o{ lh_dc_wealth_product : "字段字典（raising_type/open_type/product_status 等）"
    lh_dc_wealth_constant_dict ||--o{ lh_dc_wealth_sub_product : "字段字典（product_status/product_revenue_type 等）"
    lh_dc_wealth_constant_dict ||--o{ lh_dc_wealth_purchase : "字段字典（customer_type/sales_channel 等）"
    lh_dc_wealth_constant_dict ||--o{ lh_dc_wealth_redemption : "字段字典（redemption_frequency_unit 等）"
    lh_dc_wealth_inv_manager_basic_info ||--o{ lh_dc_wealth_product_manager_relation : "管理产品（manager_id）"
    lh_dc_wealth_product ||--o{ lh_dc_wealth_product_manager_relation : "产品-经理关联（product_id）"

    lh_dc_wealth_product {
        varchar product_id PK "母产品ID"
        varchar product_code UK "登记编码"
        varchar product_name "母产品名称"
        varchar org_id FK "发行机构ID"
        varchar raising_type FK "募集方式(字典)"
        varchar open_type FK "开放类型(字典)"
        varchar product_status FK "产品状态(字典)"
        tinyint valid "是否有效(1:有效,0:失效)"
    }

    lh_dc_wealth_sub_product {
        varchar product_id FK "母产品ID"
        varchar sub_id PK "子产品ID"
        varchar sale_code UK "销售代码"
        varchar product_code FK "登记编码"
        varchar sub_product_name "子产品名称"
        varchar product_status FK "产品状态(字典)"
        varchar product_revenue_type FK "收益类型(字典)"
        tinyint main_flag "主份额标记"
        tinyint valid "是否有效(1:有效,0:失效)"
    }

    lh_dc_wealth_org {
        int id PK "机构ID"
        varchar org_name "机构名称"
        varchar org_abbreviation "机构简称"
        varchar bank_classification FK "银行分类(字典)"
    }

    lh_dc_wealth_constant_dict {
        varchar dict_type PK "字典类型"
        varchar dict_value PK "字典值"
        varchar dict_label "字典中文标签"
    }

    lh_dc_wealth_commision_charge {
        varchar sub_id FK "子产品ID"
        varchar source_type "来源类型"
        date fee_date "费率日期"
        varchar fee_type "费率类型"
        decimal fee_rate "费率值"
    }

    lh_dc_wealth_app_product_data {
        int id PK "自增ID"
        varchar app_product_id UK "营销数据库产品ID"
        varchar app_name "销售渠道"
        int sale_org_id FK "销售机构ID"
        int issue_org_id FK "发行机构ID"
        varchar sub_id FK "子产品ID"
        varchar product_code FK "登记编码"
        tinyint match_type "匹配类型"
        tinyint valid "是否有效"
    }

    lh_dc_wealth_app_daily_product_data {
        bigint id PK "自增ID"
        date capture_date "数据日期"
        varchar app_product_id FK "营销数据库产品ID"
        varchar app_name "销售渠道"
        int sale_org_id FK "销售机构ID"
        int issue_org_id FK "发行机构ID"
        varchar sub_id FK "子产品ID"
        varchar product_code FK "登记编码"
        varchar sale_status "销售状态"
        varchar shelf_yield "收益率取值"
        tinyint valid "是否有效"
    }

    lh_dc_wealth_app_shelf_label_data {
        int id PK "自增ID"
        int org_id FK "银行ID"
        varchar shelf_label FK "货架标签"
        varchar product_code FK "产品登记编码"
        varchar sale_code "销售代码"
        varchar order_number "产品排序"
        varchar sale_status "销售状态"
        datetime data_capture_time "数据采集时间"
        tinyint valid "是否有效"
    }

    lh_dc_wealth_app_shelf_label_source {
        int id PK "自增ID"
        int org_id FK "机构ID"
        varchar app_name "货架数据来源APP名称"
        varchar shelf_label_mark UK "排序渠道来源标记"
        varchar shelf_label_source "排序渠道来源"
        varchar start_time "分类栏目起始日"
        varchar end_time "分类栏目终止日"
        tinyint status "启用状态"
        tinyint valid "是否有效"
    }

    lh_dc_wealth_affiliate_agencies {
        varchar sub_id FK "子产品ID"
        int org_id FK "代销机构ID"
        varchar sale_code FK "销售代码"
        date consignment_start_date "代销开始日期"
        date consignment_end_date "代销结束日期"
    }

    lh_dc_wealth_purchase {
        varchar sub_id PK "子产品ID"
        varchar customer_type FK "客户类型(字典)"
        varchar sales_channel FK "销售渠道(字典)"
    }

    lh_dc_wealth_redemption {
        varchar sub_id PK "子产品ID"
        varchar redemption_frequency_unit FK "赎回频率单位(字典)"
        varchar redemption_period_units FK "赎回周期单位(字典)"
    }

    lh_dc_wealth_inv_manager_basic_info {
        varchar manager_id PK "投资经理ID"
        varchar manager_name "投资经理姓名"
        varchar good_type FK "擅长类型(字典)"
        varchar investment_style FK "投资风格(字典)"
    }

    lh_dc_wealth_product_manager_relation {
        varchar product_id FK "母产品ID"
        varchar manager_id FK "投资经理ID"
        date start_date "管理开始日期"
    }
```

---

## 📊 关系详细说明

### 1. 机构 ↔ 母产品（一对多）
- **关系**：一个发行机构可以发行多个母产品
- **外键**：`lh_dc_wealth_product.issue_org_id` -> `lh_dc_wealth_org.id`
- **业务含义**：机构是产品的发行方
- **JOIN 模式**：
  ```sql
  SELECT p.product_id, p.product_name, o.org_name AS 发行机构
  FROM lh_dc_wealth_product p
  INNER JOIN lh_dc_wealth_org o ON p.issue_org_id = o.id
  WHERE p.valid = 1;
  ```

### 2. 母产品 ↔ 子产品（一对多）
- **关系**：一个母产品包含多个子产品（份额）
- **外键**：`lh_dc_wealth_sub_product.product_id` -> `lh_dc_wealth_product.product_id`
- **业务含义**：子产品是母产品的具体份额，同一母产品可有多个销售代码不同的子份额
- **JOIN 模式**：
  ```sql
  SELECT p.product_id, p.product_name, sp.sub_id, sp.sale_code, sp.sub_product_name
  FROM lh_dc_wealth_product p
  INNER JOIN lh_dc_wealth_sub_product sp ON p.product_id = sp.product_id
  WHERE p.valid = 1;
  ```

### 3. 子产品 ↔ 固定费率（一对多）
- **关系**：一个子产品对应多条固定费率记录（含历史费率）
- **外键**：`lh_dc_wealth_commision_charge.sub_id` -> `lh_dc_wealth_sub_product.sub_id`
- **业务含义**：费率按 sub_id + source_type + fee_date 维度记录，含历史变更
- **JOIN 模式**：
  ```sql
  SELECT sp.sub_id, sp.sale_code, cc.fee_type, cc.fee_rate, cc.fee_date
  FROM lh_dc_wealth_sub_product sp
  LEFT JOIN lh_dc_wealth_commision_charge cc ON sp.sub_id = cc.sub_id
  WHERE sp.valid = 1 AND cc.source_type = 1;
  ```

### 4. 子产品 ↔ APP产品汇总表（一对多）
- **关系**：一个子产品可被多个 APP 渠道展示
- **外键**：`lh_dc_wealth_app_product_data.sub_id` -> `lh_dc_wealth_sub_product.sub_id`
- **业务含义**：APP产品汇总表记录各销售银行 APP 渠道展示过的所有理财产品
- **JOIN 模式**：
  ```sql
  SELECT sp.sub_id, sp.sale_code, apd.app_name, apd.app_product_id
  FROM lh_dc_wealth_sub_product sp
  INNER JOIN lh_dc_wealth_app_product_data apd ON sp.sub_id = apd.sub_id
  WHERE apd.valid = 1;
  ```

### 5. 子产品 ↔ APP每日产品表（一对多）
- **关系**：一个子产品在每个 APP 渠道每日有一条展示数据
- **外键**：`lh_dc_wealth_app_daily_product_data.sub_id` -> `lh_dc_wealth_sub_product.sub_id`
- **业务含义**：APP每日产品表记录各 APP 渠道每日展示的产品数据（含收益率、销售状态）
- **JOIN 模式**：
  ```sql
  SELECT sp.sub_id, sp.sale_code, adp.capture_date, adp.shelf_yield, adp.sale_status
  FROM lh_dc_wealth_sub_product sp
  INNER JOIN lh_dc_wealth_app_daily_product_data adp ON sp.sub_id = adp.sub_id
  WHERE adp.valid = 1 AND adp.capture_date >= '2026-07-01';
  ```

### 6. 机构 ↔ APP产品/每日产品（一对多）
- **关系**：一个机构（销售机构/发行机构）关联多条 APP 数据
- **外键**：
  - `lh_dc_wealth_app_product_data.sale_org_id` -> `lh_dc_wealth_org.id`
  - `lh_dc_wealth_app_product_data.issue_org_id` -> `lh_dc_wealth_org.id`
  - `lh_dc_wealth_app_daily_product_data.sale_org_id` -> `lh_dc_wealth_org.id`
  - `lh_dc_wealth_app_daily_product_data.issue_org_id` -> `lh_dc_wealth_org.id`
- **业务含义**：APP 数据同时关联销售机构与发行机构

### 7. APP货架数据表 ↔ APP货架体系表（多对一）
- **关系**：多条货架数据归属一个货架体系定义
- **外键**：`lh_dc_wealth_app_shelf_label_data.shelf_label` -> `lh_dc_wealth_app_shelf_label_source.shelf_label_mark`
- **业务含义**：货架体系表定义了 APP 上的页面板块/筛选条件，货架数据表记录产品在各板块中的排序位置
- **注意**：需筛选 `org_id` 相同、`valid=1`、`start_time <= data_capture_time`、`end_time >= data_capture_time`

### 8. 机构 ↔ APP货架数据/体系表（一对多）
- **关系**：一个机构的货架数据与货架体系定义
- **外键**：
  - `lh_dc_wealth_app_shelf_label_data.org_id` -> `lh_dc_wealth_org.id`
  - `lh_dc_wealth_app_shelf_label_source.org_id` -> `lh_dc_wealth_org.id`

### 9. 母产品 ↔ APP货架数据表（一对多）
- **关系**：货架数据通过 product_code 关联母产品
- **外键**：`lh_dc_wealth_app_shelf_label_data.product_code` -> `lh_dc_wealth_product.product_code`

### 10. 字典常量表 ↔ 各业务表（一对多，字段含义查表）
- **关系**：`lh_dc_wealth_constant_dict` 被 **99 个外键**引用，是全库字段中文含义的来源
- **外键**：各业务表的数字编码字段 -> `lh_dc_wealth_constant_dict`（通过 dict_type + dict_value 匹配）
- **典型引用**：
  - `lh_dc_wealth_product`：raising_type、raising_currency、oper_pattern、open_type、product_status 等
  - `lh_dc_wealth_sub_product`：product_status、product_revenue_type、struct_type 等
  - `lh_dc_wealth_purchase`：customer_type、sales_channel 等
  - `lh_dc_wealth_redemption`：redemption_frequency_unit 等
- **JOIN 模式**：
  ```sql
  SELECT p.product_id, p.product_name,
         cd.dict_label AS 产品状态
  FROM lh_dc_wealth_product p
  LEFT JOIN lh_dc_wealth_constant_dict cd
    ON cd.dict_type = 'product_status' AND p.product_status = cd.dict_value
  WHERE p.valid = 1;
  ```

### 11. 投资经理 ↔ 产品-经理关联 ↔ 母产品（多对多）
- **关系**：一个投资经理管理多个产品，一个产品可有多个投资经理
- **外键**：
  - `lh_dc_wealth_product_manager_relation.manager_id` -> `lh_dc_wealth_inv_manager_basic_info.manager_id`
  - `lh_dc_wealth_product_manager_relation.product_id` -> `lh_dc_wealth_product.product_id`
- **JOIN 模式**：
  ```sql
  SELECT p.product_id, p.product_name, im.manager_name
  FROM lh_dc_wealth_product p
  INNER JOIN lh_dc_wealth_product_manager_relation pmr ON p.product_id = pmr.product_id
  INNER JOIN lh_dc_wealth_inv_manager_basic_info im ON pmr.manager_id = im.manager_id
  WHERE p.valid = 1;
  ```

---

## 🛣️ 常用 JOIN 路径

### 路径1：机构 -> 母产品 -> 子产品 -> APP每日产品（APP 渠道展示查询）
```sql
SELECT
    o.org_name AS 发行机构,
    p.product_id,
    p.product_name,
    sp.sub_id,
    sp.sale_code,
    adp.capture_date AS 数据日期,
    adp.shelf_yield AS 货架收益率,
    adp.sale_status AS 销售状态
FROM lh_dc_wealth_org o
INNER JOIN lh_dc_wealth_product p ON o.id = p.issue_org_id
INNER JOIN lh_dc_wealth_sub_product sp ON p.product_id = sp.product_id
INNER JOIN lh_dc_wealth_app_daily_product_data adp ON sp.sub_id = adp.sub_id
WHERE p.valid = 1 AND sp.valid = 1
  AND adp.valid = 1
  AND adp.capture_date BETWEEN '2026-07-01' AND '2026-07-19';
```

### 路径2：子产品 -> 固定费率 + 购买规则 + 赎回规则（费率与规则综合查询）
```sql
SELECT
    sp.sub_id,
    sp.sale_code,
    sp.sub_product_name,
    cc.fee_type,
    cc.fee_rate,
    pur.customer_type,
    red.redemption_frequency_unit
FROM lh_dc_wealth_sub_product sp
LEFT JOIN lh_dc_wealth_commision_charge cc
    ON sp.sub_id = cc.sub_id AND cc.source_type = 1
LEFT JOIN lh_dc_wealth_purchase pur ON sp.sub_id = pur.sub_id
LEFT JOIN lh_dc_wealth_redemption red ON sp.sub_id = red.sub_id
WHERE sp.valid = 1;
```

### 路径3：机构 -> APP货架体系 -> APP货架数据 -> 母产品（货架位置查询）
```sql
SELECT
    o.org_name AS 银行,
    ss.l1shelf AS 一级货架,
    ss.l2shelf AS 二级货架,
    sd.order_number AS 产品排序,
    sd.product_name AS 产品名称,
    sd.sale_status AS 销售状态,
    sd.shelf_yield AS 货架收益率
FROM lh_dc_wealth_org o
INNER JOIN lh_dc_wealth_app_shelf_label_source ss ON o.id = ss.org_id
INNER JOIN lh_dc_wealth_app_shelf_label_data sd
    ON ss.org_id = sd.org_id
    AND ss.shelf_label_mark = sd.shelf_label
    AND sd.valid = 1
    AND sd.data_capture_time BETWEEN ss.start_time AND ss.end_time
WHERE o.id = ? AND ss.valid = 1
ORDER BY sd.shelf_label, sd.order_number;
```

### 路径4：母产品 -> 字典常量表（字段中文翻译）
```sql
SELECT
    p.product_id,
    p.product_name,
    cd_status.dict_label AS 产品状态,
    cd_open.dict_label AS 开放类型,
    cd_oper.dict_label AS 运作模式
FROM lh_dc_wealth_product p
LEFT JOIN lh_dc_wealth_constant_dict cd_status
    ON cd_status.dict_type = 'product_status' AND p.product_status = cd_status.dict_value
LEFT JOIN lh_dc_wealth_constant_dict cd_open
    ON cd_open.dict_type = 'open_type' AND p.open_type = cd_open.dict_value
LEFT JOIN lh_dc_wealth_constant_dict cd_oper
    ON cd_oper.dict_type = 'oper_pattern' AND p.oper_pattern = cd_oper.dict_value
WHERE p.valid = 1;
```

---

## ⚠️ 关系使用注意事项

### 软删除与有效标记
- `lh_dc_wealth_product`、`lh_dc_wealth_sub_product` 使用 `valid` 字段标记有效性，JOIN 时**必须**加 `WHERE valid = 1`（规范8）
- APP 系列表使用 `valid` 字段（0=无效，1=有效），JOIN 时需加 `WHERE valid = 1`

### 层面区分（极重要）
- **母产品层面**：`lh_dc_wealth_product`，主键 `product_id` / `product_code`
- **子产品层面**：`lh_dc_wealth_sub_product`，主键 `sub_id` / `sale_code`
- 同一字段（如 actual_start_date）在母产品和子产品中可能值不同
- 详见 [数据提取规范.md](../2、业务数据导出/数据提取规范.md)

### 字典表 JOIN
- `lh_dc_wealth_constant_dict` 是全库数字字段的中文含义来源（被 99 个外键引用）
- 展示时需通过 `dict_type + dict_value` 双键匹配获取 `dict_label`
- 详见 [数据库字典/字典_中英文字段映射.md](数据库字典/字典_中英文字段映射.md)

### 年份分表
- 部分表（如 `lh_dc_wealth_product_net_worth_history_2019~2027`）为年份分表
- 实际查询时需拼接年份后缀，如 `lh_dc_wealth_product_net_worth_history_2024`

### APP 货架数据的时间过滤
- 货架数据与货架体系关联时，需同时满足：
  - `org_id` 相同
  - `valid = 1`
  - `start_time <= data_capture_time`
  - `end_time >= data_capture_time`

### LEFT JOIN vs INNER JOIN 选择
- **INNER JOIN**：必须存在关联数据的场景（如：查产品的发行机构）
- **LEFT JOIN**：可能没有关联数据的场景（如：查产品的费率，可能无费率记录）

---

## 📊 外键关系统计

| 目标表 | 被引用次数 | 说明 |
|--------|-----------|------|
| `lh_dc_wealth_constant_dict` | 99 | 全库字段字典，被最多表引用 |
| `lh_dc_wealth_sub_product.sub_id` | 110 | 子产品 ID，被最多业务表关联 |
| `lh_dc_wealth_product.product_code` | 41 | 母产品登记编码 |
| `lh_dc_wealth_org` | 32 | 机构表 |
| `lh_dc_wealth_product.product_id` | 26 | 母产品 ID |
| **合计** | **325** | 完整外键关系列表 |

> 完整 325 条外键关系详见 [数据库字典/字典_外键关系_人类可读版.md](数据库字典/字典_外键关系_人类可读版.md)
> AI 可解析的结构化版本详见 [数据库字典/字典_外键关系_AI结构化版.json](数据库字典/字典_外键关系_AI结构化版.json)

---

## 🏷️ 标签

- #MySQL #表关系 #ER图
- #Mermaid #JOIN模式
- #智评理财 #联信智评 #外键关系


---

## 历史变更引用

> 本文档的历史变更记录已分离到独立文档：[MySQL_表关系图_历史变更.md](MySQL_表关系图_历史变更.md)
>
> 包含所有修订历史、版本历史、版本变更、修改记录等内容。
