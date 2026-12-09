#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_product_series_utils - 产品系列导出共享工具模块单元测试

版本: v1.0.0
创建日期: 2026-08-28

覆盖场景：
  1. 标准备注说明
  2. 机构类型判断（理财公司 vs 银行）
  3. 语境判断（产品层级 vs 机构层级）
  4. 字段映射准确性（一级系列=series_name，二级系列=sub_series_name）
  5. 产品层级系列富化（默认同时导出一级/二级系列）
  6. 机构层级系列枚举与富化（理财公司双系列，银行仅一级系列）
  7. 边界条件
"""

import importlib.util
import os
import sys
import unittest

import pandas as pd
import numpy as np

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.join(_KB_ROOT, 'scripts')
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_LOCAL_MODULE_FILES = {
    'product_series_utils': ('scripts', 'product_series_utils.py'),
}


def _load_local_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing

    module_parts = _LOCAL_MODULE_FILES.get(module_name)
    if module_parts is None:
        raise ImportError(f'未登记本地模块: {module_name}')

    module_path = os.path.join(_KB_ROOT, *module_parts)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载本地模块 {module_name}: {module_path}')

    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


psu = _load_local_module('product_series_utils')
from product_series_utils import (
    SERIES_REMARK,
    PRODUCT_SERIES_TABLE,
    SERIES_TABLE,
    SUB_SERIES_TABLE,
    ORG_TABLE,
    PRODUCT_SERIES_COLUMN_MAP,
    LEVEL1_COLUMN,
    LEVEL2_COLUMN,
    WEALTH_MANAGEMENT_BC,
    is_wealth_management_company,
    resolve_series_dimension,
    get_series_remark,
    append_series_remark_to_note,
    build_product_series_columns,
    enrich_product_series,
    build_institution_series_frame,
    enrich_institution_series,
)


class MockDb:
    """模拟数据库连接：按 SELECT 列路由返回对应表数据。"""

    def __init__(self, datasets: dict):
        self.datasets = datasets

    def read_data(self, sql):
        select_part = sql.upper().split('FROM')[0]
        if 'PRODUCT_ID, SERIES_ID, SUB_SERIES_ID' in select_part:
            key = 'product_series'
        elif 'ORG_ID, SERIES_ID, SERIES_NAME, SUB_SERIES_ID, SUB_SERIES_NAME' in select_part:
            key = 'org_sub_series'
        elif 'ORG_ID, SERIES_ID, SERIES_NAME' in select_part:
            key = 'org_series'
        elif 'SERIES_ID, SERIES_NAME' in select_part and 'ORG_ID' not in select_part:
            key = 'series_names'
        elif 'SUB_SERIES_ID, SUB_SERIES_NAME' in select_part and 'ORG_ID' not in select_part:
            key = 'sub_series_names'
        elif 'ID, BANK_CLASSIFICATION' in select_part:
            key = 'org_types'
        else:
            return []
        return self.datasets.get(key, [])


class TestSeriesRemark(unittest.TestCase):
    """测试标准备注说明"""

    def test_get_series_remark(self):
        self.assertEqual(
            get_series_remark(),
            '一级系列参照各家机构划分标准。'
            '二级系列是在各家机构划分标准的基础上增加了智评的划分内容。',
        )

    def test_remark_constant_matches(self):
        self.assertEqual(SERIES_REMARK, get_series_remark())

    def test_append_remark_to_empty(self):
        self.assertEqual(append_series_remark_to_note(), SERIES_REMARK)
        self.assertEqual(append_series_remark_to_note(''), SERIES_REMARK)

    def test_append_remark_to_existing(self):
        result = append_series_remark_to_note('原有说明')
        self.assertIn('原有说明', result)
        self.assertIn(SERIES_REMARK, result)
        # 顺序：原有说明在前，标准备注在后
        self.assertTrue(result.index('原有说明') < result.index(SERIES_REMARK))


class TestInstitutionType(unittest.TestCase):
    """测试机构类型判断"""

    def test_wealth_management_companies(self):
        for bc in (1, 2, 3, 4, 5):
            self.assertTrue(is_wealth_management_company(bc))

    def test_banks_not_wealth_management(self):
        for bc in (6, 7, 8, 9, 10, 11):
            self.assertFalse(is_wealth_management_company(bc))

    def test_string_numeric(self):
        self.assertTrue(is_wealth_management_company('2'))
        self.assertFalse(is_wealth_management_company('6'))

    def test_string_label(self):
        # 兜底：字符串含「理财」视为理财公司
        self.assertTrue(is_wealth_management_company('国有行理财子'))
        self.assertFalse(is_wealth_management_company('国有银行'))

    def test_none_and_invalid(self):
        self.assertFalse(is_wealth_management_company(None))
        self.assertFalse(is_wealth_management_company(''))
        self.assertFalse(is_wealth_management_company('abc'))


class TestResolveDimension(unittest.TestCase):
    """测试语境判断"""

    def test_product_keywords(self):
        for ctx in ('产品维度', '产品层级', '产品系列', '按产品'):
            self.assertEqual(resolve_series_dimension(ctx), 'product')

    def test_institution_keywords(self):
        for ctx in ('机构维度', '机构层级', '发行机构', '按机构'):
            self.assertEqual(resolve_series_dimension(ctx), 'institution')

    def test_default_product(self):
        self.assertEqual(resolve_series_dimension(''), 'product')
        self.assertEqual(resolve_series_dimension(None), 'product')
        self.assertEqual(resolve_series_dimension('无关键词'), 'product')

    def test_institution_precedence(self):
        # 机构关键词优先于产品关键词
        self.assertEqual(resolve_series_dimension('按机构导出产品系列'), 'institution')


class TestFieldMapping(unittest.TestCase):
    """测试字段映射准确性"""

    def test_column_names(self):
        self.assertEqual(LEVEL1_COLUMN, '一级系列')
        self.assertEqual(LEVEL2_COLUMN, '二级系列')

    def test_column_map(self):
        self.assertEqual(PRODUCT_SERIES_COLUMN_MAP['一级系列'], 'series_name')
        self.assertEqual(PRODUCT_SERIES_COLUMN_MAP['二级系列'], 'sub_series_name')

    def test_table_constants(self):
        self.assertEqual(PRODUCT_SERIES_TABLE, 'lh_dc_wealth_product_series')
        self.assertEqual(SERIES_TABLE, 'lh_dc_wealth_series')
        self.assertEqual(SUB_SERIES_TABLE, 'lh_dc_wealth_sub_series')
        self.assertEqual(ORG_TABLE, 'lh_dc_wealth_org')

    def test_wealth_bc_set(self):
        self.assertEqual(WEALTH_MANAGEMENT_BC, {1, 2, 3, 4, 5})


class TestBuildProductSeriesColumns(unittest.TestCase):
    """测试产品层级列构建（纯逻辑，无 DB）"""

    def test_build_columns_include_level2(self):
        product_rows = [
            {'product_id': 'P1', 'series_id': 'S_A', 'sub_series_id': 'SS_A'},
            {'product_id': 'P2', 'series_id': 'S_B', 'sub_series_id': 'SS_B'},
        ]
        series_name_map = {'S_A': '稳健系列', 'S_B': '固收系列'}
        sub_series_name_map = {'SS_A': '稳健-封闭', 'SS_B': '固收-现金'}
        result = build_product_series_columns(
            product_rows, series_name_map, sub_series_name_map, include_level2=True
        )
        self.assertEqual(result['S_A']['一级系列'], '稳健系列')
        self.assertEqual(result['S_A']['二级系列'], '稳健-封闭')
        self.assertEqual(result['S_B']['一级系列'], '固收系列')
        self.assertEqual(result['S_B']['二级系列'], '固收-现金')

    def test_build_columns_without_level2(self):
        product_rows = [
            {'product_id': 'P1', 'series_id': 'S_A', 'sub_series_id': 'SS_A'},
        ]
        series_name_map = {'S_A': '稳健系列'}
        sub_series_name_map = {'SS_A': '稳健-封闭'}
        result = build_product_series_columns(
            product_rows, series_name_map, sub_series_name_map, include_level2=False
        )
        self.assertEqual(result['S_A']['一级系列'], '稳健系列')
        self.assertNotIn('二级系列', result['S_A'])

    def test_build_columns_missing_series(self):
        product_rows = [{'product_id': 'P1', 'series_id': 'S_X', 'sub_series_id': None}]
        result = build_product_series_columns([], {}, {}, include_level2=True)
        self.assertEqual(result, {})


class TestEnrichProductSeries(unittest.TestCase):
    """测试产品层级系列富化（端到端，MockDb）"""

    def _make_db(self):
        return MockDb({
            'product_series': [
                {'product_id': 'P1', 'series_id': 'S_A', 'sub_series_id': 'SS_A'},
                {'product_id': 'P2', 'series_id': 'S_B', 'sub_series_id': None},
                {'product_id': 'P3', 'series_id': 'S_A', 'sub_series_id': 'SS_B'},
            ],
            'series_names': [
                {'series_id': 'S_A', 'series_name': '稳健系列'},
                {'series_id': 'S_B', 'series_name': '固收系列'},
            ],
            'sub_series_names': [
                {'sub_series_id': 'SS_A', 'sub_series_name': '稳健-封闭'},
                {'sub_series_id': 'SS_B', 'sub_series_name': '稳健-开放'},
            ],
        })

    def test_enrich_default_include_level2(self):
        df = pd.DataFrame({'product_id': ['P1', 'P2', 'P3'], '其他列': ['a', 'b', 'c']})
        result = enrich_product_series(df, self._make_db(), product_id_col='product_id')
        rows = result.set_index('product_id')
        self.assertEqual(rows.loc['P1', '一级系列'], '稳健系列')
        self.assertEqual(rows.loc['P1', '二级系列'], '稳健-封闭')
        self.assertEqual(rows.loc['P2', '一级系列'], '固收系列')
        self.assertTrue(pd.isna(rows.loc['P2', '二级系列']))
        self.assertEqual(rows.loc['P3', '一级系列'], '稳健系列')
        self.assertEqual(rows.loc['P3', '二级系列'], '稳健-开放')
        # 列顺序：一级系列在二级系列之前（系列列在最后两块）
        cols = list(result.columns)
        self.assertLess(cols.index('一级系列'), cols.index('二级系列'))

    def test_enrich_appends_series_after_existing_fields(self):
        # 回归：系列列必须追加到已有字段之后，不能插入到字段之间（避免改变基础信息字段顺序）
        df = pd.DataFrame({
            'product_id': ['P1', 'P2'],
            '登记编码': ['R1', 'R2'],
            '子产品ID': ['S1', 'S2'],
        })
        result = enrich_product_series(df, self._make_db(), product_id_col='product_id')
        cols = list(result.columns)
        # 原字段顺序保持不变，且排在系列列之前
        self.assertEqual(cols[:3], ['product_id', '登记编码', '子产品ID'])
        # 一级系列、二级系列追加在最后，且一级在前、二级在后
        self.assertEqual(cols[-2:], ['一级系列', '二级系列'])

    def test_enrich_without_level2(self):
        df = pd.DataFrame({'product_id': ['P1', 'P3'], '其他列': ['a', 'b']})
        result = enrich_product_series(
            df, self._make_db(), product_id_col='product_id', include_level2=False
        )
        rows = result.set_index('product_id')
        self.assertEqual(rows.loc['P1', '一级系列'], '稳健系列')
        # 未特别指定二级系列时，不生成「二级系列」列
        self.assertNotIn('二级系列', result.columns)
        self.assertIn('一级系列', result.columns)

    def test_enrich_empty_df(self):
        df = pd.DataFrame({'product_id': [], '其他列': []})
        result = enrich_product_series(df, self._make_db(), product_id_col='product_id')
        self.assertIn('一级系列', result.columns)
        self.assertIn('二级系列', result.columns)
        self.assertEqual(len(result), 0)

    def test_enrich_missing_col(self):
        df = pd.DataFrame({'other': ['x']})
        result = enrich_product_series(df, self._make_db(), product_id_col='product_id')
        self.assertIn('一级系列', result.columns)
        self.assertIn('二级系列', result.columns)


class TestInstitutionSeriesFrame(unittest.TestCase):
    """测试机构层级系列枚举"""

    def _make_db(self):
        return MockDb({
            'org_types': [
                {'id': 101, 'bank_classification': 2},   # 理财公司
                {'id': 102, 'bank_classification': 6},   # 银行
            ],
            'org_series': [
                {'org_id': 101, 'series_id': 'S_A', 'series_name': '稳健系列'},
                {'org_id': 101, 'series_id': 'S_C', 'series_name': '成长系列'},
                {'org_id': 102, 'series_id': 'S_B', 'series_name': '银行固收系列'},
            ],
            'org_sub_series': [
                {'org_id': 101, 'series_id': 'S_A', 'series_name': '稳健系列',
                 'sub_series_id': 'SS_A', 'sub_series_name': '稳健-封闭'},
                {'org_id': 101, 'series_id': 'S_A', 'series_name': '稳健系列',
                 'sub_series_id': 'SS_B', 'sub_series_name': '稳健-开放'},
            ],
        })

    def test_wealth_management_has_level2(self):
        df = build_institution_series_frame(self._make_db(), [101, 102], include_level2=True)
        rows = df.set_index('机构ID')
        # 机构 101（理财公司）两条一级系列
        self.assertEqual(rows.loc[101, '一级系列'].tolist(), ['稳健系列', '成长系列'])
        # 一级系列「稳健系列」对应两条二级系列；「成长系列」无二级系列
        substable = df[df['机构ID'] == 101].set_index('一级系列')
        self.assertEqual(substable.loc['稳健系列', '二级系列'], '稳健-封闭、稳健-开放')
        self.assertEqual(substable.loc['成长系列', '二级系列'], '')

    def test_bank_only_level1(self):
        df = build_institution_series_frame(self._make_db(), [102], include_level2=True)
        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]['一级系列'], '银行固收系列')
        self.assertEqual(df.iloc[0]['二级系列'], '')

    def test_empty_org_ids(self):
        df = build_institution_series_frame(self._make_db(), [], include_level2=True)
        self.assertTrue(df.empty)

    def test_without_level2(self):
        df = build_institution_series_frame(self._make_db(), [101], include_level2=False)
        self.assertNotIn('二级系列', df.columns)
        self.assertEqual(len(df), 2)


class TestEnrichInstitutionSeries(unittest.TestCase):
    """测试机构层级系列富化（在机构 df 上追加系列列）"""

    def _make_db(self):
        return MockDb({
            'org_types': [
                {'id': 101, 'bank_classification': 2},
                {'id': 102, 'bank_classification': 6},
            ],
            'org_series': [
                {'org_id': 101, 'series_id': 'S_A', 'series_name': '稳健系列'},
                {'org_id': 101, 'series_id': 'S_C', 'series_name': '成长系列'},
                {'org_id': 102, 'series_id': 'S_B', 'series_name': '银行固收系列'},
            ],
            'org_sub_series': [
                {'org_id': 101, 'series_id': 'S_A', 'series_name': '稳健系列',
                 'sub_series_id': 'SS_A', 'sub_series_name': '稳健-封闭'},
                {'org_id': 101, 'series_id': 'S_A', 'series_name': '稳健系列',
                 'sub_series_id': 'SS_B', 'sub_series_name': '稳健-开放'},
            ],
        })

    def test_enrich_include_level2(self):
        df = pd.DataFrame({'org_id': [101, 102]})
        result = enrich_institution_series(df, self._make_db(), org_id_col='org_id')
        rows = result.set_index('org_id')
        # 理财公司：一级系列聚合、二级系列补充
        self.assertEqual(rows.loc[101, '一级系列'], '稳健系列、成长系列')
        self.assertEqual(rows.loc[101, '二级系列'], '稳健-封闭、稳健-开放')
        # 银行：仅一级系列，二级系列为空
        self.assertEqual(rows.loc[102, '一级系列'], '银行固收系列')
        self.assertTrue(pd.isna(rows.loc[102, '二级系列']))

    def test_enrich_appends_series_after_existing_fields(self):
        # 回归：机构维度系列列追加到已有字段之后
        df = pd.DataFrame({'org_id': [101, 102], '机构名称': ['理财A', '银行B']})
        result = enrich_institution_series(df, self._make_db(), org_id_col='org_id')
        cols = list(result.columns)
        self.assertEqual(cols[:2], ['org_id', '机构名称'])
        self.assertEqual(cols[2:], ['一级系列', '二级系列'])

    def test_enrich_bank_without_level2(self):
        df = pd.DataFrame({'org_id': [101, 102]})
        result = enrich_institution_series(
            df, self._make_db(), org_id_col='org_id', include_level2=False
        )
        rows = result.set_index('org_id')
        self.assertEqual(rows.loc[102, '一级系列'], '银行固收系列')
        self.assertNotIn('二级系列', result.columns)
        self.assertIn('一级系列', result.columns)


if __name__ == '__main__':
    unittest.main(verbosity=2)
