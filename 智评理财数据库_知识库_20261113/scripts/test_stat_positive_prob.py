#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""stat_positive_prob 正收益概率统计模块单元测试（含日期双口径）"""
import importlib.util
import os
import sys
import unittest
from datetime import date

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


spp = _load_local_module('stat_positive_prob', 'scripts/stat_positive_prob.py')


class TestProbPositive(unittest.TestCase):
    """收益率>0 概率计算"""

    def test_basic(self):
        p, pos, n = spp.prob_positive([1, 2, -1, 3])
        self.assertAlmostEqual(p, 0.75)
        self.assertEqual(pos, 3)
        self.assertEqual(n, 4)

    def test_ignore_null(self):
        p, pos, n = spp.prob_positive([1, None, -1, None, 2])
        self.assertAlmostEqual(p, 2 / 3)
        self.assertEqual(n, 3)

    def test_all_non_positive(self):
        p, pos, n = spp.prob_positive([-1, -2, 0])
        self.assertAlmostEqual(p, 0.0)
        self.assertEqual(pos, 0)
        self.assertEqual(n, 3)

    def test_empty(self):
        p, pos, n = spp.prob_positive([])
        self.assertIsNone(p)
        self.assertEqual(pos, 0)
        self.assertEqual(n, 0)

    def test_none(self):
        p, pos, n = spp.prob_positive(None)
        self.assertIsNone(p)
        self.assertEqual(n, 0)


