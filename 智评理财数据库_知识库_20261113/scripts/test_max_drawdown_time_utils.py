#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""max_drawdown_time_utils 最大回撤持续时间/修复时间模块单元测试（双口径）"""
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


mdt = _load_local_module('max_drawdown_time_utils', 'scripts/max_drawdown_time_utils.py')
nvm = _load_local_module('net_value_metric_utils', 'scripts/net_value_metric_utils.py')


class TestDaysBetween(unittest.TestCase):
    """自然日天数计算"""

    def test_basic(self):
        self.assertEqual(mdt.days_between('2024-01-01', '2024-01-11'), 10)

    def test_date_objects(self):
        self.assertEqual(mdt.days_between(date(2024, 1, 1), date(2024, 2, 1)), 31)

    def test_none_returns_none(self):
        self.assertIsNone(mdt.days_between(None, '2024-01-11'))
        self.assertIsNone(mdt.days_between('2024-01-11', None))

    def test_nat_returns_none(self):
        self.assertIsNone(mdt.days_between(pd.NaT, '2024-01-11'))


class TestDurationRecovery(unittest.TestCase):
    """持续时间 = 结束 − 开始；修复时间 = 修复 − 结束"""

    def test_duration(self):
        self.assertEqual(mdt.max_drawdown_duration_days('2024-03-01', '2024-03-31'), 30)

    def test_recovery(self):
        self.assertEqual(mdt.max_drawdown_recovery_days('2024-03-31', '2024-05-01'), 31)

    def test_duration_missing_start(self):
        self.assertIsNone(mdt.max_drawdown_duration_days(None, '2024-03-31'))

    def test_duration_negative_is_none(self):
        self.assertIsNone(mdt.max_drawdown_duration_days('2024-03-31', '2024-03-01'))

    def test_recovery_not_recovered_is_none(self):
        self.assertIsNone(mdt.max_drawdown_recovery_days('2024-03-31', None))

    def test_recovery_negative_is_none(self):
        self.assertIsNone(mdt.max_drawdown_recovery_days('2024-03-31', '2024-03-01'))

    def test_compute_tuple(self):
        self.assertEqual(
            mdt.compute_drawdown_time_metrics('2024-03-01', '2024-03-31', '2024-05-01'),
            (30, 31))

    def test_compute_all_none(self):
        self.assertEqual(mdt.compute_drawdown_time_metrics(None, None, None), (None, None))


class TestNaming(unittest.TestCase):
    """列名与日期列定位"""

    def test_stats_date_columns(self):
        cols = mdt.resolve_date_columns('month')
        self.assertEqual(cols['start'], 'month_max_drawdown_start_date')
        self.assertEqual(cols['end'], 'month_max_drawdown_end_date')
        self.assertEqual(cols['fix'], 'month_max_drawdown_fix_date')

    def test_period_date_columns(self):
        cols = mdt.resolve_date_columns('period')
        self.assertEqual(cols['start'], 'period_max_drawdown_start_date')
        self.assertEqual(cols['end'], 'period_max_drawdown_end_date')
        self.assertEqual(cols['fix'], 'period_max_drawdown_fix_date')

    def test_duration_column_name(self):
        self.assertIn('最大回撤持续时间（天）', mdt.duration_column_name('month'))

    def test_recovery_column_name(self):
        self.assertIn('最大回撤修复时间（天）', mdt.recovery_column_name('period'))

    def test_table_name_stats(self):
        self.assertEqual(
            mdt.resolve_table_name('month', year=2026),
            'lh_dc_wealth_max_drawdown_time_2026')

    def test_table_name_period(self):
        self.assertEqual(
            mdt.resolve_table_name('period'),
            'lh_dc_wealth_open_period_max_drawdown')

    def test_caliber_resolution(self):
        self.assertEqual(mdt.resolve_caliber('month'), mdt.DRAWDOWN_CALIBER_STATS)
        self.assertEqual(mdt.resolve_caliber('period'), mdt.DRAWDOWN_CALIBER_PERIOD)


