#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_check_fixes_multi_date - 底层逻辑修复 集成测试

覆盖（报错报告问题三/问题四 + 新功能检查语义）：
  - R020 统计日期字段展示检查：列名"包含"统计日期字段即通过（问题四修复）
  - verify_survival_filter 区间语义（问题三修复）：
      * 区间模式：结束日期 <= A1 判 DI-SURVIVAL-001；成立日期 > A4 判 DI-SURVIVAL-004
      * 区间模式：A1~A4 之间到期的产品不再误报（对应 R015 814 条误报场景）
      * 点模式行为不变（回归）
  - run_integrity_checks：context 传 survival_date_range 时执行存续校验（无 target_date 亦可）
  - _derive_check_spec_from_config：透传 survival_date_range / multi_point_dates（问题三链路）
运行：python -m pytest scripts/test_check_fixes_multi_date.py -v
"""
import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd

from data_integrity_checker import verify_survival_filter, run_integrity_checks
from check_rules.additional_rules import check_metric_date_field_presence
from check_rules.shelf_and_distributor_rules import check_nvm_calculate_date_complete
from query_engine import _derive_check_spec_from_config
from data_check_analyzer import run_data_check


def _df(rows, columns):
    return pd.DataFrame(rows, columns=columns)


def _r020_context():
    # R020 规则体内未使用 context 字段，提供最小对象即可
    return SimpleNamespace(product_scope={'field_scope': None})


class TestR020SubstringMatch(unittest.TestCase):
    """问题四修复：统计日期列名"包含"收益率统计日期/最大回撤统计日期即通过。"""

    def test_prefixed_stat_date_columns_pass(self):
        df = _df([
            ('P1', '2026-06-30', 10.0, '2026-06-30', 0.05),
            ('P2', '2026-06-30', 8.5, '2026-06-30', 0.06),
        ], ['登记编码', '2026-07-01收益率统计日期', '2026-07-01近1月年化收益率（%）',
            '2026-07-01最大回撤统计日期', '2026-07-01近1月最大回撤（%）'])
        result = check_metric_date_field_presence(df, _r020_context())
        self.assertTrue(result.passed, result.summary)

    def test_multi_date_prefixed_columns_pass(self):
        # 多统计日期横向宽表：多组带日期前缀的统计日期列 + 指标列
        df = _df([
            ('P1', '2026-06-30', 10.0, '2026-07-06', 11.0, '2026-06-30', 0.05, '2026-07-06', 0.04),
        ], ['登记编码', '2026-07-01收益率统计日期', '2026-07-01近1月年化收益率（%）',
            '2026-07-07收益率统计日期', '2026-07-07近1月年化收益率（%）',
            '2026-07-01最大回撤统计日期', '2026-07-01近1月最大回撤（%）',
            '2026-07-07最大回撤统计日期', '2026-07-07近1月最大回撤（%）'])
        result = check_metric_date_field_presence(df, _r020_context())
        self.assertTrue(result.passed, result.summary)

    def test_missing_stat_date_still_fails(self):
        # 只有指标列、没有任何统计日期列时仍应报异常
        df = _df([
            ('P1', 10.0),
        ], ['登记编码', '2026-07-01近1月年化收益率（%）'])
        result = check_metric_date_field_presence(df, _r020_context())
        self.assertFalse(result.passed)
        self.assertEqual(result.summary['total_anomalies'], 1)


class TestSurvivalRange(unittest.TestCase):
    """问题三修复：verify_survival_filter 区间语义。"""

    COLS = ['登记编码', '产品实际成立日期', '产品实际结束日期', '实际募集情况说明']

    def _sample(self):
        return _df([
            # A：A1~A4 之间到期（7/10），区间模式下不应误报（原 R015 814 条误报场景）
            ('A', '2026-01-01', '2026-07-10', '已成立'),
            # B：A1 之前已到期（6/30），应报 DI-SURVIVAL-001
            ('B', '2026-01-01', '2026-06-30', '已成立'),
            # C：A4 之后才成立（7/25），应报 DI-SURVIVAL-004
            ('C', '2026-07-25', None, '已成立'),
            # D：全程存续，合规
            ('D', '2026-01-01', None, '已成立'),
        ], self.COLS)

    def test_range_mode_ignores_mid_range_ended(self):
        result = verify_survival_filter(
            df=self._sample(),
            target_date='',                       # 区间模式下不使用 target_date
            survival_type='range',
            date_range=('2026-07-01', '2026-07-21'),
        )
        codes = {i.code for i in result.issues}
        self.assertIn('DI-SURVIVAL-001', codes)   # B：6/30 到期
        self.assertIn('DI-SURVIVAL-004', codes)   # C：7/25 成立
        # 恰好 2 条异常：A（区间内到期）与 D（全程存续）均不应被判异常
        self.assertEqual(len(result.issues), 2)
        self.assertFalse(result.passed)

    def test_range_mode_expired_before_a1_count(self):
        result = verify_survival_filter(
            df=self._sample(),
            target_date='',
            survival_type='range',
            date_range=('2026-07-01', '2026-07-21'),
        )
        issue_001 = [i for i in result.issues if i.code == 'DI-SURVIVAL-001']
        self.assertEqual(len(issue_001), 1)
        self.assertIn('2026-07-01', issue_001[0].message)   # 消息应体现区间起点 A1

    def test_point_mode_unchanged(self):
        # 回归：点模式仍按 target_date 判定（结束日期 < target 报 001）
        result = verify_survival_filter(
            df=self._sample(),
            target_date='2026-07-21',
            survival_type='point',
            date_range=None,
        )
        codes = {i.code for i in result.issues}
        self.assertIn('DI-SURVIVAL-001', codes)   # A、B 均 < 7/21
        self.assertNotIn('DI-SURVIVAL-004', codes)


class TestRunIntegrityChecksRange(unittest.TestCase):
    def test_context_survival_date_range_runs_check(self):
        df = _df([
            ('B', '2026-01-01', '2026-06-30', '已成立'),
            ('D', '2026-01-01', None, '已成立'),
        ], ['登记编码', '产品实际成立日期', '产品实际结束日期', '实际募集情况说明'])
        results = run_integrity_checks(
            df=df,
            context={
                'survival_type': 'range',
                'survival_date_range': ('2026-07-01', '2026-07-21'),
                'dimension': 'sub',
                'required_fields': ['登记编码'],
            },
        )
        by_name = {r.check_name: r for r in results}
        self.assertIn('存续过滤校验', by_name)
        self.assertFalse(by_name['存续过滤校验'].passed)


class TestDeriveCheckSpecPropagation(unittest.TestCase):
    """问题三链路：overview_config 中区间范围/多日期透传至检查上下文。"""

    def test_propagates_range_and_multi_dates(self):
        config = {
            'product_dimension': 'sub',
            'target_date': '2026-07-21',
            'survival_type': 'range',
            'survival_date_range': ('2026-07-01', '2026-07-21'),
            'multi_point_dates': ['2026-07-01', '2026-07-07', '2026-07-14', '2026-07-21'],
        }
        spec = _derive_check_spec_from_config(config)
        scope = spec['product_scope']
        self.assertEqual(scope['survival_type'], 'range')
        self.assertEqual(scope['survival_date_range'], ('2026-07-01', '2026-07-21'))
        self.assertEqual(scope['multi_point_dates'],
                         ['2026-07-01', '2026-07-07', '2026-07-14', '2026-07-21'])

    def test_propagates_range_from_extra(self):
        config = {'survival_type': 'range'}
        spec = _derive_check_spec_from_config(
            config,
            overview_extra_info={'survival_date_range': ('2026-07-01', '2026-07-21')},
        )
        self.assertEqual(spec['product_scope']['survival_date_range'],
                         ('2026-07-01', '2026-07-21'))

    def test_point_mode_unaffected(self):
        config = {'survival_type': 'point', 'target_date': '2026-07-21'}
        spec = _derive_check_spec_from_config(config)
        scope = spec['product_scope']
        self.assertEqual(scope['survival_type'], 'point')
        self.assertNotIn('survival_date_range', scope)


class TestR074HorizontalStatDate(unittest.TestCase):
    """R074 统计日期字段完整性：识别单Sheet横向格式的日期前缀统计日期列。"""

    def _ctx(self):
        return SimpleNamespace()

    def test_horizontal_prefixed_stat_date_columns_pass(self):
        # 横向扩展格式：'2026-07-01收益率统计日期' 应被识别为统计日期字段
        df = _df([
            ('P1', '2026-06-30', 10.0),
        ], ['登记编码', '2026-07-01收益率统计日期', '2026-07-01近1月年化收益率（%）'])
        result = check_nvm_calculate_date_complete(df, self._ctx())
        self.assertTrue(result.passed, result.summary)

    def test_multi_date_horizontal_columns_pass(self):
        df = _df([
            ('P1', '2026-06-30', 10.0, '2026-07-06', 11.0),
        ], ['登记编码', '2026-07-01收益率统计日期', '2026-07-01近1月年化收益率（%）',
            '2026-07-07收益率统计日期', '2026-07-07近1月年化收益率（%）'])
        result = check_nvm_calculate_date_complete(df, self._ctx())
        self.assertTrue(result.passed, result.summary)

    def test_vertical_stat_date_column_still_pass(self):
        # 回归：单Sheet纵向格式的"统计日期"列仍应通过
        df = _df([
            ('P1', '2026-07-01', 10.0),
        ], ['登记编码', '统计日期', '近1月年化收益率（%）'])
        result = check_nvm_calculate_date_complete(df, self._ctx())
        self.assertTrue(result.passed, result.summary)

    def test_metric_without_stat_date_still_fails(self):
        # 只有指标列、无任何统计日期字段时仍应报异常
        df = _df([
            ('P1', 10.0),
        ], ['登记编码', '近1月年化收益率（%）'])
        result = check_nvm_calculate_date_complete(df, self._ctx())
        self.assertFalse(result.passed)
        self.assertEqual(result.summary['anomaly_count'], 1)


class TestAnalyzerIntegrityRangePropagation(unittest.TestCase):
    """数据检查分析器完整性校验：上下文透传 survival_date_range（v1.1 区间语义）。

    回归场景：run_data_check 构建 _integrity_context 时曾仅传 target_date/survival_type，
    导致单Sheet横向模式下 DI-SURVIVAL-001 对"A1~A4 区间内到期"产品按 A4 时点误报 750 条。
    """

    SPEC_RANGE = {'product_scope': {
        'survival_type': 'range',
        'survival_date_range': ('2026-07-01', '2026-07-21'),
        'target_date': '2026-07-21',
        'dimension': 'sub',
    }}

    def _run(self, rows, cols):
        import tempfile
        df = _df(rows, cols)
        with tempfile.TemporaryDirectory() as d:
            csv_path = os.path.join(d, 'sample.csv')
            df.to_csv(csv_path, index=False, encoding='utf-8-sig')
            report = run_data_check(
                data_file_path=csv_path,
                requirement_spec=self.SPEC_RANGE,
                output_dir=d,
                mode='auto',
            )
            integrity = (report.summary or {}).get('integrity_check') or {}
            return {i.get('问题代码') for i in integrity.get('issues', [])}

    def test_mid_range_expired_not_flagged(self):
        # 区间内到期（7/10 > A1）：区间模式下合规，不应报 DI-SURVIVAL-001
        codes = self._run([
            ('A', '2026-01-01', '2026-07-10', '已成立'),
            ('D', '2026-01-01', '', '已成立'),
        ], ['登记编码', '产品实际成立日期', '产品实际结束日期', '实际募集情况说明'])
        self.assertNotIn('DI-SURVIVAL-001', codes)

    def test_pre_a1_expired_still_flagged(self):
        # 回归：A1 之前到期（6/30）在区间模式下仍应报 DI-SURVIVAL-001
        codes = self._run([
            ('B', '2026-01-01', '2026-06-30', '已成立'),
        ], ['登记编码', '产品实际成立日期', '产品实际结束日期', '实际募集情况说明'])
        self.assertIn('DI-SURVIVAL-001', codes)


if __name__ == '__main__':
    unittest.main()
