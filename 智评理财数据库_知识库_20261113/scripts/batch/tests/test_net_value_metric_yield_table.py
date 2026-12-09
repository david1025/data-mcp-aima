# -*- coding: utf-8 -*-
"""测试「指标计算」适配器的收益率表选择（v2.6.0：混合范围按产品类型分表取数）

背景：
  - 规范《净值计算指标导出底层逻辑》§3.3：现金管理类（investment_type=5）走复利
    收益率表，其他产品走单利收益率表；混合范围须"分别查询两张表再合并结果"。
  - v2.5.0 的 _apply_yield_table_type 在混合范围下把 mixed 折叠为**单利**，
    现金管理类被按单利取数（口径错误）。
  - v2.6.0 改为 _plan_yield_queries 规划取数批次，保证「现金管理类必须走复利」。

覆盖：
  1) 全现金管理类 → 单批次，指标落到**复利**表变体；
  2) 全非现金管理类 → 单批次，落到**单利**表变体；
  3) 混合 → 两批次（复利批=现金类 sub_ids、单利批=非现金类 sub_ids），
     且两批次的收益率列映射到**同一中文列名**；
  4) 复利/单利变体确实指向各自的按年分表（与 SQL 模板联动核对）；
  5) sub_ids 按 investment_type 拆分的兜底行为；
  6) 兼容入口 _apply_yield_table_type 返回规划后查询指标键并集。
"""
import importlib.util
import os
import sys
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.dirname(_BATCH_DIR)
for _p in (_SCRIPTS_DIR, _BATCH_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402,F401

import net_value_metric_utils as nvmu  # noqa: E402


def _load_adapter():
    existing = sys.modules.get('net_value_metric')
    if existing is not None:
        return existing
    path = os.path.join(_SCRIPTS_DIR, 'batch', 'adapters', 'net_value_metric.py')
    spec = importlib.util.spec_from_file_location('net_value_metric', path)
    if spec is None or spec.loader is None:
        raise ImportError(f'无法加载适配器: {path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault('net_value_metric', module)
    spec.loader.exec_module(module)
    return module


adapter = _load_adapter()

YIELD_METRICS = [
    'seven_day_annualized_simple_return',
    'establishment_annualized_simple_return',
]
NON_YIELD_METRIC = 'month_max_drawdown'


class FakeDb:
    """最小数据库桩：仅实现 read_data（供 _split_sub_ids_by_cash 使用）。"""

    def __init__(self, rows):
        self.rows = rows

    def read_data(self, sql, params=None):
        return self.rows


class TestYieldTablePlanning(unittest.TestCase):

    def test_001_variant_metric_conversion(self):
        self.assertEqual(
            adapter._variant_metric('seven_day', 'annualized_simple_return', 'compound'),
            'seven_day_annualized_compound_return')
        self.assertEqual(
            adapter._variant_metric('establishment', 'annualized_compound_return', 'simple'),
            'establishment_annualized_simple_return')

    def test_002_classify_yield_and_other(self):
        yield_items, others = adapter._classify_yield_metrics(
            YIELD_METRICS + [NON_YIELD_METRIC])
        self.assertEqual([m for m, _w, _b in yield_items], YIELD_METRICS)
        self.assertEqual([w for _m, w, _b in yield_items], ['seven_day', 'establishment'])
        self.assertEqual(others, [NON_YIELD_METRIC])

    def test_003_all_cash_goes_compound(self):
        calls, label_map = adapter._plan_for_table_type(
            YIELD_METRICS + [NON_YIELD_METRIC], 'compound', ['C1', 'C2'], [])
        self.assertEqual(len(calls), 1)
        query, ids = calls[0]
        self.assertEqual(sorted(ids), ['C1', 'C2'])
        self.assertIn('seven_day_annualized_compound_return', query)
        self.assertIn('establishment_annualized_compound_return', query)
        self.assertIn(NON_YIELD_METRIC, query)
        self.assertNotIn('seven_day_annualized_simple_return', query)
        self.assertEqual(label_map['seven_day_annualized_compound_return'],
                         label_map['seven_day_annualized_simple_return'])

    def test_004_all_non_cash_goes_simple(self):
        calls, label_map = adapter._plan_for_table_type(
            YIELD_METRICS + [NON_YIELD_METRIC], 'simple', [], ['Z1'])
        self.assertEqual(len(calls), 1)
        query, ids = calls[0]
        self.assertEqual(ids, ['Z1'])
        self.assertIn('seven_day_annualized_simple_return', query)
        self.assertIn('establishment_annualized_simple_return', query)
        self.assertIn(NON_YIELD_METRIC, query)
        self.assertNotIn('seven_day_annualized_compound_return', query)

    def test_005_mixed_splits_into_two_calls(self):
        calls, label_map = adapter._plan_for_table_type(
            YIELD_METRICS + [NON_YIELD_METRIC], 'mixed', ['C1', 'C2'], ['Z1'])
        self.assertEqual(len(calls), 2)
        (q_cash, ids_cash), (q_other, ids_other) = calls

        self.assertEqual(sorted(ids_cash), ['C1', 'C2'])
        self.assertEqual(ids_other, ['Z1'])

        self.assertIn('seven_day_annualized_compound_return', q_cash)
        self.assertIn('establishment_annualized_compound_return', q_cash)
        self.assertNotIn('seven_day_annualized_simple_return', q_cash)

        self.assertIn('seven_day_annualized_simple_return', q_other)
        self.assertIn('establishment_annualized_simple_return', q_other)
        self.assertNotIn('seven_day_annualized_compound_return', q_other)

        self.assertIn(NON_YIELD_METRIC, q_cash)
        self.assertIn(NON_YIELD_METRIC, q_other)

        self.assertEqual(label_map['seven_day_annualized_compound_return'],
                         label_map['seven_day_annualized_simple_return'])
        self.assertEqual(label_map['seven_day_annualized_compound_return'],
                         nvmu.get_metric_label('seven_day_annualized_simple_return'))

    def test_006_no_yield_metrics_single_call(self):
        calls, label_map = adapter._plan_for_table_type(
            [NON_YIELD_METRIC], 'mixed', ['C1'], ['Z1'])
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], [NON_YIELD_METRIC])
        self.assertEqual(sorted(calls[0][1]), ['C1', 'Z1'])

    def test_007_compound_variant_targets_compound_year_table(self):
        template, column, suffix = nvmu.resolve_metric_table_template(
            'seven_day_annualized_compound_return')
        self.assertEqual(template, 'lh_dc_wealth_annualized_compound_return_{year}')
        self.assertEqual(column, 'seven_day_annualized_compound_return')
        self.assertIsNone(suffix)

        template_s, column_s, _ = nvmu.resolve_metric_table_template(
            'establishment_annualized_simple_return')
        self.assertEqual(template_s, 'lh_dc_wealth_annualized_simple_return_{year}')
        self.assertEqual(column_s, 'establishment_annualized_simple_return')

    def test_008_split_sub_ids_by_cash(self):
        db = FakeDb([
            {'sub_id': 'C1', 'investment_type': 5},
            {'sub_id': 'C2', 'investment_type': 1},
            {'sub_id': 'C3', 'investment_type': '5'},
        ])
        cash, other = adapter._split_sub_ids_by_cash(['C1', 'C2', 'C3', 'C4'], db)
        self.assertEqual(cash, ['C1', 'C3'])
        self.assertEqual(other, ['C2', 'C4'])

    def test_009_split_failure_falls_back_to_simple(self):
        class BrokenDb:
            def read_data(self, sql, params=None):
                raise RuntimeError('db down')

        cash, other = adapter._split_sub_ids_by_cash(['C1', 'C2'], BrokenDb())
        self.assertEqual(cash, [])
        self.assertEqual(other, ['C1', 'C2'])

    def test_010_plan_queries_dispatch_mixed(self):
        from unittest import mock
        db = FakeDb([
            {'sub_id': 'C1', 'investment_type': 5},
            {'sub_id': 'Z1', 'investment_type': 1},
        ])
        with mock.patch.object(nvmu, 'resolve_yield_table_type_for_products',
                               return_value='mixed'):
            calls, _ = adapter._plan_yield_queries(YIELD_METRICS, ['C1', 'Z1'], db)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][1], ['C1'])
        self.assertEqual(calls[1][1], ['Z1'])
        self.assertIn('seven_day_annualized_compound_return', calls[0][0])
        self.assertIn('seven_day_annualized_simple_return', calls[1][0])

    def test_011_plan_queries_dispatch_all_cash(self):
        from unittest import mock
        db = FakeDb([])
        with mock.patch.object(nvmu, 'resolve_yield_table_type_for_products',
                               return_value='compound'):
            calls, _ = adapter._plan_yield_queries(YIELD_METRICS, ['C1'], db)
        self.assertEqual(len(calls), 1)
        self.assertIn('seven_day_annualized_compound_return', calls[0][0])

    def test_012_legacy_apply_yield_table_type_compat(self):
        from unittest import mock
        db = FakeDb([
            {'sub_id': 'C1', 'investment_type': 5},
            {'sub_id': 'Z1', 'investment_type': 1},
        ])
        with mock.patch.object(nvmu, 'resolve_yield_table_type_for_products',
                               return_value='mixed'):
            keys = adapter._apply_yield_table_type(
                YIELD_METRICS + [NON_YIELD_METRIC], ['C1', 'Z1'], db)
        self.assertIn('seven_day_annualized_compound_return', keys)
        self.assertIn('seven_day_annualized_simple_return', keys)
        self.assertIn(NON_YIELD_METRIC, keys)
        self.assertEqual(len(keys), len(set(keys)))


