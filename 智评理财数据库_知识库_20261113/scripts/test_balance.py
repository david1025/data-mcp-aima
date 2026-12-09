#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v2.1.6 存续规模主题单元测试"""
import sys
import os
import importlib.util
import types
import unittest
from datetime import datetime, timedelta

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_ASSET_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_ASSET_DIR)
_PROJECT_ROOT = _KB_ROOT  # 兼容变量（C-001 契约测试引用）
EXPORT_BALANCE_FILE = os.path.join(_ASSET_DIR, 'export_balance.py')
_KB_PATH_FILE = os.path.join(_SCRIPT_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_LOCAL_MODULE_FILES = {
    'export_balance': ('scripts', 'export_balance.py'),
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


export_balance = _load_local_module('export_balance')

import export_confirmation as ec
import check_rules
from check_rules.base_rule import CheckContext


class TestBalanceConstants(unittest.TestCase):
    """存续规模常量测试"""

    def test_dimension_constants(self):
        """产品维度常量"""
        self.assertEqual(ec.BALANCE_DIM_PRODUCT, 'product')
        self.assertEqual(ec.BALANCE_DIM_SUB, 'sub')
        self.assertEqual(ec.BALANCE_DIM_CUSTOM, 'custom')

    def test_caliber_constants(self):
        """规模口径常量"""
        self.assertEqual(ec.BALANCE_CALIBER_DISCLOSURE, 'disclosure')
        self.assertEqual(ec.BALANCE_CALIBER_ESTIMATED, 'estimated')
        self.assertEqual(ec.BALANCE_CALIBER_CUSTOM, 'custom')

    def test_stats_mode_constants(self):
        """统计方式常量"""
        self.assertEqual(ec.BALANCE_STATS_POINT, 'point')
        self.assertEqual(ec.BALANCE_STATS_INTERVAL, 'interval')

    def test_trace_range_constants(self):
        """追溯范围常量"""
        self.assertEqual(ec.BALANCE_TRACE_EARLIEST, 'earliest')
        self.assertEqual(ec.BALANCE_TRACE_YEAR, 'year')
        self.assertEqual(ec.BALANCE_TRACE_PERIOD, 'period')
        self.assertEqual(ec.BALANCE_TRACE_CUSTOM, 'custom')

    def test_source_dicts(self):
        """asset_amount_source 字典"""
        # 母产品字典（8 值：source=4=全部子产品之和）
        self.assertEqual(ec.PRODUCT_BALANCE_SOURCE_DICT[1], '季度报告')
        self.assertEqual(ec.PRODUCT_BALANCE_SOURCE_DICT[4], '全部子产品之和')
        self.assertEqual(ec.PRODUCT_BALANCE_SOURCE_DICT[8], '成立公告')
        self.assertEqual(len(ec.PRODUCT_BALANCE_SOURCE_DICT), 8)
        # 子产品字典（5 值独立字典，v2.3.1：source=3=采集数据 / source=4=成立公告 / source=5=测算数据）
        self.assertEqual(ec.SUB_BALANCE_SOURCE_DICT[1], '季度报告')
        self.assertEqual(ec.SUB_BALANCE_SOURCE_DICT[3], '采集数据')
        self.assertEqual(ec.SUB_BALANCE_SOURCE_DICT[4], '成立公告')
        self.assertEqual(ec.SUB_BALANCE_SOURCE_DICT[5], '测算数据')
        self.assertEqual(len(ec.SUB_BALANCE_SOURCE_DICT), 5)


class TestBalanceTableAndSourceFilter(unittest.TestCase):
    """维度×口径组合 → 数据表 + source 过滤（v2.1.6 强制）"""

    def test_product_disclosure(self):
        """母产品 + 公告披露"""
        table, source = ec.get_balance_table_and_source_filter(
            ec.BALANCE_DIM_PRODUCT, ec.BALANCE_CALIBER_DISCLOSURE)
        self.assertEqual(table, 'lh_dc_wealth_product_balance_{year}')
        self.assertEqual(source, 'IN (1, 8)')

    def test_product_estimated(self):
        """母产品 + 测算"""
        table, source = ec.get_balance_table_and_source_filter(
            ec.BALANCE_DIM_PRODUCT, ec.BALANCE_CALIBER_ESTIMATED)
        self.assertEqual(table, 'lh_dc_wealth_product_balance_{year}')
        self.assertEqual(source, '!= 6')

    def test_sub_disclosure(self):
        """子产品 + 公告披露（v2.3.1：source=4=成立公告，披露口径 IN (1, 4)）"""
        table, source = ec.get_balance_table_and_source_filter(
            ec.BALANCE_DIM_SUB, ec.BALANCE_CALIBER_DISCLOSURE)
        self.assertEqual(table, 'lh_dc_wealth_product_sub_balance_{year}')
        self.assertEqual(source, 'IN (1, 4)')

    def test_sub_estimated(self):
        """子产品 + 测算"""
        table, source = ec.get_balance_table_and_source_filter(
            ec.BALANCE_DIM_SUB, ec.BALANCE_CALIBER_ESTIMATED)
        self.assertEqual(table, 'lh_dc_wealth_product_sub_balance_{year}')
        self.assertEqual(source, '!= 6')

    def test_custom(self):
        """用户自行输入"""
        table, source = ec.get_balance_table_and_source_filter(
            ec.BALANCE_DIM_CUSTOM, ec.BALANCE_CALIBER_CUSTOM)
        self.assertEqual(table, 'lh_dc_wealth_product_sub_balance_{year}')


class TestBalanceDefaultConfig(unittest.TestCase):
    """存续规模默认配置测试"""

    def test_get_default_config(self):
        """默认配置"""
        config = ec.get_balance_default_config()
        self.assertEqual(config['balance_dimension'], 'sub')
        self.assertEqual(config['balance_caliber'], 'disclosure')
        self.assertEqual(config['balance_stats_mode'], 'point')
        self.assertEqual(config['balance_trace_range'], 'earliest')

    def test_get_default_config_with_table(self):
        """默认配置自动设置表名 + source 过滤"""
        config = ec.get_balance_default_config()
        self.assertIn('balance_table_template', config)
        self.assertIn('balance_source_filter', config)
        self.assertEqual(config['balance_table_template'], 'lh_dc_wealth_product_sub_balance_{year}')
        self.assertEqual(config['balance_source_filter'], 'IN (1, 4)')

    def test_get_default_config_product(self):
        """母产品维度默认配置"""
        config = ec.get_balance_default_config(
            dimension=ec.BALANCE_DIM_PRODUCT,
            caliber=ec.BALANCE_CALIBER_ESTIMATED,
        )
        self.assertEqual(config['balance_table_template'], 'lh_dc_wealth_product_balance_{year}')
        self.assertEqual(config['balance_source_filter'], '!= 6')


class TestBalanceUnitConversion(unittest.TestCase):
    """存续规模单位转换测试"""

    def test_convert_to_wan_basic(self):
        """元 → 万元转换"""
        import pandas as pd
        df = pd.DataFrame({'asset_amount': [10000, 100000, 1234567]})
        df = ec.convert_balance_to_wan(df, 'asset_amount', '存续规模（万元）')
        self.assertEqual(df['存续规模（万元）'].iloc[0], 1.0)
        self.assertEqual(df['存续规模（万元）'].iloc[1], 10.0)
        self.assertEqual(df['存续规模（万元）'].iloc[2], 123.4567)

    def test_convert_missing_field(self):
        """字段缺失时跳过"""
        import pandas as pd
        df = pd.DataFrame({'other_field': [1, 2, 3]})
        result = ec.convert_balance_to_wan(df, 'nonexistent', '存续规模（万元）')
        self.assertNotIn('存续规模（万元）', result.columns)


class TestBalanceYearsQuery(unittest.TestCase):
    """追溯范围 → 年份表列表测试"""

    def test_earliest_trace(self):
        """追溯到最早（2019-当前年）—— v2.1.7 重构为倒序"""
        from export_balance import get_balance_years_to_query

        years = get_balance_years_to_query('2026-07-11', ec.BALANCE_TRACE_EARLIEST)
        # 倒序：从当前年倒序到 2019
        self.assertEqual(years, [2026, 2025, 2024, 2023, 2022, 2021, 2020, 2019])

    def test_year_trace(self):
        """追溯到指定年份 —— v2.1.7 重构为倒序"""
        from export_balance import get_balance_years_to_query

        years = get_balance_years_to_query('2026-07-11', ec.BALANCE_TRACE_YEAR, trace_param=2023)
        # 倒序：从当前年倒序到 2023
        self.assertEqual(years, [2026, 2025, 2024, 2023])

    def test_period_trace(self):
        """追溯到指定期限 —— v2.1.7 重构为倒序"""
        from export_balance import get_balance_years_to_query

        years = get_balance_years_to_query('2026-07-11', ec.BALANCE_TRACE_PERIOD, trace_param=3)
        # 倒序：从当前年倒序 3 年
        self.assertEqual(years, [2026, 2025, 2024])

    def test_period_trace_with_earliest_floor(self):
        """追溯期限不超过 2019 —— v2.1.7 重构为倒序（带 start_year 下限）"""
        from export_balance import get_balance_years_to_query

        years = get_balance_years_to_query('2026-07-11', ec.BALANCE_TRACE_PERIOD, trace_param=10)
        # 倒序：限制最低年份为 2019（防止追溯超出数据库范围）
        self.assertEqual(years[-1], 2019)
        self.assertEqual(years[0], 2026)
        self.assertEqual(len(years), 8)  # 2019~2026 共 8 年


class TestBalanceFieldOrder(unittest.TestCase):
    """字段顺序测试（v2.1.6 规范）"""

    def test_product_field_order(self):
        """母产品维度字段顺序"""
        from export_balance import get_field_order

        order = get_field_order(ec.BALANCE_DIM_PRODUCT)
        # 基础信息
        self.assertIn('产品ID', order)
        self.assertIn('登记编码', order)
        # v2.3：母产品维度必须含"子产品ID"，且紧跟"产品ID"之后（与子产品维度顺序对齐）
        self.assertIn('子产品ID', order)
        self.assertLess(order.index('产品ID'), order.index('子产品ID'))
        self.assertLess(order.index('子产品ID'), order.index('登记编码'))
        # 存续规模字段
        self.assertIn('存续规模统计日期', order)
        self.assertIn('存续规模（万元）', order)
        self.assertIn('人民币计价规模（万元）', order)
        self.assertIn('存续规模来源', order)

    def test_sub_field_order(self):
        """子产品维度字段顺序"""
        from export_balance import get_field_order

        order = get_field_order(ec.BALANCE_DIM_SUB)
        self.assertIn('子产品ID', order)
        self.assertIn('存续规模（万元）', order)
        self.assertIn('存续规模来源', order)

    def test_mixed_field_order(self):
        """混合维度字段顺序"""
        from export_balance import get_field_order

        order = get_field_order(ec.BALANCE_DIM_SUB, is_mixed=True)
        # 混合维度使用 4 字段命名
        self.assertIn('母产品存续规模统计日期', order)
        self.assertIn('母产品存续规模（万元）', order)
        self.assertIn('母产品人民币计价规模（万元）', order)
        self.assertIn('母产品存续规模来源', order)
        self.assertIn('子产品存续规模统计日期', order)
        self.assertIn('子产品存续规模（万元）', order)
        self.assertIn('子产品人民币计价规模（万元）', order)
        self.assertIn('子产品存续规模来源', order)


class TestBalanceCheckRules(unittest.TestCase):
    """存续规模检查规则测试"""

    def test_R057_registered(self):
        """R057 asset_amount_source 完整性已注册"""
        rule = check_rules.get_rule('R057')
        self.assertIsNotNone(rule)
        self.assertEqual(rule['severity'], 'critical')

    def test_R057_missing_field_caught(self):
        """R057 拦截字段缺失"""
        import pandas as pd
        rule = check_rules.get_rule('R057')
        df = pd.DataFrame({'其他字段': [1, 2, 3]})
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertFalse(result.passed)

    def test_R057_empty_field_caught(self):
        """R057 拦截空值"""
        import pandas as pd
        rule = check_rules.get_rule('R057')
        df = pd.DataFrame({'asset_amount_source': [1, None, 3]})
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)

    def test_R058_registered(self):
        """R058 单位转换正确性已注册"""
        rule = check_rules.get_rule('R058')
        self.assertIsNotNone(rule)
        self.assertEqual(rule['severity'], 'medium')

    def test_R058_correct_conversion(self):
        """R058 通过正确转换"""
        import pandas as pd
        rule = check_rules.get_rule('R058')
        df = pd.DataFrame({
            '存续规模（万元）': [1.0, 10.0, 100.0],
            'asset_amount': [10000.0, 100000.0, 1000000.0],
        })
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 0)

    def test_R058_incorrect_conversion_caught(self):
        """R058 拦截错误转换"""
        import pandas as pd
        rule = check_rules.get_rule('R058')
        df = pd.DataFrame({
            '存续规模（万元）': [10.0, 20.0],  # 错误：10000 元 ≠ 10 万元
            'asset_amount': [10000.0, 10000.0],
        })
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 2)

    def test_R059_registered(self):
        """R059 存续规模合理性已注册"""
        rule = check_rules.get_rule('R059')
        self.assertIsNotNone(rule)

    def test_R059_negative_caught(self):
        """R059 拦截负数"""
        import pandas as pd
        rule = check_rules.get_rule('R059')
        df = pd.DataFrame({'存续规模（万元）': [100.0, -50.0, 200.0]})
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)

    def test_R060_registered(self):
        """R060 维度×口径组合正确性已注册"""
        rule = check_rules.get_rule('R060')
        self.assertIsNotNone(rule)

    def test_R060_product_disclosure_correct(self):
        """R060 母产品+公告披露：source IN (1, 8)"""
        import pandas as pd
        rule = check_rules.get_rule('R060')
        df = pd.DataFrame({'asset_amount_source': [1, 8, 2]})  # 2 不符合
        ctx = {'dimension': 'product', 'caliber': 'disclosure'}
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)

    def test_R060_sub_disclosure_correct(self):
        """R060 子产品+公告披露：source IN (1, 4)"""
        import pandas as pd
        rule = check_rules.get_rule('R060')
        df = pd.DataFrame({'asset_amount_source': [1, 4, 2]})
        ctx = {'dimension': 'sub', 'caliber': 'disclosure'}
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)

    def test_R060_product_estimated_excludes_6(self):
        """R060 母产品+测算：source != 6"""
        import pandas as pd
        rule = check_rules.get_rule('R060')
        df = pd.DataFrame({'asset_amount_source': [1, 6, 5]})
        ctx = {'dimension': 'product', 'caliber': 'estimated'}
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)

    def test_R061_registered(self):
        """R061 测算结果提示已注册"""
        rule = check_rules.get_rule('R061')
        self.assertIsNotNone(rule)
        self.assertEqual(rule['severity'], 'minor')


