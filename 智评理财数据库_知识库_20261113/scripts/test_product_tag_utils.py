#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_product_tag_utils - 产品标签导出共享工具模块单元测试

版本: v1.0.0
创建日期: 2026-09-22

覆盖场景：
  1. 常量与字典快照（表名/字典类型/列名/两套字典取值）
  2. 文本归一化
  3. 模糊匹配（精确 / 别名 / 子串 / 维度限定 / 无命中）
  4. 字典优先查询与标签表查询（FakeDb）
  5. 反向筛选（标签文字 → 产品编码）
  6. 母/子标签富化与列顺序（母产品维度 / 子产品维度）
  7. 标准备注与边界条件
"""

import importlib.util
import os
import re
import sys
import unittest

import pandas as pd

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
import kb_path  # noqa: E402,F401

_LOCAL_MODULE_FILES = {
    'product_tag_utils': ('scripts', 'product_tag_utils.py'),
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


ptu = _load_local_module('product_tag_utils')


class FakeDb:
    """最小化 DB 替身：按表名与过滤条件返回预置行。"""

    def __init__(self, dict_rows=None, product_rows=None, sale_rows=None):
        self.dict_rows = dict_rows or []
        self.product_rows = product_rows or []
        self.sale_rows = sale_rows or []

    @staticmethod
    def _quoted(sql):
        return re.findall(r"'([^']*)'", sql)

    def read_data(self, sql):
        q = self._quoted(sql)
        if ptu.DICT_TABLE in sql:
            return [r for r in self.dict_rows if r.get('dict_type') in q]
        if ptu.TAG_PRODUCT_TABLE in sql:
            if 'tag_code =' in sql:
                return [
                    {'product_code': r['product_code']}
                    for r in self.product_rows if str(r.get('tag_code')) in q
                ]
            return [r for r in self.product_rows if str(r.get('product_code')) in q]
        if ptu.TAG_SALE_TABLE in sql:
            if 'tag_code =' in sql:
                return [
                    {'product_code': r['product_code'], 'sale_code': r['sale_code']}
                    for r in self.sale_rows if str(r.get('tag_code')) in q
                ]
            return [r for r in self.sale_rows if str(r.get('product_code')) in q]
        return []


def _dict_rows():
    rows = []
    for dt, mapping in ptu.TAG_DICT_SNAPSHOT.items():
        for v, lb in mapping:
            rows.append({'dict_type': dt, 'dict_value': v, 'dict_label': lb, 'dict_sort': int(v)})
    return rows


class TestConstants(unittest.TestCase):
    def test_table_names(self):
        self.assertEqual(ptu.TAG_PRODUCT_TABLE, 'lh_dc_wealth_tag_product_code')
        self.assertEqual(ptu.TAG_SALE_TABLE, 'lh_dc_wealth_tag_sale_code')
        self.assertEqual(ptu.DICT_TABLE, 'lh_dc_wealth_constant_dict')

    def test_dict_types_distinct(self):
        self.assertEqual(ptu.PRODUCT_TAG_DICT_TYPE, 'tag_code')
        self.assertEqual(ptu.SALE_TAG_DICT_TYPE, 'tag_code_share')
        self.assertNotEqual(ptu.PRODUCT_TAG_DICT_TYPE, ptu.SALE_TAG_DICT_TYPE)

    def test_columns(self):
        self.assertEqual(ptu.PRODUCT_TAG_COLUMN, '母产品标签')
        self.assertEqual(ptu.SALE_TAG_COLUMN, '子产品标签')
        self.assertEqual(ptu.TAG_COLUMNS, ['母产品标签', '子产品标签'])

    def test_snapshot_sizes(self):
        self.assertEqual(len(ptu.TAG_DICT_SNAPSHOT[ptu.PRODUCT_TAG_DICT_TYPE]), 14)
        self.assertEqual(len(ptu.TAG_DICT_SNAPSHOT[ptu.SALE_TAG_DICT_TYPE]), 8)

    def test_snapshot_values_unique(self):
        for dt, labels in ptu.TAG_DICT_SNAPSHOT.items():
            vals = [v for v, _ in labels]
            self.assertEqual(len(vals), len(set(vals)), f'{dt} dict_value 应唯一')


class TestNormalize(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(ptu.normalize_tag_text('  FOF 产品 '), 'fof产品')

    def test_none(self):
        self.assertEqual(ptu.normalize_tag_text(None), '')

    def test_punct_removed(self):
        self.assertEqual(ptu.normalize_tag_text('养老产品，'), '养老产品')


class TestFuzzyMatch(unittest.TestCase):
    def test_exact(self):
        c = ptu.resolve_tag_candidates('ESG产品')
        self.assertTrue(any(x['dict_label'] == 'ESG产品' and x['match_type'] == 'exact' for x in c))

    def test_alias_pension(self):
        c = ptu.resolve_tag_candidates('养老金产品', dimension=ptu.DIM_SALE)
        labels = {x['dict_label'] for x in c}
        self.assertIn('个人养老金产品', labels)

    def test_alias_elder(self):
        self.assertEqual(ptu.resolve_tag_label('养老理财', dimension=ptu.DIM_SALE), '养老产品')

    def test_substring_long_first(self):
        c = ptu.resolve_tag_candidates('养老', dimension=ptu.DIM_SALE)
        labels = {x['dict_label'] for x in c}
        self.assertIn('养老产品', labels)

    def test_dimension_limits_product(self):
        c = ptu.resolve_tag_candidates('测试产品', dimension=ptu.DIM_PRODUCT)
        self.assertTrue(all(x['dimension'] == ptu.DIM_PRODUCT for x in c))

    def test_dimension_limits_sale(self):
        c = ptu.resolve_tag_candidates('测试产品', dimension=ptu.DIM_SALE)
        self.assertTrue(all(x['dimension'] == ptu.DIM_SALE for x in c))

    def test_no_match(self):
        self.assertEqual(ptu.resolve_tag_candidates('完全不存在的标签xyz'), [])

    def test_empty(self):
        self.assertEqual(ptu.resolve_tag_candidates(''), [])

    def test_same_label_two_dimensions_not_ambiguous(self):
        self.assertEqual(ptu.resolve_tag_label('测试产品', dimension=None), '测试产品')

    def test_ambiguous_label_returns_none(self):
        self.assertIsNone(ptu.resolve_tag_label('养老', dimension=None))

    def test_alias_map_canonical_exists(self):
        labels = {lb for _, lb in ptu.TAG_DICT_SNAPSHOT[ptu.PRODUCT_TAG_DICT_TYPE]}
        labels |= {lb for _, lb in ptu.TAG_DICT_SNAPSHOT[ptu.SALE_TAG_DICT_TYPE]}
        for k, v in ptu.TAG_ALIAS_MAP.items():
            self.assertIn(v, labels, f'别名 {k} 指向的标准标签 {v} 不存在')


class TestDictQuery(unittest.TestCase):
    def test_build_label_map_from_db(self):
        db = FakeDb(dict_rows=_dict_rows())
        m = ptu.build_tag_label_map(db, ptu.PRODUCT_TAG_DICT_TYPE)
        self.assertEqual(m['1'], '混合估值法产品')
        self.assertEqual(m['9'], 'ESG产品')

    def test_build_label_map_fallback(self):
        m = ptu.build_tag_label_map(None, ptu.SALE_TAG_DICT_TYPE)
        self.assertEqual(m['3'], '养老产品')

    def test_list_tag_dict_offline(self):
        d = ptu.list_tag_dict(None)
        self.assertEqual(len(d[ptu.PRODUCT_TAG_DICT_TYPE]), 14)
        self.assertEqual(len(d[ptu.SALE_TAG_DICT_TYPE]), 8)

    def test_sale_dict_not_join_product_dict(self):
        db = FakeDb(dict_rows=_dict_rows())
        m = ptu.build_tag_label_map(db, ptu.SALE_TAG_DICT_TYPE)
        self.assertEqual(m['1'], '新客专属产品')
        self.assertNotEqual(m['1'], '混合估值法产品')


class TestTagMaps(unittest.TestCase):
    def setUp(self):
        self.db = FakeDb(
            dict_rows=_dict_rows(),
            product_rows=[
                {'product_code': 'PC1', 'tag_code': '1'},
                {'product_code': 'PC1', 'tag_code': '9'},
                {'product_code': 'PC2', 'tag_code': '7'},
            ],
            sale_rows=[
                {'product_code': 'PC1', 'sale_code': 'SC1', 'tag_code': '3'},
                {'product_code': 'PC1', 'sale_code': 'SC1', 'tag_code': '7'},
                {'product_code': 'PC2', 'sale_code': 'SC2', 'tag_code': '2'},
            ],
        )

    def test_product_tag_map(self):
        m = ptu.build_product_tag_map(self.db, ['PC1', 'PC2'])
        self.assertEqual(m['PC1'], '混合估值法产品、ESG产品')
        self.assertEqual(m['PC2'], 'FOF产品')

    def test_sale_tag_map_by_product(self):
        m = ptu.build_sale_tag_map_by_product(self.db, ['PC1', 'PC2'])
        self.assertEqual(m['PC1'], '养老产品、定投产品')
        self.assertEqual(m['PC2'], '个人养老金产品')

    def test_sale_tag_map_by_sale(self):
        m = ptu.build_sale_tag_map_by_sale(self.db, [('PC1', 'SC1'), ('PC2', 'SC2')])
        self.assertEqual(m[('PC1', 'SC1')], '养老产品、定投产品')

    def test_empty_inputs(self):
        self.assertEqual(ptu.build_product_tag_map(self.db, []), {})
        self.assertEqual(ptu.build_sale_tag_map_by_sale(self.db, []), {})


class TestFindByTag(unittest.TestCase):
    def setUp(self):
        self.db = FakeDb(
            dict_rows=_dict_rows(),
            product_rows=[
                {'product_code': 'PC1', 'tag_code': '9'},
                {'product_code': 'PC2', 'tag_code': '1'},
            ],
            sale_rows=[
                {'product_code': 'PC1', 'sale_code': 'SC1', 'tag_code': '3'},
                {'product_code': 'PC3', 'sale_code': 'SC9', 'tag_code': '3'},
            ],
        )

    def test_find_product_by_product_tag(self):
        r = ptu.find_codes_by_tag(self.db, 'ESG产品', dimension=ptu.DIM_PRODUCT)
        self.assertIn('PC1', r['product_codes'])
        self.assertFalse(r['ambiguous'])

    def test_find_sale_by_sale_tag(self):
        r = ptu.find_codes_by_tag(self.db, '养老产品', dimension=ptu.DIM_SALE)
        self.assertIn('PC1', r['product_codes'])
        self.assertIn('SC1', r['sale_codes'])

    def test_find_ambiguous(self):
        r = ptu.find_codes_by_tag(self.db, '养老', dimension=None)
        self.assertTrue(r['ambiguous'])
        self.assertEqual(len(r['matched_labels']), 2)

    def test_find_no_match(self):
        r = ptu.find_codes_by_tag(self.db, '不存在标签zzz')
        self.assertEqual(r['product_codes'], [])
        self.assertFalse(r['ambiguous'])


class TestEnrich(unittest.TestCase):
    def setUp(self):
        self.db = FakeDb(
            dict_rows=_dict_rows(),
            product_rows=[
                {'product_code': 'PC1', 'tag_code': '1'},
                {'product_code': 'PC2', 'tag_code': '9'},
            ],
            sale_rows=[
                {'product_code': 'PC1', 'sale_code': 'SC1', 'tag_code': '3'},
                {'product_code': 'PC1', 'sale_code': 'SC2', 'tag_code': '7'},
            ],
        )

    def test_sub_dimension_two_columns(self):
        df = pd.DataFrame([
            {'登记编码': 'PC1', '发行机构销售代码': 'SC1'},
            {'登记编码': 'PC1', '发行机构销售代码': 'SC2'},
        ])
        out = ptu.enrich_product_tags(df, self.db)
        self.assertEqual(out.loc[0, '母产品标签'], '混合估值法产品')
        self.assertEqual(out.loc[0, '子产品标签'], '养老产品')
        self.assertEqual(out.loc[1, '子产品标签'], '定投产品')

    def test_mother_dimension_aggregates_sale_tags(self):
        df = pd.DataFrame([{'登记编码': 'PC1'}, {'登记编码': 'PC2'}])
        out = ptu.enrich_product_tags(df, self.db)
        self.assertEqual(out.loc[0, '母产品标签'], '混合估值法产品')
        self.assertEqual(out.loc[0, '子产品标签'], '养老产品、定投产品')
        self.assertIsNone(out.loc[1, '子产品标签'])

    def test_columns_appended_at_end(self):
        df = pd.DataFrame([{'登记编码': 'PC1', '其他列': 1}])
        out = ptu.enrich_product_tags(df, self.db)
        self.assertEqual(list(out.columns)[-2:], ['母产品标签', '子产品标签'])

    def test_missing_product_code_col(self):
        df = pd.DataFrame([{'foo': 1}])
        out = ptu.enrich_product_tags(df, self.db)
        self.assertIn('母产品标签', out.columns)
        self.assertIn('子产品标签', out.columns)


class TestRemark(unittest.TestCase):
    def test_remark(self):
        self.assertEqual(ptu.get_tag_remark(), ptu.TAG_REMARK)

    def test_append_empty(self):
        self.assertEqual(ptu.append_tag_remark_to_note(''), ptu.TAG_REMARK)

    def test_append_existing(self):
        out = ptu.append_tag_remark_to_note('原有说明')
        self.assertTrue(out.startswith('原有说明'))
        self.assertIn(ptu.TAG_REMARK, out)


class TestTagTaskSpec(unittest.TestCase):
    def test_disabled_by_default(self):
        spec = ptu.get_tag_task_spec({})
        self.assertFalse(spec['enabled'])
        self.assertEqual(spec['export_dimensions'], [])

    def test_flag_enables_without_filter(self):
        spec = ptu.get_tag_task_spec({'__need_product_tag__': True})
        self.assertTrue(spec['enabled'])
        self.assertIsNone(spec['filter_text'])

    def test_filter_text_enables(self):
        spec = ptu.get_tag_task_spec({'__product_tag_filter__': {'text': '养老金产品', 'dimension': 'sale'}})
        self.assertTrue(spec['enabled'])
        self.assertEqual(spec['filter_text'], '养老金产品')
        self.assertEqual(spec['filter_dimension'], 'sale')
        self.assertEqual(spec['export_dimensions'], ['sale'])

    def test_explicit_columns(self):
        spec = ptu.get_tag_task_spec({
            '__need_product_tag__': True,
            '__product_tag_columns__': ['product', 'sale'],
        })
        self.assertEqual(spec['export_dimensions'], ['product', 'sale'])

    def test_invalid_dimension_ignored(self):
        spec = ptu.get_tag_task_spec({'__product_tag_filter__': {'text': 'x', 'dimension': 'foo'}})
        self.assertIsNone(spec['filter_dimension'])

    def test_columns_for_dimensions(self):
        self.assertEqual(ptu.columns_for_dimensions(['sale']), ['子产品标签'])
        self.assertEqual(ptu.columns_for_dimensions(['sale', 'product']), ['母产品标签', '子产品标签'])
        self.assertEqual(ptu.columns_for_dimensions([]), [])


class TestMatchScopeByTag(unittest.TestCase):
    def setUp(self):
        self.db = FakeDb(
            dict_rows=_dict_rows(),
            product_rows=[{'product_code': 'PC1', 'tag_code': '9'}],
            sale_rows=[
                {'product_code': 'PC1', 'sale_code': 'SC1', 'tag_code': '2'},
                {'product_code': 'PC2', 'sale_code': 'SC2', 'tag_code': '2'},
                {'product_code': 'PC3', 'sale_code': 'SC3', 'tag_code': '3'},
            ],
        )
        self.df = pd.DataFrame([
            {'登记编码': 'PC1', '发行机构销售代码': 'SC1'},
            {'登记编码': 'PC2', '发行机构销售代码': 'SC2'},
            {'登记编码': 'PC3', '发行机构销售代码': 'SC3'},
        ])

    def test_filter_sale_dimension(self):
        out, info = ptu.match_scope_by_tag(self.df, self.db, '养老金产品', dimension=ptu.DIM_SALE)
        self.assertEqual(sorted(out['登记编码'].tolist()), ['PC1', 'PC2'])
        self.assertIn('个人养老金产品', info['matched_labels'])

    def test_filter_product_dimension(self):
        out, _ = ptu.match_scope_by_tag(self.df, self.db, 'ESG产品', dimension=ptu.DIM_PRODUCT)
        self.assertEqual(out['登记编码'].tolist(), ['PC1'])

    def test_no_match_returns_empty(self):
        out, _ = ptu.match_scope_by_tag(self.df, self.db, '不存在标签zzz', dimension=ptu.DIM_SALE)
        self.assertEqual(len(out), 0)

    def test_missing_col_returns_empty(self):
        out, _ = ptu.match_scope_by_tag(pd.DataFrame([{'foo': 1}]), self.db, '养老金产品', dimension=ptu.DIM_SALE)
        self.assertEqual(len(out), 0)


class TestSelectiveColumns(unittest.TestCase):
    def setUp(self):
        self.db = FakeDb(
            dict_rows=_dict_rows(),
            product_rows=[{'product_code': 'PC1', 'tag_code': '9'}],
            sale_rows=[{'product_code': 'PC1', 'sale_code': 'SC1', 'tag_code': '2'}],
        )

    def test_sale_only(self):
        df = pd.DataFrame([{'登记编码': 'PC1', '发行机构销售代码': 'SC1', '其他': 1}])
        out = ptu.enrich_product_tags(df, self.db, include_product_tag=False, include_sale_tag=True)
        self.assertNotIn('母产品标签', out.columns)
        self.assertIn('子产品标签', out.columns)
        self.assertEqual(list(out.columns)[-1], '子产品标签')

    def test_product_only(self):
        df = pd.DataFrame([{'登记编码': 'PC1', '其他': 1}])
        out = ptu.enrich_product_tags(df, self.db, include_product_tag=True, include_sale_tag=False)
        self.assertIn('母产品标签', out.columns)
        self.assertNotIn('子产品标签', out.columns)

    def test_none_requested_no_change(self):
        df = pd.DataFrame([{'登记编码': 'PC1'}])
        out = ptu.enrich_product_tags(df, self.db, include_product_tag=False, include_sale_tag=False)
        self.assertEqual(list(out.columns), ['登记编码'])

    def test_both_default_order(self):
        df = pd.DataFrame([{'登记编码': 'PC1', '发行机构销售代码': 'SC1'}])
        out = ptu.enrich_product_tags(df, self.db)
        self.assertEqual(list(out.columns)[-2:], ['母产品标签', '子产品标签'])

    def test_after_cols_inserts_after_basic_block(self):
        """after_cols：标签列紧跟基本信息块之后（用户口径 2026-09-22）"""
        df = pd.DataFrame([{
            '产品ID': 'P1', '登记编码': 'PC1', '发行机构销售代码': 'SC1',
            '收益率统计日期': '2026-09-22', '近1月年化收益率（%）': 1.0,
        }])
        out = ptu.enrich_product_tags(
            df, self.db, after_cols=['产品ID', '登记编码', '发行机构销售代码'],
        )
        self.assertEqual(
            list(out.columns),
            ['产品ID', '登记编码', '发行机构销售代码', '母产品标签', '子产品标签',
             '收益率统计日期', '近1月年化收益率（%）'],
        )

    def test_after_cols_sale_only(self):
        df = pd.DataFrame([{
            '登记编码': 'PC1', '发行机构销售代码': 'SC1', '收益率统计日期': '2026-09-22',
        }])
        out = ptu.enrich_product_tags(
            df, self.db, include_product_tag=False, include_sale_tag=True,
            after_cols=['登记编码', '发行机构销售代码'],
        )
        self.assertEqual(
            list(out.columns),
            ['登记编码', '发行机构销售代码', '子产品标签', '收益率统计日期'],
        )


if __name__ == '__main__':
    unittest.main()
