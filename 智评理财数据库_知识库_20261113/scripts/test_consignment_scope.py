# -*- coding: utf-8 -*-
"""契约测试：按代销机构圈定产品范围（范围下沉，规范 40 / 规范 I）。

覆盖：
  - purchase_utils.build_consignment_scope_exists_sql：EXISTS 片段含 valid/org_id/时点有效；
  - purchase_utils.resolve_consignment_sub_ids：去重保序、空入参报错、SQL 含 IS NULL 保护；
  - scoped_query_builder.build_product_scope_sql：consignment_org_ids 下沉 + 缺省不新增过滤。
纯逻辑 + fake 数据库，不连接真实 MySQL。
"""

import importlib.util
import os
import sys
import unittest

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_SCRIPT_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402,F401

import purchase_utils as pu  # noqa: E402
import scoped_query_builder as sqb  # noqa: E402


class _FakeDb:
    def __init__(self, rows):
        self._rows = rows
        self.sql = None

    def read_data(self, sql):
        self.sql = sql
        return list(self._rows)


class BuildConsignmentScopeSqlTest(unittest.TestCase):
    def test_exists_fragment_has_valid_org_and_null_guard(self):
        frag = pu.build_consignment_scope_exists_sql([2], '2026-09-30')
        self.assertIn('EXISTS (SELECT 1 FROM lh_dc_wealth_affiliate_agencies a', frag)
        self.assertIn('a.sub_id = s.sub_id', frag)
        self.assertIn('a.valid = 1', frag)
        self.assertIn('a.org_id IN (2)', frag)
        # 时点有效必须带 IS NULL 保护（规范 40.3）
        self.assertIn('a.consignment_start_date IS NULL', frag)
        self.assertIn('a.consignment_end_date IS NULL', frag)

    def test_multiple_org_ids_listed(self):
        frag = pu.build_consignment_scope_exists_sql([2, 7, 9], '2026-09-30')
        self.assertIn('a.org_id IN (2,7,9)', frag)

    def test_custom_sub_id_field_and_alias(self):
        frag = pu.build_consignment_scope_exists_sql(
            [2], '2026-09-30', sub_id_field='x.sub_id', alias='aff')
        self.assertIn('aff.sub_id = x.sub_id', frag)
        self.assertIn('aff.org_id IN (2)', frag)

    def test_empty_org_ids_raises(self):
        for bad in (None, [], ['x']):
            with self.subTest(org_ids=bad):
                with self.assertRaises(ValueError):
                    pu.build_consignment_scope_exists_sql(bad, '2026-09-30')


class ResolveConsignmentSubIdsTest(unittest.TestCase):
    def test_returns_deduped_preserving_order(self):
        db = _FakeDb([{'sub_id': 'a'}, {'sub_id': 'b'}, {'sub_id': 'a'}])
        self.assertEqual(pu.resolve_consignment_sub_ids(db, [2], '2026-09-30'),
                         ['a', 'b'])

    def test_sql_contains_valid_org_and_null_guard(self):
        db = _FakeDb([])
        pu.resolve_consignment_sub_ids(db, [2], '2026-09-30')
        self.assertIn('valid = 1', db.sql)
        self.assertIn('org_id IN (2)', db.sql)
        self.assertIn('consignment_start_date IS NULL', db.sql)
        self.assertIn('consignment_end_date IS NULL', db.sql)

    def test_empty_org_ids_raises(self):
        with self.assertRaises(ValueError):
            pu.resolve_consignment_sub_ids(_FakeDb([]), [], '2026-09-30')

    def test_none_rows_safe(self):
        class _NoneDb:
            def read_data(self, sql):
                return None
        self.assertEqual(pu.resolve_consignment_sub_ids(_NoneDb(), [2], '2026-09-30'), [])


class BuildProductScopeSinkTest(unittest.TestCase):
    def test_consignment_sinks_exists_into_where(self):
        res = sqb.build_product_scope_sql(
            survival_type='point', target_date='2026-09-30',
            consignment_org_ids=[2], consignment_as_of_date='2026-09-30',
        )
        self.assertIn('EXISTS (SELECT 1 FROM lh_dc_wealth_affiliate_agencies', res.sql)
        self.assertIn('a.org_id IN (2)', res.sql)
        self.assertEqual(res.filter_summary.get('consignment_org_ids'), [2])

    def test_consignment_falls_back_to_target_date(self):
        res = sqb.build_product_scope_sql(
            survival_type='point', target_date='2026-09-30',
            consignment_org_ids=[2],
        )
        self.assertIn("a.consignment_end_date >= '2026-09-30'", res.sql)

    def test_no_consignment_keeps_legacy_behaviour(self):
        res = sqb.build_product_scope_sql(
            survival_type='point', target_date='2026-09-30',
        )
        self.assertNotIn('affiliate_agencies', res.sql)
        self.assertNotIn('consignment_org_ids', res.filter_summary)

    def test_consignment_combines_with_field_filters(self):
        res = sqb.build_product_scope_sql(
            survival_type='point', target_date='2026-09-30',
            field_filters={'风险等级': [3]},
            consignment_org_ids=[2], consignment_as_of_date='2026-09-30',
        )
        self.assertIn('EXISTS (SELECT 1 FROM lh_dc_wealth_affiliate_agencies', res.sql)
        self.assertIn('s.internal_rating = 3', res.sql)


if __name__ == '__main__':
    unittest.main()