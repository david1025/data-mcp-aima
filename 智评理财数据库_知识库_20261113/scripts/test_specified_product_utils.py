#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""specified_product_utils 指定产品导出模块单元测试"""
import importlib.util
import os
import sys
import unittest

import pandas as pd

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


spu = _load_local_module('specified_product_utils', 'scripts/specified_product_utils.py')


class _MockDb:
    """按 SQL 关键字返回不同结果集；兼容 cursor 接口。"""

    def __init__(self, app_rows=None, sub_rows=None, org_rows=None, aff_rows=None):
        self.app_rows = app_rows or []
        self.sub_rows = sub_rows or []
        self.org_rows = org_rows or []
        self.aff_rows = aff_rows or []
        self._sql = ''
        self.sqls = []
        self.query_args = []

    def connect_db(self):
        pass

    @property
    def cursor(self):
        db = self

        class _Cursor:
            def execute(self, sql, args=()):
                db._sql = sql
                db.sqls.append(sql)
                db.query_args.append(args)

            def fetchall(self):
                if 'affiliate_agencies' in db._sql:
                    return db.aff_rows
                if 'app_product_data' in db._sql:
                    return db.app_rows
                if 'org_id' in db._sql and 'sub_product' in db._sql:
                    return db.org_rows
                return db.sub_rows

        return _Cursor()

    def close_db(self):
        pass


class TestLoadProductList(unittest.TestCase):
    def test_alias_columns_normalized(self):
        df = pd.DataFrame([
            {'产品登记编码': 'Z700', '份额代码': 'SC1', '销售行': '建行', '行内产品编号': 'XL1'},
        ])
        out = spu.load_product_list(df)
        self.assertIn('登记编码', out.columns)
        self.assertIn('发行机构销售代码', out.columns)
        self.assertIn('销售机构', out.columns)
        self.assertIn('销售机构销售代码', out.columns)
        self.assertEqual(out.iloc[0]['登记编码'], 'Z700')

    def test_disabled_rules_constant(self):
        self.assertEqual(
            spu.SPECIFIED_PRODUCT_DISABLED_RULES,
            ['R015', 'R025', 'R048', 'R049', 'R092'],
        )

    def test_strip_cell(self):
        self.assertEqual(spu.strip_cell(None), '')
        self.assertEqual(spu.strip_cell(float('nan')), '')
        self.assertEqual(spu.strip_cell('  A '), 'A')

    def test_extract_list_path(self):
        content = '按指定产品清单导出基本信息。清单文件：e:\\exports\\指定产品导出\\代销机构和销售机构销售代码.xlsx'
        self.assertEqual(spu.extract_list_path(content),
                         'e:\\exports\\指定产品导出\\代销机构和销售机构销售代码.xlsx')
        self.assertEqual(spu.extract_list_path('无路径'), '')


