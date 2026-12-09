#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
sample_data_check - 导出前「样例数据检查」共享模块

版本: v1.0
创建日期: 2026-09-23

职责（导出前置环节，位于"参数全部确认（最终确认）」之后、全量导出之前）：
  1. 记录并读取用户的「是否导出样例数据检查」决策（是 / 否）；
  2. 记录并读取用户的「样例数据检查结果」结论（无误 / 有误）；
  3. 提供样例导出所需的任务标记与文件名派生（_样例_）；
  4. 提供导出门禁：交互式场景下，未确认决策（或决策=是但结论非"无误"）时阻断全量导出。

流程（交互式单任务）：
  [参数最终确认 CONFIRM]
    → 询问「是否导出样例数据检查？」
        ① 是 → dispatch(..., sample_mode=True) 导出前 N 条样例（_样例_ 产物）
             → 询问「样例数据是否正确？」
                  ① 无误 → dispatch(...) 全量导出
                  ② 有误 → 暂停：不产出全量；提示用户调整描述 / 中断任务，等待会话重新发起
        ② 否 → dispatch(...) 全量导出

说明（与确认项清单的关系）：
  本环节的决策与结论以「动态确认记录」形式写入 confirmation_status（
  与 confirm_ambiguous_word 的 `歧义词_*_筛选逻辑` 同为一类），**不新增** _ITEMS
  确认项，因而也不改变 MANDATORY_ITEMS / 确认项总数等运行时计数。

门禁口径（与确认来源纪律一致）：
  - 交互式单任务（require_user_source=True）：必须已登记决策；决策=是时必须已确认"无误"。
  - 批量 / 脚本预置（require_user_source=False）：未登记决策时按"不启用"处理（向后兼容）。
  - 样例导出阶段（task 带 __sample_rows__ 标记）恒放行（否则样例自身会被门禁拦死）。
