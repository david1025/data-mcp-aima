# -*- coding: utf-8 -*-
"""
test_c080_basic_info_adapter_os_import - basic_info 适配器 os 导入契约测试

冻结 2026-08-08 修复：`_exec_basic_info` 在构造导出文件路径时调用 `os.path.join`，
但适配器文件缺少顶层 `import os`，导致基础信息任务（任务 48：截至 2026-08-07 存续的
理财公司产品基本信息）查询成功后在导出路径构造阶段抛出
`NameError: name 'os' is not defined`。修复在适配器文件头部补充 `import os`。

校验点：
  1. 适配器源码必须包含顶层 `import os`（且位于函数定义之前）
  2. 适配器模块可被成功加载，`os` 在模块命名空间可用，`_exec_basic_info` 可调用
"""
import importlib.util
import os
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
ADAPTER_PATH = SCRIPTS_DIR / 'batch' / 'adapters' / 'basic_info.py'

# 适配器依赖 task_router（scripts/batch/）及其共享模块（scripts/），
# 与 run_task*.py 的执行引导保持一致（AI导出任务执行流程指南 §6）
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(SCRIPTS_DIR / 'batch') not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR / 'batch'))


def test_basic_info_adapter_has_top_level_os_import():
    """源码校验：适配器文件必须在顶层导入 os（杜绝 NameError 回归）。"""
    content = ADAPTER_PATH.read_text(encoding='utf-8')
    assert 'import os' in content
    # os 导入必须位于函数定义之前（顶层导入，而非函数体内局部导入）
    assert content.index('import os') < content.index('def _exec_basic_info')


def test_basic_info_adapter_module_loads_with_os():
    """运行时校验：模块加载后 os 在命名空间可用，_exec_basic_info 可正常引用。"""
    if 'adapter_basic_info' in sys.modules:
        del sys.modules['adapter_basic_info']

    spec = importlib.util.spec_from_file_location('adapter_basic_info', ADAPTER_PATH)
    assert spec is not None and spec.loader is not None

    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault('adapter_basic_info', module)
    spec.loader.exec_module(module)

    assert hasattr(module, 'os')
    assert module.os is os
    assert callable(module._exec_basic_info)
