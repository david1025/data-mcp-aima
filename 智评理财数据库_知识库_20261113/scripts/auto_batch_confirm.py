#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
auto_batch_confirm - 自动多批次确认机制

版本: v1.1
创建日期: 2026-07-26
更新日期: 2026-09-24（v1.1：接入确认项权威清单的条件依赖/互斥分批）

本模块实现：
  1. 单次确认问题数量上限：15 个
  2. 自动多批次拆分：超过 15 个时自动分批
  3. 取消人工提醒 → 自动提醒功能
  4. 操作流程规范：所有数据库操作前必须读取底层逻辑文档和共享代码
  5. 条件感知批次（v1.1）：从确认项权威清单加载"先触发项、后仍适用的条件项"批次，
     已判定不生效（互斥）的条件项不再进入批次（见"确认项权威清单 → 条件感知批次"节）

API：
  - AutoBatchConfirmer（自动分批确认器）；.load_checklist() 加载条件感知批次
  - batch_execute_confirmations（批量执行确认，必须由用户显式回答每一问题）
  - build_checklist_batches / build_questions_from_checklist（清单→条件感知批次/问题）
  - read_underlying_logic（读取底层逻辑文档）
  - read_shared_code_modules（读取共享代码模块）
  - validate_question_count（验证问题数量）

设计原则（v2.1.38 安全加固）：
  - 单次确认问题 ≤ 15 个
  - 自动分批（无需人工干预）
  - 自动提醒（无需人工提醒）
  - 操作流程独立（不受历史任务影响）
  - 所有确认项必须由用户显式回答，禁止按默认值/首个选项自动确认
