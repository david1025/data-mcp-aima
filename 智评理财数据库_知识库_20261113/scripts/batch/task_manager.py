#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
task_manager - 批量测试任务管理表读写模块

版本: v1.0
创建日期: 2026-07-27

核心职责：
  1. 读取任务管理表（data_only=True 读取公式计算后的值，而非公式字符串）
  2. 线程安全地领取任务（状态 待执行 -> 执行中）
  3. 线程安全地回填执行结果（状态 执行中 -> 已完成/异常）
  4. 回填系统列：开始时间、结束时间、用时、产品数量、数据行数、sheet数量、
                导出文件名称、检查文件名称、任务状态、执行Agent

线程安全说明：
  - 所有写操作（claim/complete/fail）都通过全局 Lock 串行化，
    避免多 Agent 并发回填导致 Excel 文件损坏。
  - 每次写操作流程：加锁 -> 用普通 mode 打开工作簿 -> 修改 -> 保存 -> 释放锁。

依赖：
  - openpyxl（读写 Excel）
  - 任务管理表路径默认为同目录下的 智评理财数据库_测试任务管理表.xlsx

使用示例：
    from task_manager import TaskManager

    tm = TaskManager()
    task = tm.claim_next_task(agent_id='Agent-1')
    if task:
        # 执行任务 ...
        tm.complete_task(task['序号'], {
            '开始时间': '2026-07-27 10:00:00',
            '结束时间': '2026-07-27 10:02:15',
            '用时': '2分15秒',
            '产品数量': 1234,
            '数据行数': 1234,
            'sheet数量': 3,
            '导出文件名称': 'xxx_导出_20260727100000.xlsx',
            '检查文件名称': 'xxx_检查_20260727100000.md',
        })
