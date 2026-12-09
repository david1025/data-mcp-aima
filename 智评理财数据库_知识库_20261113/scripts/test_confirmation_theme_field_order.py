#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_confirmation_theme_field_order - "主题间字段顺序"确认项单元测试

版本: v1.0.0
创建日期: 2026-08-12

覆盖场景（多业务主题任务确认项，详见《互动确认项_纵向索引.md》）：
  1. is_multi_theme_task：多主题任务判定（主题清单列表/字符串/显式标志）
  2. get_dynamic_mandatory_items：多主题任务追加"主题间字段顺序"必填项
  3. parse_theme_field_order：用户选择解析为主题区块顺序（①默认②主主题置前③自定义）
  4. 确认项存在性：确认项清单包含"主题间字段顺序"

运行方式：
  cd scripts
  python -m pytest test_confirmation_theme_field_order.py -v
"""

__version__ = '1.0.0'

import importlib.util
import os
import sys
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.join(_KB_ROOT, 'scripts')
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_LOCAL_MODULE_FILES = {
    'confirmation_checklist': ('scripts', 'confirmation_checklist.py'),
}


def _load_local_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing

    module_parts = _LOCAL_MODULE_FILES.get(module_name)
    if module_parts is None:
        raise ImportError(f'未登记本地模块: {module_name}')

    module_path = os.path.join(_KB_ROOT, *module_parts)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载本地模块 {module_name}: {module_path}')

    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


confirmation_checklist = _load_local_module('confirmation_checklist')
is_multi_theme_task = confirmation_checklist.is_multi_theme_task
parse_theme_field_order = confirmation_checklist.parse_theme_field_order
get_dynamic_mandatory_items = confirmation_checklist.get_dynamic_mandatory_items
get_all_items = confirmation_checklist.get_all_items

THEME_FIELD_ORDER = '主题间字段顺序'


class TestIsMultiThemeTask(unittest.TestCase):
    """is_multi_theme_task：多主题任务判定"""

    def test_none_task_false(self):
        self.assertFalse(is_multi_theme_task(None))
        self.assertFalse(is_multi_theme_task({}))

    def test_theme_list_two_plus(self):
        """主题清单列表 ≥ 2 → 多主题"""
        self.assertTrue(is_multi_theme_task({'主题清单': ['净值数据', '规模数据']}))
        self.assertTrue(is_multi_theme_task({'主题清单': ['净值数据', '规模数据', '指标计算']}))

    def test_theme_list_single_false(self):
        """主题清单列表仅 1 个 → 单主题"""
        self.assertFalse(is_multi_theme_task({'主题清单': ['净值数据']}))
        self.assertFalse(is_multi_theme_task({'主题清单': []}))

    def test_theme_list_string(self):
        """主题清单字符串（逗号/顿号分隔）≥ 2 → 多主题"""
        self.assertTrue(is_multi_theme_task({'主题清单': '净值数据,规模数据'}))
        self.assertTrue(is_multi_theme_task({'主题清单': '净值数据、规模数据'}))

    def test_explicit_flag(self):
        """显式标志：多主题 / is_multi_theme"""
        self.assertTrue(is_multi_theme_task({'多主题': True}))
        self.assertTrue(is_multi_theme_task({'is_multi_theme': True}))

    def test_single_category_task_false(self):
        """仅含任务分类（单主题任务）→ 不视为多主题"""
        self.assertFalse(is_multi_theme_task({'任务分类': '净值数据'}))


class TestDynamicMandatoryItems(unittest.TestCase):
    """get_dynamic_mandatory_items：多主题任务追加必填项"""

    def test_multi_theme_adds_item(self):
        mandatory = get_dynamic_mandatory_items({'主题清单': ['净值数据', '规模数据']})
        self.assertIn(THEME_FIELD_ORDER, mandatory)

    def test_multi_theme_flag_adds_item(self):
        mandatory = get_dynamic_mandatory_items({'多主题': True})
        self.assertIn(THEME_FIELD_ORDER, mandatory)

    def test_single_theme_not_added(self):
        """单主题任务不追加"主题间字段顺序"（主题内部字段顺序无需确认）"""
        mandatory = get_dynamic_mandatory_items({'任务分类': '净值数据'})
        self.assertNotIn(THEME_FIELD_ORDER, mandatory)
        mandatory_empty = get_dynamic_mandatory_items({})
        self.assertNotIn(THEME_FIELD_ORDER, mandatory_empty)

    def test_item_registered_in_list(self):
        """确认项清单包含"主题间字段顺序"（通用确认项）"""
        names = [i.name for i in get_all_items()]
        self.assertIn(THEME_FIELD_ORDER, names)
        item = next(i for i in get_all_items() if i.name == THEME_FIELD_ORDER)
        self.assertEqual(item.theme, '通用确认项')


class TestParseThemeFieldOrder(unittest.TestCase):
    """parse_theme_field_order：用户选择解析为主题区块顺序"""

    THEMES = ['净值数据', '规模数据', '指标计算']

    def test_default_choice_1(self):
        """①按任务主题清单顺序（默认）"""
        self.assertEqual(
            parse_theme_field_order('1', self.THEMES),
            ['净值数据', '规模数据', '指标计算'],
        )

    def test_primary_first_choice_2(self):
        """②主主题列置前"""
        self.assertEqual(
            parse_theme_field_order('2', self.THEMES),
            ['净值数据', '规模数据', '指标计算'],
        )
        # 指定主主题为"规模数据"时，其置前
        self.assertEqual(
            parse_theme_field_order('2', self.THEMES, primary_theme='规模数据'),
            ['规模数据', '净值数据', '指标计算'],
        )

    def test_custom_choice_3(self):
        """③用户自行输入主题顺序"""
        self.assertEqual(
            parse_theme_field_order('3,规模数据,指标计算', self.THEMES),
            ['规模数据', '指标计算', '净值数据'],
        )
        # 未提及的主题按原清单顺序追加末尾
        self.assertEqual(
            parse_theme_field_order('3,指标计算', self.THEMES),
            ['指标计算', '净值数据', '规模数据'],
        )

    def test_custom_partial_match(self):
        """③ 包含匹配：输入"净值"可匹配"净值数据"主题名"""
        self.assertEqual(
            parse_theme_field_order('3,净值,规模', self.THEMES),
            ['净值数据', '规模数据', '指标计算'],
        )

    def test_empty_themes_raises(self):
        with self.assertRaises(ValueError):
            parse_theme_field_order('1', [])

    def test_invalid_custom_raises(self):
        """③ 输入无法匹配任何主题 → ValueError"""
        with self.assertRaises(ValueError):
            parse_theme_field_order('3,不存在的主题', self.THEMES)


if __name__ == '__main__':
    unittest.main()