"""

import os
import sys
import re
import json
from typing import List, Dict, Optional, Tuple, Any
from datetime import datetime
from dataclasses import dataclass, field


# ============================================================
# 配置常量
# ============================================================

# 单次确认问题上限
MAX_QUESTIONS_PER_BATCH = 15

# 自动多批次启用的阈值（超过此数量触发自动分批）
AUTO_BATCH_THRESHOLD = 15

# 操作流程规范：是否强制读取底层逻辑文档
REQUIRE_READ_UNDERLYING_LOGIC = True

# 操作流程规范：是否强制读取共享代码模块
REQUIRE_READ_SHARED_CODE = True

# 操作流程规范：是否独立于历史任务
INDEPENDENT_OF_HISTORY = True

# 取消人工提醒：是否使用自动提醒
AUTO_REMINDER_ENABLED = True


# ============================================================
# 数据类
# ============================================================

class ConfirmationRequiredError(RuntimeError):
    """确认项未被用户显式回答时抛出（v2.1.38 新增）

    批量执行确认必须由用户显式提供每一问题的答案；
    禁止默认按 default/首个选项自动确认。
    """

    def __init__(self, missing: List[str]):
        self.missing = missing
        super().__init__(
            f'以下确认项必须由用户显式回答，未提供答案: {missing}'
        )


@dataclass
class ConfirmationQuestion:
    """单个确认问题"""
    question_id: str                 # 问题唯一ID
    theme: str                        # 主题
    name: str                         # 确认项名称
    content: str                      # 确认项内容
    options: List[str] = field(default_factory=list)  # 选项列表
    default: Optional[str] = None    # 默认选项
    required: bool = True             # 是否必填
    batch_index: int = 0              # 所属批次（0=未分配）


@dataclass
class ConfirmationBatch:
    """确认批次（≤15 个问题）"""
    batch_index: int                  # 批次编号（从 1 开始）
    questions: List[ConfirmationQuestion] = field(default_factory=list)
    confirmed_answers: Dict[str, str] = field(default_factory=dict)
    status: str = 'pending'          # pending / in_progress / completed / cancelled
    created_at: str = ''
    completed_at: str = ''


@dataclass
class UnderlyingLogicSpec:
    """底层逻辑文档规范"""
    doc_path: str                     # 文档路径
    doc_type: str                     # 文档类型（export / checklist / rule）
    related_code_modules: List[str]   # 相关共享代码模块
    key_functions: List[str]          # 关键函数
    key_rules: List[str]              # 关键规则
    version: str = ''                 # 文档版本
    last_updated: str = ''            # 最后更新时间


# ============================================================
# 底层逻辑文档读取（操作流程规范要求）
# ============================================================

def read_underlying_logic(doc_path: str) -> UnderlyingLogicSpec:
    """读取底层逻辑文档

    Args:
        doc_path: 文档路径

    Returns:
        UnderlyingLogicSpec: 底层逻辑规范
    """
    spec = UnderlyingLogicSpec(
        doc_path=doc_path,
        doc_type='export',
        related_code_modules=[],
        key_functions=[],
        key_rules=[],
    )

    if not os.path.exists(doc_path):
        return spec

    try:
        with open(doc_path, encoding='utf-8') as f:
            content = f.read()

        # 提取版本号（优先块引用 `> **版本**：vX.Y`，回退标题行内 `# XXX vX.Y`）
        version_match = re.search(r'>\s*\*\*版本\*\*[：:]\s*[vV]?([\d.]+)', content)
        if not version_match:
            version_match = re.search(r'# [^\n]*?[vV]([\d.]+)', content)
        if version_match:
            spec.version = version_match.group(1)

        # 提取最后更新日期（兼容"最后更新"/"最近更新"两种写法）
        last_updated_match = re.search(r'\*\*(?:最后更新|最近更新)\*\*[：:]\s*(\d{4}-\d{2}-\d{2})', content)
        if last_updated_match:
            spec.last_updated = last_updated_match.group(1)

        # 提取关键函数（代码示例中的函数名）
        func_pattern = re.compile(r'def\s+(\w+)\s*\(')
        spec.key_functions = list(set(func_pattern.findall(content)))

        # 提取关键规则（R 编号）
        rule_pattern = re.compile(r'(R\d{3})\b')
        spec.key_rules = sorted(set(rule_pattern.findall(content)))

    except Exception:
        pass

    return spec


def read_shared_code_modules(module_paths: List[str]) -> Dict[str, Any]:
    """读取共享代码模块

    Args:
        module_paths: 模块路径列表

    Returns:
        各模块的关键信息字典
    """
    result = {}

    for module_path in module_paths:
        if not os.path.exists(module_path):
            result[module_path] = {'status': 'not_found', 'functions': []}
            continue

        try:
            with open(module_path, encoding='utf-8') as f:
                content = f.read()

            import ast
            tree = ast.parse(content)

            functions = [node.name for node in ast.walk(tree)
                        if isinstance(node, ast.FunctionDef)]

            classes = [node.name for node in ast.walk(tree)
                      if isinstance(node, ast.ClassDef)]

            constants = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign):
                    # ast.Assign 是 targets（复数），不是 target
                    target_list = node.targets if hasattr(node, 'targets') else []
                    for t in target_list:
                        # 单个 Name 对象
                        if isinstance(t, ast.Name) and t.id.isupper():
                            constants.append(t.id)
                        # Tuple 解构: a, b = 1, 2
                        elif isinstance(t, ast.Tuple):
                            for elt in t.elts:
                                if isinstance(elt, ast.Name) and elt.id.isupper():
                                    constants.append(elt.id)

            result[module_path] = {
                'status': 'loaded',
                'functions': functions,
                'classes': classes,
                'constants': constants,
                'line_count': len(content.split('\n')),
            }

        except Exception as e:
            result[module_path] = {'status': 'error', 'error': str(e)}

    return result


# ============================================================
# 验证问题数量
# ============================================================

def validate_question_count(questions: List[ConfirmationQuestion]) -> Tuple[bool, int]:
    """验证问题数量

    Args:
        questions: 问题列表

    Returns:
        (is_valid, count)
    """
    count = len(questions)
    is_valid = count <= MAX_QUESTIONS_PER_BATCH
    return is_valid, count


# ============================================================
# 自动多批次确认机制
# ============================================================

class AutoBatchConfirmer:
    """自动分批确认器

    设计原则：
      - 单次确认问题 ≤ 15 个
      - 自动分批（无需人工干预）
      - 自动提醒（无需人工提醒）
      - 操作流程独立（不受历史任务影响）
      - v2.1.38：所有确认项必须由用户显式回答，禁止自动确认
    """

    def __init__(self, max_questions_per_batch: int = MAX_QUESTIONS_PER_BATCH):
        self.max_questions_per_batch = max_questions_per_batch
        self.batches: List[ConfirmationBatch] = []
        self.all_questions: List[ConfirmationQuestion] = []
        self.audit_log: List[Dict] = []

    def add_question(self, question: ConfirmationQuestion):
        """添加问题"""
        self.all_questions.append(question)

    def add_questions(self, questions: List[ConfirmationQuestion]):
        """批量添加问题"""
        self.all_questions.extend(questions)

    def auto_batch_split(self) -> List[ConfirmationBatch]:
        """自动分批

        Returns:
            List[ConfirmationBatch]: 分批结果
        """
        self.batches = []

        if not self.all_questions:
            return self.batches

        # 计算批次数
        total = len(self.all_questions)
        batch_size = self.max_questions_per_batch
        num_batches = (total + batch_size - 1) // batch_size

        # 自动分批
        for i in range(num_batches):
            start = i * batch_size
            end = min(start + batch_size, total)
            batch_questions = self.all_questions[start:end]

            # 分配批次索引
            for q in batch_questions:
                q.batch_index = i + 1

            batch = ConfirmationBatch(
                batch_index=i + 1,
                questions=batch_questions,
                created_at=datetime.now().isoformat(),
            )
            self.batches.append(batch)

            # 自动提醒
            self._auto_remind(batch)

        # 审计日志
        self._audit('auto_batch_split', {
            'total_questions': total,
            'batch_count': num_batches,
            'batch_size': batch_size,
            'questions_per_batch': [len(b.questions) for b in self.batches],
        })

        return self.batches

    def _auto_remind(self, batch: ConfirmationBatch):
        """自动提醒（无人工干预）

        Args:
            batch: 当前批次
        """
        if not AUTO_REMINDER_ENABLED:
            return

        reminder_info = {
            'timestamp': datetime.now().isoformat(),
            'batch_index': batch.batch_index,
            'question_count': len(batch.questions),
            'questions': [
                {
                    'id': q.question_id,
                    'theme': q.theme,
                    'name': q.name,
                }
                for q in batch.questions
            ],
            'reminder_type': 'auto',  # 自动提醒
        }

        batch.status = 'reminded'
        self.audit_log.append({
            'action': 'auto_reminder',
            'data': reminder_info,
        })

    def simulate_confirm_batch(self, batch_index: int, answers: Dict[str, str]):
        """模拟确认批次（用于测试）

        Args:
            batch_index: 批次编号
            answers: 问题ID → 答案
        """
        batch = self.batches[batch_index - 1]
        batch.confirmed_answers = answers
        batch.status = 'completed'
        batch.completed_at = datetime.now().isoformat()

        self._audit('simulate_confirm_batch', {
            'batch_index': batch_index,
            'answer_count': len(answers),
        })

    def batch_execute_confirmations(self, user_answers: Optional[Dict[str, str]] = None) -> Dict:
        """批量执行全部确认（必须由用户显式回答每一问题）

        v2.1.38 安全加固：不再支持默认按 default/首个选项自动确认。
        未提供的确认项将抛出 ConfirmationRequiredError，禁止跳过。

        Args:
            user_answers: 用户显式提供的答案字典 {question_id: answer}。
                None 或缺失项将抛 ConfirmationRequiredError。

        Returns:
            完整的确认结果

        Raises:
            ConfirmationRequiredError: 存在未由用户显式回答的问题
        """
        # 自动分批（若已通过 load_checklist 加载了条件感知批次，则复用不再切块）
        if not self.batches:
            self.auto_batch_split()

        user_answers = user_answers or {}

        # 校验：所有必填问题必须由用户显式回答
        missing = [
            q.question_id
            for batch in self.batches
            for q in batch.questions
            if q.question_id not in user_answers
        ]
        if missing:
            raise ConfirmationRequiredError(missing)

        # 逐批确认（答案全部来自用户显式输入）
        all_answers = {}

        for batch in self.batches:
            answers = {
                q.question_id: user_answers[q.question_id]
                for q in batch.questions
            }

            batch.confirmed_answers = answers
            batch.status = 'completed'
            batch.completed_at = datetime.now().isoformat()

            all_answers.update(answers)

        self._audit('batch_execute_confirmations', {
            'total_batches': len(self.batches),
            'total_answered': len(all_answers),
        })

        return {
            'total_questions': len(self.all_questions),
            'total_batches': len(self.batches),
            'total_answered': len(all_answers),
            'all_answers': all_answers,
            'batches': self.batches,
        }

    def _audit(self, action: str, data: Dict):
        """审计日志"""
        self.audit_log.append({
            'action': action,
            'timestamp': datetime.now().isoformat(),
            'data': data,
        })

    def get_summary(self) -> Dict:
        """获取批次汇总"""
        return {
            'total_questions': len(self.all_questions),
            'total_batches': len(self.batches),
            'max_questions_per_batch': self.max_questions_per_batch,
            'batch_details': [
                {
                    'batch_index': b.batch_index,
                    'question_count': len(b.questions),
                    'status': b.status,
                    'answered_count': len(b.confirmed_answers),
                }
                for b in self.batches
            ],
            'audit_log_count': len(self.audit_log),
        }

    def load_checklist(self, active_topics=None, answers=None) -> List[ConfirmationBatch]:
        """从确认项权威清单加载"条件感知"批次（v1.1 新增）。

        顺序：先触发项、后仍适用的条件项（不生效项已被剔除）；批次结构保留
        （触发项与条件项不共批）。加载后 `batch_execute_confirmations` 直接复用，
        不再重新机械切块。
        """
        self.batches = build_checklist_batches(active_topics, answers, self.max_questions_per_batch)
        self.all_questions = [q for b in self.batches for q in b.questions]
        for batch in self.batches:
            self._auto_remind(batch)
        self._audit('load_checklist', {
            'total_questions': len(self.all_questions),
            'batch_count': len(self.batches),
        })
        return self.batches


# ============================================================
# 确认项权威清单 → 条件感知批次（v1.1 新增）
# ============================================================
# 背景：批量任务表预置/交互式确认的问题来源于 scripts/confirmation_checklist.py 的
#   权威清单。原 auto_batch_confirm 仅按固定上限机械切块，不感知"前置选择的答案决定
#   后续项是否适用"的互斥关系。本节把清单的 get_conditional_batches 接入批量确认：
#     - 先问触发项、后问仍适用的条件项，二者不共批；
#     - 已判定不生效的条件项不再进入批次（不向用户提问）。

def build_questions_from_checklist(active_topics=None, answers=None) -> List[ConfirmationQuestion]:
    """从确认项清单构建（扁平、按"先触发项后条件项"排序、已过滤不生效项）的问题列表。"""
    questions: List[ConfirmationQuestion] = []
    for batch in build_checklist_batches(active_topics, answers):
        questions.extend(batch.questions)
    return questions


def build_checklist_batches(active_topics=None,
                            answers=None,
                            max_questions_per_batch: int = MAX_QUESTIONS_PER_BATCH) -> List[ConfirmationBatch]:
    """按确认项权威清单生成条件感知批次。

    Args:
        active_topics: 激活的确认主题列表（None 表示仅通用确认项）
        answers: 已确认的触发项取值 {确认项名称: 取值}；用于剔除不生效条件项
        max_questions_per_batch: 单批上限（受清单 MAX_BATCH_SIZE 约束，取二者较小值）

    Returns:
        List[ConfirmationBatch]：先触发项、后条件项、不生效项已剔除的批次
    """
    from confirmation_checklist import get_conditional_batches, MAX_BATCH_SIZE

    size = max(1, min(max_questions_per_batch, MAX_BATCH_SIZE))
    checklist_batches = get_conditional_batches(active_topics, answers, size)

    batches: List[ConfirmationBatch] = []
    seen = set()
    for bi, items in enumerate(checklist_batches, 1):
        questions = []
        for item in items:
            qid = item.name
            if qid in seen:
                qid = f'{item.theme}::{item.name}'
            seen.add(qid)
            questions.append(ConfirmationQuestion(
                question_id=qid,
                theme=item.theme,
                name=item.name,
                content=item.content,
            ))
        batches.append(ConfirmationBatch(
            batch_index=bi,
            questions=questions,
            created_at=datetime.now().isoformat(),
        ))
    return batches


# ============================================================
# 操作流程规范执行器
# ============================================================

class OperationFlowGuard:
    """操作流程规范执行器

    强制要求：
      1. 操作前必须读取底层逻辑文档
      2. 操作前必须读取共享代码模块
      3. 操作过程必须独立（不受历史任务影响）
      4. 自动多批次确认
    """

    def __init__(self,
                 underlying_logic_paths: List[str],
                 shared_code_paths: List[str]):
        self.underlying_logic_paths = underlying_logic_paths
        self.shared_code_paths = shared_code_paths
        self.underlying_logic_specs: List[UnderlyingLogicSpec] = []
        self.shared_code_info: Dict[str, Any] = {}
        self.audit_log: List[Dict] = []

    def execute_pre_check(self) -> Tuple[bool, str]:
        """执行操作前检查

        Returns:
            (is_pass, message)
        """
        # 1. 读取底层逻辑文档
        if REQUIRE_READ_UNDERLYING_LOGIC:
            for doc_path in self.underlying_logic_paths:
                spec = read_underlying_logic(doc_path)
                self.underlying_logic_specs.append(spec)

        # 2. 读取共享代码模块
        if REQUIRE_READ_SHARED_CODE:
            self.shared_code_info = read_shared_code_modules(self.shared_code_paths)

        # 3. 审计日志
        self._audit('pre_check', {
            'underlying_logic_count': len(self.underlying_logic_specs),
            'shared_code_count': len(self.shared_code_info),
        })

        # 4. 验证
        if not self.underlying_logic_specs:
            return False, '底层逻辑文档未读取'

        if not self.shared_code_info:
            return False, '共享代码模块未读取'

        return True, '操作前检查通过'

    def get_execution_context(self) -> Dict:
        """获取执行上下文（独立于历史任务）

        Returns:
            上下文字典
        """
        return {
            'underlying_logic': [
                {
                    'doc_path': s.doc_path,
                    'version': s.version,
                    'last_updated': s.last_updated,
                    'key_functions': s.key_functions,
                    'key_rules': s.key_rules,
                }
                for s in self.underlying_logic_specs
            ],
            'shared_code': {
                path: {
                    'functions': info.get('functions', []),
                    'classes': info.get('classes', []),
                    'constants': info.get('constants', []),
                }
                for path, info in self.shared_code_info.items()
            },
            'execution_timestamp': datetime.now().isoformat(),
            'independent_of_history': INDEPENDENT_OF_HISTORY,
        }

    def _audit(self, action: str, data: Dict):
        """审计日志"""
        self.audit_log.append({
            'action': action,
            'timestamp': datetime.now().isoformat(),
            'data': data,
        })


# ============================================================
# 便捷函数
# ============================================================

def batch_execute_confirmations(questions: List[ConfirmationQuestion],
                                  max_per_batch: int = MAX_QUESTIONS_PER_BATCH,
                                  user_answers: Optional[Dict[str, str]] = None) -> Dict:
    """批量执行确认（必须由用户显式回答每一问题）

    Args:
        questions: 确认问题列表
        max_per_batch: 单次最大问题数（默认 15）
        user_answers: 用户显式提供的答案字典 {question_id: answer}。
            None 或缺失项将抛 ConfirmationRequiredError。

    Returns:
        完整确认结果

    Raises:
        ConfirmationRequiredError: 存在未由用户显式回答的问题
    """
    confirmer = AutoBatchConfirmer(max_questions_per_batch=max_per_batch)
    confirmer.add_questions(questions)
    return confirmer.batch_execute_confirmations(user_answers=user_answers)


__version__ = '1.1.0'
