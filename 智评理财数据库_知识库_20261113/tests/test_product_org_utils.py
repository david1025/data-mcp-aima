#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""「产品机构」主题共享模块与检查规则单元测试（v1.0.0）"""

import importlib.util
import os
import sys
import unittest

import pandas as pd

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS_DIR = os.path.join(_THIS_DIR, '..', 'scripts')
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

import product_org_utils as pou  # noqa: E402
import check_rules  # noqa: E402
from check_rules.base_rule import CheckContext  # noqa: E402


class _FakeDb:
    """按 SQL 关键字返回预置行的假数据库。"""

    def __init__(self, distributor_rows=None, custodian_rows=None):
        self.distributor_rows = distributor_rows or []
        self.custodian_rows = custodian_rows or []
        self.sqls = []

    def read_data(self, sql, params=None):
        self.sqls.append(sql)
        if 'lh_dc_wealth_affiliate_agencies' in sql:
            return list(self.distributor_rows)
        if 'lh_dc_wealth_product_org_relation' in sql:
            return list(self.custodian_rows)
        return []


def _sample_basic_df():
    return pd.DataFrame([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1', '发行机构销售代码': 'A',
         '母产品名称': '母产品1', '子产品名称': '子份额A', '发行机构类型': '城商行理财子',
         '发行机构': '甲银行', '子产品主标识': 1, '是否初始份额': '是'},
        {'产品ID': 'P1', '子产品ID': 'S2', '登记编码': 'C1', '发行机构销售代码': 'A',
         '母产品名称': '母产品1', '子产品名称': '子份额A', '发行机构类型': '城商行理财子',
         '发行机构': '甲银行', '子产品主标识': 0, '是否初始份额': '否'},
        {'产品ID': 'P1', '子产品ID': 'S3', '登记编码': 'C1', '发行机构销售代码': 'B',
         '母产品名称': '母产品1', '子产品名称': '子份额B', '发行机构类型': '城商行理财子',
         '发行机构': '甲银行', '子产品主标识': 1, '是否初始份额': '是'},
        {'产品ID': 'P2', '子产品ID': 'S4', '登记编码': 'C2', '发行机构销售代码': 'A',
         '母产品名称': '母产品2', '子产品名称': '子份额A', '发行机构类型': '股份行理财子',
         '发行机构': '乙银行', '子产品主标识': 1, '是否初始份额': '是'},
    ])


class TestNormalizeAndMerge(unittest.TestCase):

    def test_normalize_dimension(self):
        self.assertEqual(pou.normalize_dimension('②母产品维度'), pou.DIM_PRODUCT)
        self.assertEqual(pou.normalize_dimension('①子产品维度'), pou.DIM_SUB)
        self.assertEqual(pou.normalize_dimension(''), pou.DIM_SUB)

    def test_normalize_display_mode(self):
        self.assertEqual(pou.normalize_display_mode('①合并到同一单元格'), pou.DISPLAY_MERGE)
        self.assertEqual(pou.normalize_display_mode('②按代销机构逐行展开'), pou.DISPLAY_DETAIL)
        self.assertEqual(pou.normalize_display_mode(''), pou.DISPLAY_MERGE)

    def test_sort_unique_tuples(self):
        rows = [(3, '丙'), (1, '甲'), (2, '乙'), (1, '甲')]
        self.assertEqual(pou.sort_unique_tuples(rows), [('1', '甲'), ('2', '乙'), ('3', '丙')])

    def test_merge_tuples_keeps_positional_alignment(self):
        rows = [
            (2, '乙机构', 'SC2', '', ''),
            (1, '甲机构', '', '2020-01-01', ''),
        ]
        merged = pou.merge_tuples(rows, 5)
        self.assertEqual(merged[0], '1、2')
        self.assertEqual(merged[1], '甲机构、乙机构')
        self.assertEqual(merged[2], '、SC2')
        self.assertEqual(merged[3], '2020-01-01、')


