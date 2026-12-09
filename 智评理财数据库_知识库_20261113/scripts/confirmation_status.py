#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
confirmation_status - 确认状态可视化与跟踪模块

版本: v1.0
创建日期: 2026-07-27

核心职责：
  1. 跟踪确认项的注册状态（已确认 / 未确认）
  2. 支持默认值显式注册（区分"主动确认" vs "采用默认值"）
  3. 提供门禁状态总览、确认率统计、确认记录审计

设计动机：
  原 confirmation_checklist.py 只有注册和门禁，无状态可视化。
  批量测试场景下，需要能直观看到：
    - 当前已注册多少确认项
    - 哪些项是"主动确认"，哪些是"采用默认值"
    - 任务执行前的门禁状态
    - 批量执行时各 Agent 间的确认项隔离

主要 API：
  - ConfirmationRecord：单条确认项的元数据（值、来源、时间戳）
  - register_confirmed_with_value(item_name, value, source='batch')：增强注册，带值和来源
      （source 默认 'batch'=批量/脚本预置；仅 AskUserQuestion 主动确认才传 'user'）
  - register_batch_confirmed(item_name, value, task_no=None)：批量/脚本预置专用（强制 source='batch'）
  - is_item_user_confirmed(item_name)：门禁放行判定（user/default/batch 均放行）
  - is_item_active_confirmed(item_name)：是否"用户主动确认"（仅 source=='user'，用于概览真实性标注）
  - get_status_summary(task=None)：返回结构化状态摘要
  - get_audit_log()：返回所有确认操作的审计日志
  - print_status_table(task=None)：控制台表格化展示
