#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""「产品机构」机构关系口径与条件确认单元测试（v1.0.0）"""

import importlib.util
import os
import sys
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS_DIR = os.path.join(_THIS_DIR, '..', 'scripts')
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

import product_org_scope_utils as scope_utils  # noqa: E402
import product_org_utils as pou  # noqa: E402
import confirmation_checklist as cc  # noqa: E402


class _FakeScopeDb:
    """用于机构关系解析的假数据库。"""

    def __init__(self, current_count=0, subsidiaries=None):
        self.current_count = current_count
        self.subsidiaries = subsidiaries if subsidiaries is not None else []
        self.sqls = []

    def read_data(self, sql, params=None):
        self.sqls.append((sql, params))
        if 'CHAR_LENGTH' in sql:
            return [{'id': 8}]
        if 'org_abbreviation = %s OR org_name = %s' in sql:
            mapping = {'兴业银行': 8, '中信银行': 10, '兴银理财': 493}
            name = (params or ('', ''))[0]
            return [{'id': mapping[name]}] if name in mapping else []
        if 'parent_bank_id IN' in sql:
            return [{'id': sid, 'org_abbreviation': name}
                    for sid, name in self.subsidiaries]
        if 'COUNT(DISTINCT s.sub_id)' in sql:
            return [{'c': self.current_count}]
        return []


class TestTextDetection(unittest.TestCase):

    def test_ambiguous_bank_product(self):
        content = '我想看兴业银行和中信银行的产品收益对比'
        self.assertIsNone(scope_utils.detect_relation_from_content(content))
        self.assertTrue(scope_utils.is_ambiguous_bank_product(content))
        self.assertEqual(scope_utils.extract_bank_names(content), ['兴业银行', '中信银行'])

    def test_explicit_relation(self):
        self.assertEqual(
            scope_utils.detect_relation_from_content('中信银行代销的产品'),
            scope_utils.REL_SALE,
        )
        self.assertEqual(
            scope_utils.detect_relation_from_content('兴银理财发行的产品'),
            scope_utils.REL_ISSUE,
        )
        self.assertEqual(
            scope_utils.detect_relation_from_content('兴业银行托管的产品'),
            scope_utils.REL_CUSTODY,
        )
        self.assertFalse(scope_utils.is_ambiguous_bank_product('中信银行代销的产品'))

    def test_generic_type_not_treated_as_bank_name(self):
        self.assertEqual(scope_utils.extract_bank_names('城商行理财公司的产品'), [])
        self.assertEqual(scope_utils.extract_bank_names('所有银行的产品'), [])


class TestNormalize(unittest.TestCase):

    def test_relation(self):
        self.assertEqual(scope_utils.normalize_relation('①银行发行的产品'), {'issue'})
        self.assertEqual(scope_utils.normalize_relation('②银行代销的产品'), {'sale'})
        self.assertEqual(scope_utils.normalize_relation('③银行托管的产品'), {'custody'})
        self.assertEqual(
            scope_utils.normalize_relation('④发行+代销+托管全部'),
            {'issue', 'sale', 'custody'},
        )

    def test_issuer_scope(self):
        self.assertEqual(scope_utils.normalize_issuer_scope('①看该银行之前发行的产品'), 'history_bank')
        self.assertEqual(scope_utils.normalize_issuer_scope('②看该银行对应理财子公司的产品'), 'subsidiary')
        self.assertEqual(scope_utils.normalize_issuer_scope('③银行历史发行产品 + 理财子公司产品都看'), 'both')
        self.assertEqual(scope_utils.normalize_issuer_scope('④仅看该银行当前存续的发行产品'), 'current_bank')


