#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v2.0 底层资产主题单元测试"""
import importlib.util
import sys
import os
import unittest
from datetime import datetime, timedelta

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_ASSET_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_ASSET_DIR)
_KB_PATH_FILE = os.path.join(_SCRIPT_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_LOCAL_MODULE_FILES = {
    'export_underlying_asset_v2': ('scripts', 'export_underlying_asset_v2.py'),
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


export_underlying_asset_v2 = _load_local_module('export_underlying_asset_v2')

import export_confirmation as ec
import check_rules
from check_rules.base_rule import CheckContext


class TestAssetConfirmFunctions(unittest.TestCase):
    """v2.0 双重强制确认机制测试"""

    def test_constants_defined(self):
        """导出类型和投资类型常量已定义"""
        self.assertEqual(ec.ASSET_EXPORT_PROP, 'prop')
        self.assertEqual(ec.ASSET_EXPORT_TOP10, 'top10')
        self.assertEqual(ec.ASSET_EXPORT_BOTH, 'both')
        self.assertEqual(ec.ASSET_INVEST_DIRECT, 'direct')
        self.assertEqual(ec.ASSET_INVEST_PENETRATING, 'penetrating')
        self.assertEqual(ec.ASSET_INVEST_BOTH, 'both')

    def test_resolve_asset_tables(self):
        """resolve_asset_tables 路由矩阵正确性"""
        # 分布 × 直接
        tables = ec.resolve_asset_tables('prop', 'direct')
        self.assertEqual(tables, ['lh_dc_wealth_asset_direct_prop'])

        # 分布 × 间接
        tables = ec.resolve_asset_tables('prop', 'penetrating')
        self.assertEqual(tables, ['lh_dc_wealth_asset_penetrating_prop'])

        # 分布 × 都包含
        tables = ec.resolve_asset_tables('prop', 'both')
        self.assertEqual(tables, [
            'lh_dc_wealth_asset_direct_prop',
            'lh_dc_wealth_asset_penetrating_prop',
        ])

        # 前十大 × 直接
        tables = ec.resolve_asset_tables('top10', 'direct')
        self.assertEqual(tables, ['lh_dc_wealth_asset_direct_details'])

        # 前十大 × 间接
        tables = ec.resolve_asset_tables('top10', 'penetrating')
        self.assertEqual(tables, ['lh_dc_wealth_asset_details'])

        # 前十大 × 都包含
        tables = ec.resolve_asset_tables('top10', 'both')
        self.assertEqual(tables, [
            'lh_dc_wealth_asset_direct_details',
            'lh_dc_wealth_asset_details',
        ])

        # 两者都 × 直接
        tables = ec.resolve_asset_tables('both', 'direct')
        self.assertEqual(tables, [
            'lh_dc_wealth_asset_direct_prop',
            'lh_dc_wealth_asset_direct_details',
        ])

        # 两者都 × 都包含（4 张表）
        tables = ec.resolve_asset_tables('both', 'both')
        self.assertEqual(tables, [
            'lh_dc_wealth_asset_direct_prop',
            'lh_dc_wealth_asset_penetrating_prop',
            'lh_dc_wealth_asset_direct_details',
            'lh_dc_wealth_asset_details',
        ])

    def test_get_asset_default_config(self):
        """默认配置函数正确性"""
        config = ec.get_asset_default_config()
        self.assertEqual(config['asset_export_type'], 'both')
        self.assertEqual(config['asset_invest_type'], 'both')
        self.assertEqual(len(config['asset_tables']), 4)

        # 自定义参数
        config = ec.get_asset_default_config(
            export_type='prop',
            invest_type='direct',
            target_date='2026-06-30',
        )
        self.assertEqual(config['asset_export_type'], 'prop')
        self.assertEqual(config['asset_invest_type'], 'direct')
        self.assertEqual(config['asset_tables'], ['lh_dc_wealth_asset_direct_prop'])
        self.assertEqual(config['target_date'], '2026-06-30')


class TestAssetDateValidation(unittest.TestCase):
    """v2.0 未来日期拦截测试"""

    def test_validate_today(self):
        """今天的日期应通过"""
        today = datetime.now().strftime('%Y-%m-%d')
        self.assertTrue(ec.validate_asset_date_not_future(today))

    def test_validate_past_date(self):
        """过去日期应通过"""
        past = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        self.assertTrue(ec.validate_asset_date_not_future(past))

    def test_validate_future_date(self):
        """未来日期应被拦截"""
        future = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
        self.assertFalse(ec.validate_asset_date_not_future(future))

    def test_validate_far_future_date(self):
        """远期未来日期应被拦截"""
        future = (datetime.now() + timedelta(days=365)).strftime('%Y-%m-%d')
        self.assertFalse(ec.validate_asset_date_not_future(future))

    def test_validate_invalid_format(self):
        """无效格式应被拦截"""
        self.assertFalse(ec.validate_asset_date_not_future('invalid-date'))
        self.assertFalse(ec.validate_asset_date_not_future('2026/07/25'))


class TestAssetFieldConversion(unittest.TestCase):
    """v2.0 字段转换与空值填充测试"""

    def test_fill_classify_with_dash(self):
        """资产分类空值 → --"""
        import pandas as pd
        from export_underlying_asset_v2 import fill_classify_with_dash

        df = pd.DataFrame({
            '一级资产分类': ['股票', None, '', 0, '债券'],
            '二级资产分类': ['A股', '', None, '0', '国债'],
        })
        df = fill_classify_with_dash(df)
        # 空值、''、0 都应变为 --
        self.assertEqual(df['一级资产分类'].iloc[1], '--')
        self.assertEqual(df['一级资产分类'].iloc[2], '--')
        self.assertEqual(df['一级资产分类'].iloc[3], '--')
        self.assertEqual(df['一级资产分类'].iloc[0], '股票')
        self.assertEqual(df['一级资产分类'].iloc[4], '债券')

    def test_convert_amount_to_wan(self):
        """金额单位：元 → 万元"""
        import pandas as pd
        from export_underlying_asset_v2 import convert_amount_to_wan

        df = pd.DataFrame({
            'amount': [10000.0, 100000.0, 1234567.89],
        })
        df = convert_amount_to_wan(df, 'amount', 'amount_wan')
        self.assertEqual(df['amount_wan'].iloc[0], 1.0)        # 10000 / 10000
        self.assertEqual(df['amount_wan'].iloc[1], 10.0)       # 100000 / 10000
        self.assertEqual(df['amount_wan'].iloc[2], 123.4568)   # 1234567.89 / 10000


class TestAssetCheckRules(unittest.TestCase):
    """v2.0 检查规则测试"""

    def test_R040_registered(self):
        """R040 底层资产日期未来值检查已注册"""
        rule = check_rules.get_rule('R040')
        self.assertIsNotNone(rule)
        self.assertEqual(rule['severity'], 'critical')

    def test_R040_future_date_caught(self):
        """R040 拦截未来日期"""
        import pandas as pd
        rule = check_rules.get_rule('R040')
        future = (datetime.now() + timedelta(days=10)).strftime('%Y-%m-%d')
        df = pd.DataFrame({'底层资产统计日期': [future]})
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)
        self.assertIn('未来日期', result.anomalies[0].anomaly_reason)

    def test_R040_past_date_passes(self):
        """R040 通过历史日期"""
        import pandas as pd
        rule = check_rules.get_rule('R040')
        past = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        df = pd.DataFrame({'底层资产统计日期': [past]})
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 0)

    def test_R041_registered(self):
        """R041 资产分类空值检查已注册"""
        rule = check_rules.get_rule('R041')
        self.assertIsNotNone(rule)
        self.assertEqual(rule['severity'], 'medium')

    def test_R041_empty_caught(self):
        """R041 拦截空值"""
        import pandas as pd
        rule = check_rules.get_rule('R041')
        df = pd.DataFrame({'一级资产分类': ['股票', None, '债券']})
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)

    def test_R042_registered(self):
        """R042 成本市值合理性已注册"""
        rule = check_rules.get_rule('R042')
        self.assertIsNotNone(rule)

    def test_R042_negative_caught(self):
        """R042 拦截负数"""
        import pandas as pd
        rule = check_rules.get_rule('R042')
        df = pd.DataFrame({'底层资产成本（万元）': [100.0, -50.0, 200.0]})
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)

    def test_R043_registered(self):
        """R043 占比合理性已注册"""
        rule = check_rules.get_rule('R043')
        self.assertIsNotNone(rule)
        self.assertEqual(rule['severity'], 'critical')

    def test_R043_out_of_range_caught(self):
        """R043 拦截超出 [0, 100] 的占比（v2.1.21：仅检查资产总值占比）"""
        import pandas as pd
        rule = check_rules.get_rule('R043')
        df = pd.DataFrame({
            '底层资产的资产总值占比（%）': [20.0, 50.0, 150.0, -10.0],
        })
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 2)  # 150 和 -10

    def test_R043_valid_range_passes(self):
        """R043 通过合理范围的占比（v2.1.21：仅检查资产总值占比）"""
        import pandas as pd
        rule = check_rules.get_rule('R043')
        df = pd.DataFrame({
            '底层资产分类的资产总值占比（%）': [0.0, 25.5, 50.0, 100.0],
        })
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 0)


