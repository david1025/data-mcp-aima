# MySQL 日志模块参考（my_log.py）

> **版本**：v1.0
> **创建日期**：2026-06-26（知识库建档期）
> **最后更新**：2026-10-13（补齐版本头三元组；CHG-20261013-009）
> 记录 `E:\AI\knowledge\my_log.py` 中自定义日志模块的使用方法
> 供 AI 在生成数据导出脚本时引用

---

## 1. 模块概述

`my_log.py` 提供自定义日志功能，相比 Python 标准 `logging`：
- ✅ 自动创建日志文件夹
- ✅ 文件名带日期时间戳
- ✅ 支持中英文混合的级别显示
- ✅ 支持彩色输出（需要 colorama）
- ✅ 与 mydb_module 完美配合

---

## 2. ChineseLevelFormatter 类

### 2.1 功能
将日志级别从英文转为中文：
- DEBUG → 调试
- INFO → 信息
- WARNING → 警告
- ERROR → 错误
- CRITICAL → 严重

### 2.2 使用
通常不需要直接使用，由 `MyLogger` 内部使用。

---

## 3. MyLogger 类 ⭐

### 3.1 初始化

```python
import my_log

logger = my_log.MyLogger(name='数据导出')
```

**参数**：
- `name` (str): 日志记录器名称

**自动行为**：
- 创建 `./日志/` 目录（如果不存在）
- 创建文件 `./日志/YYYYMMDD_HHMMSS.txt`
- 设置日志级别为 DEBUG
- 启用中文级别显示

### 3.2 日志输出方法

#### `logger.debug(msg, blank=0)`
```python
# 调试信息（紫色显示）
logger.debug('这是调试信息')
logger.debug('缩进的调试', blank=4)  # 4个空格缩进
```

#### `logger.info(msg, blank=0)`
```python
# 普通信息
logger.info('开始处理数据')
logger.info('当前进度：50%', blank=2)
```

#### `logger.warn(msg, blank=0)`
```python
# 警告（黄色显示）
logger.warn('数据格式异常，已跳过')
```

#### `logger.error(msg, blank=0)`
```python
# 错误（红色显示）
logger.error('数据库连接失败')
```

### 3.3 多行消息支持

```python
msg = """第一行
第二行
第三行"""

logger.info(msg)  # 自动识别多行
logger.info(msg, blank=4)  # 多行带缩进
```

---

## 4. 颜色常量

```python
# 在 mydb_module.py 中定义的颜色
CYAN = Fore.CYAN            # 青色
GREEN = Fore.GREEN          # 绿色
YELLOW = Fore.LIGHTYELLOW_EX  # 黄色
RED = Fore.LIGHTRED_EX      # 红色
BLACK = Fore.BLACK          # 黑色
BLUE = Fore.LIGHTBLUE_EX    # 蓝色
MEGATA = Fore.LIGHTMAGENTA_EX  # 洋红色（debug 用）
WHITE = Fore.WHITE
END = Fore.RESET            # 结束
```

**使用示例**：
```python
from mydb_module import CYAN, GREEN, YELLOW, END, init
init()
print(GREEN + '成功' + END)
print(YELLOW + '警告' + END)
```

---

## 5. 日志文件格式

```
| 时间：2026-06-26 10:30:45.123 | 函数：main              | 行号： 123 | 级别：信息   | 开始处理数据
| 时间：2026-06-26 10:30:46.456 | 函数：process_data     | 行号： 456 | 级别：调试   | 处理 1000 条
| 时间：2026-06-26 10:30:50.789 | 函数：main              | 行号： 178 | 级别：错误   | 连接失败
```

格式说明：
- `| 时间：` - 毫秒精度时间戳
- `| 函数：` - 触发日志的函数名（30 字符宽度对齐）
- `| 行号：` - 代码行号
- `| 级别：` - 中文日志级别
- `| 消息` - 用户提供的消息

---

## 6. 完整使用示例

### 6.1 基础用法

