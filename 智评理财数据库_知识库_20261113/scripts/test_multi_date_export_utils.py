#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_multi_date_export_utils - 相同指标多统计日期导出工具 单元测试

覆盖范围：
  - 日期解析 / 多日期判定
  - 输出方式与字段顺序方案解析校验
  - 区间范围推导 / 检查范围构造
  - 字段顺序方案（方案一按指标集中 / 方案二按日期集中）—— 问题2 修复验证
  - 基础信息去重（2.2.2）
  - 单Sheet纵向 / 单Sheet横向 数据形态转换
  - 多Sheet / 多文件 输出（2.2.1a / 2.2.1b）
运行：python -m pytest scripts/test_multi_date_export_utils.py -v
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd

import multi_date_export_utils as m


def _mk_df(rows, columns):
    """按列构造 DataFrame（rows 为按列顺序的元组列表）。"""
    return pd.DataFrame(rows, columns=columns)


class TestParseMultiDates(unittest.TestCase):
    def test_separators_and_sort(self):
        dates = m.parse_multi_dates('2026-07-07、2026-07-01、2026-07-14，2026-07-21')
        self.assertEqual(dates, ['2026-07-01', '2026-07-07', '2026-07-14', '2026-07-21'])

    def test_dedup(self):
        dates = m.parse_multi_dates('2026-07-01 2026-07-01 2026-07-01')
        self.assertEqual(dates, ['2026-07-01'])

    def test_single(self):
        self.assertEqual(m.parse_multi_dates('2026-07-01'), ['2026-07-01'])

    def test_empty(self):
        with self.assertRaises(ValueError):
            m.parse_multi_dates('')
        with self.assertRaises(ValueError):
            m.parse_multi_dates(None)

    def test_invalid_format(self):
        with self.assertRaises(ValueError):
            m.parse_multi_dates('2026/07/01')

    def test_is_multi_date(self):
        self.assertTrue(m.is_multi_date('2026-07-01、2026-07-07'))
        self.assertFalse(m.is_multi_date('2026-07-01'))
        self.assertFalse(m.is_multi_date(''))


class TestResolve(unittest.TestCase):
    def test_resolve_output_mode_by_key(self):
        self.assertEqual(m.resolve_output_mode('multi_sheet'), 'multi_sheet')
        self.assertEqual(m.resolve_output_mode('single_sheet_horizontal'), 'single_sheet_horizontal')

    def test_resolve_output_mode_by_cn(self):
        self.assertEqual(m.resolve_output_mode('多文件输出'), 'multi_file')
        self.assertEqual(m.resolve_output_mode('单Sheet页纵向扩展'), 'single_sheet_vertical')

    def test_resolve_output_mode_missing(self):
        with self.assertRaises(ValueError):
            m.resolve_output_mode(None)

    def test_resolve_output_mode_invalid(self):
        with self.assertRaises(ValueError):
            m.resolve_output_mode('unknown_mode')

    def test_resolve_field_scheme(self):
        self.assertEqual(m.resolve_field_scheme('by_metric'), 'by_metric')
        self.assertEqual(m.resolve_field_scheme('方案一：按指标类型集中排列'), 'by_metric')
        self.assertEqual(m.resolve_field_scheme('by_date'), 'by_date')
        with self.assertRaises(ValueError):
            m.resolve_field_scheme(None)
        with self.assertRaises(ValueError):
            m.resolve_field_scheme('bad')


class TestRangeAndScope(unittest.TestCase):
    def test_compute_range_scope(self):
        self.assertEqual(
            m.compute_range_scope(['2026-07-07', '2026-07-01', '2026-07-21']),
            ('2026-07-01', '2026-07-21'),
        )

    def test_build_point_scope(self):
        scope = m.build_point_scope('2026-07-21', ['2026-07-01', '2026-07-21'])
        self.assertEqual(scope['survival_type'], 'point')
        self.assertEqual(scope['target_date'], '2026-07-21')
        self.assertEqual(scope['multi_point_dates'], ['2026-07-01', '2026-07-21'])

    def test_build_range_scope(self):
        scope = m.build_range_scope(['2026-07-01', '2026-07-07', '2026-07-21'])
        self.assertEqual(scope['survival_type'], 'range')
        self.assertEqual(scope['survival_date_range'], ('2026-07-01', '2026-07-21'))
        self.assertEqual(scope['multi_point_dates'], ['2026-07-01', '2026-07-07', '2026-07-21'])

    def test_build_check_scope(self):
        # 时点模式
        s = m.build_check_scope('multi_sheet', ['2026-07-01', '2026-07-07'])
        self.assertEqual(s['survival_type'], 'point')
        # 区间模式
        s = m.build_check_scope('single_sheet_horizontal', ['2026-07-01', '2026-07-21'])
        self.assertEqual(s['survival_type'], 'range')
        self.assertEqual(s['survival_date_range'], ('2026-07-01', '2026-07-21'))

    def test_validate_confirmation(self):
        # 合法：横向模式 + 方案
        m.validate_confirmation('single_sheet_horizontal', ['2026-07-01', '2026-07-21'], 'by_date')
        # 合法：时点模式无需方案
        m.validate_confirmation('multi_sheet', ['2026-07-01', '2026-07-21'])
        # 非法：横向模式缺方案
        with self.assertRaises(ValueError):
            m.validate_confirmation('single_sheet_horizontal', ['2026-07-01', '2026-07-21'])
        # 非法：区间模式仅 1 个日期
        with self.assertRaises(ValueError):
            m.validate_confirmation('single_sheet_vertical', ['2026-07-01'])
        # 非法：输出方式非法
        with self.assertRaises(ValueError):
            m.validate_confirmation('bad', ['2026-07-01', '2026-07-21'])