class TestMatchProducts(unittest.TestCase):
    def test_resolve_sale_org_ids_uses_exact_parameterized_name(self):
        class Db:
            def __init__(self):
                self.cursor = self
                self.sql = ''
                self.args = ()

            def execute(self, sql, args):
                self.sql, self.args = sql, args

            def fetchall(self):
                return [{'id': 7}]

        db = Db()
        name = "甲银行%' OR 1=1 --"
        self.assertEqual(spu.resolve_sale_org_ids(db, name), [7])
        self.assertNotIn(name, db.sql)
        self.assertNotIn('LIKE', db.sql)
        self.assertIn('valid=1', db.sql)
        self.assertEqual(db.args, (name, name))

    def test_multiple_sale_org_ids_need_confirmation(self):
        db = _MockDb(aff_rows=[{'sub_id': 'S1', 'org_id': 7, 'sale_code': 'A1'}],
                     sub_rows=[{'sub_id': 'S1', 'product_code': 'Z1',
                                'sale_code': 'SC1', 'main_flag': 1}])
        df = pd.DataFrame([{'销售机构': '重名机构', '销售机构销售代码': 'A1'}])
        res = spu.match_products(df, db, dimension='sub',
                                 sale_org_ids_by_name={'重名机构': [7, 8]})
        self.assertEqual(res.sub_ids, [])
        self.assertEqual(len(res.ambiguous), 1)

    def test_only_reg_code_expand_sub_shares(self):
        db = _MockDb(sub_rows=[
            {'product_code': 'Z700', 'sale_code': 'SC1', 'sub_id': 'S1', 'main_flag': 1, 'is_initial': 1},
            {'product_code': 'Z700', 'sale_code': 'SC2', 'sub_id': 'S2', 'main_flag': 0, 'is_initial': 0},
        ])
        df = pd.DataFrame([{'登记编码': 'Z700'}])
        res = spu.match_products(df, db, dimension='sub')
        self.assertEqual(res.sub_ids, ['S1', 'S2'])

    def test_only_reg_code_product_dimension(self):
        db = _MockDb(sub_rows=[
            {'product_code': 'Z700', 'sale_code': 'SC1', 'sub_id': 'S1', 'main_flag': 0, 'is_initial': 0},
            {'product_code': 'Z700', 'sale_code': 'SC2', 'sub_id': 'S2', 'main_flag': 1, 'is_initial': 1},
        ])
        df = pd.DataFrame([{'登记编码': 'Z700'}])
        res = spu.match_products(df, db, dimension='product')
        self.assertEqual(res.sub_ids, ['S2'])

    def test_code_and_issue_code_exact(self):
        db = _MockDb(sub_rows=[
            {'product_code': 'Z700', 'sale_code': 'SC1', 'sub_id': 'S1', 'main_flag': 1, 'is_initial': 1},
            {'product_code': 'Z700', 'sale_code': 'SC2', 'sub_id': 'S2', 'main_flag': 0, 'is_initial': 0},
        ])
        df = pd.DataFrame([{'登记编码': 'Z700', '发行机构销售代码': 'SC2'}])
        res = spu.match_products(df, db, dimension='sub')
        self.assertEqual(res.sub_ids, ['S2'])

    def test_sale_org_code_via_affiliate_table(self):
        db = _MockDb(
            aff_rows=[{'sub_id': 'S9', 'org_id': 2, 'sale_code': 'XL1'}],
            sub_rows=[{'sub_id': 'S9', 'product_code': 'Z700', 'sale_code': 'SC1'}],
        )
        df = pd.DataFrame([{'销售机构': '建行', '销售机构销售代码': 'XL1'}])
        res = spu.match_products(df, db, dimension='sub', sale_org_id=2)
        self.assertEqual(res.sub_ids, ['S9'])
        self.assertEqual(res.records[0]['登记编码'], 'Z700')
        self.assertEqual(res.records[0]['map_src'], 'affiliate_agencies')
        self.assertTrue(any('valid = 1' in sql and 'valid IS NULL' not in sql
                            for sql in db.sqls if 'affiliate_agencies' in sql))

    def test_affiliate_no_match_does_not_fall_back_to_registration(self):
        db = _MockDb(sub_rows=[{'sub_id': 'S1', 'product_code': 'Z1',
                                'sale_code': 'SC1'}])
        df = pd.DataFrame([{'销售机构': '甲银行', '销售机构销售代码': 'NO',
                            '登记编码': 'Z1', '发行机构销售代码': 'SC1'}])
        res = spu.match_products(df, db, dimension='sub',
                                 sale_org_ids_by_name={'甲银行': [7]})
        self.assertEqual(res.sub_ids, [])
        self.assertEqual(len(res.unmatched), 1)

    def test_malformed_affiliate_org_id_cannot_cross_match(self):
        db = _MockDb(
            aff_rows=[{'sub_id': 'S1', 'org_id': None, 'sale_code': 'A1'}],
            sub_rows=[{'sub_id': 'S1', 'product_code': 'Z1',
                       'sale_code': 'SC1', 'main_flag': 1}],
        )
        df = pd.DataFrame([{'销售机构': '甲银行', '销售机构销售代码': 'A1'}])
        res = spu.match_products(df, db, dimension='sub',
                                 sale_org_ids_by_name={'甲银行': [7]})
        self.assertEqual(res.sub_ids, [])
        self.assertEqual(len(res.unmatched), 1)

    def test_affiliate_sale_code_is_parameterized(self):
        db = _MockDb()
        code = "X\\' OR 1=1 --"
        df = pd.DataFrame([{'销售机构': '甲银行', '销售机构销售代码': code}])
        spu.match_products(df, db, dimension='sub',
                           sale_org_ids_by_name={'甲银行': [7]})
        sql_index = next(i for i, sql in enumerate(db.sqls)
                         if 'affiliate_agencies' in sql)
        self.assertNotIn(code, db.sqls[sql_index])
        self.assertIn(code, db.query_args[sql_index])

    def test_affiliate_different_share_keys_need_confirmation(self):
        db = _MockDb(
            aff_rows=[{'sub_id': 'S1', 'org_id': 7, 'sale_code': 'A1'},
                      {'sub_id': 'S2', 'org_id': 7, 'sale_code': 'A1'}],
            sub_rows=[{'sub_id': 'S1', 'product_code': 'Z1', 'sale_code': 'SC1',
                       'main_flag': 1},
                      {'sub_id': 'S2', 'product_code': 'Z2', 'sale_code': 'SC2',
                       'main_flag': 1}],
        )
        df = pd.DataFrame([{'销售机构': '甲银行', '销售机构销售代码': 'A1'}])
        res = spu.match_products(df, db, dimension='sub',
                                 sale_org_ids_by_name={'甲银行': [7]})
        self.assertEqual(res.sub_ids, [])
        self.assertEqual(len(res.records), 0)
        self.assertEqual(len(res.ambiguous), 1)
        self.assertEqual(len(res.ambiguous[0]['candidates']), 2)

    def test_affiliate_conflicting_issue_code_is_not_overwritten(self):
        db = _MockDb(
            aff_rows=[{'sub_id': 'S1', 'org_id': 7, 'sale_code': 'A1'}],
            sub_rows=[{'sub_id': 'S1', 'product_code': 'Z1',
                       'sale_code': 'SC1', 'main_flag': 1}],
        )
        df = pd.DataFrame([{'销售机构': '甲银行', '销售机构销售代码': 'A1',
                            '发行机构销售代码': 'OTHER'}])
        res = spu.match_products(df, db, dimension='sub',
                                 sale_org_ids_by_name={'甲银行': [7]})
        self.assertEqual(res.sub_ids, [])
        self.assertEqual(len(res.unmatched), 1)

    def test_affiliate_missing_share_identity_needs_confirmation(self):
        db = _MockDb(
            aff_rows=[{'sub_id': 'S1', 'org_id': 7, 'sale_code': 'A1'}],
            sub_rows=[{'sub_id': 'S1', 'product_code': '',
                       'sale_code': '', 'main_flag': 1}],
        )
        df = pd.DataFrame([{'销售机构': '甲银行', '销售机构销售代码': 'A1'}])
        res = spu.match_products(df, db, dimension='sub',
                                 sale_org_ids_by_name={'甲银行': [7]})
        self.assertEqual(res.sub_ids, [])
        self.assertEqual(len(res.ambiguous), 1)

    def test_affiliate_same_share_key_selects_main_flag_then_sub_id(self):
        db = _MockDb(
            aff_rows=[{'sub_id': 'S9', 'org_id': 7, 'sale_code': 'A1'},
                      {'sub_id': 'S2', 'org_id': 7, 'sale_code': 'A1'},
                      {'sub_id': 'S1', 'org_id': 7, 'sale_code': 'A1'}],
            sub_rows=[{'sub_id': 'S9', 'product_code': 'Z1', 'sale_code': 'SC1',
                       'main_flag': 0},
                      {'sub_id': 'S2', 'product_code': 'Z1', 'sale_code': 'SC1',
                       'main_flag': 1},
                      {'sub_id': 'S1', 'product_code': 'Z1', 'sale_code': 'SC1',
                       'main_flag': 1}],
        )
        df = pd.DataFrame([{'销售机构': '甲银行', '销售机构销售代码': 'A1'}])
        res = spu.match_products(df, db, dimension='sub',
                                 sale_org_ids_by_name={'甲银行': [7]})
        self.assertEqual(res.sub_ids, ['S1'])

    def test_query_error_is_not_unmatched(self):
        class BrokenDb:
            @property
            def cursor(self):
                class Cursor:
                    def execute(self, sql, params=()):
                        raise RuntimeError('query failed')
                return Cursor()

        with self.assertRaisesRegex(RuntimeError, 'query failed'):
            spu.match_products(pd.DataFrame([{'登记编码': 'Z1'}]),
                               BrokenDb(), dimension='sub')

    def test_multi_org_row_scoped(self):
        db = _MockDb(
            aff_rows=[
                {'sub_id': 'S1', 'org_id': 7, 'sale_code': 'A1'},
                {'sub_id': 'S2', 'org_id': 13, 'sale_code': 'B1'},
            ],
            sub_rows=[
                {'sub_id': 'S1', 'product_code': 'Z1', 'sale_code': 'SC1'},
                {'sub_id': 'S2', 'product_code': 'Z2', 'sale_code': 'SC2'},
            ],
        )
        df = pd.DataFrame([
            {'销售机构': '招商银行', '销售机构销售代码': 'A1'},
            {'销售机构': '平安银行', '销售机构销售代码': 'B1'},
        ])
        res = spu.match_products(df, db, dimension='sub',
                                 sale_org_ids_by_name={'招商银行': [7], '平安银行': [13]})
        self.assertEqual(res.sub_ids, ['S1', 'S2'])
        self.assertEqual(len(res.unmatched), 0)

    def test_multi_org_no_cross_org_match(self):
        db = _MockDb(
            aff_rows=[{'sub_id': 'S1', 'org_id': 7, 'sale_code': 'A1'}],
            sub_rows=[{'sub_id': 'S1', 'product_code': 'Z1', 'sale_code': 'SC1'}],
        )
        df = pd.DataFrame([{'销售机构': '平安银行', '销售机构销售代码': 'A1'}])
        res = spu.match_products(df, db, dimension='sub',
                                 sale_org_ids_by_name={'平安银行': [13]})
        self.assertEqual(res.sub_ids, [])
        self.assertEqual(len(res.unmatched), 1)

    def test_same_row_multi_subid_same_key_collapse(self):
        db = _MockDb(
            aff_rows=[
                {'sub_id': 'S1a', 'org_id': 13, 'sale_code': 'PA1'},
                {'sub_id': 'S1b', 'org_id': 13, 'sale_code': 'PA1'},
            ],
            sub_rows=[
                {'sub_id': 'S1a', 'product_code': 'Z1', 'sale_code': 'SC1'},
                {'sub_id': 'S1b', 'product_code': 'Z1', 'sale_code': 'SC1'},
            ],
        )
        df = pd.DataFrame([{'销售机构': '平安银行', '销售机构销售代码': 'PA1'}])
        res = spu.match_products(df, db, dimension='sub',
                                 sale_org_ids_by_name={'平安银行': [13]})
        self.assertEqual(len(res.records), 1)
        self.assertEqual(len(res.duplicate_keys), 0)

    def test_only_issue_sale_code_unique(self):
        db = _MockDb(sub_rows=[{'product_code': 'Z700', 'sale_code': 'SC1',
                                'sub_id': 'S1', 'main_flag': 1, 'is_initial': 1}])
        df = pd.DataFrame([{'发行机构销售代码': 'SC1'}])
        res = spu.match_products(df, db, dimension='sub')
        self.assertEqual(res.sub_ids, ['S1'])

    def test_only_issue_sale_code_ambiguous(self):
        db = _MockDb(sub_rows=[
            {'product_code': 'Z700', 'sale_code': 'SC1', 'sub_id': 'S1', 'main_flag': 1, 'is_initial': 1},
            {'product_code': 'Z800', 'sale_code': 'SC1', 'sub_id': 'S2', 'main_flag': 1, 'is_initial': 1},
        ])
        df = pd.DataFrame([{'发行机构销售代码': 'SC1'}])
        res = spu.match_products(df, db, dimension='sub')
        self.assertEqual(res.sub_ids, [])
        self.assertEqual(len(res.ambiguous), 1)
        self.assertEqual(len(res.unmatched), 0)

    def test_unmatched_reported(self):
        db = _MockDb(sub_rows=[])
        df = pd.DataFrame([{'登记编码': 'Z999'}])
        res = spu.match_products(df, db, dimension='sub')
        self.assertEqual(res.sub_ids, [])
        self.assertEqual(len(res.unmatched), 1)

    def test_duplicate_detected(self):
        db = _MockDb(sub_rows=[
            {'product_code': 'Z700', 'sale_code': 'SC1', 'sub_id': 'S1', 'main_flag': 1, 'is_initial': 1},
        ])
        df = pd.DataFrame([{'登记编码': 'Z700'}, {'登记编码': 'Z700'}])
        res = spu.match_products(df, db, dimension='sub')
        self.assertEqual(res.duplicate_keys, ['Z700|SC1'])


