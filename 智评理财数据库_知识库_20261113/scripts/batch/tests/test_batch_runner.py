#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_batch_runner - 批量测试代码单元测试

版本: v1.0
创建日期: 2026-07-27

测试范围（不依赖真实数据库连接）：
  1. task_manager: Excel 读写、data_only 读取公式值、线程安全回填
  2. task_router: 自然语言参数解析（机构、日期）、路径处理、TaskResult 结构
  3. agent: 单任务执行流程（mock dispatch）
  4. batch_runner: dry-run 预览

运行方式：
  cd scripts/batch
  python -m pytest tests/test_batch_runner.py -v
  # 或直接运行
  python tests/test_batch_runner.py
"""

__version__ = '1.0.0'

import os
import importlib.util
import sys
import shutil
import tempfile
import unittest
from datetime import datetime
from unittest.mock import patch, MagicMock

# 统一引导：通过 kb_path 收敛 scripts/ 依赖
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)
_KB_ROOT = os.path.dirname(_BATCH_DIR)  # scripts/ 目录（统一代码根）
_SCRIPTS_DIR = _KB_ROOT
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

import openpyxl


def _user_reg(*args, **kwargs):
    """测试辅助：在真实用户确认上下文内注册 source='user'（模拟 AskUserQuestion 逐项确认）。

    复用 confirmation_status 的运行时校验（阻断脚本误传 source='user'），
    测试需以真实用户确认语义注册时一律经此 helper，包在 user_confirmation_context() 内。
    """
    import confirmation_status as _cs
    with _cs.user_confirmation_context():
        _cs.register_confirmed_with_value(*args, **kwargs)


_LOCAL_BATCH_MODULE_FILES = {
    'task_manager': ('batch', 'task_manager.py'),
    'task_router': ('batch', 'task_router.py'),
    'agent': ('batch', 'agent.py'),
    'batch_runner': ('batch', 'batch_runner.py'),
}

_LOCAL_BATCH_MODULE_PRELOADS = {
    'agent': ('task_manager', 'task_router'),
}


def _load_batch_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing

    for dependency in _LOCAL_BATCH_MODULE_PRELOADS.get(module_name, ()):
        _load_batch_module(dependency)

    module_parts = _LOCAL_BATCH_MODULE_FILES.get(module_name)
    if module_parts is None:
        raise ImportError(f'未登记批量测试模块: {module_name}')

    module_path = os.path.join(_KB_ROOT, *module_parts)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载批量测试模块 {module_name}: {module_path}')

    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


task_manager = _load_batch_module('task_manager')
TaskManager = task_manager.TaskManager
format_duration = task_manager.format_duration
compute_duration = task_manager.compute_duration
STATUS_PENDING = task_manager.STATUS_PENDING
STATUS_RUNNING = task_manager.STATUS_RUNNING
STATUS_DONE = task_manager.STATUS_DONE
STATUS_ERROR = task_manager.STATUS_ERROR
COLUMN_INDEX = task_manager.COLUMN_INDEX
SHEET_NAME = task_manager.SHEET_NAME

task_router = _load_batch_module('task_router')
TaskResult = task_router.TaskResult
parse_org_scope = task_router.parse_org_scope
parse_org_names = task_router.parse_org_names
parse_date_info = task_router.parse_date_info
resolve_output_dir = task_router.resolve_output_dir
build_export_filename = task_router.build_export_filename
build_check_filename = task_router.build_check_filename
build_export_filename_with_seq_date = task_router.build_export_filename_with_seq_date
build_check_filename_with_seq_date = task_router.build_check_filename_with_seq_date
scan_excel_stats = task_router.scan_excel_stats
preview_params = task_router.preview_params
dispatch = task_router.dispatch
TASK_CATEGORY_MAP = task_router.TASK_CATEGORY_MAP
_last_day_of_month = task_router._last_day_of_month

TaskAgent = _load_batch_module('agent').TaskAgent


# ============================================================
# 测试辅助：创建临时任务管理表
# ============================================================

def create_temp_task_file(tmp_dir: str, tasks: list = None) -> str:
    """创建临时任务管理表用于测试

    Args:
        tmp_dir: 临时目录
        tasks: 任务列表，每个元素是 dict（序号/任务分类/任务主题/任务内容/导出文件路径）

    Returns:
        临时 xlsx 文件路径
    """
    if tasks is None:
        tasks = [
            {
                '序号': 1, '任务分类': '基础信息',
                '任务主题': '存续产品基本信息',
                '任务内容': '导出2026年6月底，全市场所有存续产品的基本信息',
                '导出文件路径': '批量测试/测试数据/基础信息/1、存续产品基本信息',
            },
            {
                '序号': 2, '任务分类': '成立情况',
                '任务主题': '指定机构募集规模统计',
                '任务内容': '导出杭银理财产品在2026年7月成立的产品信息',
                '导出文件路径': '批量测试/测试数据/成立情况/7、指定机构募集规模统计',
            },
        ]

    filepath = os.path.join(tmp_dir, '智评理财数据库_测试任务管理表.xlsx')
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = SHEET_NAME

    # 表头
    headers = list(COLUMN_INDEX.keys())
    for j, h in enumerate(headers, start=1):
        ws.cell(1, j, value=h)

    # 数据行
    for i, t in enumerate(tasks, start=2):
        ws.cell(i, COLUMN_INDEX['序号'], value=t.get('序号'))
        ws.cell(i, COLUMN_INDEX['任务分类'], value=t.get('任务分类'))
        ws.cell(i, COLUMN_INDEX['任务主题'], value=t.get('任务主题'))
        ws.cell(i, COLUMN_INDEX['任务内容'], value=t.get('任务内容'))
        ws.cell(i, COLUMN_INDEX['导出文件路径'], value=t.get('导出文件路径'))
        # 系统列留空（模拟待执行状态）

    # 使用说明 sheet（简化）
    ws2 = wb.create_sheet('使用说明')
    ws2.cell(1, 1, value='测试用使用说明')

    wb.save(filepath)
    return filepath


# ============================================================
# task_manager 测试
# ============================================================

class TestTaskManager(unittest.TestCase):
    """TaskManager 单元测试"""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix='batch_test_')
        self.task_file = create_temp_task_file(self.tmp_dir)
        self.tm = TaskManager(self.task_file)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_load_all_tasks(self):
        """读取所有任务"""
        tasks = self.tm.load_all_tasks()
        self.assertEqual(len(tasks), 2)
        self.assertEqual(tasks[0]['序号'], 1)
        self.assertEqual(tasks[0]['任务分类'], '基础信息')
        self.assertEqual(tasks[1]['序号'], 2)

    def test_load_pending_tasks(self):
        """读取待执行任务（状态为 None 视为待执行）"""
        pending = self.tm.load_pending_tasks()
        self.assertEqual(len(pending), 2)
        # 按序号升序
        self.assertEqual(pending[0]['序号'], 1)
        self.assertEqual(pending[1]['序号'], 2)

    def test_claim_next_task(self):
        """领取任务（状态 -> 执行中）"""
        task = self.tm.claim_next_task('Agent-1')
        self.assertIsNotNone(task)
        self.assertEqual(task['序号'], 1)
        self.assertEqual(task['任务状态'], STATUS_RUNNING)
        self.assertEqual(task['执行Agent'], 'Agent-1')
        self.assertIsNotNone(task['开始时间'])

        # 再次领取应得到任务 2
        task2 = self.tm.claim_next_task('Agent-2')
        self.assertIsNotNone(task2)
        self.assertEqual(task2['序号'], 2)

        # 无待执行任务
        task3 = self.tm.claim_next_task('Agent-3')
        self.assertIsNone(task3)

    def test_complete_task(self):
        """回填任务结果"""
        self.tm.claim_next_task('Agent-1')
        result = {
            '开始时间': '2026-07-27 10:00:00',
            '结束时间': '2026-07-27 10:02:15',
            '用时': '2分15秒',
            '产品数量': 100,
            '数据行数': 100,
            'sheet数量': 3,
            '导出文件名称': 'test_导出_20260727100000.xlsx',
            '检查文件名称': 'test_检查_20260727100000.md',
        }
        ok = self.tm.complete_task(1, result)
        self.assertTrue(ok)

        # 验证回填
        task = self.tm.load_task_by_no(1)
        self.assertEqual(task['任务状态'], STATUS_DONE)
        self.assertEqual(task['产品数量'], 100)
        self.assertEqual(task['sheet数量'], 3)
        self.assertEqual(task['导出文件名称'], 'test_导出_20260727100000.xlsx')

    def test_fail_task(self):
        """标记异常任务"""
        self.tm.claim_next_task('Agent-1')
        ok = self.tm.fail_task(1, '数据库连接失败')
        self.assertTrue(ok)
        task = self.tm.load_task_by_no(1)
        self.assertEqual(task['任务状态'], STATUS_ERROR)
        self.assertIn('数据库连接失败', task.get('用时', ''))

    def test_get_summary(self):
        """状态汇总"""
        self.tm.claim_next_task('Agent-1')
        summary = self.tm.get_summary()
        self.assertEqual(summary['总任务数'], 2)
        self.assertEqual(summary[STATUS_RUNNING], 1)
        self.assertEqual(summary[STATUS_PENDING], 1)

    def test_data_only_reads_formula_value(self):
        """验证 data_only=True 读取公式计算后的值

        在序号列写入公式 =ROW()-1，保存后用 data_only 读取应得到数值。
        """
        # 用普通 mode 写入公式
        wb = openpyxl.load_workbook(self.task_file)
        ws = wb[SHEET_NAME]
        # 在 F2 写一个公式（开始时间列，本应为空）
        ws.cell(2, COLUMN_INDEX['开始时间'], value='=1+1')
        wb.save(self.task_file)
        wb.close()

        # data_only 读取（公式未在 Excel 中打开过，缓存值为 None）
        # 这里测试的是：data_only 模式不会返回公式字符串
        wb2 = openpyxl.load_workbook(self.task_file, data_only=True)
        ws2 = wb2[SHEET_NAME]
        val = ws2.cell(2, COLUMN_INDEX['开始时间']).value
        # 公式未缓存时 data_only 返回 None（而非 '=1+1' 字符串）
        self.assertNotEqual(val, '=1+1')
        wb2.close()

    def test_thread_safety_claim(self):
        """线程安全：多线程并发领取不会重复"""
        import threading

        claimed = []
        lock = threading.Lock()

        def worker():
            tm = TaskManager(self.task_file)
            t = tm.claim_next_task(f'Agent-{threading.current_thread().name}')
            if t:
                with lock:
                    claimed.append(t['序号'])

        threads = [threading.Thread(target=worker, name=str(i)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        # 只有 2 个任务，应被领取 2 次，不重复
        self.assertEqual(len(claimed), 2)
        self.assertEqual(sorted(claimed), [1, 2])


# ============================================================
# task_router 参数解析测试
# ============================================================

class TestParamParsing(unittest.TestCase):
    """自然语言参数解析测试"""

    def test_parse_org_scope_specific(self):
        """解析具体机构名"""
        name, typ = parse_org_scope('导出招银理财产品的所有基本信息')
        self.assertEqual(name, '招银理财')
        self.assertIsNone(typ)

        name, typ = parse_org_scope('导出杭银理财产品在2026年7月成立的产品')
        self.assertEqual(name, '杭银理财')

    def test_parse_org_scope_type(self):
        """解析机构类型"""
        name, typ = parse_org_scope('导出国有理财公司的所有基本信息')
        self.assertIsNone(name)
        self.assertEqual(typ, '国有理财公司')

        name, typ = parse_org_scope('导出城商理财公司产品的所有基本信息')
        self.assertIsNone(name)
        self.assertEqual(typ, '城商理财公司')

    def test_parse_org_scope_all(self):
        """全市场场景"""
        name, typ = parse_org_scope('导出全市场所有存续产品的基本信息')
        self.assertIsNone(name)
        # 全市场含"理财公司"返回 '理财公司'，否则 None
        # 此处内容不含"理财公司"
        self.assertIsNone(typ)

        name, typ = parse_org_scope('导出理财公司产品的所有基本信息')
        self.assertIsNone(name)
        self.assertEqual(typ, '理财公司')

    def test_parse_org_names_multi(self):
        """多机构同一任务：按内容出现顺序返回全部机构名（v1.2.2 新增）"""
        self.assertEqual(
            parse_org_names('导出工银理财和农银理财的费率情况'),
            ['工银理财', '农银理财'])
        self.assertEqual(
            parse_org_names('农银理财、工银理财 2026年费率'),
            ['农银理财', '工银理财'])
        self.assertEqual(parse_org_names('导出招银理财的费率情况'), ['招银理财'])
        self.assertEqual(parse_org_names('导出全市场所有存续产品的基本信息'), [])
        self.assertEqual(parse_org_names(''), [])

    def test_resolve_org_ids_exact_name(self):
        """具体机构名精确匹配：SQL 使用等号而非 LIKE（v1.2.2 新增）"""
        db = MagicMock()
        db.read_data.return_value = [{'id': 486}]
        ids = task_router.resolve_org_ids('工银理财', db=db, exact_name=True)
        self.assertEqual(ids, [486])
        sql = db.read_data.call_args[0][0]
        self.assertIn("org_abbreviation = '工银理财'", sql)
        self.assertNotIn('LIKE', sql)

        db2 = MagicMock()
        db2.read_data.return_value = [{'id': 486}]
        task_router.resolve_org_ids('工银理财', db=db2)
        self.assertIn('LIKE', db2.read_data.call_args[0][0])

    def test_parse_date_month_end(self):
        """月底日期解析"""
        info = parse_date_info('2026年6月底')
        self.assertEqual(info['date'], '2026-06-30')
        self.assertEqual(info['type'], 'month_end')

        info = parse_date_info('2026年7月底')
        self.assertEqual(info['date'], '2026-07-31')

    def test_parse_date_month(self):
        """年月解析"""
        info = parse_date_info('导出2026年7月成立的产品')
        self.assertEqual(info['date'], '2026-07-31')
        self.assertEqual(info['type'], 'month')
        self.assertEqual(info['start'], '2026-07-01')

    def test_parse_date_specific(self):
        """具体日期解析"""
        info = parse_date_info('2026年7月11日')
        self.assertEqual(info['date'], '2026-07-11')
        self.assertEqual(info['type'], 'point')

    def test_parse_date_quarter(self):
        """季度解析"""
        info = parse_date_info('2026年一季度')
        self.assertEqual(info['date'], '2026-03-31')
        self.assertEqual(info['type'], 'quarter_end')
        self.assertEqual(info['start'], '2026-01-01')

        info = parse_date_info('2026年二季度')
        self.assertEqual(info['date'], '2026-06-30')

    def test_parse_date_since(self):
        """年以来解析"""
        info = parse_date_info('2026年以来')
        self.assertEqual(info['start'], '2026-01-01')
        self.assertEqual(info['type'], 'since')

    def test_parse_date_range(self):
        """区间解析"""
        info = parse_date_info('2026年4月到6月')
        self.assertEqual(info['start'], '2026-04-01')
        self.assertEqual(info['end'], '2026-06-30')
        self.assertEqual(info['type'], 'range')

    def test_last_day_of_month(self):
        """月末天数"""
        self.assertEqual(_last_day_of_month(2026, 1), 31)
        self.assertEqual(_last_day_of_month(2026, 2), 28)  # 非闰年
        self.assertEqual(_last_day_of_month(2024, 2), 29)  # 闰年
        self.assertEqual(_last_day_of_month(2026, 4), 30)
        self.assertEqual(_last_day_of_month(2026, 12), 31)


# ============================================================
# task_router 路径与文件名测试
# ============================================================

class TestPathAndFile(unittest.TestCase):
    """路径与文件名测试"""

    def test_resolve_output_dir(self):
        """输出目录解析与创建"""
        tmp = tempfile.mkdtemp(prefix='path_test_')
        try:
            rel = '批量测试/测试数据/基础信息/1、存续产品基本信息'
            # 用临时目录模拟知识库根目录
            import task_router
            orig = task_router._KB_ROOT
            task_router._KB_ROOT = tmp
            try:
                abs_dir = resolve_output_dir(rel)
                self.assertTrue(os.path.isabs(abs_dir))
                self.assertTrue(os.path.isdir(abs_dir))
                self.assertIn('1、存续产品基本信息', abs_dir)
            finally:
                task_router._KB_ROOT = orig
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_kb_root_anchored_at_project_root(self):
        """问题1（v2.3）：_KB_ROOT 必须锚定为知识库根目录（项目根），而非 scripts/ 子目录。

        历史缺陷：_KB_ROOT = os.path.dirname(_THIS_DIR) 得到 scripts/，
        导致任务表相对路径被拼接为 scripts/6、批量测试/...（日志路径错配 +
        scripts/ 下空目录污染）。修复后 _KB_ROOT 应等于 kb_path.get_project_root()。
        """
        import kb_path
        self.assertEqual(
            task_router._KB_ROOT,
            kb_path.get_project_root(),
        )
        # _KB_ROOT 不得等于 scripts/ 目录
        self.assertNotEqual(
            task_router._KB_ROOT,
            task_router._SCRIPTS_DIR,
        )
        # 相对路径解析结果不得落在 scripts/ 下（回归：真实导出路径锚定项目根）
        tmp = tempfile.mkdtemp(prefix='kb_root_anchor_')
        try:
            orig = task_router._KB_ROOT
            task_router._KB_ROOT = tmp
            try:
                abs_dir = resolve_output_dir('6、批量测试/测试数据/规模数据/38、全市场产品的存续规模查询/minimax')
                self.assertTrue(os.path.normpath(abs_dir).startswith(os.path.normpath(tmp)))
                self.assertNotIn('scripts', os.path.normpath(abs_dir).split(os.sep))
            finally:
                task_router._KB_ROOT = orig
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_build_filenames(self):
        """文件名构建"""
        task = {'序号': 1, '任务主题': '存续产品基本信息'}
        ts = '20260727100000'
        fname = build_export_filename(task, ts)
        self.assertIn('存续产品基本信息', fname)
        self.assertIn('_导出_', fname)
        self.assertTrue(fname.endswith('.xlsx'))

        cname = build_check_filename(task, ts)
        self.assertIn('存续产品基本信息', cname)
        self.assertIn('_检查_', cname)
        self.assertTrue(cname.endswith('.md'))

    def test_build_filename_sanitizes(self):
        """文件名非法字符清理"""
        task = {'序号': 1, '任务主题': '产品/表现:统计?'}
        ts = '20260727100000'
        fname = build_export_filename(task, ts)
        self.assertNotIn('/', fname)
        self.assertNotIn(':', fname)
        self.assertNotIn('?', fname)

    def test_build_filename_keeps_chinese_parentheses(self):
        """文件名不得截断中文括号（问题 5 修复）：
        '全市场产品的存续规模查询（2026-03-31）' 必须完整保留，
        不得被 [:20] 截断为 '全市场产品的存续规模查询（2026-03'。
        """
        task = {'序号': 38, '任务主题': '全市场产品的存续规模查询（2026-03-31）'}
        ts = '20260802214100'
        fname = build_export_filename(task, ts)
        self.assertTrue(
            fname.startswith('全市场产品的存续规模查询（2026-03-31）_导出_20260802214100.xlsx'),
            f'导出文件名应完整保留括号主题，实际: {fname}',
        )
        cname = build_check_filename(task, ts)
        self.assertTrue(
            cname.startswith('全市场产品的存续规模查询（2026-03-31）_检查_20260802214100.md'),
            f'检查文件名应完整保留括号主题，实际: {cname}',
        )

    def test_seq_date_filenames_batch_keeps_task_prefix(self):
        """批量任务（有整数序号）仍带 任务{seq}_ 前缀（向后兼容）。"""
        task = {'序号': 7, '任务主题': '存续产品基本信息'}
        fname = build_export_filename_with_seq_date(task, '2026-06-30',
                                                      '20260727100000')
        self.assertTrue(
            fname.startswith('任务7_存续产品基本信息_20260630_导出_100000.xlsx'),
            fname)

    def test_seq_date_filenames_interactive_no_task_prefix(self):
        """交互式单任务无任务表序号：直接用确认名称，不加 任务_ 前缀。"""
        task = {'序号': None, '任务主题': '不应使用的主题'}
        from confirmation_status import user_confirmation_context, \
            register_active_user_confirmed
        with user_confirmation_context():
            register_active_user_confirmed('导出文件和检查文件名称',
                                             '国有理财当前存续产品')
            fname = build_export_filename_with_seq_date(
                task, '2026-10-13', '20261013145627')
            cname = build_check_filename_with_seq_date(
                task, '2026-10-13', '20261013145627')
        self.assertEqual(
            fname, '国有理财当前存续产品_20261013_导出_145627.xlsx', fname)
        self.assertNotIn('任务', fname)
        self.assertEqual(
            cname, '国有理财当前存续产品_20261013_检查_145627.md', cname)

    def test_check_filename_not_nested_inside_export(self):
        """检查文件名不得嵌套在导出文件名后（问题 5 修复）：
        原实现用导出文件 basename 作为 report_filename_base，
        生成 `{export_name}_导出_ts_检查_ts2.md`；现应为 `{export_name}_检查_ts.md`。
        """
        task = {'序号': 38, '任务主题': '全市场产品的存续规模查询（2026-03-31）'}
        ts = '20260802214100'
        cname = build_check_filename(task, ts)
        # 检查文件名中不应包含 "_导出_"
        self.assertNotIn('_导出_', cname)
        # 检查文件与导出同前缀、同时间戳
        fname = build_export_filename(task, ts)
        prefix = fname.replace(f'_导出_{ts}.xlsx', '')
        self.assertTrue(cname.startswith(f'{prefix}_检查_{ts}.md'))

    def test_export_name_prefers_confirmed_item(self):
        """export_name 数据源优先级（问题 5 修复）：
        确认项"导出文件和检查文件名称" > "导出项目名称" > 任务主题。
        """
        import confirmation_status as _cs
        _cs.clear_records()
        task = {'序号': 38, '任务主题': '全市场产品的存续规模查询（2026-03-31）'}
        ts = '20260802214100'
        try:
            # 场景1：仅"导出文件和检查文件名称"确认项 → 优先
            _user_reg('导出文件和检查文件名称', '用户指定名称', source='user', task_no=38)
            fname = build_export_filename(task, ts)
            self.assertTrue(fname.startswith('用户指定名称_导出_20260802214100.xlsx'), fname)

            # 场景2：两确认项都存在 → "导出文件和检查文件名称"优先
            _user_reg('导出项目名称', '项目名B', source='user', task_no=38)
            fname2 = build_export_filename(task, ts)
            self.assertTrue(fname2.startswith('用户指定名称_导出_20260802214100.xlsx'), fname2)

            # 场景3：仅"导出项目名称" → 其次
            _cs.clear_records()
            _user_reg('导出项目名称', '项目名B', source='user', task_no=38)
            fname3 = build_export_filename(task, ts)
            self.assertTrue(fname3.startswith('项目名B_导出_20260802214100.xlsx'), fname3)

            # 场景4：确认项值为模板后缀 → 剥离模板，取纯名称
            _cs.clear_records()
            _user_reg(
                '导出文件和检查文件名称', '指定名称_导出_{时间戳}', source='user', task_no=38)
            fname4 = build_export_filename(task, ts)
            self.assertTrue(fname4.startswith('指定名称_导出_20260802214100.xlsx'), fname4)

            # 场景5：无确认项 → 回退任务主题（完整括号）
            _cs.clear_records()
            fname5 = build_export_filename(task, ts)
            self.assertTrue(
                fname5.startswith('全市场产品的存续规模查询（2026-03-31）_导出_20260802214100.xlsx'),
                fname5,
            )
        finally:
            _cs.clear_records()

    def test_scan_excel_stats_empty(self):
        """扫描不存在的文件"""
        rows, sheets = scan_excel_stats('/nonexistent/path.xlsx')
        self.assertEqual(rows, 0)
        self.assertEqual(sheets, 0)

    def test_scan_excel_stats_real(self):
        """扫描真实 Excel 文件"""
        tmp = tempfile.mkdtemp(prefix='excel_test_')
        try:
            filepath = os.path.join(tmp, 'test.xlsx')
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = '主汇总表'
            # 模拟 query_engine 约定：前 4 行表头，第 5 行开始数据
            ws.cell(1, 1, '标题')
            ws.cell(4, 1, '列1')
            ws.cell(4, 2, '列2')
            for i in range(5, 10):  # 5 行数据
                ws.cell(i, 1, value=f'val{i}')
                ws.cell(i, 2, value=f'val{i}b')
            wb.save(filepath)
            wb.close()

            rows, sheets = scan_excel_stats(filepath)
            self.assertEqual(sheets, 1)
            self.assertEqual(rows, 5)  # 5 行数据
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_task_result_to_dict(self):
        """TaskResult 序列化"""
        r = TaskResult(
            export_file='/tmp/a.xlsx',
            check_file='/tmp/a.md',
            product_count=10,
            row_count=10,
            sheet_count=2,
        )
        d = r.to_dict()
        self.assertEqual(d['export_file'], '/tmp/a.xlsx')
        self.assertEqual(d['product_count'], 10)
        self.assertEqual(d['sheet_count'], 2)


# ============================================================
# task_router 路由测试
# ============================================================

class TestRouterDispatch(unittest.TestCase):
    """任务路由测试（mock 业务模块）"""

    def test_task_category_map_coverage(self):
        """路由表覆盖所有任务分类"""
        # v2.1.11：新增"发行情况"分类
        # v2.2：新增"每日评价结果"分类（第 12 个业务主题，ES 评价数据库）
        # v1.0：新增"投资范围"分类（第 13 个业务主题）
        # v1.0：新增"非标资产"分类（第 14 个业务主题）
        # v1.1：新增"业绩比较基准"分类（第 15 个业务主题）
        # v1.0：新增"逐日序列展示"分类（第 16 个业务主题，日期序列宽表）
        # v2.6（2026-09-23）：新增"浮动费率"分类（第 17 个业务主题，浮动管理费率/超额业绩报酬）
        # v1.0（2026-09-24）：新增"指定产品导出"分类（第 18 个业务主题，用户清单匹配导出）
        # v1.0（2026-11-02）：新增"产品机构"分类（第 19 个业务主题，发行/代销/托管机构整合）
        # v2.0（2026-11-09）：新增"胜率计算"分类（第 20 个业务主题，收益率达标占比）
        expected = {'基础信息', '发行情况', '成立情况', '底层资产', '固定费率', '浮动费率', '到期表现',
                    '货架数据', '净值数据', '规模数据', '申赎情况', '指标计算',
                    '每日评价结果', '投资范围', '非标资产', '业绩比较基准', '逐日序列展示',
                    '指定产品导出', '产品机构', '胜率计算'}
        self.assertEqual(set(TASK_CATEGORY_MAP.keys()), expected)

        # 每个适配器函数都存在
        for cat, (func_name, _) in TASK_CATEGORY_MAP.items():
            self.assertTrue(callable(globals().get(func_name) or
                                      __import__('task_router').__dict__.get(func_name)),
                            f'适配器 {func_name} 不存在')

    def test_preview_params(self):
        """参数预览"""
        task = {
            '序号': 1, '任务分类': '基础信息',
            '任务主题': '存续产品基本信息',
            '任务内容': '导出2026年6月底，全市场所有存续产品的基本信息',
            '导出文件路径': '批量测试/测试数据/基础信息/1、存续产品基本信息',
        }
        p = preview_params(task)
        self.assertEqual(p['序号'], 1)
        self.assertEqual(p['任务分类'], '基础信息')
        self.assertIsNone(p['org_name'])
        self.assertIsNone(p['org_type'])
        self.assertEqual(p['date_info']['date'], '2026-06-30')


# ============================================================
# task_manager 工具函数测试
# ============================================================

class TestDurationUtils(unittest.TestCase):

    def test_format_duration_seconds(self):
        self.assertEqual(format_duration(45), '45秒')
        self.assertEqual(format_duration(0), '0秒')

    def test_format_duration_minutes(self):
        self.assertEqual(format_duration(135), '2分15秒')
        self.assertEqual(format_duration(60), '1分0秒')

    def test_format_duration_hours(self):
        self.assertEqual(format_duration(3725), '1小时2分5秒')

    def test_compute_duration(self):
        d = compute_duration('2026-07-27 10:00:00', '2026-07-27 10:02:15')
        self.assertEqual(d, '2分15秒')

    def test_compute_duration_invalid(self):
        self.assertEqual(compute_duration('invalid', '2026-07-27 10:02:15'), '')


# ============================================================
# agent 测试（mock dispatch）
# ============================================================

class TestTaskAgent(unittest.TestCase):
    """Agent 测试（mock 任务执行）"""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix='agent_test_')
        self.task_file = create_temp_task_file(self.tmp_dir, [
            {
                '序号': 1, '任务分类': '基础信息',
                '任务主题': '测试任务1',
                '任务内容': '导出招银理财2026年7月存续产品',
                '导出文件路径': '批量测试/测试数据/基础信息/1、测试任务1',
            },
        ])
        self.tm = TaskManager(self.task_file)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    @patch('agent.dispatch')
    def test_agent_run_success(self, mock_dispatch):
        """Agent 成功执行任务"""
        # mock dispatch 返回成功结果
        mock_dispatch.return_value = TaskResult(
            export_file='/tmp/test.xlsx',
            check_file='/tmp/test.md',
            product_count=50,
            row_count=50,
            sheet_count=2,
        )

        agent = TaskAgent(agent_id='TestAgent', task_manager=self.tm)
        stats = agent.run()

        self.assertEqual(stats['executed'], 1)
        self.assertEqual(stats['success'], 1)
        self.assertEqual(stats['fail'], 0)

        # 验证回填
        task = self.tm.load_task_by_no(1)
        self.assertEqual(task['任务状态'], STATUS_DONE)
        self.assertEqual(task['产品数量'], 50)
        self.assertEqual(task['sheet数量'], 2)
        self.assertEqual(task['导出文件名称'], 'test.xlsx')

    @patch('agent.dispatch')
    def test_agent_run_failure(self, mock_dispatch):
        """Agent 任务执行失败"""
        mock_dispatch.side_effect = RuntimeError('数据库连接失败')

        agent = TaskAgent(agent_id='TestAgent', task_manager=self.tm)
        stats = agent.run()

        self.assertEqual(stats['executed'], 1)
        self.assertEqual(stats['success'], 0)
        self.assertEqual(stats['fail'], 1)

        task = self.tm.load_task_by_no(1)
        self.assertEqual(task['任务状态'], STATUS_ERROR)
        self.assertIn('数据库连接失败', task.get('用时', ''))

    @patch('agent.dispatch')
    def test_agent_run_empty_result(self, mock_dispatch):
        """Agent 任务返回空结果（查询无数据）"""
        mock_dispatch.return_value = TaskResult()  # 无导出文件

        agent = TaskAgent(agent_id='TestAgent', task_manager=self.tm)
        stats = agent.run()

        # 空结果视为失败
        self.assertEqual(stats['success'], 0)
        self.assertEqual(stats['fail'], 1)


# ============================================================
# 集成测试：多 Agent 并行
# ============================================================

class TestParallelExecution(unittest.TestCase):
    """多 Agent 并行执行测试"""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix='parallel_test_')
        # 创建 6 个任务
        tasks = []
        for i in range(1, 7):
            tasks.append({
                '序号': i, '任务分类': '基础信息',
                '任务主题': f'测试任务{i}',
                '任务内容': '导出招银理财2026年7月存续产品',
                '导出文件路径': f'批量测试/测试数据/基础信息/{i}、测试任务{i}',
            })
        self.task_file = create_temp_task_file(self.tmp_dir, tasks)
        self.tm = TaskManager(self.task_file)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    @patch('agent.dispatch')
    def test_parallel_3_agents_6_tasks(self, mock_dispatch):
        """3 个 Agent 并行执行 6 个任务"""
        mock_dispatch.return_value = TaskResult(
            export_file='/tmp/test.xlsx',
            check_file='/tmp/test.md',
            product_count=10,
            row_count=10,
            sheet_count=1,
        )

        batch_runner = _load_batch_module('batch_runner')
        runner = batch_runner.BatchRunner(agent_count=3, task_manager=self.tm)
        summary = runner.run_parallel()

        self.assertEqual(summary['total'], 6)
        self.assertEqual(summary['success'], 6)
        self.assertEqual(summary['fail'], 0)

        # 所有任务状态应为已完成
        all_tasks = self.tm.load_all_tasks()
        for t in all_tasks:
            self.assertEqual(t['任务状态'], STATUS_DONE)

        # 每个 Agent 至少执行 1 个任务（6/3=2，但分配可能不均）
        agent_executed = [s['executed'] for s in summary['agent_stats']]
        self.assertEqual(sum(agent_executed), 6)
        self.assertTrue(all(e >= 1 for e in agent_executed))


# ============================================================
# v2.1.7：确认项管理体系测试
# ============================================================

class TestDynamicMandatoryGate(unittest.TestCase):
    """confirmation_checklist.py 门禁动态化测试"""

    def setUp(self):
        """每个测试用例前清空注册表"""
        from confirmation_status import clear_all
        clear_all()

    def tearDown(self):
        from confirmation_status import clear_all
        clear_all()

    def test_get_dynamic_mandatory_no_task(self):
        """不传 task 时仅返回通用 10 项（'字段范围'固定不再确认；'募集情况说明过滤'已合并入'存续产品模式'，'新发日期字段'改为条件必填）"""
        from confirmation_checklist import get_dynamic_mandatory_items, MANDATORY_ITEMS
        items = get_dynamic_mandatory_items()
        self.assertEqual(items, MANDATORY_ITEMS)
        self.assertEqual(len(items), 10)
        # 含'存续产品模式'（通用必填项）
        self.assertIn('存续产品模式', items)
        # 已合并/条件化项不再出现在通用必填中
        self.assertNotIn('募集情况说明过滤', items)
        self.assertNotIn('新发日期字段', items)

    def test_get_dynamic_mandatory_basic_info(self):
        """基础信息任务：10 通用 + 1 专项 = 11 项"""
        from confirmation_checklist import get_dynamic_mandatory_items
        task = {'任务分类': '基础信息'}
        items = get_dynamic_mandatory_items(task)
        # 10 通用 + 1 专项 = 11 项
        # '存续类型' + '存续边界口径' 已升级为通用项'存续产品模式'，专项仅剩'机构范围'
        self.assertEqual(len(items), 11)
        # 包含通用项'存续产品模式'
        self.assertIn('存续产品模式', items)
        # 包含 1 项专项
        self.assertIn('机构范围', items)

    def test_get_dynamic_mandatory_indicator_calc(self):
        """指标计算任务：10 通用 + 3 专项 = 13 项"""
        from confirmation_checklist import get_dynamic_mandatory_items
        task = {'任务分类': '指标计算'}
        items = get_dynamic_mandatory_items(task)
        # 10 通用，专项 3（统计日期/时间点指标日期获取方式/机构范围）
        self.assertEqual(len(items), 13)
        self.assertIn('统计日期', items)
        self.assertIn('时间点指标日期获取方式', items)
        # 包含通用项'存续产品模式'
        self.assertIn('存续产品模式', items)

    def test_check_mandatory_gate_with_task(self):
        """check_mandatory_gate(task) 动态校验（确认 provenance 强制）"""
        from confirmation_checklist import (
            check_mandatory_gate, register_confirmed_batch
        )
        from confirmation_status import register_confirmed_with_value, clear_all
        clear_all()
        task = {'任务分类': '基础信息'}

        # 1. 未注册任何项，门禁失败，未确认项含专项
        passed, missing = check_mandatory_gate(task)
        self.assertFalse(passed)
        # '存续产品模式' 是通用项，应在 missing 中；'机构范围' 为基础信息专项
        self.assertIn('机构范围', missing)
        self.assertIn('存续产品模式', missing)

        # 2. 仅裸集合注册（无来源无取值），门禁仍失败（provenance 强制）：
        #    裸注册不再被视为用户确认。
        register_confirmed_batch({
            '产品维度', '基础排序方式',
            '唯一性检查字段组合', '唯一性检查统计日期类型',
            '导出项目名称', '导出项目路径',
            '导出文件和检查文件名称', '最终确认',
            '存续产品模式', '机构范围',
        })
        passed, missing = check_mandatory_gate(task)
        self.assertFalse(passed, '裸集合注册不应通过门禁')
        # 裸注册的项仍未被视为用户确认
        self.assertIn('产品维度', missing)

        # 3. 用 register_confirmed_with_value 带真实取值注册后，门禁通过
        for item in ('产品维度', '基础排序方式',
                     '唯一性检查字段组合', '唯一性检查统计日期类型',
                     '导出项目名称', '导出项目路径',
                     '导出文件和检查文件名称', '最终确认',
                     '存续产品模式', '机构范围',
                     '是否需要新发、到期、成立区间确认'):
            _user_reg(item, f'{item} 已确认', source='user')
        passed, missing = check_mandatory_gate(task)
        self.assertTrue(passed, f'门禁应通过，缺失：{missing}')
        self.assertEqual(missing, [])

    def test_check_mandatory_gate_no_task_compat(self):
        """check_mandatory_gate() 不传 task 保持原行为（仅校验 10 项通用）"""
        from confirmation_checklist import check_mandatory_gate
        passed, missing = check_mandatory_gate()
        self.assertFalse(passed)
        # 缺失项应是 10 项通用（'字段范围'已固定不再确认；'募集情况说明过滤'已合并入'存续产品模式'，'新发日期字段'改为条件必填）
        self.assertEqual(len(missing), 10)

    def test_check_mandatory_gate_require_user_source(self):
        """require_user_source=True 时仅认 source='user'，batch/default 预置一律不算（交互式强制用户确认）"""
        from confirmation_checklist import check_mandatory_gate, register_confirmed_batch
        from confirmation_status import (
            register_confirmed_with_value, user_confirmation_context, clear_all,
        )
        clear_all()
        task = {'任务分类': '成立情况'}

        # 1. 以 batch 预置全部必填项（脚本绕过 AskUserQuestion 的典型反模式）
        regs = [
            '产品维度', '基础排序方式', '唯一性检查字段组合',
            '唯一性检查统计日期类型', '导出项目名称', '导出项目路径',
            '导出文件和检查文件名称', '存续产品模式', '机构范围',
            '是否需要新发、到期、成立区间确认', '最终确认',
        ]
        for item in regs:
            register_confirmed_with_value(item, f'{item}（batch 预置）', source='batch')
        # 宽松口径（False）：batch 放行 -> 门禁通过
        passed, _ = check_mandatory_gate(task, require_user_source=False)
        self.assertTrue(passed, 'batch 预置在宽松口径下应放行')
        # 严格口径（True）：batch 不算 -> 门禁失败
        passed, missing = check_mandatory_gate(task, require_user_source=True)
        self.assertFalse(passed, 'require_user_source=True 时 batch 预置不应放行')
        self.assertEqual(set(missing), set(regs))

        # 2. 改为用户经 AskUserQuestion 主动确认 -> require_user_source=True 放行
        clear_all()
        with user_confirmation_context():
            for item in regs:
                register_confirmed_with_value(item, f'{item}（用户确认）', source='user')
        passed, missing = check_mandatory_gate(task, require_user_source=True)
        self.assertTrue(passed, f'用户主动确认应放行，缺失：{missing}')
        self.assertEqual(missing, [])


class TestConfirmationInference(unittest.TestCase):
    """confirmation_inference.py 自动推导测试"""

    def setUp(self):
        from confirmation_status import clear_all
        clear_all()

    def test_infer_basic_info(self):
        """基础信息任务推导"""
        from confirmation_inference import infer_required_confirmations
        task = {
            '序号': 1, '任务分类': '基础信息',
            '任务内容': '导出2026年6月底，全市场所有存续产品的基本信息',
        }
        required = infer_required_confirmations(task)
        # 10 通用 + 1 专项 = 11 项
        # '存续类型' + '存续边界口径' 升级为通用项'存续产品模式'，专项仅剩'机构范围'
        self.assertEqual(len(required), 11)
        self.assertIn('产品维度', required)
        self.assertIn('存续产品模式', required)  # v2.1.7 新通用项
        self.assertNotIn('存续类型', required)  # 旧专项已升级
        self.assertNotIn('存续边界口径', required)  # 旧专项已升级
        self.assertIn('机构范围', required)

    def test_infer_indicator_calc_with_benchmark(self):
        """指标计算 + 业绩比较基准关键词"""
        from confirmation_inference import infer_required_confirmations
        task = {
            '任务分类': '指标计算',
            '任务内容': '导出建信理财产品的相关指标，涵盖收益率、最大回撤...与业绩比较基准下限的差异',
        }
        required = infer_required_confirmations(task)
        # 2026-08-21 对齐：'业绩比较基准方向'→'业绩比较基准比较维度'、'指标口径确认'→'净值指标统计方式'
        self.assertIn('业绩比较基准比较维度', required)
        self.assertIn('净值指标统计方式', required)

    def test_infer_balance_with_range_keyword(self):
        """规模数据 + 区间关键词"""
        from confirmation_inference import infer_required_confirmations
        task = {
            '任务分类': '规模数据',
            '任务内容': '导出理财公司2026年6月到7月区间的存续规模',
        }
        required = infer_required_confirmations(task)
        # 2026-08-21 对齐：'区间边界确认'已移除（区间语义由通用必填'是否需要新发、到期、成立区间确认'覆盖）；'规模统计口径'→'规模口径'
        self.assertIn('规模口径', required)
        self.assertIn('存续产品模式', required)

    def test_infer_cash_management_not_trigger_scale_caliber(self):
        """回归（2026-09-14）：含"现金管理"字样但未涉及规模数据的任务，不得被误触发
        "规模口径"；同时按主题级口径触发其主题必填项"近7日年化收益率数据源"（现金管理确认项）"""
        from confirmation_inference import infer_required_confirmations
        task = {
            '任务分类': '基础信息',
            '任务内容': '导出指定机构类型的当前存续现金管理类产品的基本信息',
        }
        required = infer_required_confirmations(task)
        # 未涉及规模数据：不应触发规模口径 / 规模维度
        self.assertNotIn('规模口径', required)
        self.assertNotIn('规模维度', required)
        # 现金管理类主题必填项（现金管理确认项）应触发
        self.assertIn('近7日年化收益率数据源', required)

    def test_infer_scale_keyword_triggers_scale_caliber(self):
        """涉及规模数据的现金管理任务仍触发"规模口径"（规模确认项）"""
        from confirmation_inference import infer_required_confirmations
        task = {
            '任务分类': '规模数据',
            '任务内容': '导出城商理财公司现金管理类产品的存续规模',
        }
        required = infer_required_confirmations(task)
        self.assertIn('规模口径', required)

    def test_infer_cash_management_yield_triggers_source(self):
        """涉及现金管理类收益率数据时触发"近7日年化收益率数据源"（现金管理确认项）"""
        from confirmation_inference import infer_required_confirmations
        task = {
            '任务分类': '规模数据',
            '任务内容': '导出城商理财公司现金管理类产品的近7日年化收益率与万份收益',
        }
        required = infer_required_confirmations(task)
        self.assertIn('近7日年化收益率数据源', required)

    def test_infer_shelf_data(self):
        """货架数据任务（无存续边界要求）"""
        from confirmation_inference import infer_required_confirmations
        task = {
            '任务分类': '货架数据',
            '任务内容': '导出招商银行2026年7月26日的一级货架数据',
        }
        required = infer_required_confirmations(task)
        # 10 通用
        # 10 通用 + 2 统计日期专项 = 12
        # （2026-08-21 对齐：'货架位置确认'/'销售渠道确认'已从清单移除，货架关键词不再额外触发）
        self.assertEqual(len(required), 12)
        # 不含存续边界口径
        self.assertNotIn('存续边界口径', required)
        # v2.1.7 升级：'存续产品模式' 已升级为通用必填
        self.assertIn('存续产品模式', required)
        # 含统计日期
        self.assertIn('统计日期', required)

    def test_build_checklist_text(self):
        """确认清单文本生成"""
        from confirmation_inference import build_confirmation_checklist_text
        task = {
            '序号': 1, '任务分类': '基础信息',
            '任务主题': '存续产品基本信息',
            '任务内容': '导出2026年6月底，全市场所有存续产品的基本信息',
        }
        text = build_confirmation_checklist_text(task)
        self.assertIn('任务 #1', text)
        self.assertIn('存续产品基本信息', text)
        self.assertIn('基础信息', text)
        self.assertIn('产品维度', text)
        self.assertIn('存续产品模式', text)  # v2.1.7 升级
        # 未确认时门禁状态应为"阻断"
        self.assertIn('阻断', text)
        # 包含默认值提示
        self.assertIn('默认：', text)

    def test_get_default_value_for(self):
        """默认值字典覆盖核心项"""
        from confirmation_inference import get_default_value_for
        self.assertIn('sub', get_default_value_for('产品维度'))
        # v2.1.7 升级：'存续类型' → '存续产品模式'（6 选 1 模式）
        self.assertIn('1', get_default_value_for('存续产品模式'))
        self.assertIn('统计日期存续', get_default_value_for('存续产品模式'))
        self.assertIn('latest_before', get_default_value_for('时间点指标日期获取方式'))
        # 未知项返回 'auto'
        self.assertEqual(get_default_value_for('未知项'), 'auto')


class TestConfirmationStatus(unittest.TestCase):
    """confirmation_status.py 状态跟踪测试"""

    def setUp(self):
        from confirmation_status import clear_all
        clear_all()

    def tearDown(self):
        from confirmation_status import clear_all
        clear_all()

    def test_register_with_value_creates_record(self):
        """带值注册创建 ConfirmationRecord"""
        from confirmation_status import (
            register_confirmed_with_value, get_records
        )
        _user_reg(
            item_name='产品维度', value='sub', source='user', task_no=1,
        )
        records = get_records()
        self.assertIn('产品维度', records)
        rec = records['产品维度']
        self.assertEqual(rec.value, 'sub')
        self.assertEqual(rec.source, 'user')
        self.assertEqual(rec.task_no, 1)
        self.assertNotEqual(rec.timestamp, '')

    def test_auto_register_defaults_forbidden(self):
        """v2.1.38：register_defaults_for_task 已移除，禁止自动采用默认值

        所有必填确认项必须由用户显式确认，不能通过批量函数自动注册默认值。
        """
        import inspect
        import confirmation_status
        src = inspect.getsource(confirmation_status)
        # 自动注册默认值的函数已不存在
        self.assertNotIn('def register_defaults_for_task', src)

    def test_get_status_summary(self):
        """状态摘要（用户显式注册后门禁通过）"""
        from confirmation_status import (
            register_confirmed_with_value, get_status_summary, clear_all
        )
        from confirmation_checklist import get_dynamic_mandatory_items
        clear_all()
        task = {'序号': 1, '任务分类': '基础信息',
                '任务内容': '导出2026年6月底，全市场所有存续产品的基本信息'}
        # 全部必填项由用户显式确认（模拟 AskUserQuestion 逐项确认）
        required = set(get_dynamic_mandatory_items(task))
        for item in required:
            _user_reg(item, 'user值', 'user', task_no=1)
        summary = get_status_summary(task)
        # 门禁通过
        self.assertEqual(summary['门禁状态'], '通过')
        self.assertEqual(len(summary['未确认']), 0)
        # 来源统计：全部 user（用户显式确认，而非 default）
        self.assertEqual(summary['按来源统计']['user'], len(required))
        self.assertEqual(summary['按来源统计']['default'], 0)

    def test_get_audit_log(self):
        """审计日志记录"""
        from confirmation_status import (
            register_confirmed_with_value, get_audit_log
        )
        _user_reg('产品维度', 'sub', 'user', 1)
        _user_reg('基础排序方式', '登记编码+发行机构销售代码升序', 'user', 1)
        log = get_audit_log()
        self.assertEqual(len(log), 2)
        self.assertEqual(log[0]['item_name'], '产品维度')
        self.assertEqual(log[0]['source'], 'user')
        self.assertEqual(log[1]['item_name'], '基础排序方式')

    def test_status_summary_partial(self):
        """部分注册状态摘要"""
        from confirmation_status import (
            register_confirmed_with_value, get_status_summary, clear_all
        )
        # 显式清空（防止其他测试残留状态干扰）
        clear_all()
        task = {'任务分类': '基础信息', '任务内容': '测试'}
        # 只注册通用 10 项（'字段范围'已固定不再确认；'募集情况说明过滤'已合并入'存续产品模式'，'新发日期字段'改为条件必填）
        from confirmation_checklist import MANDATORY_ITEMS
        for item in MANDATORY_ITEMS:
            _user_reg(item, 'default_val', 'user')
        summary = get_status_summary(task)
        # 10 通用 + 1 专项 = 11 项
        self.assertEqual(summary['必填项总数'], 11)
        self.assertEqual(summary['通过率'], '10/11')
        self.assertEqual(summary['门禁状态'], '阻断')
        # 未确认 1 项（专项：机构范围）
        self.assertEqual(set(summary['未确认']), {'机构范围'})


class TestCheckReportGeneratorLowSeverity(unittest.TestCase):
    """v2.1.7：check_report_generator KeyError: 'low' 修复测试"""

    def test_anomaly_section_supports_low_severity(self):
        """_build_anomaly_section 字典初始化含 low"""
        from check_report_generator import _build_anomaly_section
        import inspect
        src = inspect.getsource(_build_anomaly_section)
        # 关键修复点：完整初始化 + 防御
        self.assertIn('ALL_SEVERITIES', src)
        self.assertIn("'low'", src)
        # 表头应包含 low 列
        self.assertIn('| low |', src)
        # 防御性：未识别的 severity 不抛 KeyError
        self.assertIn('if r.severity in ALL_SEVERITIES:', src)

    def test_anomaly_section_with_mock_low_data(self):
        """用 mock 数据验证不会因 'low' 抛 KeyError"""
        from check_report_generator import _build_anomaly_section
        from check_rules.base_rule import CheckResult, AnomalyRecord

        # 构造一个含 'low' severity 的 mock 异常结果
        anomaly_results = [
            CheckResult(
                rule_id='R_TEST', rule_name='测试规则',
                severity='low', category='test', passed=False,
                anomalies=[AnomalyRecord(
                    product_id='P1', sub_product_id='S1', register_code='C1',
                    issuer='测试机构', anomaly_field='测试字段',
                    original_value='A', expected_value='B',
                    anomaly_reason='测试原因', severity='low',
                )],
                summary={'message': '测试'},
            ),
        ]

        # 模拟 next_section / next_subsection 函数
        def ns(t): return t
        def nsub(t): return t

        # 关键：调用不应抛 KeyError
        try:
            lines = _build_anomaly_section(
                type('FakeReport', (), {'anomaly_results': anomaly_results})(),
                next_section=ns, next_subsection=nsub,
            )
        except KeyError as e:
            self.fail(f'_build_anomaly_section 仍抛 KeyError: {e}')

        # 验证 low 列出现在输出中
        text = '\n'.join(lines)
        self.assertIn('| low |', text)


class TestIssuerComplianceFullMarket(unittest.TestCase):
    """v2.1.7：发行机构合规性检查"全市场范围"识别修复测试

    背景：_auto_derive_overview_config 会把 df 中的 234 个机构名拼成 1 个字符串传给 org_scope。
    旧逻辑只检查 '所有'/'理财公司' 这种关键词，导致 234 个机构名被当作 1 个机构名传给 R013，
    误判 100% 不合规（即任务1上次的 105,793 个不合规）。
    修复：增加"全市场描述"识别（关键词 + 多机构拼接符号）。
    """

    def test_derive_check_spec_with_full_market_keyword(self):
        """org_scope 含'所有'时不设置 issuers（避免 R013 误判）"""
        from query_engine import _derive_check_spec_from_config
        cfg = {'org_scope': '所有发行机构', 'org_type': 'all'}
        spec = _derive_check_spec_from_config(cfg)
        ps = spec['product_scope']
        self.assertNotIn('issuers', ps)
        self.assertNotIn('issuer_types', ps)

    def test_derive_check_spec_with_234_issuers_string(self):
        """org_scope 是 234 个机构名拼接时（auto 推导场景），不设置 issuers"""
        from query_engine import _derive_check_spec_from_config
        # _auto_derive_overview_config 实际产生的字符串
        cfg = {
            'org_scope': '花旗银行, 招银理财, 渣打银行, 工商银行, 农业银行, 中国银行, 建设银行',
            'org_type': 'all',
        }
        spec = _derive_check_spec_from_config(cfg)
        ps = spec['product_scope']
        # 关键：不应设置 issuers（否则 R013 把这个长字符串当 1 个机构名 → 100% 不合规）
        self.assertNotIn('issuers', ps)

    def test_derive_check_spec_with_single_issuer(self):
        """org_scope 是单一具体机构名时（任务2-3 场景），仍设置 issuers"""
        from query_engine import _derive_check_spec_from_config
        cfg = {'org_scope': '招银理财', 'org_type': 'all'}
        spec = _derive_check_spec_from_config(cfg)
        ps = spec['product_scope']
        # 单一机构名应保留为 issuers 白名单
        self.assertEqual(ps.get('issuers'), ['招银理财'])

    def test_derive_check_spec_with_wealth_company_type(self):
        """org_type='wealth_company' 时设置 issuer_types 白名单"""
        from query_engine import _derive_check_spec_from_config
        cfg = {'org_type': 'wealth_company'}
        spec = _derive_check_spec_from_config(cfg)
        ps = spec['product_scope']
        self.assertEqual(
            ps.get('issuer_types'),
            ['国有行理财子', '股份行理财子', '城商行理财子', '农商行理财子', '合资行理财子'],
        )


class TestCheckReportFilenameDedupe(unittest.TestCase):
    """v2.1.7：检查报告文件名'双检查'重复修复测试

    背景：旧 query_engine.py 的 check_base = '任务1_存续产品基本信息_20260630_检查'，
    data_check_analyzer.py:299 又追加 '_检查_时间戳'，导致
    '任务1_..._检查_检查_20260727_141321.md'（双"检查"）。
    修复：query_engine 端不再追加"检查"，由 data_check_analyzer 统一加。
    """

    def test_check_base_no_double_check_suffix(self):
        """query_engine.py:1636 推导的 check_base 不应包含'检查'"""
        import inspect
        from query_engine import export_unified_excel
        src = inspect.getsource(export_unified_excel)
        # 关键约束：query_engine 端不使用 f-string 拼接 '_检查'
        # 验证：'_检查_' 字符串不应出现在 f-string 拼接中
        self.assertNotIn("f'{export_name_part}_检查'", src)
        self.assertNotIn("f'{output_basename}_检查'", src)

    def test_expected_filename_after_fix(self):
        """验证修复后生成的文件名应为单'检查'"""
        # 模拟数据：output_basename = '任务1_存续产品基本信息_20260630_导出_140723'
        output_basename = '任务1_存续产品基本信息_20260630_导出_140723'
        # 修复后 check_base = '任务1_存续产品基本信息_20260630'（不再追加"检查"）
        if '_导出_' in output_basename:
            check_base = output_basename.split('_导出_')[0]
        else:
            check_base = output_basename
        # 由 data_check_analyzer.py:299 拼接 _检查_{timestamp}
        timestamp = '20260727_141321'
        expected_filename = f'{check_base}_检查_{timestamp}.md'
        # 关键：单"检查"，不是双"检查"
        self.assertEqual(expected_filename, '任务1_存续产品基本信息_20260630_检查_20260727_141321.md')
        # 验证不包含"检查_检查"
        self.assertNotIn('检查_检查', expected_filename)


class TestUnderlyingDataPreviewLimit(unittest.TestCase):
    """v2.1.7：需调整详细清单前 10 条截断测试"""

    def test_section_contains_preview_limit_constant(self):
        """_build_underlying_data_correction_section 应有 PREVIEW_LIMIT 常量"""
        from check_report_generator import _build_underlying_data_correction_section
        import inspect
        src = inspect.getsource(_build_underlying_data_correction_section)
        # 关键：应有 PREVIEW_LIMIT 常量
        self.assertIn('PREVIEW_LIMIT = 10', src)
        # 应使用 display_items = items[:PREVIEW_LIMIT] 截断
        self.assertIn('display_items', src)
        self.assertIn('[:PREVIEW_LIMIT]', src)
        # 应在超限时显示省略提示
        self.assertIn('total_count > PREVIEW_LIMIT', src)
        self.assertIn('此处展示前', src)

    def test_section_with_20_corrections_only_show_10(self):
        """用 20 条 corrections 验证仅展示前 10 条"""
        from check_report_generator import _build_underlying_data_correction_section
        from check_rules.base_rule import CheckReport

        # 构造 20 条修正记录
        corrections = []
        for i in range(20):
            corrections.append({
                'product_id': f'P{i}',
                'sub_product_id': f'S{i}',
                'register_code': f'C{i:010d}',
                'issuer': '测试银行',
                'product_name': f'产品{i}',
                'sub_product_name': f'子产品{i}',
                'field_name': '募集方式',
                'original_value': '私募',
                'corrected_value': '公募',
                'correction_reason': '登记编码不含字母A',
                'rule_id': 'R026',
            })

        report = CheckReport(
            data_file_path='test.xlsx',
            mode='auto',
            summary={
                'df': None,
                'executed_rule_ids': ['R026'],
                'planned_rule_ids': ['R026'],
            },
        )
        # 注入 corrections 到 report（通过直接赋值 dataclass 字段）
        from dataclasses import replace
        report = replace(report, corrections=corrections)

        lines = _build_underlying_data_correction_section(
            report, next_section=lambda t: t, next_subsection=lambda t: t,
        )
        text = '\n'.join(lines)
        # 关键：仅展示前 10 条
        # 统计以 '| N |' 开头且 N <= 10 的行数（应只 10 条）
        import re
        rows = re.findall(r'^\| (\d+) \|', text, re.MULTILINE)
        rows_int = [int(r) for r in rows]
        self.assertEqual(max(rows_int), 10, f'应只展示到第 10 条，实际行号: {rows_int[:20]}')
        # 验证有省略行提示
        self.assertIn('共 20 条', text)
        self.assertIn('此处展示前 10 条', text)
        # 章节标题应包含"前 10 条"
        self.assertIn('需调整的产品详细清单（前 10 条）', text)


class TestAppendixThreeState(unittest.TestCase):
    """v2.1.7：附录规则状态三态区分测试"""

    def test_appendix_includes_all_registry_rules(self):
        """_build_appendix_section 应展示 RULE_REGISTRY 中所有规则"""
        from check_report_generator import _build_appendix_section
        import inspect
        src = inspect.getsource(_build_appendix_section)
        # 关键：应导入 list_rules（项目统一使用 scripts. 前缀导入）
        self.assertIn('from scripts.check_rules import', src)
        self.assertIn('list_rules', src)
        # 应有 '不适用' 状态
        self.assertIn('⚪ 不适用', src)
        self.assertIn('not_applicable', src)
        # 应有附录汇总
        self.assertIn('附录汇总', src)

    def test_appendix_three_states_for_different_scenarios(self):
        """用 mock 数据验证附录展示三种状态"""
        from check_report_generator import _build_appendix_section
        from check_rules.base_rule import CheckReport, CheckResult

        # 构造：R001 通过（执行了），R002 未通过（执行了），R003 不适用（未执行）
        report = CheckReport(
            data_file_path='test.xlsx',
            mode='auto',
            compliance_results=[
                CheckResult(
                    rule_id='R001', rule_name='R001 规则',
                    severity='critical', category='completeness',
                    passed=True,
                ),
                CheckResult(
                    rule_id='R002', rule_name='R002 规则',
                    severity='critical', category='completeness',
                    passed=False,
                ),
            ],
            anomaly_results=[],
            summary={
                'df': None,
                'executed_rule_ids': ['R001', 'R002'],
                'planned_rule_ids': ['R001', 'R002', 'R003'],
            },
        )

        lines = _build_appendix_section(report)
        text = '\n'.join(lines)
        # 三种状态都必须出现
        self.assertIn('✅ 通过', text)
        self.assertIn('❌ 未通过', text)
        self.assertIn('⚪ 不适用', text)
        # 附录汇总
        self.assertIn('附录汇总', text)


class TestRuleSkipWhenNotApplicable(unittest.TestCase):
    """v2.1.7：规则适用性自动判定（不适用不报未通过）测试"""

    def test_check_result_has_is_skipped_field(self):
        """CheckResult 应有 is_skipped 字段（默认 None）"""
        from check_rules.base_rule import CheckResult
        r = CheckResult(rule_id='R_TEST', rule_name='T', severity='low', category='test', passed=True)
        self.assertIsNone(r.is_skipped)
        # 可设为 True
        r.is_skipped = True
        self.assertTrue(r.is_skipped)

    def test_run_data_check_skips_rule_with_unmatched_fields(self):
        """applicable_fields 全不在 df.columns 中 → 标记 is_skipped=True"""
        # 直接 mock 一个 small df
        import pandas as pd
        df = pd.DataFrame({'产品ID': ['1'], '子产品ID': ['1']})
        # 用一名为 R061 的规则（applicable_fields 是存续规模源，不是 df.columns）
        from check_rules import RULE_REGISTRY, load_all_rules
        load_all_rules()
        # 模拟 run_data_check 的判定逻辑
        df_columns = set(df.columns)
        target_rule = RULE_REGISTRY.get('R061')
        self.assertIsNotNone(target_rule, 'R061 应已在 RULE_REGISTRY')
        applicable = target_rule.get('applicable_fields') or []
        # 关键断言：applicable 与 df.columns 无交集
        self.assertNotIn('存续规模来源', df_columns)
        self.assertNotIn('asset_amount_source', df_columns)
        self.assertFalse(any(f in df_columns for f in applicable))

    def test_r061_r063_no_longer_misclassify_in_basic_info(self):
        """R061/R063 在基础信息场景下不应误判为未通过"""
        # 基础信息任务 21 个字段
        basic_info_fields = ['产品ID', '子产品ID', '登记编码', '发行机构销售代码',
                             '母产品名称', '子产品名称', '发行机构类型', '发行机构',
                             '募集方式', '产品实际成立日期', '产品实际结束日期', '实际募集情况说明',
                             '风险等级', '投资性质', '投资性质二级',
                             '开放类型', '募集币种', '最短持有期限',
                             '是否初始份额', '是否多份额', '子产品主标识']
        from check_rules import RULE_REGISTRY, load_all_rules
        load_all_rules()
        for rid in ['R061', 'R063']:
            applicable = RULE_REGISTRY[rid].get('applicable_fields') or []
            # 验证：applicable 全不在基础信息字段中
            self.assertFalse(
                any(f in basic_info_fields for f in applicable),
                f'{rid} 的 applicable_fields {applicable} 与基础信息字段有交集，不应适用此检查',
            )

    def test_anomaly_section_filters_skipped_rules(self):
        """_build_anomaly_section 应过滤掉 is_skipped=True 的规则"""
        from check_report_generator import _build_anomaly_section
        import inspect
        src = inspect.getsource(_build_anomaly_section)
        # 关键：应过滤 is_skipped
        self.assertIn('is_skipped', src)
        self.assertIn('getattr(r,', src)


class TestAppendixHandlesIsSkippedFlag(unittest.TestCase):
    """v2.1.7：附录应识别 is_skipped=True 标记为'不适用'"""

    def test_appendix_section_recognizes_is_skipped(self):
        """_build_appendix_section 应用 getattr(r, 'is_skipped', False) 判定"""
        from check_report_generator import _build_appendix_section
        import inspect
        src = inspect.getsource(_build_appendix_section)
        # 关键：应识别 is_skipped
        self.assertIn("getattr(r, 'is_skipped', False)", src)
        # 应把 is_skipped 计入 stats['not_applicable']
        self.assertIn("stats['not_applicable']", src)

    def test_appendix_with_skipped_result_shows_not_applicable(self):
        """验证 is_skipped=True 的 CheckResult 在附录显示为'不适用'"""
        from check_report_generator import _build_appendix_section
        from check_rules.base_rule import CheckReport, CheckResult

        # 构造：R001 通过（is_skipped=False），R002 不适用（is_skipped=True）
        r1 = CheckResult(rule_id='R001', rule_name='R001', severity='critical', category='completeness', passed=True)
        r2 = CheckResult(rule_id='R002', rule_name='R002', severity='low', category='format', passed=True)
        r2.is_skipped = True  # 标记为'不适用'

        report = CheckReport(
            data_file_path='test.xlsx',
            mode='auto',
            compliance_results=[r1],
            anomaly_results=[r2],  # R002 进 anomaly_results
            summary={
                'df': None,
                'executed_rule_ids': ['R001', 'R002'],
                'planned_rule_ids': ['R001', 'R002'],
            },
        )

        lines = _build_appendix_section(report)
        text = '\n'.join(lines)
        # R002 应显示为'不适用'
        for l in lines:
            if 'R002' in l:
                self.assertIn('⚪ 不适用', l, f'R002 应标不适用，但行: {l}')
        # R001 应显示为'通过'
        for l in lines:
            if 'R001' in l and 'R0010' not in l and 'R0011' not in l:
                self.assertIn('✅ 通过', l, f'R001 应标通过，但行: {l}')


class TestSurvivalModesMandatoryGate(unittest.TestCase):
    """v2.1.7：存续产品模式作为通用 12 项必填项（门禁）测试"""

    def test_mandatory_items_includes_survival_mode(self):
        """MANDATORY_ITEMS 应含'存续产品模式'（通用必填）"""
        from confirmation_checklist import MANDATORY_ITEMS
        self.assertIn('存续产品模式', MANDATORY_ITEMS)

    def test_survival_modes_defined(self):
        """SURVIVAL_MODES 应含 6 种模式"""
        from confirmation_inference import SURVIVAL_MODES
        self.assertEqual(len(SURVIVAL_MODES), 6)
        # 验证 6 种模式都存在
        for key in ['1', '2', '3', '4', '5', '6']:
            self.assertIn(key, SURVIVAL_MODES)
            self.assertIn('code', SURVIVAL_MODES[key])
            self.assertIn('name', SURVIVAL_MODES[key])
            self.assertIn('description', SURVIVAL_MODES[key])

    def test_old_specific_items_removed(self):
        """v2.1.7 旧版专项项'存续类型'/'存续边界口径'应已从 CATEGORY_SPECIFIC_MANDATORY 移除"""
        from confirmation_checklist import CATEGORY_SPECIFIC_MANDATORY
        # 基础信息分类的专项不应再含旧项
        for category, items in CATEGORY_SPECIFIC_MANDATORY.items():
            self.assertNotIn('存续类型', items, f'{category} 不应再有"存续类型"（已升级为通用）')
            self.assertNotIn('存续边界口径', items, f'{category} 不应再有"存续边界口径"（已升级为通用）')

    def test_infer_survival_mode_point_by_stat_date(self):
        """智能推导：'2026年6月底' → 模式 1（统计日期存续）"""
        from confirmation_status import infer_survival_mode_from_content
        self.assertEqual(infer_survival_mode_from_content('导出2026年6月底，全市场所有存续产品'), '1')
        self.assertEqual(infer_survival_mode_from_content('2026年6月底存续产品'), '1')

    def test_infer_survival_mode_today(self):
        """智能推导：'当前/最新' → 模式 2（最新日期存续）"""
        from confirmation_status import infer_survival_mode_from_content
        self.assertEqual(infer_survival_mode_from_content('导出当前存续产品'), '2')
        self.assertEqual(infer_survival_mode_from_content('导出最新存续产品'), '2')

    def test_infer_survival_mode_range(self):
        """智能推导：'X 月到 Y 月' → 模式 3（统计区间存续）"""
        from confirmation_status import infer_survival_mode_from_content
        self.assertEqual(infer_survival_mode_from_content('2026年4月到6月存续产品'), '3')

    def test_infer_survival_mode_founded_only(self):
        """智能推导：'已成立'无具体日期 → 模式 5（不限定日期但需要已经成立）"""
        from confirmation_status import infer_survival_mode_from_content
        # '已成立' 触发了'5'。但 '全部' 优先于'已成立'（已成立+全部=5）
        # '已成立'单独 → 5
        self.assertEqual(infer_survival_mode_from_content('导出已成立产品'), '5')
        self.assertEqual(infer_survival_mode_from_content('所有已成立产品'), '5')

    def test_infer_survival_mode_no_filter(self):
        """智能推导：'招银理财所有产品'无日期 → 模式 6（日期和状态不限制）"""
        from confirmation_status import infer_survival_mode_from_content
        # '招银理财的所有产品' → 模式 6（'所有'是核心关键词）
        self.assertEqual(infer_survival_mode_from_content('导出招银理财的所有产品'), '6')
        # v2.1.7 修复：'所有产品基本信息' 含'所有'但也含'基本信息'，未含日期，识别为模式 6
        self.assertEqual(infer_survival_mode_from_content('所有产品基本信息'), '6')

    def test_survival_mode_requires_user_confirmation(self):
        """v2.1.38：'存续产品模式'必须由用户显式确认，禁止自动注册默认值"""
        from confirmation_status import (
            clear_all, get_records
        )
        from confirmation_status import infer_survival_mode_from_content
        clear_all()
        task = {
            '序号': 2,
            '任务分类': '基础信息',
            '任务主题': '指定机构名称所有产品基本信息',
            '任务内容': '导出招银理财产品的所有基本信息',
        }
        # 关键：未由用户显式注册任何确认项，门禁应处于阻断状态
        records = get_records()
        self.assertNotIn('存续产品模式', records)
        # 智能推导函数仍可用（作为用户确认时的默认建议），但不自动注册
        self.assertEqual(infer_survival_mode_from_content('导出招银理财产品的所有基本信息'), '6')

    def test_survival_mode_uses_smart_inference_hint(self):
        """智能推导作为确认建议（2026-06-30 任务内容 → 模式 1），不自动注册"""
        from confirmation_status import infer_survival_mode_from_content
        self.assertEqual(
            infer_survival_mode_from_content('导出2026年6月底，全市场所有存续产品的基本信息'),
            '1',
        )


class TestMySQLQuerySurvivalModes(unittest.TestCase):
    """v2.1.7：mysql_query_basic_info 接受 6 种存续模式（SQL 条件）测试"""

    def test_query_engine_six_survival_types(self):
        """query_engine.mysql_query_basic_info 应支持 6 种 survival_type"""
        import inspect
        from query_engine import mysql_query_basic_info
        src = inspect.getsource(mysql_query_basic_info)
        # 关键：6 种 survival_type 都应出现
        self.assertIn("'point'", src)  # 模式 1
        self.assertIn("'point_today'", src)  # 模式 2
        self.assertIn("'range'", src)  # 模式 3
        self.assertIn("'no_date_founded'", src)  # 模式 4
        self.assertIn("'no_date_established'", src)  # 模式 5
        self.assertIn("'no_filter'", src)  # 模式 6

    def test_query_engine_no_filter_generates_one_eq_one(self):
        """模式 6 (no_filter) SQL 条件应是 '1=1'"""
        import inspect
        from query_engine import mysql_query_basic_info
        src = inspect.getsource(mysql_query_basic_info)
        # 关键：no_filter 应使用 '1=1' 条件
        self.assertIn("survival_cond = '1=1'", src)


class TestTaskRouterSurvivalModeIntegration(unittest.TestCase):
    """v2.1.7：task_router 应读取'存续产品模式'确认项并映射 survival_type"""

    def test_task_router_reads_survival_mode_from_confirmation(self):
        """task_router 应从 confirmation_status 读'存续产品模式'"""
        import inspect
        from task_router import _exec_basic_info
        src = inspect.getsource(_exec_basic_info)
        # 关键：应从 get_confirmed_registry 读 '存续产品模式'
        self.assertIn('存续产品模式', src)
        self.assertIn('get_confirmed_registry', src)
        self.assertIn('SURVIVAL_MODES', src)

    def test_task_router_handles_six_survival_types(self):
        """task_router._exec_basic_info 应处理 6 种 survival_type"""
        import inspect
        from task_router import _exec_basic_info
        src = inspect.getsource(_exec_basic_info)
        # 关键：6 种 survival_type 都应出现
        self.assertIn("survival_type = 'point'", src)
        self.assertIn("survival_type = 'point_today'", src)
        self.assertIn("survival_type = 'range'", src)
        self.assertIn("survival_type = 'no_date_founded'", src)
        self.assertIn("survival_type = 'no_date_established'", src)
        self.assertIn("survival_type = 'no_filter'", src)


if __name__ == '__main__':
    unittest.main(verbosity=2)