class TestDateCaliber(unittest.TestCase):
    """日期口径（自然月 / 自然天）"""

    def test_add_months_basic(self):
        self.assertEqual(spp.add_months(date(2026, 1, 15), 1), date(2026, 2, 15))
        self.assertEqual(spp.add_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(spp.add_months(date(2025, 9, 9), 12), date(2026, 9, 9))

    def test_add_days_basic(self):
        self.assertEqual(spp.add_days(date(2026, 1, 15), 30), date(2026, 2, 14))  # 1月15+30天
        self.assertEqual(spp.add_days(date(2025, 9, 9), 180), date(2026, 3, 8))
        self.assertEqual(spp.add_days(date(2025, 9, 9), 365), date(2026, 9, 9))

    def test_month_vs_day_differs(self):
        # 近6月：按自然月=+6月；按自然天=+180天；两者不等价
        est = date(2025, 9, 9)
        month_result = spp.add_months(est, 6)
        day_result = spp.add_days(est, 180)
        self.assertNotEqual(month_result, day_result)

    def test_insufficient_month(self):
        # 成立日 2025-09-09，统计日 2026-09-09：恰好满1年，自然月口径 → 不足
        self.assertTrue(spp.is_establishment_insufficient(date(2025, 9, 9), date(2026, 9, 9), 'one_year', caliber='month'))

    def test_insufficient_day(self):
        # 成立日 2025-09-09，统计日 2026-09-09：365天 → 恰好满1年，自然天口径 → 不足
        self.assertTrue(spp.is_establishment_insufficient(date(2025, 9, 9), date(2026, 9, 9), 'one_year', caliber='day'))

    def test_insufficient_mature_month(self):
        # 成立2020-01-01，近6月：+6月=2020-07-01 < 2026-09-09 → 已足够
        self.assertFalse(spp.is_establishment_insufficient(date(2020, 1, 1), date(2026, 9, 9), 'half', caliber='month'))

    def test_na_est(self):
        self.assertTrue(spp.is_establishment_insufficient(pd.NaT, date(2026, 9, 9), 'half', caliber='month'))
        self.assertTrue(spp.is_establishment_insufficient(None, date(2026, 9, 9), 'half', caliber='day'))

    def test_period_window_no_threshold(self):
        # 投资周期窗口不按成立时间判定
        self.assertFalse(spp.is_establishment_insufficient(date(2020, 1, 1), date(2026, 9, 9), 'period', caliber='month'))
        self.assertFalse(spp.is_establishment_insufficient(date(2020, 1, 1), date(2026, 9, 9), 'period', caliber='day'))


class TestClassify(unittest.TestCase):
    """单子产品单窗口 >0 概率 + 成立不足判定"""

    def test_normal(self):
        val, sample = spp.classify_positive_prob([1, 2, -1, 3], date(2020, 1, 1), date(2026, 9, 9), 'half', caliber='month')
        self.assertEqual(val, 75.0)
        self.assertEqual(sample, '3/4')

    def test_insufficient(self):
        val, sample = spp.classify_positive_prob([1, 2], date(2025, 9, 9), date(2026, 9, 9), 'one_year', caliber='month')
        self.assertEqual(val, '成立时间不足1年')
        self.assertEqual(sample, '')

    def test_no_data(self):
        val, sample = spp.classify_positive_prob([], date(2020, 1, 1), date(2026, 9, 9), 'half', caliber='month')
        self.assertEqual(val, '无数据')
        self.assertEqual(sample, '')

    def test_column_names(self):
        self.assertEqual(spp.prob_column_name('half'), '近6月年化收益率>0概率（%）')
        self.assertEqual(spp.sample_column_name('half'), '近6月年化正收益样本/有效样本')
        self.assertEqual(spp.prob_column_name('one_year'), '近1年年化收益率>0概率（%）')
        self.assertEqual(spp.prob_column_name('period'), '投资周期年化收益率>0概率（%）')


class TestConfirmCaliber(unittest.TestCase):
    """日期口径强制确认"""

    def test_non_interactive_default_month(self):
        result = spp.confirm_date_caliber(default=spp.DATE_CALIBER_MONTH, non_interactive=True)
        self.assertEqual(result.caliber, spp.DATE_CALIBER_MONTH)

    def test_non_interactive_default_day(self):
        result = spp.confirm_date_caliber(default=spp.DATE_CALIBER_DAY, non_interactive=True)
        self.assertEqual(result.caliber, spp.DATE_CALIBER_DAY)

    def test_options_present(self):
        self.assertEqual(len(spp.DATE_CALIBER_OPTIONS), 2)
        cals = {o['caliber'] for o in spp.DATE_CALIBER_OPTIONS}
        self.assertEqual(cals, {spp.DATE_CALIBER_MONTH, spp.DATE_CALIBER_DAY})


class TestStatDateAndValid(unittest.TestCase):
    """统计日期伴生列 + valid=1 强制过滤"""

    def test_stat_date_column_name(self):
        self.assertEqual(spp.stat_date_column_name('half'), '近6月年化收益率统计日期')
        self.assertEqual(spp.stat_date_column_name('one_year'), '近1年年化收益率统计日期')
        self.assertEqual(spp.stat_date_column_name('period'), '投资周期年化收益率统计日期')

    def test_latest_stat_date(self):
        records = [
            {'date': '2026-01-05', 'value': 1.2},
            {'date': '2026-03-08', 'value': -0.5},
            {'date': '2026-02-01', 'value': None},
        ]
        self.assertEqual(spp.latest_stat_date(records), '2026-03-08')

    def test_latest_stat_date_ignores_null(self):
        records = [
            {'date': '2026-01-05', 'value': 1.2},
            {'date': '2026-06-30', 'value': None},  # 非空过滤后不参与
        ]
        self.assertEqual(spp.latest_stat_date(records), '2026-01-05')

    def test_latest_stat_date_empty(self):
        self.assertEqual(spp.latest_stat_date([]), '')
        self.assertEqual(spp.latest_stat_date(None), '')

    def test_fetch_records_sql_has_valid_filter(self):
        """fetch_positive_prob_window_records 的 SQL 必须含 valid=1（投资周期表尤甚）。"""
        captured = {}

        class _Cur:
            def execute(self, sql):
                captured['sql'] = sql

            def fetchall(self):
                return [{'sub_id': 'S1', 'period_end_date': '2026-08-17',
                         'period_annualized_simple_return': 3.0}]

        class _Db:
            cursor = _Cur()

            def connect_db(self):
                pass

        recs = spp.fetch_positive_prob_window_records(['S1'], 'period', '2026-09-09', db=_Db(), years=[2026])
        self.assertIn('valid=1', captured['sql'])
        self.assertEqual(recs['S1'][0]['value'], 3.0)
        self.assertEqual(recs['S1'][0]['date'], '2026-08-17')

    def test_fetch_records_valid_only_false(self):
        captured = {}

        class _Cur:
            def execute(self, sql):
                captured['sql'] = sql

            def fetchall(self):
                return []

        class _Db:
            cursor = _Cur()

            def connect_db(self):
                pass

        spp.fetch_positive_prob_window_records(['S1'], 'half', '2026-09-09', db=_Db(),
                                               years=[2026], valid_only=False)
        self.assertNotIn('valid=1', captured['sql'])

    def test_fetch_series_returns_values(self):
        class _Cur:
            def execute(self, sql):
                pass

            def fetchall(self):
                return [{'sub_id': 'S1', 'period_end_date': '2026-08-17',
                         'period_annualized_simple_return': 3.0},
                        {'sub_id': 'S1', 'period_end_date': '2026-07-10',
                         'period_annualized_simple_return': -1.0}]

        class _Db:
            cursor = _Cur()

            def connect_db(self):
                pass

        series = spp.fetch_positive_prob_window_series(['S1'], 'period', '2026-09-09', db=_Db(), years=[2026])
        self.assertEqual(series['S1'], [3.0, -1.0])


if __name__ == '__main__':
    unittest.main()