class TestSupport(unittest.TestCase):
    def test_all_ambiguous_does_not_silently_return_empty_export(self):
        res = spu.MatchResult(ambiguous=[{'清单序号': '1'}])
        with self.assertRaisesRegex(ValueError, '待人工确认'):
            spu.ensure_actionable_matches(res)

    def test_all_unmatched_does_not_silently_return_empty_export(self):
        res = spu.MatchResult(unmatched=[{'清单序号': '1'}])
        with self.assertRaisesRegex(ValueError, '未匹配'):
            spu.ensure_actionable_matches(res)

    def test_partial_match_allows_reminder_report(self):
        res = spu.MatchResult(sub_ids=['S1'], ambiguous=[{'清单序号': '2'}])
        spu.ensure_actionable_matches(res)

    def test_resolve_org_ids_for_sub_ids(self):
        db = _MockDb(org_rows=[{'org_id': 2, 'sub_id': 'S1'}, {'org_id': 2, 'sub_id': 'S1'},
                               {'org_id': 5, 'sub_id': 'S2'}])
        self.assertEqual(spu.resolve_org_ids_for_sub_ids(db, ['S1', 'S2']), [2, 5])

    def test_build_reminder_three_categories(self):
        res = spu.MatchResult(sub_ids=['S1'], unmatched=[{'登记编码': 'Z9'}],
                              duplicate_keys=['Z700|SC1'])
        df = pd.DataFrame([{'登记编码': 'Z1', '发行机构销售代码': 'SC1', '实际募集情况说明': '募集失败'}])
        rem = spu.build_reminder(res, df)
        self.assertEqual(len(rem['unmatched']), 1)
        self.assertEqual(len(rem['duplicates']), 1)
        self.assertEqual(len(rem['raising_failed']), 1)

    def test_build_check_requirement_spec_carries_reminder(self):
        rem = {'unmatched': [], 'ambiguous': [], 'duplicates': [], 'raising_failed': []}
        spec = spu.build_check_requirement_spec(rem, 'sub', '2026-09-24')
        self.assertEqual(spec['product_scope']['task_category'], '指定产品导出')
        self.assertEqual(spec['product_scope']['survival_type'], 'no_filter')
        self.assertEqual(spec['product_scope']['date_method'], 'not_applicable')
        self.assertIn('specified_product_reminder', spec['product_scope'])