class TestBalanceEstimatedReminder(unittest.TestCase):
    """测算结果提示测试"""

    def test_estimated_reminder_text(self):
        """测算提示文本"""
        from export_balance import ESTIMATED_REMINDER

        self.assertIn('联信智评测算结果', ESTIMATED_REMINDER)
        self.assertIn('存在差异', ESTIMATED_REMINDER)


class TestBalanceSurvivalFilterV22(unittest.TestCase):
    """存续模式过滤测试（v2.2 新增，问题 9/10 修复）"""

    def test_point_default_filter(self):
        """point 模式：成立 <= 目标日期 AND (到期为空 OR > 目标日期) AND != 募集失败"""
        from export_balance import build_balance_survival_filter

        cond = build_balance_survival_filter('point', '2026-03-31')
        self.assertIn("s.actual_start_date <= '2026-03-31'", cond)
        self.assertIn("s.actual_end_date IS NULL OR s.actual_end_date > '2026-03-31'", cond)
        self.assertIn('actual_raising_statement != 5', cond)
        self.assertTrue(cond.lstrip().startswith('AND'))

    def test_no_filter_empty(self):
        """no_filter 模式：无过滤条件"""
        from export_balance import build_balance_survival_filter

        cond = build_balance_survival_filter('no_filter', '2026-03-31')
        self.assertEqual(cond, '')

    def test_range_filter_uses_dates(self):
        """range 模式：成立 <= B AND (到期为空 OR > A) AND != 募集失败"""
        from export_balance import build_balance_survival_filter

        cond = build_balance_survival_filter('range', '2026-03-31',
                                             start_date='2026-01-01', end_date='2026-03-31')
        self.assertIn("s.actual_start_date <= '2026-03-31'", cond)
        self.assertIn("s.actual_end_date IS NULL OR s.actual_end_date > '2026-01-01'", cond)
        self.assertIn('actual_raising_statement != 5', cond)

    def test_no_date_founded_only_excludes_failed(self):
        """no_date_founded 模式：仅 != 募集失败"""
        from export_balance import build_balance_survival_filter

        cond = build_balance_survival_filter('no_date_founded', '2026-03-31')
        self.assertIn('actual_raising_statement != 5', cond)
        self.assertNotIn('actual_start_date', cond)

    def test_new_issue_uses_range(self):
        """new_issue 模式：成立日期属于 [A, B]"""
        from export_balance import build_balance_survival_filter

        cond = build_balance_survival_filter('new_issue', '2026-03-31',
                                             start_date='2026-03-01', end_date='2026-03-31')
        self.assertIn("s.actual_start_date >= '2026-03-01'", cond)
        self.assertIn("s.actual_start_date <= '2026-03-31'", cond)


