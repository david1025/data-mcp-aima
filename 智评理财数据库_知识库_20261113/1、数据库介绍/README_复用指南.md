# 数据库复用指南

> **版本**：v1.5
> **创建日期**：2026-07-03
> **最后更新**：2026-09-28
> **目标读者**：需要把智评理财数据库的脚本/规范复用到其他数据库的开发者

---

## 🎯 适用场景

把本项目的脚本、规范、文档结构**复制到其他数据库**，例如：

- `career/职业经验/数据库架构/基金数据库/`
- `career/职业经验/数据库架构/信托数据库/`
- `career/职业经验/数据库架构/保险数据库/`

---

## 📋 复用清单

### 必须复制的（核心）

| 类型 | 文件 | 说明 |
|------|------|------|
| 脚本 | [scripts/kb_path.py](../scripts/kb_path.py) | 统一 sys.path 模板 |
| 脚本 | [scripts/query_engine.py](../scripts/query_engine.py) | v3.1 统一引擎 |
| 脚本 | [scripts/data_extraction_utils.py](../scripts/data_extraction_utils.py) | MySQL 规范基础工具（规范数量以《数据提取规范》为准，现行 49 项） |
| 脚本 | [scripts/base_db_field_registry.py](../scripts/base_db_field_registry.py) | 字段注册表 |
| 脚本 | [scripts/es_client.py](../scripts/es_client.py) | ES 客户端 |
| 脚本 | [scripts/excel_to_knowledge.py](../scripts/excel_to_knowledge.py) | 字典转换 |
| 脚本 | [scripts/benchmark.py](../scripts/benchmark.py) | 性能基准 |
| 脚本 | [scripts/cleanup_logs.py](../scripts/cleanup_logs.py) | 日志清理 |
| 模板 | [scripts/template_new_database.py](../scripts/template_new_database.py) | **新数据库模板** |

### 强烈建议复制（规范）

| 文档 | 说明 |
|------|------|
| [知识库_文档版本管理规范.md](知识库_文档版本管理规范.md) | 文档版本管理标准 |
| [数据提取规范.md](../2、业务数据导出/数据提取规范.md) | 49 项规范（版本以《数据提取规范》为准） |

### 可选（可改写）

| 文档 | 说明 |
|------|------|
| [README.md](../README.md) | 项目入口（**需重写**） |
| [tests/](../tests) | 单元测试（**需修改**） |
| examples/（v3.0 迁移后已移除） | 端到端示例（历史，已删除） |

---

## 🚀 复制步骤（5 分钟）

### Step 1: 创建新数据库目录（1 分钟）

```bash
# 复制脚本目录
cp -r career/职业经验/数据库架构/智评理财数据库/scripts/ \
      career/职业经验/数据库架构/基金数据库/scripts/

# 复制规范文档
cp career/职业经验/数据库架构/智评理财数据库/1、数据库介绍/知识库_文档版本管理规范.md \
   career/职业经验/数据库架构/基金数据库/

# 复制模板
cp career/职业经验/数据库架构/智评理财数据库/scripts/template_new_database.py \
   career/职业经验/数据库架构/基金数据库/scripts/quick_export.py
```

### Step 2: 修改 quick_export.py（2 分钟）

打开 [scripts/template_new_database.py](../scripts/template_new_database.py)，修改以下 4 项：

```python
# 1. 数据库名
DB_NAME = 'lh_dc_wealth_investment'  # ← 改成你的数据库

# 2. ES 配置
ES_HOST = 'http://172.17.83.197:9200'  # ← ES 地址
ES_INDEX_PREFIX = 'evaluates'  # ← 索引前缀

# 3. 字段配置
USER_FIELDS_CN = ['产品名称', '产品状态', ...]  # ← 你的字段
ES_FIELDS_BY_CATEGORY = {'main': [...], ...}  # ← 你的 ES 字段

# 4. 费率黑名单
FEE_RELATED_CN = {'费率日期', '销售费', ...}  # ← 你的费率字段
```

### Step 3: 修改 kb_path.py 路径配置（1 分钟）

