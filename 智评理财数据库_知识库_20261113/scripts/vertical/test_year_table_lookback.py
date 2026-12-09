#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""分年份表追溯方式测试（v1.0）"""
import importlib.util
import sys
import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock

_SCRIPT_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..',
)
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_THIS_DIR)
_KB_PATH_FILE = os.path.join(_SCRIPT_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

from year_table_lookback import (
    YEAR_LOOKBACK_EARLIEST,
    YEAR_LOOKBACK_YEAR,
    YEAR_LOOKBACK_PERIOD,
    YEAR_LOOKBACK_CUSTOM,
    YEAR_LOOKBACK_MODES,
    DEFAULT_START_YEAR,
    DEFAULT_END_YEAR,
    build_years_desc,
    query_year_table_reverse,
    build_latest_per_key_sql,
    get_table_name_for_year,
    is_year_table_theme,
)


class TestConstants(unittest.TestCase):
    """常量测试"""

    def test_year_lookback_modes(self):
        """追溯方式 4 种"""
        self.assertEqual(len(YEAR_LOOKBACK_MODES), 4)
        self.assertIn(YEAR_LOOKBACK_EARLIEST, YEAR_LOOKBACK_MODES)
        self.assertIn(YEAR_LOOKBACK_YEAR, YEAR_LOOKBACK_MODES)
        self.assertIn(YEAR_LOOKBACK_PERIOD, YEAR_LOOKBACK_MODES)
        self.assertIn(YEAR_LOOKBACK_CUSTOM, YEAR_LOOKBACK_MODES)

    def test_default_years(self):
        """默认年份范围"""
        self.assertEqual(DEFAULT_START_YEAR, 2019)
        self.assertEqual(DEFAULT_END_YEAR, 2027)


class TestBuildYearsDesc(unittest.TestCase):
    """build_years_desc 测试"""

    def test_earliest_2019(self):
        """追溯到 2019"""
        years = build_years_desc('2026-07-11', YEAR_LOOKBACK_EARLIEST)
        self.assertEqual(years, [2026, 2025, 2024, 2023, 2022, 2021, 2020, 2019])
        # 验证：倒序
        self.assertEqual(years[0], 2026)
        self.assertEqual(years[-1], 2019)

    def test_year_2023(self):
        """追溯到 2023"""
        years = build_years_desc('2026-07-11', YEAR_LOOKBACK_YEAR, 2023)
        self.assertEqual(years, [2026, 2025, 2024, 2023])

    def test_year_2026(self):
        """追溯到 2026（与当前年相同）"""
        years = build_years_desc('2026-07-11', YEAR_LOOKBACK_YEAR, 2026)
        self.assertEqual(years, [2026])

    def test_period_2_years(self):
        """追溯 2 年"""
        years = build_years_desc('2026-07-11', YEAR_LOOKBACK_PERIOD, 2)
        self.assertEqual(years, [2026, 2025])

    def test_period_5_years(self):
        """追溯 5 年"""
        years = build_years_desc('2026-07-11', YEAR_LOOKBACK_PERIOD, 5)
        self.assertEqual(years, [2026, 2025, 2024, 2023, 2022])

    def test_custom_years(self):
        """用户自定义"""
        years = build_years_desc('2026-07-11', YEAR_LOOKBACK_CUSTOM, [2024, 2022, 2025])
        self.assertEqual(years, [2025, 2024, 2022])

    def test_invalid_year_below_start(self):
        """指定年份早于 2019 自动截断到 2019（v2.1.7 修复：不抛异常，截断到最早年份）"""
        years = build_years_desc('2026-07-11', YEAR_LOOKBACK_YEAR, 2018)
        self.assertEqual(years[-1], 2019)

    def test_invalid_year_above_target(self):
        """指定年份晚于当前年自动截断到当前年（v2.1.7 修复：不抛异常，截断到统计日期所在年）"""
        years = build_years_desc('2026-07-11', YEAR_LOOKBACK_YEAR, 2027)
        self.assertEqual(years[0], 2026)

    def test_missing_param(self):
        """year 模式缺少 trace_param"""
        with self.assertRaises(ValueError):
            build_years_desc('2026-07-11', YEAR_LOOKBACK_YEAR)

    def test_invalid_mode(self):
        """无效模式"""
        with self.assertRaises(ValueError):
            build_years_desc('2026-07-11', 'invalid_mode')

    def test_negative_period(self):
        """负数期间"""
        with self.assertRaises(ValueError):
            build_years_desc('2026-07-11', YEAR_LOOKBACK_PERIOD, -1)


class TestQueryYearTableReverse(unittest.TestCase):
    """query_year_table_reverse 测试（倒序查询 + 找到就停）"""

    def test_found_in_current_year(self):
        """产品在当前年份表，立即停止"""
        mock_db = MagicMock()
        # 2026 年表有记录
        mock_db.execute.side_effect = [
            [{'id': 1, 'product_code': 'A001', 'asset_date': '2026-07-01'}],
            [{'id': 2, 'product_code': 'A001', 'asset_date': '2025-07-01'}],  # 不会被查
        ]

        record, year = query_year_table_reverse(
            years_desc=[2026, 2025, 2024],
            table_template='lh_dc_wealth_product_balance_{year}',
            db_connector=mock_db,
            target_date='2026-07-11',
        )
        self.assertIsNotNone(record)
        self.assertEqual(year, 2026)
        # 验证只调用了 1 次（找到就停）
        self.assertEqual(mock_db.execute.call_count, 1)

    def test_not_in_current_year(self):
        """产品不在当前年份表，倒序查找 2025"""
        mock_db = MagicMock()
        mock_db.execute.side_effect = [
            [],  # 2026 年表空
            [{'id': 2, 'product_code': 'A001', 'asset_date': '2025-07-01'}],  # 2025 年表有
        ]

        record, year = query_year_table_reverse(
            years_desc=[2026, 2025, 2024],
            table_template='lh_dc_wealth_product_balance_{year}',
            db_connector=mock_db,
            target_date='2026-07-11',
        )
        self.assertIsNotNone(record)
        self.assertEqual(year, 2025)
        self.assertEqual(mock_db.execute.call_count, 2)

    def test_not_found_anywhere(self):
        """所有年份表都没有"""
        mock_db = MagicMock()
        mock_db.execute.side_effect = [[], [], []]

        record, year = query_year_table_reverse(
            years_desc=[2026, 2025, 2024],
            table_template='lh_dc_wealth_product_balance_{year}',
            db_connector=mock_db,
            target_date='2026-07-11',
        )
        self.assertIsNone(record)
        self.assertIsNone(year)
        # 验证全部查询
        self.assertEqual(mock_db.execute.call_count, 3)

    def test_with_where_extra(self):
        """带额外 WHERE 条件"""
        mock_db = MagicMock()
        mock_db.execute.return_value = [{'id': 1}]

        query_year_table_reverse(
            years_desc=[2026],
            table_template='lh_dc_wealth_product_balance_{year}',
            db_connector=mock_db,
            target_date='2026-07-11',
            where_extra='product_code = "A001"',
        )
        # 验证 SQL 包含 WHERE 条件
        call_args = mock_db.execute.call_args[0][0]
        self.assertIn('product_code = "A001"', call_args)
        self.assertIn('valid = 1', call_args)
        self.assertIn('calculate_date <=', call_args)
        self.assertIn('lh_dc_wealth_product_balance_2026', call_args)

    def test_empty_years_desc(self):
        """空年份列表"""
        mock_db = MagicMock()
        record, year = query_year_table_reverse(
            years_desc=[],
            table_template='lh_dc_wealth_product_balance_{year}',
            db_connector=mock_db,
            target_date='2026-07-11',
        )
        self.assertIsNone(record)
        self.assertIsNone(year)
        self.assertEqual(mock_db.execute.call_count, 0)


class TestGetTableName(unittest.TestCase):
    """get_table_name_for_year 测试"""

    def test_default_year_param(self):
        """默认 {year} 占位符"""
        name = get_table_name_for_year('lh_dc_wealth_balance_{year}', 2026)
        self.assertEqual(name, 'lh_dc_wealth_balance_2026')

    def test_custom_year_param(self):
        """自定义年份占位符"""
        name = get_table_name_for_year('lh_dc_wealth_balance_{年份}', 2026, year_param='年份')
        self.assertEqual(name, 'lh_dc_wealth_balance_2026')


class TestIsYearTableTheme(unittest.TestCase):
    """is_year_table_theme 测试（基于数据库字典核对结果）"""

    def test_applicable_themes(self):
        """适用主题"""
        self.assertTrue(is_year_table_theme('balance'))           # 存续规模
        self.assertTrue(is_year_table_theme('net_value'))         # 净值数据
        self.assertTrue(is_year_table_theme('cash_mgmt'))         # 现金管理类
        self.assertTrue(is_year_table_theme('net_value_metric'))  # 净值指标计算

    def test_not_applicable_themes(self):
        """不适用主题"""
        self.assertFalse(is_year_table_theme('fixed_fee'))           # 固定费率信息
        self.assertFalse(is_year_table_theme('establishment'))       # 成立情况
        self.assertFalse(is_year_table_theme('maturity_perf'))        # 到期表现
        self.assertFalse(is_year_table_theme('underlying_asset'))    # 底层资产
        self.assertFalse(is_year_table_theme('shelf_data'))          # 货架数据
        self.assertFalse(is_year_table_theme('issue_info'))          # 发行信息
        self.assertFalse(is_year_table_theme('purchase'))            # 申赎情况

    def test_unknown_theme(self):
        """未知主题"""
        self.assertFalse(is_year_table_theme('unknown_theme'))


class TestIntegration(unittest.TestCase):
    """集成测试"""

    def test_full_workflow(self):
        """完整工作流：追溯方式确认 + 倒序查询"""
        # 1. 确认追溯方式
        years_desc = build_years_desc(
            '2026-07-11',
            YEAR_LOOKBACK_PERIOD,
            2,
        )
        self.assertEqual(years_desc, [2026, 2025])

        # 2. 模拟查询
        mock_db = MagicMock()
        mock_db.execute.side_effect = [
            [{'id': 1, 'product_code': 'A001'}],  # 2026 找到
        ]

        record, year = query_year_table_reverse(
            years_desc=years_desc,
            table_template='lh_dc_wealth_product_balance_{year}',
            db_connector=mock_db,
            target_date='2026-07-11',
            where_extra='product_code = "A001"',
        )
        self.assertIsNotNone(record)
        self.assertEqual(year, 2026)

    def test_performance_advantage(self):
        """性能优势验证：倒序查询比正向查询快"""
        # 场景：产品在 2025 年表（不在 2026）
        # 倒序查询：查询 2 张表（2026, 2025）
        # 正向查询：查询 8 张表（2019-2026）

        mock_db = MagicMock()
        mock_db.execute.side_effect = [
            [],  # 2026 空
            [{'id': 1}],  # 2025 找到
        ]

        record, year = query_year_table_reverse(
            years_desc=[2026, 2025, 2024, 2023, 2022, 2021, 2020, 2019],
            table_template='lh_dc_wealth_product_balance_{year}',
            db_connector=mock_db,
            target_date='2026-07-11',
        )
        # 倒序查询只查了 2 张表
        self.assertEqual(mock_db.execute.call_count, 2)
        # 比正向查询少查 6 张
        self.assertLess(mock_db.execute.call_count, 8)


class TestBuildLatestPerKeySql(unittest.TestCase):
    """build_latest_per_key_sql 测试（v1.2：批量取最新窗口函数构造器）"""

    def test_basic_sql_shape(self):
        """核心：生成窗口函数 SQL，且不含相关子查询"""
        sql = build_latest_per_key_sql(
            'lh_dc_wealth_product_net_worth_history_2026',
            ['sub_id'],
            ['net_worth_date DESC', 'id DESC'],
            select_cols='sub_id, net_worth_date, yield_7d',
        )
        self.assertIn('ROW_NUMBER() OVER', sql)
        self.assertIn('PARTITION BY sub_id', sql)
        self.assertIn('ORDER BY net_worth_date DESC, id DESC', sql)
        self.assertIn('WHERE ranked.rn = 1', sql)
        self.assertIn('lh_dc_wealth_product_net_worth_history_2026', sql)
        # 性能红线：不得出现相关子查询
        self.assertNotIn('(SELECT MAX', sql)

    def test_where_included(self):
        """带附加 WHERE 条件"""
        sql = build_latest_per_key_sql(
            't_2026', 'sub_id', 'net_worth_date DESC',
            where="sub_id IN ('a','b') AND valid = 1",
        )
        self.assertIn('WHERE sub_id IN', sql)
        self.assertIn('valid = 1', sql)

    def test_multi_key(self):
        """多分组键"""
        sql = build_latest_per_key_sql(
            't', ['product_code', 'sale_code'], ['asset_date DESC'],
        )
        self.assertIn('PARTITION BY product_code, sale_code', sql)

    def test_empty_key_raises(self):
        """空分组键报错"""
        with self.assertRaises(ValueError):
            build_latest_per_key_sql('t', [], ['d DESC'])

    def test_empty_order_raises(self):
        """空排序报错"""
        with self.assertRaises(ValueError):
            build_latest_per_key_sql('t', ['k'], [])


if __name__ == '__main__':
    unittest.main()