class TestQueries(unittest.TestCase):

    def test_query_distributor_rows_uses_affiliate_table_and_valid(self):
        db = _FakeDb(distributor_rows=[{
            'sub_id': 'S1', 'org_id': 2, 'org_abbreviation': '乙代销',
            'sale_code': 'SC1', 'consignment_start_date': None, 'consignment_end_date': None,
        }])
        result = pou.query_distributor_rows(db, ['S1'])
        self.assertEqual(result['S1'][0][0], 2)
        self.assertEqual(result['S1'][0][1], '乙代销')
        self.assertIn('lh_dc_wealth_affiliate_agencies', db.sqls[0])
        self.assertIn('a.valid = 1', db.sqls[0])

    def test_query_custodian_rows_uses_role_12_and_valid(self):
        db = _FakeDb(custodian_rows=[{
            'product_id': 'P1', 'org_id': 9, 'org_abbreviation': '托管银行',
        }])
        result = pou.query_custodian_rows(db, ['P1'])
        self.assertEqual(result['P1'][0], (9, '托管银行'))
        self.assertIn('lh_dc_wealth_product_org_relation', db.sqls[0])
        self.assertIn('r.org_role = 12', db.sqls[0])
        self.assertIn('r.rel_type = 1', db.sqls[0])
        self.assertIn('r.valid = 1', db.sqls[0])


class TestBuildDataFrame(unittest.TestCase):

    def setUp(self):
        self.df_basic = _sample_basic_df()
        self.distributor_map = {
            'S1': [(2, '乙代销', 'SC1', '', ''), (1, '甲代销', 'SC0', '2020-01-01', '')],
            'S2': [(3, '丙代销', 'SC2', '', '')],
            'S3': [(2, '乙代销', 'SC9', '', '')],
            'S4': [],
        }
        self.custodian_map = {
            'P1': [(2, '托管乙'), (1, '托管甲')],
            'P2': [(3, '托管丙')],
        }

    def test_sub_dimension_merge(self):
        df = pou.build_product_org_dataframe(
            self.df_basic, self.df_basic, self.distributor_map, self.custodian_map,
            dimension=pou.DIM_SUB, display_mode=pou.DISPLAY_MERGE,
        )
        self.assertEqual(len(df), 3)  # C1+A, C1+B, C2+A
        row = df[(df['登记编码'] == 'C1') & (df['发行机构销售代码'] == 'A')].iloc[0]
        # 同一份额 S1/S2 的代销记录合并，按机构ID升序
        self.assertEqual(row['代销机构ID'], '1、2、3')
        self.assertEqual(row['代销机构'], '甲代销、乙代销、丙代销')
        # 托管机构按 org_id 升序合并
        self.assertEqual(row['托管机构ID'], '1、2')
        self.assertEqual(row['托管机构'], '托管甲、托管乙')
        self.assertEqual(row['发行机构'], '甲银行')

    def test_product_dimension_collects_all_sub_ids(self):
        df = pou.build_product_org_dataframe(
            self.df_basic, self.df_basic, self.distributor_map, self.custodian_map,
            dimension=pou.DIM_PRODUCT, display_mode=pou.DISPLAY_MERGE,
        )
        self.assertEqual(len(df), 2)  # C1, C2
        self.assertNotIn('子产品ID', df.columns)
        row = df[df['登记编码'] == 'C1'].iloc[0]
        self.assertEqual(row['代销机构ID'], '1、2、2、3')
        self.assertEqual(row['销售代码'], 'SC0、SC1、SC9、SC2')

    def test_detail_mode_expands_by_distributor(self):
        df = pou.build_product_org_dataframe(
            self.df_basic, self.df_basic, self.distributor_map, self.custodian_map,
            dimension=pou.DIM_SUB, display_mode=pou.DISPLAY_DETAIL,
        )
        # C1+A 有 3 个代销 -> 3 行；C1+B 有 1 个 -> 1 行；C2+A 无代销 -> 1 行
        self.assertEqual(len(df), 5)
        # C2 无代销时保留一行空代销
        c2 = df[df['登记编码'] == 'C2'].iloc[0]
        self.assertEqual(c2['代销机构ID'], '')
        self.assertEqual(c2['托管机构'], '托管丙')


class TestProductOrgRules(unittest.TestCase):

    def test_r108_detects_misaligned_segments(self):
        df = pd.DataFrame({
            '代销机构ID': ['1、2'],
            '代销机构': ['甲机构'],
            '销售代码': ['SC1、SC2'],
            '委托起始日期': [''],
            '委托结束日期': [''],
        })
        rule = check_rules.get_rule('R108')
        result = rule['func'](df, CheckContext())
        self.assertFalse(result.passed)
        self.assertGreater(len(result.anomalies), 0)

    def test_r109_detects_missing_name(self):
        df = pd.DataFrame({
            '托管机构ID': ['1、2'],
            '托管机构': ['托管甲、'],
        })
        rule = check_rules.get_rule('R109')
        result = rule['func'](df, CheckContext())
        self.assertFalse(result.passed)
        self.assertGreater(len(result.anomalies), 0)


if __name__ == '__main__':
    unittest.main()
