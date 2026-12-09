#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_export_governance_rules - 导出治理类检查规则单元测试（R080~R084）

版本: v1.2
创建日期: 2026-09-10

覆盖范围：
  - 规则注册：check_rules.list_rules() 与 theme_linkage_registry.list_all_rules()
  - R080 导出源表有效数据限制检查（valid=1 源侧检查）
  - R081 导出内容用户确认来源检查（user/default/batch/programmatic）
  - R082 统计日期与统计指标字段序检查
  - R083 在架代销起止日期空值处理检查（规范 40.3）
  - R084 在架证据来源统一门禁一致性检查（规范 40.4 / K3）

运行方式：
  python -m pytest tests/test_export_governance_rules.py -v
"""

import importlib.util
import os
import sys
import unittest

import pandas as pd

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(PROJECT_ROOT, 'scripts')
_KB_PATH_FILE = os.path.join(SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

from scripts.check_rules import list_rules, load_all_rules  # noqa: E402
from scripts.check_rules.base_rule import CheckContext  # noqa: E402
from scripts.check_rules.export_governance_rules import (  # noqa: E402
    check_export_source_valid_limit,
    check_confirmation_source,
    check_date_before_indicator_order,
    check_consignment_null_guard,
    check_in_shelf_source_unified_gate,
)
import theme_linkage_registry as tlr  # noqa: E402
import confirmation_status as cs  # noqa: E402


def _ctx(product_scope=None, source_sqls=None, df=None):
    """构建测试用 CheckContext"""
    return CheckContext(
        product_scope=product_scope or {},
        source_sqls=source_sqls or [],
        df=df if df is not None else pd.DataFrame(),
    )


# ============================================================
# 规则注册
# ============================================================

class TestRuleRegistration(unittest.TestCase):
    """R080/R081/R082 注册与登记验证"""

    def setUp(self):
        load_all_rules()

    def test_rules_registered_in_check_rules(self):
        ids = {r['rule_id'] for r in list_rules()}
        for rid in ('R080', 'R081', 'R082', 'R083', 'R084'):
            self.assertIn(rid, ids, f'{rid} 未在 check_rules 中注册')

    def test_rules_listed_in_theme_linkage_registry(self):
        """已登记（未被 test_no_unmapped_rules 判为未映射）"""
        listed = set(tlr.list_all_rules())
        for rid in ('R080', 'R081', 'R082', 'R083', 'R084'):
            self.assertIn(rid, listed, f'{rid} 未登记到主题联动注册表')

    def test_rule_metadata(self):
        by_id = {r['rule_id']: r for r in list_rules()}
        self.assertEqual(by_id['R080']['category'], 'compliance')
        self.assertEqual(by_id['R081']['category'], 'compliance')
        self.assertEqual(by_id['R082']['category'], 'format')
        self.assertEqual(by_id['R083']['category'], 'compliance')
        for rid in ('R080', 'R081', 'R082', 'R083'):
            self.assertEqual(by_id[rid]['severity'], 'critical')


# ============================================================
# R080 导出源表有效数据限制检查
# ============================================================

class TestR080ValidLimit(unittest.TestCase):

    def test_sql_with_valid_passes(self):
        ctx = _ctx(source_sqls=[
            'SELECT a FROM lh_dc_wealth_sub_product WHERE valid = 1',
        ])
        result = check_export_source_valid_limit(pd.DataFrame(), ctx)
        self.assertTrue(result.passed)
        self.assertEqual(result.summary['missing_valid_tables'], [])
        self.assertFalse(result.is_skipped)

    def test_sql_without_valid_fails(self):
        ctx = _ctx(source_sqls=[
            'SELECT a FROM lh_dc_wealth_sub_product WHERE sub_id = 1',
        ])
        result = check_export_source_valid_limit(pd.DataFrame(), ctx)
        self.assertFalse(result.passed)
        self.assertIn(
            'lh_dc_wealth_sub_product', result.summary['missing_valid_tables'])
        self.assertEqual(result.anomalies[0].anomaly_field,
                         'lh_dc_wealth_sub_product')
        self.assertEqual(result.anomalies[0].expected_value,
                         'SQL 须包含 valid = 1 有效数据限制')

    def test_empty_source_sqls_skipped(self):
        result = check_export_source_valid_limit(pd.DataFrame(), _ctx())
        self.assertTrue(result.passed)
        self.assertTrue(result.is_skipped)
        self.assertTrue(result.summary['not_applicable'])

    def test_source_sqls_from_product_scope(self):
        """回退：context.source_sqls 为空时从 product_scope 读取"""
        ctx = _ctx(product_scope={
            'source_sqls': ['SELECT a FROM lh_dc_wealth_benchmark_summary'],
        })
        result = check_export_source_valid_limit(pd.DataFrame(), ctx)
        self.assertFalse(result.passed)
        self.assertIn(
            'lh_dc_wealth_benchmark_summary',
            result.summary['missing_valid_tables'])


# ============================================================
# R081 导出内容用户确认来源检查
# ============================================================

class TestR081ConfirmationSource(unittest.TestCase):

    def setUp(self):
        cs.clear_all()

    def tearDown(self):
        cs.clear_all()

    def test_all_user_source_passes(self):
        with cs.user_confirmation_context():
            cs.register_active_user_confirmed('确认项A', '值A')
            cs.register_active_user_confirmed('确认项B', '值B')
        result = check_confirmation_source(pd.DataFrame(), _ctx())
        self.assertTrue(result.passed)
        self.assertEqual(result.summary['non_user_items'], [])

    def test_batch_source_fails(self):
        cs.register_batch_confirmed('确认项B', '值B')
        result = check_confirmation_source(pd.DataFrame(), _ctx())
        self.assertFalse(result.passed)
        self.assertIn('确认项B', result.summary['non_user_items'])
        self.assertEqual(result.anomalies[0].original_value, 'batch')

    def test_batch_source_exempted_in_batch_scene(self):
        """批量任务表场景（export_source 含 batch）→ batch 豁免为提示"""
        cs.register_batch_confirmed('确认项B', '值B')
        ctx = _ctx(product_scope={'export_source': 'batch_task_table'})
        result = check_confirmation_source(pd.DataFrame(), ctx)
        self.assertTrue(result.passed)
        self.assertIn('确认项B', result.summary['batch_exempt_items'])

    def test_empty_records_skipped(self):
        result = check_confirmation_source(pd.DataFrame(), _ctx())
        self.assertTrue(result.passed)
        self.assertTrue(result.is_skipped)
        self.assertTrue(result.summary['not_applicable'])


# ============================================================
# R082 统计日期与统计指标字段序检查
# ============================================================

class TestR082ColumnOrder(unittest.TestCase):

    def test_date_before_indicator_passes(self):
        df = pd.DataFrame(columns=['统计日期', '产品ID', '存续规模'])
        ctx = _ctx(product_scope={'task_category': '规模数据'})
        result = check_date_before_indicator_order(df, ctx)
        self.assertTrue(result.passed)
        self.assertEqual(result.summary['violation_count'], 0)

    def test_indicator_before_date_fails(self):
        df = pd.DataFrame(columns=['产品ID', '存续规模', '统计日期'])
        ctx = _ctx(product_scope={'task_category': '规模数据'})
        result = check_date_before_indicator_order(df, ctx)
        self.assertFalse(result.passed)
        self.assertEqual(result.anomalies[0].anomaly_field, '存续规模')
        self.assertEqual(result.summary['violation_count'], 1)

    def test_not_applicable_category_skipped(self):
        df = pd.DataFrame(columns=['产品ID', '存续规模', '统计日期'])
        ctx = _ctx(product_scope={'task_category': '基础信息'})
        result = check_date_before_indicator_order(df, ctx)
        self.assertTrue(result.passed)
        self.assertTrue(result.is_skipped)

    def test_export_source_hint_applicable(self):
        """task_category 为空时按 export_source 子串兜底匹配"""
        df = pd.DataFrame(columns=['统计日期', '产品ID', '存续规模'])
        ctx = _ctx(product_scope={'export_source': 'balance_export'})
        result = check_date_before_indicator_order(df, ctx)
        self.assertFalse(result.is_skipped)

    def test_boolean_flag_columns_not_indicators(self):
        """v1.4：以「是否」开头的布尔标记列不判为统计指标列（R082 误报修复）"""
        df = pd.DataFrame(columns=[
            '产品ID', '是否为新增份额', '是否初始份额', '是否多份额',
            '收益率统计日期', '近1月年化收益率（%）',
        ])
        ctx = _ctx(product_scope={'task_category': '指标计算'})
        result = check_date_before_indicator_order(df, ctx)
        self.assertTrue(result.passed)
        self.assertEqual(result.summary['violation_count'], 0)

    def test_flag_then_date_then_indicator_passes(self):
        """布尔标记列在统计日期之前（基础信息区）不再误报"""
        df = pd.DataFrame(columns=[
            '是否为新增份额', '是否初始份额', '是否多份额',
            '收益率统计日期', '近1月年化收益率（%）',
        ])
        ctx = _ctx(product_scope={'task_category': '指标计算'})
        result = check_date_before_indicator_order(df, ctx)
        self.assertTrue(result.passed)
        self.assertEqual(result.summary['violation_count'], 0)


# ============================================================
# R083 在架代销起止日期空值处理检查
# ============================================================

class TestR083ConsignmentNullGuard(unittest.TestCase):

    def test_unprotected_start_date_fails(self):
        """只写 start <= 日期 而无 IS NULL → 异常（K1 根因）"""
        ctx = _ctx(source_sqls=[
            "SELECT a.sub_id FROM lh_dc_wealth_affiliate_agencies a "
            "WHERE a.consignment_start_date <= '2026-08-28' AND a.valid = 1",
        ])
        result = check_consignment_null_guard(pd.DataFrame(), ctx)
        self.assertFalse(result.passed)
        self.assertIn('consignment_start_date', result.summary['unguarded_fields'])
        self.assertEqual(result.anomalies[0].anomaly_field, 'consignment_start_date')
        self.assertEqual(result.anomalies[0].rule_id, 'R083')

    def test_protected_condition_passes(self):
        """带 IS NULL 保护 → 通过"""
        ctx = _ctx(source_sqls=[
            "SELECT a.sub_id FROM lh_dc_wealth_affiliate_agencies a "
            "WHERE (a.consignment_start_date IS NULL OR a.consignment_start_date <= '2026-08-28') "
            "AND (a.consignment_end_date IS NULL OR a.consignment_end_date >= '2026-08-28') "
            "AND a.valid = 1",
        ])
        result = check_consignment_null_guard(pd.DataFrame(), ctx)
        self.assertTrue(result.passed)
        self.assertEqual(result.summary['unguarded_fields'], [])
        self.assertFalse(result.is_skipped)

    def test_unprotected_end_date_fails(self):
        """仅 end 比较无 IS NULL → 异常"""
        ctx = _ctx(source_sqls=[
            "SELECT a.sub_id FROM lh_dc_wealth_affiliate_agencies a "
            "WHERE a.consignment_end_date >= '2026-08-28' AND a.valid = 1",
        ])
        result = check_consignment_null_guard(pd.DataFrame(), ctx)
        self.assertFalse(result.passed)
        self.assertIn('consignment_end_date', result.summary['unguarded_fields'])

    def test_select_only_passes(self):
        """仅 SELECT 透传起止日期（无比较）→ 通过"""
        ctx = _ctx(source_sqls=[
            "SELECT a.sub_id, a.consignment_start_date, a.consignment_end_date "
            "FROM lh_dc_wealth_affiliate_agencies a WHERE a.valid = 1",
        ])
        result = check_consignment_null_guard(pd.DataFrame(), ctx)
        self.assertTrue(result.passed)
        self.assertFalse(result.is_skipped)

    def test_no_affiliate_table_skipped(self):
        """SQL 不涉及代销表 → 不适用"""
        ctx = _ctx(source_sqls=[
            "SELECT a.sub_id FROM lh_dc_wealth_sub_product a WHERE a.valid = 1",
        ])
        result = check_consignment_null_guard(pd.DataFrame(), ctx)
        self.assertTrue(result.passed)
        self.assertTrue(result.is_skipped)
        self.assertTrue(result.summary['not_applicable'])

    def test_empty_source_sqls_skipped(self):
        result = check_consignment_null_guard(pd.DataFrame(), _ctx())
        self.assertTrue(result.passed)
        self.assertTrue(result.is_skipped)
        self.assertTrue(result.summary['not_applicable'])

    def test_source_sqls_from_product_scope(self):
        """回退：从 product_scope 读取"""
        ctx = _ctx(product_scope={
            'source_sqls': [
                "SELECT a.sub_id FROM lh_dc_wealth_affiliate_agencies a "
                "WHERE a.consignment_start_date < '2026-08-28'",
            ],
        })
        result = check_consignment_null_guard(pd.DataFrame(), ctx)
        self.assertFalse(result.passed)


# ============================================================
# R084 在架证据来源统一门禁一致性检查（规范 40.4 / K3）
# ============================================================

_IN_SHELF_SQL = (
    "SELECT a.sub_id FROM lh_dc_wealth_affiliate_agencies a "
    "WHERE (a.consignment_start_date IS NULL OR a.consignment_start_date <= '2026-08-28') "
    "AND (a.consignment_end_date IS NULL OR a.consignment_end_date >= '2026-08-28') "
    "AND a.valid = 1"
)


class TestR084InShelfSourceUnifiedGate(unittest.TestCase):
    """K3：在架判定必须经过「在架证据来源」统一确认门禁"""

    def setUp(self):
        cs.clear_all()

    def tearDown(self):
        cs.clear_all()

    def test_no_in_shelf_sql_skipped(self):
        """SQL 未对代销表做在架/时点筛选 → 不适用"""
        ctx = _ctx(source_sqls=[
            "SELECT a.sub_id FROM lh_dc_wealth_sub_product a WHERE a.valid = 1",
        ])
        result = check_in_shelf_source_unified_gate(pd.DataFrame(), ctx)
        self.assertTrue(result.passed)
        self.assertTrue(result.is_skipped)
        self.assertTrue(result.summary['not_applicable'])

    def test_missing_confirmation_fails(self):
        """有在架筛选 SQL 但未登记「在架证据来源」→ 异常（K3 根因）"""
        ctx = _ctx(source_sqls=[_IN_SHELF_SQL])
        result = check_in_shelf_source_unified_gate(pd.DataFrame(), ctx)
        self.assertFalse(result.passed)
        self.assertEqual(result.anomalies[0].rule_id, 'R084')
        self.assertIn('统一确认门禁', result.anomalies[0].anomaly_reason)

    def test_batch_confirmation_fails(self):
        """仅 batch 预置（非 user）→ 异常（门禁只认 source=user）"""
        from purchase_utils import CONFIRM_ITEM_ON_SHELF_SOURCE
        cs.register_confirmed_with_value(CONFIRM_ITEM_ON_SHELF_SOURCE, '代销表', source='batch')
        ctx = _ctx(source_sqls=[_IN_SHELF_SQL])
        result = check_in_shelf_source_unified_gate(pd.DataFrame(), ctx)
        self.assertFalse(result.passed)
        self.assertEqual(result.anomalies[0].original_value, 'batch')

    def test_user_confirmed_consignment_passes(self):
        """用户主动确认代销表 → 通过"""
        from purchase_utils import CONFIRM_ITEM_ON_SHELF_SOURCE
        with cs.user_confirmation_context():
            cs.register_active_user_confirmed(CONFIRM_ITEM_ON_SHELF_SOURCE, '代销表')
        ctx = _ctx(source_sqls=[_IN_SHELF_SQL])
        result = check_in_shelf_source_unified_gate(pd.DataFrame(), ctx)
        self.assertTrue(result.passed)
        self.assertEqual(result.summary['confirmed_source'], 'user')

    def test_user_confirmed_invalid_value_fails(self):
        """用户确认但取值非法 → 异常"""
        from purchase_utils import CONFIRM_ITEM_ON_SHELF_SOURCE
        with cs.user_confirmation_context():
            cs.register_active_user_confirmed(CONFIRM_ITEM_ON_SHELF_SOURCE, '未知来源')
        ctx = _ctx(source_sqls=[_IN_SHELF_SQL])
        result = check_in_shelf_source_unified_gate(pd.DataFrame(), ctx)
        self.assertFalse(result.passed)
        self.assertIn('无法识别', result.anomalies[0].anomaly_reason)


if __name__ == '__main__':
    unittest.main()
