# 联信智评 MySQL 索引参考

> **数据来源**：`E:\AI\knowledge\数据库索引.xlsx`
> **生成时间**：2026-06-26（**快照口径**，未随物理库增删同步；最后核对 2026-09-23）
> **适用数据库**：`lh_dc_wealth_investment`（基础数据库）
> **总索引数**：4691 个（共 1002 个表，**2026-06-26 快照值**；2026-09-23 连库实核该库物理表数为 999（BASE 985 + VIEW 14），与本快照的差异属表增删所致）
>
> 配合 [数据提取规范.md](../2、业务数据导出/数据提取规范.md) 使用（规范 10：SQL 利用索引）

---

## 📊 索引总览

| 指标 | 数量 |
|------|------|
| 总表数 | 1002 |
| 总索引数 | 4691 |
| 平均索引/表 | 4.7 |
| 本文档收录关键表 | 12 |

---

## 🔑 关键表索引详解

### 1. `lh_dc_wealth_sub_product`（子产品基本信息表）

**总行数**：~76 万行

| 索引名 | 列 | 类型 | 基数 | 推荐使用场景 |
|--------|------|------|------|------------|
| `PRIMARY` | id | UNIQUE | 763,658 | 内部关联 |
| `idx_sub_id` | sub_id | 普通 | 732,190 | ⚡ 单 sub_id 查询 |
| `idx_product_id` | product_id | 普通 | 309,517 | 母产品 → 子产品关联 |
| `idx_product_code` | product_code | 普通 | 306,368 | 登记编码查询 |
| `sale_code` | sale_code | 普通 | 378,583 | 销售代码查询 |
| `idx_existing_products` | valid | 普通 | 129 | ⚡ 规范 8: valid=1 过滤 |
| `idx_existing_products` | main_flag | 普通 | 647 | ⚡ 规范 2: main_flag 排序 |
| `idx_existing_products` | is_test_sub_product | 普通 | 1,036 | 过滤测试产品 |
| `idx_actual_start_date` | actual_start_date | 普通 | 3,189 | 存续判断 |
| `idx_actual_end_date` | actual_end_date | 普通 | 2,413 | 存续判断 |
| `idx_first_raising_start_date` | first_raising_start_date | 普通 | 3,296 | 募集开始日期 |
| `lh_dc_wealth_sub_product_valid_product_id_is_initial_index` | (valid, product_id, is_initial) | 复合 | 564,683 | ⚡ 规范 3: is_initial 排序 |
| `idx_sub_valid_product` | (valid, product_id, sub_id) | 复合 | 770,818 | 存续子产品查询 |

**推荐查询模式**：
```sql
-- ✅ 利用 idx_sub_id 和 idx_existing_products
SELECT * FROM lh_dc_wealth_sub_product
WHERE sub_id = 'xxx'  -- 走 idx_sub_id
  AND valid = 1;      -- 走 idx_existing_products

-- ✅ 利用 idx_sub_valid_product 复合索引
SELECT * FROM lh_dc_wealth_sub_product
WHERE valid = 1
  AND product_id = 'xxx'  -- 走 idx_sub_valid_product
  AND sub_id = 'xxx';

-- ✅ 利用 lh_dc_wealth_sub_product_valid_product_id_is_initial_index
SELECT * FROM lh_dc_wealth_sub_product
WHERE valid = 1 AND product_id = 'xxx'
ORDER BY is_initial DESC;  -- 走复合索引
```

---

### 2. `lh_dc_wealth_product`（母产品基本信息表）

**总行数**：~49 万行

| 索引名 | 列 | 类型 | 基数 | 推荐使用场景 |
|--------|------|------|------|------------|
| `PRIMARY` | id | UNIQUE | 495,657 | 内部关联 |
| `idx_product_id` | product_id | 普通 | 497,954 | ⚡ 单 product_id 查询 |
| `idx_product_code` | product_code, valid | 复合 | 315,576 | ⚡ 登记编码 + 有效 |
| `idx_product_dates` | (actual_*, product_*) | 复合 | 151,915 | 日期范围 |
| `idx_product_main` | (org_id, valid, product_status) | 复合 | 1,571 | 机构产品 |
| `idx_valid_raising_product` | (valid, raising_type, product_id) | 复合 | 497,954 | 募集方式 + 有效 |
| `act_date` | (actual_start_date, actual_end_date) | 复合 | 163,076 | 实际日期范围 |

