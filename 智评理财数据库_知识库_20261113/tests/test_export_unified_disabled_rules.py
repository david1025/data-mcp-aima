#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""test_export_unified_disabled_rules - export_unified_excel 支持 disabled_rules 透传（向后兼容）

运行方式：
  python tests/test_export_unified_disabled_rules.py
  或
  python -m pytest tests/test_export_unified_disabled_rules.py -v
"""
import importlib.util
import inspect
import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(PROJECT_ROOT, 'scripts')
_KB_PATH_FILE = os.path.join(SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

from scripts import query_engine


class TestExportUnifiedDisabledRules(unittest.TestCase):
    def test_param_exists_with_none_default(self):
        sig = inspect.signature(query_engine.export_unified_excel)
        self.assertIn('disabled_rules', sig.parameters)
        self.assertIsNone(sig.parameters['disabled_rules'].default)


if __name__ == '__main__':
    unittest.main()