"""

__version__ = '1.0.0'

import os
import threading
from datetime import datetime
from typing import Dict, List, Optional, Any

import openpyxl


# ============================================================
# 常量定义
# ============================================================

# 任务管理表默认路径（v3.0 迁移后批量框架位于 scripts/batch/，任务管理表仍存放于 6、批量测试/）
DEFAULT_TASK_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    '6、批量测试',
    '智评理财数据库_测试任务管理表.xlsx',
)

# 任务清单 Sheet 名
SHEET_NAME = '任务清单'

# 确认状态持久化 Sheet 名（v2.1.12 新增）
#   用于在 Excel 中保存用户对确认项的选择，跨进程持久化。
#   列：任务序号 | 确认项名称 | 确认值 | 来源 | 时间戳
CONFIRMATION_SHEET_NAME = '_confirmation_status'

# 列名 -> 列索引（1-based，与 Excel 一致）
# 依据任务管理表表头顺序，严禁调整
COLUMN_INDEX = {
    '序号': 1,
    '任务分类': 2,
    '任务主题': 3,
    '任务内容': 4,
    '开始时间': 5,
    '结束时间': 6,
    '用时': 7,
    '产品数量': 8,
    '数据行数': 9,
    'sheet数量': 10,
    '导出文件路径': 11,
    '导出文件名称': 12,
    '检查文件名称': 13,
    '任务状态': 14,
    '执行Agent': 15,
}

# 任务状态枚举
STATUS_PENDING = '待执行'
STATUS_RUNNING = '执行中'
STATUS_DONE = '已完成'
STATUS_ERROR = '异常'

# 全局文件锁：所有 TaskManager 实例共享，确保多线程并发回填时不损坏 Excel
# （不同线程可能创建各自的 TaskManager 实例，必须用全局锁互斥）
_GLOBAL_FILE_LOCK = threading.Lock()

# 系统回填列（蓝色底色，Agent 写入）
SYSTEM_COLUMNS = [
    '开始时间', '结束时间', '用时', '产品数量', '数据行数', 'sheet数量',
    '导出文件名称', '检查文件名称', '任务状态', '执行Agent',
]

# 用户录入列（黄色底色，Agent 读取作为默认参数）
USER_COLUMNS = ['任务分类', '任务主题', '任务内容', '导出文件路径']


# ============================================================
# TaskManager - 任务管理表读写器
# ============================================================

class TaskManager:
    """任务管理表读写器（线程安全）

    读取使用 data_only=True（读取公式计算后的缓存值）；
    回填使用普通 mode（保留公式，仅写入值）。
    """

    def __init__(self, task_file: str = DEFAULT_TASK_FILE):
        """
        Args:
            task_file: 任务管理表路径
        """
        self.task_file = task_file
        # 使用全局锁，确保不同 TaskManager 实例之间也互斥
        self._lock = _GLOBAL_FILE_LOCK

        if not os.path.exists(task_file):
            raise FileNotFoundError(f'任务管理表不存在: {task_file}')

    # --------------------------------------------------------
    # 读取任务
    # --------------------------------------------------------

    def load_all_tasks(self) -> List[Dict[str, Any]]:
        """读取所有任务（data_only=True，读取公式计算后的值）

        Returns:
            任务字典列表，每个字典包含全部 15 列。
            空行（序号为 None）会被跳过。
        """
        with self._lock:
            wb = openpyxl.load_workbook(self.task_file, data_only=True)
            ws = wb[SHEET_NAME]
            tasks = []
            headers = [c.value for c in ws[1]]
            for row in ws.iter_rows(min_row=2, values_only=True):
                if row[0] is None:
                    continue  # 跳过无序号的空行
                # 序号可能由公式生成（缓存值），但任务分类为空说明是模板空行
                task = dict(zip(headers, row))
                if not task.get('任务分类'):
                    continue  # 跳过无任务分类的模板行
                tasks.append(task)
            wb.close()
        return tasks

    def load_pending_tasks(self) -> List[Dict[str, Any]]:
        """读取所有"待执行"状态的任务（按序号升序）

        任务状态为 None 或 "待执行" 都视为待执行。
        """
        all_tasks = self.load_all_tasks()
        pending = [
            t for t in all_tasks
            if t.get('任务状态') in (None, '', STATUS_PENDING)
        ]
        pending.sort(key=lambda t: t.get('序号', 0))
        return pending

    def load_task_by_no(self, task_no: int) -> Optional[Dict[str, Any]]:
        """按序号读取单个任务"""
        for t in self.load_all_tasks():
            if t.get('序号') == task_no:
                return t
        return None

    # --------------------------------------------------------
    # 领取任务（线程安全）
    # --------------------------------------------------------

    def claim_next_task(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """领取下一个"待执行"任务（线程安全）

        流程：
          1. 读取所有待执行任务
          2. 取序号最小的一个
          3. 将其状态改为"执行中"，填写执行Agent
          4. 保存并返回该任务字典

        Args:
            agent_id: Agent 编号（如 'Agent-1'）

        Returns:
            被领取的任务字典；无待执行任务时返回 None
        """
        with self._lock:
            # 在锁内完成"读取-修改-保存"，避免并发领取同一任务
            wb = openpyxl.load_workbook(self.task_file, data_only=True)
            ws = wb[SHEET_NAME]
            headers = [c.value for c in ws[1]]

            # 找到第一个待执行任务
            target_row = None
            target_task = None
            for r in range(2, ws.max_row + 1):
                seq = ws.cell(r, COLUMN_INDEX['序号']).value
                if seq is None:
                    continue
                # 跳过无任务分类的模板空行
                if not ws.cell(r, COLUMN_INDEX['任务分类']).value:
                    continue
                status = ws.cell(r, COLUMN_INDEX['任务状态']).value
                if status in (None, '', STATUS_PENDING):
                    target_row = r
                    target_task = dict(zip(headers, [
                        ws.cell(r, i).value for i in range(1, len(headers) + 1)
                    ]))
                    break

            if target_row is None:
                wb.close()
                return None

            # 标记为执行中
            ws.cell(target_row, COLUMN_INDEX['任务状态']).value = STATUS_RUNNING
            ws.cell(target_row, COLUMN_INDEX['执行Agent']).value = agent_id
            # 记录开始时间
            start_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            ws.cell(target_row, COLUMN_INDEX['开始时间']).value = start_time

            wb.save(self.task_file)
            wb.close()

            # 更新返回的任务字典
            target_task['任务状态'] = STATUS_RUNNING
            target_task['执行Agent'] = agent_id
            target_task['开始时间'] = start_time
            return target_task

    # --------------------------------------------------------
    # 回填结果（线程安全）
    # --------------------------------------------------------

    def complete_task(self, task_no: int, result: Dict[str, Any]) -> bool:
        """回填任务执行结果（线程安全）

        Args:
            task_no: 任务序号
            result: 结果字典，可包含以下 key（均可选，未提供则不回填该列）：
                - 开始时间: str (yyyy-mm-dd hh:mm:ss)
                - 结束时间: str
                - 用时: str (如 "2分15秒")
                - 产品数量: int
                - 数据行数: int
                - sheet数量: int
                - 导出文件名称: str
                - 检查文件名称: str

        Returns:
            True 表示回填成功
        """
        result = dict(result)
        result['任务状态'] = STATUS_DONE
        return self._fill_task(task_no, result)

    def fail_task(self, task_no: int, error_msg: str = '') -> bool:
        """标记任务为异常（线程安全）

        Args:
            task_no: 任务序号
            error_msg: 异常信息（写入用时列作为占位，便于用户快速定位）
        """
        result = {
            '任务状态': STATUS_ERROR,
            '用时': error_msg[:200] if error_msg else STATUS_ERROR,
        }
        # 若开始时间已记录但结束时间未记录，补一个结束时间
        return self._fill_task(task_no, result, fill_end_time_if_missing=True)

    def _fill_task(
        self,
        task_no: int,
        values: Dict[str, Any],
        fill_end_time_if_missing: bool = False,
    ) -> bool:
        """内部回填实现（已持锁）"""
        with self._lock:
            # 用普通 mode 打开（保留公式，仅写入值）
            wb = openpyxl.load_workbook(self.task_file)
            ws = wb[SHEET_NAME]

            target_row = None
            for r in range(2, ws.max_row + 1):
                if ws.cell(r, COLUMN_INDEX['序号']).value == task_no:
                    target_row = r
                    break

            if target_row is None:
                wb.close()
                return False

            # 回填提供的列
            for col_name, value in values.items():
                if col_name in COLUMN_INDEX and value is not None:
                    ws.cell(target_row, COLUMN_INDEX[col_name]).value = value

            # 补结束时间
            if fill_end_time_if_missing:
                end_cell = ws.cell(target_row, COLUMN_INDEX['结束时间'])
                if not end_cell.value:
                    end_cell.value = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            wb.save(self.task_file)
            wb.close()
            return True

    # --------------------------------------------------------
    # 统计与查询
    # --------------------------------------------------------

    def get_summary(self) -> Dict[str, int]:
        """获取任务状态汇总"""
        all_tasks = self.load_all_tasks()
        summary = {
            '总任务数': len(all_tasks),
            STATUS_PENDING: 0,
            STATUS_RUNNING: 0,
            STATUS_DONE: 0,
            STATUS_ERROR: 0,
        }
        for t in all_tasks:
            status = t.get('任务状态') or STATUS_PENDING
            if status in summary:
                summary[status] += 1
            else:
                summary[status] = summary.get(status, 0) + 1
        return summary


# --------------------------------------------------------
    # 确认状态持久化（v2.1.12 新增）
    # --------------------------------------------------------
    #
    # 把 confirmation_status._records 持久化到 Excel 的隐藏 Sheet。
    # v2.1.39 起 Agent 不再自动加载历史确认记录：每次运行必须由用户
    # 逐项显式确认，本方法仅作为人工维护/重建确认状态的工具入口。
    #

    def load_confirmations(self) -> List[Dict[str, Any]]:
        """从 Excel 读取所有确认状态记录。

        Returns:
            [{'task_no': int, 'item_name': str, 'value': str, 'source': str, 'timestamp': str}, ...]
            当确认状态 Sheet 不存在时返回空列表。
        """
        with self._lock:
            wb = openpyxl.load_workbook(self.task_file, data_only=True)
            if CONFIRMATION_SHEET_NAME not in wb.sheetnames:
                wb.close()
                return []
            ws = wb[CONFIRMATION_SHEET_NAME]
            rows = []
            headers = [c.value for c in ws[1]] if ws.max_row >= 1 else []
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not any(row):
                    continue
                rec = dict(zip(headers, row))
                rows.append(rec)
            wb.close()
        return rows

    def save_confirmation(
        self,
        task_no: int,
        item_name: str,
        value: str,
        source: str,
        timestamp: str,
    ) -> bool:
        """写入单条确认状态到 Excel（覆盖同 task_no + item_name 的旧记录）。"""
        with self._lock:
            wb = openpyxl.load_workbook(self.task_file)
            if CONFIRMATION_SHEET_NAME not in wb.sheetnames:
                ws = wb.create_sheet(CONFIRMATION_SHEET_NAME)
                ws.append(['task_no', 'item_name', 'value', 'source', 'timestamp'])
            else:
                ws = wb[CONFIRMATION_SHEET_NAME]
            # 删除旧记录
            to_delete = []
            for r in range(2, ws.max_row + 1):
                if ws.cell(r, 1).value == task_no and ws.cell(r, 2).value == item_name:
                    to_delete.append(r)
            for r in reversed(to_delete):
                ws.delete_rows(r, 1)
            # 写入新记录
            ws.append([task_no, item_name, value, source, timestamp])
            wb.save(self.task_file)
            wb.close()
        return True

    def save_confirmations_batch(
        self,
        records: List[Dict[str, Any]],
    ) -> bool:
        """批量写入确认状态（每个 record 含 task_no/item_name/value/source/timestamp）。

        实现：对每个 record 单独调 save_confirmation（最简单一致）。
        """
        for rec in records:
            self.save_confirmation(
                task_no=rec.get('task_no'),
                item_name=rec.get('item_name'),
                value=rec.get('value', ''),
                source=rec.get('source', 'user'),
                timestamp=rec.get('timestamp', ''),
            )
        return True


# ============================================================
# 便捷函数
# ============================================================

def format_duration(seconds: float) -> str:
    """将秒数格式化为用时文本（如 "2分15秒"）"""
    if seconds < 60:
        return f'{int(seconds)}秒'
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    if minutes < 60:
        return f'{minutes}分{secs}秒'
    hours = int(minutes // 60)
    mins = minutes % 60
    return f'{hours}小时{mins}分{secs}秒'


def compute_duration(start_time_str: str, end_time_str: str) -> str:
    """根据开始/结束时间字符串计算用时文本

    Args:
        start_time_str: 开始时间 (yyyy-mm-dd hh:mm:ss)
        end_time_str: 结束时间

    Returns:
        用时文本（如 "2分15秒"），解析失败返回 ""
    """
    try:
        fmt = '%Y-%m-%d %H:%M:%S'
        start = datetime.strptime(start_time_str, fmt)
        end = datetime.strptime(end_time_str, fmt)
        return format_duration((end - start).total_seconds())
    except (ValueError, TypeError):
        return ''


if __name__ == '__main__':
    # 自检：打印任务汇总
    tm = TaskManager()
    summary = tm.get_summary()
    print('=' * 50)
    print('任务管理表状态汇总')
    print('=' * 50)
    for k, v in summary.items():
        print(f'  {k}: {v}')

    pending = tm.load_pending_tasks()
    print(f'\n待执行任务（前 5 个）:')
    for t in pending[:5]:
        print(f'  [{t["序号"]}] [{t["任务分类"]}] {t["任务主题"]}')
        print(f'      内容: {t["任务内容"]}')
        print(f'      路径: {t["导出文件路径"]}')