class TestBalanceRenameMapV22(unittest.TestCase):
    """字段映射测试（v2.2 新增，问题 3/8 修复）"""

    def test_sub_product_name_maps_to_chinese_name(self):
        """子产品名称统一使用 sub_product_name（规范§4）"""
        import pandas as pd
        from export_balance import rename_balance_fields

        df = pd.DataFrame({
            'sub_id': ['s1'],
            'sub_name': ['A份额（个人客户）'],
            'sub_product_name': ['产品基础名称'],
        })
        result = rename_balance_fields(df)
        self.assertEqual(result['子产品名称'].iloc[0], '产品基础名称')
        # sub_name 不再映射为"子产品名称"（映射为"份额名称"）
        self.assertIn('份额名称', result.columns)
        self.assertNotIn('分份额产品名称', result.columns)

    def test_sub_product_name_not_in_redundant_drop(self):
        """sub_product_name 不得被冗余清理删除（规范§4）"""
        import inspect
        from export_balance import export_balance as _eb

        src = inspect.getsource(_eb)
        # 冗余清理清单中 sub_name 替换为应清理项，而 sub_product_name 保留
        self.assertIn("'sub_name', 'product_start_date', 'product_end_date'", src)
        self.assertNotIn("'sub_product_name', 'product_start_date', 'product_end_date'", src)


class TestBalanceMainFlagV22(unittest.TestCase):
    """子产品主标识测试（v2.2 新增，问题 4/3 修复）"""

    def test_rename_map_keeps_main_flag(self):
        """子产品主标识映射保留"""
        import pandas as pd
        from export_balance import rename_balance_fields

        df = pd.DataFrame({'sub_id': ['s1'], 'main_flag': [1]})
        result = rename_balance_fields(df)
        self.assertIn('子产品主标识', result.columns)

    def test_boolean_conversion_source_uses_yes_no(self):
        """布尔转换应使用 是/否 而非 主/副（规范§7）"""
        import inspect
        from export_balance import export_balance as _eb

        src = inspect.getsource(_eb)
        self.assertIn("{1: '是', 0: '否'}", src)
        self.assertNotIn("{1: '主', 0: '副'}", src)


class TestBalanceIntegration(unittest.TestCase):
    """集成测试"""

    def test_full_workflow(self):
        """完整工作流"""
        # 1. 默认配置
        config = ec.get_balance_default_config()
        self.assertEqual(config['balance_dimension'], 'sub')

        # 2. 表名 + source 过滤
        table, source = ec.get_balance_table_and_source_filter(
            config['balance_dimension'], config['balance_caliber'])
        self.assertIn('balance', table)

        # 3. 字段顺序
        from export_balance import get_field_order
        order = get_field_order(config['balance_dimension'])
        self.assertIn('存续规模（万元）', order)


# ============================================================
# v2.1.6 异常处理新增测试
# ============================================================

class TestBalancePriorityConstants(unittest.TestCase):
    """优先级常量测试（v2.1.6 新增）"""

    def test_product_priority_order(self):
        """母产品优先级：7 → 1 → 8 → 2 → 3 → 4 → 5"""
        from export_balance import PRODUCT_BALANCE_PRIORITY_ORDER
        self.assertEqual(PRODUCT_BALANCE_PRIORITY_ORDER, [7, 1, 8, 2, 3, 4, 5])

    def test_sub_priority_order(self):
        """子产品优先级：1 → 4 → 3 → 2 → 5"""
        from export_balance import SUB_BALANCE_PRIORITY_ORDER
        self.assertEqual(SUB_BALANCE_PRIORITY_ORDER, [1, 4, 3, 2, 5])

    def test_product_priority_order_excludes_6(self):
        """母产品优先级不包含 6（部分子产品之和）"""
        from export_balance import PRODUCT_BALANCE_PRIORITY_ORDER
        self.assertNotIn(6, PRODUCT_BALANCE_PRIORITY_ORDER)


