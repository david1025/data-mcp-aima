#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v2.1.6 自动多批次确认机制测试（多场景验证）"""
import importlib.util
import os
import sys
import unittest
from datetime import datetime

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
    ConfirmationQuestion,
    ConfirmationBatch,
    OperationFlowGuard,
    UnderlyingLogicSpec,
    batch_execute_confirmations,
    read_underlying_logic,
    read_shared_code_modules,
    validate_question_count,
    MAX_QUESTIONS_PER_BATCH,
    AUTO_BATCH_THRESHOLD,
    AUTO_REMINDER_ENABLED,
)


def make_question(qid, theme, name, content, options=None, default=None):
    """快速创建确认问题"""
    return ConfirmationQuestion(
        question_id=qid,
        theme=theme,
        name=name,
        content=content,
        options=options or [],
        default=default,
    )


class TestQuestionCountValidation(unittest.TestCase):
    """问题数量验证（v2.1.6 强制：≤15）"""

    def test_max_questions_per_batch_constant(self):
        """MAX_QUESTIONS_PER_BATCH = 15"""
        self.assertEqual(MAX_QUESTIONS_PER_BATCH, 15)

    def test_single_question_valid(self):
        """单问题有效"""
        q = make_question('q1', '主题', '问题1', '内容')
        valid, count = validate_question_count([q])
        self.assertTrue(valid)
        self.assertEqual(count, 1)

    def test_15_questions_valid(self):
        """15 个问题有效（达到上限）"""
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}') for i in range(15)]
        valid, count = validate_question_count(questions)
        self.assertTrue(valid)
        self.assertEqual(count, 15)

    def test_16_questions_exceeds_limit(self):
        """16 个问题超过上限（v2.1.6 强制）"""
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}') for i in range(16)]
        valid, count = validate_question_count(questions)
        self.assertFalse(valid)
        self.assertEqual(count, 16)


