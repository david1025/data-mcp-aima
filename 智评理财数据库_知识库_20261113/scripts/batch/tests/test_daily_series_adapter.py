#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_daily_series_adapter - 「逐日序列展示」适配器契约测试

版本: v1.0
创建日期: 2026-09-17

测试范围（不依赖真实数据库连接）：
  1. TASK_CATEGORY_MAP 登记「逐日序列展示」→ _exec_daily_series；
  2. _ADAPTER_MODULE_MAP 登记 _exec_daily_series → daily_series；
  3. 适配器模块可加载、_exec_daily_series 可调用；
  4. 兼容别名绑定与适配器模块实现一致；
  5. 任务分类总数 = 16；
  6. 两段式检查报告集成（第 1 段基础信息块 + 第 2 段日期序列 R096/R097）；
  7. 数据底稿（两行表头）+ 声明页 + 导出概览 的 sheet 顺序契约。

运行方式：
  cd scripts/batch
  python -m pytest tests/test_daily_series_adapter.py -q
"""

__version__ = '1.0.0'

import importlib.util
import os
import sys
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.dirname(_BATCH_DIR)

for _p in (_BATCH_DIR, _SCRIPTS_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)


def _load_batch_module(module_name: str, filename: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing
    module_path = os.path.join(_BATCH_DIR, filename)
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f'无法加载批量模块: {module_path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(module_name, module)
    spec.loader.exec_module(module)
    return module


task_router = _load_batch_module('task_router', 'task_router.py')


class TestDailySeriesRouting(unittest.TestCase):
    """逐日序列展示分类的路由与绑定契约"""

    def test_category_registered(self):
        self.assertIn('逐日序列展示', task_router.TASK_CATEGORY_MAP)
        func_name, desc = task_router.TASK_CATEGORY_MAP['逐日序列展示']
        self.assertEqual(func_name, '_exec_daily_series')
        self.assertIn('日期序列', desc)

    def test_category_total_is_20(self):
        # 2026-09-23 新增「浮动费率」（第 17）、2026-09-24 新增「指定产品导出」（第 18）、
        # 2026-11-02 新增「产品机构」（第 19）、2026-11-09 新增「胜率计算」（第 20）
        self.assertEqual(len(task_router.TASK_CATEGORY_MAP), 20)

    def test_adapter_module_map(self):
        self.assertEqual(
            task_router._ADAPTER_MODULE_MAP.get('_exec_daily_series'), 'daily_series'
        )

    def test_adapter_callable(self):
        executor = getattr(task_router, '_exec_daily_series', None)
        self.assertTrue(callable(executor))
        self.assertEqual(executor.__name__, '_exec_daily_series')

    def test_module_binding_consistent(self):
        module = task_router._load_adapter('daily_series')
        self.assertTrue(callable(getattr(module, '_exec_daily_series', None)))
        self.assertEqual(
            task_router._exec_daily_series.__name__, module._exec_daily_series.__name__
        )
        self.assertEqual(
            os.path.abspath(task_router._exec_daily_series.__code__.co_filename),
            os.path.abspath(module._exec_daily_series.__code__.co_filename),
        )

    def test_all_map_entries_resolve(self):
        for func_name, module_name in task_router._ADAPTER_MODULE_MAP.items():
            module = task_router._load_adapter(module_name)
            self.assertTrue(
                callable(getattr(module, func_name, None)),
                f'适配器模块 {module_name} 未导出 {func_name}',
            )


def test_two_part_check_report_integration(tmp_path):
    """两段式检查报告集成（第 1 段基础信息块 + 第 2 段日期序列 R096/R097，不含数据库）。"""
    import pandas as pd

    adapter = task_router._load_adapter('daily_series')
    dsu = task_router._load_local_module('daily_series_export_utils')

    grid = ['2026-01-01', '2026-01-02', '2026-01-03']
    df_basic = pd.DataFrame({
        '产品ID': ['P1', 'P2'],
        '子产品ID': ['S1', 'S2'],
        '登记编码': ['Z1', 'Z2'],
        '发行机构销售代码': ['C1', 'C2'],
        '发行机构': ['机构A', '机构A'],
        '母产品名称': ['M1', 'M2'],
        '子产品名称': ['S1', 'S2'],
        '最短持有期限（天）': [1, 1],
        '产品实际成立日期': [pd.Timestamp('2026-01-02'), pd.Timestamp('2026-01-01')],
        '母产品实际成立日期': [pd.Timestamp('2026-01-02'), pd.Timestamp('2026-01-01')],
    })
    df_wide = df_basic.copy()
    for day in grid:
        df_wide[f'{day}万份收益'] = [0.5, 0.6]

    spec = {'product_scope': {'dimension': 'sub', 'export_source': 'daily_series'}}
    report_path = os.path.join(str(tmp_path), 'daily_series_check.md')
    appendix_path = os.path.join(str(tmp_path), 'daily_series_check_appendix.xlsx')

    out = adapter._run_two_part_check(
        df_basic, df_wide, os.path.join(str(tmp_path), 'daily_series.xlsx'), grid, spec, dsu,
        granularity='calendar', fill_mode='ffill', cutoff_dimension='sub',
        cutoff_enabled=True, trace_mode='earliest',
        report_path=report_path, appendix_path=appendix_path, logger=None,
    )

    assert out == report_path
    assert os.path.exists(report_path)
    content = open(report_path, encoding='utf-8').read()
    assert '任务专属检查段（日期序列宽表）' in content
    assert '日期序列（逐日宽表）检查' in content
    assert 'R096' in content and 'R097' in content
    assert '逐日序列口径' in content


def test_workbook_sheet_order(tmp_path):
    """数据底稿（两行表头）+ 声明页 + 导出概览 的 sheet 顺序契约（不含数据库）。"""
    import pandas as pd
    from openpyxl import load_workbook

    adapter = task_router._load_adapter('daily_series')
    dsu = task_router._load_local_module('daily_series_export_utils')

    grid = ['2026-01-01', '2026-01-02']
    df_basic = pd.DataFrame({
        '子产品ID': ['S1'], '登记编码': ['Z1'], '发行机构销售代码': ['C1'],
        '产品实际成立日期': [pd.Timestamp('2026-01-01')],
    })
    df_wide = df_basic.copy()
    for day in grid:
        df_wide[f'{day}万份收益'] = [0.5]

    export_path = os.path.join(str(tmp_path), 'daily_series.xlsx')
    dsu.write_daily_sheet(df_wide, export_path, '数据底稿', top_notes=['备注'], two_row_header=True)

    config = {
        'export_source': 'daily_series',
        'product_dimension': 'sub',
        'target_date': '2026-01-02',
        'survival_type': 'range',
        'survival_date_range': ('2026-01-01', '2026-01-02'),
        'date_method': '按日时点（当日精确匹配+前向填充）',
        'org_scope': '所有发行机构',
    }
    adapter._finalize_workbook(
        config, df_basic, export_path, '数据底稿', 1, 2, {'任务分类': '逐日序列展示'}, [], logger=None
    )

    wb = load_workbook(export_path)
    sheets = wb.sheetnames
    wb.close()
    assert '声明页' in sheets and '导出概览' in sheets and '数据底稿' in sheets
    assert sheets.index('声明页') < sheets.index('导出概览') < sheets.index('数据底稿')


def test_net_value_indicators_registered():
    """单位净值 / 累计净值 已注册为逐日指标（用户 2026-10-09 扩展）。"""
    adapter = task_router._load_adapter('daily_series')
    assert 'net_worth' in adapter._INDICATOR_SPECS
    assert 'accumulated_net' in adapter._INDICATOR_SPECS
    nw = adapter._INDICATOR_SPECS['net_worth']
    an = adapter._INDICATOR_SPECS['accumulated_net']
    assert nw['value_field'] == 'net_worth' and an['value_field'] == 'accumulated_net'
    assert nw['dimension'] == 'sub' and an['dimension'] == 'sub'
    assert 'is_initial = 0' in nw['source_filter'] and 'is_initial = 0' in an['source_filter']


def test_resolve_indicators_net_value():
    adapter = task_router._load_adapter('daily_series')
    kinds = adapter._resolve_indicators('导出单位净值、累计净值、子产品规模、母产品规模')
    assert 'net_worth' in kinds and 'accumulated_net' in kinds
    assert 'balance_sub' in kinds and 'balance_product' in kinds


def test_cutoff_auto_follows_indicator_dimension():
    """选项①「按数据维度自动选择」不得被单字段命中误判为 product。"""
    adapter = task_router._load_adapter('daily_series')
    auto_text = ('①按数据维度自动选择（母产品规模→母产品实际成立日期；'
                 '子产品规模及其余→子产品实际成立日期）')
    dim, enabled = adapter._resolve_cutoff('', auto_text, ['net_worth'])
    assert dim == 'sub' and enabled is True
    dim2, enabled2 = adapter._resolve_cutoff('', auto_text, ['balance_product'])
    assert dim2 == 'product' and enabled2 is True
    assert adapter._cutoff_is_explicit(auto_text) is False
    assert adapter._cutoff_is_explicit('②统一用子产品实际成立日期') is True
    assert adapter._cutoff_is_explicit('③不截断（保留成立日之前的数据）') is False


if __name__ == '__main__':
    unittest.main(verbosity=2)
