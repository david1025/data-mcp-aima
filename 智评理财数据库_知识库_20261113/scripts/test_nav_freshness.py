#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""净值新鲜度（样本时效）口径单元测试（K6，net_value_utils v1.1 新增）

覆盖范围：
  1. 口径解析 parse_nav_freshness_caliber（不启用 / 启用+窗口 / 非法）
  2. 门禁 require_nav_freshness_caliber（默认放行 / 未确认阻断 / 用户确认放行 / 窗口不一致阻断）
  3. 过滤 filter_by_nav_freshness（未启用原样 / 边界保留 / 空值+超期+未来剔除 / 参数异常）
  4. 检查规则 R087 净值新鲜度一致性检查（未启用不适用 / 启用异常 / 启用通过）

运行方式：
    python -m pytest scripts/test_nav_freshness.py -v
"""
import importlib.util
import os
import sys
import unittest

import pandas as pd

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
import kb_path  # noqa: F401,E402


# ============================================================
# 1. 口径解析
# ============================================================

class TestParseNavFreshnessCaliber(unittest.TestCase):

    def test_disabled(self):
        from net_value_utils import parse_nav_freshness_caliber
        self.assertEqual(parse_nav_freshness_caliber('①不启用（默认）'), (False, None))
        self.assertEqual(parse_nav_freshness_caliber('disabled'), (False, None))

    def test_enabled_with_window_in_label(self):
        from net_value_utils import parse_nav_freshness_caliber
        self.assertEqual(parse_nav_freshness_caliber('②启用，窗口 30 天'), (True, 30))

    def test_enabled_with_window_arg(self):
        from net_value_utils import parse_nav_freshness_caliber
        self.assertEqual(parse_nav_freshness_caliber('启用', window_days=15), (True, 15))

    def test_enabled_without_window_raises(self):
        """启用但未指定窗口天数 → 报错（不得用默认值）"""
        from net_value_utils import parse_nav_freshness_caliber
        with self.assertRaises(ValueError):
            parse_nav_freshness_caliber('启用')

    def test_invalid_raises(self):
        from net_value_utils import parse_nav_freshness_caliber
        with self.assertRaises(ValueError):
            parse_nav_freshness_caliber(None)
        with self.assertRaises(ValueError):
            parse_nav_freshness_caliber('随便什么')
        with self.assertRaises(ValueError):
            parse_nav_freshness_caliber('启用', window_days=-1)


# ============================================================
# 2. 门禁
# ============================================================

class TestRequireNavFreshness(unittest.TestCase):

    def setUp(self):
        from confirmation_status import clear_all
        clear_all()

    def tearDown(self):
        from confirmation_status import clear_all
        clear_all()

    def test_not_required_returns_disabled(self):
        from net_value_utils import require_nav_freshness_caliber
        self.assertEqual(require_nav_freshness_caliber(False), (False, None))

    def test_enabled_but_not_user_confirmed_raises(self):
        from net_value_utils import (require_nav_freshness_caliber,
                                     CONFIRM_ITEM_NAV_FRESHNESS_CALIBER)
        from confirmation_status import register_confirmed_with_value
        register_confirmed_with_value(CONFIRM_ITEM_NAV_FRESHNESS_CALIBER,
                                      '启用，窗口 30 天', source='batch')
        with self.assertRaises(RuntimeError):
            require_nav_freshness_caliber(True)

    def test_enabled_user_confirmed_passes(self):
        from net_value_utils import (require_nav_freshness_caliber,
                                     CONFIRM_ITEM_NAV_FRESHNESS_CALIBER)
        from confirmation_status import user_confirmation_context, register_active_user_confirmed
        with user_confirmation_context():
            register_active_user_confirmed(CONFIRM_ITEM_NAV_FRESHNESS_CALIBER, '启用，窗口 30 天')
        self.assertEqual(require_nav_freshness_caliber(True), (True, 30))

    def test_window_mismatch_raises(self):
        from net_value_utils import (require_nav_freshness_caliber,
                                     CONFIRM_ITEM_NAV_FRESHNESS_CALIBER)
        from confirmation_status import user_confirmation_context, register_active_user_confirmed
        with user_confirmation_context():
            register_active_user_confirmed(CONFIRM_ITEM_NAV_FRESHNESS_CALIBER, '启用，窗口 30 天')
        with self.assertRaises(RuntimeError):
            require_nav_freshness_caliber(True, required_window_days=7)


# ============================================================
# 3. 过滤
# ============================================================

class TestFilterByNavFreshness(unittest.TestCase):

    def _df(self):
        return pd.DataFrame({
            '产品ID': ['A', 'B', 'C', 'D', 'E'],
            '最新净值日期': ['2026-08-28', '2026-07-29', '2026-07-28', None, '2026-08-30'],
        })

    def test_disabled_returns_unchanged(self):
        from net_value_utils import filter_by_nav_freshness
        df = self._df()
        out = filter_by_nav_freshness(df, as_of_date='2026-08-28', window_days=30, enabled=False)
        self.assertEqual(len(out), 5)

    def test_enabled_filters_boundary(self):
        """统计日 2026-08-28、窗口 30 天 → 下界 2026-07-29（含边界）；早于下界/晚于统计日/空值剔除"""
        from net_value_utils import filter_by_nav_freshness
        out = filter_by_nav_freshness(self._df(), as_of_date='2026-08-28',
                                      window_days=30, enabled=True)
        self.assertEqual(list(out['产品ID']), ['A', 'B'])

    def test_enabled_requires_window(self):
        from net_value_utils import filter_by_nav_freshness
        with self.assertRaises(ValueError):
            filter_by_nav_freshness(self._df(), as_of_date='2026-08-28', enabled=True)

    def test_enabled_requires_as_of_date(self):
        from net_value_utils import filter_by_nav_freshness
        with self.assertRaises(ValueError):
            filter_by_nav_freshness(self._df(), as_of_date=None, window_days=30, enabled=True)

    def test_missing_nav_column_raises(self):
        from net_value_utils import filter_by_nav_freshness
        with self.assertRaises(ValueError):
            filter_by_nav_freshness(pd.DataFrame({'x': [1]}),
                                    as_of_date='2026-08-28', window_days=30, enabled=True)


# ============================================================
# 4. R087 净值新鲜度一致性检查
# ============================================================

class TestR087NavFreshness(unittest.TestCase):

    def setUp(self):
        from confirmation_status import clear_all
        clear_all()

    def tearDown(self):
        from confirmation_status import clear_all
        clear_all()

    def _run(self, df, scope):
        from check_rules.base_rule import CheckContext
        from check_rules.additional_rules import check_nav_freshness_consistency
        return check_nav_freshness_consistency(df, CheckContext(product_scope=scope))

    def test_not_enabled_not_applicable(self):
        df = pd.DataFrame({'最新净值日期': ['2026-01-01']})
        result = self._run(df, {'nav_freshness_enabled': False})
        self.assertTrue(result.passed)
        self.assertTrue(result.summary.get('not_applicable'))

    def test_enabled_stale_row_fails(self):
        df = pd.DataFrame({'最新净值日期': ['2026-08-28', '2026-06-01', None]})
        result = self._run(df, {'nav_freshness_enabled': True,
                                'nav_freshness_window_days': 30,
                                'target_date': '2026-08-28'})
        self.assertFalse(result.passed)
        self.assertEqual(len(result.anomalies), 2)   # 超期 + 空值
        self.assertEqual(result.anomalies[0].rule_id, 'R087')

    def test_enabled_all_fresh_passes(self):
        df = pd.DataFrame({'最新净值日期': ['2026-08-28', '2026-08-01']})
        result = self._run(df, {'nav_freshness_enabled': True,
                                'nav_freshness_window_days': 30,
                                'target_date': '2026-08-28'})
        self.assertTrue(result.passed)

    def test_missing_as_of_not_applicable(self):
        df = pd.DataFrame({'最新净值日期': ['2026-08-28']})
        result = self._run(df, {'nav_freshness_enabled': True,
                                'nav_freshness_window_days': 30})
        self.assertTrue(result.passed)
        self.assertTrue(result.summary.get('not_applicable'))


# ============================================================
# 5. 份额锚定唯一性 / 到期日边界（规范 40.7，v1.2 新增）
# ============================================================

class TestSharedAnchors(unittest.TestCase):

    def test_require_same_sub_id_passes(self):
        from net_value_utils import require_same_sub_id
        self.assertEqual(require_same_sub_id('S1', ['S1', 'S1', None]), 'S1')

    def test_require_same_sub_id_raises(self):
        from net_value_utils import require_same_sub_id
        with self.assertRaises(ValueError):
            require_same_sub_id('S1', ['S1', 'S2'], context='净值表')
        with self.assertRaises(ValueError):
            require_same_sub_id(None, ['S1'])

    def test_split_nav_after_maturity(self):
        from net_value_utils import split_nav_after_maturity
        df = pd.DataFrame({
            '产品ID': ['A', 'B', 'C', 'D'],
            '最新净值日期': ['2023-04-01', '2026-08-31', '2026-08-01', '2026-08-01'],
            '子产品实际结束日期': ['2023-05-01', '2023-01-01', None, '2026-09-01'],
        })
        clean, dirty = split_nav_after_maturity(df)
        self.assertEqual(list(dirty['产品ID']), ['B'])          # 到期后有净值
        self.assertEqual(list(clean['产品ID']), ['A', 'C', 'D'])
        self.assertEqual(len(dirty), 1)

    def test_split_nav_missing_columns(self):
        from net_value_utils import split_nav_after_maturity
        df = pd.DataFrame({'x': [1]})
        clean, dirty = split_nav_after_maturity(df)
        self.assertEqual(len(clean), 1)
        self.assertTrue(dirty.empty)


class TestR088NavBeyondMaturity(unittest.TestCase):

    def _run(self, df):
        from check_rules.base_rule import CheckContext
        from check_rules.additional_rules import check_nav_beyond_maturity
        return check_nav_beyond_maturity(df, CheckContext(product_scope={}))

    def test_nav_after_end_date_fails(self):
        df = pd.DataFrame({
            '最新净值日期': ['2026-08-31', '2026-08-01'],
            '子产品实际结束日期': ['2023-01-01', '2026-12-01'],
        })
        result = self._run(df)
        self.assertFalse(result.passed)
        self.assertEqual(result.anomalies[0].rule_id, 'R088')

    def test_nav_within_maturity_passes(self):
        df = pd.DataFrame({
            '最新净值日期': ['2026-08-01', '2026-08-01'],
            '子产品实际结束日期': [None, '2026-12-01'],
        })
        result = self._run(df)
        self.assertTrue(result.passed)

    def test_missing_columns_not_applicable(self):
        result = self._run(pd.DataFrame({'foo': [1]}))
        self.assertTrue(result.passed)
        self.assertTrue(result.summary.get('not_applicable'))


if __name__ == '__main__':
    unittest.main()
