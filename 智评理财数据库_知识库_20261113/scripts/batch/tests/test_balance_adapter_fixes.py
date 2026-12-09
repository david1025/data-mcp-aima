# -*- coding: utf-8 -*-
"""规模数据适配器（scripts/batch/adapters/balance.py）确认项读取与字段筛选修复的契约测试（v2.7，2026-10-13）。

背景（CHG-20261013-015）：
  1) 适配器历史读取确认项名「规模统计口径」「存续规模统计方式」，而确认项清单实际注册名为
     「规模口径」「统计方式」——两者不一致使"测算口径 / 统计方式"选择被静默忽略；
     修复后优先取新名、缺失时回退旧名（向后兼容）。
  2) 适配器调用 export_balance 未透传 field_filters，导致"投资性质二级=固收增强类"等
     业务字段筛选在存续规模导出中整体失效（范围下沉规范 §I）；修复后按任务内容解析并透传。

本测试以纯桩替换数据库与主题导出函数，仅验证适配器的"确认项→口径/维度/统计方式"解析与
"字段筛选透传"契约，不连库。
"""
import importlib.util
import os
import sys
import tempfile
import types
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.dirname(_BATCH_DIR)  # scripts/

_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)

for _p in (_SCRIPTS_DIR, _BATCH_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

_LOCAL_MODULE_FILES = {
    'task_router': ('batch', 'task_router.py'),
    'balance_adapter': ('batch', 'adapters', 'balance.py'),
}


def _load_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing
    module_parts = _LOCAL_MODULE_FILES.get(module_name)
    if module_parts is None:
        raise ImportError(f'未登记测试模块: {module_name}')
    module_path = os.path.join(_SCRIPTS_DIR, *module_parts)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载 {module_name}: {module_path}')
    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


task_router = _load_module('task_router')
balance = _load_module('balance_adapter')
import confirmation_status as cs  # noqa: E402


def _make_fake_mydb():
    mm = types.ModuleType('mydb_module')

    class _Conn:
        def close(self):
            pass

    class CMyDb:
        def __init__(self, *a, **k):
            self.condb = _Conn()

        def connect_db(self):
            pass

        def read_data(self, *a, **k):
            return []

    mm.CMyDb = CMyDb
    return mm


def _make_fake_export_balance(captured):
    fake = types.SimpleNamespace()
    fake.BALANCE_DIM_PRODUCT = 'product'
    fake.BALANCE_DIM_SUB = 'sub'
    fake.BALANCE_CALIBER_DISCLOSURE = 'disclosure'
    fake.BALANCE_CALIBER_ESTIMATED = 'estimated'
    fake.BALANCE_STATS_POINT = 'point'
    fake.BALANCE_TRACE_EARLIEST = 'earliest'
    fake.BALANCE_TRACE_YEAR = 'year'
    fake.BALANCE_TRACE_PERIOD = 'period'

    def _export_balance(**kwargs):
        captured.update(kwargs)
        return {'row_count': 0, 'check_report_path': None}

    fake.export_balance = _export_balance
    return fake


class TestBalanceAdapterFixes(unittest.TestCase):
    """适配器确认项名兼容 + field_filters 透传。"""

    def setUp(self):
        cs.clear_all()
        sys.modules['mydb_module'] = _make_fake_mydb()
        _spu = types.ModuleType('specified_product_utils')
        _spu.resolve_specified_scope = lambda task, db, dimension='sub': None
        sys.modules['specified_product_utils'] = _spu

        self.captured = {}
        self._fake_eb = _make_fake_export_balance(self.captured)
        self._orig_load_local = balance._load_local_module
        balance._load_local_module = (
            lambda name: self._fake_eb if name == 'export_balance'
            else self._orig_load_local(name))

        self._patches = {
            'resolve_org_ids': lambda name, otype, db=None: [1, 2],
            'resolve_output_dir': lambda p, task=None: os.path.join(
                tempfile.gettempdir(), '_balance_adapter_test'),
            'build_export_filename': lambda task, ts: 'x.xlsx',
            'build_check_filename': lambda task, ts: 'x.md',
            'find_check_file': lambda d, f: None,
            'scan_excel_stats': lambda f: (0, 0),
        }
        self._saved = {}
        for attr, fn in self._patches.items():
            self._saved[attr] = getattr(balance, attr)
            setattr(balance, attr, fn)

    def tearDown(self):
        balance._load_local_module = self._orig_load_local
        for attr, fn in self._saved.items():
            setattr(balance, attr, fn)
        sys.modules.pop('mydb_module', None)
        sys.modules.pop('specified_product_utils', None)
        cs.clear_all()

    def _task(self, content):
        return {
            '序号': 1,
            '任务分类': '规模数据',
            '任务主题': '测试',
            '任务内容': content,
            '导出文件路径': 'exports/_unit_test/x.xlsx',
        }

    def test_caliber_and_stats_use_new_item_names(self):
        """确认项清单新名「规模口径」「统计方式」应被适配器正确读取。"""
        cs.register_confirmed_with_value('产品维度', '①母产品维度', source='batch')
        cs.register_confirmed_with_value('规模口径', '②测算的存续规模', source='batch')
        cs.register_confirmed_with_value('统计方式', '②时间段统计', source='batch')
        cs.register_confirmed_with_value('存续产品模式', '①统计日期存续', source='batch')

        balance._exec_balance(self._task('导出理财公司存续规模'), logger=None)

        self.assertEqual(self.captured.get('dimension'), 'product')
        self.assertEqual(self.captured.get('caliber'), 'estimated')
        self.assertEqual(self.captured.get('stats_mode'), 'interval')

    def test_caliber_legacy_item_names_fallback(self):
        """旧名「规模统计口径」「存续规模统计方式」应按回退顺序被兼容读取。"""
        cs.register_confirmed_with_value('规模统计口径', '②测算的存续规模', source='batch')
        cs.register_confirmed_with_value('存续规模统计方式', '①时点统计', source='batch')

        balance._exec_balance(self._task('导出理财公司存续规模'), logger=None)

        self.assertEqual(self.captured.get('caliber'), 'estimated')
        self.assertEqual(self.captured.get('stats_mode'), 'point')

    def test_field_filters_passthrough(self):
        """任务内容含「固收增强类」→ field_filters 应解析并透传给 export_balance。"""
        cs.register_confirmed_with_value('规模口径', '②测算的存续规模', source='batch')
        balance._exec_balance(
            self._task('导出理财公司固收增强类产品的母产品存续规模'), logger=None)

        self.assertEqual(
            self.captured.get('field_filters'),
            {'投资性质二级': ['固收增强类']})

    def test_defaults_when_unconfirmed(self):
        """未确认任何规模口径/统计方式时回退既有默认（公告披露 + 时点）。"""
        balance._exec_balance(self._task('导出理财公司存续规模'), logger=None)

        self.assertEqual(self.captured.get('caliber'), 'disclosure')
        self.assertEqual(self.captured.get('stats_mode'), 'point')


if __name__ == '__main__':
    unittest.main()
