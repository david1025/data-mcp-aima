# MySQL 数据类型映射参考

> **版本**：v1.2
> **创建日期**：2026-06-26（知识库建档期）
> **最后更新**：2026-10-13（补齐版本头三元组；v1.1 新增字典关联 SQL 模板、布尔值转换、valid 过滤提醒；v1.2 新增 12 项数据提取规范关联内容；CHG-20261013-009）
> 联信智评 MySQL 数据类型 → Python → pandas 的完整映射
> 供 AI 在生成代码时自动处理数据类型转换
>
> 基于数据库字典的统计：decimal(3305次) / varchar(737次) / int(442次) / datetime(436次) / date(414次) / tinyint(387次) / bigint(188次) / text(53次)

---

## 1. 总映射表

| MySQL 类型 | Python 原生类型 | pandas/dtype | 备注 |
|-----------|---------------|-------------|------|
| `tinyint(1)` | `bool` | `bool` | 布尔型（1=True, 0=False） |
| `tinyint(4)` | `int` | `int8` | 数字字典（如 raising_type=1 表示公募） |
| `tinyint(N)` | `int` | `int8/int16` | 小整数 |
| `int(11)` | `int` | `int32` | 普通整数 |
| `int(N)` | `int` | `int32` | 整数 |
| `bigint(20)` | `int` | `int64` | 大整数/ID（如 product_id） |
| `bigint(N)` | `int` | `int64` | 大整数 |
| `decimal(15,2)` | `Decimal` / `float` | `float64` | 金额（单位：元） |
| `decimal(M,N)` | `Decimal` / `float` | `float64` | 高精度小数 |
| `varchar(N)` | `str` | `object` | 字符串（utf8mb4 编码） |
| `char(N)` | `str` | `object` | 定长字符串 |
| `text` | `str` | `object` | 长文本（无长度限制） |
| `mediumtext` | `str` | `object` | 中长文本 |
| `longtext` | `str` | `object` | 超长文本 |
| `datetime` | `datetime.datetime` | `datetime64[ns]` | 日期时间 |
| `date` | `datetime.date` | `datetime64[ns]` | 日期 |
| `timestamp` | `datetime.datetime` | `datetime64[ns]` | 时间戳 |
| `time` | `datetime.time` | `object` | 时间 |
| `json` | `dict` / `str` | `object` | JSON 数据 |
| `boolean` | `bool` | `bool` | 布尔型（MySQL 5.7+） |
| `enum(...)` | `str` | `category` | 枚举类型 |
| `set(...)` | `set` / `str` | `object` | 集合类型 |
| `blob` | `bytes` | `object` | 二进制大对象 |
| `tinyblob` | `bytes` | `object` | 小二进制对象 |

---

## 2. 联信智评业务特殊约定

### 2.1 tinyint 字段约定

**约定**：数据库中大量使用 `tinyint(4)` 存储布尔值和数字字典。

| 实际含义 | 取值 | 备注 |
|---------|------|------|
| **布尔型** | 1=是, 0=否 | 例：`is_net_worth_type=1` 表示净值型 |
| **数字字典** | 1, 2, 3... | 例：`raising_type=1:公募, 2:私募` |
| **状态码** | 1=正常, 2=冻结, 3=注销 | 需查字典表 |

**AI 处理建议**：
```python
# 如果字段名以 is_ 开头，通常是布尔型
if field_name.startswith('is_'):
    parse_as_bool = True

# 否则作为数字字典，AI 应在生成 SQL 时关联字典常量表
# 例: SELECT dict_name FROM lh_dc_wealth_constant_dict WHERE dict_type='raising_type' AND code=o.raising_type
```

### 2.2 日期字段约定

**约定 1**：使用 `2099-12-31` 表示"至今/无结束日期"

**约定 2**：使用 `9999-12-31 23:59:59` 表示"长期/永久"

**约定 3**：使用 `NULL` 表示"未填写"