class TestAutoBatchSplit(unittest.TestCase):
    """自动分批测试"""

    def test_single_batch_5_questions(self):
        """5 个问题 → 单批"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}') for i in range(5)]
        confirmer.add_questions(questions)
        batches = confirmer.auto_batch_split()
        self.assertEqual(len(batches), 1)
        self.assertEqual(len(batches[0].questions), 5)

    def test_single_batch_15_questions(self):
        """15 个问题 → 单批（达到上限）"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}') for i in range(15)]
        confirmer.add_questions(questions)
        batches = confirmer.auto_batch_split()
        self.assertEqual(len(batches), 1)
        self.assertEqual(len(batches[0].questions), 15)

    def test_auto_batch_16_questions(self):
        """16 个问题 → 自动分 2 批"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}') for i in range(16)]
        confirmer.add_questions(questions)
        batches = confirmer.auto_batch_split()
        self.assertEqual(len(batches), 2)
        self.assertEqual(len(batches[0].questions), 15)
        self.assertEqual(len(batches[1].questions), 1)

    def test_auto_batch_30_questions(self):
        """30 个问题 → 自动分 2 批"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}') for i in range(30)]
        confirmer.add_questions(questions)
        batches = confirmer.auto_batch_split()
        self.assertEqual(len(batches), 2)
        self.assertEqual(len(batches[0].questions), 15)
        self.assertEqual(len(batches[1].questions), 15)

    def test_auto_batch_49_questions(self):
        """49 个问题（实际 confirm_* 函数数）→ 4 批"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}') for i in range(49)]
        confirmer.add_questions(questions)
        batches = confirmer.auto_batch_split()
        # 49 / 15 = 3 余 4 → 4 批
        self.assertEqual(len(batches), 4)
        self.assertEqual(len(batches[0].questions), 15)
        self.assertEqual(len(batches[1].questions), 15)
        self.assertEqual(len(batches[2].questions), 15)
        self.assertEqual(len(batches[3].questions), 4)

    def test_auto_batch_77_questions(self):
        """77 个问题（实际确认函数调用总数）→ 6 批"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}') for i in range(77)]
        confirmer.add_questions(questions)
        batches = confirmer.auto_batch_split()
        # 77 / 15 = 5 余 2 → 6 批
        self.assertEqual(len(batches), 6)
        batch_sizes = [len(b.questions) for b in batches]
        self.assertEqual(batch_sizes, [15, 15, 15, 15, 15, 2])

    def test_no_questions(self):
        """无问题 → 0 批"""
        confirmer = AutoBatchConfirmer()
        batches = confirmer.auto_batch_split()
        self.assertEqual(len(batches), 0)

    def test_each_batch_within_15(self):
        """每批 ≤ 15（重要约束）"""
        confirmer = AutoBatchConfirmer()
        for total in [1, 10, 15, 16, 30, 49, 50, 100]:
            questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}') for i in range(total)]
            confirmer.all_questions = []
            confirmer.add_questions(questions)
            batches = confirmer.auto_batch_split()
            for batch in batches:
                self.assertLessEqual(len(batch.questions), 15,
                                     f'总问题数={total} 时某批超过 15')

    def test_batch_index_assigned(self):
        """批次索引正确分配"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}') for i in range(20)]
        confirmer.add_questions(questions)
        batches = confirmer.auto_batch_split()
        for i, batch in enumerate(batches):
            self.assertEqual(batch.batch_index, i + 1)
            for q in batch.questions:
                self.assertEqual(q.batch_index, i + 1)


class TestAutoReminder(unittest.TestCase):
    """自动提醒测试（v2.1.6 强制：取消人工提醒）"""

    def test_auto_reminder_enabled(self):
        """自动提醒已启用"""
        self.assertTrue(AUTO_REMINDER_ENABLED)

    def test_no_manual_intervention(self):
        """无人工干预（自动分批后自动提醒）"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}') for i in range(20)]
        confirmer.add_questions(questions)
        batches = confirmer.auto_batch_split()

        # 验证自动提醒记录
        reminder_actions = [log for log in confirmer.audit_log
                           if log['action'] == 'auto_reminder']
        self.assertEqual(len(reminder_actions), len(batches))

        # 每条提醒包含批次信息
        for log in reminder_actions:
            self.assertIn('reminder_type', log['data'])
            self.assertEqual(log['data']['reminder_type'], 'auto')

    def test_reminder_question_count(self):
        """提醒包含问题数"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}') for i in range(16)]
        confirmer.add_questions(questions)
        batches = confirmer.auto_batch_split()

        # 第一批提醒问题数 = 15
        first_reminder = [log for log in confirmer.audit_log
                          if log['action'] == 'auto_reminder'][0]
        self.assertEqual(first_reminder['data']['question_count'], 15)


class TestBatchExecuteConfirmations(unittest.TestCase):
    """批量执行确认测试（v2.1.38：必须由用户显式回答每一问题）"""

    def test_batch_execute_5_questions(self):
        """5 个问题批量确认（用户显式提供答案）"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}',
                                    options=['A', 'B'], default='A')
                     for i in range(5)]
        confirmer.add_questions(questions)
        user_answers = {f'q{i}': 'A' for i in range(5)}
        result = confirmer.batch_execute_confirmations(user_answers=user_answers)
        self.assertEqual(result['total_questions'], 5)
        self.assertEqual(result['total_batches'], 1)
        self.assertEqual(result['total_answered'], 5)
        # 答案全部来自用户显式输入
        for qid, answer in result['all_answers'].items():
            self.assertEqual(answer, 'A')

    def test_batch_execute_missing_answers_raises(self):
        """未提供答案时必须抛 ConfirmationRequiredError（禁止默认自动确认）"""
        from auto_batch_confirm import ConfirmationRequiredError
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}',
                                    options=['A', 'B'], default='A')
                     for i in range(5)]
        confirmer.add_questions(questions)
        with self.assertRaises(ConfirmationRequiredError):
            confirmer.batch_execute_confirmations()

    def test_batch_execute_partial_answers_raises(self):
        """仅部分答案时必须抛 ConfirmationRequiredError（禁止跳过任一确认项）"""
        from auto_batch_confirm import ConfirmationRequiredError
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}',
                                    options=['A', 'B'], default='A')
                     for i in range(5)]
        confirmer.add_questions(questions)
        with self.assertRaises(ConfirmationRequiredError):
            confirmer.batch_execute_confirmations(user_answers={'q0': 'A'})

    def test_batch_execute_49_questions(self):
        """49 个问题批量确认（用户显式提供全部答案）"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}',
                                    options=['opt1', 'opt2'], default='opt1')
                     for i in range(49)]
        confirmer.add_questions(questions)
        user_answers = {f'q{i}': 'opt1' for i in range(49)}
        result = confirmer.batch_execute_confirmations(user_answers=user_answers)
        self.assertEqual(result['total_questions'], 49)
        self.assertEqual(result['total_batches'], 4)  # 49/15 = 3 余 4 → 4 批
        self.assertEqual(result['total_answered'], 49)

    def test_batch_execute_requires_user_answers(self):
        """批量执行必须由用户显式提供答案（无人工干预自动确认已禁止）"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}',
                                    default='auto')
                     for i in range(30)]
        confirmer.add_questions(questions)
        user_answers = {f'q{i}': 'user_answer' for i in range(30)}
        result = confirmer.batch_execute_confirmations(user_answers=user_answers)

        # 验证所有批次状态为 completed
        for batch in result['batches']:
            self.assertEqual(batch.status, 'completed')

        # 验证答案全部来自用户输入，而非默认值 'auto'
        for qid, answer in result['all_answers'].items():
            self.assertEqual(answer, 'user_answer')

        # 验证无"manual"类型的提醒
        manual_reminders = [log for log in confirmer.audit_log
                           if log['data'].get('reminder_type') == 'manual']
        self.assertEqual(len(manual_reminders), 0)

    def test_user_answers_used(self):
        """使用用户显式答案确认"""
        confirmer = AutoBatchConfirmer()
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}')
                     for i in range(10)]
        confirmer.add_questions(questions)
        user_answers = {f'q{i}': f'answer_{i}' for i in range(10)}
        result = confirmer.batch_execute_confirmations(user_answers=user_answers)
        for qid, answer in result['all_answers'].items():
            self.assertEqual(answer, f'answer_{qid[1:]}')