class TestChunkedFetch(unittest.TestCase):
    """v2.6.1：全市场按 sub_id 分批（chunk）取数，避免单条巨大 IN 导致取数极慢。"""

    def test_101_chunked_basic(self):
        self.assertEqual(list(adapter._chunked([1, 2, 3, 4, 5], 2)), [[1, 2], [3, 4], [5]])
        self.assertEqual(list(adapter._chunked([], 2)), [])
        self.assertEqual(list(adapter._chunked([1, 2], 0)), [[1, 2]])

    def test_102_default_chunk_size(self):
        self.assertEqual(adapter._SUB_ID_CHUNK_SIZE, 2000)

    def test_103_fetch_splits_and_concats(self):
        seen = []

        def fake_export(metrics, sub_ids, **kwargs):
            seen.append(list(sub_ids))
            rows = [{'子产品ID': s, 'm': 1} for s in sub_ids]
            return {'data': rows, 'column_labels': {}}

        calls = [(['m'], list('abcde')), (['m'], [])]
        frames = adapter._fetch_metric_frames(fake_export, {}, calls, chunk_size=2)
        self.assertEqual(seen, [['a', 'b'], ['c', 'd'], ['e']])
        self.assertEqual(sum(len(f) for f in frames), 5)

    def test_104_fetch_custom_chunk_size(self):
        seen = []

        def fake_export(metrics, sub_ids, **kwargs):
            seen.append(len(sub_ids))
            return {'data': [], 'column_labels': {}}

        adapter._fetch_metric_frames(fake_export, {}, [(['m'], list(range(7)))], chunk_size=3)
        self.assertEqual(seen, [3, 3, 1])

    def test_105_fetch_skips_empty_batch(self):
        seen = []

        def fake_export(metrics, sub_ids, **kwargs):
            seen.append(list(sub_ids))
            return {'data': [], 'column_labels': {}}

        adapter._fetch_metric_frames(fake_export, {}, [([], ['x']), (['m'], [])], chunk_size=2)
        self.assertEqual(seen, [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