**AI 处理建议**：
```python
# 使用 mydb_module.Get_DataBase_Data 的 parse_dates 参数
# True 表示空日期填充为 2099-12-31
parse_dates = {
    'create_date': True,   # 必有值
    'end_date': False,     # 可能为 NULL（产品未结束）
    'operation_date': True  # 必有值
}
```

### 2.3 金额字段约定

**约定**：
- 所有金额字段使用 `DECIMAL(15,2)`
- 单位：**元**（不是分、不是万）
- 范围：±999,999,999,999.99（15 位整数部分 + 2 位小数）

**示例字段**：
- `total_amount` - 订单总金额
- `pay_amount` - 实付金额
- `discount_amount` - 优惠金额
- `unit_price` - 单价
- `subtotal` - 小计

**AI 处理建议**：
```python
# 读取时建议保持 Decimal 精度（不要直接转 float）
import decimal
df['amount'] = df['amount'].apply(decimal.Decimal)

# 导出到 Excel 时使用 '￥#,##0.00' 格式
mm.Write_Formatted_Excel(
    df, writer, sheet_name,
    special_num_list=['amount', 'total_amount', 'pay_amount'],
    numeric_format='#,##0.00'
)
```

### 2.4 ID 字段约定

**约定**：
- 主键使用 `bigint(20) UNSIGNED` 或 `bigint(20)`
- 业务唯一标识（如 `product_id`、`sub_id`）使用 `varchar(40)` 或 `varchar(64)`
- 自动递增 ID 使用 `bigint(20) AUTO_INCREMENT`

**示例**：
- `id` (bigint) - 数据库自增 ID
- `product_id` (varchar) - 业务 ID（跨表关联用）
- `product_code` (varchar) - 登记编码（理财网）

### 2.5 JSON 字段约定

**约定**：如果有 JSON 字段，存储为 JSON 字符串。AI 在解析时需要 `json.loads()`。

```python
import json
df['metadata'] = df['metadata'].apply(json.loads)
```

---

## 3. AI 自动生成代码时的处理模板

### 3.1 完整的数据类型处理模板

```python
import mydb_module as mm
import my_log
import pandas as pd
from decimal import Decimal

# 初始化
logger = my_log.MyLogger(name='数据导出')
db = mm.CMyDb(dbname='lh_dc_wealth_investment')

# 读取数据
df = mm.Get_DataBase_Data(
    database=db,
    sql="SELECT * FROM lh_dc_wealth_product LIMIT 100",
    name='产品数据',
    use_log=logger
)

# AI 应该自动处理：

# 1. 布尔型字段（tinyint(1) 或 is_ 开头）
bool_fields = [col for col in df.columns if col.startswith('is_')]
for col in bool_fields:
    df[col] = df[col].astype(bool)

# 2. 日期字段（参考 parse_dates 配置）
date_fields = ['create_date', 'end_date', 'update_date']
for col in date_fields:
    if col in df.columns:
        df[col] = pd.to_datetime(df[col], errors='coerce')

# 3. 金额字段（保持 Decimal 精度）
amount_fields = [col for col in df.columns if 'amount' in col.lower() or 'price' in col.lower()]
for col in amount_fields:
    df[col] = df[col].apply(lambda x: Decimal(str(x)) if pd.notna(x) else None)

# 4. 关联字典表（数字字典字段）
# 例: raising_type 1:公募, 2:私募
dict_sql = """
SELECT code, dict_name 
FROM lh_dc_wealth_constant_dict 
WHERE dict_type = 'raising_type'
"""
df_dict = mm.Get_DataBase_Data(database=db, sql=dict_sql, name='字典', use_log=logger)
df = df.merge(df_dict, left_on='raising_type', right_on='code', how='left')

# 5. 处理 2099-12-31（表示"至今"）
df['end_date_display'] = df['end_date'].apply(
    lambda x: '至今' if pd.isna(x) or (pd.notna(x) and x.year >= 2099) else x.strftime('%Y-%m-%d')
)
```

### 3.2 导出到 Excel 时的格式处理