**推荐查询模式**：
```sql
-- ✅ 利用 idx_product_id
SELECT * FROM lh_dc_wealth_product
WHERE product_id = 'xxx' AND valid = 1;

-- ✅ 利用 idx_valid_raising_product
SELECT * FROM lh_dc_wealth_product
WHERE valid = 1
  AND raising_type = 1  -- 走 idx_valid_raising_product
  AND product_id = 'xxx';

-- ✅ 利用 idx_product_main
SELECT * FROM lh_dc_wealth_product
WHERE org_id = 490
  AND valid = 1
  AND product_status = 1;
```

---

### 3. `lh_dc_wealth_org`（机构基本信息表）

**总行数**：~2,162 行

| 索引名 | 列 | 类型 | 基数 | 推荐使用场景 |
|--------|------|------|------|------------|
| `PRIMARY` | id | UNIQUE | 2,162 | 内部关联 |
| `org_name_index` | org_name | 普通 | 2,162 | 机构名查询 |

**推荐查询模式**：
```sql
-- ✅ 利用 PRIMARY（id 即 org_id）
SELECT * FROM lh_dc_wealth_org
WHERE id = 490 AND valid = 1;

-- ❌ 慢：org_name 是普通索引且全表基数不高
SELECT * FROM lh_dc_wealth_org
WHERE org_name LIKE '%招银%';
```

---

### 4. `lh_dc_wealth_constant_dict`（字典常量表）

**总行数**：~1,221 行

| 索引名 | 列 | 类型 | 基数 | 推荐使用场景 |
|--------|------|------|------|------------|
| `PRIMARY` | id | UNIQUE | 1,221 | 内部关联 |
| `dict_type` | dict_type | 普通 | 91 | ⚡ 规范 6: dict_type 查询 |
| `dict_value` | dict_value | 普通 | 288 | - |
| `idx_dict_type_value_valid` | (dict_type, dict_value, valid) | 复合 | 1,221 | ⚡ 规范 6: 字典关联 |
| `lh_dc_wealth_constant_dict_dict_type_dict_value_index` | (dict_type, dict_value) | 复合 | 1,151 | 同上 |

**推荐查询模式**：
```sql
-- ✅ 利用 idx_dict_type_value_valid（最佳）
SELECT dict_value, dict_label
FROM lh_dc_wealth_constant_dict
WHERE dict_type = 'raising_type'    -- 走 idx_dict_type_value_valid
  AND dict_value IN (1, 2)          -- 走 idx_dict_type_value_valid
  AND valid = 1;                    -- 走 idx_dict_type_value_valid
```

---

### 5. `lh_dc_wealth_commision_charge`（产品固定费率表）

**总行数**：~145 万行

| 索引名 | 列 | 类型 | 基数 | 推荐使用场景 |
|--------|------|------|------|------------|
| `PRIMARY` | id | UNIQUE | 1,454,060 | 内部关联 |
| `idx_sub_id` | sub_id | 普通 | 597,402 | 单 sub_id |
| `idx_sub_id` | fee_date | 普通 | 1,454,060 | - |
| `idx_commision_subid_date_valid` | (sub_id, valid, fee_date) | 复合 | 1,454,060 | ⚡ 最新费率查询 |

**推荐查询模式**：
```sql
-- ✅ 利用 idx_commision_subid_date_valid（最佳复合索引）
SELECT * FROM lh_dc_wealth_commision_charge
WHERE sub_id = 'xxx'
  AND valid = 1
ORDER BY fee_date DESC
LIMIT 1;
-- 全部走索引 idx_commision_subid_date_valid
```

---

