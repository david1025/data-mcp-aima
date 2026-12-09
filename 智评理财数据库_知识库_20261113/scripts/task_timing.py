#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
task_timing - 任务计时模块（任务开始时间 / 任务结束时间 / 任务用时）

版本: v1.0
创建日期: 2026-08-03

核心职责：
  1. 记录导出任务的开始时间（系统接到导出任务的起始时间）
  2. 记录任务的结束时间（系统完成导出任务的时间）
  3. 累计用户确认等待时间（AskUserQuestion 等待用户回答的时长，需从任务用时中剔除）
  4. 计算任务用时 = (任务结束时间 - 任务开始时间) - 用户确认等待时间
  5. 统一时间展示格式：
     - 任务开始时间 / 任务结束时间：YYYY-MM-DD HH:MM:SS
     - 任务用时：不足一小时仅显示分钟和秒；不足一分钟仅显示秒数

集成位置：
  - task_router.dispatch() 入口自动调用 mark_task_start()（幂等），收尾自动调用
    mark_task_end() + finalize_artifacts()（回填概览 sheet / 概览 MD / 检查报告 MD）
  - export_overview.generate_overview() 读取 get_current() 注入概览"三、核心信息"
  - check_report_generator._build_header() 读取 get_current() 注入报告头部
  - query_engine.export_unified_excel() 收尾调用 finalize_artifacts() 保证产物一致

AI 交互模式强制行为（见 AI导出任务执行流程指南 §16）：
  1. 接到导出需求后、开始确认前，调用 mark_task_start()（若未调用，dispatch 入口自动标记）
  2. 每次 AskUserQuestion 提问前调用 begin_confirmation_wait()，
     用户回答并注册确认项后调用 end_confirmation_wait()（自动累计等待时长）
  3. 导出完成后读取 get_current()，并在对话回复中展示三个时间字段

批量执行模式：确认项由任务表预置（source='batch'），无用户确认等待，
  任务用时 = 任务结束时间 - 任务开始时间（不扣减）。