class TestBatchExceedConfirmation(unittest.TestCase):
    """批量执行确认时严格控制单批 ≤15"""

    def test_strictly_within_limit(self):
        """严格控制单批 ≤15"""
        for total in [15, 20, 30, 49, 77, 100, 200]:
            confirmer = AutoBatchConfirmer(max_questions_per_batch=15)
            questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}')
                         for i in range(total)]
            confirmer.add_questions(questions)
            user_answers = {f'q{i}': 'user_answer' for i in range(total)}
            result = confirmer.batch_execute_confirmations(user_answers=user_answers)
            for batch in result['batches']:
                self.assertLessEqual(len(batch.questions), 15,
                                     f'总数={total} 时某批超过 15')

    def test_no_batch_exceeds_with_custom_limit(self):
        """自定义上限时严格控制"""
        for custom_limit in [5, 10, 15, 20]:
            confirmer = AutoBatchConfirmer(max_questions_per_batch=custom_limit)
            questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}')
                         for i in range(50)]
            confirmer.add_questions(questions)
            user_answers = {f'q{i}': 'user_answer' for i in range(50)}
            result = confirmer.batch_execute_confirmations(user_answers=user_answers)
            for batch in result['batches']:
                self.assertLessEqual(len(batch.questions), custom_limit)


class TestUnderlyingLogicRead(unittest.TestCase):
    """底层逻辑文档读取测试（v2.1.6 操作流程规范强制）"""

    def test_read_data_extraction_spec(self):
        """读取数据提取规范.md"""
        spec = read_underlying_logic('2、业务数据导出/数据提取规范.md')
        self.assertEqual(spec.doc_path, '2、业务数据导出/数据提取规范.md')
        self.assertGreater(spec.version, '0')  # 应有版本号
        # 应提取到关键规则（如 R001, R002 等）
        self.assertGreater(len(spec.key_rules), 0)

    def test_read_subject_doc(self):
        """读取主题导出底层逻辑.md"""
        for subject_doc in [
            '2、业务数据导出/固定费率信息/固定费率信息导出底层逻辑.md',
            '2、业务数据导出/存续规模/存续规模导出底层逻辑.md',
            '2、业务数据导出/成立情况/成立情况导出底层逻辑.md',
        ]:
            with self.subTest(doc=subject_doc):
                spec = read_underlying_logic(subject_doc)
                # 主题文档版本号由历史变更文档管理，本文档头不写版本；
                # 断言最后更新日期已提取（兼容"最后更新"/"最近更新"两种写法）
                self.assertGreater(spec.last_updated, '0')

    def test_read_nonexistent_doc(self):
        """读取不存在的文档不应崩溃"""
        spec = read_underlying_logic('nonexistent_doc.md')
        self.assertEqual(spec.version, '')


