#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_cross_db_join - 跨库关联通用抽象（P2-2）单元测试

版本: v1.0
创建日期: 2026-07-20

覆盖范围：
  - CrossDbJoinSpec dataclass 行为
  - CrossDbJoinExecutor.join 单次关联（含 valid 过滤、字段前缀、空数据容错）
  - CrossDbJoinExecutor.join_multiple 多次关联
  - 字典翻译 / 布尔转换 / 存续判断（spec.extra_where 与 _compose_survival_where）
  - CrossDbJoinError 异常上下文（spec/stage/message）
  - 连接缓存与 close()
  - app_shelf_query_engine.enrich_with_sub_product 向后兼容（mock DB）

策略：
  通过 monkey-patch 数据访问层（query_by_sub_ids / query_by_ids /
  apply_dict_labels_batch / apply_yes_no_columns / get_active_sub_products /
  get_active_mother_products）模拟真实数据库行为，无需真实 DB 连接。

运行方式：
  python tests/test_cross_db_join.py
  或
  python -m pytest tests/test_cross_db_join.py -v
"""

import importlib.util
import os
import sys
import unittest
from typing import Any, Dict, List, Optional

import pandas as pd

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts')
_KB_PATH_FILE = os.path.join(SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402


# ============================================================
# 重要：在 import 任何跨库相关模块之前，monkey-patch 数据访问层
# ============================================================
#
# 由于 cross_db_join 在导入时会触发 mydb_module（Param_Data 依赖）等重型依赖，
# 单元测试不连接真实数据库。下面的 patch 通过 fake_db 模块提供最小替代实现，
# 让跨库关联的所有调用都跑在内存数据上。

import types

# 保存原始 mydb_module，测试模块结束后恢复，避免污染后续测试模块
_ORIG_MYDB_MODULE = sys.modules.get('mydb_module')


def _install_fake_mydb_module():
    """在 sys.modules 注入一个极简 mydb_module fake 版本"""
    fake = types.ModuleType('mydb_module')

    class FakeCMyDb:
        def __init__(self, dbname=None, data_dict=None):
            self.dbname = dbname

        def connect_db(self):
            return True

        def read_data(self, sql):
            """Mock：根据 SQL 关键词返回空结果"""
            # 测试中我们通过 monkey-patch query_by_* 等函数拦截，所以这里返回空
            return []

        @property
        def condb(self):
            class _Conn:
                def close(self):
                    pass
            return _Conn()

    fake.CMyDb = FakeCMyDb
    sys.modules['mydb_module'] = fake


_install_fake_mydb_module()


def _restore_mydb_module():
    """恢复被 fake 覆盖的 mydb_module（跨测试模块隔离）"""
    if _ORIG_MYDB_MODULE is not None:
        sys.modules['mydb_module'] = _ORIG_MYDB_MODULE
    else:
        sys.modules.pop('mydb_module', None)


# 现在可以安全导入 cross_db_join（其模块级 `import mydb_module as mm` 已绑定 fake 引用）
import cross_db_join  # noqa: E402
from cross_db_join import (  # noqa: E402
    CrossDbJoinExecutor,
    CrossDbJoinSpec,
    CrossDbJoinError,
)

# 导入完成后立即恢复 mydb_module，避免 fake 污染后续测试模块
# （cross_db_join.mm 仍指向 fake，本模块测试运行时不受影响）
_restore_mydb_module()


# 准备 monkey-patch 目标模块
import data_extraction_utils  # noqa: E402


# ============================================================
# Mock 工具
# ============================================================

class FakeLogger:
    """最小化 logger 替身（捕获日志便于断言）"""
    def __init__(self):
        self.records: List[Dict[str, Any]] = []

    def _log(self, level, msg):
        self.records.append({'level': level, 'msg': msg})

    def info(self, msg):
        self._log('info', msg)

    def warn(self, msg):
        self._log('warn', msg)

    def error(self, msg):
        self._log('error', msg)


class _DbStub:
    """DB 句柄替身（用于 inject 到 executor._db_cache）"""
    def __init__(self, name='fake_db'):
        self.name = name
        self.closed = False

    @property
    def condb(self):
        db = self

        class _Conn:
            def __init__(self, outer):
                self.outer = outer

            def close(self):
                self.outer.closed = True

        return _Conn(self)


# ============================================================
# Sub_product 表的模拟数据
# ============================================================

FAKE_SUB_PRODUCT_DF = pd.DataFrame({
    'sub_id': ['S001', 'S002', 'S003'],
    'sub_product_name': ['子产品A', '子产品B', '子产品C'],
    'product_id': ['P001', 'P002', 'P003'],
    'product_code': ['ZC001', 'ZC002', 'ZC003'],
    'sale_code': ['SC001', 'SC002', 'SC003'],
    'internal_rating': ['1', '2', '3'],
    'product_revenue_type': ['1', '2', '1'],
    'actual_start_date': ['2024-01-01', '2024-06-01', '2025-01-01'],
    'actual_end_date': [None, '2027-06-30', None],
    'min_holding_period': [30, 60, 90],
    'org_id': [491, 492, 493],
    'main_flag': [1, 1, 0],
    'is_initial': [1, 0, 1],
    'valid': [1, 1, 1],
})

FAKE_PRODUCT_DF = pd.DataFrame({
    'product_id': ['P001', 'P002', 'P003'],
    'product_code': ['ZC001', 'ZC002', 'ZC003'],
    'product_name': ['产品A', '产品B', '产品C'],
    'raising_type': ['1', '1', '2'],
    'is_multi_share': [1, 1, 0],
    'valid': [1, 1, 1],
})

FAKE_ORG_DF = pd.DataFrame({
    'id': [491, 492, 493],
    'org_name': ['招银理财', '光大理财', '信银理财'],
    'org_abbreviation': ['ZYL', 'GYL', 'XYL'],
    'bank_classification': [2, 2, 1],
    'valid': [1, 1, 1],
})

FAKE_DICT_INTERNAL_RATING = {'1': '低风险', '2': '中低风险', '3': '中风险'}
FAKE_DICT_BANK_CLASS = {'1': '国有行理财子', '2': '股份行理财子'}


# ============================================================
# Mock 的 query 函数
# ============================================================

def fake_query_by_sub_ids(db, table_name, sub_ids, batch_size=500,
                          extra_cols='*', where='', use_log=None):
    """按 sub_id 过滤 FAKE_SUB_PRODUCT_DF，模拟 query_by_sub_ids"""
    if not sub_ids:
        return pd.DataFrame()
    df = FAKE_SUB_PRODUCT_DF[FAKE_SUB_PRODUCT_DF['sub_id'].isin(sub_ids)].copy()
    # 模拟 valid=1 过滤
    if 'valid = 1' in where:
        df = df[df['valid'] == 1]
    return df.reset_index(drop=True)


def fake_query_by_ids(db, table_name, ids, id_col, batch_size=500,
                      extra_cols='*', where='', use_log=None):
    """按 id_col 过滤对应 FAKE 数据源"""
    if not ids:
        return pd.DataFrame()
    # 按表名选择数据源
    if 'lh_dc_wealth_org' in table_name:
        source = FAKE_ORG_DF
    elif 'lh_dc_wealth_product' in table_name:
        source = FAKE_PRODUCT_DF
    else:
        source = FAKE_SUB_PRODUCT_DF
    if id_col not in source.columns:
        raise KeyError(id_col)
    df = source[source[id_col].astype(str).isin([str(i) for i in ids])].copy()
    if 'valid = 1' in where:
        df = df[df['valid'] == 1]
    return df.reset_index(drop=True)


def fake_apply_dict_labels_batch(df, db, dict_mappings, use_log=None):
    """模拟字典翻译：往 df 添加 {source_col}_label 列"""
    for source_col, dict_type in dict_mappings:
        if source_col not in df.columns:
            continue
        # 选字典
        if dict_type == 'internal_rating':
            mapping = FAKE_DICT_INTERNAL_RATING
        elif dict_type == 'bank_classification':
            mapping = FAKE_DICT_BANK_CLASS
        else:
            mapping = {}
        # 兼容 '1' / '1.0'
        compat = {}
        for k, v in mapping.items():
            compat[k] = v
            compat[f'{k}.0'] = v
        df[f'{source_col}_label'] = df[source_col].astype(str).map(compat)
    return df


def fake_apply_yes_no_columns(df, columns):
    """模拟布尔转中文：往 df 添加 {col}_label 列"""
    for col in columns:
        if col not in df.columns:
            continue
        def _yn(v):
            try:
                if pd.isna(v):
                    return None
                return '是' if int(v) == 1 else '否'
            except Exception:
                return None
        df[f'{col}_label'] = df[col].apply(_yn)
    return df


def fake_get_active_sub_products(db, org_ids, target_date, use_log=None):
    """模拟存续子产品：actual_start_date <= target_date 且 (actual_end_date > target_date 或 NULL)"""
    if not org_ids:
        return pd.DataFrame()
    df = FAKE_SUB_PRODUCT_DF.copy()
    df = df[df['actual_start_date'] <= target_date]
    df = df[(df['actual_end_date'].isna()) | (df['actual_end_date'] > target_date)]
    return df.reset_index(drop=True)


def fake_get_active_mother_products(db, product_ids, target_date, use_log=None):
    """模拟存续母产品"""
    df = pd.DataFrame({
        'product_id': ['P001', 'P002', 'P003'],
        'product_code': ['ZC001', 'ZC002', 'ZC003'],
        'product_name': ['产品A', '产品B', '产品C'],
        'raising_type': ['1', '1', '2'],
        'actual_start_date': ['2024-01-01', '2024-06-01', '2025-01-01'],
        'actual_end_date': [None, '2027-06-30', None],
        'org_id': [491, 492, 493],
        'is_initial': [1, 0, 1],
        'valid': [1, 1, 1],
    })
    df = df[df['product_id'].isin(product_ids)]
    df = df[df['actual_start_date'] <= target_date]
    df = df[(df['actual_end_date'].isna()) | (df['actual_end_date'] > target_date)]
    return df.reset_index(drop=True)


# 保存被 monkey-patch 函数的原始引用（用于测试结束后恢复，避免污染后续测试模块）
_ORIG_DEU_FUNCS = {
    name: getattr(data_extraction_utils, name)
    for name in ('query_by_sub_ids', 'query_by_ids', 'apply_dict_labels_batch',
                 'apply_yes_no_columns', 'get_active_sub_products', 'get_active_mother_products')
}
_ORIG_CDJ_FUNCS = {
    name: getattr(cross_db_join, name)
    for name in ('query_by_sub_ids', 'query_by_ids', 'apply_dict_labels_batch',
                 'apply_yes_no_columns', 'get_active_sub_products', 'get_active_mother_products')
}

# Monkey-patch data_extraction_utils（影响 cross_db_join 中已 import 的同名引用）
data_extraction_utils.query_by_sub_ids = fake_query_by_sub_ids
data_extraction_utils.query_by_ids = fake_query_by_ids
data_extraction_utils.apply_dict_labels_batch = fake_apply_dict_labels_batch
data_extraction_utils.apply_yes_no_columns = fake_apply_yes_no_columns
data_extraction_utils.get_active_sub_products = fake_get_active_sub_products
data_extraction_utils.get_active_mother_products = fake_get_active_mother_products
# 同步 cross_db_join 模块内的 import 引用
cross_db_join.query_by_sub_ids = fake_query_by_sub_ids
cross_db_join.query_by_ids = fake_query_by_ids
cross_db_join.apply_dict_labels_batch = fake_apply_dict_labels_batch
cross_db_join.apply_yes_no_columns = fake_apply_yes_no_columns
cross_db_join.get_active_sub_products = fake_get_active_sub_products
cross_db_join.get_active_mother_products = fake_get_active_mother_products


import pytest  # noqa: E402


@pytest.fixture(scope='module', autouse=True)
def _restore_patched_functions():
    """本模块测试结束后恢复被 monkey-patch 的函数（跨测试模块隔离）"""
    yield
    for _name, _orig in _ORIG_DEU_FUNCS.items():
        setattr(data_extraction_utils, _name, _orig)
    for _name, _orig in _ORIG_CDJ_FUNCS.items():
        setattr(cross_db_join, _name, _orig)


# ============================================================
# Spec dataclass 测试
# ============================================================

class TestCrossDbJoinSpec(unittest.TestCase):
    """CrossDbJoinSpec 数据类行为测试"""

    def test_default_target_col_equals_source_col(self):
        """target_col 默认等于 source_col"""
        spec = CrossDbJoinSpec(
            source_col='sub_id',
            target_db_key='db',
            target_table='t',
            target_fields=['sub_id'],
        )
        self.assertEqual(spec.target_col, 'sub_id')

    def test_extra_where_default(self):
        """extra_where 默认 'valid = 1'"""
        spec = CrossDbJoinSpec(
            source_col='sub_id', target_db_key='db', target_table='t',
            target_fields=['sub_id'],
        )
        self.assertEqual(spec.extra_where, 'valid = 1')

    def test_batch_size_default(self):
        """batch_size 默认 500"""
        spec = CrossDbJoinSpec(
            source_col='sub_id', target_db_key='db', target_table='t',
            target_fields=['sub_id'],
        )
        self.assertEqual(spec.batch_size, 500)

    def test_custom_field_prefix(self):
        """field_prefix 可自定义"""
        spec = CrossDbJoinSpec(
            source_col='org_id', target_db_key='db', target_table='t',
            target_fields=['id'], field_prefix='org_',
        )
        self.assertEqual(spec.field_prefix, 'org_')

    def test_target_col_override(self):
        """target_col 可显式覆盖"""
        spec = CrossDbJoinSpec(
            source_col='org_id', target_db_key='db', target_table='t',
            target_fields=['id'], target_col='id',
        )
        self.assertEqual(spec.target_col, 'id')


# ============================================================
# 单次关联测试
# ============================================================

class TestJoinBasic(unittest.TestCase):
    """CrossDbJoinExecutor.join 单次关联测试"""

    def setUp(self):
        self.logger = FakeLogger()
        self.executor = CrossDbJoinExecutor(logger=self.logger)
        # 注入 DB stub（避免真实连接）
        self.executor._db_cache['fake_db'] = _DbStub('fake_db')

    def tearDown(self):
        self.executor.close()

    def test_join_sub_product_basic(self):
        """基础用法：sub_id -> lh_dc_wealth_sub_product"""
        df = pd.DataFrame({
            'app_product_id': ['AP001', 'AP002'],
            'sub_id': ['S001', 'S002'],
        })
        spec = CrossDbJoinSpec(
            source_col='sub_id',
            target_db_key='fake_db',
            target_table='lh_dc_wealth_sub_product',
            target_fields=['sub_id', 'sub_product_name', 'internal_rating'],
            field_prefix='sub_',
        )
        result = self.executor.join(df, spec)
        # 验证：2 行，列含 sub_sub_product_name
        self.assertEqual(len(result), 2)
        self.assertIn('sub_sub_product_name', result.columns)
        self.assertIn('sub_internal_rating', result.columns)
        # 关联字段未加前缀
        self.assertIn('sub_id', result.columns)

    def test_join_with_field_prefix(self):
        """字段前缀策略：sub_ 不应与原 sub_id 列冲突"""
        df = pd.DataFrame({'sub_id': ['S001']})
        spec = CrossDbJoinSpec(
            source_col='sub_id',
            target_db_key='fake_db',
            target_table='lh_dc_wealth_sub_product',
            target_fields=['sub_id', 'sub_product_name'],
            field_prefix='sub_',
        )
        result = self.executor.join(df, spec)
        # 验证：原 sub_id 保留（关联键），sub_sub_product_name 是新增
        self.assertIn('sub_id', result.columns)
        self.assertIn('sub_sub_product_name', result.columns)

    def test_join_with_dict_labels(self):
        """字典翻译：internal_rating -> internal_rating_label"""
        df = pd.DataFrame({'sub_id': ['S001', 'S002', 'S003']})
        spec = CrossDbJoinSpec(
            source_col='sub_id',
            target_db_key='fake_db',
            target_table='lh_dc_wealth_sub_product',
            target_fields=['sub_id', 'internal_rating'],
            field_prefix='sub_',
            apply_dict_labels=[('sub_internal_rating', 'internal_rating')],
        )
        result = self.executor.join(df, spec)
        self.assertIn('sub_internal_rating_label', result.columns)
        # S001 -> 低风险 / S002 -> 中低风险 / S003 -> 中风险
        labels = result['sub_internal_rating_label'].tolist()
        self.assertEqual(set(labels), {'低风险', '中低风险', '中风险'})

    def test_join_with_yes_no_columns(self):
        """布尔转中文：is_initial -> is_initial_label"""
        df = pd.DataFrame({'sub_id': ['S001', 'S002', 'S003']})
        spec = CrossDbJoinSpec(
            source_col='sub_id',
            target_db_key='fake_db',
            target_table='lh_dc_wealth_sub_product',
            target_fields=['sub_id', 'is_initial'],
            field_prefix='sub_',
            apply_yes_no_columns=['sub_is_initial'],
        )
        result = self.executor.join(df, spec)
        self.assertIn('sub_is_initial_label', result.columns)
        labels = set(result['sub_is_initial_label'].dropna().tolist())
        self.assertEqual(labels, {'是', '否'})

    def test_join_empty_dataframe_returns_input(self):
        """空 DataFrame 应原样返回"""
        df = pd.DataFrame()
        spec = CrossDbJoinSpec(
            source_col='sub_id',
            target_db_key='fake_db',
            target_table='lh_dc_wealth_sub_product',
            target_fields=['sub_id'],
        )
        result = self.executor.join(df, spec)
        self.assertTrue(result.empty)

    def test_join_none_returns_none(self):
        """None 入参应返回 None"""
        spec = CrossDbJoinSpec(
            source_col='sub_id', target_db_key='fake_db',
            target_table='lh_dc_wealth_sub_product', target_fields=['sub_id'],
        )
        self.assertIsNone(self.executor.join(None, spec))

    def test_join_missing_source_column_returns_input(self):
        """源 DataFrame 缺 source_col 时原样返回"""
        df = pd.DataFrame({'other_col': [1, 2, 3]})
        spec = CrossDbJoinSpec(
            source_col='sub_id', target_db_key='fake_db',
            target_table='lh_dc_wealth_sub_product', target_fields=['sub_id'],
        )
        result = self.executor.join(df, spec)
        self.assertEqual(len(result), 3)
        # 验证日志包含 warn
        self.assertTrue(any(r['level'] == 'warn' for r in self.logger.records))

    def test_join_empty_ids_warns_and_returns(self):
        """source_col 全为 NaN 时应 warn 并返回原 df"""
        df = pd.DataFrame({'sub_id': [None, None]})
        spec = CrossDbJoinSpec(
            source_col='sub_id', target_db_key='fake_db',
            target_table='lh_dc_wealth_sub_product', target_fields=['sub_id'],
        )
        result = self.executor.join(df, spec)
        self.assertEqual(len(result), 2)
        # 应记录 warn
        self.assertTrue(any('为空' in r['msg'] for r in self.logger.records))

    def test_join_org_id_to_org_table(self):
        """org_id -> lh_dc_wealth_org 关联（用 target_col='id' 显式映射）"""
        df = pd.DataFrame({'org_id': [491, 492]})
        spec = CrossDbJoinSpec(
            source_col='org_id',
            target_db_key='fake_db',
            target_table='lh_dc_wealth_org',
            target_col='id',
            target_fields=['id', 'org_name', 'org_abbreviation'],
            field_prefix='org_',
        )
        result = self.executor.join(df, spec)
        self.assertEqual(len(result), 2)
        self.assertIn('org_org_name', result.columns)
        self.assertIn('org_org_abbreviation', result.columns)
        # 验证 org_name 正确
        names = set(result['org_org_name'].tolist())
        self.assertIn('招银理财', names)
        self.assertIn('光大理财', names)


# ============================================================
# 多次关联测试
# ============================================================

class TestJoinMultiple(unittest.TestCase):
    """CrossDbJoinExecutor.join_multiple 多次关联测试"""

    def setUp(self):
        self.logger = FakeLogger()
        self.executor = CrossDbJoinExecutor(logger=self.logger)
        self.executor._db_cache['fake_db'] = _DbStub('fake_db')

    def tearDown(self):
        self.executor.close()

    def test_chain_two_joins(self):
        """链式关联：sub_id -> sub_product -> product"""
        df = pd.DataFrame({'sub_id': ['S001', 'S002']})

        specs = [
            CrossDbJoinSpec(
                source_col='sub_id',
                target_db_key='fake_db',
                target_table='lh_dc_wealth_sub_product',
                target_fields=['sub_id', 'product_id', 'sub_product_name'],
                field_prefix='sub_',
            ),
            CrossDbJoinSpec(
                source_col='sub_product_id',       # 加前缀后的列名
                target_col='product_id',           # 目标表主键
                target_db_key='fake_db',
                target_table='lh_dc_wealth_product',
                target_fields=['product_id', 'product_name'],
                field_prefix='prod_',
            ),
        ]

        result = self.executor.join_multiple(df, specs)
        # 第一次关联后产生 sub_product_id 列，第二次关联成功
        self.assertEqual(len(result), 2)
        self.assertIn('sub_product_id', result.columns)
        self.assertIn('prod_product_name', result.columns)

    def test_join_multiple_empty_specs(self):
        """空 specs 列表应原样返回"""
        df = pd.DataFrame({'col': [1, 2]})
        result = self.executor.join_multiple(df, [])
        self.assertEqual(len(result), 2)

    def test_join_multiple_empty_df(self):
        """空 df 应原样返回"""
        df = pd.DataFrame()
        spec = CrossDbJoinSpec(
            source_col='sub_id', target_db_key='fake_db',
            target_table='t', target_fields=['sub_id'],
        )
        result = self.executor.join_multiple(df, [spec])
        self.assertTrue(result.empty)


# ============================================================
# 存续判断测试
# ============================================================

class TestSurvivalFilter(unittest.TestCase):
    """存续判断（enforce_survival + target_date）测试"""

    def setUp(self):
        self.logger = FakeLogger()
        self.executor = CrossDbJoinExecutor(logger=self.logger)
        self.executor._db_cache['fake_db'] = _DbStub('fake_db')

    def tearDown(self):
        self.executor.close()

    def test_enforce_survival_sub_id(self):
        """enforce_survival=True + sub_id 应走 get_active_sub_products"""
        df = pd.DataFrame({'sub_id': ['S001', 'S002', 'S003']})
        spec = CrossDbJoinSpec(
            source_col='sub_id',
            target_db_key='fake_db',
            target_table='lh_dc_wealth_sub_product',
            target_fields=['sub_id', 'sub_product_name'],
            field_prefix='sub_',
            enforce_survival=True,
            target_date='2026-06-30',
        )
        result = self.executor.join(df, spec)
        # S002 的 actual_end_date=2027-06-30 > 2026-06-30，存续；S001/S003 actual_end_date NULL 也存续
        self.assertEqual(len(result), 3)

    def test_enforce_survival_without_target_date_raises(self):
        """enforce_survival=True 但未指定 target_date 应抛 CrossDbJoinError"""
        df = pd.DataFrame({'sub_id': ['S001']})
        spec = CrossDbJoinSpec(
            source_col='sub_id',
            target_db_key='fake_db',
            target_table='lh_dc_wealth_sub_product',
            target_fields=['sub_id'],
            enforce_survival=True,
            target_date='',  # 故意为空
        )
        with self.assertRaises(CrossDbJoinError) as ctx:
            self.executor.join(df, spec)
        self.assertEqual(ctx.exception.stage, 'survival')

    def test_enforce_survival_product_id(self):
        """enforce_survival=True + product_id 应走 get_active_mother_products"""
        df = pd.DataFrame({'product_id': ['P001', 'P002']})
        spec = CrossDbJoinSpec(
            source_col='product_id',
            target_db_key='fake_db',
            target_table='lh_dc_wealth_product',
            target_fields=['product_id', 'product_name'],
            field_prefix='prod_',
            enforce_survival=True,
            target_date='2026-06-30',
        )
        result = self.executor.join(df, spec)
        self.assertEqual(len(result), 2)
        self.assertIn('prod_product_name', result.columns)

    def test_compose_survival_where_helper(self):
        """_compose_survival_where 静态方法行为"""
        spec = CrossDbJoinSpec(
            source_col='sub_id', target_db_key='db', target_table='t',
            target_fields=['sub_id'], target_date='2026-06-30',
        )
        where = CrossDbJoinExecutor._compose_survival_where(spec)
        self.assertIn("actual_start_date <= '2026-06-30'", where)
        self.assertIn("actual_end_date IS NULL OR actual_end_date > '2026-06-30'", where)
        # 验证默认 valid=1 也保留
        self.assertIn('valid = 1', where)


# ============================================================
# 异常与连接管理测试
# ============================================================

class TestErrorAndConnection(unittest.TestCase):
    """异常上下文与连接管理测试"""

    def test_cross_db_join_error_context(self):
        """CrossDbJoinError 应携带 spec/stage/message 上下文"""
        spec = CrossDbJoinSpec(
            source_col='sub_id', target_db_key='db', target_table='t',
            target_fields=['sub_id'],
        )
        err = CrossDbJoinError(spec, 'query', '测试异常')
        self.assertEqual(err.spec, spec)
        self.assertEqual(err.stage, 'query')
        self.assertIn('query', str(err))
        self.assertIn('测试异常', str(err))

    def test_close_clears_cache(self):
        """close() 应清空连接缓存"""
        executor = CrossDbJoinExecutor(logger=FakeLogger())
        executor._db_cache['fake_db'] = _DbStub('fake_db')
        executor._db_cache['fake_db2'] = _DbStub('fake_db2')
        self.assertEqual(len(executor._db_cache), 2)
        executor.close()
        self.assertEqual(len(executor._db_cache), 0)

    def test_context_manager_protocol(self):
        """with 语句应正确关闭"""
        with CrossDbJoinExecutor(logger=FakeLogger()) as executor:
            executor._db_cache['fake_db'] = _DbStub('fake_db')
            self.assertEqual(len(executor._db_cache), 1)
        # 退出 with 后缓存应清空
        self.assertEqual(len(executor._db_cache), 0)

    def test_get_db_caches_connection(self):
        """_get_db 应复用已缓存的连接"""
        executor = CrossDbJoinExecutor(logger=FakeLogger())
        # 第一次获取：注入 stub 后再调用，验证是否复用
        stub = _DbStub('fake_db')
        executor._db_cache['fake_db'] = stub
        db1 = executor._get_db('fake_db')
        self.assertIs(db1, stub)
        executor.close()


# ============================================================
# 便捷函数测试
# ============================================================

class TestConvenienceFunctions(unittest.TestCase):
    """cross_db_join / cross_db_join_multiple 便捷函数测试"""

    def setUp(self):
        self.logger = FakeLogger()
        # 注入 DB stub（避免真实连接）
        self._patched_cache = {}

    def _patch_db(self):
        """Monkey-patch 跨库执行器的 _get_db 方法"""
        original = cross_db_join.CrossDbJoinExecutor._get_db

        def fake_get_db(self_, db_key):
            self_._db_cache[db_key] = _DbStub(db_key)
            return self_._db_cache[db_key]

        cross_db_join.CrossDbJoinExecutor._get_db = fake_get_db
        self._patched_cache['original'] = original

    def tearDown(self):
        # 恢复原始方法
        if 'original' in self._patched_cache:
            cross_db_join.CrossDbJoinExecutor._get_db = self._patched_cache['original']

    def test_cross_db_join_function(self):
        """cross_db_join 便捷函数：传入 spec，返回合并结果"""
        self._patch_db()
        df = pd.DataFrame({'sub_id': ['S001']})
        spec = CrossDbJoinSpec(
            source_col='sub_id', target_db_key='fake_db',
            target_table='lh_dc_wealth_sub_product',
            target_fields=['sub_id', 'sub_product_name'], field_prefix='sub_',
        )
        result = cross_db_join.cross_db_join(df, spec, logger=self.logger)
        self.assertEqual(len(result), 1)
        self.assertIn('sub_sub_product_name', result.columns)

    def test_cross_db_join_multiple_function(self):
        """cross_db_join_multiple 便捷函数"""
        self._patch_db()
        df = pd.DataFrame({'sub_id': ['S001', 'S002']})
        spec = CrossDbJoinSpec(
            source_col='sub_id', target_db_key='fake_db',
            target_table='lh_dc_wealth_sub_product',
            target_fields=['sub_id', 'product_id'], field_prefix='sub_',
        )
        result = cross_db_join.cross_db_join_multiple(df, [spec], logger=self.logger)
        self.assertEqual(len(result), 2)


# ============================================================
# app_shelf_query_engine 重构回归测试（mock DB）
# ============================================================

class TestAppShelfRefactorBackwardCompat(unittest.TestCase):
    """验证 app_shelf_query_engine.enrich_with_sub_product 重构后行为兼容

    模拟场景：
        APP 数据库查出一份每日产品表（含 sub_id），需要：
          1) 跨库关联到基础数据库的 lh_dc_wealth_sub_product
          2) 字典翻译 internal_rating -> internal_rating_label
          3) 布尔转中文 sub_is_initial
          4) valid=1 过滤（query_by_sub_ids 已自动应用）

    由于 mock 整个 mydb_module + my_log 不便（app_shelf_query_engine.py 还依赖
    universal_query_engine / export_confirmation / field_value_maps），本测试仅
    在数据访问层 monkey-patch 后，直接验证 executor 行为 + 一致性。
    """

    def test_sub_product_enrichment_equivalence(self):
        """重构后的 enrich_with_sub_product 应产生与原实现等价的列"""
        from cross_db_join import CrossDbJoinExecutor, CrossDbJoinSpec

        df = pd.DataFrame({
            'app_product_id': ['AP001', 'AP002'],
            'sub_id': ['S001', 'S002'],
        })

        # 模拟重构后的 enrich_with_sub_product 调用
        executor = CrossDbJoinExecutor(logger=FakeLogger())
        executor._db_cache['fake_db'] = _DbStub('fake_db')
        try:
            spec = CrossDbJoinSpec(
                source_col='sub_id',
                target_db_key='fake_db',
                target_table='lh_dc_wealth_sub_product',
                target_fields=[
                    'sub_id', 'sub_product_name', 'product_id', 'product_code',
                    'sale_code', 'internal_rating', 'is_initial',
                ],
                field_prefix='sub_',
                extra_where='valid = 1',
                batch_size=500,
                apply_dict_labels=[('sub_internal_rating', 'internal_rating')],
            )
            result = executor.join(df, spec)
        finally:
            executor.close()

        # 1) 关联后行数 = 原 df 行数（left join）
        self.assertEqual(len(result), 2)
        # 2) 关联键 sub_id 保留
        self.assertIn('sub_id', result.columns)
        # 3) 子产品字段已加 sub_ 前缀
        for col in ['sub_sub_product_name', 'sub_product_code',
                    'sub_sale_code', 'sub_internal_rating', 'sub_is_initial']:
            self.assertIn(col, result.columns, f'缺失列: {col}')
        # 4) 字典翻译产生 _label 列
        self.assertIn('sub_internal_rating_label', result.columns)
        # 5) 布尔转中文需通过 apply_yes_no_columns 显式指定
        # （重构后改为显式传递，与历史行为一致）
        executor2 = CrossDbJoinExecutor(logger=FakeLogger())
        executor2._db_cache['fake_db'] = _DbStub('fake_db')
        try:
            spec2 = CrossDbJoinSpec(
                source_col='sub_id',
                target_db_key='fake_db',
                target_table='lh_dc_wealth_sub_product',
                target_fields=['sub_id', 'is_initial'],
                field_prefix='sub_',
                apply_yes_no_columns=['sub_is_initial'],
            )
            result2 = executor2.join(df, spec2)
        finally:
            executor2.close()
        self.assertIn('sub_is_initial_label', result2.columns)


# ============================================================
# 主入口
# ============================================================

if __name__ == '__main__':
    print('=' * 60)
    print('cross_db_join 单元测试')
    print('=' * 60)
    unittest.main(verbosity=2)
