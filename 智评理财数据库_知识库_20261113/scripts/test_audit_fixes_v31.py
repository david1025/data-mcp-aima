#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v3.1 全主题审计修复单元测试

覆盖 2026-08-04 全主题审计确认的修复：
  1. export_net_value.append_missing_net_value_rows：无净值记录子产品保留基础信息行
  2. R015 存续状态合规性检查：未成立产品放行"成立日期为空"检查
  3. export_fixed_fee_info：无费率记录产品保留基础信息行（用户原则"所有导出保留产品行"）
"""
import sys
import os
import importlib.util
import unittest

import pandas as pd

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_module(module_name, file_name):
    module_path = os.path.join(_SCRIPT_DIR, file_name)
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f'无法加载模块: {module_path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(module_name, module)
    spec.loader.exec_module(module)
    return module


# 预先加载 kb_path 等依赖（export_net_value 内部引导需要）
_kb_path = _load_module('kb_path', 'kb_path.py')

from export_net_value import append_missing_net_value_rows  # noqa: E402
from check_rules.base_rule import CheckContext  # noqa: E402
from check_rules.compliance_rules import check_survival_status_compliance  # noqa: E402
from export_fixed_fee_info import (  # noqa: E402
    _build_missing_fee_sqls,
    _filter_first_adjustments,
    FEE_TABLE_COMMISSION,
    FEE_TABLE_PROGRESSIVE,
    FEE_TYPE_DISCLOSURE,
    FEE_TYPE_ADJUSTMENT,
    FEE_TIME_RANGE_POINT,
)


def _make_net_value_fixtures():
    """构造净值主题合并后的测试数据（模拟 Step 7 merge 后的结构）"""
    df_merged = pd.DataFrame({
        'sub_id': ['s1', 's2'],
        'net_worth_date': ['2026-03-31', '2026-03-31'],
        'net_worth': [1.0, 2.0],
        'is_initial': [0, 0],             # 净值表 is_initial（是否初始净值）
        'is_initial_sub': ['是', '是'],   # 份额 is_initial（merge 后缀）
        'product_id': [11, 12],
        'product_code': ['P1', 'P2'],
        'product_name': ['母1', '母2'],
        'sub_product_name': ['子1', '子2'],
        '发行机构类型': ['股份行理财子', '股份行理财子'],
        '发行机构': ['兴银理财', '兴银理财'],
    })
    df_subs = pd.DataFrame({
        'sub_id': ['s1', 's2', 's3'],
        'product_id': [11, 12, 13],
        'org_id': [1, 2, 3],
        'sale_code': ['S1', 'S2', 'S3'],
        'sub_product_name': ['子1', '子2', '子3'],
        'actual_start_date': ['2025-01-01', '2025-01-01', '2025-06-01'],
        'is_initial': ['是', '是', '是'],  # 份额 is_initial（已转中文）
        'main_flag': ['是', '是', '是'],
        'actual_raising_statement': ['有公告有数据', '有公告有数据', '有公告无数据'],
    })
    df_prod = pd.DataFrame({
        'product_id': [11, 12, 13],
        'product_code': ['P1', 'P2', 'P3'],
        'product_name': ['母1', '母2', '母3'],
    })
    df_cls = pd.DataFrame({
        'product_id': [11, 12, 13],
        'investment_type': ['权益类', '权益类', '权益类'],
    })
    df_org = pd.DataFrame({
        'id': [1, 2, 3],
        'bank_classification': ['股份行理财子'] * 3,
        'org_abbreviation': ['兴银理财'] * 3,
    })
    org_class_map = {1: '股份行理财子', 2: '股份行理财子', 3: '股份行理财子'}
    org_abbr_map = {1: '兴银理财', 2: '兴银理财', 3: '兴银理财'}
    return df_merged, df_subs, df_prod, df_cls, df_org, org_class_map, org_abbr_map


class TestAppendMissingNetValueRows(unittest.TestCase):
    """无净值记录子产品保留基础信息行（v1.1.0，存续规模 §9.2 同类）"""

    def test_partial_missing_appends_rows(self):
        """部分子产品无净值记录 → 补基础信息行，净值字段置空"""
        df_merged, df_subs, df_prod, df_cls, df_org, m1, m2 = _make_net_value_fixtures()
        result = append_missing_net_value_rows(
            df_merged, df_subs, df_prod, df_cls, df_org, m1, m2
        )
        self.assertEqual(len(result), 3)  # s1/s2 有净值 + s3 补行
        row = result[result['sub_id'] == 's3'].iloc[0]
        self.assertEqual(row['sub_product_name'], '子3')
        self.assertEqual(row['product_name'], '母3')
        self.assertEqual(row['发行机构'], '兴银理财')
        self.assertTrue(pd.isna(row['net_worth']))
        self.assertTrue(pd.isna(row['net_worth_date']))
        self.assertEqual(row['is_initial_sub'], '是')  # 份额 is_initial 保留
        # 列集合与 df_merged 一致（无多余后缀列）
        self.assertEqual(set(result.columns), set(df_merged.columns))
        # 有净值产品不受影响
        self.assertFalse(pd.isna(result[result['sub_id'] == 's1'].iloc[0]['net_worth']))

    def test_all_missing_appends_all(self):
        """全部子产品无净值（df_merged 空）→ 全部补行，不返回空"""
        df_merged, df_subs, df_prod, df_cls, df_org, m1, m2 = _make_net_value_fixtures()
        # 模拟 df_net 为空、但已与 df_subs/df_prod 完成 merge 后的结构（0 行、列齐全）
        df_merged_empty = pd.DataFrame({
            col: pd.Series(dtype='object') for col in df_merged.columns
        })
        result = append_missing_net_value_rows(
            df_merged_empty, df_subs, df_prod, df_cls, df_org, m1, m2
        )
        self.assertEqual(len(result), 3)
        # 补行的基础信息完整（来自 df_subs + df_prod + org 映射）
        self.assertIn('sub_product_name', result.columns)
        self.assertIn('product_name', result.columns)
        self.assertIn('发行机构', result.columns)
        row = result[result['sub_id'] == 's3'].iloc[0]
        self.assertEqual(row['sub_product_name'], '子3')
        self.assertEqual(row['product_name'], '母3')
        self.assertEqual(row['发行机构'], '兴银理财')

    def test_no_missing_returns_same(self):
        """全部子产品都有净值记录 → 不补行"""
        df_merged, df_subs, df_prod, df_cls, df_org, m1, m2 = _make_net_value_fixtures()
        df_merged_full = pd.DataFrame({'sub_id': ['s1', 's2', 's3']})
        result = append_missing_net_value_rows(
            df_merged_full, df_subs, df_prod, df_cls, df_org, m1, m2
        )
        self.assertEqual(len(result), 3)


class TestR015NotFoundedExempt(unittest.TestCase):
    """R015：未成立产品放行"成立日期为空"检查（v3.1 全主题审计）"""

    def _run_r015(self, df, survival_type='no_date_founded'):
        context = CheckContext(product_scope={
            'survival_type': survival_type,
            'target_date': '2026-03-31',
        })
        return check_survival_status_compliance(df, context)

    def test_no_date_founded_not_founded_no_anomaly(self):
        """no_date_founded 模式下未成立产品（无日期）不再报 critical"""
        df = pd.DataFrame({
            '登记编码': ['A001'],
            '产品实际成立日期': [None],
            '产品实际结束日期': [None],
            '实际募集情况说明': ['未成立'],
        })
        result = self._run_r015(df)
        self.assertTrue(result.passed)
        self.assertEqual(len(result.anomalies), 0)

    def test_no_date_founded_numeric_not_founded_no_anomaly(self):
        """no_date_founded 模式下数字形式 1（未成立）也不报"""
        df = pd.DataFrame({
            'actual_start_date': [None],
            'actual_end_date': [None],
            'actual_raising_statement': [1],
        })
        result = self._run_r015(df)
        self.assertTrue(result.passed)

    def test_no_date_founded_normal_products_pass(self):
        """no_date_founded 模式下正常产品（有成立日期）通过"""
        df = pd.DataFrame({
            '登记编码': ['A001', 'A002'],
            '产品实际成立日期': ['2026-01-05', '2026-02-01'],
            '产品实际结束日期': [None, '2026-06-30'],
            '实际募集情况说明': ['有公告有数据', '有公告有数据'],
        })
        result = self._run_r015(df)
        self.assertTrue(result.passed)

    def test_no_date_founded_non_not_founded_empty_date_still_anomaly(self):
        """no_date_founded 模式下非未成立产品成立日期为空仍应报错（回归）"""
        df = pd.DataFrame({
            '登记编码': ['A001'],
            '产品实际成立日期': [None],
            '产品实际结束日期': [None],
            '实际募集情况说明': ['有公告有数据'],
        })
        result = self._run_r015(df)
        self.assertFalse(result.passed)
        self.assertEqual(len(result.anomalies), 1)
        self.assertEqual(result.anomalies[0].rule_id, 'R015')


class TestFixedFeeMissingRows(unittest.TestCase):
    """固定费率无费率记录产品保留基础信息行（v2.2.0，用户原则"所有导出保留产品行"）"""

    def test_build_scope_sql_contains_filters(self):
        """待查集合 SQL 含机构/存续/募集失败过滤"""
        scope_sql, _ = _build_missing_fee_sqls(
            fee_type=FEE_TYPE_DISCLOSURE,
            time_range=FEE_TIME_RANGE_POINT,
            target_date='2026-03-31',
            data_table=FEE_TABLE_COMMISSION,
            org_ids=[1, 2],
        )
        self.assertIn('org_id IN (1,2)', scope_sql)
        self.assertIn('actual_start_date', scope_sql)
        self.assertIn('!= 5', scope_sql)

    def test_miss_sql_template_disclosure(self):
        """说明书费率补行模板：费率列置空 + 基础信息列 + {ids} 占位"""
        _, miss_tpl = _build_missing_fee_sqls(
            fee_type=FEE_TYPE_DISCLOSURE,
            time_range=FEE_TIME_RANGE_POINT,
            target_date='2026-03-31',
            data_table=FEE_TABLE_COMMISSION,
        )
        self.assertIn('NULL AS fee_date', miss_tpl)
        self.assertIn('NULL AS sale_charge_rate', miss_tpl)
        self.assertIn('sub_product_name', miss_tpl)
        self.assertIn('{ids}', miss_tpl)

    def test_miss_sql_template_adjustment_has_before_after(self):
        """费率调整补行模板：含 before/after/幅度列置空"""
        _, miss_tpl = _build_missing_fee_sqls(
            fee_type=FEE_TYPE_ADJUSTMENT,
            time_range=FEE_TIME_RANGE_POINT,
            target_date='2026-03-31',
            data_table=FEE_TABLE_COMMISSION,
        )
        self.assertIn('NULL AS before_sales_fee', miss_tpl)
        self.assertIn('NULL AS after_sales_fee', miss_tpl)
        self.assertIn('NULL AS sales_fee_amplitude', miss_tpl)

    def test_miss_sql_template_progressive(self):
        """累进费率表补行模板：累进字段置空"""
        _, miss_tpl = _build_missing_fee_sqls(
            fee_type=FEE_TYPE_DISCLOSURE,
            time_range=FEE_TIME_RANGE_POINT,
            target_date='2026-03-31',
            data_table=FEE_TABLE_PROGRESSIVE,
        )
        self.assertIn('NULL AS purchase_amount', miss_tpl)
        self.assertIn('NULL AS charge_rate', miss_tpl)

    def test_filter_first_adjustments_keeps_missing_rows(self):
        """首次调整过滤保留无费率日期补行（费率日期为空），仍过滤真实首次调整"""
        df = pd.DataFrame({
            '登记编码': ['A1', 'A2'],
            '调整日期': [None, '2026-01-05'],  # A1=补行（无费率日期），A2=真实首次调整
            '调整前销售费（%）': [None, None],
            '调整前托管费（%）': [None, None],
            '调整前固定管理费（%）': [None, None],
            '调整前认购费（%）': [None, None],
            '调整前申购费（%）': [None, None],
            '调整前赎回费（%）': [None, None],
        })
        result = _filter_first_adjustments(df)
        # A1（补行）保留、A2（真实首次调整）过滤
        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0]['登记编码'], 'A1')


if __name__ == '__main__':
    unittest.main()
