#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""最大回撤时间列导出（指标计算主题）+ R082 误报修复 单元测试（2026-09-23）。

覆盖：
  1. 适配器 _parse_drawdown_time_request 关键词解析；
  2. 适配器 _apply_drawdown_time_columns 天数派生与"未显式请求日期列剔除"；
  3. R082 _is_date_column 对回撤发生/修复日期的排除（误报修复）。
"""
import os
import sys
import unittest

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
sys.path.insert(0, os.path.join(_SCRIPT_DIR, 'batch'))

import pandas as pd  # noqa: E402

import task_router  # noqa: E402

_nvm_adapter = sys.modules['adapter_net_value_metric']

_CONTENT = (
    '帮我导出当前存续的股份制理财公司的产品，统计字段是基本信息、今年以来收益率和'
    '今年以来最大回撤，以及今年以来最大回撤的发生时间、修复时间。回撤时间列需同时'
    '导出日期与天数：今年以来最大回撤开始日期、今年以来最大回撤结束日期、'
    '今年以来最大回撤修复日期、今年以来最大回撤持续时间（天）、'
    '今年以来最大回撤修复时间（天）。'
)

_START = '本年以来最大回撤开始日期'
_END = '本年以来最大回撤结束日期'
_FIX = '本年以来最大回撤修复日期'
_DUR = '本年以来最大回撤持续时间（天）'
_REC = '本年以来最大回撤修复时间（天）'
_ALL_DATES = {'max_drawdown_start_date', 'max_drawdown_end_date', 'max_drawdown_fix_date'}
_METRICS = [
    'this_year_max_drawdown', 'this_year_annualized_simple_return',
    'this_year_max_drawdown_start_date', 'this_year_max_drawdown_end_date',
    'this_year_max_drawdown_fix_date',
]


class TestDrawdownTimeParse(unittest.TestCase):
    def test_parse_full_request(self):
        dates, durations = _nvm_adapter._parse_drawdown_time_request(_CONTENT)
        self.assertEqual(dates, _ALL_DATES)
        self.assertTrue(durations)

    def test_parse_absent_keywords(self):
        dates, durations = _nvm_adapter._parse_drawdown_time_request(
            '导出全市场存续产品的基本信息')
        self.assertEqual(dates, set())
        self.assertFalse(durations)

    def test_parse_date_only_without_durations(self):
        dates, durations = _nvm_adapter._parse_drawdown_time_request(
            '导出今年以来最大回撤开始日期、今年以来最大回撤结束日期、今年以来最大回撤修复日期')
        self.assertEqual(dates, _ALL_DATES)
        self.assertFalse(durations)


def _sample_df():
    return pd.DataFrame({
        '子产品ID': ['a', 'b', 'c'],
        _START: ['2026-01-10', '2026-02-01', None],
        _END: ['2026-01-20', '2026-01-15', None],
        _FIX: ['2026-02-05', None, None],
    })


class TestApplyDrawdownTimeColumns(unittest.TestCase):
    def test_durations_derived_and_dates_kept(self):
        out = _nvm_adapter._apply_drawdown_time_columns(
            _sample_df(), _METRICS, set(_ALL_DATES), True)
        for col in (_START, _END, _FIX, _DUR, _REC):
            self.assertIn(col, out.columns)
        # 正序：10 天 / 16 天
        self.assertEqual(out[_DUR].iloc[0], 10)
        self.assertEqual(out[_REC].iloc[0], 16)
        # 逆序（结束早于开始）→ 空
        self.assertTrue(pd.isna(out[_DUR].iloc[1]))
        # 未修复（修复缺失）→ 空
        self.assertTrue(pd.isna(out[_REC].iloc[1]))
        # 全缺 → 空
        self.assertTrue(pd.isna(out[_DUR].iloc[2]))

    def test_unrequested_date_columns_dropped(self):
        # 仅显式请求"修复日期"，持续/修复天数需三日期派生
        out = _nvm_adapter._apply_drawdown_time_columns(
            _sample_df(), _METRICS, {'max_drawdown_fix_date'}, True)
        self.assertIn(_FIX, out.columns)
        self.assertNotIn(_START, out.columns)
        self.assertNotIn(_END, out.columns)
        self.assertIn(_DUR, out.columns)
        self.assertIn(_REC, out.columns)

    def test_no_duration_when_not_requested(self):
        out = _nvm_adapter._apply_drawdown_time_columns(
            _sample_df(), _METRICS, set(_ALL_DATES), False)
        self.assertNotIn(_DUR, out.columns)
        self.assertNotIn(_REC, out.columns)


class TestR082DrawdownDateExclusion(unittest.TestCase):
    def test_is_date_column_excludes_drawdown_dates(self):
        from check_rules.export_governance_rules import _is_date_column
        # 统计日期列仍识别
        self.assertTrue(_is_date_column('最大回撤统计日期'))
        self.assertTrue(_is_date_column('收益率统计日期'))
        self.assertTrue(_is_date_column('产品实际成立日期'))
        # 回撤发生/修复日期为数据日期，不再判为统计日期列（v1.5 误报修复）
        self.assertFalse(_is_date_column(_START))
        self.assertFalse(_is_date_column(_END))
        self.assertFalse(_is_date_column(_FIX))


def _finalize_sample_df():
    return pd.DataFrame({
        '产品ID': [1], '子产品ID': ['a'], 'product_id': [9],
        'calculate_date': ['2026-09-23'],
        'this_year_annualized_simple_return_calculate_date': ['2026-09-23'],
        'this_year_max_drawdown_calculate_date': ['2026-09-22'],
        'this_year_max_drawdown_start_date_calculate_date': ['2026-09-22'],
        '本年以来最大回撤（%）': [1.2], '本年以来年化收益率（%）': [3.4],
        _START: ['2026-02-20'], _END: ['2026-03-02'], _FIX: ['2026-03-10'],
        _DUR: [10], _REC: [8],
    })


class TestFinalizeAndReorder(unittest.TestCase):
    def test_per_family_stat_date_and_engine_key_drop(self):
        out = _nvm_adapter._finalize_metric_columns(_finalize_sample_df(), _METRICS)
        self.assertNotIn('product_id', out.columns)
        self.assertNotIn('calculate_date', out.columns)   # 冗余聚合列被剔除
        self.assertIn('收益率统计日期', out.columns)
        self.assertIn('最大回撤统计日期', out.columns)
        # 同族统计日期列合并为一列
        self.assertEqual(list(out.columns).count('最大回撤统计日期'), 1)

    def test_display_order(self):
        out = _nvm_adapter._finalize_metric_columns(_finalize_sample_df(), _METRICS)
        out = _nvm_adapter._reorder_metric_columns(
            out, _METRICS, ['产品ID', '子产品ID'],
            {'this_year': [_DUR, _REC]})
        self.assertEqual(list(out.columns), [
            '产品ID', '子产品ID', '收益率统计日期', '本年以来年化收益率（%）',
            '最大回撤统计日期', '本年以来最大回撤（%）',
            _START, _END, _FIX, _DUR, _REC,
        ])


class TestR101MaxDrawdownTimeCompleteness(unittest.TestCase):
    def test_flags_incomplete_pair(self):
        from check_rules.base_rule import CheckContext
        from check_rules.completeness_rules import check_max_drawdown_time_completeness as r101
        df = pd.DataFrame({
            '产品ID': [1, 2, 3], '子产品ID': ['a', 'b', 'c'],
            '本年以来最大回撤（%）': [1.2, 0.5, 0.0],
            _START: ['2026-02-20', None, None],
            _END: ['2026-03-02', None, None],
            _DUR: [10, None, None],
        })
        res = r101(df, CheckContext())
        self.assertFalse(res.passed)
        self.assertEqual(res.anomaly_count, 1)  # 仅 b（回撤>0 且时间列缺失）

    def test_skips_when_no_drawdown_columns(self):
        from check_rules.base_rule import CheckContext
        from check_rules.completeness_rules import check_max_drawdown_time_completeness as r101
        res = r101(pd.DataFrame({'产品ID': [1]}), CheckContext())
        self.assertTrue(res.passed)

    def test_passes_when_complete(self):
        from check_rules.base_rule import CheckContext
        from check_rules.completeness_rules import check_max_drawdown_time_completeness as r101
        df = pd.DataFrame({
            '产品ID': [1], '子产品ID': ['a'],
            '本年以来最大回撤（%）': [1.2],
            _START: ['2026-02-20'], _END: ['2026-03-02'], _DUR: [10],
        })
        res = r101(df, CheckContext())
        self.assertTrue(res.passed)


class TestR082MultiFamilyOrder(unittest.TestCase):
    """R082 多指标族分块字段序（v1.6 判定口径修正）"""

    @staticmethod
    def _ctx():
        from check_rules.base_rule import CheckContext
        return CheckContext(product_scope={'task_category': '指标计算'})

    def test_multi_family_blocks_pass(self):
        from check_rules.export_governance_rules import check_date_before_indicator_order as r082
        cols = [
            '产品ID', '收益率统计日期', '本年以来年化收益率（%）',
            '最大回撤统计日期', '本年以来最大回撤（%）',
            _START, _END, _FIX, _DUR, _REC,
        ]
        df = pd.DataFrame([{c: None for c in cols}])
        res = r082(df, self._ctx())
        self.assertTrue(res.passed, [a.anomaly_reason for a in res.anomalies])

    def test_indicator_before_any_date_flagged(self):
        from check_rules.export_governance_rules import check_date_before_indicator_order as r082
        cols = ['产品ID', '本年以来年化收益率（%）', '收益率统计日期']
        df = pd.DataFrame([{c: None for c in cols}])
        res = r082(df, self._ctx())
        self.assertFalse(res.passed)


if __name__ == '__main__':
    unittest.main()
