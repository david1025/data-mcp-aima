#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_cash_mgmt_utils - 现金管理类工具模块单元测试

版本: v1.0.0
创建日期: 2026-07-24

覆盖场景：
  1. 现金管理类产品识别
  2. 最短持有期限=1天校验
  3. 收益率数据源默认规则
  4. 强制确认触发检测
  5. 字段排除与排序
  6. 边界条件
"""

import importlib.util
import os
import sys
import unittest

import pandas as pd
import numpy as np

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.join(_KB_ROOT, 'scripts')
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_LOCAL_MODULE_FILES = {
    'cash_mgmt_utils': ('scripts', 'cash_mgmt_utils.py'),
}


def _load_local_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing

    module_parts = _LOCAL_MODULE_FILES.get(module_name)
    if module_parts is None:
        raise ImportError(f'未登记本地模块: {module_name}')

    module_path = os.path.join(_KB_ROOT, *module_parts)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载本地模块 {module_name}: {module_path}')

    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


cash_mgmt_utils = _load_local_module('cash_mgmt_utils')
from cash_mgmt_utils import (
    CASH_MGMT_INVESTMENT_TYPE,
    YIELD_7D_SOURCE_DISCLOSED,
    YIELD_7D_SOURCE_COMPOUND,
    CASH_MGMT_MIN_HOLDING_PERIOD,
    NET_WORTH_EXCLUDE_FIELDS,
    CASH_MGMT_EXPORT_FIELDS,
    build_cash_mgmt_filter,
    is_cash_mgmt_product,
    validate_min_holding_period,
    get_min_holding_period_violations,
    resolve_yield_7d_source,
    should_trigger_yield_confirmation,
    exclude_net_worth_fields,
    order_cash_mgmt_fields,
    has_cash_data,
    CASH_DATA_FIELDS,
    CASH_DATA_CN_FIELDS,
)


class TestIsCashMgmtProduct(unittest.TestCase):
    """测试现金管理类产品识别"""

    def test_identify_by_code(self):
        """正常：按投资性质代码识别"""
        self.assertTrue(is_cash_mgmt_product(5))
        self.assertTrue(is_cash_mgmt_product('5'))

    def test_identify_by_name(self):
        """正常：按投资性质名称识别"""
        self.assertTrue(is_cash_mgmt_product('现金管理类'))

    def test_reject_non_cash_mgmt(self):
        """边界：非现金管理类"""
        self.assertFalse(is_cash_mgmt_product(1))
        self.assertFalse(is_cash_mgmt_product('固收'))
        self.assertFalse(is_cash_mgmt_product(None))

    def test_build_filter(self):
        """验证：SQL筛选条件"""
        sql = build_cash_mgmt_filter()
        self.assertIn(str(CASH_MGMT_INVESTMENT_TYPE), sql)


class TestMinHoldingPeriodValidation(unittest.TestCase):
    """测试最短持有期限=1天校验"""

    def test_pass_when_1(self):
        """正常：最短持有期限=1通过"""
        s = pd.Series([1, 1, 1])
        result = validate_min_holding_period(s)
        self.assertTrue(result.all())

    def test_fail_when_not_1(self):
        """正常：最短持有期限≠1不通过"""
        s = pd.Series([7, 15, 30, 1])
        result = validate_min_holding_period(s)
        self.assertFalse(result[0])  # 7 -> False
        self.assertFalse(result[1])  # 15 -> False
        self.assertFalse(result[2])  # 30 -> False
        self.assertTrue(result[3])   # 1 -> True

    def test_fail_when_none(self):
        """边界：空值不通过"""
        s = pd.Series([None, np.nan, 1])
        result = validate_min_holding_period(s)
        self.assertFalse(result[0])
        self.assertFalse(result[1])
        self.assertTrue(result[2])

    def test_fail_when_string(self):
        """边界：字符串值"""
        s = pd.Series(['1', 'abc', '7'])
        result = validate_min_holding_period(s)
        self.assertTrue(result[0])   # '1' -> True
        self.assertFalse(result[1])  # 'abc' -> False
        self.assertFalse(result[2])  # '7' -> False

    def test_get_violations(self):
        """正常：获取违规记录"""
        df = pd.DataFrame({
            '子产品ID': ['S001', 'S002', 'S003'],
            '最短持有期限（天）': [1, 7, 30],
        })
        violations = get_min_holding_period_violations(df)
        self.assertEqual(len(violations), 2)
        self.assertIn('S002', violations['子产品ID'].values)
        self.assertIn('S003', violations['子产品ID'].values)

    def test_get_violations_empty(self):
        """边界：无违规"""
        df = pd.DataFrame({
            '子产品ID': ['S001'],
            '最短持有期限（天）': [1],
        })
        violations = get_min_holding_period_violations(df)
        self.assertEqual(len(violations), 0)

    def test_get_violations_missing_column(self):
        """边界：无最短持有期限列"""
        df = pd.DataFrame({'子产品ID': ['S001']})
        violations = get_min_holding_period_violations(df)
        self.assertTrue(violations.empty)


class TestResolveYieldSource(unittest.TestCase):
    """测试收益率数据源默认规则"""

    def test_calculated_defaults_to_compound(self):
        """核心：计算值默认从复利表选取"""
        source = resolve_yield_7d_source(indicator_type='calculated')
        self.assertEqual(source, YIELD_7D_SOURCE_COMPOUND)

    def test_disclosed_defaults_to_disclosed(self):
        """正常：披露值默认从披露表选取"""
        source = resolve_yield_7d_source(indicator_type='disclosed')
        self.assertEqual(source, YIELD_7D_SOURCE_DISCLOSED)

    def test_user_override_compound(self):
        """正常：用户覆盖为compound"""
        source = resolve_yield_7d_source(
            indicator_type='disclosed',
            user_override=YIELD_7D_SOURCE_COMPOUND,
        )
        self.assertEqual(source, YIELD_7D_SOURCE_COMPOUND)

    def test_user_override_disclosed(self):
        """正常：用户覆盖为disclosed"""
        source = resolve_yield_7d_source(
            indicator_type='calculated',
            user_override=YIELD_7D_SOURCE_DISCLOSED,
        )
        self.assertEqual(source, YIELD_7D_SOURCE_DISCLOSED)

    def test_invalid_override_raises(self):
        """边界：无效的user_override抛出ValueError"""
        with self.assertRaises(ValueError):
            resolve_yield_7d_source(user_override='invalid')


class TestYieldConfirmationTrigger(unittest.TestCase):
    """测试7日年化收益率强制确认触发"""

    def test_trigger_when_yield_field_present(self):
        """核心：包含7日年化字段时触发"""
        self.assertTrue(should_trigger_yield_confirmation(['近7日年化收益率（%）']))
        self.assertTrue(should_trigger_yield_confirmation(['近7日年化收益率']))
        self.assertTrue(should_trigger_yield_confirmation(['yield_7d']))

    def test_no_trigger_when_absent(self):
        """正常：不含7日年化字段时不触发"""
        self.assertFalse(should_trigger_yield_confirmation(['单位净值', '累计净值']))
        self.assertFalse(should_trigger_yield_confirmation([]))

    def test_trigger_with_mixed_fields(self):
        """正常：混合字段中含7日年化时触发"""
        fields = ['产品ID', '单位净值', '近7日年化收益率（%）', '万份收益']
        self.assertTrue(should_trigger_yield_confirmation(fields))


class TestExcludeAndOrderFields(unittest.TestCase):
    """测试字段排除与排序"""

    def test_exclude_net_worth_fields(self):
        """正常：排除净值字段"""
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '最新单位净值': [1.05],
            '最新累计净值': [1.10],
            '最新万份收益': [0.5],
        })
        result = exclude_net_worth_fields(df)
        self.assertNotIn('最新单位净值', result.columns)
        self.assertNotIn('最新累计净值', result.columns)
        self.assertIn('最新万份收益', result.columns)

    def test_exclude_no_change_when_absent(self):
        """边界：净值字段不存在时不报错"""
        df = pd.DataFrame({'产品ID': ['P001']})
        result = exclude_net_worth_fields(df)
        self.assertEqual(list(result.columns), ['产品ID'])

    def test_order_fields_default(self):
        """正常：默认字段顺序"""
        df = pd.DataFrame({
            '近7日年化收益率（%）': [3.5],
            '产品ID': ['P001'],
            '最新万份收益': [0.5],
            '万份收益统计日期': ['2026-07-17'],
        })
        result = order_cash_mgmt_fields(df)
        cols = list(result.columns)
        self.assertLess(cols.index('产品ID'), cols.index('万份收益统计日期'))
        self.assertLess(cols.index('万份收益统计日期'), cols.index('最新万份收益'))
        self.assertLess(cols.index('最新万份收益'), cols.index('近7日年化收益率（%）'))

    def test_order_fields_custom(self):
        """正常：自定义字段顺序"""
        df = pd.DataFrame({'产品ID': ['P001'], '最新万份收益': [0.5]})
        result = order_cash_mgmt_fields(df, custom_order=['最新万份收益', '产品ID'])
        self.assertEqual(list(result.columns)[:2], ['最新万份收益', '产品ID'])

    def test_order_extra_fields_appended(self):
        """边界：额外字段追加在最后"""
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '额外字段': ['extra'],
        })
        result = order_cash_mgmt_fields(df)
        self.assertEqual(list(result.columns)[-1], '额外字段')


class TestConstants(unittest.TestCase):
    """测试常量定义"""

    def test_investment_type(self):
        """验证：现金管理类投资性质代码"""
        self.assertEqual(CASH_MGMT_INVESTMENT_TYPE, 5)

    def test_yield_sources(self):
        """验证：数据源常量"""
        self.assertEqual(YIELD_7D_SOURCE_DISCLOSED, 'disclosed')
        self.assertEqual(YIELD_7D_SOURCE_COMPOUND, 'compound')

    def test_min_holding_period(self):
        """验证：最短持有期限校验值"""
        self.assertEqual(CASH_MGMT_MIN_HOLDING_PERIOD, 1)

    def test_exclude_fields(self):
        """验证：排除字段集合"""
        self.assertIn('最新单位净值', NET_WORTH_EXCLUDE_FIELDS)
        self.assertIn('最新累计净值', NET_WORTH_EXCLUDE_FIELDS)

    def test_export_fields_count(self):
        """验证：导出字段总数 = 21基础 + 4专属 + 4存续规模 = 29"""
        self.assertEqual(len(CASH_MGMT_EXPORT_FIELDS), 29)

    def test_export_fields_order(self):
        """验证：专属字段顺序"""
        cash_start = CASH_MGMT_EXPORT_FIELDS.index('万份收益统计日期')
        order = CASH_MGMT_EXPORT_FIELDS[cash_start:]
        expected = [
            '万份收益统计日期', '最新万份收益',
            '收益率统计日期', '近7日年化收益率（%）',
            '存续规模统计日期', '存续规模（万元）',
            '人民币计价规模（万元）', '存续规模来源',
        ]
        self.assertEqual(order, expected)


class TestHasCashData(unittest.TestCase):
    """测试现金管理类"有数据"判据（万份收益 / 7日年化 / 净值 任一，v1.1）"""

    def test_nav_only(self):
        self.assertTrue(has_cash_data({'net_worth': 1.0}))

    def test_revenue_only(self):
        """净值为空但万份收益有值 → 有数据"""
        self.assertTrue(has_cash_data({'net_worth': None, 'revenue_per_10k_share': 0.5123}))

    def test_yield_only(self):
        self.assertTrue(has_cash_data({'net_worth': np.nan, 'yield_7d': 1.23}))

    def test_compound_only(self):
        self.assertTrue(has_cash_data({'seven_day_annualized_compound_return': 1.5}))

    def test_all_empty(self):
        self.assertFalse(has_cash_data(
            {'net_worth': None, 'revenue_per_10k_share': np.nan, 'yield_7d': ''}))

    def test_zero_is_data(self):
        """0 视为有值（非空）"""
        self.assertTrue(has_cash_data({'revenue_per_10k_share': 0}))

    def test_cn_fields(self):
        self.assertTrue(has_cash_data({'最新万份收益': 0.5}, cn_fields=True))
        self.assertFalse(has_cash_data(
            {'最新单位净值': None, '近7日年化收益率（%）': None}, cn_fields=True))

    def test_series_row(self):
        row = pd.Series({'net_worth': None, 'yield_7d': 1.1})
        self.assertTrue(has_cash_data(row))

    def test_constants_exposed(self):
        self.assertIn('net_worth', CASH_DATA_FIELDS)
        self.assertIn('最新万份收益', CASH_DATA_CN_FIELDS)


if __name__ == '__main__':
    unittest.main(verbosity=2)
