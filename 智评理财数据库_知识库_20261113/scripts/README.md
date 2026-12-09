# scripts/ - 智评理财数据库工具脚本

> **版本**：v7.50
> **创建日期**：2026-07-03
> **最后更新**：2026-11-13（代码区计数同步：补登 2026-11-09 新增「胜率计算」业务主题（第 20 类）的 `export_win_rate.py` / `win_rate_utils.py` / `test_win_rate.py` / `batch/adapters/win_rate.py` 与 `check_rules/win_rate_rules.py`（R110-R114）；按 2026-11-13 运行时实测校准：check_rules **26→27 个 .py**、注册规则 **119→124 条**、顶层 .py **160→163**、`test_*.py` **48→50**、adapters **19→20**、`TASK_CATEGORY_MAP` **20 类**；未来主编号起点 **R115**）
> **上一版**：2026-11-06（代码区文档一致性修复：按 2026-11-06 实测校准顶层/测试/适配器/规则计数；补登产品机构共享模块与 `product_org_rules.py`（R108/R109）；CHG-20261106-001）
> **更早**：2026-10-13（P2 遗留项：`export_data_dictionary.py` 版本 v1.2→v1.2.1（ES 字典数据源行改随 `field_maps.ES_HOST` 路由）；`batch/task_router.py` 注释「第16/17类」口径校正；CHG-20261013-009）
> **脚本数量**：163 个顶层 .py（按 `scripts/*.py` 实时统计，含 `__init__.py` 与 `test_*.py` 50 个，2026-11-13 实测）+ 27 个 check_rules 子模块 + 6 个 batch 子模块（另含 adapters/ 20 个适配器 + tests/ 21 个测试）+ 4 个 vertical 子模块 + index_calculate/ 65 个 + supplementary_calc/ 7 个 + tools/ 2 个
> **运行时注册规则数**：124 条（`check_rules.list_rules()` 运行时核对；主编号 R001-R114 缺 R066-R068 共 111 条（含 2026-09-09 新增 R079、2026-09-10 新增 R080-R089、2026-09-14 新增 R092 新增份额成立日期一致性检查、2026-09-15 新增 R093 最短持有期限为1天须为活期类检查 / R094 新增份额与初始份额互斥检查、2026-09-16 新增 R095 导出源表表白名单合规检查、2026-09-17 新增 R096 数据日期早于产品实际成立日期检查 / R097 逐日宽表首日空值与序列连续性核查 / R098 逐日宽表存续右边界（到期日后仍有值）核查、2026-09-21 新增 R099 现金管理类产品必须为公募产品、2026-09-22 新增 R100 货架层级非空与父级完整性检查、2026-09-23 新增 R101 最大回撤时间字段配对完整性检查 / R102-R106 浮动费率主题检查、2026-09-24 新增 R107 指定产品匹配结果提醒、2026-11-02 新增 R108 产品机构多机构合并字段对齐 / R109 机构ID与名称成对完整性、2026-11-09 新增 R110-R114 胜率计算主题检查），另含 `R_DE_*`（3）/ `R_NON_xxx`（8）/ `R_UNQ_*`（2）共 13 条特殊命名规则）
> **治理约束**：所有脚本统一采用 `importlib.util + kb_path` 动态引导，严禁手写 `sys.path.insert()` 路径注入（详见下方"统一引导规范"；**自部署脚本**改用"受限目录解析器"）
> **标准化资源管理**：本目录是**唯一代码目录**（通用框架 + 主题标准模块 + 批量框架 + 纵向索引工具统一在此），任务专属单次代码严禁入内（详见下方"标准化资源管理"章节）

---

## 🧭 统一引导规范（所有新增/修订脚本必须遵守）

任何脚本导入本目录共享模块前，必须通过 `kb_path` 动态引导（禁止手写 `sys.path.insert` 拼接 `scripts/` 路径）。

### scripts/ 根目录模块（直接同目录引导）

```python
import importlib.util
import sys
import os

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_THIS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

# 之后即可直接导入 scripts/ 下共享模块
import mydb_module as mm
from query_engine import mysql_query_basic_info, export_unified_excel
```

### scripts/batch/ 与 scripts/vertical/ 子目录模块（向上一级引导）

子目录模块与 `kb_path.py` 差一级目录，引导时向上一级：

```python
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_THIS_DIR, '..', 'kb_path.py')   # ← 子目录差异点
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

# 之后即可直接导入 scripts/ 下共享模块（batch/vertical 内部模块可相互 import）
```

> **跨目录引用**：scripts/ 内部模块之间经 kb_path 引导后直接 `import` 即可；scripts/batch/、scripts/vertical/ 等子目录模块引用 scripts/ 根模块时使用上方"向上一级引导"。**外部脚本**（任务专属单次代码，存放于 `6、批量测试/测试数据/<主题>/<任务N、名称>/` 或 `exports/{项目名称}/`）引用 scripts/ 模块时，应通过 `importlib.util` 按文件路径显式加载 `scripts/kb_path.py` 引导（见 `_load_local_module` 模式），不得通过 `sys.path.insert` 注入路径。
> **兼容变量**：既有脚本保留的 `_THIS_DIR`、`_SCRIPTS_DIR`、`_KB_ROOT`、`_PROJECT_ROOT`、`SCRIPTS_DIR` 等兼容变量可继续保留，但不得再用于 `sys.path.insert` 注入。

### 自部署脚本的受限目录解析器（2026-09-17 新增）

**适用场景**：脚本会被复制到**仓库之外**的目录独立运行，且其依赖模块使用**同目录绝对导入**（如 `import mydb_module`）。
典型：`index_calculate/` 的两个入口 `table_runner.py` / `version_runner.py` 由流程复制进各「版本目录」执行——
此时**无法使用 `kb_path`**（该环境没有 `scripts/`），但**同样禁止** `sys.path.insert(0, HERE)`：它会把本目录
**永久**置于全局搜索路径最前，导致 ① 同名模块劫持（`index_calculate/mydb_module.py` 与 `scripts/mydb_module.py` 同名）；
② 被别的模块 import 时同样生效（调用即污染）；③ 无配对移除、顺序敏感。

**合规替代**：用 `sys.meta_path` **受限目录解析器**按需解析本目录内的顶层模块名，**完全不修改 `sys.path`**：

```python
import importlib.machinery
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


class _LocalDirFinder:
    """仅从指定目录按名解析顶层模块的导入器（不修改 sys.path）"""

    def __init__(self, directory):
        self.directory = directory

    def find_spec(self, fullname, path=None, target=None):
        if '.' in fullname:
            return None
        file_path = os.path.join(self.directory, fullname + '.py')
        if os.path.isfile(file_path):
            return importlib.util.spec_from_file_location(fullname, file_path)
        return None


def _install_local_dir(directory):
    """防重幂等；置于 PathFinder 之前以保持"本目录优先"语义"""
    if any(isinstance(f, _LocalDirFinder) and f.directory == directory for f in sys.meta_path):
        return
    for index, finder in enumerate(sys.meta_path):
        # sys.meta_path 中的 PathFinder 是**类对象**（非实例），须同时判断标识与名称
        if (finder is importlib.machinery.PathFinder
                or isinstance(finder, importlib.machinery.PathFinder)
                or getattr(finder, '__name__', '') == 'PathFinder'):
            sys.meta_path.insert(index, _LocalDirFinder(directory))
            return
    sys.meta_path.append(_LocalDirFinder(directory))


_install_local_dir(HERE)
```

**语义等价性（已验证）**：解析器置于 `PathFinder` **之前**、内置/冻结模块**之后** —— 同名时本目录仍优先
（与原 `insert(0, HERE)` 一致），但不会遮蔽内置模块、不污染调用方进程、不改动 `sys.path`。
参考实现：`index_calculate/table_runner.py`、`index_calculate/version_runner.py`（同步副本见
`.trae/skills/cyd-index-daily-check/scripts/`；`8、指标计算/{最新文档2024_2,最新文档2026_1}/` 为历史基线副本，按规范不改动）。

---

## 🗂️ 标准化资源管理（规范 37.1，2026-08-03 v6.0 更新）

### 目录职责（v6.0 架构统一后）

| 目录 | 职责 |
|------|------|
| `scripts/` | **唯一代码目录**：通用框架（基础设施/数据访问/查询引擎/确认门禁/导出交付/数据检查/指标追溯/通用工具）+ 主题标准模块（每日详情表）+ 主题单元测试 + 批量框架（batch/）+ 纵向索引工具（vertical/） |
| `2、业务数据导出/<主题>/` | 仅存 .md 文档与 README（主题底层逻辑文档），不再存放任何 .py |
| `6、批量测试/` | 仅存测试数据与任务管理：测试数据/（各主题任务导出结果 + 任务专属单次代码）、exports/、日志/、智评理财数据库_测试任务管理表.xlsx |
| `5、纵向专项索引/` | 仅存文档（横纵交叉索引、分年份表追溯等专项说明） |

### 目录准入原则

