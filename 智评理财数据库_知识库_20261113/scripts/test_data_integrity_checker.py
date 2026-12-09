#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v1.1.0 数据完整性校验机制单元测试

覆盖任务41 复盘修复：
  1. "未成立"不再作为存续过滤校验结果（DI-SURVIVAL-003 移除）
  2. v1.3.0 修订：移除募集情况一致性校验（DI-CONSISTENCY-001）——
     "未成立"（=1）只是募集情况说明的状态标签，未成立产品存在成立日期/规模
     记录属于正常数据形态，不构成底层数据矛盾（理财公司存续产品导出复盘）。
"""
import sys
import os
import importlib.util
import unittest

import pandas as pd

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

_MODULE_FILE = os.path.join(_SCRIPT_DIR, 'data_integrity_checker.py')
_SPEC = importlib.util.spec_from_file_location('data_integrity_checker', _MODULE_FILE)
if _SPEC is None or _SPEC.loader is None:
    raise ImportError(f'无法加载 data_integrity_checker: {_MODULE_FILE}')
_MODULE = importlib.util.module_from_spec(_SPEC)
sys.modules.setdefault('data_integrity_checker', _MODULE)
_SPEC.loader.exec_module(_MODULE)

from data_integrity_checker import (  # noqa: E402
    verify_survival_filter,
    verify_maturity_expiry_range,
    verify_raising_failure,
    run_integrity_checks,
)


class TestSurvivalFilterNotFoundedExcluded(unittest.TestCase):
    """存续过滤校验：未成立产品不再触发存续过滤问题"""

    def test_point_mode_not_founded_no_issue(self):
        """point 模式下"未成立"产品不应触发 DI-SURVIVAL-003"""
        df = pd.DataFrame({
            '登记编码': ['A001', 'A002'],
            '产品实际成立日期': ['2024-12-09', '2025-01-01'],
            '产品实际结束日期': ['2026-06-09', None],
            '实际募集情况说明': ['未成立', '有公告有数据'],
        })
        result = verify_survival_filter(df, target_date='2026-03-31', survival_type='point')
        self.assertTrue(result.passed)
        codes = [i.code for i in result.issues]
        self.assertNotIn('DI-SURVIVAL-003', codes)

    def test_point_mode_numeric_not_founded_no_issue(self):
        """point 模式下数字形式"1"（未成立）也不触发存续过滤问题"""
        df = pd.DataFrame({
            'actual_start_date': ['2024-12-09'],
            'actual_end_date': ['2026-06-09'],
            'actual_raising_statement': [1],
        })
        result = verify_survival_filter(df, target_date='2026-03-31', survival_type='point')
        self.assertTrue(result.passed)
        codes = [i.code for i in result.issues]
        self.assertNotIn('DI-SURVIVAL-003', codes)

    def test_failed_raising_still_critical(self):
        """募集失败产品仍应触发 DI-SURVIVAL-002（critical）"""
        df = pd.DataFrame({
            '登记编码': ['A001'],
            '实际募集情况说明': ['募集失败'],
        })
        result = verify_survival_filter(df, target_date='2026-03-31', survival_type='point')
        self.assertFalse(result.passed)
        codes = [i.code for i in result.issues]
        self.assertIn('DI-SURVIVAL-002', codes)

    def test_expired_still_critical(self):
        """到期产品仍应触发 DI-SURVIVAL-001（critical）"""
        df = pd.DataFrame({
            '登记编码': ['A001'],
            '产品实际结束日期': ['2025-01-01'],
        })
        result = verify_survival_filter(df, target_date='2026-03-31', survival_type='point')
        self.assertFalse(result.passed)
        codes = [i.code for i in result.issues]
        self.assertIn('DI-SURVIVAL-001', codes)


class TestRunIntegrityChecksIntegration(unittest.TestCase):
    """统一入口集成"""

    def test_not_founded_is_normal_data(self):
        """未成立产品带成立日期/规模：存续过滤校验通过，且不再提示任何矛盾（v1.3.0）"""
        df = pd.DataFrame({
            '登记编码': ['Z7002024A000632'],
            '实际募集情况说明': ['未成立'],
            '产品实际成立日期': ['2024-12-09'],
            '产品实际结束日期': ['2026-06-09'],
            '存续规模（万元）': [49154.17],
            '存续规模统计日期': ['2025-06-11'],
        })
        results = run_integrity_checks(
            df,
            context={'target_date': '2026-03-31', 'survival_type': 'point', 'dimension': 'sub'},
        )
        check_names = [r.check_name for r in results]
        self.assertIn('存续过滤校验', check_names)
        # v1.3.0：募集情况一致性校验已整体移除
        self.assertNotIn('募集情况一致性校验', check_names)
        survival_result = results[check_names.index('存续过滤校验')]
        # 存续过滤校验通过（未成立不误报）
        self.assertTrue(survival_result.passed)


class TestSurvivalFilterScopeAndRangeBounds(unittest.TestCase):
    """v1.4：存续过滤校验仅适用 point/range；range 缺 date_range 不得静默退化为单点口径。

    对应问题：到期表现主题（survival_type=no_date_established 或 range 未传区间起止）
    被误报 2974 条（97.6%）"结束日期早于统计日期…存续过滤可能未应用"。
    """

    def _ended_df(self):
        return pd.DataFrame({
            '登记编码': ['A', 'B'],
            '产品实际成立日期': ['2026-01-01', '2026-01-01'],
            '产品实际结束日期': ['2026-08-10', '2026-08-20'],
            '实际募集情况说明': ['已成立', '已成立'],
        })

    def test_non_survival_mode_skips(self):
        """非存续口径（no_date_established）不适用存续校验，不应误报"""
        result = verify_survival_filter(
            self._ended_df(), target_date='2026-08-31',
            survival_type='no_date_established',
        )
        self.assertTrue(result.passed)
        self.assertEqual([i.code for i in result.issues], [])
        self.assertIn('跳过存续过滤校验', result.summary)

    def test_range_without_date_range_skips(self):
        """range 口径但缺 date_range：不得按 target_date 误报，应跳过"""
        result = verify_survival_filter(
            self._ended_df(), target_date='2026-08-31',
            survival_type='range', date_range=None,
        )
        self.assertTrue(result.passed)
        self.assertEqual([i.code for i in result.issues], [])
        self.assertNotIn('DI-SURVIVAL-001', [i.code for i in result.issues])

    def test_range_with_bounds_still_flags_before_a1(self):
        """回归：range 且提供 date_range 时，A1 之前到期仍报 DI-SURVIVAL-001"""
        df = pd.DataFrame({
            '登记编码': ['A', 'B'],
            '产品实际成立日期': ['2026-01-01', '2026-01-01'],
            '产品实际结束日期': ['2026-07-15', '2026-06-20'],
            '实际募集情况说明': ['已成立', '已成立'],
        })
        result = verify_survival_filter(
            df, target_date='', survival_type='range',
            date_range=('2026-08-01', '2026-08-31'),
        )
        self.assertIn('DI-SURVIVAL-001', [i.code for i in result.issues])


class TestMaturityExpiryRange(unittest.TestCase):
    """v1.4：到期表现主题专用「到期日区间校验」（两端包含，按到期含义判定）"""

    def _df(self):
        return pd.DataFrame({
            '登记编码': ['A', 'B', 'C', 'D'],
            '产品实际结束日期': ['2026-08-01', '2026-08-31', '2026-07-15', None],
            '投资周期结束日期': ['2026-08-01', '2026-08-31', None, '2026-09-05'],
            '实际募集情况说明': ['已到期', '已到期', '已到期', '已到期'],
        })

    def test_product_caliber_bounds_inclusive_pass(self):
        """产品到期：恰好落在区间两端（A=08-01 / B=08-31）应通过（两端包含）"""
        df = pd.DataFrame({
            '登记编码': ['A', 'B', 'C'],
            '产品实际结束日期': ['2026-08-01', '2026-08-31', None],
        })
        result = verify_maturity_expiry_range(
            df, date_range=('2026-08-01', '2026-08-31'),
            maturity_caliber='product',
        )
        # A/B 恰好落在两端（含）、C 为空（允许为空）→ 通过
        self.assertTrue(result.passed)
        self.assertEqual([i.code for i in result.issues], [])
        self.assertEqual(result.check_name, '到期日区间校验')

    def test_investment_cycle_caliber_flags_out_of_range(self):
        """投资周期到期：字段=投资周期结束日期；09-05 超出区间上界应报 DI-EXPIRY-001"""
        result = verify_maturity_expiry_range(
            self._df(), date_range=('2026-08-01', '2026-08-31'),
            maturity_caliber='investment_cycle',
        )
        self.assertFalse(result.passed)
        codes = [i.code for i in result.issues]
        self.assertIn('DI-EXPIRY-001', codes)
        issue = [i for i in result.issues if i.code == 'DI-EXPIRY-001'][0]
        self.assertEqual(issue.field, '投资周期结束日期')
        self.assertEqual(issue.affected_count, 1)

    def test_investment_cycle_null_allowed(self):
        """投资周期结束日期为空（LEFT JOIN 未匹配兑付记录）不判异常"""
        df = pd.DataFrame({
            '登记编码': ['A', 'B'],
            '投资周期结束日期': [None, '2026-08-20'],
        })
        result = verify_maturity_expiry_range(
            df, date_range=('2026-08-01', '2026-08-31'),
            maturity_caliber='investment_cycle',
        )
        self.assertTrue(result.passed)

    def test_product_caliber_flags_before_and_after(self):
        """产品到期：区间前后越界均报 DI-EXPIRY-001（与旧 A1 单侧口径不同）"""
        df = pd.DataFrame({
            '登记编码': ['A', 'B'],
            '产品实际结束日期': ['2026-07-31', '2026-09-01'],
        })
        result = verify_maturity_expiry_range(
            df, date_range=('2026-08-01', '2026-08-31'),
            maturity_caliber='product',
        )
        self.assertFalse(result.passed)
        issue = [i for i in result.issues if i.code == 'DI-EXPIRY-001'][0]
        self.assertEqual(issue.affected_count, 2)

    def test_missing_caliber_reports_medium(self):
        """到期含义缺失/非法 → DI-EXPIRY-003（medium），校验未执行"""
        result = verify_maturity_expiry_range(
            self._df(), date_range=('2026-08-01', '2026-08-31'),
            maturity_caliber=None,
        )
        self.assertFalse(result.passed)
        codes = [i.code for i in result.issues]
        self.assertEqual(codes, ['DI-EXPIRY-003'])
        self.assertEqual(result.issues[0].severity, 'medium')

    def test_missing_date_range_skips(self):
        """缺少统计区间 → 跳过（不误报）"""
        result = verify_maturity_expiry_range(
            self._df(), date_range=None, maturity_caliber='product')
        self.assertTrue(result.passed)
        self.assertEqual(result.issues, [])
        self.assertIn('缺少统计区间', result.summary)

    def test_missing_field_not_applicable(self):
        """数据不含到期日字段 → 不适用（通过）"""
        df = pd.DataFrame({'登记编码': ['A'], '产品实际结束日期': ['2026-08-10']})
        result = verify_maturity_expiry_range(
            df, date_range=('2026-08-01', '2026-08-31'),
            maturity_caliber='investment_cycle',
        )
        self.assertTrue(result.passed)
        self.assertIn('不适用', result.summary)


class TestMaturityThemeRouting(unittest.TestCase):
    """v1.4：run_integrity_checks 按业务主题路由（到期表现不走旧存续判断）"""

    def _df(self):
        return pd.DataFrame({
            '登记编码': ['A', 'B', 'C'],
            '产品实际成立日期': ['2026-01-01'] * 3,
            '产品实际结束日期': ['2026-08-01', '2026-08-31', '2026-07-15'],
            '投资周期结束日期': ['2026-08-01', '2026-08-31', '2026-08-20'],
            '实际募集情况说明': ['已到期'] * 3,
        })

    def test_maturity_theme_uses_expiry_check_not_survival(self):
        """到期表现 + investment_cycle：走『到期日区间校验』，不再出现『存续过滤校验』；
        08-01（区间起点当天）不再被误报"""
        results = run_integrity_checks(
            self._df(),
            context={
                'business_theme': '到期表现',
                'maturity_caliber': 'investment_cycle',
                'survival_type': 'range',
                'survival_date_range': ('2026-08-01', '2026-08-31'),
            },
        )
        names = [r.check_name for r in results]
        self.assertIn('到期日区间校验', names)
        self.assertNotIn('存续过滤校验', names)
        expiry = results[names.index('到期日区间校验')]
        self.assertTrue(expiry.passed)  # 投资周期结束日期均在区间内（含两端）

    def test_maturity_theme_keeps_raising_failure_check(self):
        """到期表现主题仍保留『募集失败校验』"""
        df = self._df()
        df.loc[0, '实际募集情况说明'] = '募集失败'
        results = run_integrity_checks(
            df,
            context={
                'business_theme': '到期表现',
                'maturity_caliber': 'product',
                'survival_date_range': ('2026-08-01', '2026-08-31'),
            },
        )
        names = [r.check_name for r in results]
        self.assertIn('募集失败校验', names)
        raising = results[names.index('募集失败校验')]
        self.assertFalse(raising.passed)
        self.assertIn('DI-SURVIVAL-002', [i.code for i in raising.issues])

    def test_non_maturity_theme_keeps_survival_check(self):
        """非到期表现主题（range + date_range）仍走旧『存续过滤校验』（向后兼容）"""
        results = run_integrity_checks(
            self._df(),
            context={
                'survival_type': 'range',
                'survival_date_range': ('2026-08-01', '2026-08-31'),
            },
        )
        names = [r.check_name for r in results]
        self.assertIn('存续过滤校验', names)
        self.assertNotIn('到期日区间校验', names)

    def test_raising_failure_wrapper(self):
        """verify_raising_failure：募集失败 → DI-SURVIVAL-002；无则通过"""
        bad = verify_raising_failure(pd.DataFrame({'实际募集情况说明': ['募集失败']}))
        self.assertFalse(bad.passed)
        ok = verify_raising_failure(pd.DataFrame({'实际募集情况说明': ['已到期']}))
        self.assertTrue(ok.passed)


if __name__ == '__main__':
    unittest.main()
