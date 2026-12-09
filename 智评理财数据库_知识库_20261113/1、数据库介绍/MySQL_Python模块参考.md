# MySQL Python 模块参考（mydb_module.py）

> 记录 `scripts/mydb_module.py` 中所有可用的类和函数
> 供 AI 在生成数据导出脚本时引用
>
> **版本**：基于 2025-03-17 更新版本（2666 行）
> **创建日期**：2026-06-26（知识库建档期）
> **最后更新**：2026-09-25
>
> **v1.1** - 新增 [data_extraction_utils.py](../scripts/data_extraction_utils.py) 工具库说明（按 [数据提取规范.md](../2、业务数据导出/数据提取规范.md)）
>
> **v1.2** - 修正断链：模块位置由绝对路径 `E:\AI\knowledge\mydb_module.py` 改为仓库相对路径 `scripts/mydb_module.py`（2026-09-18）
>
> **v1.3** - 补充 `CMyDb.read_data(sql, params=None)` 的参数化读取接口与旧调用兼容说明（2026-09-25）

---

## 1. CMyDb 类（数据库连接与基本操作）

### 1.1 类初始化

```python
from mydb_module import CMyDb

# 方式1：通过 Param_Data.py 中的 dbname 初始化
db = CMyDb(dbname='lh_dc_wealth_investment')

# 方式2：直接传入连接字典
db = CMyDb(data_dict={
    'host': 'xxx',
    'port': 3306,
    'user': 'xxx',
    'passwd': 'xxx',
    'db': 'xxx',
    'charset': 'utf8mb4'
})
```

### 1.2 连接管理

#### `connect_db()` / `_conn()` / `reCoon()`
```python
# 连接数据库（自动重试：默认最多 2 次重试、每次间隔 2 秒，总尝试 3 次）
db.connect_db()
# 等同于
db.reCoon(num=2, stime=2)

# 连接超时阈值（默认 10 秒，数据库连接异常处理机制 v1.0）
db = CMyDb(dbname='lh_dc_wealth_investment', connect_timeout=10)

# 连接失败详情（时间戳/错误码/错误描述），供 AI 诊断
print(db.last_connect_error)
```

> ⚠️ **连接失败处理规范**：连接超时阈值、重试上限、错误原因分析、用户提示模板与失败日志，统一遵循 [数据库连接异常处理机制.md](数据库连接异常处理机制.md)。连接失败后禁止无限制重试，AI 应立即终止并按该机制诊断。

#### `__del__()`
```python
# 析构时自动关闭连接
del db
```

### 1.3 SQL 执行

#### `execute(sql)`
```python
# 执行单条 SQL（无参数）
db.execute("UPDATE product SET status=1 WHERE id=100")
```

#### `execute_query(query, args)`
```python
# 执行带参数的 SQL
db.execute_query("INSERT INTO product (id, name) VALUES (%s, %s)", [100, '产品A'])
```

#### `execute_many(query, args)`
```python
# 批量执行
data = [[1, 'A'], [2, 'B'], [3, 'C']]
db.execute_many("INSERT INTO product (id, name) VALUES (%s, %s)", data)
```

### 1.4 数据读取

#### `read_data(sql, params=None)`
```python
# 读取所有数据（返回 list of dict）；无参数调用保持兼容
result = db.read_data("SELECT * FROM product WHERE id > 100")

# 条件值通过参数绑定，不要将值格式化/拼接进 SQL 文本
result = db.read_data(
    "SELECT * FROM product WHERE id = %s",
    (100,),
)
for row in result:
    print(row['id'], row['name'])
```

`params` 为可选参数序列：省略或传入 `None` 时调用 `cursor.execute(sql)`；提供参数时调用
`cursor.execute(sql, params)`。参数绑定用于 SQL 值，不用于表名、列名等 SQL 结构。

#### `read_one(sql)`
```python
# 读取一条数据
row = db.read_one("SELECT * FROM product WHERE id = 100")
print(row)
```

### 1.5 数据保存

#### `save(table, args)`
```python
# 插入一条数据
db.save('product', {'id': 100, 'name': '产品A'})
```