class TestBalanceNoBalanceRecord(unittest.TestCase):
    """产品无规模记录处理测试（v2.1.6 9.2）"""

    def setUp(self):
        from export_balance import merge_basic_info_with_balance
        self.merge_basic_info_with_balance = merge_basic_info_with_balance

    def test_product_with_balance_kept(self):
        """产品有规模记录：基础信息正常"""
        import pandas as pd
        df_basic = pd.DataFrame({
            '产品ID': [1, 2, 3],
            '登记编码': ['A001', 'A002', 'A003'],
            '母产品名称': ['产品1', '产品2', '产品3'],
        })
        df_balance = pd.DataFrame({
            '登记编码': ['A001', 'A002'],
            '存续规模（万元）': [100.0, 200.0],
            '人民币计价规模（万元）': [100.0, 200.0],
        })
        result = self.merge_basic_info_with_balance(df_basic, df_balance)
        # 所有产品都应保留
        self.assertEqual(len(result), 3)
        # A003 没有规模记录，应为 NULL
        a003_row = result[result['登记编码'] == 'A003'].iloc[0]
        self.assertIn('存续规模（万元）', result.columns)
        # A001 保留规模
        a001_row = result[result['登记编码'] == 'A001'].iloc[0]
        self.assertEqual(a001_row['存续规模（万元）'], 100.0)

    def test_product_no_balance_all_null(self):
        """所有产品无规模记录：基础信息保留，规模字段填 NULL"""
        import pandas as pd
        df_basic = pd.DataFrame({
            '产品ID': [1, 2],
            '登记编码': ['A001', 'A002'],
            '母产品名称': ['产品1', '产品2'],
        })
        df_balance = pd.DataFrame()  # 无规模数据
        result = self.merge_basic_info_with_balance(df_basic, df_balance)
        # 所有基础信息都应保留
        self.assertEqual(len(result), 2)
        # 规模字段应存在并为 NULL
        self.assertIn('存续规模（万元）', result.columns)
        self.assertTrue(result['存续规模（万元）'].isna().all())
        self.assertIn('人民币计价规模（万元）', result.columns)
        self.assertTrue(result['人民币计价规模（万元）'].isna().all())

    def test_sub_no_balance_all_null(self):
        """子产品无规模记录：基础信息保留，规模字段填 NULL"""
        import pandas as pd
        df_basic = pd.DataFrame({
            '子产品ID': ['s1', 's2'],
            '登记编码': ['A001', 'A002'],
            '子产品名称': ['子1', '子2'],
        })
        df_balance = pd.DataFrame()
        result = self.merge_basic_info_with_balance(df_basic, df_balance)
        self.assertEqual(len(result), 2)

    def test_mixed_no_balance_all_null(self):
        """混合维度无规模记录：规模字段填 NULL"""
        import pandas as pd
        df_basic = pd.DataFrame({
            '产品ID': [1, 2],
            '子产品ID': ['s1', 's2'],
            '登记编码': ['A001', 'A002'],
        })
        df_balance = pd.DataFrame()
        result = self.merge_basic_info_with_balance(df_basic, df_balance, is_mixed=True)
        self.assertEqual(len(result), 2)
        # 混合维度字段应存在
        self.assertIn('母产品存续规模（万元）', result.columns)
        self.assertIn('子产品存续规模（万元）', result.columns)


class TestBalanceCNYAnomaly(unittest.TestCase):
    """人民币计价规模为空值处理测试（v2.1.6 9.3）"""

    def setUp(self):
        from export_balance import check_cny_balance_anomaly
        self.check_cny_balance_anomaly = check_cny_balance_anomaly

    def test_scenario_a_both_null(self):
        """场景 A：原币空且人民币计价空（不报错）"""
        import pandas as pd
        df = pd.DataFrame({
            'asset_amount': [None, 100.0, None],
            'exchanged_asset_amount': [None, 100.0, None],
        })
        result = self.check_cny_balance_anomaly(df)
        self.assertEqual(result['scenario_a_count'], 2)
        self.assertEqual(len(result['scenario_b_errors']), 0)
        self.assertEqual(result['anomalies'], 2)

    def test_scenario_b_cny_null_with_amount(self):
        """场景 B：原币不为空但人民币计价空（生成错误提示）"""
        import pandas as pd
        df = pd.DataFrame({
            'product_code': ['A001', 'A002'],
            'asset_amount': [100000.0, 200000.0],
            'exchanged_asset_amount': [None, None],
            'exchange_rate': [1.0, 1.0],
            'asset_date': ['2026-07-11', '2026-07-11'],
        })
        result = self.check_cny_balance_anomaly(df)
        self.assertEqual(result['scenario_a_count'], 0)
        self.assertEqual(len(result['scenario_b_errors']), 2)
        # 验证错误信息
        self.assertIn('【底层数据错误】', result['scenario_b_errors'][0])
        self.assertIn('A001', result['scenario_b_errors'][0])
        self.assertIn('2026-07-11', result['scenario_b_errors'][0])

    def test_scenario_b_error_message_format(self):
        """场景 B 错误信息包含所有必需字段"""
        import pandas as pd
        df = pd.DataFrame({
            'product_code': ['A001'],
            'asset_amount': [100000.0],
            'exchanged_asset_amount': [None],
            'exchange_rate': [1.0],
            'asset_date': ['2026-07-11'],
        })
        result = self.check_cny_balance_anomaly(df, source_table='lh_dc_wealth_product_balance_2026')
        error_msg = result['scenario_b_errors'][0]
        # 验证必含字段
        self.assertIn('产品ID', error_msg)
        self.assertIn('登记编码', error_msg)
        self.assertIn('balance_date', error_msg)
        self.assertIn('原币规模', error_msg)
        self.assertIn('汇率', error_msg)
        self.assertIn('lh_dc_wealth_product_balance_2026', error_msg)

    def test_mixed_scenario(self):
        """混合场景：场景 A + 场景 B 共存"""
        import pandas as pd
        df = pd.DataFrame({
            'asset_amount': [None, 100.0, 200.0, None],
            'exchanged_asset_amount': [None, 100.0, None, None],
        })
        result = self.check_cny_balance_anomaly(df)
        self.assertEqual(result['scenario_a_count'], 2)
        self.assertEqual(len(result['scenario_b_errors']), 1)
        self.assertEqual(result['anomalies'], 3)

    def test_empty_dataframe(self):
        """空 DataFrame"""
        import pandas as pd
        df = pd.DataFrame()
        result = self.check_cny_balance_anomaly(df)
        self.assertEqual(result['anomalies'], 0)