| 目录 | 允许内容 |
|------|---------|
| `scripts/` | 仅存放**全场景通用共性代码**（被 2 个及以上任务/主题引用，或属于框架/基础设施能力） |
| `exports/{项目名称}/` | 单次独立任务的导出结果 + 该任务专属单次代码 |
| `6、批量测试/测试数据/<主题>/<任务N、任务名称>/` | 批量测试任务的导出结果 + 该任务专属单次代码 |

### 严禁事项

- ❌ 禁止将任务专属单次代码（`run_task*` / `_tmp_*` / `_diag*` / `diagnose*` / `_smoke_*` 等）放入 `scripts/`
- ❌ 禁止在 `scripts/` 中新增仅服务于单一任务的个性化代码
- ❌ 禁止将任务专属代码存放至仓库根目录、`tests/` 根目录或治理控制目录

### 共享代码入库标准（进入 scripts/ 必须同时满足）

1. **全场景通用**：被 2 个及以上不同任务/主题引用，或属于框架/基础设施能力（路径、连接、引导、检查报告、确认门禁等）
2. **可复用**：具备参数化配置或抽象接口，支持跨任务复用
3. **受控**：统一采用 `importlib.util + kb_path` 动态引导，严禁手写 `sys.path.insert`

### 例外条款

共享引擎的配套单元测试（如 `scripts/test_uniqueness_checker.py` 及各主题标准模块的随附测试）允许与引擎同目录存放，不属于任务专属代码。

### 执行校验标准（开发人员严格遵循）

| # | 校验项 | 校验方式 | 达标要求 |
|---|--------|---------|---------|
| 1 | scripts 无任务专属代码 | 命名扫描 `run_task*` / `_tmp_*` / `_diag*` / `diagnose*` / `_smoke_*` | 0 命中 |
| 2 | scripts 模块引用方 ≥ 2 | 全仓库 Grep 引用统计 | 通用模块达标；基础设施/工具类豁免 |
| 3 | 任务专属代码归位 | 检查对应任务导出结果目录（批量：`6、批量测试/测试数据/<主题>/<任务N>/`；单次：`exports/{项目名称}/`） | 存在且可导入 |
| 4 | 统一引导 | 检查 `import kb_path` 且无 `sys.path.insert` | 生产代码（排除 `test_*.py`/`tests/`）清零 |

> 上述校验由契约测试 `tests/test_e002_temp_script_archive.py`、`tests/test_r100_task_code_location.py` 自动执行；`scripts/` 内统一引导扫描（手写 `sys.path.insert` 检测）由契约测试 `tests/test_no_syspath_insert_in_production.py` 自动执行（AST 静态门禁，2026-09-17 新增），当前生产代码违规清零。规则出处：[数据提取规范.md 规范 37.1](../2、业务数据导出/数据提取规范.md)。

---

## 🧩 适应性处理机制（AI 后续扩展标准动作）

本仓库采用"**统一框架 + 标准模块**"架构，AI 遇到类似场景时按以下动作复用现有通用框架，保持核心业务逻辑稳定一致：

### 新增业务主题（每日详情表导出）

1. 在 `scripts/` 根目录新建主题标准模块 `export_<主题>.py` 与 `<主题>_utils.py`，按既有主题模板（见 [export_balance.py](export_balance.py) 等）实现：顶部 `importlib.util + kb_path` 引导 → 确认门禁（`check_mandatory_gate`）→ 数据查询（`query_engine`/`mydb_module`）→ 固定样式导出（`export_unified_excel` 或主题权威函数）→ 自动数据检查 → 检查报告命名（`{export_name}_导出_{ts}` / `{export_name}_检查_{ts}`）。
2. 在 `scripts/` 根目录新建配套测试 `test_<主题>.py`，复用 `_load_local_module` 加载模式。
3. 若新增确认项/检查规则：在 `confirmation_checklist.py` / `check_rules/` 注册，并在 `theme_linkage_registry.py` 登记联动。
4. 新增契约测试 `tests/test_cXXX_*.py` 冻结统一引导、无 `sys.path.insert`、共享能力接入三项契约。

### 新增任务（复用 task_router.dispatch 路由）

- 新任务先确认是否命中既有主题标准模块（`TASK_CATEGORY_MAP` 路由到对应 `_exec_*` 适配器）；命中则零新增代码，仅补充确认项。
- 任务专属单次代码（`run_task*`/`_diag*` 等）一律存放至任务导出结果目录，严禁入 `scripts/`。

### 新增/调整统计口径

