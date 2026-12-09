#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_issue_info - 发行信息主题单元测试

版本: v1.0.0
创建日期: 2026-07-25

覆盖范围：
  - issue_info_utils 工具模块（数据源选择、SQL构建、日期校验、字段顺序）
  - R029 发行日期合理性检查规则
  - 发行信息确认项强制确认机制

运行方式：
  python -m pytest test_issue_info.py -v
"""

import importlib.util
import os
import sys
import unittest
from pathlib import Path

import pandas as pd

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parents[0]
_KB_PATH_FILE = _PROJECT_ROOT / 'scripts' / 'kb_path.py'
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

_ISSUE_INFO_UTILS_FILE = _SCRIPT_DIR / 'issue_info_utils.py'
_ISSUE_INFO_UTILS_SPEC = importlib.util.spec_from_file_location(
    'issue_info_utils',
    _ISSUE_INFO_UTILS_FILE,
)
if _ISSUE_INFO_UTILS_SPEC is None or _ISSUE_INFO_UTILS_SPEC.loader is None:
    raise ImportError(f'无法加载 issue_info_utils: {_ISSUE_INFO_UTILS_FILE}')
_ISSUE_INFO_UTILS_MODULE = sys.modules.get('issue_info_utils')
if _ISSUE_INFO_UTILS_MODULE is None:
    _ISSUE_INFO_UTILS_MODULE = importlib.util.module_from_spec(_ISSUE_INFO_UTILS_SPEC)
    sys.modules['issue_info_utils'] = _ISSUE_INFO_UTILS_MODULE
    _ISSUE_INFO_UTILS_SPEC.loader.exec_module(_ISSUE_INFO_UTILS_MODULE)

from issue_info_utils import (
    resolve_issue_source_table,
    build_issue_filter_sql,
    validate_issue_dates,
    get_issue_fields,
    parse_issue_standard,
    is_mandatory_confirmed,
    ISSUE_TYPE_POINT,
    ISSUE_TYPE_RANGE,
    ISSUE_TYPE_CUSTOM,
    ISSUE_STANDARD_SUB_POINT,
    ISSUE_STANDARD_SUB_RANGE,
    ISSUE_STANDARD_PRODUCT_POINT,
    ISSUE_STANDARD_PRODUCT_RANGE,
    SUB_ISSUE_FIELDS,
    PRODUCT_ISSUE_FIELDS,
    PRODUCT_TABLE,
    SUB_PRODUCT_TABLE,
)
from check_rules.base_rule import CheckContext
from check_rules.issue_date_rules import check_issue_date_reasonableness
from confirmation_checklist import (
    get_theme_mandatory_items,
    validate_theme_mandatory,
    validate_all_mandatory,
    THEME_MANDATORY_ITEMS,
)


# ============================================================
# 测试：数据源表选择
# ============================================================

class TestResolveSourceTable(unittest.TestCase):

    def test_sub_dimension_returns_sub_table(self):
        self.assertEqual(resolve_issue_source_table('sub'), SUB_PRODUCT_TABLE)

    def test_product_dimension_returns_product_table(self):
        self.assertEqual(resolve_issue_source_table('product'), PRODUCT_TABLE)

    def test_default_returns_sub_table(self):
        self.assertEqual(resolve_issue_source_table(), SUB_PRODUCT_TABLE)


# ============================================================
# 测试：导出字段顺序
# ============================================================

class TestIssueFields(unittest.TestCase):

    def test_sub_fields_count(self):
        fields = get_issue_fields('sub')
        self.assertEqual(len(fields), 21)

    def test_product_fields_count(self):
        fields = get_issue_fields('product')
        self.assertEqual(len(fields), 18)

    def test_sub_fields_contain_issuance_dates(self):
        """核心：子产品字段含募集开始日期和募集结束日期"""
        fields = get_issue_fields('sub')
        self.assertIn('募集开始日期', fields)
        self.assertIn('募集结束日期', fields)

    def test_product_fields_contain_issuance_dates(self):
        """核心：母产品字段含募集开始日期和募集结束日期"""
        fields = get_issue_fields('product')
        self.assertIn('募集开始日期', fields)
        self.assertIn('募集结束日期', fields)

    def test_sub_fields_contain_sub_product_id(self):
        """差异：子产品维度含子产品ID"""
        fields = get_issue_fields('sub')
        self.assertIn('子产品ID', fields)
        self.assertIn('发行机构销售代码', fields)
        self.assertIn('子产品名称', fields)

    def test_product_fields_exclude_sub_product_id(self):
        """差异：母产品维度不含子产品专属字段"""
        fields = get_issue_fields('product')
        self.assertNotIn('子产品ID', fields)
        self.assertNotIn('发行机构销售代码', fields)
        self.assertNotIn('子产品名称', fields)


# ============================================================
# 测试：发行筛选SQL构建
# ============================================================

class TestBuildFilterSql(unittest.TestCase):

    def test_point_mode_sub(self):
        """时间点发行：子产品维度SQL"""
        sql = build_issue_filter_sql(
            issue_type='point',
            date_params={'target_date': '2026-07-24'},
            org_ids=[7],
            dimension='sub',
        )
        self.assertIn('first_raising_start_date', sql)
        self.assertIn("'2026-07-24'", sql)
        self.assertIn('lh_dc_wealth_sub_product', sql)
        self.assertIn('org_id IN (7)', sql)

    def test_range_mode_product(self):
        """区间发行：母产品维度SQL"""
        sql = build_issue_filter_sql(
            issue_type='range',
            date_params={'date_start': '2026-06-01', 'date_end': '2026-06-30'},
            org_ids=[15],
            dimension='product',
        )
        self.assertIn('lh_dc_wealth_product', sql)
        self.assertIn("'2026-06-01'", sql)
        self.assertIn("'2026-06-30'", sql)
        self.assertIn('org_id IN (15)', sql)

    def test_point_mode_requires_target_date(self):
        """边界：point模式必须提供target_date"""
        with self.assertRaises(ValueError):
            build_issue_filter_sql('point', {}, org_ids=[7])

    def test_range_mode_requires_dates(self):
        """边界：range模式必须提供date_start和date_end"""
        with self.assertRaises(ValueError):
            build_issue_filter_sql('range', {'date_start': '2026-06-01'}, org_ids=[7])

    def test_custom_mode_no_date_filter(self):
        """custom模式不添加发行日期筛选"""
        sql = build_issue_filter_sql(
            issue_type='custom',
            date_params={},
            org_ids=[7],
            dimension='sub',
        )
        self.assertIn('valid = 1', sql)
        self.assertNotIn('first_raising_start_date <=', sql)


# ============================================================
# 测试：发行日期合理性校验（issue_info_utils.validate_issue_dates）
# ============================================================

class TestValidateIssueDates(unittest.TestCase):

    def setUp(self):
        self.df_valid = pd.DataFrame({
            '募集开始日期': ['2026-06-01', '2026-07-01'],
            '募集结束日期': ['2026-06-30', '2026-07-31'],
            '产品实际成立日期': ['2026-06-15', '2026-07-15'],
        })

    def test_valid_dates_pass(self):
        """正常：有效日期无异常"""
        _, anomalies = validate_issue_dates(self.df_valid)
        self.assertEqual(len(anomalies), 0)

    def test_start_after_end(self):
        """异常：募集开始日期晚于募集结束日期"""
        df = pd.DataFrame({
            '募集开始日期': ['2026-07-01'],
            '募集结束日期': ['2026-06-30'],
        })
        _, anomalies = validate_issue_dates(df)
        self.assertEqual(len(anomalies), 1)
        self.assertEqual(anomalies[0]['rule'], 'start_after_end')

    def test_establish_before_start(self):
        """异常：成立日期早于募集开始日期"""
        df = pd.DataFrame({
            '募集开始日期': ['2026-07-01'],
            '募集结束日期': ['2026-07-31'],
            '产品实际成立日期': ['2026-06-15'],
        })
        _, anomalies = validate_issue_dates(df)
        self.assertEqual(len(anomalies), 1)
        self.assertEqual(anomalies[0]['rule'], 'establish_before_start')

    def test_point_mode_target_outside_range(self):
        """异常：时间点不在募集期内"""
        df = pd.DataFrame({
            '募集开始日期': ['2026-06-01'],
            '募集结束日期': ['2026-06-30'],
        })
        _, anomalies = validate_issue_dates(
            df, issue_type='point', date_params={'target_date': '2026-07-15'}
        )
        self.assertEqual(len(anomalies), 1)
        self.assertEqual(anomalies[0]['rule'], 'target_date_outside_range')

    def test_range_mode_start_outside_range(self):
        """异常：募集开始日期不在指定区间内"""
        df = pd.DataFrame({
            '募集开始日期': ['2026-05-15'],
            '募集结束日期': ['2026-06-15'],
        })
        _, anomalies = validate_issue_dates(
            df, issue_type='range',
            date_params={'date_start': '2026-06-01', 'date_end': '2026-06-30'}
        )
        self.assertEqual(len(anomalies), 1)
        self.assertEqual(anomalies[0]['rule'], 'start_outside_range')

    def test_empty_dataframe(self):
        """边界：空DataFrame"""
        _, anomalies = validate_issue_dates(pd.DataFrame())
        self.assertEqual(len(anomalies), 0)


# ============================================================
# 测试：R029 发行日期合理性检查规则
# ============================================================

class TestR029Rule(unittest.TestCase):

    def setUp(self):
        self.df_valid = pd.DataFrame({
            '产品ID': ['P001', 'P002'],
            '登记编码': ['Z001', 'Z002'],
            '母产品名称': ['产品A', '产品B'],
            '募集开始日期': ['2026-06-01', '2026-07-01'],
            '募集结束日期': ['2026-06-30', '2026-07-31'],
            '产品实际成立日期': ['2026-06-15', '2026-07-15'],
        })

    def test_valid_data_passes(self):
        """正常：有效数据通过检查"""
        ctx = CheckContext()
        result = check_issue_date_reasonableness(self.df_valid, ctx)
        self.assertTrue(result.passed)
        self.assertEqual(len(result.anomalies), 0)

    def test_start_after_end_fails(self):
        """异常：开始日期晚于结束日期"""
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '登记编码': ['Z001'],
            '母产品名称': ['产品A'],
            '募集开始日期': ['2026-07-01'],
            '募集结束日期': ['2026-06-30'],
        })
        ctx = CheckContext()
        result = check_issue_date_reasonableness(df, ctx)
        self.assertFalse(result.passed)
        self.assertEqual(len(result.anomalies), 1)
        self.assertEqual(result.anomalies[0].rule_id, 'R029')
        self.assertEqual(result.anomalies[0].severity, 'critical')

    def test_point_mode_target_outside_range(self):
        """异常：时间点发行模式下时间点不在募集期"""
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '登记编码': ['Z001'],
            '母产品名称': ['产品A'],
            '募集开始日期': ['2026-06-01'],
            '募集结束日期': ['2026-06-30'],
        })
        ctx = CheckContext(product_scope={
            'issue_type': 'point',
            'target_date': '2026-07-15',
        })
        result = check_issue_date_reasonableness(df, ctx)
        self.assertFalse(result.passed)
        self.assertEqual(len(result.anomalies), 1)

    def test_range_mode_start_outside_range(self):
        """异常：区间发行模式下募集开始日期不在区间"""
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '登记编码': ['Z001'],
            '母产品名称': ['产品A'],
            '募集开始日期': ['2026-05-15'],
            '募集结束日期': ['2026-06-15'],
        })
        ctx = CheckContext(product_scope={
            'issue_type': 'range',
            'date_start': '2026-06-01',
            'date_end': '2026-06-30',
        })
        result = check_issue_date_reasonableness(df, ctx)
        self.assertFalse(result.passed)

    def test_missing_date_columns_skip(self):
        """边界：无募集日期字段时跳过"""
        df = pd.DataFrame({'产品ID': ['P001']})
        ctx = CheckContext()
        result = check_issue_date_reasonableness(df, ctx)
        self.assertTrue(result.passed)

    def test_summary_contains_checks_performed(self):
        """验证：summary 包含 checks_performed 字段"""
        ctx = CheckContext(product_scope={
            'issue_type': 'point',
            'target_date': '2026-07-24',
        })
        result = check_issue_date_reasonableness(self.df_valid, ctx)
        self.assertIn('checks_performed', result.summary)
        self.assertTrue(result.summary['checks_performed']['point_in_range'])


# ============================================================
# 测试：确认项强制确认机制
# ============================================================

class TestConfirmationMandatory(unittest.TestCase):

    def test_theme_mandatory_items_defined(self):
        """验证：发行信息确认项在 THEME_MANDATORY_ITEMS 中"""
        self.assertIn('发行信息确认项', THEME_MANDATORY_ITEMS)

    def test_issue_theme_has_two_mandatory(self):
        """验证：发行信息主题有2个强制确认项"""
        items = get_theme_mandatory_items('发行信息确认项')
        self.assertEqual(len(items), 2)
        self.assertIn('新发或发行类型', items)
        self.assertIn('新发或发行标准确认', items)

    def test_validate_theme_all_confirmed(self):
        """正常：发行信息主题全部确认"""
        confirmed = {'新发或发行类型', '新发或发行标准确认'}
        ok, unconfirmed = validate_theme_mandatory('发行信息确认项', confirmed)
        self.assertTrue(ok)
        self.assertEqual(len(unconfirmed), 0)

    def test_validate_theme_partial_confirmed(self):
        """异常：发行信息主题部分确认"""
        confirmed = {'新发或发行类型'}
        ok, unconfirmed = validate_theme_mandatory('发行信息确认项', confirmed)
        self.assertFalse(ok)
        self.assertIn('新发或发行标准确认', unconfirmed)

    def test_validate_theme_none_confirmed(self):
        """异常：发行信息主题未确认"""
        ok, unconfirmed = validate_theme_mandatory('发行信息确认项', set())
        self.assertFalse(ok)
        self.assertEqual(len(unconfirmed), 2)

    def test_validate_all_mandatory_with_issue_theme(self):
        """端到端：通用必填+发行信息主题全部确认"""
        confirmed = {
            '产品维度', '基础排序方式',
            '唯一性检查字段组合', '唯一性检查统计日期类型',
            '导出项目名称', '导出项目路径', '导出文件和检查文件名称',
            '存续产品模式',
            '是否需要新发、到期、成立区间确认',
            '最终确认',
            '新发或发行类型', '新发或发行标准确认',
        }
        ok, unconfirmed = validate_all_mandatory(
            confirmed, triggered_themes={'发行信息确认项'}
        )
        self.assertTrue(ok)

    def test_validate_all_mandatory_missing_issue(self):
        """端到端：缺少发行信息确认项"""
        confirmed = {
            '产品维度', '基础排序方式',
            '唯一性检查字段组合', '唯一性检查统计日期类型',
            '导出项目名称', '导出项目路径', '导出文件和检查文件名称',
            '最终确认',
        }
        ok, unconfirmed = validate_all_mandatory(
            confirmed, triggered_themes={'发行信息确认项'}
        )
        self.assertFalse(ok)
        self.assertIn('新发或发行类型', unconfirmed)


# ============================================================
# 测试：发行标准解析
# ============================================================

class TestParseIssueStandard(unittest.TestCase):

    def test_sub_point(self):
        r = parse_issue_standard('1', 'sub')
        self.assertEqual(r['code'], ISSUE_STANDARD_SUB_POINT)
        self.assertEqual(r['table'], SUB_PRODUCT_TABLE)

    def test_sub_range(self):
        r = parse_issue_standard('2', 'sub')
        self.assertEqual(r['code'], ISSUE_STANDARD_SUB_RANGE)

    def test_product_point(self):
        r = parse_issue_standard('1', 'product')
        self.assertEqual(r['code'], ISSUE_STANDARD_PRODUCT_POINT)
        self.assertEqual(r['table'], PRODUCT_TABLE)

    def test_product_range(self):
        r = parse_issue_standard('2', 'product')
        self.assertEqual(r['code'], ISSUE_STANDARD_PRODUCT_RANGE)

    def test_is_mandatory_confirmed_all(self):
        """工具函数：全部确认"""
        ok, unconfirmed = is_mandatory_confirmed({
            '新发或发行类型': 'point',
            '新发或发行标准确认': '1',
        })
        self.assertTrue(ok)

    def test_is_mandatory_confirmed_partial(self):
        """工具函数：部分确认"""
        ok, unconfirmed = is_mandatory_confirmed({'新发或发行类型': 'point'})
        self.assertFalse(ok)
        self.assertIn('新发或发行标准确认', unconfirmed)


if __name__ == '__main__':
    unittest.main(verbosity=2)
