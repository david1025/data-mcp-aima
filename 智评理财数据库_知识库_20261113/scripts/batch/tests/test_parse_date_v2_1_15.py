"""v2.1.15 回归测试：parse_date_info 支持连字符区间格式"""
import importlib.util
import sys
import os
import unittest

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

_LOCAL_BATCH_MODULE_FILES = {
    'task_router': ('batch', 'task_router.py'),
}


def _load_batch_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing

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


task_router = _load_batch_module('task_router')
from task_router import parse_date_info


class TestParseDateInfoRange(unittest.TestCase):
    """区间格式测试"""

    def test_001_full_chinese_range(self):
        """'2026年4月到6月' 应解析为 range [2026-04-01, 2026-06-30]"""
        r = parse_date_info('请导出2026年4月到6月新发产品')
        self.assertEqual(r['start'], '2026-04-01')
        self.assertEqual(r['end'], '2026-06-30')
        self.assertEqual(r['type'], 'range')

    def test_002_dash_range_no_first_month(self):
        """'2026年1-6月' 应解析为 [2026-01-01, 2026-06-30]"""
        r = parse_date_info('导出理财公司在2026年1-6月新发产品的')
        self.assertEqual(r['start'], '2026-01-01', f'2026年1-6月 应 start=2026-01-01，实际 {r}')
        self.assertEqual(r['end'], '2026-06-30', f'2026年1-6月 应 end=2026-06-30，实际 {r}')
        self.assertEqual(r['type'], 'range')

    def test_003_dash_range_with_first_month(self):
        """'2026年1月-6月' 应解析为 [2026-01-01, 2026-06-30]"""
        r = parse_date_info('请导出2026年1月-6月新发产品')
        self.assertEqual(r['start'], '2026-01-01')
        self.assertEqual(r['end'], '2026-06-30')
        self.assertEqual(r['type'], 'range')

    def test_004_dash_range_specific(self):
        """'2026年3-3月' 应解析为 [2026-03-01, 2026-03-31]"""
        r = parse_date_info('查询2026年3-3月数据')
        self.assertEqual(r['start'], '2026-03-01')
        self.assertEqual(r['end'], '2026-03-31')

    def test_005_dash_range_invalid_month(self):
        """'2026年13-6月' 月份越界应回退到下个分支"""
        r = parse_date_info('2026年13-6月产品')
        # 13 越界，不应被解析为 range
        self.assertNotEqual(r['type'], 'range')

    def test_006_existing_year_month_still_works(self):
        """'2026年6月'（单独）应仍解析为 month 端点（回归测试）"""
        r = parse_date_info('2026年6月数据')
        self.assertEqual(r['start'], '2026-06-01')
        self.assertEqual(r['end'], '2026-06-30')
        self.assertEqual(r['type'], 'month')

    def test_007_year_month_end_still_works(self):
        """'2026年6月底' 应仍解析为 month_end"""
        r = parse_date_info('2026年6月底数据')
        self.assertEqual(r['date'], '2026-06-30')
        self.assertEqual(r['type'], 'month_end')


if __name__ == '__main__':
    unittest.main(verbosity=2)
