#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""test_check_report_conclusion - 检查报告结论一致性测试

验证：compliance_results（合规类规则，如 R013/R015/R016）失败应同 anomaly_results
一并纳入总体结论 / 严重度清单 / 摘要异常统计，避免"合规表显示未通过而结论判通过/有条件合格"
的自相矛盾。

版本: v1.0
创建日期: 2026-09-09
"""

__version__ = '1.0.0'

import os
import importlib.util
import sys
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.dirname(_BATCH_DIR)
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402


class TestCheckReportConclusionConsistency(unittest.TestCase):
    """结论 / 严重度 / 摘要统计应融合 compliance + anomaly 两桶结果"""

    def _mk_result(self, rid, severity, passed, category='compliance'):
        from check_rules.base_rule import CheckResult
        return CheckResult(
            rule_id=rid, rule_name=rid, severity=severity,
            category=category, passed=passed,
        )

    def _mk_report(self, compliance=None, anomaly=None):
        from check_rules.base_rule import CheckReport
        return CheckReport(
            data_file_path='test.xlsx',
            mode='auto',
            compliance_results=compliance or [],
            anomaly_results=anomaly or [],
            summary={'df': None, 'executed_rule_ids': [], 'planned_rule_ids': []},
        )

    def test_compliance_critical_failure_makes_conclusion_fail(self):
        """合规类严重失败（如 R015 存续状态）应判不合格"""
        report = self._mk_report(compliance=[self._mk_result('R015', 'critical', False)])
        self.assertEqual(report.conclusion, '不合格')

    def test_compliance_medium_failure_makes_conclusion_conditional(self):
        """合规类中等失败（如 R016 维度唯一性）应判有条件合格"""
        report = self._mk_report(compliance=[self._mk_result('R016', 'medium', False)])
        self.assertEqual(report.conclusion, '有条件合格')

    def test_compliance_all_pass_keeps_conclusion_green(self):
        """合规类全部通过 → 合格"""
        report = self._mk_report(compliance=[self._mk_result('R013', 'critical', True)])
        self.assertEqual(report.conclusion, '合格')

    def test_anomaly_critical_still_fails(self):
        """异常类失败仍按其严重度判定"""
        report = self._mk_report(
            anomaly=[self._mk_result('R077', 'medium', False, category='consistency')])
        self.assertEqual(report.conclusion, '有条件合格')

    def test_critical_count_considers_compliance(self):
        """critical_count 应统计合规类严重失败"""
        report = self._mk_report(compliance=[self._mk_result('R015', 'critical', False)])
        self.assertEqual(report.critical_count, 1)

    def test_conclusion_section_lists_compliance_critical(self):
        """结论章节的严重异常清单应包含合规类严重失败"""
        from check_report_generator import _build_conclusion_section
        report = self._mk_report(compliance=[self._mk_result('R015', 'critical', False)])
        text = '\n'.join(_build_conclusion_section(report))
        self.assertIn('严重异常清单', text)
        self.assertIn('R015', text)

    def test_summary_anomaly_stat_counts_compliance_failures(self):
        """摘要"异常统计"应计入合规类失败"""
        from check_report_generator import _build_summary
        import pandas as pd
        report = self._mk_report(compliance=[self._mk_result('R015', 'critical', False)])
        text = '\n'.join(_build_summary(report, pd.DataFrame({'a': [1]})))
        self.assertIn('共 1 类异常', text)


if __name__ == '__main__':
    unittest.main()