#### `save_many(table, datas)`
```python
# 批量插入
data_list = [
    {'id': 1, 'name': 'A'},
    {'id': 2, 'name': 'B'},
    {'id': 3, 'name': 'C'}
]
db.save_many('product', data_list)
```

### 1.6 工具方法

#### `list2str(datas)`
```python
# 列表转字符串（用于 SQL IN 子句）
ids = [1, 2, 3]
ids_str = db.list2str(ids)  # 输出 "(1, 2, 3)"
sql = f"SELECT * FROM product WHERE id IN {ids_str}"
```

---

## 2. 数据读取函数

### 2.1 `Get_DataBase_Data` ⭐⭐⭐（最常用）

```python
def Get_DataBase_Data(
    database: CMyDb,          # 数据库连接对象
    sql: str = None,          # SQL 语句
    name: str = None,         # 数据名称（用于日志）
    parse_dates: dict = None, # 日期列处理 {列名: bool}
    use_log: MyLogger = None, # 日志对象
    blank: int = 0            # 缩进空格数
) -> pd.DataFrame:
    """
    获取数据库数据，返回 DataFrame
    - parse_dates: {列名: True/False}，True表示空日期填充为2099-12-31
    - 自动删除全空行
    - 自动记录日志
    """
```

**使用示例**：
```python
df = Get_DataBase_Data(
    database=db,
    sql="SELECT * FROM lh_dc_wealth_product LIMIT 100",
    name='母产品信息',
    parse_dates={'create_date': True, 'end_date': False},
    use_log=logger
)
```

---

## 3. 数据保存函数

### 3.1 `Save_Csv`

```python
def Save_Csv(
    data,                # DataFrame
    savefile,            # 保存目录
    savename,            # 文件名（不含后缀）
    mode,                # 'w' 或 'a'
    header,              # bool
    sep=',',             # 分隔符
    encoding='utf_8_sig', # 编码
    index=True           # 是否保留索引
):
    """保存为 CSV 文件"""
```

### 3.2 `Save_Multi_Csv` ⭐⭐

```python
def Save_Multi_Csv(
    save_count,        # itertools.count() 计数器
    save_data,         # DataFrame
    savefile,          # 保存目录
    savename,          # 文件名
    sep=',',
    encoding='utf_8_sig',
    index=False,
    use_log=None,
    msg=None,
    blank=0
):
    """
    多次保存 CSV（首次写表头，后续追加不写表头）
    使用：save_count = itertools.count(1)
    """
```

**使用示例**：
```python
import itertools
save_count = itertools.count(1)
for chunk in chunks:
    Save_Multi_Csv(
        save_count=save_count,
        save_data=chunk,
        savefile='./exports',
        savename='data'
    )
```

### 3.3 `Saves_DataFrames_To_Excel` ⭐⭐⭐（最常用）

```python
def Saves_DataFrames_To_Excel(
    savepath,           # 保存路径
    savename,           # 文件名（不含后缀）
    savedata,           # dict: {数据名称: (说明文字, DataFrame)}
    sheet_name='数据',
    speed_up=False,
    special_date_dict=None,  # {key: [日期列名列表]}
    special_num_dict=None,  # {key: [数值列名列表]}
    move_col=False,
    inplace=False,
    use_log=None
):
    """
    保存多个 DataFrame 到 Excel（自动添加免责声明 sheet）
    savedata 格式: {'表1': ('说明1', df1), '表2': ('说明2', df2)}
    """
```

**使用示例**：
```python
Saves_DataFrames_To_Excel(
    savepath='./exports',
    savename='理财产品数据_20260521',
    savedata={
        '母产品信息': ('来源：基础数据库', df_product),
        '子产品信息': ('来源：基础数据库', df_subproduct)
    },
    sheet_name='产品数据',
    use_log=logger
)
```

### 3.4 `Save_DataFrame_To_Multi_Excel` ⭐⭐

```python
def Save_DataFrame_To_Multi_Excel(
    save_data,           # DataFrame
    excelfile,           # 目录
    excelname,           # 文件名
    chunksize=100000,    # 一次读取行数
    max_rows_excel=1000000,  # 每个文件最大行数
    use_log=None,
    blank=0
):
    """
    将大 DataFrame 自动分割为多个 Excel 文件
    超过 100 万行自动分文件
    """
```

