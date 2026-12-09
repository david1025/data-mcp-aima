#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""test_specified_product_rule_r107 - R107 指定产品匹配结果提醒 单元测试

运行方式：
  python tests/test_specified_product_rule_r107.py
  或
  python -m pytest tests/test_specified_product_rule_r107.py -v
"""
import importlib.util
import os
import sys
import unittest

import pandas as pd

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

from scripts.check_rules import load_all_rules, RULE_REGISTRY
from scripts.check_rules.base_rule import CheckContext
from scripts.check_rules.specified_product_rules import check_specified_product_reminder


class TestR107(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        load_all_rules()

    def test_rule_registered(self):
        self.assertIn('R107', RULE_REGISTRY)

    def test_no_reminder_is_skipped(self):
        df = pd.DataFrame([{'登记编码': 'Z1', '发行机构销售代码': 'S1', '实际募集情况说明': ''}])
        ctx = CheckContext(product_scope={})
        r = check_specified_product_reminder(df, ctx)
        self.assertTrue(r.passed)
        self.assertTrue(getattr(r, 'is_skipped', False))

    def test_all_clear_passes(self):
        df = pd.DataFrame([{'登记编码': 'Z1', '发行机构销售代码': 'S1', '实际募集情况说明': ''}])
        ctx = CheckContext(product_scope={'specified_product_reminder': {
            'unmatched': [], 'ambiguous': [], 'duplicates': [], 'raising_failed': []}})
        r = check_specified_product_reminder(df, ctx)
        self.assertTrue(r.passed)
        self.assertEqual(len(r.anomalies), 0)

    def test_three_categories_trigger(self):
        df = pd.DataFrame([{'登记编码': 'Z1', '发行机构销售代码': 'S1', '实际募集情况说明': '募集失败'}])
        ctx = CheckContext(product_scope={'specified_product_reminder': {
            'unmatched': [{'登记编码': 'Z9'}],
            'ambiguous': [{'登记编码': 'Z8', '发行机构销售代码': 'SC1'}],
            'duplicates': ['Z1|S1'],
            'raising_failed': [],
        }})
        r = check_specified_product_reminder(df, ctx)
        self.assertFalse(r.passed)
        self.assertEqual(len(r.anomalies), 3)
        self.assertEqual(r.summary['unmatched_count'], 1)
        self.assertEqual(r.summary['duplicate_count'], 1)


if __name__ == '__main__':
    unittest.main()