```python
# 使用 mydb_module 的格式化功能
mm.Saves_DataFrames_To_Excel(
    savepath='./exports',
    savename='product_data',
    savedata={
        '产品信息': ('来源：基础数据库', df)
    },
    sheet_name='产品数据',
    special_date_dict={
        '产品信息': ['create_date', 'end_date', 'update_date']  # 日期列特殊格式
    },
    special_num_dict={
        '产品信息': ['total_amount', 'pay_amount', 'discount_amount']  # 金额列特殊格式
    },
    use_log=logger
)
```

### 3.3 数据校验模板

```python
# 金额字段不能为负（除特定场景）
amount_cols = [col for col in df.columns if 'amount' in col.lower()]
for col in amount_cols:
    negative_count = (df[col] < 0).sum()
    if negative_count > 0:
        logger.warn(f'字段 {col} 有 {negative_count} 个负值，请检查')

# 日期字段不能为未来日期
date_cols = [col for col in df.columns if 'date' in col.lower()]
for col in date_cols:
    if df[col].dtype == 'datetime64[ns]':
        future_count = (df[col] > pd.Timestamp.now()).sum()
        if future_count > 0:
            logger.warn(f'字段 {col} 有 {future_count} 个未来日期，请检查')

# 必填字段不能为空
required_fields = ['product_id', 'product_name', 'product_code']
for col in required_fields:
    if col in df.columns:
        null_count = df[col].isna().sum()
        if null_count > 0:
            logger.error(f'必填字段 {col} 有 {null_count} 个空值')
```

---

## 4. 特殊场景处理

### 4.1 大量 tinyint(4) 字段的批量处理

数据库中 tinyint(4) 字段约 387 个，需要根据字段名前缀判断类型：

| 字段名前缀 | 推断类型 | 处理方式 |
|-----------|---------|---------|
| `is_*` | 布尔型 | 转为 bool |
| `has_*` | 布尔型 | 转为 bool |
| `*_type` | 数字字典 | 关联字典表 |
| `*_status` | 状态码 | 关联状态字典 |
| `*_level` | 等级 | 关联等级字典 |
| 其他 | 整数 | 保持 int |

**自动处理脚本**：

```python
def classify_tinyint_field(field_name, sample_values):
    """根据字段名和样本值推断 tinyint 字段的实际含义"""
    if field_name.startswith(('is_', 'has_')):
        return 'boolean'
    if field_name.endswith(('_type', '_status', '_level', '_mode', '_method')):
        return 'dict'  # 需要关联字典表
    if sample_values and set(sample_values).issubset({0, 1, None}):
        return 'boolean'
    return 'integer'

# 应用到所有 tinyint 字段
for col in df.select_dtypes(include=['int8']).columns:
    field_type = classify_tinyint_field(col, df[col].dropna().unique()[:5])
    if field_type == 'boolean':
        df[col] = df[col].astype('boolean')
    elif field_type == 'dict':
        # 标记为需要关联字典
        df[f'{col}_need_dict'] = True
```

### 4.2 decimal 字段的精度保留

```python
# 重要：读取时保留精度
from decimal import Decimal

# 方式1：让 pandas 自动推断（可能丢失精度）
df = pd.read_sql(sql, conn)  # decimal 会变成 float

# 方式2：手动转换为 Decimal（保留精度）
df['amount'] = df['amount'].apply(
    lambda x: Decimal(str(x)) if x is not None else None
)

# 方式3：使用 SQLAlchemy + Decimal 类型
from sqlalchemy.types import DECIMAL
df = pd.read_sql(sql, conn, dtype={'amount': DECIMAL(15, 2)})
```

### 4.3 datetime 字段的 2099-12-31 特殊处理

```python
# 读取后立即处理
df['end_date'] = pd.to_datetime(df['end_date'], errors='coerce')

# 创建衍生字段：是否"至今"
df['is_ongoing'] = df['end_date'].apply(
    lambda x: True if pd.isna(x) or (pd.notna(x) and x.year >= 2099) else False
)

# 显示字段：替换 2099 为"至今"
df['end_date_display'] = df['end_date'].apply(
    lambda x: '至今' if pd.isna(x) or (pd.notna(x) and x.year >= 2099) else x.strftime('%Y-%m-%d')
)
```

