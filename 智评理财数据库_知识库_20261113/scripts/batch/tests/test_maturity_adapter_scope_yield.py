"""到期表现适配器 v1.5/v1.6 回归测试：兑付收益率类型透传 + 显式 org_id 列表。

覆盖（不连库、不起导出）：
  1. parse_date_info 支持「X月份」写法（2026-10-01 ~ 2026-10-31）；
  2. 适配器读取确认项「兑付收益率类型」并透传 yield_types（披露口径）；
  3. 任务显式提供「机构范围org_ids」时不再走机构名模糊解析（避免高盛工银理财被带入）。
"""
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.dirname(_BATCH_DIR)
_KB_ROOT = os.path.dirname(_SCRIPTS_DIR)

_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _SPEC is None or _SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_MOD = importlib.util.module_from_spec(_SPEC)
sys.modules.setdefault('kb_path', _MOD)
_SPEC.loader.exec_module(_MOD)

if _BATCH_DIR not in sys.path:
    sys.path.insert(0, _BATCH_DIR)


def _load_adapter():
    path = os.path.join(_BATCH_DIR, 'adapters', 'maturity_performance.py')
    name = 'maturity_performance_adapter_under_test'
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, module)
    spec.loader.exec_module(module)
    return module


def _load_task_router():
    path = os.path.join(_BATCH_DIR, 'task_router.py')
    name = 'task_router_under_test_maturity'
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, module)
    spec.loader.exec_module(module)
    return module


task_router = _load_task_router()
adapter = _load_adapter()


class TestParseDateMonthSuffix(unittest.TestCase):
    def test_月份写法解析为整月区间(self):
        r = task_router.parse_date_info('导出工银理财2026年10月份兑付的产品数据')
        self.assertEqual(r['start'], '2026-10-01', r)
        self.assertEqual(r['end'], '2026-10-31', r)
        self.assertEqual(r['type'], 'month', r)

    def test_月底写法不受影响(self):
        r = task_router.parse_date_info('2026年10月份底数据')
        self.assertEqual(r['date'], '2026-10-31', r)
        self.assertEqual(r['type'], 'month_end', r)


class _FakeConn:
    def close(self):
        pass


class _FakeDb:
    def __init__(self, *args, **kwargs):
        self.condb = _FakeConn()

    def connect_db(self):
        pass

    def read_data(self, sql):
        return []


class TestMaturityAdapterScopeAndYield(unittest.TestCase):
    def _run(self, task, records):
        captured = {}

        def _fake_export(**kwargs):
            captured.update(kwargs)
            return {'row_count': 0}

        fake_export_module = types.SimpleNamespace(export_maturity_performance=_fake_export)
        fake_mm = types.SimpleNamespace(CMyDb=_FakeDb)
        fake_status = types.SimpleNamespace(get_records=lambda: records)

        task = dict(task)
        with tempfile.TemporaryDirectory() as tmp:
            task.setdefault('导出文件路径', tmp)
            with mock.patch.dict(sys.modules, {
                'mydb_module': fake_mm,
                'confirmation_status': fake_status,
            }), \
                mock.patch.object(adapter, '_load_local_module', return_value=fake_export_module), \
                mock.patch.object(adapter, 'resolve_org_ids',
                                  side_effect=AssertionError('不应走机构名模糊解析')), \
                mock.patch.object(adapter, 'scan_excel_stats', return_value=(0, 1)):
                adapter._exec_maturity_performance(task)
        return captured

    def _rec(self, value):
        return types.SimpleNamespace(value=value)

    def test_显式org_id列表优先且披露口径透传(self):
        task = {
            '序号': 1,
            '任务分类': '到期表现',
            '任务主题': '工银理财2026年10月兑付产品',
            '任务内容': '导出工银理财2026年10月份兑付的产品数据',
            '机构范围org_ids': [486],
        }
        records = {
            '兑付收益率类型': self._rec('披露兑付收益率'),
            '到期含义': self._rec('产品到期'),
            '业绩比较基准方向': self._rec('不导出'),
        }
        captured = self._run(task, records)
        self.assertEqual(captured['org_ids'], [486])
        self.assertEqual(captured['yield_types'], ['disclosed'])
        self.assertEqual(captured['caliber'], 'product')
        self.assertEqual(captured['benchmark_dims'], ['benchmark_none'])
        self.assertEqual(captured['start_date'], '2026-10-01')
        self.assertEqual(captured['end_date'], '2026-10-31')

    def test_未确认兑付收益率类型时保持导出默认(self):
        task = {
            '序号': 1,
            '任务分类': '到期表现',
            '任务主题': 't',
            '任务内容': '导出工银理财2026年10月份兑付的产品数据',
            '机构范围org_ids': [486],
        }
        captured = self._run(task, {})
        self.assertIsNone(captured['yield_types'])


class TestResolveMaturityOrgScope(unittest.TestCase):
    """v2.7：机构范围由确认项/提示词/显式 org_id 决定（不硬编码理财子公司）。"""

    def test_未确认且无提示词时阻断(self):
        with self.assertRaises(ValueError):
            adapter.resolve_maturity_org_scope({}, '', None, None, None)

    def test_全部理财公司映射1到5(self):
        ids, codes, _ = adapter.resolve_maturity_org_scope({}, '全部理财公司', None, None, None)
        self.assertIsNone(ids)
        self.assertEqual(codes, [1, 2, 3, 4, 5])

    def test_全部发行人不过滤(self):
        ids, codes, label = adapter.resolve_maturity_org_scope(
            {}, '全部发行人（含非理财公司）', None, None, None)
        self.assertIsNone(ids)
        self.assertIsNone(codes)
        self.assertIn('全部发行人', label)

    def test_全部二字视为全市场(self):
        ids, codes, _ = adapter.resolve_maturity_org_scope({}, '全部', None, None, None)
        self.assertIsNone(ids)
        self.assertIsNone(codes)

    def test_无法识别的取值阻断(self):
        with self.assertRaises(ValueError):
            adapter.resolve_maturity_org_scope({}, '①', None, None, None)

    def test_机构类型映射编码(self):
        _, codes, _ = adapter.resolve_maturity_org_scope({}, '国有银行', None, None, None)
        self.assertEqual(codes, [6])

    def test_指定org_id列表(self):
        ids, codes, _ = adapter.resolve_maturity_org_scope(
            {}, '指定org_id列表：486, 1100', None, None, None)
        self.assertEqual(ids, [486, 1100])
        self.assertIsNone(codes)

    def test_指定机构名精确匹配(self):
        with mock.patch.object(adapter, 'resolve_org_ids', return_value=[486]) as m:
            ids, codes, _ = adapter.resolve_maturity_org_scope(
                {}, '指定机构名称：工银理财', None, None, None)
        self.assertEqual(ids, [486])
        self.assertIsNone(codes)
        self.assertTrue(m.call_args.kwargs.get('exact_name'))

    def test_确认项为空时按提示词兜底(self):
        with mock.patch.object(adapter, 'resolve_org_ids', return_value=[486]):
            ids, codes, _ = adapter.resolve_maturity_org_scope({}, '', '工银理财', None, None)
        self.assertEqual(ids, [486])
        self.assertIsNone(codes)

    def test_任务显式org_id优先于确认项(self):
        ids, codes, _ = adapter.resolve_maturity_org_scope(
            {'机构范围org_ids': [486]}, '全部理财公司', None, None, None)
        self.assertEqual(ids, [486])
        self.assertIsNone(codes)


if __name__ == '__main__':
    unittest.main(verbosity=2)