- 优先复用共享工具：`data_extraction_utils`（字典翻译/布尔转义/空值填充/收益率提取/**费率合计 `compute_rate_total`**）、`export_confirmation`（**调整幅度 `calc_adjustment_value`**）、`packing_price_utils`（打包价计算）、`uniqueness_checker`（唯一性）、`cross_db_join`（跨库关联）、`year_table_lookback`（年份分表追溯）。
- 统计口径调整只改主题标准模块内的业务函数，不改共享层，避免影响其他主题。

### 稳定性保障

- 全量回归命令：`python -m pytest tests/`（契约）+ `python -m pytest scripts/batch/tests`（批量）+ `python -m pytest scripts/test_*.py`（主题，逐个文件执行以隔离测试环境）+ `python -m pytest scripts/vertical`（纵向）。
- 任何共享层改动必须补充契约测试并保持上述全量回归全绿。

---

## 📋 顶层模块清单（163 个 .py，按 `scripts/*.py` 实时统计；下方编号仅作列举顺序，非连续总数）

### 基础设施层（8 个）

| # | 脚本 | 用途 | 版本 |
|---|------|------|------|
| 1 | [kb_path.py](kb_path.py) | 统一 sys.path 引导入口（权威引导机制） | v1.1.0 |
| 2 | [path_manager.py](path_manager.py) | 路径管理（规范 37/38/39）：导出目录、检查文件、概览文件命名唯一权威 | v1.0 |
| 3 | [field_maps.py](field_maps.py) | ES 字段映射常量集 | v1.2.0 |
| 4 | [field_value_maps.py](field_value_maps.py) | 字段值转换映射表 | v1.1.0 |
| 5 | [basic_info_fields_runtime.py](basic_info_fields_runtime.py) | `basic_info_fields.py` 统一运行时适配层（C-053） | v1.0 |
| 6 | [basic_info_fields.py](basic_info_fields.py) | 基础产品信息字段定义（迁移自 2、业务数据导出/基础产品信息/） | v1.6.0 |
| 7 | [Param_Data.py](Param_Data.py) | 参数/常量数据 | v1.0 |
| 8 | [\_\_init\_\_.py](__init__.py) | 包标识与单例模块双身份 | v3.1.0 |
| — | [connection_config.py](connection_config.py) | 本机数据库连接配置解析（机器身份 → 连接模式 OPENVPN/IP；不读凭据、不连库，2026-10-13 补登） | v1.0 |

### 数据访问层（4 个）

| # | 脚本 | 用途 | 版本 |
|---|------|------|------|
| 9 | [mydb_module.py](mydb_module.py) | MySQL 数据库连接模块（`CMyDb` 类）（含执行 SQL 采集 API：start/stop/clear/get_captured_sqls，供 R080 源侧检查） | v1.0 |
| 10 | [data_extraction_utils.py](data_extraction_utils.py) | 数据提取规范工具库（字典翻译、布尔转义、空值填充、展示收益率提取） | v3.6.0 |
| 11 | [base_db_field_registry.py](base_db_field_registry.py) | 基础数据库字段注册表 | v3.1.0 |
| 12 | [es_client.py](es_client.py) | ES 客户端 + 字段反向映射（11 个索引） | v3.1.0 |

### 查询引擎层（4 个）

| # | 脚本 | 用途 | 版本 |
|---|------|------|------|
| 13 | [query_engine.py](query_engine.py) | 统一查询引擎（推荐入口）：`mysql_query_basic_info()`（7 种 survival_type）、`export_unified_excel()` | v3.5 |
| 14 | [universal_query_engine.py](universal_query_engine.py) | 通用表查询导出引擎 | v1.4.0 |
| 15 | [cross_db_join.py](cross_db_join.py) | 跨库关联通用抽象（`CrossDbJoinSpec`/`CrossDbJoinExecutor`） | v1.0 |
| — | [export_data_dictionary.py](export_data_dictionary.py) | **数据字典生成器**（ES 当前 mapping 与保留分类分别统计；ES 实核失败停止，产出两套 md + xlsx；生成 ES 字典数据源行随 `field_maps.ES_HOST` 路由） | v1.2.1 |

### 确认与门禁层（5 个）

| # | 脚本 | 用途 | 版本 |
|---|------|------|------|
| 16 | [confirmation_checklist.py](confirmation_checklist.py) | 确认项清单唯一权威数据源（`_ITEMS`/`TOPIC_ORDER`/`MANDATORY_ITEMS` + 条件依赖/互斥分批 `CONDITIONAL_ITEMS`/`DIMENSION_*`/`get_conditional_batches` + 主题触发关键词 `get_trigger_keywords`，A0） | v1.4.2 |
| 17 | [export_confirmation.py](export_confirmation.py) | 确认函数实现（`confirm_*` 函数数量以运行时该模块实测为准） | v1.10 |
| 18 | [confirmation_inference.py](confirmation_inference.py) | 存续模式推断（`SURVIVAL_MODES` 6 种定义 + 关键词触发）+ 条件感知确认推导（`filter_applicable_confirmations`，剔除互斥不生效项） | v1.1 |
| 19 | [confirmation_status.py](confirmation_status.py) | 确认状态管理与默认值推导（批量测试链共享） | v1.0 |
| 20 | [auto_batch_confirm.py](auto_batch_confirm.py) | 自动多批次确认（超过 15 项自动分批）+ 条件感知批次（`build_checklist_batches`/`load_checklist`，先触发项后条件项） | v1.1 |

### 导出与交付层（8 个）

| # | 脚本 | 用途 | 版本 |
|---|------|------|------|
| 21 | [export_task_initializer.py](export_task_initializer.py) | 导出任务初始化（规范 36；**当前无代码引用，保留备查**） | v1.3.0 |
| 22 | [export_overview.py](export_overview.py) | 导出概览（`generate_shelf_export_overview()` 共享接口，规范 33） | v2.6.1 |
| 23 | [export_summary.py](export_summary.py) | 汇总 Sheet 写入骨架（`generate_shelf_summary_sheet()`/`select_delivery_sheet_names()`，A0） | v1.0 |
| 24 | [export_wealth_performance.py](export_wealth_performance.py) | 理财业绩导出 CLI 工具 | v1.1.0 |
| 25 | [template_new_database.py](template_new_database.py) | 新数据库导出模板（独立 CLI/模板，无代码引用） | v1.1.0 |
| 26 | [uniqueness_checker.py](uniqueness_checker.py) | 唯一性检查引擎 | v1.0 |
| 27 | [theme_linkage_registry.py](theme_linkage_registry.py) | 主题 -> 确认函数 / 检查规则联动注册表 | v1.4.3 |
| 28 | [fee_calculator.py](fee_calculator.py) | 费率合计计算（**注：现行费率合计链路为 `data_extraction_utils.compute_rate_total`；本模块当前无代码引用，保留备查**） | v1.0 |

### 数据检查层（7 个）

| # | 脚本 | 用途 | 版本 |
|---|------|------|------|
| 29 | [data_check_analyzer.py](data_check_analyzer.py) | 数据检查分析主引擎/编排器 | v1.2 |
| 30 | [check_report_generator.py](check_report_generator.py) | Markdown 主报告生成器 | v1.6 |
| 31 | [check_appendix_generator.py](check_appendix_generator.py) | Excel 附表生成器 | v1.0 |
| 32 | [check_report_runtime.py](check_report_runtime.py) | 检查报告流程层共享运行时（统一走标准检查流程；单 Sheet 出标准报告+附表，多 Sheet 出分项+汇总） | v1.1 |
| 33 | [data_corrector.py](data_corrector.py) | 底层数据自动修正（R025/R026） | v1.0 |
| 34 | [check_exemption.py](check_exemption.py) | 豁免名单管理（按需加载/比对/判定/版本控制/数据库查询） | v1.0 |
| 35 | [document_summary.py](document_summary.py) | 文档摘要与索引工具（独立 CLI/模板，无代码引用） | v1.0 |

### 指标与追溯层（3 个）

| # | 脚本 | 用途 | 版本 |
|---|------|------|------|
| 36 | [adjustment_calculator.py](adjustment_calculator.py) | 调整幅度计算（调整前后对比）（**注：现行调整幅度链路为 `export_confirmation.calc_adjustment_value`；本模块当前无代码引用，保留备查**） | v1.0 |
| 37 | [year_table_lookback.py](year_table_lookback.py) | 年份分表跨年追溯 | v1.2.0 |
| 38 | [benchmark.py](benchmark.py) | 性能基准测试 | v1.0 |

> **命名澄清（benchmark 家族，勿混用）**：`scripts/benchmark.py`（性能基准测试 CLI）、`scripts/benchmark_utils.py`（业绩比较基准共享工具）、`scripts/export_benchmark.py`（业绩比较基准导出）、`scripts/batch/adapters/benchmark.py`（业绩比较基准适配器）四者职责不同、命名近义，勿混用。

### 通用工具（4 个）

| # | 脚本 | 用途 | 版本 |
|---|------|------|------|
| 39 | [excel_to_knowledge.py](excel_to_knowledge.py) | Excel 字典 -> 知识库 | v1.0 |
| 40 | [cleanup_logs.py](cleanup_logs.py) | 日志清理脚本 | v1.0 |
| 41 | [test_uniqueness_checker.py](test_uniqueness_checker.py) | 唯一性检查引擎单元测试脚本 | v1.0 |
| 42 | [my_log.py](my_log.py) | 日志模块（`MyLogger`） | v1.0 |

> **治理工具**：[runtime_stats_check.py](runtime_stats_check.py)（v1.1，2026-08-11 新增）——运行时动态口径核对工具，读取 A0 模块（`confirmation_checklist` / `check_rules` / `basic_info_fields` / `batch.task_router`）与权威文档，输出"动态统计快照"，替代治理台账中手写维护的动态数量。运行：`python scripts/runtime_stats_check.py [--json] [--with-es]`。

### 主题标准模块（23 个，含 ES 评价主题 3 模块）

> v6.0 起，各主题导出模块（export_*.py 与 *_utils.py）自 `2、业务数据导出/<主题>/` 平铺迁入 scripts/ 根目录，主题目录仅保留 .md 文档。
> v6.1（2026-08-11）：新增每日评价结果（ES 评价数据库，第 12 个业务主题）标准模块。

| # | 脚本 | 用途 |
|---|------|------|
| 43 | [export_balance.py](export_balance.py) | 存续规模导出（原存续规模/） |
| 44 | [export_net_value.py](export_net_value.py) | 净值数据导出（原净值数据/） |
| 45 | [net_value_utils.py](net_value_utils.py) | 净值导出工具函数 |
| 46 | [export_net_value_metric.py](export_net_value_metric.py) | 净值指标计算导出（原净值指标计算/） |
| 47 | [net_value_metric_utils.py](net_value_metric_utils.py) | 指标计算工具函数 |
| 48 | [export_maturity_performance.py](export_maturity_performance.py) | 到期表现导出（原到期表现/） |
| 49 | [issue_info_utils.py](issue_info_utils.py) | 发行信息工具函数 |
| 50 | [export_fixed_fee_info.py](export_fixed_fee_info.py) | 固定费率信息导出（原固定费率信息/） |
| 51 | [export_basic_info.py](export_basic_info.py) | 基础产品信息导出（原基础产品信息/；**独立 CLI 入口，适配器走 query_engine 通用链路，不经由本模块**） |
| 52 | [export_underlying_asset_v2.py](export_underlying_asset_v2.py) | 底层资产导出 v2（原底层资产/） |
| 53 | [export_establishment_situation.py](export_establishment_situation.py) | 成立情况导出（原成立情况/） |
| 54 | [cash_mgmt_utils.py](cash_mgmt_utils.py) | 现金管理类工具函数（原现金管理类/） |
| 55 | [export_purchase.py](export_purchase.py) | 申赎情况导出（原申赎情况/） |
| 56 | [purchase_utils.py](purchase_utils.py) | 申赎工具函数（含 `merge_distributor_by_dimension` 按母/子产品维度合并代销机构唯一实现：母产品维度汇总全部 valid=1 份额、去重后顿号连接，2026-11-11） |
| 57 | [shelf_data_utils.py](shelf_data_utils.py) | 货架数据工具函数（原货架数据/） |
| 58 | [export_shelf_data.py](export_shelf_data.py) | 货架数据导出（原货架数据/） |
| 59 | [export_shelf_order_cmb.py](export_shelf_order_cmb.py) | 招商银行货架顺序导出 |
| 60 | [export_app_daily_products.py](export_app_daily_products.py) | APP 每日产品导出 |
| 61 | [app_shelf_query_engine.py](app_shelf_query_engine.py) | APP 货架查询引擎 |
| 62 | [app_shelf_query_runtime.py](app_shelf_query_runtime.py) | APP 货架查询运行时 |
| 63 | [daily_evaluation_fields.py](daily_evaluation_fields.py) | 每日评价结果：字段定义与目录分类（ES 主题） |
| 64 | [daily_evaluation_utils.py](daily_evaluation_utils.py) | 每日评价结果：数据访问层（ES 查询/合并/白名单/评分精度） |
| 65 | [export_daily_evaluation.py](export_daily_evaluation.py) | 每日评价结果：导出入口（CLI + 主流程 + 固定样式 + 标准概览） |

### 主题单元测试（50 个，随主题标准模块存放）

| # | 脚本 | 用途 |
|---|------|------|
| 66 | [test_balance.py](test_balance.py) | 存续规模导出单元测试 |
| 67 | [test_export_net_value.py](test_export_net_value.py) | 净值数据导出单元测试 |
| 68 | [test_net_value_v2131.py](test_net_value_v2131.py) | 净值数据回归测试 |
| 69 | [test_net_value_metric.py](test_net_value_metric.py) | 净值指标计算导出单元测试 |
| 70 | [test_maturity_performance.py](test_maturity_performance.py) | 到期表现导出单元测试 |
| 71 | [test_issue_info.py](test_issue_info.py) | 发行信息工具单元测试 |
| 72 | [test_fixed_fee_info.py](test_fixed_fee_info.py) | 固定费率信息导出单元测试 |
| 73 | [test_underlying_asset_v2.py](test_underlying_asset_v2.py) | 底层资产导出 v2 单元测试 |
| 74 | [test_establishment_situation.py](test_establishment_situation.py) | 成立情况导出单元测试 |
| 75 | [test_cash_mgmt_utils.py](test_cash_mgmt_utils.py) | 现金管理类工具函数单元测试 |
| 76 | [test_purchase.py](test_purchase.py) | 申赎情况导出单元测试 |
| 77 | [test_shelf_level_filter.py](test_shelf_level_filter.py) | 货架层级过滤单元测试 |
| 78 | [test_cmb_export_fixes.py](test_cmb_export_fixes.py) | 招商银行货架导出修复回归测试 |
| 79 | [test_export_shelf_order_cmb_v2.py](test_export_shelf_order_cmb_v2.py) | 招商银行货架顺序导出单元测试 |
| 80 | [test_app_shelf.py](test_app_shelf.py) | APP 货架查询单元测试 |
| 81 | [test_export_app_daily_products_red.py](test_export_app_daily_products_red.py) | APP 每日产品导出回归测试 |
| 82 | [test_export_shelf_data_red.py](test_export_shelf_data_red.py) | 货架数据导出回归测试 |
| 83 | [test_shelf_order_cmb.py](test_shelf_order_cmb.py) | 招商银行货架顺序导出单元测试 |
| 84 | [test_daily_evaluation.py](test_daily_evaluation.py) | 每日评价结果单元测试（49 用例，含 v1.1 修复回归） |
| 85 | [test_audit_fixes_v31.py](test_audit_fixes_v31.py) | 审计修复回归测试（v3.1） |
| 86 | [test_benchmark_utils.py](test_benchmark_utils.py) | 业绩比较基准工具函数单元测试 |
| 87 | [test_c046_make_anomaly_requires_df.py](test_c046_make_anomaly_requires_df.py) | 异常记录必须含 DataFrame 断言测试 |
| 88 | [test_check_fixes_multi_date.py](test_check_fixes_multi_date.py) | 多统计日期检查修复回归测试 |
| 89 | [test_confirmation_theme_field_order.py](test_confirmation_theme_field_order.py) | 主题间字段顺序确认测试 |
| 90 | [test_data_integrity_checker.py](test_data_integrity_checker.py) | 数据完整性校验器单元测试 |
| 91 | [test_investment_scope_utils.py](test_investment_scope_utils.py) | 投资范围工具函数单元测试 |
| 92 | [test_multi_date_export_utils.py](test_multi_date_export_utils.py) | 多统计日期导出工具单元测试 |
| — | [test_query_engine_target_sub_ids.py](test_query_engine_target_sub_ids.py) | 查询引擎参数化子产品 ID 查询契约测试（2026-09-28 补登） |
| — | [test_specified_product_whitelist.py](test_specified_product_whitelist.py) | 指定产品范围统一入口契约测试（specified_product_utils v1.4.0，2026-09-28 补登） |
| — | [test_win_rate.py](test_win_rate.py) | 胜率计算主题共享工具与检查规则（R110-R114）单元测试（2026-11-09 新增，2026-11-13 补登） |

> **2026-11-06 补登（产品机构主题单测，位置在 `tests/`）**：`tests/test_product_org_utils.py`（产品机构共享工具，11 用例）、`tests/test_product_org_scope_utils.py`（机构关系/范围口径解析，17 用例）随 2026-11-02 产品机构主题新增。两者位于 `tests/` 根目录而非 `scripts/`，**不计入本章节 50 个计数**，登记见 [tests/README.md](../tests/README.md) §1.3。

> **2026-08-21 修正（2026-11-13 更新）**：顶层 `test_*.py` 实际 **50 个**（2026-11-13 实测；较 49 新增 `test_win_rate.py` 胜率计算主题单测，2026-11-09 新增），其中统计链路 `test_stat_engine.py`、产品系列 `test_product_series_utils.py` 已编入 #94/#98/#100，评价报告链路 `test_report_single_product.py` 已编入"评价报告链路"分组（#101-#110）；其余归入 #66-#92 主清单。`test_drawdown_time_export.py`（指标计算回撤时间列 + R082/R101 契约，2026-09-23 新增，已编入 #125）#66-#92 清单内未列出的顶层测试还包括 `test_non_standard_asset.py`（非标资产）、`test_basic_info_fields.py`（基础产品信息字段）、`test_nav_freshness.py`（K6 净值新鲜度/R087，2026-09-10 新增）、`test_daily_series_export_utils.py`（逐日序列展示共享工具，2026-09-17 新增，已编入 #120）、`test_supplementary_bulk_engine_data.py`（净值指标补充计算批量取数加速层，2026-09-15 新增，2026-09-20 补列）。另有 2026-09-10 补登的 `test_product_selection_utils.py`、`test_stat_positive_prob.py`、`test_repair_20260909.py`（见"2026-09-10 补登模块"）。`test_uniqueness_checker.py` 仅登记于 #41（通用工具），2026-09-07 已清理其在主题单元测试清单中的重复登记。

### 统计链路层（5 个，2026-08-26 新增）

> 面向导出数据统计环节的可复用共享模块：前置流程（底稿检测/导出触发）→ 核心统计算法 → 展示排序 → 表格式布局。底层逻辑见 [3、导出数据统计/导出数据统计底层逻辑.md](../3、导出数据统计/导出数据统计底层逻辑.md)。

| # | 脚本 | 用途 | 版本 |
|---|------|------|------|
| 94 | [stat_pipeline.py](stat_pipeline.py) | 数据统计前置流程编排（数据底稿检测 + zhiping-data-export 导出触发 + 全链路入口 `run_statistics`） | v1.4.0 |
| 95 | [stat_engine.py](stat_engine.py) | 通用统计算法库（求和/计数/中位数/平均数/众数/加权均值 + 加权确认 + 验证） | v1.0 |
| 96 | [stat_sort_rules.py](stat_sort_rules.py) | 统计展示排序规则（6 维度默认秩序 + 空值置尾 + 强制排序选择） | v1.0 |
| 97 | [stat_table_format.py](stat_table_format.py) | 统计表格式规范（备注偏移/表头样式）+ 多表三布局（分sheet/横/纵） | v1.0 |
| 98 | [test_stat_engine.py](test_stat_engine.py) | 统计链路单元测试（46 用例，覆盖 4 模块） | v1.0 |

### 产品系列共享模块（2 个，2026-08-28 新增）

> 面向产品系列（一级系列 / 二级系列）导出场景的可复用共享模块：查询关联（产品层级 / 机构层级）、字段映射、机构类型判断、语境判断与标准备注。底层逻辑见 [2、业务数据导出/产品系列/产品系列导出底层逻辑.md](../2、业务数据导出/产品系列/产品系列导出底层逻辑.md)。

| # | 脚本 | 用途 | 版本 |
|---|------|------|------|
| 99 | [product_series_utils.py](product_series_utils.py) | 产品系列共享工具（系列查询/字段映射/机构类型判断/语境判断/标准备注） | v1.0 |
| 100 | [test_product_series_utils.py](test_product_series_utils.py) | 产品系列共享工具单元测试（30 用例） | v1.0 |

### 评价报告链路（10 个文件，2026-09-07 补登）

> 单产品深度评价报告生成链路：产品解析 → ES/净值数据抓取 → 内容构建 → 图表/结论 → JSON Schema → HTML 渲染输出。配套 `report_template.html` 为 HTML 渲染模板（非代码文件，随目录保留）。

| # | 脚本 | 用途 |
|---|------|------|
| 101 | [report_generator.py](report_generator.py) | 报告生成主入口/编排器 |
| 102 | [report_product_resolver.py](report_product_resolver.py) | 报告产品解析（产品定位与基础信息归集） |
| 103 | [report_es_fetcher.py](report_es_fetcher.py) | 报告 ES 数据抓取层 |
| 104 | [report_nav_fetcher.py](report_nav_fetcher.py) | 报告净值数据抓取层 |
| 105 | [report_content_builder.py](report_content_builder.py) | 报告内容构建层 |
| 106 | [report_charts.py](report_charts.py) | 报告图表生成 |
| 107 | [report_conclusion.py](report_conclusion.py) | 报告结论生成 |
| 108 | [report_json_schema.py](report_json_schema.py) | 报告 JSON Schema 定义 |
| 109 | [report_html_renderer.py](report_html_renderer.py) | 报告 HTML 渲染器（配合 report_template.html） |
| 110 | [test_report_single_product.py](test_report_single_product.py) | 单产品报告生成单元测试 |

> **说明**：scripts/ 目录下另有 `app_shelf_query_template.json`、`export_overview_历史变更.md` 等非代码文件，不属于代码模块，仅随目录保留。

> **2026-08-28 补充登记**：以下顶层 .py 实际存在但未编入 #1-#110 主清单（通用/主题/诊断模块）：`export_non_standard_asset.py`、`merge_check_report.py`（独立 CLI）、`targeted_reexport.py`、`export_sheet_constants.py`、`disclaimer_sheet.py`、`db_field_priority_registry.py`、`export_es_field_dict.py`（被 `export_data_dictionary.py` / `test_daily_evaluation.py` 引用）、`es_field_business_map.py`、`benchmark_utils.py`、`export_benchmark.py`、`multi_date_export_utils.py`、`export_investment_scope.py`、`investment_scope_utils.py`、`fill_business_category.py`、`data_integrity_checker.py`、`scoped_query_builder.py`、`version_compat.py`、`task_timing.py`、`runtime_stats_check.py`、`test_non_standard_asset.py`。其中 `task_建信理财指标_20260630.py`、`_probe_jianxin_tables.py` 为任务专属/诊断代码，违反规范 37.1 与统一引导规范，已于 2026-08-28 删除。此外 `scripts/` 下还有 `index_calculate/`、`supplementary_calc/`、`tools/` 三个子目录，已于 2026-09-07 在"子目录"章节补齐说明（v6.4）。

### 2026-09-10 补登模块（5 个，编号续 #111 起）

> 下列顶层 .py 实际存在但此前未编入 #1-#110 主清单，2026-09-10 补登。

| # | 脚本 | 用途 |
|---|------|------|
| 111 | [product_selection_utils.py](product_selection_utils.py) | 产品选择主题共享工具 |
| 112 | [test_product_selection_utils.py](test_product_selection_utils.py) | 产品选择共享工具单元测试 |
| 113 | [stat_positive_prob.py](stat_positive_prob.py) | 正收益概率统计工具 |
| 114 | [test_stat_positive_prob.py](test_stat_positive_prob.py) | 正收益概率统计单元测试 |
| 115 | [test_repair_20260909.py](test_repair_20260909.py) | 2026-09-09 修复回归测试（测试产品过滤 / 母产品统一排序 / 统计日期列序） |

### 2026-09-11 新增模块（2 个，编号续 #116 起）

> 打包价（同义：费前业绩比较基准；≠ 投资回报率）主题共享模块：打包价下限/中枢/上限 = 业绩比较基准下限/中枢/上限 + 固定管理费 + 托管费 + 销售费。底层逻辑见 [2、业务数据导出/打包价/打包价导出底层逻辑.md](../2、业务数据导出/打包价/打包价导出底层逻辑.md)。

| # | 脚本 | 用途 |
|---|------|------|
| 116 | [packing_price_utils.py](packing_price_utils.py) | 打包价共享工具（单项求和 / 单行三档 / DataFrame 批量追加 / 从库补全 enrich / 确认门禁） |
| 117 | [test_packing_price_utils.py](test_packing_price_utils.py) | 打包价共享工具单元测试（32 用例） |

### 表白名单护栏模块（1 个，2026-09-16 新增，编号续 #118 起）

> 面向《数据提取规范》规范 48「只用白名单表」的运行时护栏：白名单权威解析（唯一数据源＝《1、数据库介绍/MySQL_表清单.md》正文分组）、年份分表展开、SQL 提表、超范围识别、放行登记。被 `mydb_module.py::_guard_sql`（全部 SQL 执行入口前置阻断）与检查规则 R095 复用。

| # | 脚本 | 用途 |
|---|------|------|
| 118 | [table_whitelist.py](table_whitelist.py) | 导出表白名单运行时权威（规范 48；`mydb_module` 护栏与 R095 复用） |

### 逐日序列展示共享模块（2 个，2026-09-17 新增，编号续 #119 起）

> 面向「指定字段在日期序列（逐日宽表）形式下展示」的通用能力：逐日网格构建、成立日截断（先剔除后填充）、按日期分块组装宽表、两行表头落盘、首日空值核查、第 2 段日期序列检查（R096/R097）。底层逻辑见 [2、业务数据导出/逐日序列展示/逐日序列展示导出底层逻辑.md](../2、业务数据导出/逐日序列展示/逐日序列展示导出底层逻辑.md)；适配器 `scripts/batch/adapters/daily_series.py`（`_exec_daily_series`）。

| # | 脚本 | 用途 |
|---|------|------|
| 119 | [daily_series_export_utils.py](daily_series_export_utils.py) | 逐日序列展示共享工具（v1.3.1：`build_daily_grid` / `build_daily_matrix`（含**两端截断**与**禁填充字段自动跳过填充**）/ `build_daily_wide` / `write_daily_sheet` / `apply_cutoff` / `apply_end_cutoff` / `mask_after_end` / `is_no_fill_value` / `run_daily_series_checks` 等；`write_daily_sheet` 的 `date_cols` 含「母产品实际结束日期」） |
| 120 | [test_daily_series_export_utils.py](test_daily_series_export_utils.py) | 逐日序列展示共享工具与两段式报告回归测试 |

### 产品标签共享模块（2 个，2026-09-22 新增，编号续 #121 起）

> 面向产品标签（母产品标签 / 子产品标签）导出场景的可复用共享模块：标签字典查询、字典优先 + 模糊匹配（精确→别名→子串）、标签表查询（母/子双维度）、母/子标签两列富化、标签反向筛选与标准备注。底层逻辑见 [2、业务数据导出/产品标签/产品标签导出底层逻辑.md](../2、业务数据导出/产品标签/产品标签导出底层逻辑.md)；接入基础信息适配器（`scripts/batch/adapters/basic_info.py::_need_product_tag`）。

| # | 脚本 | 用途 |
|---|------|------|
| 121 | [product_tag_utils.py](product_tag_utils.py) | 产品标签共享工具（字典查询/模糊匹配/母·子标签富化/反向筛选/标准备注） |
| 122 | [test_product_tag_utils.py](test_product_tag_utils.py) | 产品标签共享工具单元测试（38 用例） |

### 最大回撤时间衍生字段共享模块与契约测试（2026-09-22 新增，编号续 #123 起）

> 面向「最大回撤持续时间 / 最大回撤修复时间」衍生字段：由回撤三日期（开始/结束/修复）派生两时长（**自然日天数**，不落库）——持续时间 = 结束−开始、修复时间 = 修复−结束。双口径：**统计周期** `lh_dc_wealth_max_drawdown_time_{年份}`（`{窗口}_max_drawdown_start_date`/`_end_date`/`_fix_date`）、**投资周期** `lh_dc_wealth_open_period_max_drawdown`（`period_max_drawdown_start_date`/`_end_date`/`_fix_date`）。底层逻辑见 [2、业务数据导出/净值指标计算/净值计算指标导出底层逻辑.md](../2、业务数据导出/净值指标计算/净值计算指标导出底层逻辑.md) §2.3/§2.6 与 [净值计算指标衍生字段底层逻辑.md](../2、业务数据导出/净值计算指标衍生字段/净值计算指标衍生字段底层逻辑.md) §3；回撤时间表/日期列注册见 `net_value_metric_utils.py`（v2.6.1）。

| # | 脚本 | 用途 |
|---|------|------|
| 123 | [max_drawdown_time_utils.py](max_drawdown_time_utils.py) | 最大回撤持续时间/修复时间共享工具（双口径纯函数 + 注册表 + DataFrame 追加列 + 连库取数） |
| 124 | [test_max_drawdown_time_utils.py](test_max_drawdown_time_utils.py) | 最大回撤持续时间/修复时间共享工具单元测试（30 用例） |
| 125 | [test_drawdown_time_export.py](test_drawdown_time_export.py) | 指标计算主题回撤时间列导出契约（14 用例：列中文化/列序、R082 回撤日期非统计日期列与多族字段序、R101 回撤时间字段配对完整性，2026-09-23 新增） |

### 样例数据检查共享模块（2 个，2026-09-23 新增，编号续 #126 起）

> 面向导出前置环节「样例数据检查」：参数全部确认（最终确认）后，询问用户"是否需要导出样例数据检查"；选"是"先导出前 30 条（`_样例_` 产物）供核对，核对无误方可全量导出，有误则暂停。决策/结论以**动态确认记录**写入 `confirmation_status`（不新增 `_ITEMS` 确认项），门禁由 `dispatch()` 自动执行。配套 `query_engine.export_unified_excel(sample_rows=...)` 样例截断与 `_样例_` 命名。

| # | 脚本 | 用途 |
|---|------|------|
| 126 | [sample_data_check.py](sample_data_check.py) | 样例数据检查共享模块（决策/结论登记、`check_sample_gate`/`assert_sample_gate` 门禁、样例任务标记与 `_样例_` 路径派生） |
| 127 | [test_sample_data_check.py](test_sample_data_check.py) | 样例数据检查共享模块单元测试（23 用例：取值归一/路径派生/样例标记/门禁组合/依赖签名） |

### 浮动费率与指定产品主题模块（4 个，2026-09-24 补登，编号续 #128 起）

> 浮动费率信息（浮动管理费率 / 超额业绩报酬，数据源 `lh_dc_wealth_floating_commision_charge`）与指定产品导出（用户清单最大范围匹配）两组主题模块，2026-09-24 补登。

| # | 脚本 | 用途 |
|---|------|------|
| 128 | [export_floating_fee_info.py](export_floating_fee_info.py) | 浮动费率信息导出（浮动费率日期/来源列口径；费率上限等可选字段默认不导出，须用户主动确认） |
| 129 | [specified_product_utils.py](specified_product_utils.py) | 指定产品导出共享工具（用户清单解析 / 最大范围匹配 / 不适用规则集 / 匹配结果统一提醒构造，v1.4.1） |
| 130 | [test_floating_fee_info.py](test_floating_fee_info.py) | 浮动费率信息导出单元测试 |
| 131 | [test_specified_product_utils.py](test_specified_product_utils.py) | 指定产品导出共享工具单元测试 |

### 产品机构共享模块（2 个，2026-11-02 新增，编号续 #132 起）

> 面向「产品机构」主题（把同一产品的发行 / 代销 / 托管三类机构信息整合到一张表）：机构关系口径识别与查询范围解析、三类机构字段归并与维度整理。适配器 `batch/adapters/product_org.py`（`_exec_product_org`）走本组模块。

| # | 脚本 | 用途 | 版本 |
|---|------|------|------|
| 132 | [product_org_utils.py](product_org_utils.py) | 产品机构共享模块（发行机构沿用基础信息口径 / 代销机构沿用申赎情况口径 / 托管机构取 `product_org_relation org_role=12 & rel_type=1 & valid=1`；`fetch_product_org_base()` 按关系口径过滤范围，保留 `fetch_basic_info()` 兼容） | v1.1.0 |
| 133 | [product_org_scope_utils.py](product_org_scope_utils.py) | 产品机构「机构关系口径」解析工具（发行/代销/托管/组合关系识别、银行主机构与理财子公司解析、发行主体口径追问判断、查询范围 `org_ids` + 是否含历史） | v1.1.0 |

### 胜率计算主题模块（3 个，2026-11-09 新增，编号续 #134 起）

> 面向「胜率计算」业务主题（第 20 类，`TASK_CATEGORY_MAP`）：按「观测口径 × 比较对象 × 比较方式 × 统计周期」计算单产品胜率。胜率算法与取数统一在 `win_rate_utils.py`，导出管线在 `export_win_rate.py`，批量适配器 `batch/adapters/win_rate.py`（`_exec_win_rate`）；配套检查规则 R110-R114（`check_rules/win_rate_rules.py`）。

| # | 脚本 | 用途 | 版本 |
|---|------|------|------|
| 134 | [export_win_rate.py](export_win_rate.py) | 胜率计算导出入口（观测口径多选 / 比较对象多选 / 比较方式 / 统计周期多选；产品 × 口径 × 周期 × 对象汇总表） | v2.0.0 |
| 135 | [win_rate_utils.py](win_rate_utils.py) | 胜率共享工具（胜率纯函数、观测口径与比较对象归一化、口径规格展开与字段解析、统计区间边界、填充率汇总） | v2.0.0 |
| 136 | [test_win_rate.py](test_win_rate.py) | 胜率共享工具与 R110-R114 检查规则单元测试 | v2.0.0 |

---

## 📂 子目录

### batch/ 批量测试框架（6 个 .py + adapters/ 20 个适配器 + tests/ 21 个测试，迁移自 6、批量测试/）

| 模块 | 用途 |
|------|------|
| [batch/task_router.py](batch/task_router.py) | 任务路由与参数解析（`TASK_CATEGORY_MAP` 20 类 + 20 个 `_exec_*` 适配器） |
| [batch/task_path_config.py](batch/task_path_config.py) | 任务执行路径配置（v2.9，推荐路径 1/2） |
| [batch/task_manager.py](batch/task_manager.py) | 任务管理表读写（data_only 读取公式值、线程安全回填、领取互斥） |
| [batch/agent.py](batch/agent.py) | 单 Agent 执行循环（`TaskAgent`） |
| [batch/batch_runner.py](batch/batch_runner.py) | 批量执行主入口（`ThreadPoolExecutor` 并行，`--agents`/`--task-no`/`--dry-run`/`--summary`/`--check-confirmations`） |
| [batch/merge_engine.py](batch/merge_engine.py) | 多主题合并引擎（v1.1.0，`merge_by_product_id` + 6 条合并规则，A0） |
| [batch/adapters/](batch/adapters/) | 业务适配器（20 个主题适配器，任务代码分离策略）：`daily_evaluation.py`（每日评价结果）、`balance.py`、`net_value.py` 等；其中第 14/15 个为 `non_standard_asset.py`（非标资产）、`benchmark.py`（业绩比较基准，v1.0，委托 `export_benchmark_summary()`），第 16 个为 `daily_series.py`（逐日序列展示，`_exec_daily_series`，2026-09-17 新增），第 17 个为 `floating_fee.py`（浮动费率，`_exec_floating_fee`，2026-09-23 新增），第 18 个为 `specified_product.py`（指定产品导出，`_exec_specified_product`，2026-09-24 新增），第 19 个为 `product_org.py`（产品机构导出，`_exec_product_org`，2026-11-02 新增），第 20 个为 `win_rate.py`（胜率计算，`_exec_win_rate`，2026-11-09 新增） |

tests/ 共 21 个测试（**无 `__init__.py`**）：`test_batch_runner.py`、`test_balance_cash_dimension.py`、`test_issue_info_v2_1_14.py`、`test_merge_engine.py`、`test_parse_date_v2_1_15.py`、`test_r023_fix_v2_1_17.py`、`test_targeted_reexport.py`、`test_task_router_category_alias.py`、`test_task_router_org_type.py`、`test_underlying_product_dimension_v33.py`、`test_underlying_v2_1_18.py`、`test_v2110_fixes.py`、`test_v219_placeholders.py`、`test_non_standard_v12.py`、`test_check_report_conclusion.py`、`test_daily_series_adapter.py`（2026-09-17 新增，逐日序列展示适配器）、`test_net_value_metric_yield_table.py`（2026-09-18 新增，指标计算混合范围收益率表选择：现金管理类走复利、其他走单利）、`test_net_value_export_naming.py`（2026-09-20 实测补列，净值导出文件命名）、`test_task_router_specified_product.py`（2026-09-24 新增，指定产品导出分类注册与适配器映射）、`test_balance_adapter_fixes.py`、`test_maturity_adapter_scope_yield.py`（后 2 个为 2026-11-06 实测补列）。计数沿革：2026-08-21 修正（此前写 8 个，补列 merge_engine/targeted_reexport 2 个）；2026-08-28 再补 non_standard_v12；2026-09-07 补 test_task_router_category_alias；2026-09-10 补 test_check_report_conclusion（共 13 个）；2026-09-17 实测补列 test_balance_cash_dimension 与 test_daily_series_adapter，共 **15** 个；2026-09-18 实测补列 test_underlying_product_dimension_v33，共 **16** 个；同日补列 `test_net_value_metric_yield_table.py`（指标计算混合范围收益率表选择修复，CHG-20260918-008），共 **19** 个（2026-09-20 实测补列 `test_net_value_export_naming.py`；2026-09-24 新增 `test_task_router_specified_product.py`）；2026-11-06 实测补齐 `test_balance_adapter_fixes.py` / `test_maturity_adapter_scope_yield.py`，共 **21** 个。

运行测试（两种方式等价）：

```bash
# 从仓库根目录
python -m pytest scripts/batch/tests

# 或进入 scripts/batch/ 目录
cd scripts/batch && python -m pytest tests
```

> 批量框架说明详见 [6、批量测试/README.md](../6、批量测试/README.md) 与 [batch/task_router.py](batch/task_router.py) 模块注释。

### vertical/ 纵向专项索引工具（4 个 .py，迁移自 5、纵向专项索引/）

| 模块 | 用途 |
|------|------|
| [vertical/cross_index_registry.py](vertical/cross_index_registry.py) | 横纵交叉索引注册表 |
| [vertical/generate_cross_index.py](vertical/generate_cross_index.py) | 交叉索引生成 |
| [vertical/test_cross_index_registry.py](vertical/test_cross_index_registry.py) | 交叉索引注册表单元测试 |
| [vertical/test_year_table_lookback.py](vertical/test_year_table_lookback.py) | 年份分表跨年追溯单元测试 |

> 专项说明文档保留在 `5、纵向专项索引/`（横纵交叉索引总览、分年份表追溯方式专项底层逻辑等）。

### index_calculate/ 指标计算引擎（65 个 .py，2026-11-06 实测）

| 模块 | 用途 |
|------|------|
| [index_calculate/Main_Process.py](index_calculate/Main_Process.py) | 指标计算引擎主入口（批量编排） |
| index_calculate/ 其余模块（数量以目录实时实测为准） | 净值类指标计算引擎子模块（按指标/阶段拆分），供 `export_net_value_metric.py` 及报告链路复用 |

> **说明**：`index_calculate/test_main_process.py`（原 `Main_Process_Test.py`，2026-09-20 按 `test_*` 命名规范改名）为测试脚本，随引擎同目录保留，不计入生产模块与调用链；改名后自动落入契约测试 `test_*.py` 豁免范围（不再需要单独说明）。**2026-09-23：改名后残留的 `Main_Process_Test.py`（与 `test_main_process.py` 字节级相同的重复副本）已删除**，`index_calculate/` 由 64 → 63。

### supplementary_calc/ 净值指标补充计算（7 个 .py，2026-09-07 补登；2026-09-15 新增 1 个）

| 模块 | 用途 |
|------|------|
| supplementary_calc/ | 净值指标补充计算模块（7 个）：对主指标计算结果的补充口径计算与加工，供指标导出与报告链路复用 |
| [supplementary_calc/bulk_engine_data.py](supplementary_calc/bulk_engine_data.py) | 批量取数加速层（v1.0.0）：L1 预筛 + L2 批量取数/内存注入（运行期包装 `mydb_module.Get_DataBase_Data`，可完全回滚），消除「逐产品 7~8 条 SQL」往返；面向「从库取 sub_id → 本地引擎现算指标」链路提速，单测 `test_supplementary_bulk_engine_data.py` |

### tools/ 辅助工具（2 个 .py，2026-09-18 补登）

| 模块 | 用途 |
|------|------|
| [tools/gen_es_field_business_map.py](tools/gen_es_field_business_map.py) | ES 字段业务映射生成器（v1.5.0：人工 Excel → 分类/中文名/索引/顺序映射，校验空分类、重复键及跨索引冲突；不改原 Excel） |
| [tools/sync_index_calculate.py](tools/sync_index_calculate.py) | 指标计算引擎同步工具（把 `scripts/index_calculate/` 同步到部署版本目录，备份写入 `scripts/_sync_backup/`；本地运维工具，非导出链路依赖） |

---

## 📦 check_rules/ 规则子包（27 个 .py，运行时注册 124 条）

| # | 模块 | 用途 | 规则编号 |
|---|------|------|---------|
| 1 | [check_rules/\_\_init\_\_.py](check_rules/__init__.py) | 规则注册表与加载机制（`RULE_REGISTRY`，A0） | - |
| 2 | [check_rules/base_rule.py](check_rules/base_rule.py) | 基类与核心数据结构（`AnomalyRecord`/`CheckResult`/`CheckContext`/`CheckReport`） | - |
| 3 | [check_rules/field_constraint_rules.py](check_rules/field_constraint_rules.py) | 字段约束规则 | R001/R005/R012/R_UNQ_NET_DIMENSION/R_UNQ_NET_COMPOSITE |
| 4 | [check_rules/value_range_rules.py](check_rules/value_range_rules.py) | 值域规则 | R002/R011 |
| 5 | [check_rules/format_rules.py](check_rules/format_rules.py) | 格式规则 | R003/R004 |
| 6 | [check_rules/completeness_rules.py](check_rules/completeness_rules.py) | 完整性规则 | R006/R007/R101 |
| 7 | [check_rules/consistency_rules.py](check_rules/consistency_rules.py) | 一致性规则 | R008/R009/R010 |
| 8 | [check_rules/compliance_rules.py](check_rules/compliance_rules.py) | 合规性规则 | R013-R017 |
| 9 | [check_rules/yield_sufficiency_rule.py](check_rules/yield_sufficiency_rule.py) | 收益率充分性规则（v2.6.0 恢复启用） | R018 |
| 10 | [check_rules/additional_rules.py](check_rules/additional_rules.py) | 补充规则（含净值新鲜度一致性、净值日期与到期日一致性检查） | R019-R022, R087-R088 |
| 11 | [check_rules/business_logic_rules.py](check_rules/business_logic_rules.py) | 业务逻辑规则（含最短持有期限为1天须为活期类 R093，2026-09-15；现金管理类产品必须为公募产品 R099，2026-09-21） | R023, R024, R078, R093, R099 |
| 12 | [check_rules/data_conflict_rules.py](check_rules/data_conflict_rules.py) | 数据冲突规则 | R025-R026 |
| 13 | [check_rules/raising_type_rule.py](check_rules/raising_type_rule.py) | 募集方式规则 | R027 |
| 14 | [check_rules/maturity_consistency_rule.py](check_rules/maturity_consistency_rule.py) | 到期一致性规则 | R028 |
| 15 | [check_rules/issue_date_rules.py](check_rules/issue_date_rules.py) | 发行日期规则 | R029 |
| 16 | [check_rules/shelf_and_distributor_rules.py](check_rules/shelf_and_distributor_rules.py) | 货架与代销机构规则（含申赎情况 R062-R065、母产品维度销售对象口径 R086、底层资产分类金额与占比零值一致性 R091、货架层级非空与父级完整性 R100，2026-09-22） | R030-R065, R069-R075, R086, R091, R100 |
| 17 | [check_rules/benchmark_rules.py](check_rules/benchmark_rules.py) | 业绩比较基准与打包价规则（每产品唯一生效、中枢兜底、打包价计算一致性） | R076-R077, R085, R089-R090 |
| 18 | [check_rules/daily_evaluation_rules.py](check_rules/daily_evaluation_rules.py) | 每日评价结果规则（ES 主题） | R_DE_*（3 条特殊命名） |
| 19 | [check_rules/non_standard_asset_rules.py](check_rules/non_standard_asset_rules.py) | 非标资产规则（ES/理财公司口径，v1.2 新增） | R_NON_001~R_NON_008 |
| 20 | [check_rules/initial_share_rule.py](check_rules/initial_share_rule.py) | 母产品维度代表性子产品初始份额检查（2026-09-09 新增） | R079 |
| 21 | [check_rules/export_governance_rules.py](check_rules/export_governance_rules.py) | 导出治理规则（导出源表有效数据限制 / 导出内容用户确认来源 / 统计日期与统计指标字段序 / 在架代销起止日期空值处理 / 在架证据来源统一门禁一致性，2026-09-10 新增；导出源表表白名单合规，2026-09-16 新增，规范 48） | R080-R084, R095 |
| 22 | [check_rules/new_share_rule.py](check_rules/new_share_rule.py) | 新增份额规则（成立日期一致性 R092、与初始份额互斥 R094；2026-09-14 / 2026-09-15 新增，v1.1） | R092, R094 |
| 23 | [check_rules/temporal_consistency_rules.py](check_rules/temporal_consistency_rules.py) | 时间口径一致性规则（数据日期早于产品实际成立日期检查 / 逐日宽表首日空值与序列连续性核查 / 逐日宽表**存续右边界**「到期日后仍有值」核查；连续性只判「非空→空→非空」**内部断档**、**禁填充字段表不判连续性**；2026-09-17 新增，v1.2.0） | R096-R098 |
| 24 | [check_rules/floating_fee_rules.py](check_rules/floating_fee_rules.py) | 浮动费率主题规则（比例合理范围 / 费率上限合理性 / 浮动费用日期与到期日一致性 / 费率类型值域 / 序号组内连续性；2026-09-23 新增，2026-09-24 补 R106，v1.1） | R102-R106 |
| 25 | [check_rules/specified_product_rules.py](check_rules/specified_product_rules.py) | 指定产品匹配结果提醒规则（匹配失败 / 匹配重复 / 匹配募集失败；2026-09-24 新增，v1.0） | R107 |
| 26 | [check_rules/product_org_rules.py](check_rules/product_org_rules.py) | 产品机构主题规则（多机构合并字段对齐 / 机构ID与名称成对完整性；2026-11-02 新增，v1.0.0） | R108-R109 |
| 27 | [check_rules/win_rate_rules.py](check_rules/win_rate_rules.py) | 胜率计算主题规则（胜率值域与分母完备性 / 分子分母一致性 / 观测完备性（填充率）/ 同口径跨对象一致性 / 胜率列结构完整性；2026-11-09 新增，v2.0.1） | R110-R114 |

> **规则编号说明**：R018（收益率计算充足率，v2.6.0 恢复启用）、R066-R068（已并入 R070/R022，预留）；特殊命名规则 `R_DE_*`（3）、`R_NON_xxx`（8）、`R_UNQ_*`（2）。R079（母产品维度代表性子产品初始份额检查，2026-09-09 新增）。R080-R084（导出治理类检查，2026-09-10 新增）。R085（业绩比较基准每产品唯一生效检查，2026-09-10 新增，K4）。R086（母产品维度销售对象口径一致性检查，2026-09-10 新增，规范 40.5）。R087（净值新鲜度一致性检查，2026-09-10 新增，规范 40.6，任务级默认不启用）。R088（净值日期与到期日一致性检查，2026-09-10 新增，规范 40.7/K8）。R089（业绩比较基准中枢兜底检查，2026-09-10 新增，规范 40.8/K9′）。R090（打包价计算一致性检查，2026-09-11 新增，规范 40.9；打包价 = 业绩比较基准 + 固定管理费 + 托管费 + 销售费）。R091（底层资产分类金额与占比零值一致性检查，severity=medium，规范见《底层资产导出底层逻辑.md》§5.6）。R092（新增份额成立日期一致性检查，2026-09-14 新增；子产品实际成立日期不得早于母产品实际成立日期）。R093（最短持有期限为1天须为活期类检查，2026-09-15 新增，severity=medium，规范 40.11；=1 但开放类型≠活期型 → 须核对底层数据；与 R024 构成双向闭包）。R094（新增份额与初始份额互斥检查，2026-09-15 新增，severity=medium；两列同时为「是」→ 须核对底层数据）。R095（导出源表表白名单合规检查，2026-09-16 新增，severity=critical，规范 48）。R096（数据日期早于产品实际成立日期检查，2026-09-17 新增，severity=medium/consistency；净值/费率日期不得早于子产品实际成立日期、规模统计日期不得早于母产品实际成立日期）。R097（逐日宽表首日空值与序列连续性核查，2026-09-17 新增，severity=medium/completeness；逐日宽表首个非空日不得早于成立日期、自首个非空日起不得断档）。R098（逐日宽表存续右边界「到期日后仍有值」核查，2026-09-17 新增，severity=medium/completeness；到期日之后不得存在逐日值，与 R096「不得早于成立日」对称；到期日为空不判、缺到期日列不适用）。R102-R106（浮动费率主题检查，2026-09-23 新增：R102 比例合理范围 / R103 费率上限合理性 / R104 浮动费用日期与到期日一致性 / R105 费率类型值域；2026-09-24 补 R106 浮动费率序号组内连续性）。R107（指定产品匹配结果提醒，2026-09-24 新增，severity=medium/data_conflict；统一提醒匹配失败 / 匹配重复（同产品键多行）/ 匹配募集失败，属提醒不阻断导出）。R108（产品机构多机构合并字段对齐，2026-11-02 新增，severity=medium，模块 `product_org_rules.py`）。R109（产品机构机构ID与名称成对完整性，2026-11-02 新增，severity=minor，模块 `product_org_rules.py`）。R110（胜率值域与分母完备性，2026-11-09 新增，severity=medium/value_range）。R111（胜率分子分母一致性，2026-11-09 新增，severity=medium/consistency）。R112（胜率观测完备性（填充率），2026-11-09 新增，severity=minor/completeness）。R113（同口径跨对象一致性，2026-11-09 新增，severity=minor/consistency）。R114（胜率列结构完整性，2026-11-09 新增，severity=minor/completeness）；以上 5 条模块均为 `win_rate_rules.py`。新增主编号从 R115 开始编号（R110-R114 已被胜率计算主题占用）。规则注册数统一以 `check_rules.list_rules()` 运行时结果为准。

---

## 🚀 快速使用

### 新脚本使用模板（统一引导，scripts/ 根目录）

```python
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
my_script - 一句话描述

版本: v1.0
创建日期: 2026-08-03
"""

import importlib.util
import sys
import os

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_THIS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

import mydb_module as mm
from query_engine import (
    mysql_query_basic_info,
    export_unified_excel,
)
```

**关键点**：
1. 统一通过 `importlib.util + kb_path` 引导，禁止手写 `sys.path.insert`；scripts/batch/ 与 scripts/vertical/ 子模块将 `_KB_PATH_FILE` 改为 `os.path.join(_THIS_DIR, '..', 'kb_path.py')`
2. 导出脚本必须调用 `confirm_before_export()`（规范 28）
3. 检查规则统一从 `scripts.check_rules` 规范入口导入（兼容包 `check_rules` 仅保留为受控转发层）

---

## 📖 data_extraction_utils 关键函数

### extract_yield_range / extract_yield_value

标准化提取展示收益率字段，统一处理两类 APP 货架数据表（`lh_dc_wealth_app_daily_product_data` / `lh_dc_wealth_app_shelf_label_data`）的 `shelf_yield` 字段（原 APP 货架收益率 Top10 专项已移除，函数保留为通用提取工具）：

```python
from data_extraction_utils import extract_yield_range, extract_yield_value

extract_yield_range(shelf_yield) -> Tuple[Optional[float], Optional[float]]  # (下限, 上限)
extract_yield_value(shelf_yield, strategy='lower') -> Optional[float]        # 'lower'/'upper'/'mean'
```

| 输入 | extract_yield_range | 说明 |
|------|--------------------|------|
| `'3.5%'` | `(3.5, 3.5)` | 单值 |
| `'3.5%~4.0%'` | `(3.5, 4.0)` | 区间 |
| `None` / `NaN` / `''` | `(None, None)` | 空值 |

---

## 🗂️ 目录结构

```
scripts/
├── README.md                              ← 你正在看的文件
├── README_历史变更.md                       ← 本文档历史变更
├── kb_path.py                             ← 统一 sys.path 引导入口
├── path_manager.py                        ← 路径管理（规范 37/38/39）
├── query_engine.py                        ← 统一查询引擎
├── confirmation_checklist.py              ← 确认项清单唯一权威数据源
├── check_rules/                           ← 检查规则子包（27 个 .py，运行时 124 条，以 list_rules() 为准）
├── batch/                                 ← 批量测试框架（task_router/task_manager/agent/batch_runner + tests/ 21 个测试）
├── vertical/                              ← 纵向专项索引工具（cross_index_registry/generate_cross_index + 2 个测试）
├── index_calculate/                       ← 指标计算引擎（65 个 .py，Main_Process.py 主入口）
├── supplementary_calc/                    ← 净值指标补充计算（7 个 .py）
├── tools/                                 ← 辅助工具（2 个 .py：gen_es_field_business_map.py、sync_index_calculate.py）
├── export_balance.py                      ← 主题标准模块（存续规模）
├── export_net_value.py                    ← 主题标准模块（净值数据）
├── daily_evaluation_fields.py             ← 主题标准模块（每日评价结果·字段定义）
├── daily_evaluation_utils.py              ← 主题标准模块（每日评价结果·数据访问层）
├── export_daily_evaluation.py             ← 主题标准模块（每日评价结果·导出入口）
├── daily_series_export_utils.py           ← 主题标准模块（逐日序列展示·共享工具）
├── export_win_rate.py                     ← 主题标准模块（胜率计算·导出入口）
├── win_rate_utils.py                      ← 主题标准模块（胜率计算·共享工具）
├── ...（其余共享模块见上方清单）
└── _archive/                              ← 归档目录
    └── README.md
```

---

## 📦 归档策略

### 临时脚本（_archive/）

按 [知识库_文档版本管理规范.md §6.1](../1、数据库介绍/知识库_文档版本管理规范.md)：

| 状态 | 处理 |
|------|------|
| 临时调试脚本 | 当日内删除 |
| 一次性验证脚本 | 验证完成立即删除 |
| 早期版本脚本（_v1/_v2） | 保留 1 周，确认稳定后删除 |
| 过期/废弃脚本 | 立即删除 |
| 任务级/一次性运行脚本 | 归入任务导出结果同级目录（批量：`6、批量测试/测试数据/<主题>/<任务N>/`；单次：`exports/{项目名称}/`，见规范 37.1） |

### 长期文件

| 文件类型 | 保留期限 | 清理命令 |
|---------|---------|---------|
| 临时脚本（_archive/） | 7 天 | `rm -rf scripts/_archive/*.py` |
| 日志（脚本自动生成） | 30 天 | `python cleanup_logs.py` |
| 归档日志 | 90 天 | `python cleanup_logs.py` |
| 导出文件 | 7 天 | `python cleanup_logs.py --log-dir exports` |

---

## 🔧 维护命令

### 清理过期日志

```bash
# 预览（不执行）
python scripts/cleanup_logs.py --dry-run

# 实际清理（30 天前归档，90 天前删除）
python scripts/cleanup_logs.py
```

### 跑性能基准

```bash
python scripts/benchmark.py --database lh_dc_wealth_investment
```

### 转换 Excel 字典

```bash
python scripts/excel_to_knowledge.py
```

---

## 历史变更引用

> 本文档的历史变更记录已分离到独立文档：[README_历史变更.md](README_历史变更.md)
>
> 包含所有修订历史、版本历史、版本变更、修改记录等内容。