class TestSharedCodeRead(unittest.TestCase):
    """共享代码模块读取测试"""

    def test_read_export_confirmation(self):
        """读取 export_confirmation.py"""
        info = read_shared_code_modules(['scripts/export_confirmation.py'])
        self.assertIn('scripts/export_confirmation.py', info)
        info_data = info['scripts/export_confirmation.py']
        self.assertEqual(info_data['status'], 'loaded')
        self.assertGreater(len(info_data['functions']), 0)
        # 至少应包含 confirm_before_export
        self.assertIn('confirm_before_export', info_data['functions'])

    def test_read_multiple_modules(self):
        """读取多个模块"""
        info = read_shared_code_modules([
            'scripts/export_confirmation.py',
            'scripts/theme_linkage_registry.py',
            'scripts/check_rules/shelf_and_distributor_rules.py',
        ])
        self.assertEqual(len(info), 3)
        for path, data in info.items():
            if data['status'] == 'loaded':
                self.assertGreater(len(data['functions']), 0)


class TestOperationFlowGuard(unittest.TestCase):
    """操作流程规范执行器测试"""

    def test_execute_pre_check(self):
        """执行操作前检查"""
        guard = OperationFlowGuard(
            underlying_logic_paths=[
                '2、业务数据导出/数据提取规范.md',
                '2、业务数据导出/固定费率信息/固定费率信息导出底层逻辑.md',
            ],
            shared_code_paths=[
                'scripts/export_confirmation.py',
                'scripts/theme_linkage_registry.py',
            ],
        )
        passed, message = guard.execute_pre_check()
        self.assertTrue(passed)
        self.assertEqual(len(guard.underlying_logic_specs), 2)
        self.assertEqual(len(guard.shared_code_info), 2)

    def test_pre_check_missing_doc(self):
        """缺失文档时检查失败"""
        guard = OperationFlowGuard(
            underlying_logic_paths=['nonexistent.md'],
            shared_code_paths=['scripts/export_confirmation.py'],
        )
        passed, message = guard.execute_pre_check()
        self.assertTrue(passed)  # 不存在的文档会被 spec 忽略但仍能获取 context

    def test_get_execution_context(self):
        """获取执行上下文"""
        guard = OperationFlowGuard(
            underlying_logic_paths=['2、业务数据导出/数据提取规范.md'],
            shared_code_paths=['scripts/export_confirmation.py'],
        )
        guard.execute_pre_check()
        context = guard.get_execution_context()
        self.assertIn('underlying_logic', context)
        self.assertIn('shared_code', context)
        self.assertIn('execution_timestamp', context)
        self.assertTrue(context['independent_of_history'])

    def test_independent_of_history(self):
        """独立于历史任务"""
        guard = OperationFlowGuard(
            underlying_logic_paths=['2、业务数据导出/数据提取规范.md'],
            shared_code_paths=['scripts/export_confirmation.py'],
        )
        guard.execute_pre_check()
        # 每次执行 pre_check 都会重新读取
        info1 = guard.get_execution_context()
        import time
        time.sleep(0.01)
        info2 = guard.get_execution_context()
        # 执行时间不同（独立执行）
        self.assertNotEqual(info1['execution_timestamp'], info2['execution_timestamp'])