class TestBalanceSourcePriorityDedup(unittest.TestCase):
    """按 source 优先级去重测试（v2.1.6 9.4）"""

    def setUp(self):
        from export_balance import (
            deduplicate_by_source_priority,
            PRODUCT_BALANCE_PRIORITY_ORDER,
            SUB_BALANCE_PRIORITY_ORDER,
        )
        self.dedup = deduplicate_by_source_priority
        self.product_priority = PRODUCT_BALANCE_PRIORITY_ORDER
        self.sub_priority = SUB_BALANCE_PRIORITY_ORDER

    def test_product_dedup_keep_top_priority(self):
        """母产品去重：保留优先级最高记录"""
        import pandas as pd
        df = pd.DataFrame({
            'product_code': ['A001', 'A001', 'A001'],
            'asset_date': ['2026-07-11', '2026-07-11', '2026-07-11'],
            'asset_amount_source': [5, 1, 7],  # 优先级：7 最高
            'asset_amount': [100.0, 200.0, 300.0],
        })
        result = self.dedup(df, 'product_code', 'asset_date', 'asset_amount_source', self.product_priority)
        # 应保留 1 条记录
        self.assertEqual(len(result), 1)
        # 保留 source=7 的记录
        self.assertEqual(result.iloc[0]['asset_amount_source'], 7)
        self.assertEqual(result.iloc[0]['asset_amount'], 300.0)

    def test_product_dedup_priority_order(self):
        """母产品优先级顺序：7 → 1 → 8 → 2 → 3 → 4 → 5"""
        import pandas as pd
        df = pd.DataFrame({
            'product_code': ['P1'] * 7,
            'asset_date': ['2026-07-11'] * 7,
            'asset_amount_source': [1, 8, 2, 3, 4, 5, 7],
            'asset_amount': [100.0, 200.0, 300.0, 400.0, 500.0, 600.0, 700.0],
        })
        result = self.dedup(df, 'product_code', 'asset_date', 'asset_amount_source', self.product_priority)
        # 保留优先级最高（7），对应 asset_amount = 700.0
        self.assertEqual(result.iloc[0]['asset_amount_source'], 7)
        self.assertEqual(result.iloc[0]['asset_amount'], 700.0)

    def test_sub_dedup_priority_order(self):
        """子产品优先级顺序：1 → 4 → 3 → 2 → 5"""
        import pandas as pd
        df = pd.DataFrame({
            'product_code': ['S1'] * 5,
            'asset_date': ['2026-07-11'] * 5,
            'asset_amount_source': [1, 4, 3, 2, 5],
            'asset_amount': [100.0, 200.0, 300.0, 400.0, 500.0],
        })
        result = self.dedup(df, 'product_code', 'asset_date', 'asset_amount_source', self.sub_priority)
        # 保留优先级最高（1），对应 asset_amount = 100.0
        self.assertEqual(result.iloc[0]['asset_amount_source'], 1)
        self.assertEqual(result.iloc[0]['asset_amount'], 100.0)

    def test_dedup_multiple_products(self):
        """多个产品去重"""
        import pandas as pd
        df = pd.DataFrame({
            'product_code': ['A001', 'A001', 'A002', 'A002'],
            'asset_date': ['2026-07-11', '2026-07-11', '2026-07-11', '2026-07-11'],
            'asset_amount_source': [5, 1, 7, 4],
            'asset_amount': [100.0, 200.0, 300.0, 400.0],
        })
        result = self.dedup(df, 'product_code', 'asset_date', 'asset_amount_source', self.product_priority)
        # 应保留 2 条记录
        self.assertEqual(len(result), 2)
        # A001 保留 source=1
        a001 = result[result['product_code'] == 'A001'].iloc[0]
        self.assertEqual(a001['asset_amount_source'], 1)
        # A002 保留 source=7
        a002 = result[result['product_code'] == 'A002'].iloc[0]
        self.assertEqual(a002['asset_amount_source'], 7)

    def test_dedup_different_dates(self):
        """不同日期不去重"""
        import pandas as pd
        df = pd.DataFrame({
            'product_code': ['A001', 'A001', 'A001'],
            'asset_date': ['2026-07-11', '2026-07-11', '2026-07-12'],
            'asset_amount_source': [5, 1, 7],
            'asset_amount': [100.0, 200.0, 300.0],
        })
        result = self.dedup(df, 'product_code', 'asset_date', 'asset_amount_source', self.product_priority)
        # 07-11 保留 1 条，07-12 保留 1 条，合计 2 条
        self.assertEqual(len(result), 2)

    def test_dedup_unknown_source(self):
        """未在 priority_order 中的 source 优先级最低"""
        import pandas as pd
        df = pd.DataFrame({
            'product_code': ['A001', 'A001'],
            'asset_date': ['2026-07-11', '2026-07-11'],
            'asset_amount_source': [99, 1],  # 99 未知
            'asset_amount': [100.0, 200.0],
        })
        result = self.dedup(df, 'product_code', 'asset_date', 'asset_amount_source', self.product_priority)
        # 保留 source=1（99 未知，优先级最低）
        self.assertEqual(result.iloc[0]['asset_amount_source'], 1)
        self.assertEqual(result.iloc[0]['asset_amount'], 200.0)

    def test_dedup_empty_dataframe(self):
        """空 DataFrame 处理"""
        import pandas as pd
        df = pd.DataFrame()
        result = self.dedup(df, 'product_code', 'asset_date', 'asset_amount_source', self.product_priority)
        self.assertTrue(result.empty)


class TestBalanceNoDuplicateValidation(unittest.TestCase):
    """去重结果校验测试（v2.1.6 9.4.5）"""

    def setUp(self):
        from export_balance import validate_no_duplicate
        self.validate_no_duplicate = validate_no_duplicate

    def test_no_duplicate_returns_true(self):
        """无重复时通过"""
        import pandas as pd
        df = pd.DataFrame({
            'product_code': ['A001', 'A002'],
            'asset_date': ['2026-07-11', '2026-07-11'],
            'value': [100, 200],
        })
        is_valid, dup = self.validate_no_duplicate(df, 'product_code', 'asset_date')
        self.assertTrue(is_valid)
        self.assertEqual(len(dup), 0)

    def test_duplicate_detected(self):
        """检测重复"""
        import pandas as pd
        df = pd.DataFrame({
            'product_code': ['A001', 'A001'],
            'asset_date': ['2026-07-11', '2026-07-11'],
            'value': [100, 200],
        })
        is_valid, dup = self.validate_no_duplicate(df, 'product_code', 'asset_date', raise_error=False)
        self.assertFalse(is_valid)
        self.assertEqual(len(dup), 1)

    def test_duplicate_raise_error(self):
        """重复时抛出 ValueError"""
        import pandas as pd
        df = pd.DataFrame({
            'product_code': ['A001', 'A001'],
            'asset_date': ['2026-07-11', '2026-07-11'],
            'value': [100, 200],
        })
        with self.assertRaises(ValueError):
            self.validate_no_duplicate(df, 'product_code', 'asset_date', raise_error=True)

    def test_empty_dataframe(self):
        """空 DataFrame"""
        import pandas as pd
        df = pd.DataFrame()
        is_valid, dup = self.validate_no_duplicate(df, 'product_code', 'asset_date')
        self.assertTrue(is_valid)


class TestBalanceCNYErrorTemplate(unittest.TestCase):
    """人民币计价异常错误提示模板测试"""

    def test_error_template_contains_required_fields(self):
        """错误提示包含所有必需字段"""
        from export_balance import CNY_BALANCE_ERROR_TEMPLATE

        error_msg = CNY_BALANCE_ERROR_TEMPLATE.format(
            product_id='P001',
            product_code='A001',
            sub_id='s001',
            balance_date='2026-07-11',
            asset_amount=100000,
            exchange_rate=1.0,
            data_source_table='lh_dc_wealth_product_balance_2026',
        )

        # 验证必含字段
        self.assertIn('【底层数据错误】', error_msg)
        self.assertIn('原币规模存在但人民币计价规模为空', error_msg)
        self.assertIn('请检查汇率换算逻辑及底层数据', error_msg)
        self.assertIn('P001', error_msg)
        self.assertIn('A001', error_msg)
        self.assertIn('s001', error_msg)
        self.assertIn('2026-07-11', error_msg)
        self.assertIn('100000', error_msg)
        self.assertIn('lh_dc_wealth_product_balance_2026', error_msg)


