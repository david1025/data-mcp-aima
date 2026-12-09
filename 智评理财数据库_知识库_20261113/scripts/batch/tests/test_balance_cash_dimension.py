# -*- coding: utf-8 -*-
"""测试 balance 适配器「现金管理类存续规模为条件项」口径（resolve_cash_balance_dimension）

背景（2026-09-14）：
  - 《现金管理类导出底层逻辑.md》§5.1：规模为条件项，仅当任务确实涉及规模数据
    （「规模数据」分类 或 内容含"存续规模/披露规模"）时才确认规模维度/口径并导出规模；
  - 仅导出基本信息（如"当前存续现金管理类产品基本信息 + 近7日年化收益率"）的任务
    不导出存续规模；
  - 本测试冻结"未确认规模口径且内容未涉规模 → 不导出规模"的向后兼容判定。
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


class TestResolveCashBalanceDimension(unittest.TestCase):
    """现金管理类规模条件项判定（向后兼容）"""

    def test_001_no_caliber_no_scale_keyword_skips(self):
        """未确认规模口径 + 内容未涉规模 → 不导出规模（None）"""
        out = balance.resolve_cash_balance_dimension(
            '②子产品规模', '',
            '导出全部理财公司截至目前存续的现金管理类产品的基本信息和披露的近7日年化收益率',
        )
        self.assertIsNone(out)

    def test_002_caliber_confirmed_keeps_dimension(self):
        """已确认规模口径 → 按规模维度导出（披露/测算口径由确认值决定）"""
        self.assertEqual(
            balance.resolve_cash_balance_dimension('②子产品规模', '①公告披露的存续规模', ''),
            'sub',
        )
        self.assertEqual(
            balance.resolve_cash_balance_dimension('①母产品规模', '②测算的存续规模', ''),
            'product',
        )

    def test_003_content_scale_keyword_keeps_dimension(self):
        """内容含"规模"（兼容历史）→ 即使未确认口径也导出规模"""
        self.assertEqual(
            balance.resolve_cash_balance_dimension('②子产品规模', '', '导出城商理财公司现金管理类产品的存续规模'),
            'sub',
        )

    def test_004_empty_dimension_defaults_sub(self):
        """规模维度缺省时按子产品（历史默认口径）"""
        self.assertEqual(
            balance.resolve_cash_balance_dimension('', '①公告披露的存续规模', ''),
            'sub',
        )

    def test_005_none_args_safe(self):
        """入参为 None 时不抛异常"""
        self.assertIsNone(balance.resolve_cash_balance_dimension(None, None, None))
        self.assertEqual(
            balance.resolve_cash_balance_dimension(None, '①公告披露的存续规模', None),
            'sub',
        )


if __name__ == '__main__':
    unittest.main(verbosity=2)