```python
import my_log

logger = my_log.MyLogger(name='数据导出')

logger.info('=' * 40)
logger.info('开始数据导出任务')
logger.info('=' * 40)

# 模拟一些处理
data = [1, 2, 3, 4, 5]
for i, item in enumerate(data):
    logger.debug(f'处理第 {i+1} 条数据：{item}', blank=2)

logger.info('处理完成，共处理 5 条')
```

### 6.2 与 mydb_module 配合

```python
import mydb_module as mm
import my_log
from Param_Data import DataBaseParam

# 初始化日志
logger = my_log.MyLogger(name='产品数据导出')

# 连接数据库
db = mm.CMyDb(dbname='lh_dc_wealth_investment')

# 使用时间装饰器
@mm.TimeCompute2('读取产品数据', use_log=logger)
def read_products():
    sql = "SELECT * FROM lh_dc_wealth_product LIMIT 100"
    df = mm.Get_DataBase_Data(
        database=db,
        sql=sql,
        name='产品数据',
        use_log=logger
    )
    return df

# 使用错误处理装饰器
@mm.Try_Except2(
    use_dict={'product_id': 'test', 'savefile': './errors', 'savename': 'errors'},
    text='保存产品数据',
    use_log=logger
)
def save_products(df):
    mm.Saves_DataFrames_To_Excel(
        savepath='./exports',
        savename='products',
        savedata={'产品': ('', df)},
        use_log=logger
    )

# 主流程
if __name__ == '__main__':
    df = read_products()
    save_products(df)
    logger.info('任务完成')
```

### 6.3 日志输出效果

```
| 时间：2026-06-26 10:30:45.123 | 函数：main              | 行号： 123 | 级别：信息   | ========================================
| 时间：2026-06-26 10:30:45.125 | 函数：main              | 行号： 124 | 级别：信息   | 开始数据导出任务
| 时间：2026-06-26 10:30:46.456 | 函数：read_products    | 行号：  45 | 级别：调试   |   处理第 1 条数据：xxx
...
| 时间：2026-06-26 10:30:50.123 | 函数：read_products    | 行号：  60 | 级别：信息   | 操作完成
| 时间：2026-06-26 10:30:50.124 | 函数：read_products    | 行号：  61 | 级别：信息   | 共使用0分0.50秒
```

同时屏幕会显示彩色输出（开发时友好）。

---

## 7. 最佳实践

### 7.1 每个脚本一个 logger
```python
logger = my_log.MyLogger(name='唯一标识名')
# 推荐命名：数据名+日期
logger = my_log.MyLogger(name='产品数据_20260521')
```

### 7.2 重要操作都加日志
```python
logger.info('开始任务')
logger.info(f'处理 {len(data)} 条数据')
logger.info('保存到 Excel')
logger.info('任务完成')
```

### 7.3 错误立即记录
```python
try:
    result = some_operation()
except Exception as e:
    logger.error(f'操作失败：{e}')
    raise
```

### 7.4 多脚本日志归集
- 所有日志自动保存到 `./日志/` 目录
- 文件名带时间戳，不会覆盖
- 可按时间排序查看历史

---

## 8. 常见问题

### Q1: 日志文件太多怎么办？
A: 定期清理 `./日志/` 目录，或在 `MyLogger.__init__` 中添加文件大小/数量限制。

### Q2: 不想显示在屏幕？
A: 当前版本默认同时输出到屏幕和文件。如果不需要屏幕输出，可以修改 `MyLogger` 类，注释掉 print 语句。

### Q3: 想自定义日志格式？
A: 修改 `MyLogger.__init__` 中的 `file_format` 变量。

### Q4: 日志文件路径想改？
A: 修改 `MyLogger.__init__` 中的：
```python
if not os.path.exists(r'./日志/'):
    os.makedirs(r'./日志/')
```

---

## 9. 注意事项

⚠️ **使用前需要安装**：
```bash
pip install colorama  # 彩色输出
```

⚠️ **日志文件位置**：
- 默认在脚本执行目录下创建 `./日志/` 文件夹
- 如果脚本在不同目录执行，会产生多个日志目录

⚠️ **日志文件会累积**：
- 每次运行都会创建新文件
- 长期运行建议定期归档或清理

---

## 🏷️ 标签

- #my_log #Python日志
- #自定义日志 #MyLogger
- #AI编程参考