"""

__version__ = '1.0.0'

import importlib.util
import os
import sys
import threading
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Set, Any, Tuple

# sys.path 引导
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_THIS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

from confirmation_checklist import (
    MANDATORY_ITEMS,
    get_dynamic_mandatory_items,
    get_effective_mandatory_items,
    get_confirmed_registry,
)


# ============================================================
# 确认来源常量（门禁 provenance 识别的权威依据）
# ============================================================
# 【纪律】来源必须如实反映"某条确认是否真正由用户主动确认"，严禁脚本伪造。
# 语义（唯一权威口径，见 2、业务数据导出/新任务开发规范.md）：
#   - user        用户经 AskUserQuestion 主动作出的选择（唯一"用户主动确认"来源）
#   - default     用户显式选择"采用默认值"（也是用户主动明确，仅取值语义为默认）
#   - batch       批量任务表预置 / 脚本预置的确认记录（非 AskUserQuestion 逐项确认）
#   - programmatic 程序化裸注册（无真实取值、无用户交互），门禁不认可
# 门禁通过性：user/default/batch 均放行（含有效取值）；programmatic 一律不放行。
# 展示真实性：仅 source == user 才代表"用户主动确认"（👤 user）；default/batch 均非"用户主动确认"。
CONFIRM_SOURCE_USER = 'user'                 # 用户经 AskUserQuestion 主动确认
CONFIRM_SOURCE_DEFAULT = 'default'           # 用户显式选择"采用默认值"
CONFIRM_SOURCE_BATCH = 'batch'               # 批量任务表预置 / 脚本预置（非 AskUserQuestion 逐项确认）
CONFIRM_SOURCE_PROGRAMMATIC = 'programmatic'  # 程序化裸注册（无真实用户交互），门禁不认可

# 门禁认可（放行）的确认来源：user/default/batch
USER_CONFIRM_SOURCES = frozenset({
    CONFIRM_SOURCE_USER,
    CONFIRM_SOURCE_DEFAULT,
    CONFIRM_SOURCE_BATCH,
})

# "真正用户主动确认"的来源：仅 source == user（AskUserQuestion）
# 用于展示层（导出概览「需求确认记录」）区分 👤 用户主动确认 vs 📦 batch/🔧 default。
ACTIVE_USER_SOURCES = frozenset({CONFIRM_SOURCE_USER})


# ============================================================
# 运行时校验：只有真实 AskUserQuestion 上下文才允许 source='user'
# ============================================================
# 【目的】阻断"脚本/程序化预置"以 source='user' 伪造"用户主动确认"。
#   只有先进入 user_confirmation_context()（标记"正在登记真实用户主动确认"），
#   才允许 register_confirmed_with_value(..., source='user')；否则直接抛错阻断。
#   线程本地计数，支持嵌套（with 块内再次进入幂等）。


class ConfirmationSourceForbiddenError(ValueError):
    """试图在非用户主动确认上下文中以 source='user' 注册确认项时抛出。

    触发场景（违反纪律）：
      - 脚本/程序化预置确认项时误传 source='user'，企图被概览标为 👤 user；
      - 未先进入 user_confirmation_context() 就注册"用户主动确认"。

    正确做法：
      - 脚本/批量预置 → register_batch_confirmed(...)（source='batch'）；
      - 真实 AskUserQuestion 主动确认 → 先进入 user_confirmation_context()，
        再 register_confirmed_with_value(..., source='user') 或 register_active_user_confirmed(...)。
    """


# 线程本地"正在登记真实用户主动确认"的嵌套计数
_local = threading.local()


def is_inside_user_confirmation_context() -> bool:
    """当前线程是否处于"真实用户主动确认"上下文（可在嵌套 with 内重复使用）。"""
    return getattr(_local, 'user_ctx_count', 0) > 0


class user_confirmation_context:
    """上下文管理器：标记"正在进行真实 AskUserQuestion 用户主动确认"。

    用法：
        with user_confirmation_context():
            register_confirmed_with_value(item, answer, source='user')

    只有在本上下文内，register_confirmed_with_value(source='user') 才被放行；
    上下文外以 source='user' 注册会抛出 ConfirmationSourceForbiddenError。
    支持嵌套：多次进入幂等（计数式），退出时全部退出才恢复。
    """

    def __enter__(self):
        _local.user_ctx_count = getattr(_local, 'user_ctx_count', 0) + 1
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        _local.user_ctx_count = getattr(_local, 'user_ctx_count', 1) - 1
        if _local.user_ctx_count < 0:
            _local.user_ctx_count = 0
        return False


def _require_active_user_context(source: str, item_name: str) -> None:
    """运行时校验：若以 source='user' 注册但不在用户主动确认上下文，则阻断。

    用于阻塞"脚本误传 source='user'"——脚本未经 AskUserQuestion 却企图
    让概览把确认项标为 👤 user（用户主动确认），一律在此拦截。
    """
    if source == CONFIRM_SOURCE_USER and not is_inside_user_confirmation_context():
        raise ConfirmationSourceForbiddenError(
            f'确认项「{item_name}」以 source="user" 注册，但当前不在用户主动确认上下文'
            f'（user_confirmation_context）内，已阻断。\n'
            f'若为脚本/批量预置，请改用 register_batch_confirmed(...)（source="batch"，概览标 📦 batch）；'
            f'若为真实 AskUserQuestion 主动确认，请先进入 user_confirmation_context() 再用 '
            f'register_confirmed_with_value(..., source="user") 或 register_active_user_confirmed(...)。'
        )


# ============================================================
# 数据结构
# ============================================================

@dataclass(frozen=True)
class ConfirmationRecord:
    """单条确认项的注册记录"""
    item_name: str
    value: str = ''              # 用户确认的具体取值描述
    source: str = 'batch'          # 'user'（AskUserQuestion 主动确认）/ 'default'（采用默认值）/ 'batch'（批量/脚本预置）/ 'programmatic'（裸注册）
    timestamp: str = ''           # ISO 时间戳
    task_no: Optional[int] = None # 关联任务序号（批量场景下记录）


# 全局：确认项注册记录表（item_name -> ConfirmationRecord）
_records: Dict[str, ConfirmationRecord] = {}
_records_lock = threading.Lock()


# 全局：审计日志（所有 register_confirmed_* 调用）
_audit_log: List[Dict[str, Any]] = []
_audit_lock = threading.Lock()

# 全局：当前任务需求描述（用户原始提示词，v2.5 新增）
# 用途：概览"用户原始需求"模块的进程级兜底数据源。
#   所有业务主题的概览生成（含未透传 user_requirement/task 的货架包装器）都能
#   在显式参数缺失时，从本注册表自动获取当前任务的用户需求文字，保证"所有业务
#   主题都必须记录用户原始需求"（2026-08-13 用户要求，root-cause 修复）。
# 写入点：task_router.dispatch() 入口（标准路径）；AI 单任务交互脚本主动调用
#   register_task_requirement()（非 dispatch 路径）。
# 读取点：export_overview.build_user_requirement() 兜底。
_task_requirement: str = ''
_task_requirement_lock = threading.Lock()


def clear_records() -> None:
    """清空确认项注册记录表（v2.1.7 新增）

    用于测试或新任务开始时重置状态。
    注意：本函数仅清空 confirmation_status._records 和 _audit_log，
    不清空 confirmation_checklist._confirmed_registry。
    若需要同时清空，请用 clear_all()。
    """
    global _records, _audit_log
    with _records_lock:
        _records = {}
    with _audit_lock:
        _audit_log = []


def clear_all() -> None:
    """同时清空 confirmation_status 和 confirmation_checklist 的注册表

    用于：测试场景 / 重新开始批量任务
    """
    clear_records()
    from confirmation_checklist import clear_confirmed_registry
    clear_confirmed_registry()
    _clear_task_requirement()


# ============================================================
# 程序化裸注册（门禁 provenance 识别的关键）
# ============================================================

def register_programmatic(item_name: str) -> None:
    """程序化裸注册：仅记录「该确认项曾被代码触及」，不代表用户确认。

    与 register_confirmed_with_value 的差异：
      - 不写入真实用户取值（value=''）；
      - source 固定为 CONFIRM_SOURCE_PROGRAMMATIC，门禁不认可；
      - 若该项已有用户确认记录（source='user'/'default'/'batch' 且有值），则不覆盖；
      - 不回调 confirmation_checklist.register_confirmed（避免与
        register_confirmed_with_value 形成无限递归）。

    用于统一隔离「静态批量注册」反模式（如 register_confirmed_batch 直接丢集合），
    使门禁能够识别并拒绝这类无真实交互的确认。
    """
    with _records_lock:
        existing = _records.get(item_name)
        if existing is None:
            _records[item_name] = ConfirmationRecord(
                item_name=item_name,
                value='',
                source=CONFIRM_SOURCE_PROGRAMMATIC,
            )


def is_item_user_confirmed(item_name: str) -> bool:
    """判断某个确认项是否为「门禁认可确认」（带有效来源与取值）。

    规则：
      - 无记录 → False（未确认）；
      - 来源为 CONFIRM_SOURCE_PROGRAMMATIC → False（程序化裸注册，不算确认）；
      - 来源非 USER_CONFIRM_SOURCES → False；
      - 取值为空（strip 后为空）→ False（无具体选择，视为未真正确认）。

    注意：本函数用于「导出门禁放行」判定，user/default/batch 均视为已确认。
    若要判断「是否真正由用户主动确认」（仅 user），请用 is_item_active_confirmed。

    Returns:
        bool: True 表示该项已具备可放行的确认记录（带有效取值）。
    """
    rec = _records.get(item_name)
    if rec is None:
        return False
    if rec.source not in USER_CONFIRM_SOURCES:
        return False
    value = str(rec.value or '').strip()
    return bool(value)


def is_item_active_confirmed(item_name: str) -> bool:
    """判断某个确认项是否为「用户主动确认」（source == user，仅 AskUserQuestion）。

    与 is_item_user_confirmed 的区别：
      - is_item_user_confirmed：门禁放行口径（user/default/batch 均可放行）；
      - is_item_active_confirmed：展示真实性口径（仅 source == user 才算"用户主动确认"），
        用于导出概览「需求确认记录」把 👤 user 与 📦 batch / 🔧 default 区分开。

    规则：
      - 无记录 → False；
      - 来源 != user → False；
      - 取值为空 → False。

    Returns:
        bool: True 表示该项是用户经 AskUserQuestion 主动确认（且带有效取值）。
    """
    rec = _records.get(item_name)
    if rec is None:
        return False
    if rec.source not in ACTIVE_USER_SOURCES:
        return False
    value = str(rec.value or '').strip()
    return bool(value)


def get_unconfirmed_by_value(mandatory_items) -> List[str]:
    """返回未满足「用户确认值」的必填项（区别于仅程序化注册）。

    用于把「是否确实被用户问询过、且给出了取值」这一事实贯彻到门禁，
    任何仅靠 register_confirmed_batch 静态注册、但没有真实用户取值的项，
    都会被本函数识别为未确认。

    Args:
        mandatory_items: 必填确认项的可迭代（item_name 列表 / set）。

    Returns:
        List[str]: 未确认项名称（已排序）。
    """
    return sorted(i for i in mandatory_items if not is_item_user_confirmed(i))


# ============================================================
# 当前任务需求描述注册（v2.5 新增，root-cause 修复）
# ============================================================

def register_task_requirement(text: str) -> None:
    """注册当前任务的需求描述（用户原始提示词）

    任务启动时调用（task_router.dispatch() 入口自动注册 task['任务内容']；
    AI 单任务交互脚本在非 dispatch 路径下主动调用），
    供概览"用户原始需求"模块兜底读取，保证所有业务主题的概览都记录用户需求。

    Args:
        text: 用户原始需求文字（任务内容/提示词）；为空时仅清空注册表
    """
    global _task_requirement
    with _task_requirement_lock:
        _task_requirement = (text or '').strip()


def get_task_requirement() -> str:
    """读取当前任务的需求描述（用户原始提示词）

    Returns:
        已注册的需求文字；未注册时返回 ''
    """
    with _task_requirement_lock:
        return _task_requirement


def _clear_task_requirement() -> None:
    """清空任务需求描述（任务隔离：新任务不得继承上一任务的需求）"""
    global _task_requirement
    with _task_requirement_lock:
        _task_requirement = ''


# ============================================================
# 注册 API（增强版）
# ============================================================

def register_confirmed_with_value(
    item_name: str,
    value: str = '',
    source: str = CONFIRM_SOURCE_BATCH,
    task_no: Optional[int] = None,
    timestamp: Optional[str] = None,
) -> None:
    """注册单个确认项，带值、来源、任务关联（增强版）

    与 confirmation_checklist.register_confirmed() 的区别：
      - 记录具体取值（value）
      - 记录来源（user / default / batch）
      - 记录关联任务（task_no）
      - 自动写入审计日志

    【确认来源纪律（防止伪造用户确认）】
      - 只有真正经 AskUserQuestion 由用户主动作出的选择，才允许传 source='user'；
      - 批量任务表预置 / 脚本程序化预置，一律传 source='batch'（或使用 register_batch_confirmed）；
      - 未传 source 时默认 'batch'（默认即"批量/脚本预置"诚实口径，避免被概览误标为
        👤 user 用户主动确认）；
      - 程序化裸注册（无取值）请用 register_programmatic（门禁不认可）。

    Args:
        item_name: 确认项名称
        value: 确认的具体取值
        source: 'user'（AskUserQuestion 主动确认）/ 'default'（采用默认值）/ 'batch'（批量/脚本预置，默认）
        task_no: 关联任务序号（批量场景下记录，便于追溯）
        timestamp: 可选，自定义 ISO 时间戳。None 时使用当前时间。
            主要用于从 Excel 加载持久化记录时保留原时间戳。

    Raises:
        ConfirmationSourceForbiddenError: 以 source='user' 注册但当前不在
            user_confirmation_context()（真实用户主动确认上下文）内时抛出，阻断脚本伪造。
    """
    # 运行时校验：阻断脚本误传 source='user'
    _require_active_user_context(source, item_name)
    ts = timestamp or datetime.now().isoformat(timespec='seconds')
    record = ConfirmationRecord(
        item_name=item_name,
        value=value,
        source=source,
        timestamp=ts,
        task_no=task_no,
    )
    with _records_lock:
        _records[item_name] = record
    # 同步写入 confirmation_checklist 的注册表（保持兼容）
    from confirmation_checklist import register_confirmed
    register_confirmed(item_name)
    # 审计日志
    _audit(item_name, value, source, task_no, ts)


def register_active_user_confirmed(
    item_name: str,
    value: str = '',
    task_no: Optional[int] = None,
    timestamp: Optional[str] = None,
) -> None:
    """登记"用户主动确认"（source='user'）——必须在 user_confirmation_context() 内调用。

    这是唯一被允许以 source='user' 注册的语义入口：用于真正经 AskUserQuestion
    由用户主动作出的选择。若调用时不在 user_confirmation_context() 内，直接抛出
    ConfirmationSourceForbiddenError（与 register_confirmed_with_value(source='user') 相同）。

    对比：
      - register_batch_confirmed(...)   → 批量/脚本预置（source='batch'，概览 📦 batch）
      - register_active_user_confirmed(...) → 真实用户主动确认（source='user'，概览 👤 user）

    Args:
        item_name: 确认项名称
        value: 用户主动确认的取值
        task_no: 关联任务序号
        timestamp: 可选，自定义 ISO 时间戳

    Raises:
        ConfirmationSourceForbiddenError: 不在 user_confirmation_context() 内调用。
    """
    if not is_inside_user_confirmation_context():
        raise ConfirmationSourceForbiddenError(
            f'register_active_user_confirmed 必须在 user_confirmation_context() 内调用'
            f'（确认项「{item_name}」）。请先用 with user_confirmation_context(): 包裹，'
            f'这才是真实 AskUserQuestion 主动确认的唯一定义。'
        )
    register_confirmed_with_value(
        item_name, value=value, source=CONFIRM_SOURCE_USER,
        task_no=task_no, timestamp=timestamp,
    )


def register_batch_confirmed(
    item_name: str,
    value: str = '',
    task_no: Optional[int] = None,
    timestamp: Optional[str] = None,
) -> None:
    """批量任务表预置 / 脚本程序化预置确认项（来源固定为 batch）。

    【为何用本函数而不用 register_confirmed_with_value(source='user')】
      脚本/程序化预置的确认项并不代表"用户经 AskUserQuestion 逐项主动确认"，
      若以 source='user' 注册，导出概览「需求确认记录」会将其误标为 👤 user（用户主动确认）。
      本函数强制 source='batch'，使概览如实标注为 📦 batch（批量/脚本注册），
      与真正由用户主动确认的记录区分开（👤 user）。

    Args:
        item_name: 确认项名称
        value: 预置的取值
        task_no: 关联任务序号（批量场景下记录）
        timestamp: 可选，自定义 ISO 时间戳
    """
    register_confirmed_with_value(
        item_name, value=value, source=CONFIRM_SOURCE_BATCH,
        task_no=task_no, timestamp=timestamp,
    )


def register_confirmed_batch_with_values(
    items: Dict[str, str],
    source: str = CONFIRM_SOURCE_BATCH,
    task_no: Optional[int] = None,
) -> None:
    """批量注册确认项，每项带值

    Args:
        items: {item_name: value} 字典
        source: 注册来源（默认 'batch'，即批量/脚本预置；禁止伪造为 'user'）
        task_no: 关联任务序号
    """
    for name, value in items.items():
        register_confirmed_with_value(name, value, source=source, task_no=task_no)


def infer_survival_mode_from_content(content: str) -> str:
    """根据任务内容智能推导 6 种存续模式之一

    推导规则（按优先级匹配，先匹配先返回）：
      1. 含"区间/期间/从...到..." → 模式 3（统计区间存续）
      2. 含具体日期（X月/X月底/截至） → 模式 1（统计日期存续）
         注：'2026年6月底'/'截至'含'底'/'截至'，优先于'所有'关键词
      3. 含"当前/最新/今天/实时" + 日期存续语义 → 模式 2（最新日期存续）
      4. 含"已成立/已经成立" → 模式 5（不限定日期但需要已经成立）
      5. 含"全部/不限定日期/所有"（无具体日期场景） → 模式 6
      6. 兜底 → 模式 1（统计日期存续，最常用）

    Args:
        content: 任务内容

    Returns:
        SURVIVAL_MODES 中的 key（'1' / '2' / '3' / '4' / '5' / '6'）
    """
    if not content:
        return '1'

    import re
    # 1. 区间（最高优先级，避免被"所有/全部"误覆盖）
    if any(kw in content for kw in ['区间', '期间']):
        return '3'
    # "到"单独判断：X月到Y月
    if '到' in content and re.search(r'\d{1,2}月到', content):
        return '3'

    # 2. 含具体日期（"X月/X月底/截至"等）— 优先于'所有'关键词
    if re.search(r'\d{4}年\d{1,2}月', content) or '截至' in content or '底' in content:
        return '1'

    # 3. 已成立/已经成立（明确语义）
    if '已成立' in content or '已经成立' in content:
        return '5'

    # 4. 模式 4 关键词（"不限定日期但需要成立"）
    if '需要成立' in content or '已成立产品' in content:
        return '4'

    # 5. 模式 2 关键词（"当前/最新/今天/实时"）
    if any(kw in content for kw in ['当前', '最新', '今天', '实时']):
        return '2'

    # 6. 模式 6 关键词（"全部/不限定/不限日期/所有"且无存续/成立语义）
    if any(kw in content for kw in ['全部', '不限定', '不限日期', '不限制', '所有']):
        return '6'

    # 7. 兜底：模式 1（统计日期存续）
    return '1'


def _audit(item_name: str, value: str, source: str, task_no: Optional[int], timestamp: Optional[str] = None) -> None:
    """写入审计日志"""
    with _audit_lock:
        _audit_log.append({
            'action': 'register_confirmed',
            'item_name': item_name,
            'value': value,
            'source': source,
            'task_no': task_no,
            'timestamp': timestamp or datetime.now().isoformat(timespec='seconds'),
        })


# ============================================================
# 状态查询 API
# ============================================================

def get_records() -> Dict[str, ConfirmationRecord]:
    """返回所有确认项注册记录（只读副本）"""
    with _records_lock:
        return dict(_records)


def get_audit_log() -> List[Dict[str, Any]]:
    """返回所有注册操作的审计日志（只读副本）"""
    with _audit_lock:
        return list(_audit_log)


def get_status_summary(task: Optional[Dict] = None) -> Dict[str, Any]:
    """获取确认状态摘要

    Args:
        task: 可选任务字典。若提供则按任务上下文统计必填项通过率

    Returns:
        {
            '必填项总数': int,
            '已确认': List[str],
            '未确认': List[str],
            '通过率': str (e.g. "9/9"),
            '门禁状态': '通过' / '阻断',
            '按来源统计': {'user': int, 'default': int, 'batch': int},
            '记录详情': [{'item_name', 'value', 'source', 'task_no', 'timestamp'}],
        }
    """
    mandatory = get_effective_mandatory_items(task)
    records = get_records()
    confirmed_set = set(records.keys())

    confirmed_items = sorted(mandatory & confirmed_set)
    unconfirmed_items = sorted(mandatory - confirmed_set)

    # 按来源统计（仅统计已确认的必填项）
    source_stats = {'user': 0, 'default': 0, 'batch': 0}
    for item in confirmed_items:
        rec = records.get(item)
        if rec and rec.source in source_stats:
            source_stats[rec.source] += 1

    # 记录详情（仅包含必填项中已确认的）
    detail = []
    for item in confirmed_items:
        rec = records.get(item)
        if rec:
            detail.append({
                'item_name': rec.item_name,
                'value': rec.value,
                'source': rec.source,
                'task_no': rec.task_no,
                'timestamp': rec.timestamp,
            })

    return {
        '必填项总数': len(mandatory),
        '已确认': confirmed_items,
        '未确认': unconfirmed_items,
        '通过率': f'{len(confirmed_items)}/{len(mandatory)}',
        '门禁状态': '通过' if not unconfirmed_items else '阻断',
        '按来源统计': source_stats,
        '记录详情': detail,
    }


def print_status_table(task: Optional[Dict] = None) -> None:
    """在控制台打印确认状态表格

    Args:
        task: 可选任务字典
    """
    summary = get_status_summary(task)

    print('=' * 70)
    print(f'确认状态总览（{summary["通过率"]}） - {summary["门禁状态"]}')
    print('=' * 70)
    if task:
        print(f'任务：#{task.get("序号", "?")} - {task.get("任务主题", "?")} [{task.get("任务分类", "?")}]')
    print()

    print(f'已确认（{len(summary["已确认"])}）：')
    for item in summary['已确认']:
        rec = get_records().get(item)
        mark = {
            'user': '👤',
            'default': '🔧',
            'batch': '📦',
        }.get(rec.source if rec else 'user', '·')
        value = rec.value if rec else ''
        print(f'  ✓ {mark} {item:30s} {value}')

    print()
    if summary['未确认']:
        print(f'未确认（{len(summary["未确认"])}）：')
        for item in summary['未确认']:
            print(f'  ☐ {item}')
        print()
        print('  ⚠️ 门禁未通过，无法执行导出！')
    else:
        print('  ✅ 门禁通过，可以执行导出。')

    print()
    print(f'按来源统计：user={summary["按来源统计"]["user"]}, '
          f'default={summary["按来源统计"]["default"]}, '
          f'batch={summary["按来源统计"]["batch"]}')
    print('=' * 70)


# ============================================================
# 自检
# ============================================================

if __name__ == '__main__':
    # 演示：展示任务确认状态（不自动注册默认值）
    task = {
        '序号': 1,
        '任务分类': '基础信息',
        '任务主题': '存续产品基本信息',
        '任务内容': '导出2026年6月底，全市场所有存续产品的基本信息',
    }
    # 清空注册表（演示用）
    from confirmation_checklist import clear_confirmed_registry
    clear_confirmed_registry()

    # 演示：用户必须显式确认必填项（不自动采用默认值）
    from confirmation_inference import infer_unconfirmed_confirmations
    unconfirmed = infer_unconfirmed_confirmations(task)
    print(f'未确认必填项（需用户显式确认，共 {len(unconfirmed)} 项）：')
    for item in unconfirmed:
        print(f'  - {item}')
    print()

    # 打印状态
    print_status_table(task)
