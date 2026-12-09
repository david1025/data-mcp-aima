#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
batch_runner - 批量测试主入口

版本: v1.0
创建日期: 2026-07-27

核心职责：
  1. 启动 N 个 Agent 并行执行任务管理表中的待执行任务
  2. 支持命令行参数：--agents N、--task-no、--dry-run、--summary
  3. 全部完成后输出汇总报告

并行机制：
  使用 ThreadPoolExecutor(max_workers=N) 模拟 N 个 Agent。
  各 Agent 通过 TaskManager.claim_next_task 的锁机制互斥领取任务，
  数据库查询与 ES 查询是 IO 密集型，线程池可显著提升吞吐。

使用方式：
  # 执行全部待执行任务（默认 3 个 Agent 并行）
  python batch_runner.py

  # 指定 5 个 Agent 并行
  python batch_runner.py --agents 5

  # 仅执行指定序号的任务（单 Agent 顺序执行）
  python batch_runner.py --task-no 1
  python batch_runner.py --task-no 1 5 8

  # 预览任务参数解析结果（不执行）
  python batch_runner.py --dry-run

  # 仅查看任务状态汇总
  python batch_runner.py --summary

  # 串行模式（1 个 Agent，便于调试）
  python batch_runner.py --agents 1
"""

__version__ = '1.0.0'

import argparse
import importlib.util
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import List, Dict, Any, Optional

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
from task_manager import TaskManager
from task_router import dispatch, preview_params, TaskResult
from agent import TaskAgent


# ============================================================
# 批量执行器
# ============================================================

class BatchRunner:
    """批量测试执行器

    管理 N 个 Agent 并行执行任务管理表中的待执行任务。

    v2.1.12 安全加固：
      - 所有必填确认项必须由用户显式确认，门禁未通过则中断等待确认
      - 不支持 --yes 自动采用默认值（v2.1.38 移除 auto_register_defaults）
    """

    def __init__(
        self,
        agent_count: int = 3,
        task_manager: Optional[TaskManager] = None,
    ):
        """
        Args:
            agent_count: Agent 数量（默认 3）
            task_manager: 任务管理器（None 时使用默认实例）
        """
        self.agent_count = max(1, agent_count)
        self.task_manager = task_manager or TaskManager()
        self.logger = my_log.MyLogger(name=f'batch_runner_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    def run_parallel(self) -> Dict[str, Any]:
        """并行执行所有待执行任务

        Returns:
            汇总字典：{total, success, fail, duration, agent_stats}
        """
        # 先检查是否有待执行任务
        pending = self.task_manager.load_pending_tasks()
        if not pending:
            self.logger.info('无待执行任务')
            print('无待执行任务')
            return {'total': 0, 'success': 0, 'fail': 0, 'duration': 0, 'agent_stats': []}

        self.logger.info(f'待执行任务 {len(pending)} 个，启动 {self.agent_count} 个 Agent 并行执行')
        print(f'\n待执行任务: {len(pending)} 个')
        print(f'Agent 数量: {self.agent_count}')
        print(f'确认项策略: 必填确认项必须由用户显式确认，门禁未通过则中断等待确认')
        print(f'开始时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
        print('=' * 60)

        start_ts = time.time()

        # 每个 Agent 独立运行（共享同一个 TaskManager 实例，锁机制保证互斥领取）
        agent_ids = [f'Agent-{i+1}' for i in range(self.agent_count)]

        with ThreadPoolExecutor(max_workers=self.agent_count) as executor:
            futures = {
                executor.submit(self._run_agent, aid): aid
                for aid in agent_ids
            }
            agent_stats = []
            for future in as_completed(futures):
                aid = futures[future]
                try:
                    stats = future.result()
                    agent_stats.append({'agent_id': aid, **stats})
                    self.logger.info(f'{aid} 完成: {stats}')
                except Exception as e:
                    self.logger.error(f'{aid} 异常退出: {e}')
                    agent_stats.append({
                        'agent_id': aid,
                        'executed': 0, 'success': 0, 'fail': 0,
                        'total_duration': 0, 'error': str(e),
                    })

        duration = round(time.time() - start_ts, 2)

        # 汇总
        total_executed = sum(s.get('executed', 0) for s in agent_stats)
        total_success = sum(s.get('success', 0) for s in agent_stats)
        total_fail = sum(s.get('fail', 0) for s in agent_stats)
        total_gate_blocked = sum(s.get('gate_blocked', 0) for s in agent_stats)

        summary = {
            'total': total_executed,
            'success': total_success,
            'fail': total_fail,
            'gate_blocked': total_gate_blocked,
            'duration': duration,
            'agent_stats': agent_stats,
        }

        self._print_summary(summary)
        return summary

    def _run_agent(self, agent_id: str) -> Dict[str, int]:
        """运行单个 Agent（线程池 worker）"""
        # 每个 Agent 共享同一个 TaskManager 实例（线程安全）
        agent = TaskAgent(
            agent_id=agent_id,
            task_manager=self.task_manager,
        )
        return agent.run()

    def run_single(self, task_no: int) -> Optional[TaskResult]:
        """执行指定序号的单个任务

        Args:
            task_no: 任务序号
        """
        agent = TaskAgent(
            agent_id='Agent-Single',
            task_manager=self.task_manager,
        )
        return agent.execute_single(task_no)

    def run_tasks(self, task_nos: List[int]) -> List[Dict[str, Any]]:
        """顺序执行多个指定序号的任务

        Args:
            task_nos: 任务序号列表
        """
        results = []
        for no in task_nos:
            self.logger.info(f'执行任务 #{no}')
            r = self.run_single(no)
            results.append({
                'task_no': no,
                'success': r is not None and r.export_file is not None,
                'result': r.to_dict() if r else None,
            })
        return results

    def dry_run(self) -> List[Dict[str, Any]]:
        """预览所有任务的参数解析结果（不执行）"""
        tasks = self.task_manager.load_all_tasks()
        previews = []
        print('=' * 70)
        print('任务参数解析预览（dry-run，不执行）')
        print('=' * 70)
        for t in tasks:
            p = preview_params(t)
            previews.append(p)
            print(f'\n[#{p["序号"]}] [{p["任务分类"]}] {p["任务主题"]}')
            content = t.get("任务内容") or ""
            print(f'  内容: {content[:80]}')
            print(f'  机构: name={p["org_name"]}, type={p["org_type"]}')
            print(f'  日期: {p["date_info"]}')
            print(f'  输出: {p["output_dir"]}')
        print(f'\n共 {len(previews)} 个任务')
        return previews

    def show_summary(self):
        """显示任务状态汇总"""
        summary = self.task_manager.get_summary()
        print('=' * 50)
        print('任务管理表状态汇总')
        print('=' * 50)
        for k, v in summary.items():
            print(f'  {k}: {v}')

        pending = self.task_manager.load_pending_tasks()
        if pending:
            print(f'\n待执行任务（{len(pending)} 个）:')
            for t in pending:
                print(f'  [{t["序号"]}] [{t["任务分类"]}] {t["任务主题"]}')

    def show_confirmation_checklist(self):
        """v2.1.7：显示所有任务的确认项清单（不执行任务）

        用法：python batch_runner.py --check-confirmations

        输出格式：每个任务一份确认清单 Markdown 文本，包含
          - 通用 10 项必填确认（v2.1.7 升级：原 9 项 + 存续产品模式）
          - 该任务分类对应的专项必填项
          - 任务内容关键词触发的进一步确认项
          - 每项的默认值提示
        """
        try:
            from confirmation_inference import build_confirmation_checklist_text
        except ImportError:
            print('❌ 确认项管理模块未找到，请确认 scripts/confirmation_inference.py 存在且 sys.path 正确')
            return

        all_tasks = self.task_manager.load_all_tasks()
        pending = [t for t in all_tasks if t.get('任务状态') in (None, '', '待执行')]

        print('=' * 70)
        print(f'确认项清单（待执行任务 {len(pending)} 个）')
        print('=' * 70)

        for i, task in enumerate(pending, 1):
            print()
            print(build_confirmation_checklist_text(task))
            if i < len(pending):
                print()
                print('─' * 70)

    def _print_summary(self, summary: Dict[str, Any]):
        """打印执行汇总"""
        print('\n' + '=' * 60)
        print('批量执行完成')
        print('=' * 60)
        print(f'总任务数: {summary["total"]}')
        print(f'成功: {summary["success"]}')
        print(f'失败: {summary["fail"]}')
        print(f'门禁阻断: {summary.get("gate_blocked", 0)}')
        print(f'总耗时: {summary["duration"]} 秒')
        print()
        print('各 Agent 执行情况:')
        for s in summary['agent_stats']:
            dur = s.get('total_duration', 0)
            print(f'  {s["agent_id"]}: 执行 {s.get("executed", 0)} 个 '
                  f'(成功 {s.get("success", 0)} / 失败 {s.get("fail", 0)} / '
                  f'门禁阻断 {s.get("gate_blocked", 0)})，耗时 {dur}s')
        print('=' * 60)

        # 查看异常任务 & 待确认任务
        all_tasks = self.task_manager.load_all_tasks()
        failed = [t for t in all_tasks if t.get('任务状态') == '异常']
        gate_pending = [t for t in all_tasks if t.get('任务状态') == '待确认']
        if failed:
            print(f'\n异常任务（{len(failed)} 个）:')
            for t in failed:
                print(f'  [{t["序号"]}] {t["任务主题"]} - {t.get("用时", "")}')
        if gate_pending:
            print(f'\n门禁阻断待确认任务（{len(gate_pending)} 个）:')
            for t in gate_pending:
                print(f'  [{t["序号"]}] {t["任务主题"]} - {t.get("用时", "")}')
            print('\n请在 Excel 中确认/调整必填项后，把「任务状态」改回「待执行」再重跑；')
            print('所有必填确认项必须由用户显式确认，未确认项不会自动采用默认值。')


# ============================================================
# 命令行入口
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description='智评理财数据库 - 批量测试执行器',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 执行全部待执行任务（默认 3 个 Agent 并行）
  python batch_runner.py

  # 指定 5 个 Agent 并行
  python batch_runner.py --agents 5

  # 仅执行指定序号的任务
  python batch_runner.py --task-no 1
  python batch_runner.py --task-no 1 5 8

  # 预览任务参数解析（不执行）
  python batch_runner.py --dry-run

  # 查看任务状态汇总
  python batch_runner.py --summary

  # 串行模式（调试用）
  python batch_runner.py --agents 1
        """,
    )
    parser.add_argument('--agents', type=int, default=3,
                        help='Agent 数量（默认 3，并行执行）')
    parser.add_argument('--task-no', type=int, nargs='+', default=None,
                        help='执行指定序号的任务（可指定多个）')
    parser.add_argument('--dry-run', action='store_true',
                        help='仅预览参数解析，不执行任务')
    parser.add_argument('--summary', action='store_true',
                        help='仅显示任务状态汇总')
    parser.add_argument('--check-confirmations', action='store_true',
                        help='仅显示确认项清单（v2.1.7）：不执行任务，只展示每个任务的必填确认项')
    parser.add_argument('--task-file', type=str, default=None,
                        help='任务管理表路径（默认使用同目录下的 xlsx）')

    args = parser.parse_args()

    # 初始化
    task_manager = TaskManager(args.task_file) if args.task_file else TaskManager()
    runner = BatchRunner(
        agent_count=args.agents,
        task_manager=task_manager,
    )

    if args.summary:
        runner.show_summary()
        return

    if args.check_confirmations:
        runner.show_confirmation_checklist()
        return

    if args.dry_run:
        runner.dry_run()
        return

    if args.task_no:
        results = runner.run_tasks(args.task_no)
        print('\n执行结果:')
        for r in results:
            status = '✓ 成功' if r['success'] else '✗ 失败'
            print(f'  任务 #{r["task_no"]}: {status}')
        return

    # 默认：并行执行全部待执行任务
    runner.run_parallel()


if __name__ == '__main__':
    main()