### 3.5 `Save_Data_To_Multi_Excel`

```python
def Save_Data_To_Multi_Excel(
    data,            # 迭代器
    header,
    num_files,
    total_rows,
    excelfile,
    excelname,
    chunksize=100000,
    max_rows_excel=1000000,
    use_log=None,
    blank=0
):
    """底层函数，分块写入多个 Excel"""
```

### 3.6 `Change_Csv_To_Multi_Excel`

```python
def Change_Csv_To_Multi_Excel(
    csvfile,           # CSV 文件目录
    csvname,           # CSV 文件名
    excelfile,         # 输出目录
    excelname,         # 输出文件名
    chunksize=100000,
    max_rows_excel=1000000,
    use_log=None,
    blank=0
):
    """将大 CSV 转换为多个 Excel"""
```

### 3.7 `Write_Formatted_Excel` ⭐⭐

```python
def Write_Formatted_Excel(
    df,                 # DataFrame
    writer,             # pd.ExcelWriter
    sheet_name,
    startrow=0,
    startcol=0,
    header=True,
    speed_up=False,
    if_sheet_exists='overlay',
    special_date_list=None,
    special_num_list=None,
    date_format='yyyy-mm-dd',
    datetime_format='yyyy-mm-dd hh:mm:ss',
    numeric_format='#,##0.00',
    numeric_special_format='#,##0',
    mode='a'
):
    """
    将 DataFrame 写入 Excel 并自动格式化日期/数值列
    """
```

---

## 4. 错误处理函数

### 4.1 `Try_Except2` ⭐⭐

```python
def Try_Except2(
    use_dict,           # {'product_id': ..., 'savefile': ..., 'savename': ...}
    text,               # 当前步骤名
    num=1,              # 函数返回结果数
    blank=0,
    use_log=None
):
    """
    装饰器：捕获异常并保存错误信息到 CSV
    失败时返回 None 或 (None, None, ...)
    """
```

**使用示例**：
```python
@Try_Except2(
    use_dict={'product_id': product_id, 'savefile': './errors', 'savename': 'errors'},
    text='计算指标'
)
def calculate_metric(data):
    # 可能出错的计算
    return result
```

### 4.2 `Try_Except4`

```python
def Try_Except4(
    use_id,             # 标识符
    text,               # 步骤名
    num=1,
    use_log=None
):
    """简化版 Try_Except2（不保存到文件）"""
```

### 4.3 `Error_Save2`

```python
def Error_Save2(
    product_id,         # 标识符
    e,                  # 异常对象
    text='',            # 步骤名
    savefile='./',      # 保存目录
    savename='错误信息'  # 文件名
):
    """保存错误信息到 CSV"""
```

---

## 5. 数据对比函数

### 5.1 `DataFrame_Compare` ⭐⭐⭐

```python
def DataFrame_Compare(
    data1, data2,
    check_rows=True,
    keywords=None,        # 关键列名列表
    order=False,          # 是否要求顺序
    keep_digit=8,
    sign=',',
    statement1='',
    statement2='',
    to_excel=False,
    savepath='.\\\\',
    savename='对比结果',
    inplace=False,
    output=True,
    use_log=None
) -> dict:
    """
    对比两个 DataFrame 的差异
    返回 dict:
      - 'rows1_extra': data1 多出的行
      - 'rows2_extra': data2 多出的行
      - 列名: 该列的差异数据
    """
```

### 5.2 `Series_Compare`

```python
def Series_Compare(
    data1, data2,
    order=False,
    keep_digit=8,
    sign=',',
    to_excel=False,
    output=True
):
    """对比两个 Series"""
```

---

## 6. 文件操作函数

### 6.1 `FileCheck`

```python
def FileCheck(filepath, blank=0):
    """检查路径，不存在则创建（支持 'xxx/{}' 占位符）"""
```

### 6.2 `SaveFileCheck` ⭐

```python
def SaveFileCheck(
    pathname,
    filename,
    filetype='.xlsx',
    blank=0,
    show=False
):
    """
    规范化文件路径和名称
    返回: (result_path, result_file)
    """
```