class TestAssetFieldOrder(unittest.TestCase):
    """v2.0 字段顺序测试"""

    def test_prop_field_order(self):
        """分布表字段顺序符合规范"""
        from export_underlying_asset_v2 import PROP_FIELD_ORDER

        # 关键字段检查
        self.assertIn('底层资产统计日期', PROP_FIELD_ORDER)
        self.assertIn('底层资产序号', PROP_FIELD_ORDER)
        self.assertIn('一级资产分类', PROP_FIELD_ORDER)
        self.assertIn('二级资产分类', PROP_FIELD_ORDER)
        self.assertIn('三级资产分类', PROP_FIELD_ORDER)
        self.assertIn('四级资产分类', PROP_FIELD_ORDER)
        self.assertIn('底层资产分类（原始值）', PROP_FIELD_ORDER)
        self.assertIn('底层资产分类金额（万元）', PROP_FIELD_ORDER)
        self.assertIn('底层资产分类的资产净值占比（%）', PROP_FIELD_ORDER)
        self.assertIn('底层资产分类的资产总值占比（%）', PROP_FIELD_ORDER)

        # 顺序检查
        idx = PROP_FIELD_ORDER.index('一级资产分类')
        idx2 = PROP_FIELD_ORDER.index('二级资产分类')
        idx3 = PROP_FIELD_ORDER.index('三级资产分类')
        idx4 = PROP_FIELD_ORDER.index('四级资产分类')
        self.assertLess(idx, idx2)
        self.assertLess(idx2, idx3)
        self.assertLess(idx3, idx4)

    def test_top10_field_order(self):
        """前十大表字段顺序符合规范"""
        from export_underlying_asset_v2 import TOP10_FIELD_ORDER

        # 关键字段检查
        self.assertIn('底层资产统计日期', TOP10_FIELD_ORDER)
        self.assertIn('底层资产序号', TOP10_FIELD_ORDER)
        self.assertIn('资产代码', TOP10_FIELD_ORDER)
        self.assertIn('底层资产名称', TOP10_FIELD_ORDER)
        self.assertIn('底层资产全称', TOP10_FIELD_ORDER)
        self.assertIn('底层资产成本（万元）', TOP10_FIELD_ORDER)
        self.assertIn('底层资产市值（万元）', TOP10_FIELD_ORDER)
        self.assertIn('底层资产的资产净值占比（%）', TOP10_FIELD_ORDER)
        self.assertIn('底层资产的资产总值占比（%）', TOP10_FIELD_ORDER)
        self.assertIn('资产识别码', TOP10_FIELD_ORDER)


if __name__ == '__main__':
    unittest.main()
