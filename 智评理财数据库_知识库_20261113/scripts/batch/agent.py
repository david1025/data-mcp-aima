#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
agent - 任务执行 Agent

版本: v1.0
创建日期: 2026-07-27

核心职责：
  单个 Agent 的工作循环：
    1. 向 TaskManager 领取下一个"待执行"任务
    2. 通过 TaskRouter 路由并执行任务
    3. 将执行结果回填到任务管理表
    4. 重复直到无待执行任务

每个 Agent 拥有独立的日志对象，日志文件输出到知识库根目录的"日志/"下。
Agent 编号：Agent-1 / Agent-2 / Agent-3

设计说明：
  - Agent 是无状态的循环器，状态全部由 TaskManager（Excel 表）维护
  - Agent 之间通过 TaskManager.claim_next_task 的锁机制实现任务互斥领取
  - 任务执行失败不重试，直接标记为"异常"并领取下一个
"""

__version__ = '1.0.0'

import importlib.util
import os
import sys
import time
import traceback
from datetime import datetime
from typing import Optional, Dict, Any, List

# 统一引导：通过 kb_path 收敛 scripts/ 依赖
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_THIS_DIR)  # scripts/ 目录（统一代码根）
_SCRIPTS_DIR = _KB_ROOT
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

import my_log
from task_manager import TaskManager, compute_duration, format_duration
from task_router import dispatch, TaskResult, ConfirmationGateError


# ============================================================
# TaskAgent - 单 Agent 执行器
# ============================================================

class TaskAgent:
    """单个任务执行 Agent

    用法：
        agent = TaskAgent(agent_id='Agent-1')
        agent.run()  # 阻塞循环，直到无待执行任务
    """

    def __init__(
        self,
        agent_id: str,
        task_manager: Optional[TaskManager] = None,
        logger=None,
    ):
        """
        Args:
            agent_id: Agent 编号（如 'Agent-1'）
            task_manager: 任务管理器（None 时使用默认实例）
            logger: 日志对象（None 时新建）
        """
        self.agent_id = agent_id
        self.task_manager = task_manager or TaskManager()
        self.logger = logger or self._create_logger()
        self.executed_count = 0      # 已执行任务数
        self.success_count = 0       # 成功数
        self.fail_count = 0          # 失败数
        self.gate_blocked_count = 0  # 门禁阻断数（v2.1.12 新增）
        self.total_duration = 0.0    # 累计耗时（秒）

    def _create_logger(self):
        """为 Agent 创建独立的日志对象"""
        return my_log.MyLogger(name=f'{self.agent_id}_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    # --------------------------------------------------------
    # 主循环
    # --------------------------------------------------------

    def run(self) -> Dict[str, int]:
        """Agent 主循环：领取 -> 执行 -> 回填 -> 下一个

        v2.1.12 安全加固：
          - 任务执行前若门禁未通过（ConfirmationGateError），Agent 把当前
            任务标记为「待确认」状态（撤销「执行中」），退出主循环。
          - 状态字段被覆盖为"待确认"，方便用户在 Excel 中继续确认后改回
            「待执行」再触发下一轮执行。
          - 所有必填确认项必须由用户显式确认（v2.1.38 起不再支持 --yes
            自动采用默认值）。
          - v2.1.39 起不再从 Excel 加载历史确认记录：每次运行都从零开始，
            所有必填确认项必须由用户在本次会话中逐项显式确认，
            即使 Excel 中存在历史确认记录也不复用。

        Returns:
            执行统计字典：{executed, success, fail, gate_blocked, total_duration}
        """
        self.logger.info('=' * 60)
        self.logger.info(f'{self.agent_id} 启动')
        self.logger.info('=' * 60)

        while True:
            # 1. 领取任务
            task = self.task_manager.claim_next_task(self.agent_id)
            if task is None:
                self.logger.info(f'{self.agent_id}: 无待执行任务，退出循环')
                break

            seq = task.get('序号')
            self.logger.info(f'{self.agent_id}: 已领取任务 #{seq} [{task.get("任务分类")}] {task.get("任务主题")}')

            # 2. 执行任务
            start_ts = time.time()
            start_time_str = task.get('开始时间') or datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            result: Optional[TaskResult] = None
            error_msg = ''

            try:
                # v2.2 任务计时隔离：每个任务执行前清空计时状态（与 §15 历史任务隔离机制一致）
                try:
                    from task_timing import clear as _clear_task_timing
                    _clear_task_timing()
                except Exception:
                    pass
                result = dispatch(
                    task,
                    logger=self.logger,
                )
                self.logger.info(f'{self.agent_id}: 任务 #{seq} 执行完成 -> {result}')
            except ConfirmationGateError as ge:
                # v2.1.12：门禁未通过，撤销执行中、标记为「待确认」，
                # 退出循环（不再领取新任务，避免后续任务在没有显式确认的
                # 情况下被默认值静默通过）。
                self.gate_blocked_count += 1
                end_ts = time.time()
                end_time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                duration = end_ts - start_ts
                duration_str = format_duration(duration)
                self.total_duration += duration
                self.executed_count += 1

                # 撤销"执行中"，回填为"待确认"（用时列记录缺失项清单便于排查）
                unconfirmed_str = ', '.join(ge.unconfirmed)
                self.task_manager._fill_task(seq, {
                    '任务状态': '待确认',
                    '结束时间': end_time_str,
                    '用时': f'门禁阻断：未确认 {unconfirmed_str}',
                    '导出文件名称': '',
                    '检查文件名称': '',
                })
                self.logger.error(
                    f'{self.agent_id}: 任务 #{seq} 门禁未通过，标记为「待确认」并退出 Agent 循环'
                )
                # 退出循环
                break
            except Exception as e:
                error_msg = f'{type(e).__name__}: {e}'
                self.logger.error(f'{self.agent_id}: 任务 #{seq} 执行失败: {error_msg}')
                self.logger.error(traceback.format_exc())

            end_ts = time.time()
            end_time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            duration = end_ts - start_ts
            duration_str = format_duration(duration)
            self.total_duration += duration
            self.executed_count += 1

            # 3. 回填结果
            if result is not None and result.export_file is not None:
                # 成功
                self.success_count += 1
                export_basename = os.path.basename(result.export_file) if result.export_file else ''
                check_basename = os.path.basename(result.check_file) if result.check_file else ''

                self.task_manager.complete_task(seq, {
                    '开始时间': start_time_str,
                    '结束时间': end_time_str,
                    '用时': duration_str,
                    '产品数量': result.product_count,
                    '数据行数': result.row_count,
                    'sheet数量': result.sheet_count,
                    '导出文件名称': export_basename,
                    '检查文件名称': check_basename,
                })
                self.logger.info(
                    f'{self.agent_id}: 任务 #{seq} 已回填(已完成) '
                    f'用时={duration_str} 产品={result.product_count} 行={result.row_count} sheet={result.sheet_count}'
                )
            else:
                # 失败（result 为 None 或无导出文件）
                self.fail_count += 1
                # 即使部分失败也可能有产物，尽量回填已有的
                if result is not None:
                    self.task_manager.complete_task(seq, {
                        '开始时间': start_time_str,
                        '结束时间': end_time_str,
                        '用时': duration_str + (' (异常)' if error_msg else ''),
                        '产品数量': result.product_count,
                        '数据行数': result.row_count,
                        'sheet数量': result.sheet_count,
                        '导出文件名称': os.path.basename(result.export_file) if result.export_file else '',
                        '检查文件名称': os.path.basename(result.check_file) if result.check_file else '',
                    })
                    # 状态覆盖为异常（complete_task 已设为已完成，这里改为异常）
                    if error_msg:
                        self.task_manager.fail_task(seq, error_msg)
                else:
                    self.task_manager.fail_task(seq, error_msg or '执行失败，无产物')
                self.logger.warn(
                    f'{self.agent_id}: 任务 #{seq} 已回填(异常) 用时={duration_str} 错误={error_msg}'
                )

        # 循环结束
        stats = {
            'executed': self.executed_count,
            'success': self.success_count,
            'fail': self.fail_count,
            'gate_blocked': self.gate_blocked_count,
            'total_duration': round(self.total_duration, 2),
        }
        self.logger.info('=' * 60)
        self.logger.info(f'{self.agent_id} 结束: {stats}')
        self.logger.info('=' * 60)
        return stats

    # --------------------------------------------------------
    # 单任务执行（便于外部指定任务号执行）
    # --------------------------------------------------------

    def execute_single(self, task_no: int) -> Optional[TaskResult]:
        """执行指定序号的单个任务（不领取，直接执行）

        用于 --task-no 模式：用户指定某个任务号执行。

        v2.1.12 安全加固：
          - 捕获 ConfirmationGateError 并把任务标记为「待确认」后返回 None。

        Args:
            task_no: 任务序号

        Returns:
            TaskResult 或 None
        """
        task = self.task_manager.load_task_by_no(task_no)
        if task is None:
            self.logger.error(f'{self.agent_id}: 任务 #{task_no} 不存在')
            return None

        # 标记为执行中
        self.task_manager._fill_task(task_no, {
            '任务状态': '执行中',
            '执行Agent': self.agent_id,
            '开始时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        })

        self.logger.info(f'{self.agent_id}: 执行指定任务 #{task_no} [{task.get("任务分类")}]')

        start_ts = time.time()
        start_time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        result = None
        error_msg = ''

        try:
            # v2.2 任务计时隔离：单任务执行前清空计时状态
            try:
                from task_timing import clear as _clear_task_timing
                _clear_task_timing()
            except Exception:
                pass
            result = dispatch(
                task,
                logger=self.logger,
            )
        except ConfirmationGateError as ge:
            self.gate_blocked_count += 1
            unconfirmed_str = ', '.join(ge.unconfirmed)
            self.task_manager._fill_task(task_no, {
                '任务状态': '待确认',
                '结束时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                '用时': f'门禁阻断：未确认 {unconfirmed_str}',
                '导出文件名称': '',
                '检查文件名称': '',
            })
            self.logger.error(
                f'{self.agent_id}: 任务 #{task_no} 门禁未通过，标记为「待确认」'
            )
            return None
        except Exception as e:
            error_msg = f'{type(e).__name__}: {e}'
            self.logger.error(f'{self.agent_id}: 任务 #{task_no} 执行失败: {error_msg}')
            self.logger.error(traceback.format_exc())

        end_time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        duration_str = format_duration(time.time() - start_ts)

        if result is not None and result.export_file is not None:
            self.task_manager.complete_task(task_no, {
                '开始时间': start_time_str,
                '结束时间': end_time_str,
                '用时': duration_str,
                '产品数量': result.product_count,
                '数据行数': result.row_count,
                'sheet数量': result.sheet_count,
                '导出文件名称': os.path.basename(result.export_file),
                '检查文件名称': os.path.basename(result.check_file) if result.check_file else '',
            })
        else:
            self.task_manager.fail_task(task_no, error_msg or '执行失败')

        return result


if __name__ == '__main__':
    # 自检：单 Agent 执行所有待执行任务
    agent = TaskAgent(agent_id='Agent-1')
    stats = agent.run()
    print('\n执行统计:')
    for k, v in stats.items():
        print(f'  {k}: {v}')