### 6. `lh_dc_wealth_floating_commision_charge`（浮动管理费率表）

未在索引.xlsx 中找到，但参考 commision_charge 的索引。

---

### 7. `lh_dc_wealth_affiliate_agencies`（代销机构表）

**总行数**：~116 万行

| 索引名 | 列 | 类型 | 基数 | 推荐使用场景 |
|--------|------|------|------|------------|
| `PRIMARY` | id | UNIQUE | 1,158,885 | 内部关联 |
| `idx_sub_id` | sub_id | 普通 | 254,328 | ⚡ 规范 9: 子产品关联（不过滤 main_flag） |
| `org_id` | org_id | 普通 | 413 | 机构查询 |
| `idx_consignment_start_date` | consignment_start_date | 普通 | 2,080 | 代销开始 |
| `idx_consignment_end_date` | consignment_end_date | 普通 | 585 | 代销结束 |

**推荐查询模式**：
```sql
-- ✅ 利用 idx_sub_id
SELECT * FROM lh_dc_wealth_affiliate_agencies
WHERE sub_id = 'xxx' AND valid = 1;

-- ⚠️ 注意：此表不过滤 main_flag（规范 2 例外）
-- 保留所有 sub_id 的代销信息
```

---

### 8. `lh_dc_wealth_purchase`（产品购买规则表）

**总行数**：~68 万行

| 索引名 | 列 | 类型 | 基数 | 推荐使用场景 |
|--------|------|------|------|------------|
| `PRIMARY` | id | UNIQUE | 680,798 | 内部关联 |
| `idx_sub_id` | sub_id | 普通 | 680,798 | ⚡ 规范 9: 子产品关联（不过滤 main_flag） |

**推荐查询模式**：
```sql
-- ✅ 利用 idx_sub_id
SELECT * FROM lh_dc_wealth_purchase
WHERE sub_id = 'xxx' AND valid = 1;

-- ⚠️ 注意：此表不过滤 main_flag（规范 2 例外）
-- 保留所有 sub_id 的销售对象信息
```

---

### 9. `lh_cal_wealth_classification`（当前投资性质分类表）

**总行数**：~52 万行

| 索引名 | 列 | 类型 | 基数 | 推荐使用场景 |
|--------|------|------|------|------------|
| `PRIMARY` | id | UNIQUE | 517,942 | 内部关联 |
| `product_id` | product_id | 普通 | 517,942 | ⚡ 母产品关联 |

**推荐查询模式**：
```sql
-- ✅ 利用 product_id 索引
SELECT
    product_id,
    investment_type,
    lh_secondary_classification1
FROM lh_cal_wealth_classification
WHERE product_id = 'xxx' AND valid = 1;
```

---

### 10. `lh_dc_wealth_sub_series`（产品子系列表）

**总行数**：~1,615 行

| 索引名 | 列 | 类型 | 基数 | 推荐使用场景 |
|--------|------|------|------|------------|
| `PRIMARY` | id | UNIQUE | 1,615 | 内部关联 |
| `idx_sub_series` | (org_id, series_id, sub_series_id, valid) | 复合 | 1,615 | ⚡ 系列查询 |
| `series_id` | series_id | 普通 | 425 | 单系列查询 |
| `sub_series_id` | sub_series_id | 普通 | 1,615 | 单子系列 |

---

### 11. `lh_dc_wealth_series`（产品系列表）

**总行数**：~5,326 行

| 索引名 | 列 | 类型 | 基数 | 推荐使用场景 |
|--------|------|------|------|------------|
| `PRIMARY` | id | UNIQUE | 5,326 | 内部关联 |
| `series_id_index` | series_id | 普通 | 5,294 | 系列查询 |

---

### 12. `lh_dc_wealth_product_name`（产品名称汇总表）

**总行数**：~88 万行

| 索引名 | 列 | 类型 | 基数 | 推荐使用场景 |
|--------|------|------|------|------------|
| `PRIMARY` | id | UNIQUE | 886,174 | 内部关联 |
| `idx_sub_id` | sub_id | 普通 | 579,939 | 子产品名查询 |

