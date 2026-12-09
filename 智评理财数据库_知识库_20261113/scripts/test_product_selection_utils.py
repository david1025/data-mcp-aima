#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""product_selection_utils 子产品锚定模块单元测试"""
import importlib.util
import os
import sys
import unittest
from unittest import mock

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_SCRIPT_DIR)
_KB_PATH_FILE = os.path.join(_SCRIPT_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402


def _load_local_module(module_name: str, relpath: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing
    module_path = os.path.join(_KB_ROOT, relpath)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载本地模块 {module_name}: {module_path}')
    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


ps = _load_local_module('product_selection_utils', 'scripts/product_selection_utils.py')


class MockDb:
    """模拟 CMyDb 连接（cursor 接口），依据 SQL 内容返回代销机构信息表或子产品表行。"""
    def __init__(self, affiliate_rows=None, sub_rows=None):
        self._affiliate_rows = affiliate_rows or []
        self._sub_rows = sub_rows or []
        self._sql = ''

    def connect_db(self):
        pass

    @property
    def cursor(self):
        class _Cursor:
            def __init__(self, db):
                self._db = db

            def execute(self, sql):
                self._db._sql = sql

            def fetchall(self):
                if 'affiliate_agencies' in self._db._sql:
                    return self._db._affiliate_rows
                return self._db._sub_rows

        return _Cursor(self)

    def close_db(self):
        pass


class TestAnchorSubIds(unittest.TestCase):
    """子产品锚定"""

    def test_exact_match_affiliate_agencies(self):
        db = MockDb(affiliate_rows=[
            {'product_code': 'Z700', 'sale_org_sale_code': 'XL001', 'sub_id': 'S_APP_1',
             'issue_org_sale_code': 'IS001', 'sale_name': 'xx'},
        ])
        pairs = [{'code': 'Z700', 'inner': 'XL001', 'pname': '产品A'}]
        records, unmapped = ps.anchor_sub_ids(pairs, sale_org_id=2, db=db)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]['sub_id'], 'S_APP_1')
        self.assertEqual(records[0]['map_src'], 'affiliate_agencies')
        self.assertEqual(records[0]['issue_sale_code'], 'IS001')
        self.assertEqual(unmapped, [])

    def test_fallback_prefix_match(self):
        db = MockDb(affiliate_rows=[], sub_rows=[
            {'sub_id': 'S_SUB_1', 'sale_code': 'XL001', 'main_flag': 0, 'is_initial': 1},
            {'sub_id': 'S_SUB_0', 'sale_code': 'XL', 'main_flag': 1, 'is_initial': 0},
        ])
        pairs = [{'code': 'Z700', 'inner': 'XL001'}]
        records, unmapped = ps.anchor_sub_ids(pairs, sale_org_id=2, db=db)
        # 子产品表候选无 sale_org_sale_code 精确键；走前缀回退：main_flag=1 优先 → S_SUB_0
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]['sub_id'], 'S_SUB_0')
        self.assertEqual(records[0]['map_src'], '子产品销售代码回退')

    def test_unmapped(self):
        db = MockDb(affiliate_rows=[], sub_rows=[])
        pairs = [{'code': 'Z999', 'inner': 'NO_MATCH', 'pname': '找不到'}]
        records, unmapped = ps.anchor_sub_ids(pairs, sale_org_id=2, db=db)
        self.assertEqual(records, [])
        self.assertEqual(unmapped, [('Z999', 'NO_MATCH', '找不到')])

    def test_skips_null_rows(self):
        db = MockDb(affiliate_rows=[], sub_rows=[])
        pairs = [{'code': None, 'inner': 'XL001'}, {'code': 'Z700', 'inner': None}]
        records, unmapped = ps.anchor_sub_ids(pairs, sale_org_id=2, db=db)
        self.assertEqual(records, [])
        self.assertEqual(unmapped, [])

    def test_collect_sub_ids(self):
        records = [
            {'sub_id': 'B', 'code': 'X', 'inner': '1'},
            {'sub_id': 'A', 'code': 'Y', 'inner': '2'},
            {'sub_id': 'B', 'code': 'Z', 'inner': '3'},
        ]
        self.assertEqual(ps.collect_sub_ids(records), ['A', 'B'])


if __name__ == '__main__':
    unittest.main()
