#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_query_engine - query_engine 单元测试

版本: v1.0
创建日期: 2026-07-03
最后更新: 2026-07-03
修订历史:
  v1.0 (2026-07-03): 初始版本（测试核心函数）

运行：
    cd career/职业经验/数据库架构/智评理财数据库/
    python -m tests.test_query_engine

    或

    python tests/test_query_engine.py
"""

import importlib.util
import os
import sys
import unittest

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts')
_KB_PATH_FILE = os.path.join(SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

import query_engine as qe
import es_client


class TestFilterAllowedFields(unittest.TestCase):
    """测试 filter_allowed_fields 字段过滤功能"""

    def setUp(self):
        self.user_fields = ['产品名称', '年化收益率', '风险等级']

    def test_filter_fee_when_not_requested(self):
        """测试：未要求费率时，过滤掉所有费率字段"""
        fields = ['产品名称', 'subscriptionFee', 'feeRate1', 'feeMethod1', '年化收益率']
        result = qe.filter_allowed_fields(fields, user_requested_fee=False)
        self.assertIn('产品名称', result)
        self.assertIn('年化收益率', result)
        self.assertNotIn('subscriptionFee', result)
        self.assertNotIn('feeRate1', result)
        self.assertNotIn('feeMethod1', result)

    def test_keep_fee_when_requested(self):
        """测试：要求费率时，保留费率字段"""
        fields = ['产品名称', 'subscriptionFee', 'feeRate1', '年化收益率']
        result = qe.filter_allowed_fields(fields, user_requested_fee=True)
        self.assertIn('产品名称', result)
        self.assertIn('subscriptionFee', result)
        self.assertIn('feeRate1', result)
        self.assertIn('年化收益率', result)


class TestNormalizeEsToMysqlUnit(unittest.TestCase):
    """测试 normalize_es_to_mysql_unit 单位归一化"""

    def test_percent_conversion(self):
        """测试：百分比字段 / 100"""
        # ES 中年化收益率是 5.25 (5.25%)，归一化后是 0.0525
        self.assertAlmostEqual(qe.normalize_es_to_mysql_unit(5.25, 'annualizedReturn'), 0.0525)
        self.assertAlmostEqual(qe.normalize_es_to_mysql_unit(15.0, 'subscriptionFee'), 0.15)

    def test_non_percent_passthrough(self):
        """测试：非百分比字段不变"""
        self.assertEqual(qe.normalize_es_to_mysql_unit(1000, 'productName'), 1000)
        self.assertEqual(qe.normalize_es_to_mysql_unit(None, 'annualizedReturn'), None)
        self.assertEqual(qe.normalize_es_to_mysql_unit('', 'annualizedReturn'), '')


class TestEsFieldMapping(unittest.TestCase):
    """测试 ES 字段反向映射"""

    def test_en_to_cn(self):
        """测试：英文 -> 中文"""
        self.assertEqual(es_client.en_to_cn('productName'), '产品名称')
        self.assertEqual(es_client.en_to_cn('annualizedReturn'), '年化收益率')

    def test_cn_to_en(self):
        """测试：中文 -> 英文"""
        self.assertEqual(es_client.cn_to_en('产品名称'), 'productName')
        self.assertEqual(es_client.cn_to_en('年化收益率'), 'annualizedReturn')

    def test_unknown_field(self):
        """测试：未知字段返回原值"""
        self.assertEqual(es_client.en_to_cn('unknownField'), 'unknownField')
        self.assertEqual(es_client.cn_to_en('未知字段'), '未知字段')

    def test_all_field_maps(self):
        """测试：ALL_FIELD_MAPS 包含所有 mapping 常量"""
        self.assertEqual(len(es_client.ALL_FIELD_MAPS), 7)
        self.assertIn('MANUAL_MAP', es_client.ALL_FIELD_MAPS)
        self.assertIn('METRIC_MAP', es_client.ALL_FIELD_MAPS)


class TestFeeRelatedCn(unittest.TestCase):
    """测试 FEE_RELATED_CN 黑名单"""

    def test_blacklist_size(self):
        """测试：黑名单至少 50 个字段（v3.0 扩充后）"""
        self.assertGreaterEqual(len(qe.FEE_RELATED_CN), 50)

    def test_basic_fee_fields(self):
        """测试：基本费率字段都在黑名单中"""
        # v2.1.26 修复：费率日期为业务对外字段（不允许过滤），已从 FEE_RELATED_CN 移除
        basic_fee = ['销售费', '托管费', '申购费', '赎回费']
        for f in basic_fee:
            self.assertIn(f, qe.FEE_RELATED_CN)

    def test_fee_date_excluded_from_blacklist(self):
        """测试：费率日期不在黑名单中（v2.1.26 修复，业务对外字段）"""
        self.assertNotIn('费率日期', qe.FEE_RELATED_CN)

    def test_es_fee_fields(self):
        """测试：ES 英文字段都在黑名单中"""
        es_fee = ['subscriptionFee', 'feeRate1', 'feeMethod1']
        for f in es_fee:
            self.assertIn(f, qe.FEE_RELATED_CN)


class TestDefaultBasicFieldsCn(unittest.TestCase):
    """测试 DEFAULT_BASIC_FIELDS_CN 默认字段"""

    def test_default_size(self):
        """测试：默认 21 个字段（v4.5 新增实际募集情况说明）"""
        self.assertEqual(len(qe.DEFAULT_BASIC_FIELDS_CN), 21)

    def test_required_fields(self):
        """测试：核心字段都在默认列表中"""
        required = ['子产品ID', '产品ID', '子产品名称', '母产品名称', '登记编码']
        for f in required:
            self.assertIn(f, qe.DEFAULT_BASIC_FIELDS_CN)


class TestQueryEngineFunctions(unittest.TestCase):
    """测试 query_engine 关键函数存在性"""

    def test_main_functions_exist(self):
        """测试：关键函数都存在"""
        functions = [
            'filter_allowed_fields',
            'normalize_es_to_mysql_unit',
            'mysql_query_basic_info',
            'es_query_with_id_fallback',
            'es_query_all_categories',
            'build_summary_table',
            'export_unified_excel',
            'en_to_cn_back',  # 向后兼容
        ]
        for fn in functions:
            self.assertTrue(hasattr(qe, fn), f'query_engine.{fn} 不存在')


if __name__ == '__main__':
    print('=' * 60)
    print('智评理财数据库 query_engine 单元测试')
    print('=' * 60)
    unittest.main(verbosity=2)
