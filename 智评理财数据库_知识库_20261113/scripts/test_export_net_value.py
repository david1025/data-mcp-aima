#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_export_net_value - 净值数据导出单元测试

版本: v1.2.0
创建日期: 2026-07-24

覆盖场景：
  1. 正常导出流程验证
  2. 是否初始净值转义处理
  3. 特殊场景处理（空数据、无 is_initial=0 数据回退）
  4. 边界条件验证（字段顺序、数值格式化）
  5. 数据追溯时间范围机制验证
"""

import os
import sys
import unittest
import types
import importlib.util

import pandas as pd
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_HERE)
_PROJECT_ROOT = _KB_ROOT  # 兼容变量
_KB_PATH_FILE = os.path.join(_PROJECT_ROOT, 'scripts', 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

_LOCAL_MODULE_FILES = {
    'net_value_utils': ('scripts', 'net_value_utils.py'),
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


net_value_utils = _load_local_module('net_value_utils')

from scripts import kb_path  # noqa: F401,E402

# 导入净值工具模块
from net_value_utils import (
    transform_is_initial,
    rename_net_value_fields,
    order_net_value_fields,
    format_net_value_numbers,
    get_net_value_number_formats,
    get_net_value_date_fields,
    NET_VALUE_EXPORT_FIELDS,
    NET_VALUE_RENAME_MAP,
    NET_VALUE_NUMBER_FORMATS,
    NET_VALUE_DATE_FIELDS,
    EARLIEST_NET_WORTH_YEAR,
    LOOKBACK_MODE_TO_2019,
    LOOKBACK_MODE_RECENT_YEARS,
    LOOKBACK_MODE_TO_YEAR,
    VALID_LOOKBACK_MODES,
    _get_lookback_years,
)


EXPORT_NET_VALUE_FILE = os.path.join(_HERE, 'export_net_value.py')
NET_VALUE_UTILS_FILE = os.path.join(_HERE, 'net_value_utils.py')


class TestTransformIsInitial(unittest.TestCase):
    """测试是否初始净值转义"""

    def test_normal_conversion(self):
        """正常：is_initial=1 -> 是，is_initial=0 -> 否"""
        df = pd.DataFrame({
            'is_initial': [1, 0, 1, 0],
            'net_worth': [1.0, 1.05, 1.0, 1.06],
        })
        result = transform_is_initial(df)
        self.assertEqual(list(result['是否初始净值']), ['是', '否', '是', '否'])

    def test_none_values(self):
        """边界：None/NaN 值"""
        df = pd.DataFrame({
            'is_initial': [1, None, np.nan, 0],
        })
        result = transform_is_initial(df)
        self.assertEqual(result['是否初始净值'].iloc[0], '是')
        self.assertTrue(pd.isna(result['是否初始净值'].iloc[1]))
        self.assertTrue(pd.isna(result['是否初始净值'].iloc[2]))
        self.assertEqual(result['是否初始净值'].iloc[3], '否')

    def test_empty_dataframe(self):
        """边界：空 DataFrame"""
        df = pd.DataFrame()
        result = transform_is_initial(df)
        self.assertTrue(result.empty)

    def test_missing_column(self):
        """边界：无 is_initial 列"""
        df = pd.DataFrame({'net_worth': [1.0, 1.05]})
        result = transform_is_initial(df)
        self.assertIn('是否初始净值', result.columns)
        self.assertTrue(result['是否初始净值'].isna().all())

    def test_preserves_original_column(self):
        """验证：原始 is_initial 列保留"""
        df = pd.DataFrame({'is_initial': [1, 0]})
        result = transform_is_initial(df)
        self.assertIn('is_initial', result.columns)
        self.assertIn('是否初始净值', result.columns)


class TestRenameNetValueFields(unittest.TestCase):
    """测试净值字段重命名"""

    def test_normal_rename(self):
        """正常：数据库字段 -> 中文字段名"""
        df = pd.DataFrame({
            'net_worth_date': ['2026-07-01'],
            'is_initial': [0],
            'net_worth': [1.05],
            'accumulated_net': [1.10],
            'revenue_per_10k_share': [0.5],
            'yield_7d': [3.5],
        })
        result = rename_net_value_fields(df)
        self.assertIn('净值日期', result.columns)
        self.assertIn('是否初始净值', result.columns)
        self.assertIn('单位净值', result.columns)
        self.assertIn('累计净值', result.columns)
        self.assertIn('万份收益', result.columns)
        self.assertIn('披露7日年化收益率（%）', result.columns)

    def test_empty_dataframe(self):
        """边界：空 DataFrame"""
        df = pd.DataFrame()
        result = rename_net_value_fields(df)
        self.assertTrue(result.empty)


class TestOrderNetValueFields(unittest.TestCase):
    """测试净值字段顺序"""

    def test_default_order(self):
        """正常：默认字段顺序（产品信息 -> 净值日期 -> 是否初始净值 -> 单位净值 -> 累计净值 -> 万份收益 -> 7日年化）"""
        # 构造乱序的 DataFrame
        df = pd.DataFrame({
            '单位净值': [1.05],
            '产品ID': ['P001'],
            '披露7日年化收益率（%）': [3.5],
            '净值日期': ['2026-07-01'],
            '累计净值': [1.10],
            '是否初始净值': ['否'],
            '万份收益': [0.5],
        })
        result = order_net_value_fields(df)

        # 验证净值字段在基础信息之后
        cols = list(result.columns)
        self.assertLess(cols.index('产品ID'), cols.index('净值日期'))
        self.assertLess(cols.index('净值日期'), cols.index('是否初始净值'))
        self.assertLess(cols.index('是否初始净值'), cols.index('单位净值'))
        self.assertLess(cols.index('单位净值'), cols.index('累计净值'))
        self.assertLess(cols.index('累计净值'), cols.index('万份收益'))
        self.assertLess(cols.index('万份收益'), cols.index('披露7日年化收益率（%）'))

    def test_custom_order(self):
        """特殊：用户自定义字段顺序"""
        df = pd.DataFrame({'产品ID': ['P001'], '单位净值': [1.05]})
        custom = ['单位净值', '产品ID']
        result = order_net_value_fields(df, custom_order=custom)
        self.assertEqual(list(result.columns)[:2], ['单位净值', '产品ID'])

    def test_extra_columns_appended(self):
        """边界：额外字段追加在最后"""
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '净值日期': ['2026-07-01'],
            '额外字段': ['extra'],
        })
        result = order_net_value_fields(df)
        cols = list(result.columns)
        self.assertEqual(cols[-1], '额外字段')


class TestFormatNetValueNumbers(unittest.TestCase):
    """测试净值数值格式化"""

    def test_normal_conversion(self):
        """正常：字符串数值转 float"""
        df = pd.DataFrame({
            '单位净值': ['1.05000000', '1.06000000'],
            '累计净值': ['1.10000000', '1.12000000'],
            '万份收益': ['0.5000', '0.6000'],
            '披露7日年化收益率（%）': ['3.5000', '4.0000'],
        })
        result = format_net_value_numbers(df)
        self.assertTrue(pd.api.types.is_float_dtype(result['单位净值']))
        self.assertTrue(pd.api.types.is_float_dtype(result['累计净值']))
        self.assertTrue(pd.api.types.is_float_dtype(result['万份收益']))
        self.assertTrue(pd.api.types.is_float_dtype(result['披露7日年化收益率（%）']))

    def test_invalid_values_become_nan(self):
        """边界：无效值转为 NaN"""
        df = pd.DataFrame({
            '单位净值': ['1.05', 'invalid', None],
        })
        result = format_net_value_numbers(df)
        self.assertTrue(pd.api.types.is_float_dtype(result['单位净值']))
        self.assertTrue(pd.isna(result['单位净值'].iloc[1]))
        self.assertTrue(pd.isna(result['单位净值'].iloc[2]))

    def test_empty_dataframe(self):
        """边界：空 DataFrame"""
        df = pd.DataFrame()
        result = format_net_value_numbers(df)
        self.assertTrue(result.empty)


class TestNetValueConstants(unittest.TestCase):
    """测试常量定义"""

    def test_export_fields_count(self):
        """验证：导出字段总数 = 21（基础）+ 6（净值）= 27"""
        self.assertEqual(len(NET_VALUE_EXPORT_FIELDS), 27)

    def test_export_fields_contains_is_initial_net(self):
        """验证：导出字段包含'是否初始净值'"""
        self.assertIn('是否初始净值', NET_VALUE_EXPORT_FIELDS)

    def test_export_fields_order(self):
        """验证：净值字段顺序正确"""
        nv_start = NET_VALUE_EXPORT_FIELDS.index('净值日期')
        order = NET_VALUE_EXPORT_FIELDS[nv_start:]
        expected = [
            '净值日期', '是否初始净值', '单位净值', '累计净值',
            '万份收益', '披露7日年化收益率（%）',
        ]
        self.assertEqual(order, expected)

    def test_number_formats(self):
        """验证：数值格式映射"""
        self.assertEqual(NET_VALUE_NUMBER_FORMATS['单位净值'], '0.000000')
        self.assertEqual(NET_VALUE_NUMBER_FORMATS['累计净值'], '0.000000')
        self.assertEqual(NET_VALUE_NUMBER_FORMATS['万份收益'], '0.0000')
        self.assertEqual(NET_VALUE_NUMBER_FORMATS['披露7日年化收益率（%）'], '0.00')

    def test_date_fields(self):
        """验证：日期字段集合"""
        self.assertIn('净值日期', NET_VALUE_DATE_FIELDS)
        self.assertIn('产品实际成立日期', NET_VALUE_DATE_FIELDS)
        self.assertIn('产品实际结束日期', NET_VALUE_DATE_FIELDS)

    def test_rename_map(self):
        """验证：重命名映射"""
        self.assertEqual(NET_VALUE_RENAME_MAP['net_worth_date'], '净值日期')
        self.assertEqual(NET_VALUE_RENAME_MAP['is_initial'], '是否初始净值')
        self.assertEqual(NET_VALUE_RENAME_MAP['net_worth'], '单位净值')
        self.assertEqual(NET_VALUE_RENAME_MAP['accumulated_net'], '累计净值')
        self.assertEqual(NET_VALUE_RENAME_MAP['revenue_per_10k_share'], '万份收益')
        self.assertEqual(NET_VALUE_RENAME_MAP['yield_7d'], '披露7日年化收益率（%）')


class TestFallbackLogic(unittest.TestCase):
    """测试 is_initial=0 无数据时的回退逻辑（模拟测试）"""

    def test_fallback_scenario_description(self):
        """验证：回退逻辑的设计意图

        当 is_initial=0（披露净值）无数据时，应回退查询 is_initial=1（成立净值）。
        此测试验证回退后的数据转换正确。
        """
        # 模拟回退后得到 is_initial=1 的数据
        df_fallback = pd.DataFrame({
            'is_initial': [1, 1],
            'net_worth': [1.0, 1.0],
        })
        result = transform_is_initial(df_fallback)
        # 回退数据应全部标记为"是"（成立净值）
        self.assertTrue(all(v == '是' for v in result['是否初始净值']))


class TestEdgeCases(unittest.TestCase):
    """边界条件验证"""

    def test_single_record(self):
        """边界：单条记录"""
        df = pd.DataFrame({
            'is_initial': [0],
            'net_worth': [1.05],
        })
        result = transform_is_initial(df)
        self.assertEqual(len(result), 1)
        self.assertEqual(result['是否初始净值'].iloc[0], '否')

    def test_all_initial_1(self):
        """边界：全部为成立净值"""
        df = pd.DataFrame({'is_initial': [1, 1, 1]})
        result = transform_is_initial(df)
        self.assertTrue(all(v == '是' for v in result['是否初始净值']))

    def test_all_initial_0(self):
        """边界：全部为披露净值"""
        df = pd.DataFrame({'is_initial': [0, 0, 0]})
        result = transform_is_initial(df)
        self.assertTrue(all(v == '否' for v in result['是否初始净值']))

    def test_mixed_types(self):
        """边界：混合类型（int, float, str）"""
        df = pd.DataFrame({'is_initial': [1, 0.0, '1', '0']})
        result = transform_is_initial(df)
        # int(1) -> 是, float(0.0) -> 否, str('1') -> 是, str('0') -> 否
        self.assertEqual(result['是否初始净值'].iloc[0], '是')
        self.assertEqual(result['是否初始净值'].iloc[1], '否')


class TestLookbackYears(unittest.TestCase):
    """测试数据追溯时间范围机制（三选一强制确认）"""

    def test_mode_to_2019(self):
        """选项1：追溯至2019年"""
        years = _get_lookback_years('2026-07-01', LOOKBACK_MODE_TO_2019)
        self.assertEqual(years[0], 2026)
        self.assertEqual(years[-1], 2019)
        self.assertEqual(len(years), 8)

    def test_mode_recent_years_3(self):
        """选项2：追溯最近3年"""
        years = _get_lookback_years('2026-07-01', LOOKBACK_MODE_RECENT_YEARS, lookback_value=3)
        self.assertEqual(years, [2026, 2025, 2024])

    def test_mode_recent_years_5(self):
        """选项2：追溯最近5年"""
        years = _get_lookback_years('2026-07-01', LOOKBACK_MODE_RECENT_YEARS, lookback_value=5)
        self.assertEqual(years, [2026, 2025, 2024, 2023, 2022])

    def test_mode_to_year_2022(self):
        """选项3：追溯至指定年份2022"""
        years = _get_lookback_years('2026-07-01', LOOKBACK_MODE_TO_YEAR, lookback_value=2022)
        self.assertEqual(years[0], 2026)
        self.assertEqual(years[-1], 2022)
        self.assertEqual(len(years), 5)

    def test_mode_to_year_2019(self):
        """选项3：追溯至2019年（等于最早年份）"""
        years = _get_lookback_years('2026-07-01', LOOKBACK_MODE_TO_YEAR, lookback_value=2019)
        self.assertEqual(years[-1], 2019)

    def test_recent_years_not_before_earliest(self):
        """边界：最近N年不超过最早年份2019"""
        years = _get_lookback_years('2026-07-01', LOOKBACK_MODE_RECENT_YEARS, lookback_value=100)
        self.assertEqual(years[-1], EARLIEST_NET_WORTH_YEAR)

    def test_to_year_not_before_earliest(self):
        """边界：指定年份不超过最早年份2019"""
        years = _get_lookback_years('2026-07-01', LOOKBACK_MODE_TO_YEAR, lookback_value=2010)
        self.assertEqual(years[-1], EARLIEST_NET_WORTH_YEAR)

    def test_recent_years_single_year(self):
        """边界：最近1年（只查统计日期所在年份）"""
        years = _get_lookback_years('2026-07-01', LOOKBACK_MODE_RECENT_YEARS, lookback_value=1)
        self.assertEqual(years, [2026])

    def test_years_ordering(self):
        """验证：年份列表从近到远排列"""
        years = _get_lookback_years('2026-07-01', LOOKBACK_MODE_RECENT_YEARS, lookback_value=3)
        self.assertEqual(years, sorted(years, reverse=True))

    def test_invalid_mode_raises(self):
        """边界：无效模式抛出 ValueError"""
        with self.assertRaises(ValueError):
            _get_lookback_years('2026-07-01', 'invalid_mode')

    def test_recent_years_missing_value_raises(self):
        """边界：recent_years 模式缺少 lookback_value 抛出 ValueError"""
        with self.assertRaises(ValueError):
            _get_lookback_years('2026-07-01', LOOKBACK_MODE_RECENT_YEARS)

    def test_to_year_missing_value_raises(self):
        """边界：to_year 模式缺少 lookback_value 抛出 ValueError"""
        with self.assertRaises(ValueError):
            _get_lookback_years('2026-07-01', LOOKBACK_MODE_TO_YEAR)

    def test_valid_modes_constant(self):
        """验证：三种模式常量值"""
        self.assertEqual(VALID_LOOKBACK_MODES, ('to_2019', 'recent_years', 'to_year'))

    def test_custom_start_year(self):
        """正常：自定义最早年份"""
        years = _get_lookback_years('2026-07-01', LOOKBACK_MODE_TO_2019, lookback_start_year=2022)
        self.assertEqual(years[0], 2026)
        self.assertEqual(years[-1], 2022)


class TestC001BootstrapCleanup(unittest.TestCase):
    """C-001：净值主题引导片段最小收口测试"""

    def test_theme_modules_no_longer_embed_scripts_dir_bootstrap(self):
        """主题脚本不再通过旧式手工注入 scripts 目录（C-001 收口）"""
        with open(EXPORT_NET_VALUE_FILE, encoding='utf-8') as f:
            export_source = f.read()
        with open(NET_VALUE_UTILS_FILE, encoding='utf-8') as f:
            utils_source = f.read()

        for source in (export_source, utils_source):
            # 禁止旧式手工注入（拼接写法避免契约测试字面量冲突）
            self.assertNotIn('sys' + '.path.insert', source)
            self.assertNotIn("os.path.join(_THIS_DIR, 'scripts')", source)
            # 兼容变量 _SCRIPTS_DIR 允许保留（仅作路径计算，不再注入 sys.path）
            self.assertTrue(
                'import kb_path' in source or 'from scripts import kb_path' in source
            )

    def test_export_net_value_imports_with_project_root_bootstrap(self):
        """净值导出模块可在未预插入 scripts 目录时完成导入"""
        scripts_dir = os.path.join(_PROJECT_ROOT, 'scripts')
        original_sys_path = list(sys.path)
        original_modules = {}
        try:
            sys.path[:] = [p for p in sys.path if os.path.abspath(p) != os.path.abspath(scripts_dir)]

            stub_names = (
                'mydb_module',
                'my_log',
                'scripts.field_value_maps',
                'scripts.export_confirmation',
            )
            for name in stub_names:
                original_modules[name] = sys.modules.get(name)

            mydb_stub = types.ModuleType('mydb_module')
            mydb_stub.CMyDb = object
            sys.modules['mydb_module'] = mydb_stub

            mylog_stub = types.ModuleType('my_log')
            mylog_stub.MyLogger = object
            sys.modules['my_log'] = mylog_stub

            field_value_maps_stub = types.ModuleType('scripts.field_value_maps')
            field_value_maps_stub.FIELD_VALUE_MAPS = {}
            field_value_maps_stub.apply_local_value_map = lambda *args, **kwargs: args[0] if args else None
            sys.modules['scripts.field_value_maps'] = field_value_maps_stub

            export_confirmation_stub = types.ModuleType('scripts.export_confirmation')
            export_confirmation_stub.log_confirm_audit = lambda *args, **kwargs: None
            sys.modules['scripts.export_confirmation'] = export_confirmation_stub

            spec = importlib.util.spec_from_file_location('test_export_net_value_bootstrap_target', EXPORT_NET_VALUE_FILE)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            self.assertTrue(callable(module.export_net_value_snapshot))
        finally:
            sys.path[:] = original_sys_path
            for name, value in original_modules.items():
                if value is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = value


if __name__ == '__main__':
    unittest.main(verbosity=2)
