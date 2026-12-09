# -*- coding: utf-8 -*-
"""契约测试：任务级「指定产品范围」统一入口（specified_product_utils v1.4.0）。

覆盖：sub_id 归一、直接白名单键、清单文件路径需数据库、scope 反查发行机构、
无白名单时返回 None（保持既有行为）。纯逻辑 + fake 数据库，不连接真实 MySQL。
"""

import unittest

import specified_product_utils as spu


class FakeCursor:
    def __init__(self, rows):
        self._rows = rows

    def execute(self, sql, params=()):
        return None

    def fetchall(self):
        return list(self._rows)


class FakeDb:
    def __init__(self, rows):
        self.cursor = FakeCursor(rows)


class NormalizeSubIdsTest(unittest.TestCase):
    def test_strips_dedups_and_drops_empty(self):
        self.assertEqual(spu.normalize_sub_ids([' a ', 'a', '', None, 'b']),
                         ['a', 'b'])

    def test_none_returns_empty(self):
        self.assertEqual(spu.normalize_sub_ids(None), [])


class ResolveWhitelistTest(unittest.TestCase):
    def test_direct_key_returns_normalized(self):
        task = {spu.SUB_ID_WHITELIST_KEY: ['x', 'x', ' y ']}
        self.assertEqual(spu.resolve_sub_id_whitelist(task), ['x', 'y'])

    def test_empty_key_falls_through_to_none(self):
        self.assertIsNone(spu.resolve_sub_id_whitelist(
            {spu.SUB_ID_WHITELIST_KEY: [], '任务内容': '全市场存续'}))
        self.assertIsNone(spu.resolve_sub_id_whitelist({'任务内容': '全市场存续'}))

    def test_list_path_without_db_raises(self):
        task = {'任务内容': '按清单 exports/p/清单.xlsx 导出'}
        with self.assertRaises(TypeError):
            spu.resolve_sub_id_whitelist(task)

    def test_key_is_shared_with_benchmark_theme(self):
        self.assertEqual(spu.SUB_ID_WHITELIST_KEY, 'sub_id白名单')


class ResolveScopeTest(unittest.TestCase):
    def test_scope_derives_org_ids_from_whitelist(self):
        db = FakeDb([{'org_id': 7}, {'org_id': 7}, {'org_id': 9}])
        scope = spu.resolve_specified_scope({spu.SUB_ID_WHITELIST_KEY: ['a', 'b']}, db)
        self.assertIsNotNone(scope)
        self.assertEqual(scope.sub_ids, ['a', 'b'])
        self.assertEqual(scope.org_ids, [7, 9])

    def test_scope_none_when_no_whitelist_keeps_legacy_behaviour(self):
        self.assertIsNone(spu.resolve_specified_scope({'任务内容': '城商理财公司'}, None))

    def test_scope_without_db_skips_org_lookup(self):
        scope = spu.resolve_specified_scope({spu.SUB_ID_WHITELIST_KEY: ['a']}, None)
        self.assertEqual(scope.sub_ids, ['a'])
        self.assertEqual(scope.org_ids, [])


if __name__ == '__main__':
    unittest.main()