---

## 5. 常见问题 FAQ

### Q1: AI 生成的代码没处理 tinyint 怎么办？
A: 在生成代码时显式添加：
```python
for col in df.select_dtypes(include=['int8']).columns:
    if col.startswith('is_'):
        df[col] = df[col].astype(bool)
```

### Q2: 金额字段出现浮点误差怎么办？
A: 改用 Decimal 类型：
```python
df['amount'] = df['amount'].apply(lambda x: Decimal(str(x)) if pd.notna(x) else None)
```

### Q3: 日期字段 2099-12-31 怎么办？
A: 用 `is_ongoing` 衍生字段标记，或显示替换为"至今"。

### Q4: JSON 字段怎么解析？
A: `df['json_col'].apply(json.loads)`

### Q5: 字典表怎么关联？
A: 通过 `lh_dc_wealth_constant_dict` 表，按 `dict_type` 过滤。

---

## 6. 类型处理检查清单

AI 生成代码时，**必须**检查以下内容：

- [ ] 所有 `is_*` 字段转为布尔型
- [ ] 所有 `*_date` 字段转为 datetime
- [ ] 所有 `*_amount` 字段保持 Decimal 精度
- [ ] 处理 `2099-12-31` 特殊值
- [ ] 关联字典表（`raising_type` 等）
- [ ] 处理主键和业务 ID 的字符串/数字区分
- [ ] 校验必填字段

---

## 🏷️ 标签

- #MySQL #数据类型
- #MySQL_Python_pandas映射
- #联信智评业务约定
- #AI编程参考

---

## 🔗 关联内容（v1.2 新增）

### 字典关联 SQL 模板（规范 6）

```sql
-- 标准字典关联模式
SELECT
  t.*,
  d1.dict_label AS raising_type_label,
  d2.dict_label AS currency_label
FROM lh_dc_wealth_table t
LEFT JOIN lh_dc_wealth_constant_dict d1
  ON d1.dict_type = 'raising_type'
  AND d1.dict_value = t.raising_type
  AND d1.valid = 1                    -- ← 规范 8: valid 过滤
LEFT JOIN lh_dc_wealth_constant_dict d2
  ON d2.dict_type = 'currency'
  AND d2.dict_value = t.raising_currency
  AND d2.valid = 1
WHERE t.valid = 1
```

**Python 实现**（使用工具库）：
```python
from data_extraction_utils import apply_dict_labels_batch

# 批量翻译
df = apply_dict_labels_batch(df, db, [
    ('raising_type', 'raising_type'),
    ('raising_currency', 'currency'),
    ('internal_rating', 'internal_rating'),
    ('open_type', 'open_type'),
])
```

### 布尔值转换（规范 7）

```python
from data_extraction_utils import convert_bool_columns

# 自动识别 is_/has_ 字段并转换
df = convert_bool_columns(df)
# is_net_worth_type: 1 → '是', 0 → '否'
```

### valid 过滤检查清单（规范 8）

✅ 每个 SQL 查询的 WHERE 条件
✅ 每个 LEFT JOIN / INNER JOIN 的关联条件
✅ 字典关联时
✅ 任何有 valid 字段的表

### sub_id 分段查询（规范 9）

```python
from data_extraction_utils import query_by_sub_ids

df = query_by_sub_ids(
    db=db,
    table_name='lh_dc_wealth_commision_charge',
    sub_ids=df_sub['sub_id'].tolist(),
    batch_size=500,
    extra_cols='sub_id, fee_date, sales_fee, custody_fee',
    where='valid = 1',
    use_log=logger
)
```

> 📖 完整规范：[数据提取规范.md](../2、业务数据导出/数据提取规范.md)
> 🛠️ 工具库：[scripts/data_extraction_utils.py](../scripts/data_extraction_utils.py)