打开 [scripts/kb_path.py](../scripts/kb_path.py)，修改项目根目录：

```python
# 改项目根目录（默认是 `智评理财数据库`）
def get_kb_root():
    return '.../基金数据库/'  # ← 改成新数据库
```

### Step 4: 跑测试（1 分钟）

```bash
# 单元测试（不需要数据库连接）
python tests/test_query_engine.py

# 端到端测试（需要 VPN/ES；examples/ 已随 v3.0 迁移移除，参见 scripts/ 下主题标准模块）
python scripts/batch/batch_runner.py --task-no 10   # 示例：执行任务 10
```

---

## 🔧 必改项 vs 可选项

### 🔴 必改（否则脚本不工作）

| 文件 | 必改项 |
|------|--------|
| `template_new_database.py` | DB_NAME / ES_HOST / ES_INDEX_PREFIX / USER_FIELDS_CN / ES_FIELDS_BY_CATEGORY / FEE_RELATED_CN |
| `kb_path.py` | `get_kb_root()` 返回的路径 |
| `es_client.py` | `ES_HOST` / `INDEX_PREFIX` / `CATEGORY_INDEX_MAP` |
| `data_extraction_utils.py` | 如果新数据库表名/字段名不同 |

### 🟡 建议改（文档/测试）

| 文件 | 建议改项 |
|------|---------|
| `README.md` | 项目描述、目录结构图 |
| `tests/test_query_engine.py` | 测试数据（机构 ID、字段） |
| `数据提取规范.md` | 字段映射、SQL 表名 |

### 🟢 可不改（脚本骨架）

| 文件 | 说明 |
|------|------|
| `query_engine.py` | 通用查询逻辑（无需改） |
| `cleanup_logs.py` | 通用清理脚本（无需改） |
| `benchmark.py` | 通用基准（无需改） |

---

## 📚 知识复用清单

### 必读规范

1. **[知识库_文档版本管理规范.md](知识库_文档版本管理规范.md)** - 文档版本管理标准
2. **[数据提取规范.md §规范 1-13](../2、业务数据导出/数据提取规范.md)** - MySQL 通用规范（无需改）

### 项目级规范

3. **[数据提取规范.md §规范 14-20](../2、业务数据导出/数据提取规范.md)** - ES 通用规范（**按新数据库改写**）
4. **FEE_RELATED_CN 字段列表** - 按新数据库的费率字段改
5. **DEFAULT_BASIC_FIELDS_CN** - 按新数据库的表结构改

### 流程级规范

6. **6.3 清理协议** - 复用（无需改）
7. **6.4 新脚本创建规范** - 复用（无需改）

---

## 🆚 复用 vs 复制的区别

| 复用方式 | 说明 | 适用场景 |
|---------|------|---------|
| **直接复制** | 复制整个目录，改 4 个核心配置 | 全新数据库（推荐） |
| **共享脚本** | 多个数据库共用 scripts/，各自维护 docs/ | 团队协作（不推荐） |
| **继承基类** | 抽出基类，多数据库继承 | 长期维护（过度设计） |

**推荐：直接复制**。原因：
- 每个数据库有不同的字段/规范
- 直接复制可以独立维护版本
- 项目间互不干扰

---

## 🔍 复用后的验证清单

复制完成后，请逐项验证：

- [ ] 单元测试通过：`python tests/test_query_engine.py`
- [ ] 端到端测试通过：`python scripts/batch/batch_runner.py --task-no 10`（原 examples/quick_export.py 已随 examples 目录移除）
- [ ] 输出 Excel 字段数量符合预期
- [ ] 字段填充率 ≥ 99%
- [ ] 没有 Python 警告（warnings）
- [ ] 文档版本号已更新到新数据库
- [ ] `kb_path.py` 路径配置正确
- [ ] `FEE_RELATED_CN` 包含新数据库的所有费率字段
- [ ] README 中列出的脚本数量与实际一致

---



---

## 历史变更引用

> 本文档的历史变更记录已分离到独立文档：[README_复用指南_历史变更.md](README_复用指南_历史变更.md)
>
> 包含所有修订历史、版本历史、版本变更、修改记录等内容。