class TestAddColumns(unittest.TestCase):
    """DataFrame 附加列（统计周期 + 投资周期）"""

    def test_stats_add_columns(self):
        df = pd.DataFrame({
            'month_max_drawdown_start_date': ['2024-03-01'],
            'month_max_drawdown_end_date': ['2024-03-31'],
            'month_max_drawdown_fix_date': ['2024-05-01'],
        })
        out = mdt.add_drawdown_time_columns(df, windows=['month'])
        self.assertEqual(out[mdt.duration_column_name('month')].iloc[0], 30)
        self.assertEqual(out[mdt.recovery_column_name('month')].iloc[0], 31)

    def test_period_add_columns(self):
        df = pd.DataFrame({
            'period_max_drawdown_start_date': ['2024-01-10'],
            'period_max_drawdown_end_date': ['2024-01-20'],
            'period_max_drawdown_fix_date': [None],
        })
        out = mdt.add_drawdown_time_columns(df, windows=['period'])
        self.assertEqual(out[mdt.duration_column_name('period')].iloc[0], 10)
        self.assertIsNone(out[mdt.recovery_column_name('period')].iloc[0])

    def test_missing_columns_skipped(self):
        df = pd.DataFrame({'foo': [1]})
        out = mdt.add_drawdown_time_columns(df, windows=['month'])
        self.assertNotIn(mdt.duration_column_name('month'), out.columns)

    def test_auto_window_selection(self):
        df = pd.DataFrame({
            'this_year_max_drawdown_start_date': ['2024-01-01'],
            'this_year_max_drawdown_end_date': ['2024-01-15'],
            'this_year_max_drawdown_fix_date': ['2024-02-01'],
        })
        out = mdt.add_drawdown_time_columns(df)
        self.assertIn(mdt.duration_column_name('this_year'), out.columns)


class TestAssembleRecords(unittest.TestCase):
    """原始行装配（dict / tuple 两种行风格）"""

    def test_assemble_stats_dict_rows(self):
        rows = [
            {'sub_id': 'S1', 'calculate_date': '2026-01-31',
             'month_max_drawdown_start_date': '2024-03-01',
             'month_max_drawdown_end_date': '2024-03-31',
             'month_max_drawdown_fix_date': '2024-05-01'},
            {'sub_id': 'S1', 'calculate_date': '2025-12-31',
             'month_max_drawdown_start_date': '2023-01-01',
             'month_max_drawdown_end_date': '2023-01-10',
             'month_max_drawdown_fix_date': '2023-02-01'},
        ]
        rec = mdt._assemble_stats_records(rows, ['month'], latest_per_sub_id=True)
        self.assertIn('S1', rec)
        self.assertEqual(rec['S1']['month']['end'], '2024-03-31')

    def test_assemble_period_dict_rows(self):
        rows = [
            {'sub_id': 'S2', 'period_start_date': '2024-01-01', 'period_end_date': '2024-06-30',
             'period_max_drawdown_start_date': '2024-02-01',
             'period_max_drawdown_end_date': '2024-02-20',
             'period_max_drawdown_fix_date': '2024-03-20'},
        ]
        rec = mdt._assemble_period_records(rows, latest_per_sub_id=True)
        self.assertEqual(rec['S2']['period']['start'], '2024-02-01')

    def test_build_columns_from_map(self):
        rec_map = {'S1': {'month': {'start': '2024-03-01', 'end': '2024-03-31',
                                    'fix': '2024-05-01'}}}
        rows = []
        for sub_id, per_window in rec_map.items():
            rec = {'sub_id': sub_id}
            for window, dates in per_window.items():
                dur, rec_days = mdt.compute_drawdown_time_metrics(
                    dates['start'], dates['end'], dates['fix'])
                rec[mdt.duration_column_name(window)] = dur
                rec[mdt.recovery_column_name(window)] = rec_days
            rows.append(rec)
        df = pd.DataFrame(rows).set_index('sub_id')
        self.assertEqual(df.loc['S1', mdt.duration_column_name('month')], 30)


class TestMetricUtilsRegistration(unittest.TestCase):
    """net_value_metric_utils 注册一致性"""

    def test_table_template(self):
        self.assertEqual(nvm.MAX_DRAWDOWN_TIME_TABLE_TEMPLATE,
                         'lh_dc_wealth_max_drawdown_time_{year}')
        self.assertEqual(nvm.PERIOD_MAX_DRAWDOWN_TIME_TABLE,
                         'lh_dc_wealth_open_period_max_drawdown')

    def test_resolve_month_start_date(self):
        table, column = nvm.resolve_metric_table_name('month_max_drawdown_start_date', 2026)
        self.assertEqual(table, 'lh_dc_wealth_max_drawdown_time_2026')
        self.assertEqual(column, 'month_max_drawdown_start_date')

    def test_resolve_establishment_fix_date(self):
        table, column = nvm.resolve_metric_table_name('establishment_max_drawdown_fix_date', 2025)
        self.assertEqual(table, 'lh_dc_wealth_max_drawdown_time_2025')
        self.assertEqual(column, 'establishment_max_drawdown_fix_date')

    def test_max_drawdown_unchanged(self):
        table, column = nvm.resolve_metric_table_name('month_max_drawdown', 2026)
        self.assertEqual(table, 'lh_dc_wealth_max_drawdown_2026')
        self.assertEqual(column, 'month_max_drawdown')


if __name__ == '__main__':
    unittest.main(verbosity=2)
