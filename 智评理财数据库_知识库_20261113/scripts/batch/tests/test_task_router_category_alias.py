# -*- coding: utf-8 -*-
"""测试 task_router 任务分类别名归一（v2.6）与 basic_info 产品系列接入触发条件

背景：
  - dispatch 只认 TASK_CATEGORY_MAP 官方分类名（15 个）
  - `2、业务数据导出/` 业务主题目录存在与官方分类名不同/无独立分类的名称
  - v2.6 新增 TASK_CATEGORY_ALIASES 归一 + NON_DISPATCH_CATEGORY_GUIDE 引导报错
"""
import importlib.util
import os
import sys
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
import kb_path  # noqa: E402

_LOCAL_MODULE_FILES = {
    'task_router': ('batch', 'task_router.py'),
    'basic_info_adapter': ('batch', 'adapters', 'basic_info.py'),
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
basic_info = _load_module('basic_info_adapter')


class TestTaskCategoryAlias(unittest.TestCase):
    """任务分类别名归一（v2.6）"""

    def test_001_official_category_unchanged(self):
        for cat in task_router.TASK_CATEGORY_MAP:
            task = {}
            out = task_router._normalize_task_category(task, cat)
            self.assertEqual(out, cat)
            self.assertNotIn('__raw_task_category__', task)

    def test_002_directory_name_aliases_normalized(self):
        aliases = {
            '基础产品信息': '基础信息',
            '发行信息': '发行情况',
            '固定费率信息': '固定费率',
            '存续规模': '规模数据',
            '净值指标计算': '指标计算',
        }
        self.assertGreaterEqual(
            set(aliases).issubset(task_router.TASK_CATEGORY_ALIASES), True)
        for raw, canonical in aliases.items():
            with self.subTest(raw=raw):
                task = {'任务分类': raw}
                out = task_router._normalize_task_category(task, raw)
                self.assertEqual(out, canonical)
                self.assertEqual(task['任务分类'], canonical)
                self.assertEqual(task['__raw_task_category__'], raw)

    def test_003_cash_mgmt_hint_flag(self):
        task = {'任务分类': '现金管理类'}
        out = task_router._normalize_task_category(task, '现金管理类')
        self.assertEqual(out, '规模数据')
        self.assertEqual(task.get('__raw_category_hint__'), '现金管理类')

    def test_004_product_series_need_flag(self):
        task = {'任务分类': '产品系列'}
        out = task_router._normalize_task_category(task, '产品系列')
        self.assertEqual(out, '基础信息')
        self.assertTrue(task.get('__need_product_series__'))

    def test_005_non_dispatch_category_guides(self):
        # 净值指标补充计算：非导出分类，必须给出引导而非裸报错
        with self.assertRaises(ValueError) as cm:
            task_router._normalize_task_category({}, '净值指标补充计算')
        self.assertIn('supplementary_calc', str(cm.exception))

    def test_006_unknown_category_raises_with_supported(self):
        with self.assertRaises(ValueError) as cm:
            task_router._normalize_task_category({}, '不存在的分类')
        msg = str(cm.exception)
        self.assertIn('不支持的任务分类', msg)
        self.assertIn('支持官方分类', msg)


class TestNeedProductSeries(unittest.TestCase):
    """basic_info._need_product_series 触发条件（v2.6）"""

    def test_001_flag_enables(self):
        self.assertTrue(basic_info._need_product_series({'__need_product_series__': True}))
        self.assertFalse(basic_info._need_product_series({'任务分类': '基础信息'}))


if __name__ == '__main__':
    unittest.main(verbosity=2)