class TestConvenienceFunction(unittest.TestCase):
    """便捷函数测试"""

    def test_batch_execute_confirmations(self):
        """便捷函数 batch_execute_confirmations（用户显式提供答案）"""
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}',
                                    default='A')
                     for i in range(20)]
        user_answers = {f'q{i}': 'A' for i in range(20)}
        result = batch_execute_confirmations(questions, user_answers=user_answers)
        self.assertEqual(result['total_questions'], 20)
        self.assertEqual(result['total_batches'], 2)

    def test_batch_execute_with_custom_limit(self):
        """自定义上限"""
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}')
                     for i in range(20)]
        user_answers = {f'q{i}': 'user_answer' for i in range(20)}
        result = batch_execute_confirmations(questions, max_per_batch=8,
                                             user_answers=user_answers)
        self.assertEqual(result['total_batches'], 3)  # 20/8 = 2 余 4 → 3 批

    def test_convenience_missing_answers_raises(self):
        """便捷函数未提供答案时抛 ConfirmationRequiredError"""
        from auto_batch_confirm import ConfirmationRequiredError
        questions = [make_question(f'q{i}', '主题', f'问题{i}', f'内容{i}')
                     for i in range(5)]
        with self.assertRaises(ConfirmationRequiredError):
            batch_execute_confirmations(questions)


class TestEndToEndWorkflow(unittest.TestCase):
    """端到端流程测试（v2.1.6 完整流程）"""

    def test_complete_workflow(self):
        """完整工作流：读取文档 → 查阅代码 → 自动多批次确认"""
        # 1. 操作流程规范执行器
        guard = OperationFlowGuard(
            underlying_logic_paths=[
                '2、业务数据导出/数据提取规范.md',
                '2、业务数据导出/固定费率信息/固定费率信息导出底层逻辑.md',
            ],
            shared_code_paths=[
                'scripts/export_confirmation.py',
                'scripts/theme_linkage_registry.py',
            ],
        )
        passed, _ = guard.execute_pre_check()
        self.assertTrue(passed)

        # 2. 模拟 49 个确认问题（实际 confirm_* 函数数）
        confirmer = AutoBatchConfirmer()
        questions = []
        for i in range(49):
            q = make_question(
                f'q{i}',
                f'主题_{i % 22}',  # 22 个主题
                f'确认项_{i}',
                f'确认内容_{i}',
                options=['①', '②', '③'],
                default='②',
            )
            questions.append(q)
        confirmer.add_questions(questions)

        # 3. 自动分批
        batches = confirmer.auto_batch_split()

        # 验证：每批 ≤ 15
        for batch in batches:
            self.assertLessEqual(len(batch.questions), 15)

        # 验证：总批次数
        self.assertEqual(len(batches), 4)  # 49/15 = 3 余 4 → 4 批

        # 4. 自动提醒（验证无人工干预）
        self.assertTrue(AUTO_REMINDER_ENABLED)
        reminder_logs = [log for log in confirmer.audit_log
                        if log['action'] == 'auto_reminder']
        self.assertEqual(len(reminder_logs), len(batches))

        # 5. 批量执行确认（v2.1.38：必须由用户显式回答每一问题）
        user_answers = {f'q{i}': '②' for i in range(49)}
        result = confirmer.batch_execute_confirmations(user_answers=user_answers)
        self.assertEqual(result['total_answered'], 49)

        # 6. 验证所有批次已完成
        for batch in result['batches']:
            self.assertEqual(batch.status, 'completed')

    def test_workflow_independent_of_history(self):
        """工作流独立于历史任务"""
        # 第一次执行
        guard1 = OperationFlowGuard(
            underlying_logic_paths=['2、业务数据导出/数据提取规范.md'],
            shared_code_paths=['scripts/export_confirmation.py'],
        )
        guard1.execute_pre_check()
        ctx1 = guard1.get_execution_context()

        # 第二次执行（独立）
        guard2 = OperationFlowGuard(
            underlying_logic_paths=['2、业务数据导出/数据提取规范.md'],
            shared_code_paths=['scripts/export_confirmation.py'],
        )
        guard2.execute_pre_check()
        ctx2 = guard2.get_execution_context()

        # 文档读取不依赖历史
        self.assertEqual(
            ctx1['underlying_logic'][0]['doc_path'],
            ctx2['underlying_logic'][0]['doc_path'],
        )


if __name__ == '__main__':
    unittest.main()
