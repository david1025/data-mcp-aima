#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""test_task_router_specified_product - 「指定产品导出」分类注册与适配器映射 单元测试

运行方式：
  cd scripts/batch
  python -m pytest tests/test_task_router_specified_product.py -v
  # 或直接运行
  python tests/test_task_router_specified_product.py
"""

import importlib.util
import os
import sys
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.dirname(_BATCH_DIR)
_ADAPTER_DIR = os.path.join(_BATCH_DIR, 'adapters')
sys.path.insert(0, _ADAPTER_DIR)
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_LOCAL_BATCH_MODULE_FILES = {
    'task_manager': ('batch', 'task_manager.py'),
    'task_router': ('batch', 'task_router.py'),
}
_LOCAL_BATCH_MODULE_PRELOADS = {
    'task_router': ('task_manager',),
}


def _load_batch_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing
    for dependency in _LOCAL_BATCH_MODULE_PRELOADS.get(module_name, ()):
        _load_batch_module(dependency)
    module_path = os.path.join(_SCRIPTS_DIR, *_LOCAL_BATCH_MODULE_FILES[module_name])
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载本地模块 {module_name}: {module_path}')
    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


class TestSpecifiedProductRegistration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.router = _load_batch_module('task_router')

    def test_category_registered(self):
        self.assertIn('指定产品导出', self.router.TASK_CATEGORY_MAP)
        self.assertEqual(
            self.router.TASK_CATEGORY_MAP['指定产品导出'][0], '_exec_specified_product')

    def test_adapter_module_registered(self):
        self.assertEqual(
            self.router._ADAPTER_MODULE_MAP['_exec_specified_product'], 'specified_product')

    def test_local_module_registered(self):
        self.assertIn('specified_product_utils', self.router._LOCAL_MODULE_FILES)

    def test_overview_config_records_no_filter_scope(self):
        import specified_product
        from export_overview import FIELD_LABELS

        config = specified_product._build_overview_config('sub', '2026-09-25')

        self.assertEqual(config['survival_type'], 'no_filter')
        self.assertEqual(config['date_method'], 'not_applicable')
        self.assertIn('not_applicable', FIELD_LABELS['date_method'])


if __name__ == '__main__':
    unittest.main()
