#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""basic_info_fields 单元测试（v1.6.0）

覆盖 2026-09-16 修复：子产品名称空值回填（《导出空值填充规则规范》§3.3 B 类）
统一实现 fill_sub_product_name / is_blank_value。

背景：该规则原分散在「基础信息」（query_engine.mysql_query_basic_info，无条件覆盖）
与「规模数据」（export_balance，未实现）两处且口径不一致，导致同一 sub_id 的
「子产品名称」在两主题间取值不同、多主题合并触发列冲突。
"""
import importlib.util
import os
import sys
import unittest

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_SCRIPT_DIR)
_KB_PATH_FILE = os.path.join(_SCRIPT_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402,F401

import pandas as pd  # noqa: E402

from basic_info_fields import (  # noqa: E402
    fill_sub_product_name,
    is_blank_value,
    SUB_NAME_COL,
    PROD_NAME_COL,
    MULTI_SHARE_COL,
)


def _df(rows):
    return pd.DataFrame(rows, columns=[SUB_NAME_COL, PROD_NAME_COL, MULTI_SHARE_COL])


class TestIsBlankValue(unittest.TestCase):
    """空值判定"""

    def test_blank_forms(self):
        for v in (None, float('nan'), '', '   ', 'None', 'nan', 'NaN', 'NaT', '--'):
            self.assertTrue(is_blank_value(v), repr(v))

    def test_non_blank(self):
        for v in ('0', '否', '是', '“星座系列-巨蟹座”按年开放式净值型人民币理财产品'):
            self.assertFalse(is_blank_value(v), repr(v))


class TestFillSubProductName(unittest.TestCase):
    """§3.3 B 类：非多份额产品子产品名称空值回填"""

    def test_fill_when_non_multi_and_sub_blank(self):
        df = _df([['', '母产品A', '否']])
        self.assertEqual(fill_sub_product_name(df), 1)
        self.assertEqual(df.loc[0, SUB_NAME_COL], '母产品A')

    def test_do_not_overwrite_non_blank_sub_name(self):
        """★ 关键回归：已有非空子产品名称不得被母产品名称覆盖"""
        df = _df([['子产品X', '母产品A', '否']])
        self.assertEqual(fill_sub_product_name(df), 0)
        self.assertEqual(df.loc[0, SUB_NAME_COL], '子产品X')

    def test_no_fill_when_multi_share_yes(self):
        df = _df([['', '母产品A', '是']])
        self.assertEqual(fill_sub_product_name(df), 0)
        self.assertEqual(df.loc[0, SUB_NAME_COL], '')

    def test_no_fill_when_multi_share_blank(self):
        """是否多份额为空时不得推断为"否" """
        df = _df([['', '母产品A', None]])
        self.assertEqual(fill_sub_product_name(df), 0)
        self.assertEqual(df.loc[0, SUB_NAME_COL], '')

    def test_no_fill_when_prod_name_blank(self):
        df = _df([['', '', '否']])
        self.assertEqual(fill_sub_product_name(df), 0)

    def test_nan_sub_name_is_filled(self):
        df = _df([[float('nan'), '母产品A', '否']])
        self.assertEqual(fill_sub_product_name(df), 1)
        self.assertEqual(df.loc[0, SUB_NAME_COL], '母产品A')

    def test_mixed_rows_count(self):
        df = _df([
            ['', '母产品A', '否'],       # 回填
            ['子产品X', '母产品A', '否'],  # 保留
            ['', '母产品B', '是'],       # 不回填（多份额）
            ['', '母产品C', None],       # 不回填（多份额未知）
            [None, '母产品D', '否'],     # 回填
        ])
        self.assertEqual(fill_sub_product_name(df), 2)
        self.assertEqual(list(df[SUB_NAME_COL]),
                         ['母产品A', '子产品X', '', '', '母产品D'])

    def test_missing_columns_returns_zero(self):
        df = pd.DataFrame({'子产品名称': ['']})
        self.assertEqual(fill_sub_product_name(df), 0)

    def test_none_df_returns_zero(self):
        self.assertEqual(fill_sub_product_name(None), 0)


if __name__ == '__main__':
    unittest.main()