**推荐查询模式**：
```sql
-- ✅ 利用 idx_sub_id
SELECT * FROM lh_dc_wealth_product_name
WHERE sub_id = 'xxx';
```

---

## 🎯 索引使用最佳实践

### 1. 单 sub_id 查询

```sql
-- ✅ 推荐：精确匹配，走主键
SELECT * FROM lh_dc_wealth_sub_product
WHERE sub_id = 'xxx';  -- 走 idx_sub_id

-- ❌ 避免：LIKE 前缀
SELECT * FROM lh_dc_wealth_sub_product
WHERE sub_id LIKE 'xxx%';  -- 不走索引
```

### 2. 多 sub_id 查询（规范 9）

```python
# ✅ 用工具库的分段查询
from data_extraction_utils import query_by_sub_ids
df = query_by_sub_ids(
    db=db, table_name='lh_dc_wealth_sub_product',
    sub_ids=['id1', 'id2', 'id3'],
    batch_size=500,  # 每批 500 个
    where='valid = 1'
)
```

### 3. 日期范围查询

```sql
-- ✅ 利用 idx_actual_start_date
SELECT * FROM lh_dc_wealth_sub_product
WHERE actual_start_date <= '2026-05-31'
  AND (actual_end_date IS NULL OR actual_end_date > '2026-05-31')
  AND valid = 1;

-- ⚠️ 不走索引的写法（避免）
SELECT * FROM lh_dc_wealth_sub_product
WHERE DATE_FORMAT(actual_start_date, '%Y-%m-%d') = '2026-05-31';
```

### 4. 字典关联（规范 6）

```sql
-- ✅ 利用 idx_dict_type_value_valid（最佳）
SELECT dict_value, dict_label
FROM lh_dc_wealth_constant_dict
WHERE dict_type = 'raising_type'    -- 走索引
  AND dict_value IN (1, 2)          -- 走索引
  AND valid = 1;                    -- 走索引
```

### 5. 复合条件查询

```sql
-- ✅ 利用 idx_sub_valid_product (valid, product_id, sub_id) 复合索引
SELECT * FROM lh_dc_wealth_sub_product
WHERE valid = 1
  AND product_id = 'xxx'  -- 复合索引第 2 列
  AND sub_id = 'xxx';     -- 复合索引第 3 列

-- ✅ 利用 lh_dc_wealth_sub_product_valid_product_id_is_initial_index
SELECT * FROM lh_dc_wealth_sub_product
WHERE valid = 1
  AND product_id = 'xxx'
ORDER BY is_initial DESC;  -- 复合索引
```

---

## ⚠️ 索引失效的反例

### 1. 对索引列使用函数

```sql
-- ❌ 索引失效
WHERE DATE_FORMAT(actual_start_date, '%Y-%m-%d') = '2026-05-31'
WHERE LOWER(org_name) = 'zhaoyin'
WHERE YEAR(createtime) = 2026

-- ✅ 正确
WHERE actual_start_date >= '2026-05-31' AND actual_start_date < '2026-06-01'
```

### 2. 前缀模糊查询

```sql
-- ❌ 索引失效
WHERE org_name LIKE '%招银%'

-- ✅ 走索引（如果 org_name 有索引）
WHERE org_name LIKE '招银%'
```

### 3. OR 条件中有非索引列

```sql
-- ❌ 可能索引失效
WHERE sub_id = 'xxx' OR product_period = '1期'

-- ✅ 推荐用 UNION
SELECT * FROM lh_dc_wealth_sub_product WHERE sub_id = 'xxx'
UNION
SELECT * FROM lh_dc_wealth_sub_product WHERE product_period = '1期'
```

### 4. 数据类型不匹配

```sql
-- ❌ 索引失效（字符串 vs 数字）
WHERE sub_id = 123

-- ✅ 正确
WHERE sub_id = '123'
```

---

## 🏷️ 标签

- #MySQL #索引
- #性能优化
- #数据库架构
- #联信智评