"""

__version__ = '1.0.0'

import os
from typing import Optional, Tuple

# ============================================================
# 常量
# ============================================================

# 样例条数默认值（导出前 N 条）
SAMPLE_ROWS_DEFAULT = 30

# 任务字典中的样例标记键（export_unified_excel 读取后截断前 N 条）
SAMPLE_TASK_FLAG = '__sample_rows__'

# 动态确认项名称（不进入 _ITEMS）
DECISION_ITEM = '样例数据检查'
VERDICT_ITEM = '样例数据检查结果'

# 决策取值
DECISION_YES = 'yes'
DECISION_NO = 'no'

# 结论取值
VERDICT_APPROVED = 'approved'
VERDICT_REJECTED = 'rejected'

_DECISION_TEXT = {
    DECISION_YES: '是（导出前 30 条样例数据供确认）',
    DECISION_NO: '否（跳过样例检查，直接全量导出）',
}

_VERDICT_TEXT = {
    VERDICT_APPROVED: '样例数据无误（继续全量导出）',
    VERDICT_REJECTED: '样例数据有误（暂停，待用户调整描述或中断任务）',
}

# 样例文件后缀标识（由 sample_path_for 派生）
SAMPLE_SUFFIX = '_样例'


class SampleNotVerifiedError(RuntimeError):
    """样例数据检查门禁未通过（决策=是但结论非"无误"）时抛出。

    触发场景：用户选择了导出样例数据检查，但尚未确认样例无误（或已确认有误），
    此时禁止进入全量导出；应暂停，等待用户调整描述或中断任务后重新发起会话。
    """

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(f'样例数据检查门禁未通过：{reason}')


class SampleDecisionMissingError(RuntimeError):
    """交互式场景下未登记「是否导出样例数据检查」决策时抛出。

    用于强制"每个交互式导出任务都必须先询问用户是否需要样例检查"。
    """

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(f'样例数据检查决策缺失：{reason}')


# ============================================================
# 任务级样例标记（export_unified_excel 读取）
# ============================================================

def set_sample_mode(task, rows: int = SAMPLE_ROWS_DEFAULT) -> None:
    """在任务字典上标记"当前导出为样例导出，仅写前 rows 条"。

    export_unified_excel 读取 task_context[SAMPLE_TASK_FLAG] 后：
      - 输出路径重命名为 `{base}_样例{ext}`；
      - 数据底稿仅保留前 rows 条；
      - 关闭自动数据检查与参考 sheet（样例仅用于人工目视核对）。
    """
    if task is None:
        return
    try:
        task[SAMPLE_TASK_FLAG] = int(rows) if rows else SAMPLE_ROWS_DEFAULT
    except (TypeError, ValueError):
        task[SAMPLE_TASK_FLAG] = SAMPLE_ROWS_DEFAULT


def clear_sample_mode(task) -> None:
    """清除任务字典上的样例标记（全量导出前必须调用，避免样例标记残留导致全量被截断）。"""
    if task is None:
        return
    try:
        task.pop(SAMPLE_TASK_FLAG, None)
    except Exception:
        pass


def is_sample_mode(task) -> bool:
    """判断任务是否处于样例导出模式。"""
    if not task:
        return False
    try:
        val = task.get(SAMPLE_TASK_FLAG)
        return val is not None and int(val) > 0
    except (TypeError, ValueError, AttributeError):
        return False


def sample_rows_of(task, default: int = SAMPLE_ROWS_DEFAULT) -> int:
    """读取任务上的样例条数（缺省返回 default）。"""
    if not task:
        return default
    try:
        val = task.get(SAMPLE_TASK_FLAG)
        if val is None:
            return default
        return int(val)
    except (TypeError, ValueError, AttributeError):
        return default


# ============================================================
# 决策记录 / 读取
# ============================================================

def _register_user(item_name: str, value: str, task_no: Optional[int] = None) -> None:
    """以 source='user' 登记动态确认记录（须在真实用户确认语境下，语义与 AskUserQuestion 一致）。"""
    from confirmation_status import register_confirmed_with_value, user_confirmation_context
    with user_confirmation_context():
        register_confirmed_with_value(item_name, value, source='user', task_no=task_no)


def _register_batch(item_name: str, value: str, task_no: Optional[int] = None) -> None:
    """以 source='batch' 登记（批量任务表 / 脚本预置）。"""
    from confirmation_status import register_batch_confirmed
    register_batch_confirmed(item_name, value, task_no=task_no)


def record_decision(choice: str, task_no: Optional[int] = None, source: str = 'user') -> None:
    """登记「是否导出样例数据检查」决策。

    Args:
        choice: 'yes' / 'no'（亦接受 '是' / '否' 及以"是"/"否"开头的描述文本）
        task_no: 关联任务序号（可选）
        source: 'user'（AskUserQuestion 主动确认，默认）/ 'batch'（批量/脚本预置）
    """
    code = normalize_decision(choice)
    if code is None:
        raise ValueError(f'非法决策取值: {choice!r}（应为 yes/no 或 是/否）')
    text = _DECISION_TEXT[code]
    if source == 'batch':
        _register_batch(DECISION_ITEM, text, task_no=task_no)
    else:
        _register_user(DECISION_ITEM, text, task_no=task_no)


def normalize_decision(value) -> Optional[str]:
    """把用户取值归一为 'yes' / 'no'；无法识别返回 None。"""
    if value is None:
        return None
    v = str(value).strip().lower()
    if not v:
        return None
    if v in (DECISION_YES, 'y', 'true', '1'):
        return DECISION_YES
    if v in (DECISION_NO, 'n', 'false', '0'):
        return DECISION_NO
    s = str(value).strip()
    if s.startswith('是'):
        return DECISION_YES
    if s.startswith('否'):
        return DECISION_NO
    if '导出' in s and ('样例' in s or '前 30' in s or '前30' in s):
        return DECISION_YES
    if '跳过' in s:
        return DECISION_NO
    return None


def get_decision() -> Optional[str]:
    """读取已登记的决策（'yes' / 'no'）；未登记返回 None。"""
    return _read_item(DECISION_ITEM, normalize_decision)


# ============================================================
# 结论记录 / 读取
# ============================================================

def record_verdict(approved: bool, note: str = '',
                   task_no: Optional[int] = None, source: str = 'user') -> None:
    """登记「样例数据检查结果」结论。

    Args:
        approved: True=样例无误（继续全量导出）；False=样例有误（暂停，待调整）
        note: 备注（如用户指出的问题点）
        task_no: 关联任务序号（可选）
        source: 'user'（默认）/ 'batch'
    """
    code = VERDICT_APPROVED if approved else VERDICT_REJECTED
    text = _VERDICT_TEXT[code]
    if note:
        text = f'{text}：{note}'
    if source == 'batch':
        _register_batch(VERDICT_ITEM, text, task_no=task_no)
    else:
        _register_user(VERDICT_ITEM, text, task_no=task_no)


def normalize_verdict(value) -> Optional[str]:
    """把结论取值归一为 'approved' / 'rejected'；无法识别返回 None。"""
    if value is None:
        return None
    v = str(value).strip().lower()
    if not v:
        return None
    if v in (VERDICT_APPROVED, 'ok', 'yes', 'true', '1'):
        return VERDICT_APPROVED
    if v in (VERDICT_REJECTED, 'no', 'false', '0'):
        return VERDICT_REJECTED
    s = str(value).strip()
    if s.startswith('样例数据无误') or s.startswith('无误') or '正确' in s:
        return VERDICT_APPROVED
    if s.startswith('样例数据有误') or s.startswith('有误') or '错误' in s:
        return VERDICT_REJECTED
    return None


def get_verdict() -> Optional[str]:
    """读取已登记的结论（'approved' / 'rejected'）；未登记返回 None。"""
    return _read_item(VERDICT_ITEM, normalize_verdict)


def _read_item(item_name: str, normalizer) -> Optional[str]:
    try:
        from confirmation_status import get_records
        rec = get_records().get(item_name)
    except Exception:
        return None
    if rec is None:
        return None
    return normalizer(getattr(rec, 'value', ''))


# ============================================================
# 样例文件路径派生
# ============================================================

def sample_path_for(output_path: str) -> str:
    """由全量导出路径派生素材路径：`{base}_样例{ext}`。

    示例：任务1_存续产品基本信息_20260630_导出_143022.xlsx
       → 任务1_存续产品基本信息_20260630_导出_143022_样例.xlsx
    """
    if not output_path:
        return output_path
    root, ext = os.path.splitext(output_path)
    if root.endswith(SAMPLE_SUFFIX):
        return output_path
    return f'{root}{SAMPLE_SUFFIX}{ext}'


def is_sample_path(path: str) -> bool:
    """判断给定文件路径是否为样例产物（文件名含 _样例）。"""
    if not path:
        return False
    return SAMPLE_SUFFIX in os.path.splitext(os.path.basename(path))[0]


# ============================================================
# 导出门禁
# ============================================================

def check_sample_gate(task=None, require_user_source: bool = False) -> Tuple[bool, str]:
    """样例数据检查门禁。

    Returns:
        (passed, reason)

    规则：
      - 样例导出阶段（task 带样例标记）→ 放行（避免样例自身被拦）。
      - 未登记决策：
          · require_user_source=True（交互式）→ 阻断（必须先询问用户）。
          · False（批量/脚本）→ 放行（按"不启用"处理，向后兼容）。
      - 决策=否 → 放行。
      - 决策=是：
          · 结论=无误 → 放行；
          · 其他（未确认/有误）→ 阻断（须暂停）。
    """
    if is_sample_mode(task):
        return True, '样例导出阶段（样例门禁豁免）'

    decision = get_decision()
    if decision is None:
        if require_user_source:
            return False, ('尚未确认「是否导出样例数据检查」：'
                           '请先通过 AskUserQuestion 询问用户是否需要导出样例数据检查')
        return True, '未登记样例数据检查决策（批量/脚本按不启用处理）'

    if decision == DECISION_NO:
        return True, '用户确认不需要样例数据检查'

    verdict = get_verdict()
    if verdict == VERDICT_APPROVED:
        return True, '用户已确认样例数据无误'

    return False, ('已选择导出样例数据检查，但样例尚未确认无误：'
                   '须先导出样例并请用户确认；若确认有误，应暂停并等待用户调整描述或中断任务')


def assert_sample_gate(task=None, require_user_source: bool = False) -> None:
    """门禁断言：未通过时抛 SampleNotVerifiedError / SampleDecisionMissingError。"""
    passed, reason = check_sample_gate(task, require_user_source=require_user_source)
    if passed:
        return
    if get_decision() is None:
        raise SampleDecisionMissingError(reason)
    raise SampleNotVerifiedError(reason)


# ============================================================
# 自检
# ============================================================

if __name__ == '__main__':
    print('=' * 60)
    print('sample_data_check 自检（不连库、不写确认记录）')
    print('=' * 60)
    print(f'样例默认条数: {SAMPLE_ROWS_DEFAULT}')
    print(f'决策确认项名: {DECISION_ITEM}')
    print(f'结论确认项名: {VERDICT_ITEM}')
    demo = 'exports/demo/任务1_x_20260630_导出_143022.xlsx'
    print(f'样例路径派生: {sample_path_for(demo)}')
    print(f'决策归一: 是 -> {normalize_decision("是（导出前 30 条样例数据供确认）")}, '
          f'否 -> {normalize_decision("否")}')
    print(f'结论归一: 无误 -> {normalize_verdict("样例数据无误（继续全量导出）")}, '
          f'有误 -> {normalize_verdict("样例数据有误")}')
    passed, reason = check_sample_gate(task=None, require_user_source=False)
    print(f'门禁（批量，未登记）: passed={passed}, reason={reason}')
    print(f'门禁（交互，未登记）: {check_sample_gate(task=None, require_user_source=True)}')