"""

__version__ = '1.0.0'

import os
import re
import threading
import time
from datetime import datetime

# 全局状态（线程安全，支持批量多 Agent 并行时的并发读写）
_lock = threading.Lock()
_state = {
    'task_start_time': None,      # str：YYYY-MM-DD HH:MM:SS
    'task_end_time': None,        # str：YYYY-MM-DD HH:MM:SS
    'task_used_time': None,       # str：任务用时（格式化后）
    'total_wait_seconds': 0.0,    # float：累计用户确认等待秒数
    'wait_start': None,           # float：当前确认等待窗口起始 time.time()
}

_TIMING_KEYS = ('任务开始时间', '任务结束时间', '任务用时')


# ============================================================
# 状态管理
# ============================================================

def clear() -> None:
    """清空计时状态（新任务开始 / 失败重试前调用）

    与 §15 历史任务隔离机制一致：每次任务执行前清空，避免跨任务污染。
    """
    with _lock:
        _state['task_start_time'] = None
        _state['task_end_time'] = None
        _state['task_used_time'] = None
        _state['total_wait_seconds'] = 0.0
        _state['wait_start'] = None


def mark_task_start(start_time: str = None) -> str:
    """标记任务开始时间（幂等：仅首次调用生效，保留"系统接到任务"的时间）

    Args:
        start_time: 可选，自定义开始时间（YYYY-MM-DD HH:MM:SS），None 使用当前时间

    Returns:
        任务开始时间字符串
    """
    with _lock:
        if _state['task_start_time'] is None:
            _state['task_start_time'] = start_time or datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        return _state['task_start_time']


def mark_task_end(end_time: str = None) -> str:
    """标记任务结束时间并计算任务用时

    任务结束时调用（幂等逻辑由调用方控制：成功路径调用，失败路径 clear 后重试）。

    Args:
        end_time: 可选，自定义结束时间（YYYY-MM-DD HH:MM:SS），None 使用当前时间

    Returns:
        任务结束时间字符串
    """
    with _lock:
        end = end_time or datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        _state['task_end_time'] = end
        start = _state['task_start_time']
        wait = _state['total_wait_seconds']
        if start:
            _state['task_used_time'] = _compute_used(start, end, wait)
        else:
            _state['task_used_time'] = format_duration(0)
        return end


# ============================================================
# 用户确认等待时间
# ============================================================

def begin_confirmation_wait() -> None:
    """开始一段用户确认等待窗口（AI 在 AskUserQuestion 提问前调用）"""
    with _lock:
        _state['wait_start'] = time.time()


def end_confirmation_wait() -> None:
    """结束用户确认等待窗口（用户回答并注册确认项后调用）

    自动把等待窗口时长累计到 total_wait_seconds，并从任务用时中剔除。
    """
    with _lock:
        wait_start = _state.get('wait_start')
        if wait_start is not None:
            _state['total_wait_seconds'] = _state.get('total_wait_seconds', 0.0) + max(
                0.0, time.time() - wait_start
            )
            _state['wait_start'] = None
        # 若任务结束时间已标记，重算任务用时
        if _state.get('task_start_time') and _state.get('task_end_time'):
            _state['task_used_time'] = _compute_used(
                _state['task_start_time'], _state['task_end_time'],
                _state['total_wait_seconds'],
            )


def add_confirmation_wait(seconds) -> None:
    """直接累加用户确认等待秒数（备用接口，AI 已知等待时长时使用）"""
    try:
        sec = max(0.0, float(seconds or 0))
    except (TypeError, ValueError):
        sec = 0.0
    with _lock:
        _state['total_wait_seconds'] = _state.get('total_wait_seconds', 0.0) + sec
        if _state.get('task_start_time') and _state.get('task_end_time'):
            _state['task_used_time'] = _compute_used(
                _state['task_start_time'], _state['task_end_time'],
                _state['total_wait_seconds'],
            )


# ============================================================
# 查询与格式化
# ============================================================

def get_current() -> dict:
    """获取当前任务计时状态（三个时间字段）

    若任务结束时间未标记，以当前时间作为临时结束时间（用于导出过程生成概览/检查报告）。

    Returns:
        {'任务开始时间': 'YYYY-MM-DD HH:MM:SS',
         '任务结束时间': 'YYYY-MM-DD HH:MM:SS',
         '任务用时': 'X分X秒' / 'X秒' / 'X小时X分X秒'}
    """
    with _lock:
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        start = _state['task_start_time'] or now_str
        end = _state['task_end_time'] or now_str
        used = _state['task_used_time']
        if used is None:
            used = _compute_used(start, end, _state['total_wait_seconds'])
        return {
            '任务开始时间': start,
            '任务结束时间': end,
            '任务用时': used,
        }


def format_duration(seconds) -> str:
    """格式化任务用时

    规则：
      - 不足一小时：仅显示分钟和秒（如 5分3秒）
      - 不足一分钟：仅显示秒数（如 3秒）
      - 一小时及以上：时分秒（如 1小时2分3秒）

    Args:
        seconds: 秒数（int/float）

    Returns:
        格式化后的用时字符串
    """
    try:
        total = int(round(float(seconds)))
    except (TypeError, ValueError):
        total = 0
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f'{h}小时{m}分{s}秒'
    if m > 0:
        return f'{m}分{s}秒'
    return f'{s}秒'


def _compute_used(start: str, end: str, wait_seconds: float) -> str:
    """计算任务用时 = (end - start) - wait_seconds，按统一格式返回"""
    try:
        delta = (
            datetime.strptime(end, '%Y-%m-%d %H:%M:%S')
            - datetime.strptime(start, '%Y-%m-%d %H:%M:%S')
        ).total_seconds()
        delta = max(0.0, delta - float(wait_seconds or 0))
    except (ValueError, TypeError):
        delta = 0.0
    return format_duration(delta)


# ============================================================
# 产物回填（概览 sheet / 概览 MD / 检查报告 MD）
# ============================================================

def finalize_artifacts(
    export_file: str = None,
    check_file: str = None,
    overview_md: str = None,
    wb=None,
    logger=None,
) -> dict:
    """任务收尾：标记结束时间并把最终三个时间字段回填到产物

    回填对象：
      1. 导出 Excel 的"导出概览"sheet"三、核心信息"（优先使用传入 wb，否则重开文件）
      2. 导出概览 MD（_概览.md）
      3. 检查报告 MD（_检查_*.md）

    Args:
        export_file: 导出 Excel 文件路径
        check_file: 检查报告 MD 文件路径
        overview_md: 概览 MD 文件路径（None 时从 export_file 推导）
        wb: 内存中的 openpyxl Workbook（由导出管线传入，避免重复打开文件）
        logger: 日志对象

    Returns:
        {'任务开始时间': ..., '任务结束时间': ..., '任务用时': ...}
    """
    try:
        mark_task_end()
        timing = get_current()

        # 1) Excel 概览 sheet
        if wb is not None:
            _patch_workbook(wb, timing)
            if export_file:
                wb.save(export_file)
        elif export_file and os.path.exists(export_file):
            from openpyxl import load_workbook
            _wb = load_workbook(export_file)
            try:
                _patch_workbook(_wb, timing)
                _wb.save(export_file)
            finally:
                _wb.close()

        # 2) MD 文件（概览 MD + 检查报告 MD）
        md_candidates = []
        if overview_md:
            md_candidates.append(overview_md)
        if overview_md is None and export_file:
            md_candidates.append(os.path.splitext(export_file)[0] + '_概览.md')
        if check_file:
            md_candidates.append(check_file)
        for _p in md_candidates:
            if _p and os.path.exists(_p):
                _patch_md(_p, timing)

        return timing
    except Exception:
        if logger:
            logger.warn(f'任务计时收尾失败: ')
        return get_current()


def _patch_workbook(wb, timing: dict) -> None:
    """回填 Excel"导出概览"sheet 中三个时间字段（按单元格键值匹配）"""
    if wb is None:
        return
    for ws in wb.worksheets:
        if ws.title != '导出概览':
            continue
        for row in ws.iter_rows():
            if not row:
                continue
            key = row[0].value
            if key in _TIMING_KEYS and len(row) > 1:
                row[1].value = timing.get(key, row[1].value)


def _patch_md(path: str, timing: dict) -> None:
    """回填 MD 文件中三个时间字段（兼容表格行与引用行两种写法）"""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
    except (OSError, UnicodeDecodeError):
        return

    changed = False
    for key, val in timing.items():
        # 表格行：| 任务开始时间 | xxx |
        table_re = re.compile(r'\| ' + re.escape(key) + r' \|[^\n]*\|')
        if table_re.search(content):
            content = table_re.sub(f'| {key} | {val} |', content)
            changed = True
        # 引用行：> **任务开始时间**：xxx
        quote_re = re.compile(r'> \*\*' + re.escape(key) + r'\*\*：[^\n]*')
        if quote_re.search(content):
            content = quote_re.sub(f'> **{key}**：{val}', content)
            changed = True

    if changed:
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)
        except OSError:
            pass


# ============================================================
# 自检
# ============================================================

if __name__ == '__main__':
    print('=' * 60)
    print('task_timing - 任务计时模块自检')
    print('=' * 60)
    clear()
    mark_task_start('2026-08-03 10:00:00')
    begin_confirmation_wait()
    time.sleep(1.0)
    end_confirmation_wait()
    mark_task_end('2026-08-03 10:05:03')
    print(get_current())
    print(f'format_duration(3600+65) = {format_duration(3600 + 65)}')
    print(f'format_duration(65)      = {format_duration(65)}')
    print(f'format_duration(3)       = {format_duration(3)}')