class TestScopeResolution(unittest.TestCase):

    def test_primary_org_exact_match(self):
        db = _FakeScopeDb()
        self.assertEqual(scope_utils.resolve_primary_org_ids(db, '兴业银行'), [8])
        self.assertEqual(scope_utils.resolve_primary_org_ids(db, '中信银行'), [10])

    def test_scope_issue_subsidiary_multiple_banks(self):
        db = _FakeScopeDb(subsidiaries=[(493, '兴银理财'), (515, '信银理财')])
        scope = scope_utils.resolve_product_org_scope(
            db, None, None, '①银行发行的产品', '②看该银行对应理财子公司的产品',
            '2026-10-31', org_names=['兴业银行', '中信银行'],
        )
        self.assertEqual(scope['primary_org_ids'], [8, 10])
        self.assertEqual(scope['subsidiary_ids'], [493, 515])
        self.assertEqual(scope['issue_org_ids'], [493, 515])
        self.assertFalse(scope['issue_history'])

    def test_scope_sale_and_custody(self):
        db = _FakeScopeDb()
        sale = scope_utils.resolve_product_org_scope(
            db, '兴业银行', None, '②银行代销的产品', '', '2026-10-31')
        self.assertEqual(sale['sale_org_ids'], [8])
        self.assertEqual(sale['issue_org_ids'], [])

        custody = scope_utils.resolve_product_org_scope(
            db, '兴业银行', None, '③银行托管的产品', '', '2026-10-31')
        self.assertEqual(custody['custody_org_ids'], [8])

    def test_issuer_followup_needed(self):
        # 无存续产品 → 需要追问
        self.assertTrue(scope_utils.issuer_scope_followup_needed(
            _FakeScopeDb(current_count=0), '兴业银行', '2026-10-31'))
        # 有存续产品但有理财子公司 → 需要追问
        self.assertTrue(scope_utils.issuer_scope_followup_needed(
            _FakeScopeDb(current_count=10, subsidiaries=[(493, '兴银理财')]),
            '兴业银行', '2026-10-31'))
        # 有存续产品且无理财子公司 → 不需要追问
        self.assertFalse(scope_utils.issuer_scope_followup_needed(
            _FakeScopeDb(current_count=10, subsidiaries=[]),
            '兴业银行', '2026-10-31'))


class TestRoleSql(unittest.TestCase):

    def test_custody_branch_uses_role_12(self):
        scope = {
            'roles': {'custody'}, 'issue_org_ids': [], 'issue_history': False,
            'sale_org_ids': [], 'custody_org_ids': [8],
        }
        where = pou._build_scope_where(scope, '2026-10-31', 'point', None)
        self.assertIn('org_role = 12', where)
        self.assertIn('r.org_id IN (8)', where)

    def test_issue_history_has_no_end_date_filter(self):
        scope = {
            'roles': {'issue'}, 'issue_org_ids': [8], 'issue_history': True,
            'sale_org_ids': [], 'custody_org_ids': [],
        }
        where = pou._build_scope_where(scope, '2026-10-31', 'point', None)
        self.assertNotIn('actual_end_date >', where)

    def test_sale_branch_uses_affiliate_table(self):
        scope = {
            'roles': {'sale'}, 'issue_org_ids': [], 'issue_history': False,
            'sale_org_ids': [8], 'custody_org_ids': [],
        }
        where = pou._build_scope_where(scope, '2026-10-31', 'point', None)
        self.assertIn('lh_dc_wealth_affiliate_agencies', where)
        self.assertIn('a.org_id IN (8)', where)