class TestOutputAndOptions(unittest.TestCase):
    def test_build_output_expands_and_carries_user_cols(self):
        df_in = pd.DataFrame([
            {'序号': '1', '销售机构': '招商银行', '销售机构销售代码': 'JX020208'},
            {'序号': '2', '销售机构': '招商银行', '销售机构销售代码': 'JX020216'},
        ])
        res = spu.MatchResult(records=[
            {'input_index': 0, '登记编码': 'Z1', '发行机构销售代码': 'SC1', 'sub_id': 'S1',
             'map_src': 'app_product_data'},
            {'input_index': 1, '登记编码': 'Z2', '发行机构销售代码': 'SC2', 'sub_id': 'S2',
             'map_src': 'app_product_data'},
        ], sub_ids=['S1', 'S2'])
        df_fields = pd.DataFrame([
            {'登记编码': 'Z1', '发行机构销售代码': 'SC1', '产品ID': 'P1', '实际募集情况说明': ''},
            {'登记编码': 'Z2', '发行机构销售代码': 'SC2', '产品ID': 'P2', '实际募集情况说明': ''},
        ])
        out, missing = spu.build_output(df_in, res, df_fields, 'sub')
        self.assertEqual(len(out), 2)
        self.assertEqual(missing, [])
        self.assertEqual(list(out['清单序号']), [1, 2])
        self.assertIn('销售机构销售代码', out.columns)
        self.assertEqual(out.iloc[0]['销售机构销售代码'], 'JX020208')

    def test_build_output_missing_fields_reported(self):
        df_in = pd.DataFrame([{'序号': '1', '登记编码': 'Z1'}])
        res = spu.MatchResult(records=[
            {'input_index': 0, '登记编码': 'Z1', '发行机构销售代码': 'SC1', 'sub_id': 'S1',
             'map_src': '登记编码展开'}], sub_ids=['S1'])
        df_fields = pd.DataFrame([{'登记编码': 'Z9', '发行机构销售代码': 'SC9'}])
        out, missing = spu.build_output(df_in, res, df_fields, 'sub')
        self.assertEqual(len(out), 0)
        self.assertEqual(len(missing), 1)

    def test_resolve_sort_config(self):
        self.assertEqual(spu.resolve_sort_config('指定产品的默认排序')['sort_columns'],
                         [('清单序号', True)])
        self.assertEqual(
            spu.resolve_sort_config('登记编码升序+发行机构销售代码升序')['sort_columns'],
            [('登记编码', True), ('发行机构销售代码', True)])
        self.assertIsNone(spu.resolve_sort_config('用户自行输入'))

    def test_resolve_uniqueness_fields(self):
        cols = ['登记编码', '发行机构销售代码', '销售机构', '销售机构销售代码']
        self.assertEqual(spu.resolve_uniqueness_fields('用户指定的产品字段', cols),
                         ['登记编码', '发行机构销售代码', '销售机构', '销售机构销售代码'])
        self.assertEqual(spu.resolve_uniqueness_fields('用户指定的产品字段', ['销售机构', '销售机构销售代码']),
                         ['销售机构', '销售机构销售代码'])

    def test_build_reminder_dedupes_raising_failed(self):
        res = spu.MatchResult(sub_ids=['S1'])
        df = pd.DataFrame([
            {'登记编码': 'Z1', '发行机构销售代码': 'SC1', '实际募集情况说明': '募集失败'},
            {'登记编码': 'Z1', '发行机构销售代码': 'SC1', '实际募集情况说明': '募集失败'},
        ])
        rem = spu.build_reminder(res, df)
        self.assertEqual(len(rem['raising_failed']), 1)


if __name__ == '__main__':
    unittest.main()
