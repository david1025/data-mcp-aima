#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_win_rate - 「胜率计算」主题共享工具与检查规则单元测试（v2.0.0）

覆盖：
  - 胜率纯函数（与 0 / 基准上下限 / 自定义阈值；严格大于 / 大于等于；基准缺失三策略）
  - 观测口径归一化（多选）、比较对象归一化（多选）、比较方式、持有天数、导出布局、缺失策略
  - 口径规格展开与字段解析（每日年化 / 七日年化 / 持有 N 天年化）
  - 统计区间边界（近7日 / 本季以来 / 今年以来 / 成立以来）
  - 产品 × 口径 × 周期 × 对象 汇总表（含应有观测数 / 有值观测数 / 填充率）
  - 检查规则 R110 / R111 / R112 / R113 / R114
"""

import os
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import win_rate_utils as wru


class TestComputeWinRate(unittest.TestCase):
    def test_benchmark_missing_drop(self):
        """基准缺失剔除出分母，但填充率按有值观测计算。"""
        stat = wru.compute_win_rate(
            values=[3.0, 1.0, -1.0, 5.0],
            thresholds=[2.0, np.nan, 0.0, 6.0],
            compare=wru.COMPARE_GT,
            missing_policy=wru.MISSING_DROP,
        )
        self.assertEqual(stat['expected'], 4)
        self.assertEqual(stat['value_filled'], 4)
        self.assertEqual(stat['target_missing'], 1)
        self.assertEqual(stat['denominator'], 3)      # 剔除 1 条无阈值
        self.assertEqual(stat['numerator'], 1)        # 3>2 达标
        self.assertAlmostEqual(stat['win_rate'], 33.3333, places=3)
        self.assertAlmostEqual(stat['fill_rate'], 100.0, places=3)

    def test_benchmark_missing_as_fail(self):
        stat = wru.compute_win_rate(
            values=[3.0, 1.0], thresholds=[2.0, np.nan],
            compare=wru.COMPARE_GT, missing_policy=wru.MISSING_AS_FAIL,
        )
        self.assertEqual(stat['denominator'], 2)
        self.assertEqual(stat['numerator'], 1)

    def test_benchmark_missing_as_pass(self):
        stat = wru.compute_win_rate(
            values=[3.0, 1.0], thresholds=[2.0, np.nan],
            compare=wru.COMPARE_GT, missing_policy=wru.MISSING_AS_PASS,
        )
        self.assertEqual(stat['denominator'], 2)
        self.assertEqual(stat['numerator'], 2)

    def test_strict_greater_boundary(self):
        strict = wru.compute_win_rate([2.0], [2.0], wru.COMPARE_GT)
        loose = wru.compute_win_rate([2.0], [2.0], wru.COMPARE_GE)
        self.assertEqual(strict['numerator'], 0)
        self.assertEqual(loose['numerator'], 1)

    def test_zero_target(self):
        stat = wru.compute_win_rate([0.1, 0.0, -0.1], None, wru.COMPARE_GT)
        self.assertEqual(stat['denominator'], 3)
        self.assertEqual(stat['numerator'], 1)

    def test_custom_threshold(self):
        stat = wru.compute_win_rate(
            [1.0, 2.5, 3.0], thresholds=[2.5, 2.5, 2.5], compare=wru.COMPARE_GT)
        self.assertEqual(stat['numerator'], 1)

    def test_empty_denominator_returns_none(self):
        stat = wru.compute_win_rate([np.nan], [1.0], wru.COMPARE_GT)
        self.assertEqual(stat['denominator'], 0)
        self.assertEqual(stat['value_filled'], 0)
        self.assertIsNone(stat['win_rate'])

    def test_fill_rate_uses_value_not_denominator(self):
        """基准全缺失时，填充率仍应为 100%（数据本身有值）。"""
        stat = wru.compute_win_rate(
            [1.0, 2.0], [np.nan, np.nan],
            compare=wru.COMPARE_GT, missing_policy=wru.MISSING_DROP)
        self.assertEqual(stat['denominator'], 0)
        self.assertEqual(stat['value_filled'], 2)
        self.assertAlmostEqual(stat['fill_rate'], 100.0, places=3)

    def test_positive_caliber_matches_positive_prob_source(self):
        """与 0 比较应与 stat_positive_prob.prob_positive 同源一致。"""
        from stat_positive_prob import prob_positive
        values = [3.0, 0.0, -1.0, None, 2.5]
        prob, pos, total = prob_positive(values)
        stat = wru.compute_win_rate(values, None, wru.COMPARE_GT)
        self.assertEqual(stat['numerator'], pos)
        self.assertEqual(stat['denominator'], total)
        self.assertAlmostEqual(stat['win_rate'], prob * 100, places=4)


class TestNormalize(unittest.TestCase):
    def test_periods_ten_items(self):
        self.assertEqual(len(wru.WIN_RATE_PERIODS), 10)
        self.assertEqual(
            wru.normalize_periods(['近6月', '本季以来', '成立以来']),
            ['half', 'this_quarter', 'establishment'])
        self.assertEqual(wru.normalize_periods(['今年以来']), ['this_year'])

    def test_periods_invalid(self):
        with self.assertRaises(ValueError):
            wru.normalize_periods(['近10年'])

    def test_calibers_multi(self):
        got = wru.normalize_observation_calibers(['①每日年化收益率', '③持有30天年化收益率'])
        self.assertEqual(got, [wru.OBS_DAILY, wru.OBS_HOLD])

    def test_calibers_empty_raises(self):
        with self.assertRaises(ValueError):
            wru.normalize_observation_calibers([])

    def test_targets_multi(self):
        got = wru.normalize_targets(['②与业绩比较基准下限比较', '③与业绩比较基准上限比较'])
        self.assertEqual(got, [wru.TARGET_BENCH_LOWER, wru.TARGET_BENCH_UPPER])

    def test_targets_empty_raises(self):
        with self.assertRaises(ValueError):
            wru.normalize_targets([])

    def test_compare(self):
        self.assertEqual(wru.normalize_compare('①严格大于'), wru.COMPARE_GT)
        self.assertEqual(wru.normalize_compare('大于等于'), wru.COMPARE_GE)
        with self.assertRaises(ValueError):
            wru.normalize_compare('')

    def test_hold_days(self):
        self.assertEqual(wru.normalize_hold_days('90天'), 90)
        self.assertEqual(wru.normalize_hold_days('其他（60）'), 60)
        with self.assertRaises(ValueError):
            wru.normalize_hold_days('')

    def test_layout(self):
        self.assertEqual(wru.normalize_layout('①一个表多列'), wru.LAYOUT_SINGLE_SHEET)
        self.assertEqual(wru.normalize_layout('多个Excel'), wru.LAYOUT_MULTI_FILE)
        self.assertEqual(wru.normalize_layout(''), wru.LAYOUT_MULTI_SHEET)

    def test_missing_policy(self):
        self.assertEqual(wru.normalize_missing_policy('①剔除出分母'), wru.MISSING_DROP)
        self.assertEqual(wru.normalize_missing_policy('纳入分母，判为不达标'), wru.MISSING_AS_FAIL)
        self.assertEqual(wru.normalize_missing_policy(''), wru.MISSING_DROP)


class TestCaliberSpecs(unittest.TestCase):
    def test_build_specs(self):
        specs = wru.build_caliber_specs([wru.OBS_DAILY, wru.OBS_SEVEN_DAY, wru.OBS_HOLD], hold_days=30)
        self.assertEqual([s['caliber'] for s in specs], [wru.OBS_DAILY, wru.OBS_SEVEN_DAY, wru.OBS_HOLD])
        self.assertIsNone(specs[0]['window'])
        self.assertEqual(specs[1]['window'], 'seven_day')
        self.assertEqual(specs[2]['window'], 'month')

    def test_custom_hold_has_no_window(self):
        specs = wru.build_caliber_specs([wru.OBS_HOLD], hold_days=60)
        self.assertIsNone(specs[0]['window'])
        self.assertEqual(wru.caliber_output_tag(specs[0]), '持有60天年化')

    def test_hold_days_required(self):
        with self.assertRaises(ValueError):
            wru.build_caliber_specs([wru.OBS_HOLD])

    def test_resolve_fields(self):
        daily = wru.build_caliber_specs([wru.OBS_DAILY])[0]
        fields = wru.resolve_fields(daily, wru.YIELD_TABLE_SIMPLE)
        self.assertEqual(fields['value'], 'ann_simple_daily_return')
        self.assertEqual(fields['bench_lower'], 'ann_simple_daily_return_benchmark_lower')
        self.assertEqual(fields['bench_upper'], 'ann_simple_daily_return_benchmark_upper')

        hold = wru.build_caliber_specs([wru.OBS_HOLD], hold_days=180)[0]
        fields = wru.resolve_fields(hold, wru.YIELD_TABLE_COMPOUND)
        self.assertEqual(fields['value'], 'half_annualized_compound_return')
        self.assertEqual(fields['bench_lower'], 'half_annualized_compound_return_benchmark_lower')


class TestPeriodBounds(unittest.TestCase):
    def test_seven_day(self):
        bounds = wru.period_bounds('seven_day', '2026-11-09', {'S1': '2025-06-20'})
        begin, end = bounds['S1']
        self.assertEqual(begin.strftime('%Y-%m-%d'), '2026-11-03')
        self.assertEqual(end.strftime('%Y-%m-%d'), '2026-11-09')

    def test_this_quarter_and_year(self):
        q = wru.period_bounds('this_quarter', '2026-11-09', {'S1': '2025-06-20'})['S1']
        self.assertEqual(q[0].strftime('%Y-%m-%d'), '2026-10-01')
        y = wru.period_bounds('this_year', '2026-11-09', {'S1': '2025-06-20'})['S1']
        self.assertEqual(y[0].strftime('%Y-%m-%d'), '2026-01-01')

    def test_establishment_per_sub_product(self):
        bounds = wru.period_bounds(
            'establishment', '2026-11-09',
            {'S1': '2025-06-20', 'S2': '2026-05-01', 'S3': None})
        self.assertEqual(bounds['S1'][0].strftime('%Y-%m-%d'), '2025-06-20')
        self.assertEqual(bounds['S2'][0].strftime('%Y-%m-%d'), '2026-05-01')
        self.assertEqual(bounds['S3'][0].strftime('%Y-%m-%d'), wru.OBSERVATION_START_DATE)


class TestExpectedObservationCount(unittest.TestCase):
    def test_establishment_warmup_7day(self):
        """成立以来 180 天、7 日年化 → 应有 173（用户口径 180−7）。"""
        expected = wru.expected_observation_count(
            180, 7, pd.Timestamp('2026-01-01'), '2026-01-01')
        self.assertEqual(expected, 173)

    def test_mature_product_in_window_no_warmup(self):
        """产品已成立 2 年、近1年区间 → 无预热，应有 = 区间行数。"""
        expected = wru.expected_observation_count(
            365, 7, pd.Timestamp('2025-11-09'), '2023-01-01')
        self.assertEqual(expected, 365)

    def test_young_product_365d_window_returns_zero(self):
        """成立 90 天的产品做 365 天窗口 → 应有 0（不足一个窗口，跳过检查）。"""
        expected = wru.expected_observation_count(
            90, 365, pd.Timestamp('2025-11-09'), '2026-08-11')
        self.assertEqual(expected, 0)

    def test_daily_caliber_no_warmup(self):
        expected = wru.expected_observation_count(
            180, 0, pd.Timestamp('2026-01-01'), '2026-01-01')
        self.assertEqual(expected, 180)


class TestComputeWinRateTable(unittest.TestCase):
    def _obs(self):
        return {
            ('每日年化', 'month', 'S1'): pd.DataFrame({
                'calculate_date': pd.to_datetime(['2026-10-11', '2026-10-12', '2026-10-13']),
                'value': [3.0, 1.0, np.nan],
                'bench_lower': [2.0, 2.0, 2.0],
                'bench_upper': [3.0, 3.0, 3.0],
            }),
        }

    def test_table_columns_and_values(self):
        df = wru.compute_win_rate_table(
            obs_by_spec=self._obs(),
            universe=['S1'],
            periods=['month'],
            targets=[wru.TARGET_BENCH_LOWER],
            compare=wru.COMPARE_GT,
            caliber_tags=['每日年化'],
        )
        row = df.iloc[0]
        prefix = '近1月每日年化基准下限'
        self.assertEqual(row[f'{prefix}胜率（%）'], 50.0)
        self.assertEqual(row[f'{prefix}达标观测数'], 1)
        self.assertEqual(row[f'{prefix}有效观测数'], 2)
        self.assertEqual(row[f'{prefix}有值观测数'], 2)
        self.assertEqual(row[f'{prefix}应有观测数'], 3)
        self.assertAlmostEqual(row[f'{prefix}填充率（%）'], 66.6667, places=3)

    def test_empty_product_leaves_none(self):
        df = wru.compute_win_rate_table(
            obs_by_spec={}, universe=['S9'], periods=['month'],
            targets=[wru.TARGET_ZERO], compare=wru.COMPARE_GT,
            caliber_tags=['每日年化'],
        )
        row = df.iloc[0]
        self.assertTrue(pd.isna(row['近1月每日年化大于零胜率（%）']))
        self.assertEqual(row['近1月每日年化大于零有效观测数'], 0)


class TestWinRateRules(unittest.TestCase):
    def _df(self):
        return pd.DataFrame({
            '子产品ID': ['S1', 'S2'],
            '近1月每日年化基准下限胜率（%）': [50.0, 120.0],
            '近1月每日年化基准下限达标观测数': [1, 1],
            '近1月每日年化基准下限有效观测数': [2, 2],
            '近1月每日年化基准下限有值观测数': [2, 2],
            '近1月每日年化基准下限应有观测数': [2, 2],
            '近1月每日年化基准下限填充率（%）': [100.0, 100.0],
            '近1月每日年化基准下限基准缺失观测数': [0, 0],
        })

    def test_r110_range(self):
        from check_rules.win_rate_rules import check_win_rate_range
        result = check_win_rate_range(self._df(), None)
        self.assertFalse(result.passed)
        self.assertEqual(len(result.anomalies), 1)  # S2=120 越界

    def test_r111_consistency(self):
        from check_rules.win_rate_rules import check_win_rate_consistency
        result = check_win_rate_consistency(self._df(), None)
        self.assertFalse(result.passed)
        self.assertTrue(any('不一致' in str(a.anomaly_reason) for a in result.anomalies))

    def test_r112_fill_rate(self):
        from check_rules.win_rate_rules import check_win_rate_fill_rate
        df = self._df()
        df['近1月每日年化基准下限有值观测数'] = [2, 1]
        df['近1月每日年化基准下限应有观测数'] = [2, 10]
        result = check_win_rate_fill_rate(df, None)
        self.assertFalse(result.passed)
        self.assertEqual(len(result.anomalies), 1)

    def test_r113_lower_ge_upper(self):
        from check_rules.win_rate_rules import check_win_rate_target_consistency
        df = pd.DataFrame({
            '子产品ID': ['S1', 'S2'],
            '近1月每日年化基准下限胜率（%）': [60.0, 40.0],
            '近1月每日年化基准上限胜率（%）': [50.0, 45.0],
        })
        result = check_win_rate_target_consistency(df, None)
        self.assertFalse(result.passed)
        self.assertEqual(len(result.anomalies), 1)  # S2 下限 40 < 上限 45

    def test_r114_structure(self):
        from check_rules.win_rate_rules import check_win_rate_column_structure
        df = pd.DataFrame({
            '子产品ID': ['S1'],
            '近1月每日年化基准下限胜率（%）': [50.0],
            '近1月每日年化基准下限达标观测数': [1],
        })
        result = check_win_rate_column_structure(df, None)
        self.assertFalse(result.passed)
        self.assertTrue(any('缺少配套列' in str(a.anomaly_reason) for a in result.anomalies))

    def test_all_rules_pass_on_clean(self):
        from check_rules.win_rate_rules import (
            check_win_rate_range, check_win_rate_consistency,
            check_win_rate_fill_rate, check_win_rate_column_structure,
        )
        clean = self._df().iloc[[0]].copy()
        self.assertTrue(check_win_rate_range(clean, None).passed)
        self.assertTrue(check_win_rate_consistency(clean, None).passed)
        self.assertTrue(check_win_rate_fill_rate(clean, None).passed)
        self.assertTrue(check_win_rate_column_structure(clean, None).passed)

    # ------------------------------------------------------------------
    # v2.0.1（2026-11-11）：无胜率列的兜底——不得静默通过
    # ------------------------------------------------------------------
    def _win_rate_context(self):
        from check_rules.base_rule import CheckContext
        return CheckContext(product_scope={'export_source': 'win_rate',
                                           'dimension': 'sub'})

    def test_win_rate_topic_without_columns_fails(self):
        """胜率主题导出读不到胜率列（如多 Sheet 表头错位）时必须判未通过。"""
        from check_rules.win_rate_rules import (
            check_win_rate_range, check_win_rate_consistency,
            check_win_rate_fill_rate, check_win_rate_target_consistency,
            check_win_rate_column_structure,
        )
        broken = pd.DataFrame({'子产品ID': ['S1'], '登记编码': ['Z1'], '产品ID': ['P1']})
        ctx = self._win_rate_context()
        for func in (check_win_rate_range, check_win_rate_consistency,
                     check_win_rate_fill_rate, check_win_rate_target_consistency,
                     check_win_rate_column_structure):
            result = func(broken, ctx)
            self.assertFalse(result.passed, msg=f'{func.__name__} 不应通过')
            self.assertEqual(len(result.anomalies), 1, msg=func.__name__)
            self.assertFalse(getattr(result, 'is_skipped', False), msg=func.__name__)

    def test_non_win_rate_topic_without_columns_is_skipped(self):
        """非胜率主题导出无胜率列时标记「不适用」，不影响其他主题。"""
        from check_rules.base_rule import CheckContext
        from check_rules.win_rate_rules import check_win_rate_range
        other = pd.DataFrame({'子产品ID': ['S1'], '披露7日年化收益率（%）': [1.5]})
        result = check_win_rate_range(other, CheckContext(product_scope={}))
        self.assertTrue(result.passed)
        self.assertTrue(getattr(result, 'is_skipped', False))
        self.assertEqual(len(result.anomalies), 0)


class TestYieldRangeExcludesWinRateColumns(unittest.TestCase):
    """R011 不得把胜率主题统计列（胜率/填充率/观测数）当作收益率。"""

    def test_win_rate_columns_not_treated_as_yield(self):
        from check_rules.value_range_rules import _is_yield_field
        self.assertFalse(_is_yield_field('近1月每日年化大于零胜率（%）'))
        self.assertFalse(_is_yield_field('近1月每日年化大于零填充率（%）'))
        self.assertFalse(_is_yield_field('近1月每日年化大于零达标观测数'))
        self.assertFalse(_is_yield_field('近1月每日年化大于零有效观测数'))
        self.assertFalse(_is_yield_field('近1月每日年化大于零有值观测数'))
        self.assertFalse(_is_yield_field('近1月每日年化大于零应有观测数'))
        self.assertFalse(_is_yield_field('近1月每日年化大于零基准缺失观测数'))

    def test_real_yield_columns_still_checked(self):
        from check_rules.value_range_rules import _is_yield_field
        self.assertTrue(_is_yield_field('成立以来年化收益率（%）'))
        self.assertTrue(_is_yield_field('披露7日年化收益率（%）'))
        self.assertTrue(_is_yield_field('最大回撤（%）'))
        self.assertFalse(_is_yield_field('收益率统计日期'))

    def test_r011_ignores_win_rate_export(self):
        """胜率导出（胜率 0-100、填充率 0-100、计数非负）不应触发 R011 异常。"""
        from check_rules.value_range_rules import check_yield_field_range
        df = pd.DataFrame({
            '子产品ID': ['S1', 'S2'],
            '近1月每日年化大于零胜率（%）': [80.0, 0.0],
            '近1月每日年化大于零填充率（%）': [100.0, 96.0],
            '近1月每日年化大于零达标观测数': [24, 0],
            '近1月每日年化大于零有效观测数': [30, 0],
        })
        result = check_yield_field_range(df, None)
        self.assertTrue(result.passed, msg=str(result.anomalies))
        self.assertEqual(result.summary['yield_fields'], [])


if __name__ == '__main__':
    unittest.main(verbosity=2)