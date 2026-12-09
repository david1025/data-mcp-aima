#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_c095_source_table_whitelist - 规范 48 表白名单契约测试

版本: v1.0
创建日期: 2026-09-16

冻结 2026-09-16 新增能力：
  1. `scripts/table_whitelist.py`：以《1、数据库介绍/MySQL_表清单.md》正文分组为唯一数据源；
     年份分表按具体年份展开判定；系统库（information_schema 等）豁免；CTE 名剔除。
  2. `scripts/mydb_module.py::_guard_sql`：全部 SQL 执行入口前置阻断（含 read_data 不被吞异常）。
  3. 检查规则 R095 导出源表表白名单合规检查（critical，规范 48）。

反例（本能力的由来）：按表名相似度误取库内中间表 `middle_latest_max_drawdown`
（不在表清单内），正确表为 `lh_dc_wealth_max_drawdown_{年份}`。

运行方式：
  python -m pytest tests/test_c095_source_table_whitelist.py -v
"""

import importlib.util
import os
import re
import sys
import unittest

import pandas as pd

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

import table_whitelist as tw  # noqa: E402
import mydb_module  # noqa: E402
from scripts.check_rules import list_rules, load_all_rules  # noqa: E402
from scripts.check_rules.base_rule import CheckContext  # noqa: E402
from scripts.check_rules.export_governance_rules import (  # noqa: E402
    check_source_table_whitelist,
)
import theme_linkage_registry as tlr  # noqa: E402

MANIFEST = os.path.join(PROJECT_ROOT, '1、数据库介绍', 'MySQL_表清单.md')
# 表清单正文分组行（`| `表名` | 中文表名 | 主键 |`）
_ROW_RE = re.compile(r'^\|\s*`([^`]+)`\s*\|')


def _manifest_rows():
    with open(MANIFEST, 'r', encoding='utf-8') as fh:
        text = fh.read()
    start = text.find('## 📋 表清单（按数据库分组）')
    end = text.find('## 🔍 表名命名规范')
    body = text[start:end]
    return [m.group(1) for m in (_ROW_RE.match(l.strip()) for l in body.splitlines()) if m]


def _ctx(product_scope=None, source_sqls=None):
    return CheckContext(
        product_scope=product_scope or {},
        source_sqls=source_sqls or [],
        df=pd.DataFrame(),
    )


def _dummy_db():
    return mydb_module.CMyDb(data_dict={
        'host': '127.0.0.1', 'port': 3306, 'user': 'u', 'passwd': 'p',
        'db': 'x', 'charset': 'utf8mb4',
    })


# ============================================================
# 1. 白名单数据源与解析
# ============================================================

class TestWhitelistSource(unittest.TestCase):

    def setUp(self):
        tw.reset_cache()

    def test_manifest_loaded(self):
        info = tw.get_whitelist_info()
        self.assertTrue(info['loaded'], '表清单未成功解析')
        self.assertEqual(os.path.abspath(info['manifest_path']),
                         os.path.abspath(MANIFEST))

    def test_rows_match_manifest(self):
        """运行时解析行数与《MySQL_表清单.md》正文分组行数一致（防漂移）"""
        info = tw.get_whitelist_info()
        self.assertEqual(info['rows_parsed'], len(_manifest_rows()))
        self.assertEqual(info['rows_parsed'],
                         info['literal_count'] + info['year_split_count'])

    def test_known_table_allowed(self):
        for name in ('lh_dc_wealth_product', 'lh_dc_wealth_sub_product',
                     'lh_dc_wealth_purchase', 'lh_dc_wealth_max_drawdown_2019-2027'):
            self.assertTrue(tw.is_allowed_table(name), f'{name} 应允许')

    def test_year_split_expansion(self):
        """年份分表按具体年份展开：区间内的年份表允许，区间外禁止"""
        self.assertTrue(tw.is_allowed_table('lh_dc_wealth_max_drawdown_2026'))
        self.assertTrue(tw.is_allowed_table('lh_dc_wealth_max_drawdown_2019'))
        self.assertFalse(tw.is_allowed_table('lh_dc_wealth_max_drawdown_2035'))

    def test_case_and_schema_normalized(self):
        self.assertTrue(tw.is_allowed_table('LH_DC_WEALTH_PRODUCT'))
        self.assertTrue(tw.is_allowed_table('lh_dc_wealth_investment.lh_dc_wealth_product'))

    def test_middle_table_forbidden(self):
        """反例冻结：库内中间表不在白名单内"""
        self.assertFalse(tw.is_allowed_table('middle_latest_max_drawdown'))
        self.assertFalse(tw.is_allowed_table('lc_product'))
        self.assertFalse(tw.is_allowed_table('bs_task'))


# ============================================================
# 2. SQL 表名提取
# ============================================================

class TestExtractTables(unittest.TestCase):

    def test_from_join(self):
        sql = ('SELECT a.* FROM lh_dc_wealth_sub_product a '
               'JOIN lh_dc_wealth_purchase b ON a.sub_id = b.sub_id')
        self.assertEqual(tw.extract_tables(sql),
                         ['lh_dc_wealth_sub_product', 'lh_dc_wealth_purchase'])

    def test_dedup_and_order(self):
        sql = 'SELECT * FROM lh_dc_wealth_product UNION SELECT * FROM lh_dc_wealth_product'
        self.assertEqual(tw.extract_tables(sql), ['lh_dc_wealth_product'])

    def test_system_schema_exempt(self):
        self.assertEqual(tw.extract_tables('SELECT table_name FROM information_schema.tables'), [])

    def test_cte_name_excluded(self):
        sql = ('WITH t AS (SELECT sub_id FROM lh_dc_wealth_product) SELECT * FROM t')
        self.assertEqual(tw.extract_tables(sql), ['lh_dc_wealth_product'])

    def test_fstring_placeholder_ignored(self):
        self.assertEqual(tw.extract_tables("SELECT * FROM {table_name} t"), [])

    def test_schema_qualified_middle_table_kept(self):
        self.assertEqual(tw.extract_tables('SELECT * FROM apidata2.middle_latest_max_drawdown'),
                         ['middle_latest_max_drawdown'])


# ============================================================
# 3. 校验与放行口径
# ============================================================

class TestAssertAndOverride(unittest.TestCase):

    def setUp(self):
        tw.clear_allowed_override()

    def tearDown(self):
        tw.clear_allowed_override()

    def test_assert_blocks_out_of_scope(self):
        with self.assertRaises(tw.OutOfScopeTableError) as cm:
            tw.assert_sql_allowed('SELECT * FROM middle_latest_max_drawdown')
        self.assertIn('middle_latest_max_drawdown', cm.exception.tables)

    def test_assert_passes_whitelisted(self):
        self.assertTrue(tw.assert_sql_allowed(
            'SELECT * FROM lh_dc_wealth_max_drawdown_2026 WHERE valid = 1'))

    def test_override_release_and_clear(self):
        tw.assert_sql_allowed('SELECT * FROM middle_latest_max_drawdown',
                              allow=['middle_latest_max_drawdown'])
        with self.assertRaises(tw.OutOfScopeTableError):
            tw.assert_sql_allowed('SELECT * FROM middle_latest_max_drawdown')
        tw.set_allowed_override(['middle_latest_max_drawdown'])
        tw.assert_sql_allowed('SELECT * FROM middle_latest_max_drawdown')
        tw.clear_allowed_override()
        with self.assertRaises(tw.OutOfScopeTableError):
            tw.assert_sql_allowed('SELECT * FROM middle_latest_max_drawdown')

    def test_find_out_of_scope(self):
        sqls = ['SELECT * FROM lh_dc_wealth_product',
                'SELECT * FROM middle_latest_max_drawdown']
        self.assertEqual(tw.find_out_of_scope_tables(sqls), ['middle_latest_max_drawdown'])


# ============================================================
# 4. mydb_module 运行时护栏
# ============================================================

class TestRuntimeGuard(unittest.TestCase):

    def setUp(self):
        tw.clear_allowed_override()
        tw.set_enforcement(True)
        self.db = _dummy_db()

    def tearDown(self):
        tw.clear_allowed_override()
        tw.set_enforcement(True)

    def test_execute_blocks_out_of_scope(self):
        with self.assertRaises(tw.OutOfScopeTableError):
            self.db.execute('SELECT * FROM middle_latest_max_drawdown')

    def test_read_data_blocks_and_does_not_swallow(self):
        """read_data 原先吞异常，护栏须在 try 之前生效"""
        with self.assertRaises(tw.OutOfScopeTableError):
            self.db.read_data('SELECT * FROM middle_latest_max_drawdown')

    def test_execute_query_blocks_out_of_scope(self):
        with self.assertRaises(tw.OutOfScopeTableError):
            self.db.execute_query('SELECT * FROM middle_latest_max_drawdown', [])

    def test_whitelisted_sql_passes_guard(self):
        """白名单内 SQL 不被护栏拦截（无连接时表现为连接层异常）"""
        with self.assertRaises(Exception) as cm:
            self.db.execute('SELECT * FROM lh_dc_wealth_max_drawdown_2026 LIMIT 0')
        self.assertNotIsInstance(cm.exception, tw.OutOfScopeTableError)

    def test_enforcement_switch(self):
        tw.set_enforcement(False, reason='unit-test')
        try:
            self.assertFalse(tw.is_enforcement_enabled())
        finally:
            tw.set_enforcement(True)
        self.assertTrue(tw.is_enforcement_enabled())


# ============================================================
# 5. 检查规则 R095
# ============================================================

class TestR095Rule(unittest.TestCase):

    def setUp(self):
        load_all_rules()
        tw.clear_allowed_override()

    def tearDown(self):
        tw.clear_allowed_override()

    def test_registered(self):
        ids = {r['rule_id'] for r in list_rules()}
        self.assertIn('R095', ids)
        self.assertIn('R095', set(tlr.list_all_rules()))
        by_id = {r['rule_id']: r for r in list_rules()}
        self.assertEqual(by_id['R095']['category'], 'compliance')
        self.assertEqual(by_id['R095']['severity'], 'critical')

    def test_skipped_without_sql(self):
        result = check_source_table_whitelist(pd.DataFrame(), _ctx())
        self.assertTrue(result.passed)
        self.assertTrue(result.is_skipped)
        self.assertTrue(result.summary.get('not_applicable'))

    def test_pass_when_all_whitelisted(self):
        ctx = _ctx(source_sqls=[
            'SELECT a FROM lh_dc_wealth_sub_product WHERE valid = 1',
            'SELECT b FROM lh_dc_wealth_max_drawdown_2026 WHERE valid = 1',
        ])
        result = check_source_table_whitelist(pd.DataFrame(), ctx)
        self.assertTrue(result.passed)
        self.assertEqual(result.summary['out_of_scope_tables'], [])

    def test_fail_on_middle_table(self):
        """反例冻结：中间表命中即 critical 异常"""
        ctx = _ctx(source_sqls=['SELECT * FROM middle_latest_max_drawdown'])
        result = check_source_table_whitelist(pd.DataFrame(), ctx)
        self.assertFalse(result.passed)
        self.assertEqual(result.summary['out_of_scope_tables'],
                         ['middle_latest_max_drawdown'])
        self.assertEqual(result.anomalies[0].rule_id, 'R095')
        self.assertEqual(result.anomalies[0].severity, 'critical')

    def test_approved_out_of_scope_exempt(self):
        ctx = _ctx(
            product_scope={'approved_out_of_scope_tables': ['middle_latest_max_drawdown']},
            source_sqls=['SELECT * FROM middle_latest_max_drawdown'],
        )
        result = check_source_table_whitelist(pd.DataFrame(), ctx)
        self.assertTrue(result.passed)
        self.assertEqual(result.summary['approved_out_of_scope_tables'],
                         ['middle_latest_max_drawdown'])

    def test_summary_reports_manifest(self):
        ctx = _ctx(source_sqls=['SELECT a FROM lh_dc_wealth_product WHERE valid = 1'])
        result = check_source_table_whitelist(pd.DataFrame(), ctx)
        self.assertEqual(os.path.abspath(result.summary['whitelist_manifest']),
                         os.path.abspath(MANIFEST))


if __name__ == '__main__':
    unittest.main()