class TestBalanceIntegrationExtra(unittest.TestCase):
    """集成测试（v2.1.6 异常处理联动）"""

    def test_dedup_then_validate(self):
        """去重 → 校验链路"""
        import pandas as pd
        from export_balance import (
            deduplicate_by_source_priority,
            validate_no_duplicate,
            PRODUCT_BALANCE_PRIORITY_ORDER,
        )

        # 模拟有重复的原始数据
        df = pd.DataFrame({
            'product_code': ['A001', 'A001', 'A002'],
            'asset_date': ['2026-07-11', '2026-07-11', '2026-07-11'],
            'asset_amount_source': [5, 7, 1],
            'asset_amount': [100.0, 300.0, 200.0],
        })

        # 1. 校验：原始数据有重复
        with self.assertRaises(ValueError):
            validate_no_duplicate(df, 'product_code', 'asset_date', raise_error=True)

        # 2. 去重
        df_dedup = deduplicate_by_source_priority(
            df, 'product_code', 'asset_date', 'asset_amount_source', PRODUCT_BALANCE_PRIORITY_ORDER
        )

        # 3. 校验：去重后无重复
        is_valid, dup = validate_no_duplicate(df_dedup, 'product_code', 'asset_date', raise_error=False)
        self.assertTrue(is_valid)
        self.assertEqual(len(dup), 0)

    def test_dedup_then_check_cny_anomaly(self):
        """去重 → 人民币计价异常检查链路"""
        import pandas as pd
        from export_balance import (
            deduplicate_by_source_priority,
            check_cny_balance_anomaly,
            PRODUCT_BALANCE_PRIORITY_ORDER,
        )

        # 模拟原始数据：包含场景 B（原币不为空但人民币计价空）
        df = pd.DataFrame({
            'product_code': ['A001', 'A001', 'A002'],
            'asset_date': ['2026-07-11', '2026-07-11', '2026-07-11'],
            'asset_amount_source': [1, 7, 5],
            'asset_amount': [100.0, 100.0, 200.0],
            'exchanged_asset_amount': [None, None, 200.0],
        })

        # 1. 去重
        df_dedup = deduplicate_by_source_priority(
            df, 'product_code', 'asset_date', 'asset_amount_source', PRODUCT_BALANCE_PRIORITY_ORDER
        )

        # 2. 检查人民币计价异常
        result = check_cny_balance_anomaly(df_dedup)
        # A001 场景 B（原币有，人民币计价空，但去重后只会保留 1 条）
        self.assertGreaterEqual(len(result['scenario_b_errors']), 1)

    def test_no_balance_then_dedup(self):
        """无规模记录 + 去重链路"""
        import pandas as pd
        from export_balance import merge_basic_info_with_balance

        # 基础信息：3 个产品
        df_basic = pd.DataFrame({
            '产品ID': [1, 2, 3],
            '登记编码': ['A001', 'A002', 'A003'],
            '母产品名称': ['产品1', '产品2', '产品3'],
        })

        # 规模数据：仅 A001 和 A002 有
        df_balance = pd.DataFrame({
            '登记编码': ['A001', 'A002'],
            '存续规模（万元）': [100.0, 200.0],
            '人民币计价规模（万元）': [100.0, 200.0],
        })

        # 合并
        result = merge_basic_info_with_balance(df_basic, df_balance)
        # 3 个产品都应保留
        self.assertEqual(len(result), 3)
        # A003 规模字段为 NULL
        a003_row = result[result['登记编码'] == 'A003'].iloc[0]
        self.assertTrue(pd.isna(a003_row['存续规模（万元）']))


