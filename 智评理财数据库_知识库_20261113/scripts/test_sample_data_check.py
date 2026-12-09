#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_sample_data_check - 样例数据检查共享模块单元测试

覆盖：
  1. 取值归一（normalize_decision / normalize_verdict）
  2. 样例路径派生（sample_path_for / is_sample_path）
  3. 任务级样例标记（set/clear/is_sample_mode / sample_rows_of）
  4. 样例门禁（check_sample_gate）在各决策/结论组合下的放行/阻断
  5. 文件行为：export_unified_excel 的 sample_rows 参数不改变全量默认行为（签名存在性）
"""

import os
import sys
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _THIS_DIR)
sys.path.insert(0, os.path.join(_THIS_DIR, 'batch'))

import sample_data_check as sdc  # noqa: E402


def _clear():
    from confirmation_status import clear_all
    clear_all()


class TestNormalizeDecision(unittest.TestCase):
    def test_codes(self):
        self.assertEqual(sdc.normalize_decision('yes'), sdc.DECISION_YES)
        self.assertEqual(sdc.normalize_decision('no'), sdc.DECISION_NO)
        self.assertEqual(sdc.normalize_decision('Y'), sdc.DECISION_YES)
        self.assertEqual(sdc.normalize_decision('n'), sdc.DECISION_NO)

    def test_chinese(self):
        self.assertEqual(sdc.normalize_decision('是（导出前 30 条样例数据供确认）'), sdc.DECISION_YES)
        self.assertEqual(sdc.normalize_decision('否（跳过样例检查，直接全量导出）'), sdc.DECISION_NO)

    def test_unknown(self):
        self.assertIsNone(sdc.normalize_decision('随便'))
        self.assertIsNone(sdc.normalize_decision(''))
        self.assertIsNone(sdc.normalize_decision(None))


class TestNormalizeVerdict(unittest.TestCase):
    def test_codes(self):
        self.assertEqual(sdc.normalize_verdict('approved'), sdc.VERDICT_APPROVED)
        self.assertEqual(sdc.normalize_verdict('rejected'), sdc.VERDICT_REJECTED)

    def test_chinese(self):
        self.assertEqual(sdc.normalize_verdict('样例数据无误（继续全量导出）'), sdc.VERDICT_APPROVED)
        self.assertEqual(sdc.normalize_verdict('样例数据有误（暂停，待用户调整描述）'), sdc.VERDICT_REJECTED)

    def test_unknown(self):
        self.assertIsNone(sdc.normalize_verdict('不确定'))


class TestSamplePath(unittest.TestCase):
    def test_for(self):
        src = r'exports\demo\任务1_存续产品基本信息_20260630_导出_143022.xlsx'
        got = sdc.sample_path_for(src)
        self.assertTrue(got.endswith('_样例.xlsx'))
        self.assertIn('导出_143022', got)

    def test_idempotent(self):
        src = 'a_样例.xlsx'
        self.assertEqual(sdc.sample_path_for(src), src)

    def test_is_sample_path(self):
        self.assertTrue(sdc.is_sample_path('a_样例.xlsx'))
        self.assertFalse(sdc.is_sample_path('a_导出_20260101.xlsx'))


class TestSampleMode(unittest.TestCase):
    def test_set_clear(self):
        task = {}
        self.assertFalse(sdc.is_sample_mode(task))
        sdc.set_sample_mode(task, 30)
        self.assertTrue(sdc.is_sample_mode(task))
        self.assertEqual(sdc.sample_rows_of(task), 30)
        sdc.clear_sample_mode(task)
        self.assertFalse(sdc.is_sample_mode(task))
        self.assertNotIn(sdc.SAMPLE_TASK_FLAG, task)

    def test_none_task(self):
        self.assertFalse(sdc.is_sample_mode(None))
        sdc.set_sample_mode(None, 30)  # 不应抛错
        sdc.clear_sample_mode(None)

    def test_default_rows(self):
        task = {}
        sdc.set_sample_mode(task)
        self.assertEqual(sdc.sample_rows_of(task), sdc.SAMPLE_ROWS_DEFAULT)


class TestSampleGate(unittest.TestCase):
    def setUp(self):
        _clear()

    def tearDown(self):
        _clear()

    def test_sample_phase_exempt(self):
        task = {}
        sdc.set_sample_mode(task, 30)
        passed, reason = sdc.check_sample_gate(task, require_user_source=True)
        self.assertTrue(passed, reason)

    def test_interactive_missing_decision_blocks(self):
        passed, reason = sdc.check_sample_gate(task=None, require_user_source=True)
        self.assertFalse(passed)
        self.assertIn('是否导出样例数据检查', reason)

    def test_batch_missing_decision_passes(self):
        passed, reason = sdc.check_sample_gate(task=None, require_user_source=False)
        self.assertTrue(passed, reason)

    def test_decision_no_passes(self):
        sdc.record_decision(sdc.DECISION_NO, source='batch')
        passed, _ = sdc.check_sample_gate(task=None, require_user_source=True)
        self.assertTrue(passed)

    def test_decision_yes_without_verdict_blocks(self):
        sdc.record_decision(sdc.DECISION_YES, source='batch')
        passed, reason = sdc.check_sample_gate(task=None, require_user_source=True)
        self.assertFalse(passed)
        self.assertIn('尚未确认无误', reason)

    def test_decision_yes_rejected_blocks(self):
        sdc.record_decision(sdc.DECISION_YES, source='batch')
        sdc.record_verdict(False, note='中文字段缺失', source='batch')
        passed, _ = sdc.check_sample_gate(task=None, require_user_source=True)
        self.assertFalse(passed)

    def test_decision_yes_approved_passes(self):
        sdc.record_decision(sdc.DECISION_YES, source='batch')
        sdc.record_verdict(True, source='batch')
        passed, reason = sdc.check_sample_gate(task=None, require_user_source=True)
        self.assertTrue(passed, reason)

    def test_assert_raises(self):
        sdc.record_decision(sdc.DECISION_YES, source='batch')
        with self.assertRaises(sdc.SampleNotVerifiedError):
            sdc.assert_sample_gate(task=None, require_user_source=True)

    def test_assert_decision_missing_raises(self):
        with self.assertRaises(sdc.SampleDecisionMissingError):
            sdc.assert_sample_gate(task=None, require_user_source=True)


class TestExportSignature(unittest.TestCase):
    def test_export_unified_excel_accepts_sample_rows(self):
        import inspect
        import query_engine
        sig = inspect.signature(query_engine.export_unified_excel)
        self.assertIn('sample_rows', sig.parameters)
        self.assertIsNone(sig.parameters['sample_rows'].default)

    def test_dispatch_accepts_sample_mode(self):
        import inspect
        import task_router
        sig = inspect.signature(task_router.dispatch)
        self.assertIn('sample_mode', sig.parameters)
        self.assertIn('sample_rows', sig.parameters)
        self.assertFalse(sig.parameters['sample_mode'].default)
        self.assertEqual(sig.parameters['sample_rows'].default, 30)


if __name__ == '__main__':
    unittest.main(verbosity=2)