### 6.3 `With_Temporary_Path`

```python
def With_Temporary_Path(path, blank=0, use_log=None):
    """使用临时路径"""
```

### 6.4 `Manage_File`

```python
def Manage_File(file_path, file_name, use_log=None, update=False):
    """管理文件（复制、移动、删除等）"""
```

---

## 7. 时间格式化函数

### 7.1 `Format_Content_Begin` ⭐⭐⭐

```python
def Format_Content_Begin(
    text='数据读取',
    use_log=None,
    sign='-',
    num=40,
    blank=0,
    start=False
) -> datetime:
    """操作开始的时间输出，返回开始时间"""
```

### 7.2 `Format_Content_Begin2`

```python
def Format_Content_Begin2(
    starttime,           # 之前保存的开始时间
    text='数据读取',
    sign='-',
    num=40,
    blank=0,
    start=False,
    use_log=None
):
    """使用已有开始时间的输出"""
```

### 7.3 `Format_Content_End` ⭐⭐⭐

```python
def Format_Content_End(
    starttime,
    text='数据读取',
    use_log=None,
    log_type=None,       # 'info', 'warning', 'error'
    sign='-',
    num=40,
    blank=0,
    endtext=False
):
    """操作结束的时间输出"""
```

### 7.4 `Format_Progress`

```python
def Format_Progress(
    start_time,
    already,
    total,
    blank=0,
    use_log=None
):
    """进度条输出"""
```

### 7.5 `Format_Seconds`

```python
def Format_Seconds(seconds: float) -> str:
    """秒数格式化为 'X分Y秒'"""
```

### 7.6 `TimeCompute2`

```python
def TimeCompute2(text1, num=0, use_log=None):
    """装饰器：记录函数执行时间（详细版）"""
```

### 7.7 `TimeCompute4`

```python
def TimeCompute4(text1, num=0):
    """装饰器：记录函数执行时间（简化版）"""
```

---

## 8. 值保存/加载函数

### 8.1 `Save_Value` ⭐

```python
def Save_Value(
    save_file,            # 目录
    save_name,            # 文件名
    save_list=None,       # 要保存的变量列表
    save_statement=None,  # 说明文字
    sign='-',
    num=40,
    blank=0,
    show=True,
    use_log=None
):
    """
    使用 pickle 保存变量到文件
    文件结构: [操作日期, 操作时间, 说明, 数据1, 数据2, ...]
    """
```

### 8.2 `Load_Value` ⭐

```python
def Load_Value(
    save_file,
    save_name,
    save_num=1,          # 要加载的数据数量
    blank=0,
    sign='-',
    num2=40,
    show=True,
    use_log=None,
    error_log=None
) -> list:
    """从 pickle 文件加载变量"""
```

**使用示例**：
```python
# 保存
Save_Value('./cache', 'my_data', save_list=[df1, df2, df3], save_statement='中间结果')

# 加载
results = Load_Value('./cache', 'my_data', save_num=3)
df1, df2, df3 = results
```

---

## 9. 工具函数

### 9.1 `extract_numbers`

```python
def extract_numbers(s: str, return_first=True) -> float:
    """从字符串中提取数字"""
```

### 9.2 `Return_Empty_Result`

```python
def Return_Empty_Result(
    columns_list: list,
    Is_Series: bool = False,
    index_name: str = None
):
    """
    返回空的 DataFrame 或 Series（用于 SQL 无结果时）
    """
```

### 9.3 `ChunkedDataFrame`

```python
class ChunkedDataFrame:
    """包装 DataFrame 为可分块迭代的对象"""
    def __init__(self, df, chunksize):
        pass
    def __iter__(self):
        # 返回 (chunk_idx, chunk) 迭代器
        pass
    def __len__(self):
        return self.total_chunks
```

---

## 10. AI 编程建议

### 10.1 标准数据导出模板

