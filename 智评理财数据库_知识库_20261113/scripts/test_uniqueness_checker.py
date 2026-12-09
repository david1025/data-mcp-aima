#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_uniqueness_checker - 唯一性检查引擎单元测试

版本: v1.0.0
创建日期: 2026-07-24

覆盖场景：
  1. 字段解析（4种选项组合）
  2. 唯一性检查（通过/未通过/空数据/字段缺失）
  3. 重新导出判断
  4. 一步完成检查
  5. 边界条件
"""

import importlib.util
import os
import sys
import unittest

import pandas as pd
import numpy as np

_SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts')
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402,F401

from uniqueness_checker import (
    UNIQUENESS_OPTION_REGISTER_CODE,
    UNIQUENESS_OPTION_SALE_CODE,
    UNIQUENESS_OPTION_STAT_DATE,
    UNIQUENESS_OPTION_CUSTOM,
    DEFAULT_UNIQUENESS_FIELDS,
    STAT_DATE_CANDIDATES,
    resolve_uniqueness_fields,
    check_uniqueness,
    should_reexport,
    run_uniqueness_check,
    UniquenessCheckResult,
    UniquenessViolation,
)


class TestResolveFields(unittest.TestCase):
    """测试唯一性检查字段解析"""

    def test_default_options(self):
        """正常：默认组合（登记编码+销售代码）"""
        fields = resolve_uniqueness_fields(
            [UNIQUENESS_OPTION_REGISTER_CODE, UNIQUENESS_OPTION_SALE_CODE],
        )
        self.assertEqual(fields, ['登记编码', '发行机构销售代码'])

    def test_with_stat_date(self):
        """正常：登记编码+销售代码+统计日期"""
        fields = resolve_uniqueness_fields(
            [UNIQUENESS_OPTION_REGISTER_CODE, UNIQUENESS_OPTION_STAT_DATE],
            stat_date_types=['净值统计日期'],
        )
        self.assertIn('登记编码', fields)
        self.assertIn('净值统计日期', fields)

    def test_stat_date_auto_detect(self):
        """正常：统计日期自动检测"""
        fields = resolve_uniqueness_fields(
            [UNIQUENESS_OPTION_REGISTER_CODE, UNIQUENESS_OPTION_STAT_DATE],
            available_columns=['登记编码', '净值统计日期', '单位净值'],
        )
        self.assertIn('净值统计日期', fields)

    def test_custom_fields(self):
        """正常：用户自定义字段"""
        fields = resolve_uniqueness_fields(
            [UNIQUENESS_OPTION_CUSTOM],
            custom_fields=['产品ID', '子产品ID'],
        )
        self.assertEqual(fields, ['产品ID', '子产品ID'])

    def test_filter_nonexistent(self):
        """边界：过滤数据中不存在的字段"""
        fields = resolve_uniqueness_fields(
            [UNIQUENESS_OPTION_REGISTER_CODE, UNIQUENESS_OPTION_SALE_CODE],
            available_columns=['登记编码'],  # 销售代码不存在
        )
        self.assertEqual(fields, ['登记编码'])

    def test_empty_falls_back_to_default(self):
        """边界：空选项回退到默认组合"""
        fields = resolve_uniqueness_fields([], available_columns=['登记编码', '发行机构销售代码'])
        self.assertEqual(fields, ['登记编码', '发行机构销售代码'])


class TestCheckUniqueness(unittest.TestCase):
    """测试唯一性检查引擎"""

    def setUp(self):
        self.df_unique = pd.DataFrame({
            '登记编码': ['A001', 'A002', 'A003'],
            '发行机构销售代码': ['S1', 'S2', 'S3'],
            '单位净值': [1.0, 1.05, 1.1],
        })
        self.df_dup = pd.DataFrame({
            '登记编码': ['A001', 'A001', 'A003'],
            '发行机构销售代码': ['S1', 'S1', 'S3'],
            '单位净值': [1.0, 1.05, 1.1],
        })
        self.df_dup_with_date = pd.DataFrame({
            '登记编码': ['A001', 'A001', 'A001', 'A003'],
            '发行机构销售代码': ['S1', 'S1', 'S1', 'S3'],
            '净值统计日期': ['2026-07-01', '2026-07-01', '2026-06-30', '2026-07-01'],
            '单位净值': [1.0, 1.05, 0.99, 1.1],
        })

    def test_pass_when_unique(self):
        """正常：无重复通过"""
        result = check_uniqueness(self.df_unique, ['登记编码', '发行机构销售代码'])
        self.assertTrue(result.passed)
        self.assertEqual(result.duplicate_rows, 0)

    def test_fail_when_duplicate(self):
        """正常：有重复不通过"""
        result = check_uniqueness(self.df_dup, ['登记编码', '发行机构销售代码'])
        self.assertFalse(result.passed)
        self.assertEqual(result.duplicate_rows, 2)  # A001+S1 有2行
        self.assertEqual(len(result.violations), 1)

    def test_fail_with_date_same(self):
        """核心：统计日期相同的重复（有问题）"""
        # 登记编码+销售代码+净值统计日期 组合重复
        result = check_uniqueness(
            self.df_dup_with_date,
            ['登记编码', '发行机构销售代码', '净值统计日期'],
        )
        self.assertFalse(result.passed)
        # A001+S1+2026-07-01 有2行 -> 重复
        self.assertGreater(len(result.violations), 0)

    def test_fail_with_date_different(self):
        """核心：统计日期不同但登记编码+销售代码相同（也有问题）"""
        # 仅用登记编码+销售代码检查，日期不同也算重复
        result = check_uniqueness(
            self.df_dup_with_date,
            ['登记编码', '发行机构销售代码'],
        )
        self.assertFalse(result.passed)
        # A001+S1 有3行 -> 重复
        self.assertEqual(result.duplicate_rows, 3)

    def test_pass_when_date_in_key(self):
        """正常：统计日期加入检查键后无重复"""
        df = pd.DataFrame({
            '登记编码': ['A001', 'A001'],
            '发行机构销售代码': ['S1', 'S1'],
            '净值统计日期': ['2026-07-01', '2026-06-30'],
            '单位净值': [1.0, 0.99],
        })
        # 仅用登记编码+销售代码 -> 重复
        result1 = check_uniqueness(df, ['登记编码', '发行机构销售代码'])
        self.assertFalse(result1.passed)
        # 加入净值统计日期 -> 不重复
        result2 = check_uniqueness(df, ['登记编码', '发行机构销售代码', '净值统计日期'])
        self.assertTrue(result2.passed)

    def test_missing_fields_skip(self):
        """边界：字段不存在时跳过"""
        result = check_uniqueness(self.df_unique, ['登记编码', '不存在的字段'])
        self.assertTrue(result.passed)
        self.assertEqual(result.summary.get('skip_reason'), 'missing_fields')

    def test_empty_dataframe(self):
        """边界：空DataFrame"""
        result = check_uniqueness(pd.DataFrame(), ['登记编码'])
        self.assertTrue(result.passed)

    def test_needs_reexport_in_summary(self):
        """验证：summary 中包含 needs_reexport 标志"""
        result = check_uniqueness(self.df_dup, ['登记编码', '发行机构销售代码'])
        self.assertTrue(result.summary['needs_reexport'])


class TestShouldReexport(unittest.TestCase):
    """测试重新导出判断"""

    def test_no_reexport_when_passed(self):
        """正常：检查通过不需要重导"""
        result = UniquenessCheckResult(
            passed=True, key_fields=['登记编码'], total_rows=3,
            unique_rows=3, duplicate_rows=0,
        )
        needs, reason = should_reexport(result)
        self.assertFalse(needs)
        self.assertIn('通过', reason)

    def test_reexport_when_failed(self):
        """正常：检查未通过需要重导"""
        result = UniquenessCheckResult(
            passed=False, key_fields=['登记编码'], total_rows=3,
            unique_rows=1, duplicate_rows=2,
            violations=[UniquenessViolation(
                row_index=0, key_values={'登记编码': 'A001'},
                duplicate_count=2, duplicate_row_indices=[0, 1],
            )],
            summary={'needs_reexport': True},
        )
        needs, reason = should_reexport(result)
        self.assertTrue(needs)
        self.assertIn('重新导出', reason)

    def test_no_reexport_when_skipped(self):
        """边界：字段缺失跳过时不重导"""
        result = UniquenessCheckResult(
            passed=True, key_fields=['登记编码'], total_rows=3,
            unique_rows=3, duplicate_rows=0,
            summary={'skip_reason': 'missing_fields'},
        )
        needs, reason = should_reexport(result)
        self.assertFalse(needs)


class TestRunUniquenessCheck(unittest.TestCase):
    """测试一步完成检查"""

    def test_full_workflow_pass(self):
        """端到端：无重复通过"""
        df = pd.DataFrame({
            '登记编码': ['A001', 'A002'],
            '发行机构销售代码': ['S1', 'S2'],
        })
        result, needs, reason = run_uniqueness_check(df)
        self.assertTrue(result.passed)
        self.assertFalse(needs)

    def test_full_workflow_fail(self):
        """端到端：有重复需重导"""
        df = pd.DataFrame({
            '登记编码': ['A001', 'A001'],
            '发行机构销售代码': ['S1', 'S1'],
            '净值统计日期': ['2026-07-01', '2026-07-01'],
        })
        result, needs, reason = run_uniqueness_check(df)
        self.assertFalse(result.passed)
        self.assertTrue(needs)
        self.assertIn('重新导出', reason)

    def test_full_workflow_with_stat_date(self):
        """端到端：用户选择含统计日期"""
        df = pd.DataFrame({
            '登记编码': ['A001', 'A001'],
            '发行机构销售代码': ['S1', 'S1'],
            '净值统计日期': ['2026-07-01', '2026-06-30'],
        })
        # 选择登记编码+销售代码+统计日期
        result, needs, reason = run_uniqueness_check(
            df,
            selected_options=[UNIQUENESS_OPTION_REGISTER_CODE, UNIQUENESS_OPTION_SALE_CODE, UNIQUENESS_OPTION_STAT_DATE],
            stat_date_types=['净值统计日期'],
        )
        # 日期不同，加入键后不重复
        self.assertTrue(result.passed)
        self.assertFalse(needs)

    def test_full_workflow_default_options(self):
        """端到端：默认选项（未传selected_options）"""
        df = pd.DataFrame({
            '登记编码': ['A001', 'A002'],
            '发行机构销售代码': ['S1', 'S2'],
        })
        result, needs, reason = run_uniqueness_check(df)
        self.assertTrue(result.passed)


class TestConstants(unittest.TestCase):
    """测试常量定义"""

    def test_default_fields(self):
        """验证：默认唯一性检查字段"""
        self.assertEqual(DEFAULT_UNIQUENESS_FIELDS, ['登记编码', '发行机构销售代码'])

    def test_options(self):
        """验证：4种选项常量"""
        self.assertEqual(UNIQUENESS_OPTION_REGISTER_CODE, '登记编码')
        self.assertEqual(UNIQUENESS_OPTION_SALE_CODE, '发行机构销售代码')
        self.assertEqual(UNIQUENESS_OPTION_STAT_DATE, '涉及的统计日期')
        self.assertEqual(UNIQUENESS_OPTION_CUSTOM, '用户自行输入')

    def test_stat_date_candidates(self):
        """验证：统计日期候选列表"""
        self.assertIn('净值统计日期', STAT_DATE_CANDIDATES)
        self.assertIn('货架统计日期', STAT_DATE_CANDIDATES)
        self.assertIn('收益率统计日期', STAT_DATE_CANDIDATES)
        self.assertIn('最大回撤统计日期', STAT_DATE_CANDIDATES)


if __name__ == '__main__':
    unittest.main(verbosity=2)
