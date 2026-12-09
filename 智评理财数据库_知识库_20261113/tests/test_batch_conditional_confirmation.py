#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""test_batch_conditional_confirmation - 批量预置接入确认项「条件依赖/互斥分批」单元测试

覆盖：
  1. build_checklist_batches / build_questions_from_checklist：先触发项、后条件项，
     不生效条件项不进入批次；
  2. AutoBatchConfirmer.load_checklist：加载条件感知批次后不再机械重切；
  3. confirmation_inference 条件感知：infer_unconfirmed_confirmations /
     build_confirmation_checklist_text / filter_applicable_confirmations。

运行方式：
  python -m pytest tests/test_batch_conditional_confirmation.py -v
"""
import importlib.util
import os
import sys
import unittest

SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts')
_KB_PATH_FILE = os.path.join(SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

from auto_batch_confirm import (
    AutoBatchConfirmer,
    build_checklist_batches,
    build_questions_from_checklist,
    MAX_QUESTIONS_PER_BATCH,
)


def _flat_names(batches):
    return [q.name for b in batches for q in b.questions]


class TestChecklistBatches(unittest.TestCase):
    def test_no_inapplicable_item(self):
        """已选子产品维度 → 母产品维度销售对象口径不进入批次"""
        batches = build_checklist_batches(
            ['申赎情况确认项'],
            {'产品维度': '①子产品维度（默认，一行对应一个 sub_id）'})
        self.assertNotIn('母产品维度销售对象口径', _flat_names(batches))

    def test_trigger_precedes_dependent(self):
        """触发项（产品维度）批次序号 < 条件项批次序号"""
        batches = build_checklist_batches(['申赎情况确认项'], {'产品维度': '②母产品维度'})
        pos = {}
        for bi, b in enumerate(batches, 1):
            for q in b.questions:
                pos.setdefault(q.name, bi)
        self.assertIn('产品维度', pos)
        self.assertIn('母产品维度销售对象口径', pos)
        self.assertLess(pos['产品维度'], pos['母产品维度销售对象口径'])

    def test_batch_size_capped_by_checklist_max(self):
        """单批不超过清单 MAX_BATCH_SIZE 与自定义上限的较小值"""
        batches = build_checklist_batches(
            ['申赎情况确认项', '规模确认项', '非标资产确认项'],
            None, max_questions_per_batch=MAX_QUESTIONS_PER_BATCH)
        for b in batches:
            self.assertLessEqual(len(b.questions), 10)

    def test_question_ids_unique(self):
        batches = build_checklist_batches(['申赎情况确认项', '规模确认项'])
        ids = [q.question_id for b in batches for q in b.questions]
        self.assertEqual(len(ids), len(set(ids)))

    def test_questions_flat_matches_batches(self):
        batches = build_checklist_batches(['申赎情况确认项'])
        names = _flat_names(batches)
        flat = [q.name for q in build_questions_from_checklist(['申赎情况确认项'])]
        self.assertEqual(names, flat)


class TestAutoBatchConfirmerLoadChecklist(unittest.TestCase):
    def test_load_checklist_sets_batches(self):
        confirmer = AutoBatchConfirmer()
        batches = confirmer.load_checklist(['申赎情况确认项'], {'产品维度': '①子产品维度'})
        self.assertEqual(batches, confirmer.batches)
        self.assertGreater(len(confirmer.batches), 0)
        self.assertNotIn('母产品维度销售对象口径', _flat_names(confirmer.batches))

    def test_execute_reuses_loaded_batches(self):
        """load_checklist 后 batch_execute 复用批次，不再机械重切"""
        confirmer = AutoBatchConfirmer()
        confirmer.load_checklist(['申赎情况确认项'], {'产品维度': '①子产品维度'})
        loaded = [len(b.questions) for b in confirmer.batches]
        answers = {q.question_id: 'A' for b in confirmer.batches for q in b.questions}
        result = confirmer.batch_execute_confirmations(user_answers=answers)
        self.assertEqual([len(b.questions) for b in result['batches']], loaded)

    def test_auto_remind_on_load(self):
        confirmer = AutoBatchConfirmer()
        confirmer.load_checklist(['申赎情况确认项'])
        remind = [log for log in confirmer.audit_log if log['action'] == 'auto_reminder']
        self.assertEqual(len(remind), len(confirmer.batches))


class TestInferenceConditional(unittest.TestCase):
    def setUp(self):
        from confirmation_status import clear_all
        clear_all()

    def test_unconfirmed_filters_inapplicable(self):
        from confirmation_inference import infer_unconfirmed_confirmations
        task = {'任务分类': '申赎情况', '任务内容': '导出申赎情况'}
        # 触发项未确认（未传 answers）→ 保守保留
        self.assertIn('唯一性检查统计日期类型', infer_unconfirmed_confirmations(task))
        # 触发项确认选①（不含统计日期）→ 剔除
        self.assertNotIn(
            '唯一性检查统计日期类型',
            infer_unconfirmed_confirmations(
                task, answers={'唯一性检查字段组合': '①登记编码+发行机构销售代码'}))

    def test_filter_applicable_confirmations(self):
        from confirmation_inference import filter_applicable_confirmations
        items = {'唯一性检查统计日期类型', '产品维度'}
        kept = filter_applicable_confirmations(
            items, {'唯一性检查字段组合': '②登记编码'})
        self.assertNotIn('唯一性检查统计日期类型', kept)
        self.assertIn('产品维度', kept)

    def test_checklist_text_marks_skipped(self):
        from confirmation_inference import build_confirmation_checklist_text
        task = {'序号': 1, '任务分类': '申赎情况', '任务主题': '申赎导出',
                '任务内容': '导出申赎情况'}
        text = build_confirmation_checklist_text(
            task, answers={'唯一性检查字段组合': '①登记编码+发行机构销售代码'})
        self.assertIn('因互斥/条件不生效而未提问', text)
        self.assertIn('唯一性检查统计日期类型', text)
        # 通用确认项列表中不再单列该项
        self.assertNotIn('- ☐ **唯一性检查统计日期类型**', text)


if __name__ == '__main__':
    unittest.main()