```python
import mydb_module as mm
import my_log
from Param_Data import DataBaseParam

# 1. 初始化日志
logger = my_log.MyLogger(name='数据导出')

# 2. 连接数据库
db = mm.CMyDb(dbname='lh_dc_wealth_investment')

# 3. 读取数据
sql = """
SELECT * FROM lh_dc_wealth_product 
WHERE product_id IN ('xxx', 'yyy')
"""

df = mm.Get_DataBase_Data(
    database=db,
    sql=sql,
    name='母产品信息',
    parse_dates={
        'create_date': True,   # 空日期填充为2099-12-31
        'end_date': False      # 保留空值
    },
    use_log=logger
)

# 4. 保存到 Excel
mm.Saves_DataFrames_To_Excel(
    savepath='./exports',
    savename='产品信息_20260521',
    savedata={
        '产品信息': ('来源：基础数据库lh_dc_wealth_investment', df)
    },
    sheet_name='产品数据',
    use_log=logger
)
```

### 10.2 大数据量分块导出模板

```python
import itertools
import pandas as pd
import mydb_module as mm

# 1. 分块读取
CHUNK_SIZE = 100000
save_count = itertools.count(1)

# 2. SQL 用 LIMIT/OFFSET 分块
total_sql = "SELECT COUNT(*) as cnt FROM your_table"
total = db.read_one(total_sql)['cnt']

for offset in range(0, total, CHUNK_SIZE):
    sql = f"SELECT * FROM your_table LIMIT {CHUNK_SIZE} OFFSET {offset}"
    df = mm.Get_DataBase_Data(
        database=db,
        sql=sql,
        name=f'分块_{offset}',
        use_log=logger
    )
    mm.Save_Multi_Csv(
        save_count=save_count,
        save_data=df,
        savefile='./exports',
        savename='big_table'
    )
```

### 10.3 年份分表读取模板

```python
# 识别年份分表
years = [2020, 2021, 2022, 2023, 2024]
dfs = []
for year in years:
    table_name = f'lh_dc_wealth_table_{year}'
    sql = f"SELECT * FROM {table_name}"
    df = mm.Get_DataBase_Data(
        database=db,
        sql=sql,
        name=f'年份_{year}',
        use_log=logger
    )
    dfs.append(df)

# 合并
all_data = pd.concat(dfs, ignore_index=True)
```

---

## 11. 完整函数索引（按行号）

| 函数/类 | 行号 | 用途 |
|--------|------|------|
| `CMyDb` 类 | 88 | 数据库连接主类 |
| `TimeCompute2` | 288 | 时间装饰器（详细版） |
| `TimeCompute4` | 346 | 时间装饰器（简化版） |
| `Get_DataBase_Data` | 367 | ⭐ 数据读取主函数 |
| `Save_Csv` | 457 | 单文件 CSV 保存 |
| `Save_Multi_Csv` | 480 | ⭐ 多块 CSV 保存 |
| `ChunkedDataFrame` | 518 | DataFrame 分块包装 |
| `Save_Data_To_Multi_Excel` | 544 | 分块 Excel 写入 |
| `Save_DataFrame_To_Multi_Excel` | 639 | ⭐ 大 DataFrame 分割 |
| `Change_Csv_To_Multi_Excel` | 696 | CSV 转多 Excel |
| `Try_Except2` | 799 | ⭐ 装饰器：异常保存 |
| `Try_Except4` | 851 | 装饰器：异常处理 |
| `Error_Save2` | 895 | 错误信息保存 |
| `Return_Empty_Result` | 918 | 返回空结果 |
| `Save_Value` | 942 | ⭐ pickle 保存变量 |
| `Load_Value` | 1005 | ⭐ pickle 加载变量 |
| `Format_Content_Begin` | 1129 | ⭐ 操作开始输出 |
| `Format_Content_Begin2` | 1167 | 操作开始（带时间） |
| `Format_Content_End` | 1208 | ⭐ 操作结束输出 |
| `FileCheck` | 1283 | 文件夹检查 |
| `SaveFileCheck` | 1311 | ⭐ 文件路径规范化 |
| `Write_Formatted_Excel` | 1359 | ⭐ 格式化 Excel 写入 |
| `Saves_DataFrames_To_Excel` | 1559 | ⭐⭐ 多 DataFrame 保存 |
| `DataFrame_Compare` | 1849 | ⭐⭐ DataFrame 对比 |
| `Series_Compare` | 2087 | Series 对比 |
| `With_Temporary_Path` | 2265 | 临时路径 |
| `Format_Seconds` | 2330 | 秒数格式化 |
| `Format_Progress` | 2361 | 进度条 |
| `extract_numbers` | 2422 | 提取数字 |
| `Test_Csv_Save_Load` | 2511 | 测试 |
| `Manage_File` | 2634 | 文件管理 |

