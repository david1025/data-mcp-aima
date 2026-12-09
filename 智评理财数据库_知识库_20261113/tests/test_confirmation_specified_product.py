#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""test_confirmation_specified_product - 「指定产品导出确认项」主题注册 单元测试

运行方式：
  python tests/test_confirmation_specified_product.py
  或
  python -m pytest tests/test_confirmation_specified_product.py -v
"""
import importlib.util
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

from scripts import confirmation_checklist as cc


class TestSpecifiedProductConfirmation(unittest.TestCase):
    def test_topic_registered(self):
        self.assertIn('指定产品导出确认项', cc.TOPIC_ORDER)

    def test_items_present(self):
        names = [i.name for i in cc._ITEMS if i.theme == '指定产品导出确认项']
        self.assertIn('输出产品维度', names)
        self.assertIn('产品清单文件确认', names)

    def test_dimension_item_no_default(self):
        item = [i for i in cc._ITEMS if i.name == '输出产品维度'][0]
        self.assertIn('无默认', item.content)

    def test_linkage_registered(self):
        from scripts import theme_linkage_registry as tlr
        self.assertIn('指定产品导出确认项', tlr.THEME_TO_CONFIRM_FUNCS)
        self.assertIn('confirm_specified_product_dimension',
                      tlr.THEME_TO_CONFIRM_FUNCS['指定产品导出确认项'])
        self.assertIn('R107', tlr.THEME_TO_CHECK_RULES.get('指定产品导出确认项', []))


if __name__ == '__main__':
    unittest.main()