class TestHorizontalPlan(unittest.TestCase):
    """问题2 修复验证：统计日期列必须紧跟其所属指标列。"""

    DATES = ['2026-07-01', '2026-07-07']

    def test_plan_by_metric(self):
        plan = m.build_horizontal_plan(m.DEFAULT_METRIC_BLOCKS, self.DATES, 'by_metric')
        expected = [
            '2026-07-01收益率统计日期', '2026-07-07收益率统计日期',
            '2026-07-01近1月年化收益率（%）', '2026-07-07近1月年化收益率（%）',
            '2026-07-01近3月年化收益率（%）', '2026-07-07近3月年化收益率（%）',
            '2026-07-01最大回撤统计日期', '2026-07-07最大回撤统计日期',
            '2026-07-01近1月最大回撤（%）', '2026-07-07近1月最大回撤（%）',
            '2026-07-01近3月最大回撤（%）', '2026-07-07近3月最大回撤（%）',
        ]
        self.assertEqual(plan, expected)

    def test_plan_by_date(self):
        plan = m.build_horizontal_plan(m.DEFAULT_METRIC_BLOCKS, self.DATES, 'by_date')
        expected = [
            '2026-07-01收益率统计日期', '2026-07-01近1月年化收益率（%）', '2026-07-01近3月年化收益率（%）',
            '2026-07-01最大回撤统计日期', '2026-07-01近1月最大回撤（%）', '2026-07-01近3月最大回撤（%）',
            '2026-07-07收益率统计日期', '2026-07-07近1月年化收益率（%）', '2026-07-07近3月年化收益率（%）',
            '2026-07-07最大回撤统计日期', '2026-07-07近1月最大回撤（%）', '2026-07-07近3月最大回撤（%）',
        ]
        self.assertEqual(plan, expected)
        # 问题2 期望顺序：统计日期紧跟所属指标（单日期块顺序与用户要求一致）
        day_block = [c for c in plan if c.startswith('2026-07-01')]
        self.assertEqual(day_block[:3], [
            '2026-07-01收益率统计日期',
            '2026-07-01近1月年化收益率（%）',
            '2026-07-01近3月年化收益率（%）',
        ])

    def test_plan_custom_blocks(self):
        blocks = [{'block_name': '收益率', 'stat_date_col': '收益率统计日期',
                   'metric_cols': ['近1月年化收益率（%）']}]
        plan = m.build_horizontal_plan(blocks, ['2026-07-01', '2026-07-07'], 'by_metric')
        self.assertEqual(plan, [
            '2026-07-01收益率统计日期', '2026-07-07收益率统计日期',
            '2026-07-01近1月年化收益率（%）', '2026-07-07近1月年化收益率（%）',
        ])

    def test_plan_empty_blocks(self):
        with self.assertRaises(ValueError):
            m.build_horizontal_plan([], self.DATES, 'by_date')


class TestDedupe(unittest.TestCase):
    def test_dedupe_basic_info(self):
        df = _mk_df([
            ('P1', 'S1', '产品一', '2026-07-01收益率统计日期', 10.0),
            ('P1', 'S1', '产品一', '2026-07-07收益率统计日期', 11.0),
        ], ['登记编码', '发行机构销售代码', '产品名称', '收益率统计日期', '近1月年化收益率（%）'])
        deduped = m.dedupe_basic_info(df, metric_blocks=m.DEFAULT_METRIC_BLOCKS)
        # 指标列（含日期前缀）被剔除，基础信息按登记编码+销售代码去重为 1 行
        self.assertEqual(list(deduped.columns), ['登记编码', '发行机构销售代码', '产品名称'])
        self.assertEqual(len(deduped), 1)

    def test_dedupe_basic_info_bad_key(self):
        df = _mk_df([('P1', 'S1')], ['登记编码', '发行机构销售代码'])
        with self.assertRaises(ValueError):
            m.dedupe_basic_info(df, key_cols=['不存在的键'])

    def test_merge_wide_master_latest(self):
        d1 = _mk_df([('P1', 'S1', '2026-07-01', '2026-07-31'),
                     ('P2', 'S2', '2026-07-01', None)],
                    ['登记编码', '发行机构销售代码', '产品实际成立日期', '产品实际结束日期'])
        d2 = _mk_df([('P1', 'S1', '2026-07-01', '2026-07-10')],
                    ['登记编码', '发行机构销售代码', '产品实际成立日期', '产品实际结束日期'])
        master = m.merge_wide_master({'2026-07-01': d1, '2026-07-07': d2}, priority='latest')
        self.assertEqual(len(master), 2)  # 并集
        row_p1 = master[master['登记编码'] == 'P1'].iloc[0]
        self.assertEqual(row_p1['产品实际结束日期'], '2026-07-10')  # 取最新统计日期状态


