"""
智评理财数据库 - 工具脚本包

版本: v3.1
创建日期: 2026-07-03
最后更新: 2026-10-09（版本元数据对齐；v3.1 双身份机制修订于 2026-08-13）

让 scripts/ 目录下的所有脚本可作为 Python 包导入。

使用：
    from scripts import query_engine, es_client, data_extraction_utils
    from scripts.query_engine import mysql_query_basic_info
    from scripts.es_client import get_es_client

等价于：
    sys.path.insert(0, '...')
    import query_engine
    import es_client
"""

__version__ = '3.1.0'

import importlib as _importlib
import os as _os
import sys as _sys

# v3.1（2026-08-13）：单例模块双身份统一（root-cause 修复）
#   背景：业务模块内部以裸名导入（from confirmation_status import ...），而测试以包名导入
#   （from scripts.confirmation_status import ...）。同一物理文件被加载两次 → 进程级单例
#   （确认记录、任务需求描述、任务计时）出现双实例：A 处注册、B 处读取为空。
#   处置：本包被导入时，先把 scripts 目录加入 sys.path，再以裸名加载单例模块，并让包名
#   （scripts.xxx）指向同一模块对象，保证两种导入方式共享同一实例。
_SCRIPTS_DIR = _os.path.dirname(_os.path.abspath(__file__))
if _SCRIPTS_DIR not in _sys.path:
    _sys.path.insert(0, _SCRIPTS_DIR)
for _singleton in ('confirmation_status', 'task_timing', 'table_whitelist'):
    _pkg_name = f'{__name__}.{_singleton}'  # scripts.confirmation_status
    if _pkg_name not in _sys.modules and _singleton not in _sys.modules:
        try:
            _importlib.import_module(_singleton)  # 先以裸名加载
        except Exception:
            pass  # 加载失败不阻塞包导入，由各模块自带引导兜底
    if _singleton in _sys.modules:
        _sys.modules[_pkg_name] = _sys.modules[_singleton]

# 暴露常用模块（方便 `from scripts import ...`）
from . import (
    kb_path,
    es_client,
    query_engine,
    data_extraction_utils,
    base_db_field_registry,
    cleanup_logs,
    excel_to_knowledge,
    benchmark,
)

# 数据库与日志底层模块（2026-07-22 从 E:\AI\knowledge 迁入）
# 使用方式：from scripts import mydb_module, my_log, Param_Data
# 若数据库连接需要账号密码，请确保已设置以下环境变量：
#   LH_DC_WEALTH_INVESTMENT_PASSWORD
#   LH_DC_TRUST_PASSWORD
from . import (
    mydb_module,
    my_log,
    Param_Data,
)

__all__ = [
    'kb_path',
    'es_client',
    'query_engine',
    'data_extraction_utils',
    'base_db_field_registry',
    'cleanup_logs',
    'excel_to_knowledge',
    'benchmark',
    # 数据库/日志底层模块
    'mydb_module',
    'my_log',
    'Param_Data',
]