---

## 12. 最佳实践

1. **总是使用 `Get_DataBase_Data`** 而不是直接用 `pd.read_sql`+`db.read_data`（自动处理日期、记录日志）
2. **大表使用 `Save_DataFrame_To_Multi_Excel`** 自动分文件
3. **保存中间结果用 `Save_Value/Load_Value`**（pickle 格式）
4. **装饰器用 `Try_Except2`** 自动捕获和记录错误
5. **多 DataFrame 合并用 `Saves_DataFrames_To_Excel`** 一次写入多个 sheet
6. **目录管理用 `FileCheck/SaveFileCheck`** 统一处理
7. **时间日志用 `Format_Content_Begin/End`** 模板

---

## 🏷️ 标签

- #mydb_module #Python模块
- #数据库操作 #数据导出
- #AI编程参考

---

## 🆕 v1.1 新增：data_extraction_utils 工具库

> 配合 [数据提取规范.md](../2、业务数据导出/数据提取规范.md) 提供的工具函数

### 工具库位置

`career/职业经验/数据库架构/scripts/data_extraction_utils.py`

### 核心函数列表

| 函数 | 用途 | 对应规范 |
|------|------|----------|
| `yes_no(v)` | 布尔值转 是/否 | 规范 7 |
| `convert_bool_columns(df)` | 自动转换 is_/has_ 字段 | 规范 7 |
| `query_by_sub_ids(db, table, sub_ids, ...)` | 分段查询 sub_id | 规范 9 |
| `query_by_ids(db, table, ids, id_col, ...)` | 通用分段查询 | 规范 9 |
| `query_one_per_group(db, ...)` | 每组取首条 | 规范 2/3 |
| `get_main_sub_product(db, code, sale_code)` | 主份额子产品 | 规范 2 |
| `get_dict_labels(db, type)` | 字典标签 | 规范 6 |
| `apply_dict_labels(df, db, type, col)` | 应用翻译 | 规范 6 |
| `apply_dict_labels_batch(df, db, mappings)` | 批量翻译 | 规范 6 |
| `get_active_sub_products(db, org_ids, date)` | 存续子产品 | 规范 1 |
| `get_active_mother_products(db, product_ids, date)` | 存续母产品 | 规范 1 |
| `keep_one_per_main_flag(df, ...)` | 合并取首条 | 规范 2 |
| `get_org_by_bank_classification(db, code)` | 机构查询 | 规范 1 |
| `preload_dicts(db, types)` | 字典预加载 | 规范 6 |
| `apply_preloaded_dicts(df, map, mappings)` | 应用预加载 | 规范 6 |

### 实战代码模板

```python
import sys
sys.path.append(r'e:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\scripts')

from data_extraction_utils import (
    query_by_sub_ids, get_dict_labels, apply_dict_labels,
    convert_bool_columns, get_active_sub_products
)
import mydb_module as mm
import my_log

logger = my_log.MyLogger(name='数据导出')
db = mm.CMyDb(dbname='lh_dc_wealth_investment')

# 1. 获取存续子产品
df_sub = get_active_sub_products(
    db, org_ids=[490, 491], target_date='2026-05-31', use_log=logger
)

# 2. 批量翻译字典
df_sub = apply_dict_labels(df_sub, db, 'raising_type', 'raising_type')
df_sub = apply_dict_labels(df_sub, db, 'internal_rating', 'internal_rating')

# 3. 转换布尔值
df_sub = convert_bool_columns(df_sub)

# 4. 分段查询费率
df_fee = query_by_sub_ids(
    db, 'lh_dc_wealth_commision_charge',
    df_sub['sub_id'].tolist(), batch_size=500, use_log=logger
)
```

> 📖 详细使用：[数据提取规范.md](../2、业务数据导出/数据提取规范.md) 附录 B