class TestTransforms(unittest.TestCase):
    D1 = _mk_df([
        ('P1', 'S1', '2026-06-30', 10.0),
    ], ['登记编码', '发行机构销售代码', '收益率统计日期', '近1月年化收益率（%）'])
    D2 = _mk_df([
        ('P1', 'S1', '2026-07-06', 11.0),
    ], ['登记编码', '发行机构销售代码', '收益率统计日期', '近1月年化收益率（%）'])

    def test_to_vertical_long(self):
        out = m.to_vertical_long({'2026-07-01': self.D1, '2026-07-07': self.D2})
        self.assertEqual(len(out), 2)
        self.assertIn('统计日期', out.columns)
        self.assertEqual(sorted(out['统计日期'].tolist()), ['2026-07-01', '2026-07-07'])

    def test_to_vertical_long_mismatch(self):
        bad = self.D2.drop(columns=['收益率统计日期'])
        with self.assertRaises(ValueError):
            m.to_vertical_long({'2026-07-01': self.D1, '2026-07-07': bad})

    def test_to_horizontal_wide(self):
        d1 = _mk_df([
            ('P1', 'S1', '子产品1', '2026-06-30', 10.0, '2026-06-30', 0.05),
        ], ['登记编码', '发行机构销售代码', '子产品名称', '收益率统计日期', '近1月年化收益率（%）',
            '最大回撤统计日期', '近1月最大回撤（%）'])
        d2 = _mk_df([
            ('P1', 'S1', '子产品1', '2026-07-06', 11.0, '2026-07-06', 0.04),
        ], ['登记编码', '发行机构销售代码', '子产品名称', '收益率统计日期', '近1月年化收益率（%）',
            '最大回撤统计日期', '近1月最大回撤（%）'])
        blocks = [
            {'block_name': '收益率', 'stat_date_col': '收益率统计日期',
             'metric_cols': ['近1月年化收益率（%）']},
            {'block_name': '最大回撤', 'stat_date_col': '最大回撤统计日期',
             'metric_cols': ['近1月最大回撤（%）']},
        ]
        wide = m.to_horizontal_wide(
            {'2026-07-01': d1, '2026-07-07': d2},
            metric_blocks=blocks,
            dates=['2026-07-01', '2026-07-07'],
            scheme='by_date',
        )
        self.assertEqual(len(wide), 1)  # 产品并集
        self.assertIn('2026-07-01收益率统计日期', wide.columns)
        self.assertIn('2026-07-07近1月年化收益率（%）', wide.columns)
        # 问题2：统计日期列紧跟所属指标
        self.assertEqual(list(wide.columns[:3]), [
            '登记编码', '发行机构销售代码', '子产品名称'])
        metric_cols = [c for c in wide.columns if not c.startswith('登记') and c not in (
            '登记编码', '发行机构销售代码', '子产品名称')]
        self.assertEqual(metric_cols[:3], [
            '2026-07-01收益率统计日期', '2026-07-01近1月年化收益率（%）',
            '2026-07-01最大回撤统计日期'])
        self.assertEqual(wide.iloc[0]['2026-07-01近1月年化收益率（%）'], 10.0)
        self.assertEqual(wide.iloc[0]['2026-07-07近1月年化收益率（%）'], 11.0)


class TestExportFiles(unittest.TestCase):
    def test_export_multi_sheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = m.export_multi_sheet(
                {'2026-07-01': TestTransforms.D1, '2026-07-07': TestTransforms.D2},
                os.path.join(tmp, '多sheet.xlsx'),
            )
            self.assertTrue(os.path.exists(out))
            from openpyxl import load_workbook
            wb = load_workbook(out)
            # 规范 R（法律声明）：第一个 sheet 必须为法律声明页
            self.assertEqual(wb.sheetnames[0], '声明页')
            self.assertEqual(set(wb.sheetnames), {'声明页', '2026-07-01', '2026-07-07'})

    def test_export_multi_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = m.export_multi_file(
                {'2026-07-01': TestTransforms.D1, '2026-07-07': TestTransforms.D2},
                tmp,
                '任务A_导出',
            )
            self.assertEqual(len(paths), 2)
            for p in paths:
                self.assertTrue(os.path.exists(p))
                self.assertIn('任务A_导出_2026-07-', p)


class TestRegistryFallback(unittest.TestCase):
    def test_get_confirmed_mode_from_registry_graceful(self):
        # 注册表为空/不可用时降级返回 (None, None)，不抛异常
        mode, scheme = m.get_confirmed_mode_from_registry()
        self.assertIsNone(mode)
        self.assertIsNone(scheme)


if __name__ == '__main__':
    unittest.main()
