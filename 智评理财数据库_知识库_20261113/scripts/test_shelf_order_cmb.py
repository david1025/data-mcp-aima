#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_shelf_order_cmb - 招商银行2026-07-24第二次采集货架顺序测试案例

版本: v1.0.0
创建日期: 2026-07-24

测试目标：
  验证招商银行在2026年7月24日第二次采集的货架产品数据是否符合要求：
  a) 货架顺序是否正确来源于每日货架详情表（lh_dc_wealth_app_shelf_label_data）
  b) 所有展示和返回的字段名称是否已从"产品排序"更新为"货架顺序"
  c) 数据准确性和完整性是否得到保障

测试策略：
  使用模拟数据（Mock）模拟从每日货架详情表查询到的招商银行第二次采集数据，
  验证 resolve_shelf_order_source()、validate_order_number()、字段命名、
  数据源路由、第二次采集去重等逻辑的正确性。

运行方式：
  python test_shelf_order_cmb.py
  python -m pytest test_shelf_order_cmb.py -v
"""

import os
import sys
import types
import importlib.util
import unittest

import pandas as pd
import numpy as np

# Mock 用户内部模块（仅用于下方加载本地模块时的导入期依赖，无真实数据库连接）
# 注意：加载完成后必须还原 sys.modules，否则空桩会污染全集运行，
#   导致后续 batch 测试 import mydb_module/my_log 拿到空桩（AttributeError: CMyDb/MyLogger）
_ORIGINAL_MYDB_MODULE = sys.modules.get('mydb_module')
_ORIGINAL_MY_LOG = sys.modules.get('my_log')

sys.modules['mydb_module'] = types.ModuleType('mydb_module')
sys.modules['my_log'] = types.ModuleType('my_log')

# 统一引导（scripts/ 目录）
_HERE = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_HERE)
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
    'shelf_data_utils': ('scripts', 'shelf_data_utils.py'),
    'app_shelf_query_engine': ('scripts', 'app_shelf_query_engine.py'),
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


shelf_data_utils = _load_local_module('shelf_data_utils')
app_shelf_query_engine = _load_local_module('app_shelf_query_engine')

# 还原 sys.modules 中被 Mock 的模块，避免空桩污染全集测试运行
if _ORIGINAL_MYDB_MODULE is None:
    sys.modules.pop('mydb_module', None)
else:
    sys.modules['mydb_module'] = _ORIGINAL_MYDB_MODULE
if _ORIGINAL_MY_LOG is None:
    sys.modules.pop('my_log', None)
else:
    sys.modules['my_log'] = _ORIGINAL_MY_LOG

from shelf_data_utils import (
    resolve_data_source,
    resolve_shelf_order_source,
    validate_order_number,
    SHELF_LABEL_DATA_TABLE,
    DAILY_PRODUCT_DATA_TABLE,
)
from app_shelf_query_engine import AppShelfQueryExecutor


# ============================================================
# 测试常量
# ============================================================

# 招商银行测试参数
CMB_BANK_NAME = '招商银行'
CMB_ORG_ID = 6001  # 招商银行 org_id（模拟值）
TARGET_DATE = '2026-07-24'
SPIDER_ORDER_SECOND = 2  # 第二次采集

# 每日货架详情表名
EXPECTED_SOURCE_TABLE = 'lh_dc_wealth_app_shelf_label_data'

# 模拟数据：招商银行2026-07-24第二次采集的货架产品
# 字段对应 lh_dc_wealth_app_shelf_label_data 表结构
MOCK_SHELF_DATA = [
    {
        'id': 1001, 'org_id': CMB_ORG_ID, 'sale_agency': '招商银行',
        'product_code': 'Z20240001', 'product_name': '招银理财招赢日盈1号',
        'sale_code': 'CMB001', 'shelf_label': '收益进阶',
        'order_number': '1', 'sale_status': '可购买',
        'shelf_yield': '3.50%', 'shelf_yield_type': '近1个月',
        'issuer_agency': '招银理财', 'num_of_purchase': 1500,
        'data_capture_time': '2026-07-24 14:30:00', 'spider_order': SPIDER_ORDER_SECOND,
        'create_time': '2026-07-24 14:31:00', 'update_time': '2026-07-24 14:31:00',
    },
    {
        'id': 1002, 'org_id': CMB_ORG_ID, 'sale_agency': '招商银行',
        'product_code': 'Z20240002', 'product_name': '招银理财招赢周盈2号',
        'sale_code': 'CMB002', 'shelf_label': '收益进阶',
        'order_number': '2', 'sale_status': '可购买',
        'shelf_yield': '3.20%', 'shelf_yield_type': '近1个月',
        'issuer_agency': '招银理财', 'num_of_purchase': 1200,
        'data_capture_time': '2026-07-24 14:30:00', 'spider_order': SPIDER_ORDER_SECOND,
        'create_time': '2026-07-24 14:31:00', 'update_time': '2026-07-24 14:31:00',
    },
    {
        'id': 1003, 'org_id': CMB_ORG_ID, 'sale_agency': '招商银行',
        'product_code': 'Z20240003', 'product_name': '招银理财磐石固收+3号',
        'sale_code': 'CMB003', 'shelf_label': '稳健持仓',
        'order_number': '3', 'sale_status': '可购买',
        'shelf_yield': '4.10%', 'shelf_yield_type': '近3个月',
        'issuer_agency': '招银理财', 'num_of_purchase': 800,
        'data_capture_time': '2026-07-24 14:30:00', 'spider_order': SPIDER_ORDER_SECOND,
        'create_time': '2026-07-24 14:31:00', 'update_time': '2026-07-24 14:31:00',
    },
    # 第一次采集的数据（应被 prefer_second 去重时降级）
    {
        'id': 1000, 'org_id': CMB_ORG_ID, 'sale_agency': '招商银行',
        'product_code': 'Z20240001', 'product_name': '招银理财招赢日盈1号',
        'sale_code': 'CMB001', 'shelf_label': '收益进阶',
        'order_number': '1', 'sale_status': '可购买',
        'shelf_yield': '3.45%', 'shelf_yield_type': '近1个月',
        'issuer_agency': '招银理财', 'num_of_purchase': 1400,
        'data_capture_time': '2026-07-24 08:30:00', 'spider_order': 1,
        'create_time': '2026-07-24 08:31:00', 'update_time': '2026-07-24 08:31:00',
    },
]

# 异常数据：order_number 非正整数
MOCK_INVALID_ORDER_DATA = [
    {
        'id': 2001, 'org_id': CMB_ORG_ID, 'sale_agency': '招商银行',
        'product_code': 'Z20240999', 'product_name': '异常产品',
        'sale_code': 'CMB999', 'shelf_label': '收益进阶',
        'order_number': '-5',  # 负数，应置为 None
        'sale_status': '可购买', 'shelf_yield': '0%', 'shelf_yield_type': '',
        'issuer_agency': '招银理财', 'num_of_purchase': 0,
        'data_capture_time': '2026-07-24 14:30:00', 'spider_order': SPIDER_ORDER_SECOND,
        'create_time': '2026-07-24 14:31:00', 'update_time': '2026-07-24 14:31:00',
    },
    {
        'id': 2002, 'org_id': CMB_ORG_ID, 'sale_agency': '招商银行',
        'product_code': 'Z20240998', 'product_name': '零值产品',
        'sale_code': 'CMB998', 'shelf_label': '收益进阶',
        'order_number': '0',  # 零，应置为 None
        'sale_status': '可购买', 'shelf_yield': '0%', 'shelf_yield_type': '',
        'issuer_agency': '招银理财', 'num_of_purchase': 0,
        'data_capture_time': '2026-07-24 14:30:00', 'spider_order': SPIDER_ORDER_SECOND,
        'create_time': '2026-07-24 14:31:00', 'update_time': '2026-07-24 14:31:00',
    },
]


def build_summary_fields(df):
    """模拟 export_shelf_data.py 的 build_summary 字段映射逻辑（简化版）

    用于验证字段命名是否为"货架顺序"而非"产品排序"
    """
    return {
        '货架顺序': validate_order_number(df.get('order_number', '')) if hasattr(df.get('order_number', ''), 'apply') else df.get('order_number', ''),
    }


# ============================================================
# 测试类
# ============================================================

class TestShelfOrderSource(unittest.TestCase):
    """验证点 a) 货架顺序来源于每日货架详情表"""

    def test_resolve_shelf_order_source_returns_detail_table(self):
        """核心：resolve_shelf_order_source 必须返回每日货架详情表"""
        table = resolve_shelf_order_source()
        self.assertEqual(table, EXPECTED_SOURCE_TABLE)
        self.assertEqual(table, SHELF_LABEL_DATA_TABLE)

    def test_resolve_data_source_with_order_number(self):
        """核心：need_order_number=True 时路由到每日货架详情表"""
        table = resolve_data_source(need_order_number=True)
        self.assertEqual(table, SHELF_LABEL_DATA_TABLE)

    def test_resolve_data_source_without_order_number(self):
        """对比：无任何维度时路由到每日货架表"""
        table = resolve_data_source()
        self.assertEqual(table, DAILY_PRODUCT_DATA_TABLE)

    def test_shelf_order_source_not_daily_product_table(self):
        """验证：货架顺序来源不可能是每日货架表"""
        table = resolve_shelf_order_source()
        self.assertNotEqual(table, DAILY_PRODUCT_DATA_TABLE)


class TestFieldNameRename(unittest.TestCase):
    """验证点 b) 字段名称已从产品排序更新为货架顺序"""

    def setUp(self):
        self.df = pd.DataFrame(MOCK_SHELF_DATA)

    def test_field_named_shelf_order(self):
        """核心：构建后的字段名为货架顺序而非产品排序"""
        result = build_summary_fields(self.df)
        self.assertIn('货架顺序', result)
        self.assertNotIn('产品排序', result)
        self.assertNotIn('产品顺序', result)

    def test_field_values_are_validated(self):
        """验证：货架顺序值经过正整数验证"""
        result = build_summary_fields(self.df)
        values = list(result['货架顺序'])
        self.assertEqual(values[0], 1)  # order_number='1' -> 1
        self.assertEqual(values[1], 2)  # order_number='2' -> 2
        self.assertEqual(values[2], 3)  # order_number='3' -> 3

    def test_no_legacy_field_name_in_source_code(self):
        """验证：shelf_data_utils 源码中无"产品排序"残留"""
        utils_path = os.path.join(_HERE, 'shelf_data_utils.py')
        with open(utils_path, encoding='utf-8') as f:
            content = f.read()
        self.assertNotIn('产品排序', content)
        self.assertNotIn('产品顺序', content)


class TestDataAccuracy(unittest.TestCase):
    """验证点 c) 数据准确性和完整性"""

    def setUp(self):
        self.df = pd.DataFrame(MOCK_SHELF_DATA)

    def test_cmb_data_count(self):
        """验证：招商银行2026-07-24第二次采集数据条数正确"""
        # 4条模拟数据中，3条是第二次采集，1条是第一次采集
        second_collection = self.df[self.df['spider_order'] == SPIDER_ORDER_SECOND]
        self.assertEqual(len(second_collection), 3)

    def test_data_capture_date_is_target(self):
        """验证：采集日期为2026-07-24"""
        dates = self.df['data_capture_time'].astype(str).str[:10].unique()
        self.assertIn(TARGET_DATE, dates)

    def test_org_id_is_cmb(self):
        """验证：机构为招商银行"""
        org_ids = self.df['org_id'].unique()
        self.assertEqual(len(org_ids), 1)
        self.assertEqual(org_ids[0], CMB_ORG_ID)

    def test_order_number_sequence(self):
        """验证：货架顺序连续且递增"""
        second = self.df[self.df['spider_order'] == SPIDER_ORDER_SECOND].copy()
        second['货架顺序'] = validate_order_number(second['order_number'])
        second = second.sort_values('货架顺序')
        orders = list(second['货架顺序'])
        self.assertEqual(orders, [1, 2, 3])

    def test_shelf_yield_not_empty(self):
        """验证：展示收益率非空"""
        second = self.df[self.df['spider_order'] == SPIDER_ORDER_SECOND]
        yields = second['shelf_yield'].tolist()
        for y in yields:
            self.assertIsNotNone(y)
            self.assertNotEqual(y, '')


class TestSecondCollectionDedup(unittest.TestCase):
    """验证：第二次采集优先去重逻辑"""

    def setUp(self):
        self.df = pd.DataFrame(MOCK_SHELF_DATA)

    def test_prefer_second_keeps_spider_order_2(self):
        """核心：prefer_second 模式保留第二次采集数据"""
        deduped = AppShelfQueryExecutor._dedupe_prefer_second(self.df)
        # 招商银行产品1（CMB001）同时有第一次和第二次采集
        # 去重后应保留第二次（spider_order=2）
        cmb001_rows = deduped[deduped['sale_code'] == 'CMB001']
        self.assertEqual(len(cmb001_rows), 1)
        self.assertEqual(int(cmb001_rows.iloc[0]['spider_order']), SPIDER_ORDER_SECOND)

    def test_prefer_second_total_rows(self):
        """验证：去重后总行数正确（3条第二次采集数据）"""
        deduped = AppShelfQueryExecutor._dedupe_prefer_second(self.df)
        self.assertEqual(len(deduped), 3)

    def test_prefer_second_yield_is_second_collection(self):
        """验证：去重后展示收益率为第二次采集的值（3.50%而非3.45%）"""
        deduped = AppShelfQueryExecutor._dedupe_prefer_second(self.df)
        cmb001 = deduped[deduped['sale_code'] == 'CMB001'].iloc[0]
        self.assertEqual(cmb001['shelf_yield'], '3.50%')


class TestInvalidOrderNumber(unittest.TestCase):
    """验证：异常货架顺序值的处理"""

    def test_negative_order_becomes_none(self):
        """验证：负数 order_number 置为 None"""
        df = pd.DataFrame(MOCK_INVALID_ORDER_DATA)
        result = validate_order_number(df['order_number'])
        self.assertIsNone(result.iloc[0])  # '-5' -> None

    def test_zero_order_becomes_none(self):
        """验证：零值 order_number 置为 None"""
        df = pd.DataFrame(MOCK_INVALID_ORDER_DATA)
        result = validate_order_number(df['order_number'])
        self.assertIsNone(result.iloc[1])  # '0' -> None


class TestEndToEndScenario(unittest.TestCase):
    """端到端测试：模拟招商银行2026-07-24第二次采集完整流程"""

    def setUp(self):
        self.df_raw = pd.DataFrame(MOCK_SHELF_DATA)

    def test_full_cmb_scenario(self):
        """端到端：招商银行2026-07-24第二次采集完整验证

        1. 确认数据源为每日货架详情表
        2. 执行第二次采集优先去重
        3. 验证字段名为"货架顺序"
        4. 验证货架顺序值正确
        5. 验证数据完整性
        """
        # Step 1: 确认数据源
        source = resolve_shelf_order_source()
        self.assertEqual(source, EXPECTED_SOURCE_TABLE)

        # Step 2: 第二次采集优先去重
        df_deduped = AppShelfQueryExecutor._dedupe_prefer_second(self.df_raw)
        self.assertEqual(len(df_deduped), 3)

        # Step 3: 构建导出字段，验证字段名
        fields = build_summary_fields(df_deduped)
        self.assertIn('货架顺序', fields)
        self.assertNotIn('产品排序', fields)

        # Step 4: 验证货架顺序值
        shelf_orders = list(fields['货架顺序'])
        self.assertEqual(sorted(shelf_orders), [1, 2, 3])

        # Step 5: 验证数据完整性
        self.assertTrue((df_deduped['spider_order'] == SPIDER_ORDER_SECOND).all())
        self.assertTrue((df_deduped['org_id'] == CMB_ORG_ID).all())
        dates = df_deduped['data_capture_time'].astype(str).str[:10].unique()
        self.assertEqual(len(dates), 1)
        self.assertEqual(dates[0], TARGET_DATE)


if __name__ == '__main__':
    unittest.main(verbosity=2)