class TestConditionalApplicability(unittest.TestCase):

    def test_display_item_only_for_sale_or_custody(self):
        self.assertFalse(cc.is_item_applicable(
            '产品机构多机构展示方式', '产品机构确认项',
            {'产品机构关系口径': '①银行发行的产品'}))
        self.assertTrue(cc.is_item_applicable(
            '产品机构多机构展示方式', '产品机构确认项',
            {'产品机构关系口径': '②银行代销的产品'}))
        self.assertTrue(cc.is_item_applicable(
            '产品机构多机构展示方式', '产品机构确认项',
            {'产品机构关系口径': '③银行托管的产品'}))

    def test_issuer_scope_only_for_issue(self):
        self.assertTrue(cc.is_item_applicable(
            '产品机构发行主体口径', '产品机构确认项',
            {'产品机构关系口径': '①银行发行的产品'}))
        self.assertFalse(cc.is_item_applicable(
            '产品机构发行主体口径', '产品机构确认项',
            {'产品机构关系口径': '②银行代销的产品'}))

    def test_items_registered(self):
        names = {i.name for i in cc.get_items_by_topics(['产品机构确认项'])}
        self.assertIn('产品机构关系口径', names)
        self.assertIn('产品机构发行主体口径', names)
        self.assertIn('产品机构多机构展示方式', names)


class TestRequiredInference(unittest.TestCase):

    def test_ambiguous_bank_product_requires_relation(self):
        from confirmation_inference import infer_required_confirmations
        required = infer_required_confirmations({
            '任务分类': '产品机构',
            '任务内容': '我想看兴业银行和中信银行的产品收益对比',
        })
        self.assertIn('产品机构关系口径', required)
        self.assertIn('产品机构发行主体口径', required)

    def test_explicit_sale_does_not_require_issuer_scope(self):
        from confirmation_inference import infer_required_confirmations
        required = infer_required_confirmations({
            '任务分类': '产品机构',
            '任务内容': '中信银行代销的产品',
        })
        self.assertNotIn('产品机构发行主体口径', required)


class _FakeScopeTextDb:
    """resolve_org_scope_text 用的假数据库。"""

    def __init__(self):
        self.all_ids = [1, 2, 3, 486, 1100]
        self.sqls = []

    def read_data(self, sql, params=None):
        import re
        self.sqls.append(sql)
        m = re.search(r'bank_classification IN \(([\d,]+)\)', sql)
        if m:
            return [{'id': int(c)} for c in m.group(1).split(',')]
        if 'org_abbreviation = %s' in sql or 'org_abbreviation LIKE %s' in sql:
            return [{'id': 486}]
        return [{'id': i} for i in self.all_ids]


class TestResolveOrgScopeText(unittest.TestCase):
    """v2.7：机构范围文本解析（空值阻断，不提供默认机构范围）。"""

    def setUp(self):
        self.db = _FakeScopeTextDb()

    def test_空值阻断(self):
        with self.assertRaises(ValueError):
            scope_utils.resolve_org_scope_text(self.db, '')

    def test_全部发行人返回全部机构(self):
        ids, codes, label = scope_utils.resolve_org_scope_text(self.db, '全部发行人（含非理财公司）')
        self.assertEqual(ids, self.db.all_ids)
        self.assertIsNone(codes)
        self.assertIn('全部发行人', label)

    def test_全部理财公司映射1到5(self):
        ids, codes, _ = scope_utils.resolve_org_scope_text(self.db, '全部理财公司')
        self.assertEqual(codes, [1, 2, 3, 4, 5])
        self.assertEqual(ids, [1, 2, 3, 4, 5])

    def test_机构类型国有银行映射6(self):
        ids, codes, _ = scope_utils.resolve_org_scope_text(self.db, '国有银行')
        self.assertEqual(codes, [6])
        self.assertEqual(ids, [6])

    def test_指定org_id列表(self):
        ids, codes, _ = scope_utils.resolve_org_scope_text(self.db, '指定org_id列表：486, 1100')
        self.assertEqual(ids, [486, 1100])
        self.assertIsNone(codes)

    def test_指定机构名称精确匹配(self):
        ids, codes, _ = scope_utils.resolve_org_scope_text(self.db, '指定机构名称：兴银理财')
        self.assertEqual(ids, [486])
        self.assertIsNone(codes)

    def test_无法识别取值阻断(self):
        with self.assertRaises(ValueError):
            scope_utils.resolve_org_scope_text(self.db, '①')


if __name__ == '__main__':
    unittest.main()