class TestC001BootstrapCleanup(unittest.TestCase):
    """C-001：存续规模主题引导片段最小收口测试"""

    def test_export_balance_no_longer_embeds_scripts_dir_bootstrap(self):
        """主题脚本不再手工拼接 scripts 目录到 sys.path"""
        with open(EXPORT_BALANCE_FILE, encoding='utf-8') as f:
            export_source = f.read()

        self.assertNotIn('_SCRIPTS_DIR', export_source)
        self.assertNotIn("'scripts')", export_source)
        self.assertIn('import kb_path', export_source)

    def test_export_balance_imports_with_project_root_bootstrap(self):
        """存续规模导出模块可在未预插入 scripts 目录时完成导入"""
        scripts_dir = os.path.join(_PROJECT_ROOT, 'scripts')
        original_sys_path = list(sys.path)
        original_modules = {}
        try:
            sys.path[:] = [p for p in sys.path if os.path.abspath(p) != os.path.abspath(scripts_dir)]

            stub_names = (
                'mydb_module',
                'year_table_lookback',
                'export_confirmation',
            )
            for name in stub_names:
                original_modules[name] = sys.modules.get(name)

            mydb_stub = types.ModuleType('mydb_module')
            mydb_stub.CMyDb = object
            sys.modules['mydb_module'] = mydb_stub

            year_table_stub = types.ModuleType('year_table_lookback')
            year_table_stub.build_years_desc = lambda *args, **kwargs: [2026]
            year_table_stub.YEAR_LOOKBACK_EARLIEST = 'earliest'
            year_table_stub.YEAR_LOOKBACK_YEAR = 'year'
            year_table_stub.YEAR_LOOKBACK_PERIOD = 'period'
            year_table_stub.YEAR_LOOKBACK_CUSTOM = 'custom'
            year_table_stub.get_target_year = lambda value: 2026
            year_table_stub.get_month_start = lambda value: '2026-07-01'
            year_table_stub.get_month_end = lambda value: '2026-07-31'
            sys.modules['year_table_lookback'] = year_table_stub

            export_confirmation_stub = types.ModuleType('export_confirmation')
            export_confirmation_stub.confirm_balance_dimension = lambda *args, **kwargs: 'sub'
            export_confirmation_stub.confirm_balance_caliber = lambda *args, **kwargs: 'disclosure'
            export_confirmation_stub.confirm_balance_stats_mode = lambda *args, **kwargs: 'point'
            export_confirmation_stub.confirm_balance_trace_range = lambda *args, **kwargs: 'earliest'
            export_confirmation_stub.get_balance_table_and_source_filter = (
                lambda *args, **kwargs: ('lh_dc_wealth_product_sub_balance_{year}', 'IN (1, 4)')
            )
            export_confirmation_stub.get_balance_source_dict = lambda *args, **kwargs: {}
            export_confirmation_stub.convert_balance_to_wan = lambda df, src, dst, logger=None: df
            export_confirmation_stub.get_balance_default_config = lambda *args, **kwargs: {}
            export_confirmation_stub.BALANCE_DIM_PRODUCT = 'product'
            export_confirmation_stub.BALANCE_DIM_SUB = 'sub'
            export_confirmation_stub.BALANCE_DIM_CUSTOM = 'custom'
            export_confirmation_stub.BALANCE_CALIBER_DISCLOSURE = 'disclosure'
            export_confirmation_stub.BALANCE_CALIBER_ESTIMATED = 'estimated'
            export_confirmation_stub.BALANCE_CALIBER_CUSTOM = 'custom'
            export_confirmation_stub.BALANCE_STATS_POINT = 'point'
            export_confirmation_stub.BALANCE_STATS_INTERVAL = 'interval'
            export_confirmation_stub.BALANCE_TRACE_EARLIEST = 'earliest'
            export_confirmation_stub.BALANCE_TRACE_YEAR = 'year'
            export_confirmation_stub.BALANCE_TRACE_PERIOD = 'period'
            export_confirmation_stub.BALANCE_TRACE_CUSTOM = 'custom'
            export_confirmation_stub.PRODUCT_BALANCE_SOURCE_DICT = {1: '季度报告', 8: '成立公告'}
            export_confirmation_stub.SUB_BALANCE_SOURCE_DICT = {1: '季度报告'}
            sys.modules['export_confirmation'] = export_confirmation_stub

            spec = importlib.util.spec_from_file_location(
                'test_export_balance_bootstrap_target', EXPORT_BALANCE_FILE
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            self.assertTrue(callable(module.export_balance))
        finally:
            sys.path[:] = original_sys_path
            for name, module in original_modules.items():
                if module is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = module


class TestSubMinInitialMainFlag(unittest.TestCase):
    """MiniMax 问题7：sub_min 白名单补齐 + main_flag DESC + is_initial DESC 排序

    对应底层逻辑文档 §9.8 / §9.8.1（规范 47：母产品维度统一口径）
    """

    def test_sub_min_source_contains_initial_and_main_flag(self):
        """母产品维度 sub_min 白名单必须包含 is_initial 与 main_flag（18 基础字段强制字段）"""
        import inspect
        from export_balance import export_balance as _eb

        src = inspect.getsource(_eb)
        # 白名单中必须显式列出两个字段（§9.8.1）
        self.assertIn("'internal_rating', 'is_initial', 'main_flag'", src)

    def test_sub_min_sorted_by_initial_then_main_flag_desc(self):
        """sub_min 先按 main_flag DESC + is_initial DESC 排序再取代表性子产品"""
        import inspect
        from export_balance import export_balance as _eb

        src = inspect.getsource(_eb)
        # 复合排序：两个键 + 双降序（规范 47）
        self.assertIn("by=['_main_flag_num', '_is_initial_num']", src)
        self.assertIn("ascending=[False, False]", src)

    def test_representative_selection_prefers_initial_and_main(self):
        """复合排序语义：主份额+初始份额 > 主份额+非初始 > 非主份额+初始 > 非主份额+非初始"""
        # 直接用与 export_balance 相同的排序逻辑验证选择结果
        import pandas as pd

        sub_df = pd.DataFrame({
            'product_id': [1, 1, 1, 1],
            'sub_id': ['s1', 's2', 's3', 's4'],
            'is_initial': [0, 1, 0, 1],
            'main_flag': [1, 0, 0, 1],
            'internal_rating': [3, 2, 1, 4],
        })
        _sub_for_min = sub_df.copy()
        _sub_for_min['_is_initial_num'] = pd.to_numeric(
            _sub_for_min['is_initial'], errors='coerce').fillna(0)
        _sub_for_min['_main_flag_num'] = pd.to_numeric(
            _sub_for_min['main_flag'], errors='coerce').fillna(0)
        _sub_for_min = _sub_for_min.sort_values(
            by=['_main_flag_num', '_is_initial_num'],
            ascending=[False, False],
        )
        sub_min = _sub_for_min.drop_duplicates(subset=['product_id'])
        # 代表性子产品应为 s4（main_flag=1 且 is_initial=1）
        self.assertEqual(sub_min.iloc[0]['sub_id'], 's4')

    def test_multi_product_representative(self):
        """多母产品各自取 1 条代表性子产品"""
        import pandas as pd

        sub_df = pd.DataFrame({
            'product_id': [1, 1, 2, 2],
            'sub_id': ['s1', 's2', 's3', 's4'],
            'is_initial': [0, 1, 0, 0],
            'main_flag': [1, 0, 0, 1],
        })
        _sub_for_min = sub_df.copy()
        _sub_for_min['_is_initial_num'] = pd.to_numeric(
            _sub_for_min['is_initial'], errors='coerce').fillna(0)
        _sub_for_min['_main_flag_num'] = pd.to_numeric(
            _sub_for_min['main_flag'], errors='coerce').fillna(0)
        _sub_for_min = _sub_for_min.sort_values(
            by=['_main_flag_num', '_is_initial_num'],
            ascending=[False, False],
        )
        sub_min = _sub_for_min.drop_duplicates(subset=['product_id'])
        self.assertEqual(len(sub_min), 2)
        # 产品1 取 s1（main_flag=1）；产品2 取 s4（main_flag=1）
        self.assertEqual(
            sub_min.set_index('product_id').loc[1, 'sub_id'], 's1')
        self.assertEqual(
            sub_min.set_index('product_id').loc[2, 'sub_id'], 's4')


class TestConfirmationRecordConsumption(unittest.TestCase):
    """DeepSeek 问题1：确认记录键名 '回答' + 优先消费 confirmation_status 注册表

    对应底层逻辑文档 §3.1；共享层 export_overview.build_confirmation_log
    """

    def test_build_confirmation_log_accepts_answer_key(self):
        """build_confirmation_log 识别 '回答' 键（原 '用户选择' 失效）"""
        from export_overview import build_confirmation_log
        log = build_confirmation_log(
            confirmation_log=[{'确认项': '产品维度', '回答': '①母产品维度', '来源': 'user'}]
        )
        self.assertEqual(log[0]['确认项'], '产品维度')
        self.assertEqual(log[0]['回答'], '①母产品维度')

    def test_build_confirmation_log_fallback_to_registry(self):
        """未显式传确认记录时自动兜底消费 confirmation_status 注册表"""
        from export_overview import build_confirmation_log
        import confirmation_status as cs

        cs.clear_records()
        try:
            with cs.user_confirmation_context():
                cs.register_confirmed_with_value('产品维度', value='①母产品维度', source='user')
                cs.register_confirmed_with_value('规模口径', value='①公告披露', source='user')
            # 不传 confirmation_log 与 confirmation_records
            log = build_confirmation_log()
            self.assertEqual(len(log), 2)
            answers = {r['确认项']: r['回答'] for r in log}
            self.assertEqual(answers['产品维度'], '①母产品维度')
            self.assertEqual(answers['规模口径'], '①公告披露')
        finally:
            cs.clear_records()

    def test_export_balance_uses_answer_key_not_user_choice(self):
        """export_balance 概览段使用 '回答' 键，不再使用 '用户选择'"""
        with open(EXPORT_BALANCE_FILE, encoding='utf-8') as f:
            src = f.read()
        # 确认记录构建中必须使用 '回答'
        self.assertIn("'回答':", src)
        # 实际构造键不再使用 '用户选择'（仅注释允许出现）
        import re
        for line in src.splitlines():
            if "'用户选择'" in line and not line.lstrip().startswith('#'):
                self.fail(f'仍存在未注释的 {line.strip()}')


class TestV23BottomLevelFixes(unittest.TestCase):
    """任务38报告三大问题 v2.3 底层修复回归测试

    对应：6、批量测试/之前报错报告/第三版/任务38存续规模导出问题分析报告.md
    """

    def test_mother_product_basic_fields_include_sub_id(self):
        """问题3：母产品维度基础字段必须包含"子产品ID"且紧跟"产品ID"（19 字段）"""
        from export_balance import MOTHER_PRODUCT_BASIC_FIELDS
        self.assertIn('子产品ID', MOTHER_PRODUCT_BASIC_FIELDS)
        self.assertLess(
            MOTHER_PRODUCT_BASIC_FIELDS.index('产品ID'),
            MOTHER_PRODUCT_BASIC_FIELDS.index('子产品ID'))
        self.assertLess(
            MOTHER_PRODUCT_BASIC_FIELDS.index('子产品ID'),
            MOTHER_PRODUCT_BASIC_FIELDS.index('登记编码'))

    def test_sub_min_whitelist_contains_sub_id(self):
        """问题3：sub_min 白名单必须包含 sub_id（代表性子产品 ID 不得丢弃）"""
        import inspect
        from export_balance import export_balance as _eb

        src = inspect.getsource(_eb)
        self.assertIn("'product_id', 'sub_id', 'org_id'", src)

    def test_r036_dimension_aware(self):
        """问题3次因：R036 按产品维度动态调整必填字段（与 R006 语义一致）"""
        import pandas as pd

        rule = check_rules.get_rule('R036')
        self.assertIsNotNone(rule)
        # 母产品维度：无"子产品ID"列不误报
        df = pd.DataFrame({
            '产品ID': ['p1', 'p2'],
            '登记编码': ['A001', 'A002'],
            '发行机构': ['机构甲', '机构乙'],
        })
        ctx = CheckContext(product_scope={'dimension': 'product'})
        result = rule['func'](df, ctx)
        self.assertTrue(result.passed)
        # 子产品维度：缺"子产品ID"仍应报"必填字段 子产品ID 不存在"
        ctx2 = CheckContext(product_scope={'dimension': 'sub'})
        result2 = rule['func'](df, ctx2)
        self.assertFalse(result2.passed)
        self.assertTrue(
            any('子产品ID' in a.anomaly_reason for a in result2.anomalies))

    def test_build_user_requirement_original_requirement_alias(self):
        """问题2：build_user_requirement 识别 '原始需求' 别名键 → 规范键'需求描述'"""
        from export_overview import build_user_requirement

        req = build_user_requirement(
            task=None,
            user_requirement={
                '原始需求': '理财公司 2026年3月底的存续规模',
                '选项设置': 'product_dimension=product',
            },
        )
        self.assertEqual(req['需求描述'], '理财公司 2026年3月底的存续规模')
        self.assertEqual(req['选项设置'], 'product_dimension=product')

    def test_build_user_requirement_task_fills_base_fields(self):
        """问题2：传入 task 后概览回填任务序号/分类/主题/内容/路径"""
        from export_overview import build_user_requirement

        task = {
            '序号': 38,
            '任务分类': '规模数据',
            '任务主题': '全市场产品的存续规模查询（2026-03-31）',
            '任务内容': '理财公司 2026年3月底的存续规模（测算口径，母产品维度，时点统计，2026-03-31）',
            '导出文件路径': '6、批量测试/测试数据/规模数据/38、全市场产品的存续规模查询/minimax',
        }
        req = build_user_requirement(task=task)
        self.assertEqual(req['任务序号'], '38')
        self.assertEqual(req['任务分类'], '规模数据')
        self.assertEqual(req['任务主题'], task['任务主题'])
        self.assertEqual(req['任务内容'], task['任务内容'])
        self.assertEqual(req['导出文件路径'], task['导出文件路径'])
        self.assertEqual(req['需求描述'], task['任务内容'])


class TestAppendMissingBalanceRows(unittest.TestCase):
    """v2.5：无规模记录产品保留基础信息行（底层逻辑 §9.2）测试"""

    def _make_sub_scope(self):
        import pandas as pd
        # 模拟主流程 4.2 JOIN 后的 df（含规模 + 基础信息列，仅 s1/s2 有规模）
        df = pd.DataFrame({
            'sub_id': ['s1', 's2'],
            'product_code': ['P1', 'P2'],
            'asset_date': ['2026-03-31', '2026-03-31'],
            'asset_amount': [100.0, 200.0],
            'asset_amount_source': [5, 5],
            'product_id': [11, 12],
            'org_id': [1, 2],
            'sale_code': ['S1', 'S2'],
            'sub_product_name': ['子1', '子2'],
            'product_name': ['母1', '母2'],
            'org_abbreviation': ['兴银理财', '兴银理财'],
        })
        sub_df = pd.DataFrame({
            'sub_id': ['s1', 's2', 's3'],
            'product_id': [11, 12, 13],
            'org_id': [1, 2, 3],
            'sale_code': ['S1', 'S2', 'S3'],
            'sub_product_name': ['子1', '子2', '子3'],
        })
        product_df = pd.DataFrame({
            'product_id': [11, 12, 13],
            'product_code': ['P1', 'P2', 'P3'],
            'product_name': ['母1', '母2', '母3'],
        })
        class_df = pd.DataFrame({
            'product_id': [11, 12, 13],
            'investment_type': ['权益类', '权益类', '权益类'],
        })
        org_df = pd.DataFrame({
            'id': [1, 2, 3],
            'org_abbreviation': ['兴银理财', '兴银理财', '兴银理财'],
        })
        return df, sub_df, product_df, class_df, org_df

    def test_sub_dimension_appends_missing_rows(self):
        """子产品维度：无规模子产品补基础信息行，规模字段置空"""
        from export_balance import append_missing_balance_rows
        import pandas as pd

        df, sub_df, product_df, class_df, org_df = self._make_sub_scope()
        result = append_missing_balance_rows(
            df, 'sub', {'s1', 's2', 's3'}, set(),
            sub_df, product_df, class_df, org_df,
        )
        # 3 行（2 个有规模 + 1 个无规模补行）
        self.assertEqual(len(result), 3)
        # 补行的基础信息正确、规模字段为 NaN
        row = result[result['sub_id'] == 's3'].iloc[0]
        self.assertEqual(row['sub_product_name'], '子3')
        self.assertEqual(row['product_name'], '母3')
        self.assertEqual(row['org_abbreviation'], '兴银理财')
        self.assertTrue(pd.isna(row['asset_amount']))
        self.assertTrue(pd.isna(row['asset_date']))
        # 有规模产品不受影响
        self.assertFalse(pd.isna(result[result['sub_id'] == 's1'].iloc[0]['asset_amount']))
        # 列集合与 df 一致（无多余后缀列）
        self.assertEqual(set(result.columns), set(df.columns))

    def test_sub_dimension_no_missing_returns_same(self):
        """子产品维度：全部待查产品都有规模时，不补行"""
        from export_balance import append_missing_balance_rows

        df, sub_df, product_df, class_df, org_df = self._make_sub_scope()
        result = append_missing_balance_rows(
            df, 'sub', {'s1', 's2'}, set(),
            sub_df, product_df, class_df, org_df,
        )
        self.assertEqual(len(result), 2)

    def test_product_dimension_appends_missing_rows(self):
        """母产品维度：无规模母产品补代表性子产品基础信息行"""
        from export_balance import append_missing_balance_rows
        import pandas as pd

        df = pd.DataFrame({
            'product_code': ['P1'],
            'asset_date': ['2026-03-31'],
            'asset_amount': [100.0],
            'product_id': [11],
            'sub_id': ['s1'],
            'org_id': [1],
            'product_name': ['母1'],
            'org_abbreviation': ['兴银理财'],
        })
        product_df = pd.DataFrame({
            'product_id': [11, 12],
            'product_code': ['P1', 'P2'],
            'product_name': ['母1', '母2'],
            'actual_raising_statement': [2, 4],
        })
        sub_min = pd.DataFrame({
            'product_id': [11, 12],
            'sub_id': ['s1', 's2'],
            'org_id': [1, 2],
            'min_holding_period': [1, 1],
        })
        class_df = pd.DataFrame({
            'product_id': [11, 12],
            'investment_type': ['权益类', '权益类'],
        })
        org_df = pd.DataFrame({
            'id': [1, 2],
            'org_abbreviation': ['兴银理财', '光大理财'],
        })
        result = append_missing_balance_rows(
            df, 'product', set(), {'P1', 'P2'},
            sub_df=pd.DataFrame(), product_df=product_df,
            class_df=class_df, org_df=org_df, sub_min=sub_min,
        )
        self.assertEqual(len(result), 2)
        row = result[result['product_code'] == 'P2'].iloc[0]
        self.assertEqual(row['product_name'], '母2')
        self.assertEqual(row['sub_id'], 's2')  # 代表性子产品保留（§9.8）
        self.assertEqual(row['org_abbreviation'], '光大理财')
        self.assertTrue(pd.isna(row['asset_amount']))
        self.assertEqual(set(result.columns), set(df.columns))

    def test_product_dimension_all_missing(self):
        """母产品维度：所有待查产品都无规模 → 全部补行（不返回空）"""
        from export_balance import append_missing_balance_rows
        import pandas as pd

        df = pd.DataFrame({
            'product_code': [],
            'asset_date': [],
            'asset_amount': [],
            'product_id': [],
            'sub_id': [],
            'org_id': [],
            'product_name': [],
            'org_abbreviation': [],
        })
        product_df = pd.DataFrame({
            'product_id': [11, 12],
            'product_code': ['P1', 'P2'],
            'product_name': ['母1', '母2'],
        })
        sub_min = pd.DataFrame({
            'product_id': [11, 12],
            'sub_id': ['s1', 's2'],
            'org_id': [1, 2],
        })
        class_df = pd.DataFrame({'product_id': [11, 12], 'investment_type': ['权益类', '权益类']})
        org_df = pd.DataFrame({'id': [1, 2], 'org_abbreviation': ['兴银理财', '光大理财']})
        result = append_missing_balance_rows(
            df, 'product', set(), {'P1', 'P2'},
            sub_df=pd.DataFrame(), product_df=product_df,
            class_df=class_df, org_df=org_df, sub_min=sub_min,
        )
        self.assertEqual(len(result), 2)


if __name__ == '__main__':
    unittest.main()
